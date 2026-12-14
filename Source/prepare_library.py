"""Build TVLibrary from the same pinned source as the controller."""
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

def build_library(repo, compile_cs):
    subprocess.run(['git','-C',str(repo),'sparse-checkout','add','TvEngine3/TVLibrary/TVLibrary'],check=True)
    lib=repo/'TvEngine3/TVLibrary/TVLibrary'
    proj=next(lib.glob('*.csproj'))
    sources=[lib/item.attrib['Include'] for item in ET.parse(proj).findall('.//{*}Compile')]
    ca=lib/'Implementations/DVB/ConditionalAccess'
    def patch(path, old, new):
        s=path.read_text(encoding='utf-8-sig')
        if s.count(old)!=1: raise ValueError('Unexpected TVLibrary source: '+old)
        path.write_text(s.replace(old,new),encoding='utf-8-sig')

    api=ca/'KNC/KNCAPI.cs'
    patch(api,'private string[] ValidTuners', '''private static readonly Lazy<bool> available = new Lazy<bool>(LoadHelper);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    private static extern IntPtr LoadLibraryExW(string path, IntPtr file, uint flags);

    private static readonly string HelperPath = System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                           "MPStandalone", "Drivers", "x86", "KNCBDACTRL.dll");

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
    source=ca/'ConditionalAccess.cs'
    s=source.read_text(encoding='utf-8-sig')
    a=s.index('          Log.Log.WriteFile("Check for KNC");')
    end='          Release.DisposeToNull(ref _knc);'
    block=s[a:s.index(end,a)+len(end)]
    patch(source,block,'          if (KNCAPI.CanProbe(tunerFilter))\n          {\n'+
          '\n'.join('  '+line for line in block.splitlines())+'\n          }')
    compile_cs('TVLibrary.dll',sources,
        'Gentle.Common.dll Gentle.Framework.dll HttpServer.dll MediaPortal.Utilities.dll UPnP.dll DirectShowLib.dll WebEPG.dll TvBusinessLayer.dll TVDatabase.dll TvLibrary.Interfaces.dll TvLibrary.Utils.dll Common.Utils.dll',
        'System.Data System.Drawing System.Management System.Windows.Forms System.Xml',['-unsafe'])
