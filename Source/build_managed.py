"""Build the remaining MediaPortal and Gentle managed libraries from pinned source."""
import io
import os
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from prepare_business import REVISION
from prepare_resources import generate_resources

G = 'Common-MP-TVE3/External/Gentle.NET/Source/'
C = 'Common-MP-TVE3/'
T = 'TvEngine3/TVLibrary/'
# Output, upstream project path, managed references, framework references, flags.
PROJECTS = [
 ('Gentle.Common.dll',G+'Gentle.Common/Gentle.Common.csproj','log4net.dll','System.Data System.Web System.Xml',()),
 ('Gentle.Framework.dll',G+'Gentle.Framework/Gentle.Framework.csproj','Gentle.Common.dll','System.Data System.Security System.Web System.Windows.Forms System.Xml',('-define:RELEASE',)),
 ('Gentle.Provider.SQLite.dll',G+'Gentle.Provider.SQLite/Gentle.Provider.SQLite.csproj','Gentle.Common.dll Gentle.Framework.dll System.Data.SQLite.dll','System.Data System.Xml',()),
 ('Common.Utils.dll',C+'Common.Utils/Common.Utils.csproj','log4net.dll','System.Data System.Web System.Xml',()),
 ('DirectShowLib.dll',C+'DirectShowLib/DirectShowLib.csproj','','System.Data System.Drawing System.Windows.Forms System.Xml',('-define:ALLOW_UNTESTED_INTERFACES',)),
 ('Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll',T+'TvLibrary.IntegrationProvider.Interfaces/TvLibrary.IntegrationProvider.Interfaces.csproj','','System.Data System.Xml System.Xml.Linq System.Data.DataSetExtensions Microsoft.CSharp',()),
 ('TvLibrary.Interfaces.dll',T+'TvLibrary.Interfaces/TvLibrary.Interfaces.csproj','Common.Utils.dll DirectShowLib.dll log4net.dll Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll','System.Data System.Drawing System.Web System.Xml',()),
 ('TVDatabase.dll',T+'TVDatabase/TVDatabase.csproj','Gentle.Common.dll Gentle.Framework.dll TvLibrary.Interfaces.dll','System.Data System.Xml',()),
 ('TvControl.dll',T+'TvControl/TvControl.csproj','TvLibrary.Interfaces.dll','System.Data System.Runtime.Serialization System.Windows.Forms System.Xml',()),
 ('TvLibrary.Utils.dll',T+'TvLibrary.Utils/TvLibrary.Utils.csproj','TvLibrary.Interfaces.dll','System.Data System.Web System.Windows.Forms System.Xml Microsoft.CSharp',()),
 ('SetupControls.dll',T+'SetupControls/SetupControls.csproj','Gentle.Common.dll Gentle.Framework.dll DirectShowLib.dll TVDatabase.dll','System.Data System.Drawing System.Windows.Forms System.Xml',()),
 ('PluginBase.dll',T+'Plugins/PluginBase/PluginBase.csproj','Gentle.Common.dll Gentle.Framework.dll SetupControls.dll TvControl.dll TVDatabase.dll TvLibrary.Interfaces.dll','System.Data System.Drawing System.Windows.Forms System.Xml',()),
]
OUTPUTS = [p[0] for p in PROJECTS]

def build_managed(repo, work, compile_cs):
    work.mkdir()
    paths = [C+'SolutionInfo.cs', C+'OsInfo', G+'SolutionInfo.cs']
    paths += [str(Path(p[1]).parent.as_posix()) for p in PROJECTS]
    raw = subprocess.check_output(['git','-C',str(repo),'archive','--format=zip',REVISION,*paths])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        archive.extractall(work)
    # The original project embeds WUApi COM types only for a diagnostic
    # Windows Update query. Use the same Windows API via late binding.
    osinfo = work/C/'OsInfo/OSInfo.cs'
    text = osinfo.read_text(encoding='utf-8-sig')
    for old,new in [
        ('using WUApiLib;',''),
        ('var session = new UpdateSession();','dynamic session = Activator.CreateInstance(Type.GetTypeFromProgID("Microsoft.Update.Session"));'),
        ('var updateSearcher = session.CreateUpdateSearcher();','dynamic updateSearcher = session.CreateUpdateSearcher();'),
        ('(ServerSelection)2','2'),
        ('var history = updateSearcher.QueryHistory(0, count);','dynamic history = updateSearcher.QueryHistory(0, count);'),
        ('history[i].ResultCode == OperationResultCode.orcSucceeded','(int)history[i].ResultCode == 2'),
    ]:
        if old not in text: raise ValueError('Unexpected OSInfo source: '+old)
        text=text.replace(old,new)
    osinfo.write_text(text,encoding='utf-8-sig')
    # Do not create AnalogCard during a read-only discovery of a digital/hybrid
    # tuner. Existing files are still read; actual writes create the folder.
    analog=work/T/'TvLibrary.Interfaces/Implementations/Analog/Configuration.cs'
    text=analog.read_text(encoding='utf-8-sig')
    old='      Directory.CreateDirectory(Path.GetDirectoryName(fileName));\n      return fileName;'
    if text.count(old)!=1: raise ValueError('Unexpected analog configuration path')
    text=text.replace(old,'      return fileName;')
    old='        XmlTextWriter writer = new XmlTextWriter(fileName, Encoding.UTF8);'
    if text.count(old)!=1: raise ValueError('Unexpected analog configuration writer')
    text=text.replace(old,'        Directory.CreateDirectory(Path.GetDirectoryName(fileName));\n'+old)
    analog.write_text(text,encoding='utf-8-sig')
    # Use the actual 1.39 Card entity, retaining the SQLite-compatible remaining database layer.
    card = work/T/'TVDatabase/Card.cs'
    card.write_bytes(subprocess.check_output(['git','-C',str(repo),'show','HEAD:'+T+'TVDatabase/Card.cs']))
    for name,project,refs,framework,flags in PROJECTS:
        proj = work/project
        xml = ET.parse(proj)
        sources = [(proj.parent/item.attrib['Include'].replace(chr(92),'/')).resolve()
                   for item in xml.findall('.//{*}Compile')]
        if not sources or any(not p.is_file() or not p.is_relative_to(work.resolve()) for p in sources):
            raise ValueError('Missing or invalid source for '+name)
        if name=='TvLibrary.Interfaces.dll':
            # Only the fixed standalone provider is registered.
            helper=proj.parent/'Integration/IntegrationProviderHelper.cs'
            text=helper.read_text(encoding='utf-8-sig')
            header=text[:text.index('using System;')]
            helper.write_text(header+'''using System;
using System.IO;
using System.Reflection;
using Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces;
namespace TvLibrary.Interfaces.Integration
{
  public static class IntegrationProviderHelper
  {
    private static readonly object Gate = new object();
    public static void Register(string searchPath = ".", string configFile = null)
    {
      lock (Gate)
      {
        if (GlobalServiceProvider.Instance.TryGet<IIntegrationProvider>() != null) return;
        string path = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "KodiTV.Integration.Local.dll");
        Type type = Assembly.LoadFrom(path).GetType("KodiTV.Provider", true);
        GlobalServiceProvider.Instance.Add<IIntegrationProvider>((IIntegrationProvider)Activator.CreateInstance(type));
      }
    }
  }
}
''',encoding='utf-8-sig')
            sources=[p for p in sources if p.name!='Instantiator.cs']
        if name=='TvLibrary.Interfaces.dll':
            callback=proj.parent/'Interfaces/TvPluginCallback.cs'
            text=callback.read_text(encoding='utf-8-sig')
            text=text.replace('using;','')
            text=text.replace(' : MarshalByRefObject','')
            text=text.replace('    public override object InitializeLifetimeService()\n    {\n      return null;\n    }','')
            if 'MarshalByRefObject' in '\n'.join(l for l in text.splitlines() if not l.strip().startswith('//')) or 'override object InitializeLifetimeService' in text:
                raise ValueError('Unexpected CI callback source')
            callback.write_text(text,encoding='utf-8-sig')
        if name=='TvControl.dll':
            here=Path(__file__).resolve().parent
            from generate_pipe import generate
            original=proj.parent/'RemoteControl.cs'
            text=original.read_text(encoding='utf-8-sig')
            header=text[:text.index('using System;')]
            original.write_text(header+(here/'PipeRemoteControl.cs').read_text(encoding='utf-8'),encoding='utf-8-sig')
            stub=work/'GeneratedController.cs'
            fake=work/'PipeTestController.cs'
            generate(proj.parent/'Controller.cs',stub,fake)
            sources.extend([stub,here/'PipeTransport.cs'])
        extra = list(flags)
        if project.startswith(G):
            extra.append('-keyfile:'+str(proj.parent/'Gentle.snk'))
        if any(item.attrib['Include'].endswith('.resx') for item in xml.findall('.//{*}EmbeddedResource')):
            dest=work/'resources'/name
            dest.mkdir(parents=True)
            extra += generate_resources(proj,dest)
        print('Rebuilding',name,flush=True)
        if name=='SetupControls.dll':
            # Remove the obsolete DataGrid helper only when no retained source
            # references any of its public types. Fail closed on new consumers.
            obsolete=[p for p in sources if p.name=='DataGridBooleanNoNull.cs']
            if len(obsolete)!=1: raise RuntimeError('Unexpected legacy DataGrid source list')
            import re
            symbols=r'\b(FormattableTextBoxColumn|FormattableBooleanColumn|DataGridFormatCellEventArgs|BoolValueChangedEventArgs)\b'
            consumers=[p for p in work.rglob('*.cs') if p.name!='DataGridBooleanNoNull.cs'
                       and re.search(symbols,p.read_text(encoding='utf-8-sig',errors='replace'))]
            if consumers: raise RuntimeError('Legacy DataGrid consumers: '+str(consumers))
            sources=[p for p in sources if p not in obsolete]
        compile_cs(name,sources,refs,framework,extra)
        if name=='TvControl.dll' and os.environ.get('GITHUB_ACTIONS')=='true':
            compile_cs('PipeSelfTest.exe',[fake,here/'PipeSelfTest.cs'],'TvControl.dll TvLibrary.Interfaces.dll','')
            try:
                subprocess.run([Path(__file__).resolve().parents[1]/'Engine/PipeSelfTest.exe'],check=True,timeout=40)
            finally:
                for suffix in ('.exe','.dll','.deps.json','.runtimeconfig.json'):
                    (Path(__file__).resolve().parents[1]/'Engine'/('PipeSelfTest'+suffix)).unlink(missing_ok=True)
