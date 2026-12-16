"""Build the original TVE3 configuration UI with KodiTV startup and no service installer."""
from pathlib import Path
import subprocess, xml.etree.ElementTree as ET

def prepare_setup(repo, mp2, out):
    from prepare_resources import generate_resources
    src=repo/'TvEngine3/TVLibrary/SetupTv'
    out.mkdir()
    # Exclude only unsupported card setup and obsolete Windows service checks.
    omitted={'Sections/CardAnalog','Sections/CardDvbIP','Sections/ThirdPartyChecks','Sections/StreamingServer','SetupDatabaseForm',
             'Dialogs/FormAnalogTuningDetail','Dialogs/FormDVBIPTuningDetail','Dialogs/FormWebStreamTuningDetail','SearchSHOUTcast'}
    resources=generate_resources(src/'SetupTv.csproj',out,exclude={p+'.resx' for p in omitted})
    resources.append('-win32icon:'+str(src/'images/icon.mpConfig.ico'))
    files=[Path(__file__).with_name('SetupEntry.cs').resolve()]
    files.append(Path(__file__).with_name('LocalNetwork.cs').resolve())
    info=out/'SolutionInfo.cs'
    info.write_bytes(subprocess.check_output(['git','-C',str(repo),'show','HEAD:Common-MP-TVE3/SolutionInfo.cs']))
    files.append(info)
    paths={str(p.relative_to(src).as_posix()).lower():p for p in src.rglob("*.cs")}
    for node in ET.parse(src/'SetupTv.csproj').iterfind('.//{*}Compile'):
        rel=node.attrib['Include'].replace(chr(92),'/')
        if rel.startswith('../') or rel.startswith('PlaylistSupport/') or rel in ('Startup.cs','ServiceHelper.cs') or any(rel in (p+'.cs',p+'.Designer.cs') for p in omitted): continue
        text=paths[rel.lower()].read_text(encoding='utf-8-sig').replace('PathManager.GetDataPath','KodiTV.Paths.Root')
        if rel in ('Sections/ScanSettings.cs','Util.cs'):
            from backports import upstream
            text=upstream(repo,'SetupTv/'+rel).replace('PathManager.GetDataPath','KodiTV.Paths.Root').replace('restart the TVService manually','restart KodiTV')
        # Internet radio is discontinued; retain digital broadcast radio.
        if rel=='Sections/RadioChannels.cs':
            import re
            text=text.replace('using MediaPortal.Playlists;\n','')
            text,count=re.subn(r'(?m)^    private void btnPlaylist_Click\([^\n]*\)\n    \{\n[\s\S]*?^    \}\n','',text)
            if count!=1: raise ValueError('Unexpected radio playlist handler')
        if rel=='Sections/RadioChannels.Designer.cs':
            text='\n'.join(line for line in text.split('\n') if 'btnPlaylist' not in line)
        if rel=='Dialogs/FormChooseTuningDetailType.cs':
            text=text.replace('      if (mpRadioButton1.Checked)\n      {\n        return 5;\n      }\n','')
            text=text.replace('      if (_isTv)\n      {\n        mpRadioButton1.Visible = false;\n      }\n','')
        if rel=='Dialogs/FormChooseTuningDetailType.Designer.cs':
            import re
            text='\n'.join(line for line in text.split('\n') if not re.search(r'\bmpRadioButton1\b',line))
        if rel.lower()=='sections/player.cs':
            # Preload the Enhanced Video Renderer rather than relying on automatic renderer selection.
            anchor='      Log.Info("TSReaderPlayer:render TsReader outputs");'
            if text.count(anchor)!=1: raise ValueError('Unexpected preview graph')
            text=text.replace(anchor,anchor+'''
      IBaseFilter previewRenderer = (IBaseFilter)System.Activator.CreateInstance(System.Type.GetTypeFromCLSID(new System.Guid("FA10746C-9B63-4B6C-BC49-FC300EA5F256"), true));
      int rendererHr = _graphBuilder.AddFilter(previewRenderer, "Preview Video Renderer");
      PreviewLog("Add EVR=" + rendererHr.ToString("X8"));
      if (rendererHr < 0) System.Runtime.InteropServices.Marshal.ThrowExceptionForHR(rendererHr);
      IMFVideoDisplayControl display;
      System.Guid service = new System.Guid("1092A86C-AB1A-459A-A336-831FBC4D11FF"), iid = typeof(IMFVideoDisplayControl).GUID;
      int serviceHr = ((IMFGetService)previewRenderer).GetService(ref service, ref iid, out display);
      PreviewLog("EVR GetService=" + serviceHr.ToString("X8"));
      if (serviceHr >= 0) { _display = display; PreviewLog("EVR SetVideoWindow=" + _display.SetVideoWindow(form.Handle).ToString("X8")); ResizeToParent(); }
      ''')
            anchor='    public bool Play(string fileName, Form form)'
            text=text.replace(anchor,'''    [ComImport, Guid("FA993888-4383-415A-A930-DD472A8CF6F7"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFGetService
    {
      [PreserveSig] int GetService([In] ref System.Guid service, [In] ref System.Guid iid, [MarshalAs(UnmanagedType.Interface)] out IMFVideoDisplayControl display);
    }
    [ComImport, Guid("A490B1E4-AB84-4D31-A1B2-181E03B1077A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFVideoDisplayControl
    {
      [PreserveSig] int GetNativeVideoSize(System.IntPtr a, System.IntPtr b);
      [PreserveSig] int GetIdealVideoSize(System.IntPtr a, System.IntPtr b);
      [PreserveSig] int SetVideoPosition(System.IntPtr source, ref PreviewRect destination);
      [PreserveSig] int GetVideoPosition(System.IntPtr a, System.IntPtr b);
      [PreserveSig] int SetAspectRatioMode(int mode);
      [PreserveSig] int GetAspectRatioMode(out int mode);
      [PreserveSig] int SetVideoWindow(System.IntPtr hwnd);
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct PreviewRect { public int left, top, right, bottom; }
    private IMFVideoDisplayControl _display;

    private static void PreviewLog(string message)
    {
      try
      {
        string folder = System.IO.Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData), "MPStandalone", "Log");
        System.IO.Directory.CreateDirectory(folder);
        System.IO.File.AppendAllText(System.IO.Path.Combine(folder, "Preview.log"), System.DateTime.Now.ToString("O") + " " + message + System.Environment.NewLine);
      }
      catch (System.Exception ex) { Log.WriteFile("Preview logging failed: {0}", ex.Message); }
    }

'''+anchor)
            # Diagnose intelligent-connect failures and attach the video window after Run.
            old='        _graphBuilder.Render(pins[0]);'
            if text.count(old)!=1: raise ValueError('Unexpected preview Render')
            text=text.replace(old,'''        PinInfo pinInfo;
        int infoHr = pins[0].QueryPinInfo(out pinInfo);
        int renderHr;
        if (pinInfo.name == "Video")
        {
          IBaseFilter decoder = null;
          IPin input = null, output = null, target = null;
          try
          {
            decoder = (IBaseFilter)System.Activator.CreateInstance(System.Type.GetTypeFromCLSID(new System.Guid("212690FB-83E5-4526-8FD7-74478B7939CD"), true));
            renderHr = _graphBuilder.AddFilter(decoder, "Explicit Microsoft Video Decoder");
            PreviewLog("Decoder AddFilter=" + renderHr.ToString("X8"));
            if (renderHr >= 0)
            {
              input = DsFindPin.ByDirection(decoder, PinDirection.Input, 0);
              output = DsFindPin.ByDirection(decoder, PinDirection.Output, 0);
              target = DsFindPin.ByDirection(previewRenderer, PinDirection.Input, 0);
              renderHr = _graphBuilder.ConnectDirect(pins[0], input, null);
              PreviewLog("TsReader to decoder=" + renderHr.ToString("X8"));
              if (renderHr < 0)
              {
                // Let DirectShow select an alternative MPEG-2 decoder while retaining EVR.
                _graphBuilder.RemoveFilter(decoder);
                renderHr = _graphBuilder.Render(pins[0]);
                PreviewLog("Alternative video decoder Render=" + renderHr.ToString("X8"));
              }
              else
              {
                renderHr = _graphBuilder.ConnectDirect(output, target, null);
                PreviewLog("Decoder to renderer=" + renderHr.ToString("X8"));
              }
            }
          }
          catch (System.Exception ex)
          {
            renderHr = System.Runtime.InteropServices.Marshal.GetHRForException(ex);
            PreviewLog("Explicit video exception=" + ex.ToString());
          }
          finally
          {
            if (input != null) Release.ComObject(input);
            if (output != null) Release.ComObject(output);
            if (target != null) Release.ComObject(target);
            if (decoder != null) Release.ComObject(decoder);
          }
        }
        else if (pinInfo.name == "Subtitle") renderHr = 0;
        else renderHr = _graphBuilder.Render(pins[0]);
        IPin peer;
        int connectedHr = pins[0].ConnectedTo(out peer);
        Log.WriteFile("Preview: pin {0} info={1:X8} Render={2:X8} ConnectedTo={3:X8}", pinInfo.name, infoHr, renderHr, connectedHr);
        PreviewLog("pin " + pinInfo.name + " Render=" + renderHr.ToString("X8") + " ConnectedTo=" + connectedHr.ToString("X8"));
        if (peer != null) Release.ComObject(peer);
        if (pinInfo.filter != null) Release.ComObject(pinInfo.filter);''')
            text=text.replace('      _videoWin = _graphBuilder as IVideoWindow;', '      _videoWin = null;')
            text=text.replace('    public void Stop()\n    {','    public void Stop()\n    {\n      if (_display != null) { Release.ComObject(_display); _display = null; }')
            text=text.replace('    public void ResizeToParent()\n    {','''    public void ResizeToParent()
    {
      if (_display != null)
      {
        PreviewRect rect = new PreviewRect { right = _form.ClientSize.Width, bottom = _form.ClientSize.Height };
        PreviewLog("EVR SetVideoPosition=" + _display.SetVideoPosition(System.IntPtr.Zero, ref rect).ToString("X8"));
        return;
      }''')
            text=text.replace('      Release.ComObject(enumPins);','      Release.ComObject(enumPins);\n      Release.ComObject(previewRenderer);')
            text=text.replace('        _videoWin.put_Visible(OABool.True);','')
            text=text.replace('        _videoWin.put_Owner(form.Handle);','        Log.WriteFile("Preview: Owner={0:X8}", _videoWin.put_Owner(form.Handle));')
            text=text.replace('      hr = _mediaCtrl.Run();','      hr = _mediaCtrl.Run();\n      if (_videoWin != null) Log.WriteFile("Preview: Visible={0:X8}", _videoWin.put_Visible(OABool.True));')
            text=text.replace('      _videoWin.SetWindowPosition(_form.ClientRectangle.X','      if (_videoWin == null) return;\n      _videoWin.SetWindowPosition(_form.ClientRectangle.X')
        if rel=='Sections/TvRecording.cs':
            text=text.replace('InitializeComponent();','InitializeComponent(); tabControl1.TabPages.Remove(tpDiskQuota);')
            a=text.index('      int serverId = 1;',text.index('private static int GetServerId()'))
            b=text.index('\n    }',a)
            text=text[:a]+'''      IList<Server> servers = Server.ListAll();
      if (servers.Count != 1 || servers[0].HostName != "127.0.0.1")
        throw new InvalidOperationException("Missing KodiTV master.");
      return servers[0].IdServer;'''+text[b:]
        if rel=='Dialogs/FormEditChannel.cs':
            # Existing unsupported tuning details remain visible/deletable.
            # Never allow new ones or invoke a removed editor on an old row.
            for kind,form in ((0,'FormAnalogTuningDetail'),(5,'FormWebStreamTuningDetail'),(7,'FormDVBIPTuningDetail')):
                old='        case '+str(kind)+':\n          return new '+form+'();\n'
                if text.count(old)!=1: raise ValueError('Unexpected channel editor '+form)
                text=text.replace(old,'')
            text=text.replace('        if (form.ShowDialog(this) == DialogResult.OK)',
                              '        if (form != null && form.ShowDialog(this) == DialogResult.OK)')
            text=text.replace('        form.TuningDetail = tuningDetailToEdit;',
                              '        if (form == null) return;\n        form.TuningDetail = tuningDetailToEdit;')
            text=text.replace('          btnEditTuningDetail.Enabled = true;\n          menuButtonEdit.Enabled = true;',
                              '          int kind = _tuningDetails[mpListView1.SelectedIndices[0]].ChannelType;\n          btnEditTuningDetail.Enabled = menuButtonEdit.Enabled = kind >= 1 && kind <= 4;')
        if rel=='Dialogs/FormChooseTuningDetailType.cs':
            for button,kind in ((7,0),(6,7)):
                old='      if (mpRadioButton'+str(button)+'.Checked)\n      {\n        return '+str(kind)+';\n      }\n'
                if text.count(old)!=1: raise ValueError('Unexpected tuning chooser')
                text=text.replace(old,'')
        if rel=='Dialogs/FormChooseTuningDetailType.Designer.cs':
            # Remove the controls, not merely their visibility.
            import re
            text='\n'.join(line for line in text.split('\n') if not re.search(r'\bmpRadioButton[67]\b',line))
            old='      this.mpRadioButton5.AutoSize = true;'
            if old not in text: raise ValueError('Missing default digital option')
            text=text.replace(old,old+'\n      this.mpRadioButton5.Checked = true;\n      this.mpRadioButton5.TabStop = true;')
            for y in (43,66,89,112):
                text=text.replace('new System.Drawing.Point(7, '+str(y)+');','new System.Drawing.Point(7, '+str(y-23)+');')
            text=text.replace('new System.Drawing.Point(8, 158);','new System.Drawing.Point(8, 112);')
        if rel=='Sections/Project.cs':
            old='labelVersion2.Text = versionInfo.FileVersion +'
            if text.count(old)!=1: raise ValueError('Unexpected Setup version label')
            text=text.replace(old,'labelVersion2.Text = "1.39.0-1.0.8" +')
        if rel=='SettingsForm.cs':
            a=text.index('        bool isLocal = (server.HostName')
            b=text.index('        cardPage =',a)
            text=text[:a]+'''        bool isLocal = server.HostName == "127.0.0.1";
'''+text[b:]
            text=text.replace('MediaPortal - TV Server Configuration','MediaPortal PVR Standalone Client - Configuration')
            text=text.replace('Log.Error("Failed to startup cause of exception");\n        Log.Write(ex);','throw new InvalidOperationException("Setup failed: " + ex.Message, ex);')
            # SetupEntry has already selected and verified the private SQLite database.
            text=text[:text.index('      // Build options tree')]+text[text.index('      Project project ='):]
            text=text[:text.index('        foreach (Server server in dbsServers)')]+'''        if (dbsServers.Count != 1 || dbsServers[0].HostName != "127.0.0.1")
          throw new InvalidOperationException("Expected the local KodiTV server.");
        RemoteControl.HostName = "127.0.0.1";
        if (dbsServers[0].ReferringCard().Count > 0)
          RemoteControl.Instance.Type(((Card)dbsServers[0].ReferringCard()[0]).IdCard);

'''+text[text.index('        AddServerTvCards(servers, dbsServers, false);'):]
            text=text.replace('_pluginLoader.Load();','''_pluginLoader.Load();
        if (!_pluginLoader.Plugins.Exists(p => p.Name == "TVServerKodi"))
          throw new InvalidOperationException("TVServerKodi configuration plugin did not load.");''')
            # Legacy database rows are retained, but unsupported hardware
            # cannot create a configuration page or activate a capture graph.
            import re
            for kind in ('Analog','DvbIP','Unknown'):
                text,count=re.subn(r'(?m)^              case CardType\.'+kind+r':\n[\s\S]*?^                break;\n','',text)
                if count!=1: raise ValueError('Unexpected setup card case '+kind)
            for section in ('ThirdPartyChecks','StreamingServer'):
                text=text.replace('AddSection(new '+section+'());','')
        if rel in ('Sections/TestService.cs','Sections/TestChannels.cs'):
            # The one-argument constructor uses Dns.GetHostName(). Reading Type
            # then silently changes the shared remoting endpoint for all of setup.
            for arg in ('user','usersForCard[i]'):
                old='new VirtualCard('+arg+')'
                if text.count(old)!=1: raise ValueError('Unexpected card constructors in '+rel)
                text=text.replace(old,'new VirtualCard('+arg+', "127.0.0.1")')
            text=text.replace('new VirtualCard(usersForCard[i], RemoteControl.HostName)',
                              'new VirtualCard(usersForCard[i], "127.0.0.1")')
            if text.count('new VirtualCard(')!=text.count(', "127.0.0.1")'):
                raise ValueError('Check card destinations in '+rel)
            tick='    private void timer1_Tick(object sender, EventArgs e)'
            if text.count(tick)!=1: raise ValueError('Missing status timer in '+rel)
            text=text.replace(tick,'''    private bool pollingCards;
    private volatile string pollStage;
    private void timer1_Tick(object sender, EventArgs e)
    {
      if (pollingCards) return;
      pollingCards = true;
      try
      {
        pollStage = "starting";
        using (var watchdog = new System.Threading.Timer(delegate(object state) {
          KodiTV.FileLog.Write("Setup", GetType().Name + " status refresh exceeded 5s at " + pollStage, null);
        }, null, 5000, System.Threading.Timeout.Infinite))
        {
          RemoteControl.HostName = "127.0.0.1";
          RefreshLocalCards(sender, e);
        }
      }
      finally { pollingCards = false; }
    }

    private void RefreshLocalCards(object sender, EventArgs e)''')
            for token,stage in [('bool cardPresent =','presence'),('ColorLine(card, item);','usage'),
                                ('VirtualCard vcard = new VirtualCard(user,','type'),
                                ('IUser[] usersForCard =','users')]:
                text=text.replace('          '+token,'          pollStage = "card " + card.IdCard + " '+stage+'";\n          '+token)
            text=text.replace('      UpdateCardStatus();','      UpdateCardStatus();\n      pollStage = "channel details";')
        if rel=='Sections/TestService.cs':
            text=text[:text.index('    private void buttonRestart_Click')]+'''    private void buttonRestart_Click(object sender, EventArgs e) {}

'''+text[text.index('    private void mpButtonReGrabEpg_Click'):]
            text=text.replace('if (!buttonRestart.Visible)\n        buttonRestart.Visible = true;', '')
        if rel=='Sections/Servers.cs':
            # The original context menu re-enables the editor even if the button is hidden.
            a=text.index('    private void buttonDelete_Click')
            b=text.index('    private void mpListView1_SelectedIndexChanged',a)
            text=text[:a]+'''    private void buttonDelete_Click(object sender, EventArgs e) {}
    private void buttonMaster_Click(object sender, EventArgs e) {}
    private void buttonChooseIp_Click(object sender, EventArgs e) {}
'''+text[b:]
            text=text.replace('chooseIPForStreamingToolStripMenuItem.Enabled = true;', 'e.Cancel = true;')
            text=text.replace('InitializeComponent();','''InitializeComponent();
      buttonDelete.Visible = buttonChooseIp.Visible = buttonMaster.Visible = false;
      chooseIPForStreamingToolStripMenuItem.Enabled = false;''')
        if rel=='Sections/Plugins.cs':
            text=text.replace('      setting.Value = e.Item.Checked', '''      if (setting.Tag == "pluginTVServerKodi" && !e.Item.Checked)
      {
        _ignoreEvents = true;
        e.Item.Checked = true;
        _ignoreEvents = false;
        return;
      }
      setting.Value = e.Item.Checked''').replace('The activated plugins will be started after you restart the TVService manually','Reopen Standalone TV Configuration to start newly enabled plugins.')
        if rel=='Sections/TvTimeshifting.cs':
            text=text.replace('InitializeComponent();','''InitializeComponent();
      textBoxTimeShiftFolder.ReadOnly = true;
      buttonTimeShiftBrowse.Enabled = buttonSameTimeshiftFolder.Enabled = false;''')
        if rel=='PluginLoader.cs':
            text=text.replace('CompatibilityManager.IsPluginCompatible(t)','CompatibilityManager.IsPluginCompatible(t, true)')
        dest=out/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_text(text,encoding='utf-8-sig')
        files.append(dest)
    for p in omitted:
        if any((out/(p+ext)).exists() for ext in ('.cs','.Designer.cs','.resx')):
            raise ValueError('Discontinued setup source present: '+p)
    return files,resources
