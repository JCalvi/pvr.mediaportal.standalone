"""Prepare a separate KodiTV build of MediaPortal's GPL TV service."""
from pathlib import Path
import shutil, subprocess, sys, re

def prepare(repo, out):
    if subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip() != 'd1f11e283bd918521b1613b3488fe417fa2e5157':
        raise ValueError('Use a clean MediaPortal-1 Release_1.39.0 checkout')
    src=repo/'TvEngine3/TVLibrary/TvService'
    shutil.copytree(src,out,ignore=shutil.ignore_patterns('bin','obj'))
    (out/'SolutionInfo.cs').write_bytes(subprocess.check_output(['git','-C',str(repo),'show','HEAD:Common-MP-TVE3/SolutionInfo.cs']))
    def change(file,old,new):
        path=out/file
        text=path.read_text(encoding='utf-8-sig')
        if text.count(old)!=1: raise ValueError(old)
        path.write_text(text.replace(old,new), encoding='utf-8-sig')
    # Retain the thumbnail folder and settings types for recording management.
    # Generating previews requires an external ffmpeg.exe absent from KodiTV.
    thumbs=subprocess.check_output(['git','-C',str(repo),'show',
        'HEAD:TvEngine3/TVLibrary/TvThumbnails/Thumbs.cs']).decode('utf-8-sig')
    (out/'Thumbs.cs').write_text(thumbs.replace('PathManager.GetDataPath',
        'Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MPStandalone")'),encoding='utf-8-sig')
    change('TVController.cs','private ThumbProcessor _thumbProcessor;', '')
    change('TVController.cs','_thumbProcessor = new ThumbProcessor();','')
    change('TVController.cs','_thumbProcessor.Start();','')
    path=out/'TVController.cs'
    service=path.read_text(encoding='utf-8-sig')
    a=service.index('//stop the thumbnail processor')
    b=service.index('//stop the recording scheduler',a)
    service=service[:a]+service[b:]
    service=service.replace('_thumbProcessor.GetThumbnailFolder()', 'Thumbs.ThumbnailFolder')
    if '_thumbProcessor' in service: raise ValueError('Unexpected preview processor dependency')
    path.write_text(service,encoding='utf-8-sig')
    # Keep Windows tuner detection and device arrival/removal. The stock
    # detector also starts SSDP and an HTTP callback server for network OCUR.
    detector=subprocess.check_output(['git','-C',str(repo),'show',
        'HEAD:TvEngine3/TVLibrary/TVLibrary/Implementations/DeviceDetector.cs']).decode('utf-8-sig').replace('\r','')
    def omit(s,first,last):
        a=s.index(first)
        return s[:a]+s[s.index(last,a):]
    detector=omit(detector,'// Used for detecting and communicating with UPnP','// Used for detecting and communicating with devices')
    detector=omit(detector,'// Setup UPnP device detection.', '// Setup other (BDA')
    detector=omit(detector,'// Start detecting UPnP devices.', '\n    }')
    detector=omit(detector,'#region UPnP device detection','#region hardware specific functions')
    detector='\n'.join(line for line in detector.splitlines() if not line.startswith(('using UPnP.', 'using TvLibrary.Implementations.Dri;', 'using TvLibrary.Implementations.Analog;')) and
        not any(call in line for call in ('_knownUpnpDevices.Clear()', '_upnpAgent.Close()', '_upnpControlPoint.Close()')))
    if 'upnp' in detector.lower() or 'SSDP' in detector: raise ValueError('Unexpected network tuner reference')
    # Remove the synthetic internet-radio tuner from discovery and disposal.
    for old in (
        'using TvLibrary.Implementations.RadioWebStream;\n',
        '    private RadioWebStreamCard _rwsTuner = new RadioWebStreamCard();    // Always one RWS "tuner".\n',
        '      _deviceEventListener.OnDeviceAdded(_rwsTuner);\n',
        '        _knownBdaWdmDevices.Add(_rwsTuner.DevicePath);\n',
        '      if (_rwsTuner != null)\n      {\n        _rwsTuner.Dispose();\n        _rwsTuner = null;\n      }\n',
    ):
        if detector.count(old)!=1: raise ValueError('Unexpected internet radio detector source: '+old)
        detector=detector.replace(old,'')
    if '_rwsTuner' in detector or 'RadioWebStreamCard' in detector:
        raise ValueError('Internet radio detector reference remains')
    # Only digital broadcast tuners. Keep the legacy B2C2 DVB-S device.
    for method in ('DetectSupportedAmKsCrossbarDevices','DetectSupportedAmKsTvTunerDevices'):
        call='        '+method+'(ref previouslyKnownDevices, ref _knownBdaWdmDevices);'
        if detector.count(call)!=1: raise ValueError('Unexpected tuner detection call '+method)
        detector=detector.replace(call,'')
    a=detector.index('      TvBusinessLayer layer = new TvBusinessLayer();',detector.index('private void DetectSupportedLegacyAmFilterDevices'))
    b=detector.index('      DsDevice[] connectedDevices',a)
    detector=detector[:a]+detector[b:]
    a=detector.index('        else if (name.Equals("Elecard NWSource-Plus"))')
    b=detector.index('\n      }\n    }',a)
    detector=detector[:a]+detector[b:]
    a=detector.index('    private void DetectSupportedAmKsCrossbarDevices')
    b=detector.index('    private void DetectSupportedBdaSourceDevices',a)
    detector=detector[:a]+detector[b:]
    detector=detector.replace('DeviceDetector','LocalDeviceDetector').replace('PathManager.GetDataPath','(string)AppDomain.CurrentDomain.GetData("KodiTV.DataPath")')
    (out/'LocalDeviceDetector.cs').write_text(detector,encoding='utf-8-sig')
    change('TVController.cs','private DeviceDetector _deviceDetector;', 'private LocalDeviceDetector _deviceDetector;')
    change('TVController.cs','new DeviceDetector(this)', 'new LocalDeviceDetector(this)')
    # No remoting channel, object activation or callback listener. Code in the
    # host uses the actual controller; the separate configuration process uses IPC.
    service=out/'Service1.cs'
    text=service.read_text(encoding='utf-8-sig')
    a=text.index('      // setup the remoting channels')
    b=text.index('\n    }\n',a)
    text=text[:a]+text[b:]
    a=text.index('    private void StartRemoting()')
    b=text.index('    #endregion',a)
    text=text[:a]+'''    private PipeControllerServer _pipe;
    private void StartRemoting()
    {
      _pipe = new PipeControllerServer(_controller);
    }

    private void StopRemoting()
    {
      if (_pipe != null) { _pipe.Dispose(); _pipe = null; }
      RemoteControl.AttachLocal(null);
    }

'''+text[b:]
    text=text.replace('using System.Runtime.Remoting;','')
    # Rename the surviving named-pipe lifecycle methods, not just their implementations.
    text=text.replace('StartRemoting()', 'StartControllerPipe()').replace('StopRemoting()', 'StopControllerPipe()')
    text=text.replace('_controller.Init();','RemoteControl.AttachLocal(_controller);\n          _controller.Init();')
    service.write_text(text,encoding='utf-8-sig')
    path=out/'TVController.cs'
    text=path.read_text(encoding='utf-8-sig')
    text=text.replace('TVController : MarshalByRefObject, IController','TVController : IController')
    text=text.replace('using TvLibrary.Implementations.Analog;\n','')
    a=text.index('    #region MarshalByRefObject overrides')
    b=text.index('    #endregion',a)+len('    #endregion')
    text=text[:a]+text[b:]
    path.write_text(text,encoding='utf-8-sig')
    # Never announce a healthy backend if TVE3 exhausted its retries.
    change('TVController.cs',r'Log.Write("TvControllerException: {0}\r\n{1}", ex.ToString(), ex.StackTrace);',
           'Log.Error("TV controller initialization failed: {0}", ex.ToString());')
    change('TVController.cs','Log.Info("Controller: Failed to initialize TVServer");',
           'throw new InvalidOperationException("TV controller initialization failed after retries. Check KodiTV.log.");')

    import backports
    backports.service(repo,out)
    # Upstream 1.39 already includes MSG.lPrivate; do not append it twice.
    # Embedded TVE3 must compare plugin requirements to TvService, not the host.
    # Match the MP2 service calling convention. The compatibility check stays enabled.
    change('PluginLoader.cs','CompatibilityManager.IsPluginCompatible(t)',
           'CompatibilityManager.IsPluginCompatible(t, true)')
    change('PluginLoader.cs','System.IO.Directory.GetFiles("plugins", "*.dll")',
           'new[] { System.IO.Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Plugins", "TVServerKodi.dll"), System.IO.Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Plugins", "XmlTvImport.dll") }')
    shutil.copyfile(Path(__file__).with_name('LocalNetwork.cs'),out/'LocalNetwork.cs')
    # One local master. Never follow a card or recording to a network controller.
    for path in out.rglob('*.cs'):
        text=path.read_text(encoding='utf-8-sig')
        fixed=text.replace('new VirtualCard(user)', 'new VirtualCard(user, "127.0.0.1")')
        fixed=fixed.replace('card.RemoteServer = Dns.GetHostName();','card.RemoteServer = "127.0.0.1";')
        fixed=re.sub(r'RemoteControl\.HostName = [^;\n]+\.ReferencedServer\(\)\.HostName;',
                     'RemoteControl.HostName = "127.0.0.1";',fixed)
        if fixed!=text: path.write_text(fixed,encoding='utf-8-sig')
    path=out/'TVController.cs'
    text=path.read_text(encoding='utf-8-sig')
    a=text.index('      if (hostName == "127.0.0.1")')
    b=text.index('\n    }',a)
    text=text[:a]+'      return hostName == "127.0.0.1";'+text[b:]
    # Host has already normalised the database to one local server. Do not discover or create slaves.
    a=text.index('        // find ourself')
    b=text.index('        _maxFreeCardsToTry',a)
    text=text[:a]+'''        if (servers.Count != 1 || servers[0].HostName != "127.0.0.1" || !servers[0].IsMaster)
          throw new InvalidOperationException("Expected exactly one local standalone TV server.");
        _ourServer = servers[0];
        _isMaster = true;

'''+text[b:]
    a=text.index('        //log all local ip')
    b=text.index('        //get all registered servers',a)
    text=text[:a]+text[b:]
    a=text.index('        string localHostName = Dns.GetHostName();')
    b=text.index('          if (ipaddress.AddressFamily',a)
    text=text[:a]+'''        foreach (IPAddress ipaddress in KodiTV.LocalNetwork.StreamingAddresses())
        {
'''+text[b:]
    path.write_text(text.replace('Dns.GetHostName()', '"127.0.0.1"'),encoding='utf-8-sig')
    change('TVController.cs','string ConnectionLog = connectionString.Remove(connectionString.IndexOf(@"Password=") + 8);','string ConnectionLog = "[local]";')
    change('Service1.cs','private EventWaitHandle _InitializedEvent;', '''private EventWaitHandle _InitializedEvent;
    public EventWaitHandle InitializedEvent { get { return _InitializedEvent; } }
    private readonly ManualResetEvent _stopRequested = new ManualResetEvent(false);
    public bool RecordingActive() { return _controller != null && _controller.IsAnyCardRecording(); }
    public void RequestStop() { _stopRequested.Set(); }''')
    change('Service1.cs','''// Wait for termination
          while (true)
          {
            Thread.Sleep(1000);
          }''','''// Return through finally and OnStop when the KodiTV host signals exit.
          _stopRequested.WaitOne();''')
    change('TVController.cs','dbSettings = _layer.AddCard(device.Name, device.DevicePath, _ourServer);','''dbSettings = _layer.AddCard(device.Name, device.DevicePath, _ourServer);
        dbSettings.TimeShiftFolder = (string)AppDomain.CurrentDomain.GetData("KodiTV.Buffer");
        dbSettings.RecordingFolder = (string)AppDomain.CurrentDomain.GetData("KodiTV.Recordings");
        dbSettings.Persist();''')
    # Direct-file backend: retain legacy controller interface signatures for
    # IPC/database compatibility, but never instantiate a streaming server.
    path=out/'TVController.cs'
    text=path.read_text(encoding='utf-8-sig')
    def remove_block(source, marker):
        start=source.index(marker)
        opening=source.index('{',start)
        end=opening+1
        depth=1
        while depth:
            if source[end]=='{': depth+=1
            elif source[end]=='}': depth-=1
            end+=1
        return source[:start]+source[end:]
    for marker in ('        //stop the RTSP streamer server',
                   '        if (result == TvResult.Succeeded)\n        {\n          if (!isTimeShifting)'):
        text=remove_block(text,marker)
    a=text.index('        bool isTimeShifting;')
    b=text.index('        TvResult result =',a)
    text=text[:a]+text[b:]
    text=re.sub(r'(?m)^[ \t]*[^\n]*_streamer\.(?:Remove|RemoveFile)\([^\n]*\n','',text)
    for old in ('    private RtspStreaming _streamer;',
                '        _streamer = new RtspStreaming(_ourServer.HostName, _ourServer.RtspPort);'):
        if text.count(old)!=1: raise ValueError('Unexpected streaming controller: '+old)
        text=text.replace(old,'')
    for signature,body in (
        ('public string GetStreamingUrl(IUser user)', 'return "";'),
        ('public string GetRecordingUrl(int idRecording)', 'return "";'),
        ('public string GetUrlForFile(string fileName)', 'return "";'),
        ('public int StreamingPort', 'get { return 0; }'),
        ('public List<RtspClient> StreamingClients', 'get { return new List<RtspClient>(); }'),
        ('public int ActiveStreams', 'get { return 0; }'),
        ('public byte[] GetRecordingThumbnail(string thumbnailFilename)', 'return Array.Empty<byte>();'),
    ):
        pos=text.index(signature)
        text=remove_block(text,signature)
        text=text[:pos]+signature+' { '+body+' }'+text[pos:]
    # The legacy interface DTO lives in TvLibrary.Interfaces, not the removed server.
    text=text.replace('List<RtspClient>', 'List<TvLibrary.Streaming.RtspClient>')
    text=text.replace('RtspStreaming.DefaultPort','554')
    text=text.replace('        Log.Info("Controller: setup streaming");','')
    # SCM installer and designer files are never compiled; remove them from the prepared tree.
    for obsolete in ('ProjectInstaller.cs','ProjectInstaller.Designer.cs','Service1.Designer.cs'):
        (out/obsolete).unlink(missing_ok=True)
    text=text.replace('using TvLibrary.Streaming;\n','')
    if '_streamer' in text: raise ValueError('Remaining streaming controller reference')
    path.write_text(text.replace('PathManager.GetDataPath','(string)AppDomain.CurrentDomain.GetData("KodiTV.DataPath")'),encoding='utf-8-sig')
if __name__=='__main__': prepare(Path(sys.argv[1]),Path(sys.argv[2]))
