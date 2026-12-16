"""Build TVLibrary from the same pinned source as the controller."""
from pathlib import Path
import subprocess
import shutil
from xml.etree import ElementTree as ET

def build_library(repo, work, compile_cs):
    subprocess.run(['git','-C',str(repo),'sparse-checkout','add','TvEngine3/TVLibrary/TVLibrary'],check=True)
    original=repo/'TvEngine3/TVLibrary/TVLibrary'
    lib=work
    # Only modify a disposable prepared tree, never the pinned source checkout.
    shutil.copytree(original,lib,ignore=shutil.ignore_patterns('bin','obj'))
    removed=('Implementations/Dri','Implementations/Analog','Implementations/DVB/Graphs/DVBIP','Implementations/RadioWebStream','Streaming')
    for relative in removed:
        path=lib/relative
        if not path.is_dir(): raise ValueError('Missing discontinued source tree '+relative)
        shutil.rmtree(path)
    proj=next(lib.glob('*.csproj'))
    project=ET.parse(proj)
    # Remove obsolete project items as well as the implementation files.
    for group in project.findall('.//{*}ItemGroup'):
        for item in list(group):
            relative=item.get('Include','').replace(chr(92),'/')
            if any(relative==p or relative.startswith(p+'/') for p in removed):
                group.remove(item)
            elif item.tag.endswith('Compile') and relative.startswith('../'):
                # Preserve the shared assembly metadata, but do not refer
                # outside the isolated prepared source tree.
                if relative!='../../../Common-MP-TVE3/SolutionInfo.cs':
                    raise ValueError('Unexpected linked source '+relative)
                shutil.copyfile(original/relative,lib/'SharedSolutionInfo.cs')
                item.set('Include','SharedSolutionInfo.cs')
    project.write(proj,encoding='utf-8',xml_declaration=True)
    sources=[lib/item.attrib['Include'].replace(chr(92), '/') for item in project.findall('.//{*}Compile')]
    if any(not path.is_file() for path in sources):
        raise ValueError('Missing prepared TVLibrary source')
    print('Deleted discontinued DRI, analogue/HD-PVR and DVB-IP source trees',flush=True)
    # The optional internal BDA network provider still calls these two static
    # logging helpers. Retain them verbatim, without UPnP discovery code.
    detector=lib/'Implementations/DeviceDetector.cs'
    original=detector.read_text(encoding='utf-8-sig')
    header=original[:original.index('using System;')]
    start=original.index('    #region MP network provider only')
    end=original.index('    #region UPnP device detection',start)
    detector.write_text(header+'''using System.IO;
using System.Security.Cryptography;
using System.Text;
using TvLibrary.Interfaces;

namespace TvLibrary.Implementations
{
  public static class DeviceDetector
  {
'''+original[start:end]+'''  }
}
''',encoding='utf-8-sig')
    ca=lib/'Implementations/DVB/ConditionalAccess'
    def patch(path, old, new):
        s=path.read_text(encoding='utf-8-sig')
        if s.count(old)!=1: raise ValueError('Unexpected TVLibrary source: '+old)
        path.write_text(s.replace(old,new),encoding='utf-8-sig')

    # Graph dumps are diagnostics, not required for playback. Read the
    # host's existing VerboseLogging switch without adding an engine dependency.
    patch(lib/'Implementations/Helper/FilterGraphTools.cs',
          'public static void SaveGraphFile(IGraphBuilder graphBuilder, string fileName)\n    {',
          'public static void SaveGraphFile(IGraphBuilder graphBuilder, string fileName)\n    {\n      if (!Object.Equals(AppDomain.CurrentDomain.GetData("KodiTV.VerboseLogging"), true)) return;')
    # Remove capture implementations, retaining only the data contracts
    # needed to read old database rows and shared digital controls.
    hybrid=lib/'Implementations/Hybrid/HybridCardGroup.cs'
    patch(hybrid,'''      TvCardAnalog analogCard = card as TvCardAnalog;
      if (analogCard != null)
      {
        analogCard.CardId = idCard;
      }
''','')
    base=lib/'Implementations/BaseSubChannel.cs'
    import re
    text=base.read_text(encoding='utf-8-sig')
    text,count=re.subn(r'(?m)^([ \t]*)if \(this is AnalogSubChannel\)\n[ \t]*\{\n[^\n]*\n[ \t]*\}\n[ \t]*else if \(this is HDPVRChannel\)\n[ \t]*\{\n[^\n]*\n[ \t]*\}\n[ \t]*else if \(this is TvDvbChannel\)',r'\1if (this is TvDvbChannel)',text)
    if count!=2: raise ValueError('Unexpected analogue subchannel branches')
    base.write_text(text,encoding='utf-8-sig')

    api=ca/'KNC/KNCAPI.cs'
    patch(api,'private string[] ValidTuners', '''private static readonly Lazy<bool> available = new Lazy<bool>(LoadHelper);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    private static extern IntPtr LoadLibraryExW(string path, IntPtr file, uint flags);

    private static readonly string HelperPath = System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                           "MPStandalone", "Drivers", "x64", "KNCBDACTRL.dll");

    [DllImport("kernel32.dll", ExactSpelling = true)]
    private static extern IntPtr GetProcAddress(IntPtr module, string name);

    [DllImport("kernel32.dll")]
    private static extern bool FreeLibrary(IntPtr module);

    private static bool LoadHelper()
    {
      string path = HelperPath;
      if (!System.IO.File.Exists(path)) return false;
      // Keep the module loaded for the lifetime of the process and its CI callbacks.
      // Search dependencies only beside the supplied helper and in System32.
      IntPtr module = LoadLibraryExW(path, IntPtr.Zero, 0x100 | 0x800);
      if (module == IntPtr.Zero) return false;
      foreach (var method in typeof(KNCAPI).GetMethods(System.Reflection.BindingFlags.Static |
              System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic))
      {
        var attr = (DllImportAttribute)Attribute.GetCustomAttribute(method, typeof(DllImportAttribute));
        if (attr != null && attr.Value == "KNCBDACTRL.dll" &&
            GetProcAddress(module, attr.EntryPoint ?? method.Name) == IntPtr.Zero)
        {
          FreeLibrary(module);
          return false;
        }
      }
      return true;
    }

    internal static bool CanProbe(IBaseFilter filter)
    {
      if (filter == null || !System.IO.File.Exists(HelperPath)) return false;
      FilterInfo info;
      if (filter.QueryFilterInfo(out info) < 0) return false;
      try { return CanProbeName(info.achName); }
      finally { if (info.pGraph != null) Marshal.ReleaseComObject(info.pGraph); }
    }

    internal static bool CanProbeName(string name)
    {
      return Array.IndexOf(ValidTuners, name) >= 0 && available.Value;
    }

    private static readonly string[] ValidTuners''')
    patch(api,'Log.Log.Debug("KNC: Disable CI");','if (!m_bIsKNC) return;\n      Log.Log.Debug("KNC: Disable CI");')
    # Keep the public constructor safe for other callers and release the graph reference.
    raw=api.read_text(encoding='utf-8-sig')
    check=raw[raw.index('      tunerFilter.QueryFilterInfo(out info);'):raw.index('      if (!m_bIsKNC)')]
    patch(api,check,'''      if (tunerFilter == null || tunerFilter.QueryFilterInfo(out info) < 0) return;
      try { m_bIsKNC = CanProbeName(info.achName); }
      finally { if (info.pGraph != null) Marshal.ReleaseComObject(info.pGraph); }
''')
    patch(lib/'Implementations/DVB/Graphs/DvbBaseScanning.cs', 'using TvLibrary.Implementations.Dri;\n', '')
    source=ca/'ConditionalAccess.cs'
    patch(source, 'using TvLibrary.Implementations.Dri;\n', '')
    patch(source, 'using TvLibrary.Implementations.Dri.Service;\n', '')
    patch(source, '    private readonly TunerDri _tunerDri;\n', '')
    patch(source, '''        TunerDri driTuner = card as TunerDri;
        if (driTuner != null)
        {
          _tunerDri = driTuner;
          _ciMenu = driTuner;
        }
''', '')
    patch(source, '''        if (_tunerDri != null)
        {
          return _tunerDri.CardStatus == DriCasCardStatus.Inserted;
        }

''', '')
    # Error messages must not load the old DirectX SDK helper.
    patch(lib/'Implementations/Helper/HResult.cs', '''    [DllImport("Dxerr9.dll", EntryPoint = "GetDXErrorString", ExactSpelling = false,
      CallingConvention = CallingConvention.Cdecl, CharSet = CharSet.Unicode)]
    public static extern string GetDXErrorString(int hresult);''', '''    public static string GetDXErrorString(int hresult)
    {
      if (hresult == 0) return "S_OK";
      string message = DsError.GetErrorText(hresult);
      if (!String.IsNullOrEmpty(message)) return message;
      return String.Format("HRESULT 0x{0:X8}", unchecked((uint)hresult));
    }''')
    s=source.read_text(encoding='utf-8-sig')
    a=s.index('          Log.Log.WriteFile("Check for KNC");')
    end='          Release.DisposeToNull(ref _knc);'
    block=s[a:s.index(end,a)+len(end)]
    patch(source,block,'          if (KNCAPI.CanProbe(tunerFilter))\n          {\n'+
          '\n'.join('  '+line for line in block.splitlines())+'\n          }')
    # The only WebEPG dependency is a small dish.xml profile reader for DVB-S.
    # Compile that GPL source directly; keep the satellite motor settings.
    profile='TvEngine3/TVLibrary/Plugins/WebEPG/WebEPG/MPCode/Xml.cs'
    subprocess.run(['git','-C',str(repo),'sparse-checkout','add','TvEngine3/TVLibrary/Plugins/WebEPG/WebEPG/MPCode'],check=True)
    # Copy only the required satellite XML helper into the isolated source tree.
    satellite_xml=lib/'SatelliteProfileXml.cs'
    shutil.copyfile(repo/profile,satellite_xml)
    sources.append(satellite_xml)
    # These old imports are not needed by shared digital graph implementations.
    for path in (hybrid,base):
        text=path.read_text(encoding='utf-8-sig')
        path.write_text(text.replace('using TvLibrary.Implementations.Analog;\n',''),encoding='utf-8-sig')
    assert all(not (lib/p).exists() for p in removed)
    compile_cs('TVLibrary.dll',sources,
        'Gentle.Common.dll Gentle.Framework.dll DirectShowLib.dll TvBusinessLayer.dll TVDatabase.dll TvLibrary.Interfaces.dll TvLibrary.Utils.dll Common.Utils.dll',
        'System.Data System.Drawing System.Windows.Forms System.Xml',['-unsafe'])
