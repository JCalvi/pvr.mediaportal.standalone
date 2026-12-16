"""Build the local-only TVServerKodi transport from a pinned source revision."""
from pathlib import Path
import os, subprocess, xml.etree.ElementTree as ET


revision='16068b52da0f55cafb928e024e8010eb5754db44'

def prepare_plugin(work):
    checkout=work/'plugin'
    def git(*args):
        return subprocess.check_output(['git','-C',str(checkout),*args],text=True).strip()
    checkout.mkdir()
    git('init','-q')
    git('remote','add','origin','https://github.com/JCalvi/MPTVE3PluginKodi.git')
    git('fetch','--depth=1','origin',revision)
    if git('rev-parse','FETCH_HEAD')!=revision: raise ValueError('Unexpected plugin revision')
    git('checkout',revision,'--','TVServerKodi/*.cs','TVServerKodi/Forms/*.resx','TVServerKodi/TVServerKodi.csproj')
    src=checkout/'TVServerKodi'
    proj=ET.parse(src/'TVServerKodi.csproj')
    sources=[src/item.get('Include').replace('\\','/') for item in proj.findall('.//{*}Compile')]
    listener=src/'Listener.cs'
    if listener not in sources: raise ValueError('Missing listener')
    # Use the reviewed cooperative listener for the pinned plugin. The wire
    # protocol and command handlers remain upstream.
    original=listener.read_text(encoding='utf-8-sig')
    if original.count('.Abort()')!=2: raise ValueError('Unexpected pinned listener')
    text=Path(__file__).with_name('ModernKodiListener.cs').read_text(encoding='utf-8')
    if 'IPAddress.Any' in text or 'IPv6Any' in text: raise ValueError('Unexpected wildcard listener')
    listener.write_text(text,encoding='utf-8-sig')
    # Direct-file wire compatibility: preserve field positions, not the retired transports.
    server=src/'TV/ServerInterface.cs'
    text=server.read_text(encoding='utf-8-sig')
    for old,new in (
        ("            else if ((result == TvResult.NoTuningDetails) || (result== TvResult.UnknownError))\n            {   //Hmmz, maybe a webstream?\n                StopTimeShifting(ref user);\n                Console.WriteLine(\"TV Server returned: 'NoTuningDetails' or 'UnknownError'.\");\n                Console.WriteLine(\"Checking the availability of a webstream for this channel (id=\" + idChannel.ToString() + \")\");\n                Log.Debug(\"TVServerKodi: TV Server returned: 'NoTuningDetails' or 'UnknownError'.\");\n                Log.Debug(\"TVServerKodi: Checking the availability of a webstream for this channel (id=\" + idChannel.ToString() + \")\");\n                \n                rtspURL = GetWebStreamURL(idChannel);\n                \n                if (rtspURL.Length > 0)\n                {\n                    result = TvResult.Succeeded;\n                    Console.WriteLine(\"Found a webstream: '\" + rtspURL + \"'\");\n                    Log.Debug(\"TVServerKodi: Found a webstream: '\" + rtspURL + \"'\");\n                }\n                else\n                {\n                    Console.WriteLine(\"Unable to find tuning details or a webstream for channel (id=\" + idChannel + \")\");\n                    Log.Debug(\"TVServerKodi: Unable to find tuning details or a webstream for channel (id=\" + idChannel + \")\");\n                }\n            }\n", ""),
        ("        public string GetRecordingURL(int idRecording, TvServer server, bool resolveHostnames, ref string OriginalURL)\n        {\n            string rtspURL;\n\n            if (server == null)\n                server = new TvServer();\n\n            try\n            {\n                rtspURL = server.GetStreamUrlForFileName(idRecording);\n\n                // we resolve any host names, as xbox can't do NETBIOS resolution..\n                // XBMC/Kodi's ffmpeg rtsp code does not like port numbers in the url\n                rtspURL = rtspURL.Replace(\":554\", \"\");\n                // Workaround for MP TVserver bug when using default port for rtsp => returns rtsp://ip:0\n                rtspURL = rtspURL.Replace(\":0\", \"\");\n\n                OriginalURL = rtspURL;\n                try\n                {\n                    if (resolveHostnames)\n                    {\n                        System.Net.IPAddress ipaddr = null;\n                        Uri u = new Uri(rtspURL);\n                        try\n                        {\n                            ipaddr = System.Net.IPAddress.Parse(u.DnsSafeHost); //Fails on a hostname\n                        }\n                        catch { }\n\n                        if ((ipaddr == null) || (ipaddr.IsIPv6LinkLocal || ipaddr.IsIPv6Multicast || ipaddr.IsIPv6SiteLocal))\n                        {\n                            try\n                            {\n                                System.Net.IPHostEntry hostEntry = System.Net.Dns.GetHostEntry(u.DnsSafeHost);\n\n                                string newHost = \"\";\n                                foreach (System.Net.IPAddress ipaddr2 in hostEntry.AddressList)\n                                {\n                                    // we only want ipv4.. this is just the xbox after all\n                                    if (ipaddr2.AddressFamily != System.Net.Sockets.AddressFamily.InterNetworkV6)\n                                    {\n                                        newHost = ipaddr2.ToString();\n                                        break;\n                                    }\n                                }\n\n                                rtspURL = u.AbsoluteUri.Replace(u.Scheme + \"://\" + u.Host + \"/\", u.Scheme + \"://\" + newHost + \"/\");\n\n                                if (newHost.Length == 0)\n                                {\n                                    Console.WriteLine(\"No IPv4 adress found for '\" + u.DnsSafeHost + \"' failed. Returning original URL.\");\n                                    Log.Error(\"TVServerKodi: No IPv4 adress found for '\" + u.DnsSafeHost + \"' failed. Returning original URL.\");\n                                }\n                            }\n                            catch (Exception ex)\n                            {\n                                Console.WriteLine(\"IP resolve for '\" + u.DnsSafeHost + \"' failed.\");\n                                Console.WriteLine(\"Error: \" + ex.ToString());\n                                Log.Error(\"TVServerKodi: IP resolve for '\" + u.DnsSafeHost + \"' failed.\");\n                                Log.Error(\"TVServerKodi: Error: \" + ex.ToString());\n                            }\n                        }\n                    }\n                }\n                catch { }\n            }\n            catch (Exception ex)\n            {\n                Log.Error(\"TVServerKodi: GetStreamUrlForFileName(\" + idRecording + \") failed.\");\n                Log.Error(\"TVServerKodi: Error: \" + ex.ToString());\n                return \"\";\n            }\n\n\n            return rtspURL;\n        }\n", "        public string GetRecordingURL(int idRecording, TvServer server, bool resolveHostnames, ref string OriginalURL)\n        {\n            OriginalURL = \"\";\n            return \"\";\n        }\n"),
        ("        public string GetWebStreamURL(int idChannel)\n        {\n            Channel chan = Channel.Retrieve(idChannel);\n            return GetWebStreamURL(ref chan);\n        }\n\n        public string GetWebStreamURL(ref Channel chan)\n        {\n            string url = \"\";\n            \n            IList<TuningDetail> details = chan.ReferringTuningDetail();\n            foreach (TuningDetail detail in details)\n            {\n                if (detail.ChannelType == 5)\n                {\n                    url = detail.Url;\n                    break;\n                }\n            }\n            return url;\n        }\n\n", ""),
        ("                    if (chan.IsWebstream())\n                    {\n                        tvchannel += \"|1|\";\n                        Channel webChannel = chan;\n                        tvchannel += GetWebStreamURL(ref webChannel) + \"|\";\n                    }\n                    else if (weburl.Length > 0)\n                    {\n                        tvchannel += \"|1|\";\n                        tvchannel += weburl + \"|\";\n                    }\n                    else\n                    {\n                        tvchannel += \"|0||\";\n                    }\n", "                    tvchannel += \"|0||\";\n"),
        ("                    if (chan.IsWebstream())\n                    {\n                        radiochannel += \"|1|\";\n                        Channel webChannel = chan;\n                        radiochannel += GetWebStreamURL(ref webChannel) + \"|\";\n                    }\n                    else\n                    {\n                        radiochannel += \"|0||\";\n                    }\n", "                    radiochannel += \"|0||\";\n"),
        ("                            else if (tuningdetail.ChannelType == 7) // DVB-IP\n                            {\n                                // If network id, transport id, service id and pmt pid are all 0\n                                // accept this channel as a real webstream\n                                // Note that MediaPortal itself will not be able to play this\n                                if ((tuningdetail.NetworkId <= 0) && (tuningdetail.TransportId <= 0) && (tuningdetail.ServiceId <= 0) && (tuningdetail.PmtPid <= 0))\n                                {\n                                    weburl = tuningdetail.Url;\n                                }\n                            }\n", ""),
        ("                    string weburl = \"\";\n", ""),
        ("                rtspURL = vcard.RTSPUrl;", "                rtspURL = \"\";"),
        ("                        state.RTSPUrl = vcard.RTSPUrl;", "                        state.RTSPUrl = \"\";"),
    ):
        if text.count(old)!=1: raise ValueError('Unexpected pinned plugin source: '+old[:100])
        text=text.replace(old,new)
    text=text.replace('channelInfo.isWebStream = chan.IsWebstream();','channelInfo.isWebStream = false;')
    if 'GetWebStreamURL(' in text: raise ValueError('Retired webstream call remains')
    server.write_text(text,encoding='utf-8-sig')
    # Generate WinForms resources from the pinned project's editable files.
    sdk=Path(os.environ['ProgramFiles(x86)'])/'Microsoft SDKs/Windows/v10.0A/bin/NETFX 4.8 Tools'
    resources=[]
    for form in ['CreateShareForm','SetupForm']:
        name='TVServerKodi.Forms.'+form+'.resources'
        path=work/name
        resources.append('-resx:'+str((src/'Forms'/(form+'.resx')).resolve())+','+name)
    return sources,resources
