"""Build the original TVE3 configuration UI with KodiTV startup and no service installer."""
from pathlib import Path
import hashlib, subprocess, xml.etree.ElementTree as ET
import dnfile

def prepare_setup(repo, mp2, out):
    binary=mp2/'Plugins/SlimTv.Service3/SetupTv.exe'
    if hashlib.sha256(binary.read_bytes()).hexdigest()!='fe83cfc2c9259b5d33971082f300e5d139e974eca3a5fe44e7fc9cdf5fffa12f':
        raise ValueError('Expected the MP2.5 SetupTv.exe resource assembly')
    # Recover only compiled WinForms resources from the installed, pinned build.
    pe=dnfile.dnPE(str(binary))
    resources=[]
    out.mkdir()
    for item in pe.net.mdtables.ManifestResource:
        name=str(item.Name)
        if not name.startswith('SetupTv.') or not name.endswith('.resources'): continue
        data=pe.get_data(pe.net.struct.ResourcesRva+item.Offset,4)
        size=int.from_bytes(data,'little')
        path=out/name
        path.write_bytes(pe.get_data(pe.net.struct.ResourcesRva+item.Offset+4,size))
        resources.append('-resource:'+str(path)+','+name)
    if not (out/'SetupTv.Properties.Resources.resources').exists(): raise ValueError('Missing UI resources')
    src=repo/'TvEngine3/TVLibrary/SetupTv'
    resources.append('-win32icon:'+str(src/'images/icon.mpConfig.ico'))
    files=[Path(__file__).with_name('SetupEntry.cs').resolve()]
    files.append(Path(__file__).with_name('LocalNetwork.cs').resolve())
    info=out/'SolutionInfo.cs'
    info.write_bytes(subprocess.check_output(['git','-C',str(repo),'show','HEAD:Common-MP-TVE3/SolutionInfo.cs']))
    files.append(info)
    paths={str(p.relative_to(src).as_posix()).lower():p for p in src.rglob("*.cs")}
    for node in ET.parse(src/'SetupTv.csproj').iterfind('.//{*}Compile'):
        rel=node.attrib['Include'].replace(chr(92),'/')
        if rel.startswith('../') or rel in ('Startup.cs','ServiceHelper.cs','SetupDatabaseForm.cs','SetupDatabaseForm.Designer.cs'): continue
        text=paths[rel.lower()].read_text(encoding='utf-8-sig').replace('PathManager.GetDataPath','KodiTV.Paths.Root')
        if rel in ('Sections/ScanSettings.cs','Util.cs'):
            from backports import upstream
            text=upstream(repo,'SetupTv/'+rel).replace('PathManager.GetDataPath','KodiTV.Paths.Root').replace('restart the TVService manually','restart KodiTV')
        if rel=='Sections/TvRecording.cs':
            text=text.replace('InitializeComponent();','InitializeComponent(); tabControl1.TabPages.Remove(tpDiskQuota);')
            a=text.index('      int serverId = 1;',text.index('private static int GetServerId()'))
            b=text.index('\n    }',a)
            text=text[:a]+'''      IList<Server> servers = Server.ListAll();
      if (servers.Count != 1 || servers[0].HostName != "127.0.0.1")
        throw new InvalidOperationException("Missing KodiTV master.");
      return servers[0].IdServer;'''+text[b:]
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
            for section in ('ThirdPartyChecks',):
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
        if rel=='Sections/StreamingServer.cs':
            a=text.index('      string ourServerName')
            b=text.index('      if (_ourServer.RtspPort',a)
            text=text[:a]+'''      IpAddressComboBox.Items.Clear();
      IpAddressComboBox.Items.Add(new IpAddressOption("Local (127.0.0.1)", "127.0.0.1"));
      IpAddressComboBox.SelectedIndex = 0;
      IpAddressComboBox.Enabled = false;
'''+text[b:]
            a=text.index('        bool needRestart = false;')
            b=text.index('    private void timer1_Tick',a)
            text=text[:a]+'''        if (_ourServer.RtspPort == newRtspPort) return;
        if (newRtspPort < 1 || newRtspPort == 31456 ||
            newRtspPort.ToString() == new TvBusinessLayer().GetSetting("TVServerKodi.port","9596").Value)
        {
          MessageBox.Show("Choose a different RTSP port. The original settings have been retained.");
          return;
        }
        _ourServer.RtspPort = newRtspPort;
        _ourServer.Persist();
        MessageBox.Show("RTSP changes take effect when KodiTV next starts.");
      }
    }

'''+text[b:]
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
    return files,resources
