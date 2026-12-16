"""Targeted source adaptations for the net10.0-windows candidate.

Only applied to generated source copies; the pinned original source and the
stable .NET Framework release are unchanged. Unsupported features are not
silently replaced with no-op implementations.
"""
import re
from pathlib import Path

def between(s,a,b,new):
    start=s.index(a)
    end=s.index(b,start)
    return s[:start]+new+s[end:]

def port_source(path,text,assembly):
    name=Path(path).name
    if name=='ModernRuntime.cs': return text
    # The modern runtime uses the same private config but does not mutate the
    # ConfigurationManager cache, which may be read-only.
    text=re.sub(r'\b(?:System\.Configuration\.)?(?:ConfigurationManager|ConfigurationSettings)\.AppSettings\b',
                'MPStandalone.Runtime.Settings.AppSettings',text)
    text=text.replace('AppDomain.CurrentDomain.SetupInformation.ConfigurationFile',
                      'MPStandalone.Runtime.Settings.ConfigurationFile')
    text=text.replace('AppDomain.CurrentDomain.SetupInformation.ApplicationBase','AppContext.BaseDirectory')
    text=text.replace('using System.Runtime.Remoting;','')
    text=text.replace('using System.ServiceProcess;','')
    text=text.replace('using System.Security.Permissions;','')
    # Code Access Security is not enforced on modern .NET. Do not carry
    # obsolete declarative CAS metadata; actual Windows ACLs remain intact.
    text=re.sub(r'(?m)^[ \t]*\[(?:assembly:\s*)?SecurityPermission\([^\n]*\)\][ \t]*\n','',text)
    if assembly in ('TvService','MPStandalone.Setup') and name=='Util.cs':
        if 'public static long GetDiskSize(string drive)' in text:
            text=between(text,'    public static long GetDiskSize(string drive)',
                         '    public static string GetSize(','''    public static long GetDiskSize(string drive)
    {
      try { return new System.IO.DriveInfo(drive[0]+":\\\\").TotalSize; }
      catch (Exception) { return -1; }
    }

''')
            text=text.replace('using System.Management;','')
    if assembly=='TVLibrary' and name in ('DigitalDevices.cs','DigitalEveryWhere.cs','Twinhan.cs'):
        # Existing CI poll loops already observe StopThread. Publish the
        # stop request and wait for completion before freeing driver memory.
        text=text.replace('private bool StopThread;','private volatile bool StopThread;')
        stop='''      StopThread = true;
      Thread worker = CiMenuThread;
      if (worker != null)
      {
        if (worker == Thread.CurrentThread || !worker.Join(5000))
          throw new TimeoutException("CI worker did not stop; refusing to free active driver resources.");
        CiMenuThread = null;
      }'''
        # A terminated worker requires no abort; it is safe to replace.
        old='''      if (CiMenuThread != null && !CiMenuThread.IsAlive)
      {
        CiMenuThread.Abort();
        CiMenuThread = null;
      }'''
        new=old.replace('        CiMenuThread.Abort();\n','')
        if text.count(old)!=1: raise ValueError('Unexpected CI restart '+name)
        text=text.replace(old,new)
        old='''      if (CiMenuThread != null)
      {
        CiMenuThread.Abort();
        CiMenuThread = null;
      }'''
        if name!='Twinhan.cs':
            if text.count(old)!=1: raise ValueError('Unexpected CI stop '+name)
            text=text.replace(old,stop)
        old='''      if (CiMenuThread != null)
      {
        try
        {
          CiMenuThread.Abort();
        }
        catch {}
      }'''
        if name!='DigitalDevices.cs':
            # 1.39.0 Twinhan formats the empty catch as `catch { }`.
            if name=='Twinhan.cs' and text.count(old)==0:
                old=old.replace('catch {}','catch { }')
            if text.count(old)!=1: raise ValueError('Unexpected CI disposal '+name)
            text=text.replace(old,stop if name=='Twinhan.cs' else '      StopCiHandlerThread();')
        text=text.replace('catch (ThreadAbortException) {}','')
        if '.Abort()' in text: raise ValueError('Remaining CI abort '+name)
    if assembly=='TVLibrary' and name=='TurboSight.cs':
        text=text.replace('private bool _stopMmiHandlerThread;','private volatile bool _stopMmiHandlerThread;')
        text=text.replace('TvLibrary.Log.Log.Debug("Turbosight: aborting old MMI handler thread");','TvLibrary.Log.Log.Debug("Turbosight: discarding completed MMI handler thread");')
        text=text.replace('                this._mmiHandlerThread.Abort();\n','')
        old='''            if (_mmiHandlerThread != null && _mmiHandlerThread.IsAlive)
            {
                _stopMmiHandlerThread = true;
                // In the worst case scenario it should take approximately
                // twice the thread sleep time to cleanly stop the thread.
                _mmiHandlerThread.Join(MmiHandlerThreadSleepTime * 2);
                if (_mmiHandlerThread.IsAlive)
                {
                    TvLibrary.Log.Log.Debug("Turbosight: warning, failed to join MMI handler thread => aborting thread");
                    _mmiHandlerThread.Abort();
                }
                _mmiHandlerThread = null;
            }'''
        new='''            _stopMmiHandlerThread = true;
            Thread worker = _mmiHandlerThread;
            if (worker != null)
            {
                if (worker == Thread.CurrentThread || !worker.Join(5000))
                    throw new TimeoutException("Turbosight MMI worker did not stop; refusing to free active driver resources.");
                _mmiHandlerThread = null;
            }'''
        if text.count(old)!=1: raise ValueError('Unexpected Turbosight CI stop')
        text=text.replace(old,new)
        text=re.sub(r'(?m)^[ \t]*catch \(ThreadAbortException\)\n[ \t]*\{\n[ \t]*\}\n','',text)
        old='''                if (this._mmiHandlerThread != null)
                {
                    this._stopMmiHandlerThread = true;
                    Thread.Sleep(0xbb8);
                }
                this.CloseCi();'''
        if text.count(old)!=1: raise ValueError('Unexpected Turbosight disposal')
        text=text.replace(old,'                this.CloseCi();')
        if '.Abort()' in text: raise ValueError('Remaining Turbosight abort')
    if name in ('DeviceDetector.cs','LocalDeviceDetector.cs'):
        # Keep the hash algorithm (persistent device identity), but avoid the
        # obsolete implementation class and dispose the provider.
        text=text.replace('new SHA1Managed().ComputeHash(data)','SHA1.HashData(data)')
    if assembly=='TvLibrary.Interfaces' and name=='DvbConditionalAccess.cs':
        # The MMI protocol counts bytes, not UTF-16 code units. Match the
        # existing ASCII decoder for CAM enquiries and preserve length fields.
        old='char[] answerChars = answer.ToCharArray();'
        if text.count(old)!=1: raise ValueError('Unexpected CAM answer encoding')
        text=text.replace(old,'byte[] answerChars = System.Text.Encoding.ASCII.GetBytes(answer);')
    if assembly=='TVLibrary' and name=='TechnoTrendAPI.cs':
        old='csInfo->pMenuTitleString != null'
        if text.count(old)!=1: raise ValueError('Unexpected TechnoTrend title pointer')
        text=text.replace(old,'csInfo->pMenuTitleString != IntPtr.Zero')
        # The vendor DLL is optional. Never close an unopened or already closed device.
        old='private IntPtr m_hBdaApi;'
        if text.count(old)!=1: raise ValueError('Unexpected TT handle')
        text=text.replace(old,'private IntPtr m_hBdaApi = new IntPtr(-1);\n    private bool disposed;')
        old='      // detect card type\n      DetectCardType();'
        if text.count(old)!=1: raise ValueError('Unexpected TT probe')
        text=text.replace(old,'      m_deviceType = TTApiDeviceCat.UNKNOWN;\n'+old)
        old='      // OpenCI\n      OpenCI();'
        if text.count(old)!=1: raise ValueError('Unexpected TT open')
        text=text.replace(old,'''      try { OpenCI(); }
      catch (Exception ex) when (ex is DllNotFoundException || ex is BadImageFormatException || ex is EntryPointNotFoundException)
      {
        Log.Log.Debug("TechnoTrend: optional x64 driver API unavailable: {0}", ex.Message);
        CloseCI();
        m_deviceType = TTApiDeviceCat.UNKNOWN;
      }''')
        old='      m_hBdaApi = bdaapiOpenHWIdx(m_deviceType, m_deviceID);'
        if text.count(old)!=1: raise ValueError('Unexpected TT open handle')
        text=text.replace(old,'      if (disposed || m_deviceType == TTApiDeviceCat.UNKNOWN || m_hBdaApi != new IntPtr(-1)) return;\n'+old)
        a=text.index('    public void CloseCI()')
        b=text.index('    /// <summary>',a)
        text=text[:a]+'''    public void CloseCI()
    {
      if (m_hBdaApi == new IntPtr(-1)) return;
      try
      {
        try
        {
          if (m_ciSlotAvailable) bdaapiCloseCI(m_hBdaApi);
        }
        finally { bdaapiClose(m_hBdaApi); }
      }
      catch (Exception ex) when (ex is DllNotFoundException || ex is BadImageFormatException || ex is EntryPointNotFoundException)
      {
        Log.Log.Debug("TechnoTrend: optional driver cleanup unavailable: {0}", ex.Message);
      }
      finally
      {
        m_hBdaApi = new IntPtr(-1);
        m_ciSlotAvailable = false;
        m_slotStatus = TTCiSlotStatus.SlotUnknownState;
      }
    }

'''+text[b:]
        old='      CloseCI();\n      Marshal.FreeCoTaskMem(ptrPmt);\n      Marshal.FreeCoTaskMem(_ptrDataInstance);'
        if text.count(old)!=1: raise ValueError('Unexpected TT dispose')
        text=text.replace(old,'''      if (disposed) return;
      disposed = true;
      try { CloseCI(); }
      finally
      {
        Marshal.FreeCoTaskMem(ptrPmt);
        Marshal.FreeCoTaskMem(_ptrDataInstance);
      }''')
    if assembly=='TVLibrary' and name=='FileAccess.cs':
        # Preserve Windows ACL semantics using the modern FileInfo APIs.
        text,count_get=re.subn(r'(?<![\w.])(?:global::)?(?:System\.IO\.)?File\.GetAccessControl\(([^,()]+)\)',r'global::System.IO.FileSystemAclExtensions.GetAccessControl(new global::System.IO.FileInfo(\1))',text)
        text,count_set=re.subn(r'(?<![\w.])(?:global::)?(?:System\.IO\.)?File\.SetAccessControl\(([^,()]+),\s*([^,()]+)\)',r'global::System.IO.FileSystemAclExtensions.SetAccessControl(new global::System.IO.FileInfo(\1), \2)',text)
        if count_get!=1 or count_set!=1: raise ValueError('Unexpected legacy FileAccess ACL calls')
    if assembly=='TvLibrary.Utils' and name=='OSInfo.cs':
        # The diagnostic timestamp is UTC (as documented by its producer).
        old='TimeZone.CurrentTimeZone.ToLocalTime(dt)'
        if text.count(old)!=1: raise ValueError('Unexpected update timestamp')
        text=text.replace(old,'TimeZoneInfo.ConvertTimeFromUtc(DateTime.SpecifyKind(dt, DateTimeKind.Utc), TimeZoneInfo.Local)')
    if name=='WorldTimeZone.cs':
        # All seven instance members are implemented by this class itself.
        # Keep its historical conversion rules, but use the modern local zone.
        old='public class WorldTimeZone : TimeZone'
        if text.count(old)!=1 or text.count('public override ')!=7:
            raise ValueError('Unexpected WorldTimeZone implementation')
        text=text.replace(old,'public class WorldTimeZone')
        text=text.replace('public override ','public ')
        text=text.replace('CurrentTimeZone.', 'System.TimeZoneInfo.Local.')
    if assembly=='Gentle.Common' and name=='GentleException.cs':
        # Standalone IPC transports error messages, not formatter-serialized exceptions.
        text=text.replace('using System.Runtime.Serialization;\n','').replace('\t[Serializable]\n','')
        text=between(text,'\t\t/// <summary>\n\t\t/// Deserialization constructor','\t\t/// <summary>\n\t\t/// The Error enum','\t\t#endregion\n\n')
    if assembly=='MPStandalone.Setup' and name=='CardDvbS.cs':
        old='HttpWebRequest request = (HttpWebRequest)WebRequest.Create(satUrl);\n          request.ReadWriteTimeout = 30 * 1000; //thirty secs timeout\n          request.Proxy.Credentials = CredentialCache.DefaultCredentials;'
        if text.count(old)!=2: raise ValueError('Unexpected satellite download requests')
        text=text.replace(old,'')
        old='using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())'
        if text.count(old)!=2: raise ValueError('Unexpected satellite download responses')
        text=text.replace(old,'''using (var handler = new System.Net.Http.HttpClientHandler { DefaultProxyCredentials = CredentialCache.DefaultCredentials })
          using (var client = new System.Net.Http.HttpClient(handler) { Timeout = TimeSpan.FromSeconds(30) })
          using (var response = client.GetAsync(satUrl).GetAwaiter().GetResult())''')
        text=text.replace('response.GetResponseStream()', 'response.Content.ReadAsStream()')
        text=text.replace('            item.Text = itemLine + " saving...";','            response.EnsureSuccessStatusCode();\n            item.Text = itemLine + " saving...";')
        text=text.replace('catch (WebException WebEx)','catch (System.Net.Http.HttpRequestException WebEx)')
        text=text.replace('WebEx.Status != WebExceptionStatus.ProtocolError','!WebEx.StatusCode.HasValue')
    if name=='AsyncGetRequest.cs':
        start=text.index('      HttpWebRequest request = null;')
        end=text.rindex('\n    }')
        text=text[:start]+'''      List<string> responseStrings = new List<string>();
      HttpStatusCode responseCode;
      try
      {
        if (delayMSecs > 0) Thread.Sleep(delayMSecs);
        using (var handler = new System.Net.Http.HttpClientHandler { DefaultProxyCredentials = CredentialCache.DefaultCredentials })
        using (var client = new System.Net.Http.HttpClient(handler))
        {
          client.DefaultRequestHeaders.TryAddWithoutValidation("User-Agent", DefaultUserAgent);
          using (var response = client.GetAsync(targetURL).GetAwaiter().GetResult())
          {
            response.EnsureSuccessStatusCode();
            responseCode = response.StatusCode;
            using (var reader = new StreamReader(response.Content.ReadAsStream()))
            {
              string line;
              while ((line = reader.ReadLine()) != null) responseStrings.Add(line);
            }
          }
        }
      }
      catch (Exception ex)
      {
        if (workerError != null) workerError(targetURL, ex);
        return;
      }
      if (workerFinished != null) workerFinished(responseStrings, responseCode, targetURL);'''+text[end:]
    if name=='TvCardDvbSS2.cs':
        # Use the inherited filter field so base graph teardown releases it.
        old='    private IBaseFilter _infTeeMain;\n'
        if text.count(old)!=1: raise ValueError('Unexpected SS2 tee field')
        text=text.replace(old,'')
    if name=='TunerPbdaCableCard.cs':
        # Explicitly retain the existing derived cleanup dispatch.
        old='protected void Decompose()'
        if text.count(old)!=1: raise ValueError('Unexpected PBDA cleanup')
        text=text.replace(old,'protected new void Decompose()')
    if name=='Twinhan.cs':
        # Native code populates this inline string via the marshaler.
        # A constructor also defines the default for managed-created items.
        old='[MarshalAs(UnmanagedType.ByValTStr, SizeConst = 42)] public String MenuItem;'
        if text.count(old)!=1: raise ValueError('Unexpected Twinhan menu item')
        text=text.replace(old,old+'\n      public MMIItem() { MenuItem = null; }')
    if name=='HTTPTransaction.cs':
        # Preserve one explicit redirect, per-request cookies, origin credentials
        # for GET only, proxy credentials, and the existing statistics callback.
        text=text.replace('    private HttpWebResponse _response;\n','')
        text=text.replace('    private int blockSize = 8196;\n','')
        start=text.index('      ArrayList Blocks = new ArrayList();')
        end=text.index('      // Collect sits statistics',start)
        text=text[:start]+'''      DateTime startTime = DateTime.Now;
      if (pageRequest.Delay > 0) Thread.Sleep(pageRequest.Delay);
      string agent = string.IsNullOrEmpty(pageRequest.UserAgent) ? _agent : pageRequest.UserAgent;
      Uri pageUri = pageRequest.Uri;
      try
      {
        var cookies = new CookieContainer();
        if (pageRequest.Cookies != string.Empty)
        {
          foreach (string cookie in pageRequest.Cookies.Split(';'))
          {
            string[] parts = cookie.Split(new char[] {'='}, 2);
            if (parts.Length == 2)
            {
              if (_cookies == null) _cookies = new CookieCollection();
              _cookies.Add(new Cookie(parts[0], parts[1], "/", pageUri.Host));
            }
          }
        }
        if (_cookies != null) cookies.Add(_cookies);
        bool get = pageRequest.PostQuery == string.Empty;
        using (var handler = new System.Net.Http.HttpClientHandler {
          AllowAutoRedirect = false, CookieContainer = cookies,
          DefaultProxyCredentials = CredentialCache.DefaultCredentials,
          Credentials = get && _auth != null ? _auth.Get(pageUri.Host) : null })
        using (var client = new System.Net.Http.HttpClient(handler))
        using (var request = new System.Net.Http.HttpRequestMessage(
          get ? System.Net.Http.HttpMethod.Get : System.Net.Http.HttpMethod.Post, pageUri))
        {
          request.Headers.TryAddWithoutValidation("User-Agent", agent);
          if (!get) request.Content = new System.Net.Http.StringContent(pageRequest.PostQuery, System.Text.Encoding.UTF8, _postType);
          using (var response = client.SendAsync(request).GetAwaiter().GetResult())
          {
            int status = (int)response.StatusCode;
            if ((status == 301 || status == 302) && response.Headers.Location != null)
            {
              Uri uri = new Uri(pageUri, response.Headers.Location);
              // Never forward origin credentials or cookies to an unrelated host.
              using (var redirectHandler = new System.Net.Http.HttpClientHandler {
                AllowAutoRedirect = false, CookieContainer = cookies,
                DefaultProxyCredentials = CredentialCache.DefaultCredentials })
              using (var redirectClient = new System.Net.Http.HttpClient(redirectHandler))
              using (var redirect = new System.Net.Http.HttpRequestMessage(System.Net.Http.HttpMethod.Get, uri))
              {
                redirect.Headers.TryAddWithoutValidation("User-Agent", agent);
                redirect.Headers.Referrer = pageUri;
                using (var reply = redirectClient.SendAsync(redirect).GetAwaiter().GetResult())
                {
                  reply.EnsureSuccessStatusCode();
                  _data = reply.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult();
                }
              }
            }
            else
            {
              response.EnsureSuccessStatusCode();
              _data = response.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult();
            }
          }
          _cookies = cookies.GetCookies(pageUri);
        }
      }
      catch (Exception ex) when (ex is System.Net.Http.HttpRequestException || ex is OperationCanceledException || ex is IOException)
      {
        _error = ex.Message;
        return false;
      }

'''+text[end:]
    if assembly=='DirectShowLib' and name=='AXExtend.cs':
        # REGFILTERPINS contains a CLSID pointer and a pointer to nMediaTypes
        # entries. Neither the GUID nor the array is stored inline.
        for old,new in (('public Guid clsConnectsToFilter;', 'public System.IntPtr clsConnectsToFilter;'),
                        ('[MarshalAs(UnmanagedType.ByValArray)] public RegPinTypes[] lpMediaType;',
                         'public System.IntPtr lpMediaType;')):
            if text.count(old)!=1: raise ValueError('Unexpected REGFILTERPINS layout')
            text=text.replace(old,new)
    if assembly=='DirectShowLib' and name=='BDAIface.cs':
        # CLS compliance applies to the whole COM contract, including unsigned members.
        for interface in ('IBDA_ConditionalAccess','IBDA_FrequencyFilter'):
            declaration='public interface '+interface+'\n'
            if text.count(declaration)!=1: raise ValueError('Unexpected BDA interface')
            text=text.replace(declaration,'[System.CLSCompliant(false)]\n  '+declaration)
    if assembly=='XmlTvImport' and name=='XmlTvImporter.cs':
        text=between(text,'    private void DownloadFileCallback(', '      string sourceFileName =',r'''
    private static readonly System.Net.Http.HttpClient GuideClient = new()
    {
      Timeout = TimeSpan.FromSeconds(remoteFileDonwloadTimeoutSecs)
    };

    private static async System.Threading.Tasks.Task<byte[]> FetchGuideAsync(Uri source)
    {
      if (source.IsFile)
        return await File.ReadAllBytesAsync(source.LocalPath);
      if (source.Scheme != Uri.UriSchemeFtp)
        return await GuideClient.GetByteArrayAsync(source);

      // Windows curl supports FTP. Pass the escaped URL via stdin to keep
      // credentials out of process arguments. Disable config files and globbing.
      var start = new System.Diagnostics.ProcessStartInfo(
        Path.Combine(Environment.SystemDirectory, "curl.exe"),
        "--disable --silent --globoff --proto =ftp --max-time " +
        remoteFileDonwloadTimeoutSecs + " --config -")
      {
        UseShellExecute = false, CreateNoWindow = true,
        RedirectStandardInput = true, RedirectStandardOutput = true,
        StandardInputEncoding = new System.Text.UTF8Encoding(false)
      };
      using var ftp = System.Diagnostics.Process.Start(start);
      using var data = new MemoryStream();
      using (var input = ftp.StandardInput)
        await input.WriteLineAsync("url = \"" + source.AbsoluteUri.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"");
      await ftp.StandardOutput.BaseStream.CopyToAsync(data);
      await ftp.WaitForExitAsync();
      if (ftp.ExitCode != 0)
        throw new IOException("FTP download failed with curl exit code " + ftp.ExitCode);
      return data.ToArray();
    }

    private async System.Threading.Tasks.Task DownloadGuideAsync(string url)
    {
''')
        text=between(text,'          if (e.Result != null)', '        catch (Exception ex)', '''
          result = await FetchGuideAsync(new Uri(url)).ConfigureAwait(false);
        }
''')
        text=text.replace('fs.Write(e.Result, 0, e.Result.Length);','fs.Write(result, 0, result.Length);')
        text=between(text,'      WebClient Client = new WebClient();',
                     '      setting = layer.GetSetting("xmlTvRemoteScheduleTransferStatus", "");','')
        marker='    /// <summary>\n    /// Forces the import of the tvguide.'
        end=text.index(marker,text.index('    public void RetrieveRemoteFile('))
        close=text.rindex('    }',0,end)
        text=text[:close]+'''      // Standalone host owns power management; legacy plugin hook is removed.
      _remoteFileDownloadInProgress = true;
      _remoteFileDonwloadInProgressAt = DateTime.Now;
      _ = System.Threading.Tasks.Task.Run(() => DownloadGuideAsync(URL));
'''+text[close:]
        if 'e.Result' in text or 'WebClient' in text: raise ValueError('Unexpected XMLTV download code')
    if assembly=='DirectShowLib' and name=='Uuids.cs':
        # Preserve the distinct FourCC values while giving each a CLS-safe name.
        for old in ('xvid','dx50','divx'):
            text=text.replace('Guid '+old+' =','Guid '+old.upper()+'Lowercase =')
    for old in ('xvid','dx50','divx'):
        text=text.replace('MediaSubType.'+old,'MediaSubType.'+old.upper()+'Lowercase')
    if name=='HybridCard.cs':
        # Each wrapper corresponds to one physical/logical card. Forward the
        # actual allocation notification, including its original subchannel ID.
        old='public event OnNewSubChannelDelegate OnNewSubChannelEvent;'
        if text.count(old)!=1: raise ValueError('Unexpected hybrid event')
        text=text.replace(old,'''public event OnNewSubChannelDelegate OnNewSubChannelEvent
    {
      add { _internalCard.OnNewSubChannelEvent += value; }
      remove { _internalCard.OnNewSubChannelEvent -= value; }
    }''')
    if assembly=='DirectShowLib' and name=='DsUtils.cs':
        old='catch (Exception ex)\n        {\n          // ignored'
        if text.count(old)!=1: raise ValueError('Unexpected ROT cleanup handler')
        text=text.replace(old,'catch (Exception)\n        {\n          // ignored')
    if assembly=='TVDatabase' and name=='Channel.cs':
        old='catch (Exception ex)\n            {\n              Log.Error("channelgroup'
        if text.count(old)!=1: raise ValueError('Unexpected channel group handler')
        text=text.replace(old,'catch (Exception)\n            {\n              Log.Error("channelgroup')
    if assembly=='TVDatabase' and name=='PendingDeletion.cs':
        # Gentle populates the auto-generated key via reflection; new rows
        # explicitly begin with the existing unsaved key value.
        old='this._fileName = fileName;'
        if text.count(old)!=1: raise ValueError('Unexpected pending deletion constructor')
        text=text.replace(old,'this._idPendingDeletion = 0;\n      '+old)
    if assembly=='TVServerKodi':
        # These form properties carry runtime state, not designer content.
        properties={'CreateShareForm.cs':'LocalPath','SetupForm.cs':'Plugin'}
        prop=properties.get(name)
        if prop:
            pattern=r'(?m)^([ \t]*)(public\s+(?:(?:new|override|virtual)\s+)*[\w.<>]+\s+'+prop+r'\s*(?=\{|$))'
            text,count=re.subn(pattern,r'\1[System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.Hidden)]\n\1\2',text)
            if count!=1: raise ValueError('Unexpected runtime form property '+name+'.'+prop)
    if assembly=='MPStandalone.Setup':
        # Internal scan accumulator: rename declaration and all setup references.
        text=re.sub(r'\bsuminfo\b','ScanSummary',text)
    if assembly=='MPStandalone.Setup' and name=='ImportExport.cs':
        # The pinned importer never reads or increments this local counter.
        old='        int cardCount = 0;\n'
        # 1.39 already removed the unused counter.
        if re.search(r'\bcardCount\b',text):
            if text.count(old)!=1 or len(re.findall(r'\bcardCount\b',text))!=1:
                raise ValueError('Unexpected import card counter')
            text=text.replace(old,'')
    if assembly=='MPStandalone.Setup':
        # Runtime dialog inputs and database-backed selections must not be
        # emitted by the designer. InfoText is a normal display property.
        properties={
            'FormChooseTuningDetailType.cs':('IsTv',),
            'FormEditChannel.cs':('Channel','IsTv'),
            'FormEditCard.cs':('Card','CardType'),
            'FormEditIpAdress.cs':('PortNo','HostName'),
            'FormPreview.cs':('Channel',),
            'GroupNameForm.cs':('GroupName','IsRadio'),
            'GroupSelectionForm.cs':('Selection',),
            'InfoPage.cs':('InfoText',),
            'TvRecording.cs':('CurrentImportPath',),
            'ChannelsInGroupControl.cs':('Group',),
            'ChannelsInRadioGroupControl.cs':('Group',),
        }
        for prop in properties.get(name,()):
            visibility='Visible' if name=='InfoPage.cs' else 'Hidden'
            pattern=r'(?m)^([ \t]*)(public\s+(?:(?:new|override|virtual)\s+)*[\w.<>]+\s+'+prop+r'\s*(?=\{|$))'
            text,count=re.subn(pattern,lambda m: m[1]+'[System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.'+visibility+')]\n'+m[1]+m[2],text)
            if count!=1: raise ValueError('Unexpected setup form property '+name+'.'+prop)
    if assembly=='SetupControls':
        # Explicitly specify designer serialization for the known legacy
        # custom-control properties flagged by the modern WinForms analyzer.
        # This affects design-time metadata only; existing handwritten
        # InitializeComponent assignments and runtime settings stay unchanged.
        properties={
            'ComboBoxEx.cs':('ImageList',),
            'MPGradientLabel.cs':('FirstColor','LastColor','Caption','TextColor','TextFont'),
            'MPListView.cs':('Sorting','AllowRowReorder','IsChannelListView'),
            'MPNumericTextBox.cs':('Value',),
            'MWTreeView.cs':('HideSelection',),
            'MPTabControl.cs':('AllowReorderTabs',),
        }
        for prop in properties.get(name.replace(' .cs','.cs'),()):
            pattern=r'(?m)^([ \t]*)(public\s+(?:(?:new|override|virtual)\s+)*[\w.<>]+\s+'+prop+r'\s*(?=\{|$))'
            text,count=re.subn(pattern,r'\1[System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.Visible)]\n\1\2',text)
            if count!=1: raise ValueError('Unexpected WinForms property '+name+'.'+prop)
    # Use modern form lifecycle events while retaining the existing virtual
    # SettingsForm_Closed callback and preview cleanup order.
    if assembly=='SetupControls' and name=='SettingsForm.Designer.cs':
        old='this.Closed += new System.EventHandler(this.SettingsForm_Closed);'
        if text.count(old)!=1: raise ValueError('Unexpected settings close event')
        text=text.replace(old,'this.FormClosed += new System.Windows.Forms.FormClosedEventHandler(this.SettingsForm_Closed);')
    if assembly=='MPStandalone.Setup' and name=='FormPreview.cs':
        old='protected override void OnClosing(CancelEventArgs e)'
        if text.count(old)!=1 or text.count('base.OnClosing(e);')!=1:
            raise ValueError('Unexpected preview close override')
        text=text.replace(old,'protected override void OnFormClosing(FormClosingEventArgs e)')
        text=text.replace('base.OnClosing(e);','base.OnFormClosing(e);')
    if assembly=='Gentle.Common' and name=='FileHandler.cs':
        # Location is already a filesystem path, not a URI. For an assembly
        # without a physical location use the application base directory.
        old='string uriString = Assembly.GetExecutingAssembly().EscapedCodeBase;'
        if text.count(old)!=1: raise ValueError('Unexpected assembly location')
        text=between(text,old,'return path;',
                     'string location = Assembly.GetExecutingAssembly().Location;\n\t\t\tstring path = string.IsNullOrEmpty(location) ? AppContext.BaseDirectory : Path.GetDirectoryName(location);\n\t\t\t')
    if assembly=='Gentle.Common' and name=='SystemSettings.cs':
        text=text.replace('using System.Web;','')
        text=between(text,'\t\tprivate static string GetMachineName()','\t\tprivate static string GetSystemPath()',
                     '\t\tprivate static string GetMachineName() { return System.Environment.MachineName; }\n\n')
        text=between(text,'\t\tprivate static string GetWebPath()','\t\t#endregion',
                     '\t\tprivate static string GetWebPath() { return GetSystemPath(); }\n'
                     '\t\tprivate static string GetWebSessionID() { return null; }\n')
    if assembly=='Gentle.Common' and name=='TypeConverter.cs':
        text=text.replace('using System.Runtime.Serialization.Formatters.Binary;','')
        text=between(text,'\t\tpublic object CloneDeep( object obj )','\t\t#endregion',
                     '''        public object CloneDeep(object obj)
        {
            if (obj == null) return null;
            var serializer = new System.Runtime.Serialization.DataContractSerializer(obj.GetType());
            using (var stream = new System.IO.MemoryStream())
            {
                serializer.WriteObject(stream, obj);
                stream.Position = 0;
                return serializer.ReadObject(stream);
            }
        }
''')
    if assembly=='Gentle.Framework' and name=='SqlResult.cs':
        # SQLite already uses the generic error path in upstream Gentle.
        # Preserve that behavior and the original exception, without importing
        # the unused SQL Server provider merely for its exception number.
        text=text.replace('using System.Data.SqlClient;','')
        text=between(text,'\t\t\t// SQL Server specific:', '\n\t\t}\n',
                     '\t\t\terrorCode = 42; // Existing non-SQL Server error code')
        if 'SqlException' in text: raise ValueError('Unexpected SQL Server exception reference')
    if assembly=='Gentle.Framework' and name=='ObjectView.cs':
        text=text.replace('using System.Web.UI.WebControls;','')
        text=between(text,'\t\tprivate ArrayList GetGridColumns(','\t\t#region Properties','')
    if assembly=='TvControl' and name=='Util.cs':
        text=between(text,'    public TResult Run(Func<TResult> function)','    /// <summary>\n    /// \n    /// Executes',
                     '''    public TResult Run(Func<TResult> function)
    {
      if (function == null) throw new ArgumentNullException("function");
      // The pipe itself owns the deadline; never abort the caller or continue
      // mutating a ref argument on a detached worker.
      int previous=PipeRequest.Deadline;
      PipeRequest.Deadline=_timeout;
      try { return function(); }
      finally { PipeRequest.Deadline=previous; }
    }

''')
    if name=='PipeTransport.cs':
        text=text.replace('new DataContractSerializer(type,Known,262144,false,false,null)',
                          'new DataContractSerializer(type,new DataContractSerializerSettings { KnownTypes=Known, MaxItemsInObjectGraph=262144, IgnoreExtensionDataObject=false, PreserveObjectReferences=false })')
        text=text.replace('readonly MemoryStream data=new MemoryStream();',
                          '[ThreadStatic] internal static int Deadline;\n        readonly MemoryStream data=new MemoryStream();')
        text=text.replace('pipe.Connect(5000);','int limit=Deadline>0?Deadline:600000;\n                pipe.Connect(Math.Min(5000,limit));')
        text=text.replace('null,600000,Timeout.Infinite))\n                {\n                    PipeWire.SendFrame',
                          'null,limit,Timeout.Infinite))\n                {\n                    PipeWire.SendFrame')
        text=text.replace('new NamedPipeServerStream(PipeWire.Name,PipeDirection.InOut,9,',
                          'NamedPipeServerStreamAcl.Create(PipeWire.Name,PipeDirection.InOut,9,')
    if assembly=='TvService' and name=='Service1.cs':
        text=text.replace('using System.Configuration.Install;','')
        # The service installer/SCM shell is not used by the standalone host.
        text=between(text,'  public partial class Service1 : ServiceBase','  public class TvServiceThread','')
        text=between(text,'      try\n      {\n        Log.Debug("Setting up EventWaitHandle',
                     '\n    }\n\n    public static bool Started',
                     '      _InitializedEvent = new EventWaitHandle(false, EventResetMode.ManualReset);')
    if assembly=='TvService' and name=='TVController.cs':
        text=text.replace('private Thread heartBeatMonitorThread;',
            '''private Thread heartBeatMonitorThread;
    private readonly ManualResetEvent heartbeatStop = new ManualResetEvent(false);
    private void StopHeartbeatMonitor()
    {
      heartbeatStop.Set();
      if (heartBeatMonitorThread != null && heartBeatMonitorThread != Thread.CurrentThread &&
          heartBeatMonitorThread.IsAlive && !heartBeatMonitorThread.Join(5000))
        throw new TimeoutException("Heartbeat monitor did not stop.");
    }''')
        text=text.replace('heartBeatMonitorThread.Abort();','StopHeartbeatMonitor();')
        text=text.replace('heartBeatMonitorThread = new Thread(HeartBeatMonitor);',
                          'heartbeatStop.Reset();\n      heartBeatMonitorThread = new Thread(HeartBeatMonitor);')
        text=text.replace('!Service1.HasThreadCausedAnUnhandledException(heartBeatMonitorThread)',
                          'heartBeatMonitorThread != Thread.CurrentThread')
        start=text.index('private void HeartBeatMonitor()')
        end=text.index('public bool IsOwner(',start)
        block=text[start:end]
        block=block.replace('while (true)','while (!heartbeatStop.WaitOne(0))',1)
        block=block.replace('Thread.Sleep(HEARTBEAT_MAX_SECS_EXCEED_ALLOWED * 1000);',
                            'if (heartbeatStop.WaitOne(HEARTBEAT_MAX_SECS_EXCEED_ALLOWED * 1000)) return;')
        text=text[:start]+block+text[end:]
    return text
