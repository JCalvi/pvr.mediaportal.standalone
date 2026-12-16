"""Assemble the runtime from a matching local installation and compile from source."""
from pathlib import Path
import argparse, hashlib, os, shutil, subprocess, tempfile
from prepare_service import prepare

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('mp2_server',type=Path)
parser.add_argument('mp1_source',type=Path)
parser.add_argument('--compiler',default='csc')
parser.add_argument('--framework',type=Path,help='Optional .NET Framework 4.8 reference directory')
parser.add_argument('--filters',type=Path,required=True,help='Source-built x64 native filter directory')
args=parser.parse_args()
engine=root/'Engine'
engine.mkdir(exist_ok=False)
(engine/'Plugins').mkdir()
from build_filters import OUTPUTS
for rel in OUTPUTS:
    name=Path(rel).name
    shutil.copyfile(args.filters/name,engine/name)
for line in (root/'runtime.sha256').read_text().splitlines():
    digest,source,target=line.split()
    path=args.mp2_server/source
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('Different runtime version: '+str(path))
    dest=engine/target
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(path,dest)
from verify_dependencies import stage
stage(engine, root/'dependency-notices')
for path in (root/'templates').iterdir():
    shutil.copyfile(path,engine/path.name)

def compile_cs(output, sources, references, framework, extra=()):
    flags=['-nologo','-platform:x64','-optimize+','-define:TRACE','-out:'+output]
    if output in ('MPStandalone.exe', 'MPStandalone.Setup.exe'): flags.append('-win32manifest:'+str(root/'Source/Filters.manifest'))
    if output.endswith('.dll'): flags.append('-target:library')
    framework='System System.Core System.Configuration '+framework
    if args.framework:
        flags+=['-nostdlib','-noconfig']
        framework+=' mscorlib'
    for name in framework.split():
        flags.append('-r:'+str((args.framework or Path())/(name+'.dll')))
    flags+=['-r:'+x for x in references.split()]
    # Roslyn response files avoid the Windows command line limit for SetupTv.
    with tempfile.TemporaryDirectory() as tmp:
        rsp=Path(tmp)/'compile.rsp'
        rsp.write_text('\n'.join(subprocess.list2cmdline([arg]) for arg in [*flags,*extra,*map(str,sources)] if arg!='-noconfig'),encoding='utf-8-sig')
        subprocess.run([args.compiler,*(['-noconfig'] if args.framework else []),'@'+str(rsp)],cwd=engine,check=True)

# The preview uses the modern SDK for all application assemblies.
from modern_sdk import compile_cs,prepare as prepare_modern,finish as finish_modern
prepare_modern()
shared='TvControl.dll TvLibrary.Interfaces.dll Gentle.Common.dll TVDatabase.dll Gentle.Framework.dll'
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)/'service'
    prepare(args.mp1_source.resolve(),folder)
    from prepare_tuning import build_tuning
    build_tuning(args.mp1_source.resolve(), engine/'Tuning.zip')
    from build_managed import build_managed
    build_managed(args.mp1_source.resolve(), Path(tmp)/'managed', compile_cs)
    from prepare_business import build_business
    build_business(args.mp1_source.resolve(), Path(tmp)/'business', compile_cs)
    from prepare_library import build_library
    build_library(args.mp1_source.resolve(),Path(tmp)/'library',compile_cs)
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        check=engine/'CheckKnc.exe'
        compile_cs(check.name,[root/'Source/CheckKnc.cs'],'','')
        try:
            subprocess.run([check],cwd=engine,check=True,timeout=20)
        finally:
            for suffix in ('.exe','.dll','.deps.json','.runtimeconfig.json'):
                (engine/('CheckKnc'+suffix)).unlink(missing_ok=True)
    # The standalone only hosts TvServiceThread; never build the old SCM shell.
    sources=[p for p in sorted(folder.rglob('*.cs')) if p.name not in
             ('ProjectInstaller.cs','ProjectInstaller.Designer.cs','Service1.Designer.cs')]
    compile_cs('TvService.dll', sources, shared+' Common.Utils.dll PluginBase.dll TvBusinessLayer.dll TvLibrary.Utils.dll TVLibrary.dll DirectShowLib.dll',
               'System.Data System.Xml System.Management System.Windows.Forms System.Drawing')
    from backports import xmltv
    sources,resources=xmltv(args.mp1_source.resolve(),args.mp2_server.resolve(),folder)
    compile_cs("Plugins/XmlTvImport.dll",sources,shared+" Common.Utils.dll SetupControls.dll TvBusinessLayer.dll PluginBase.dll","System.Data System.Drawing System.Web System.Windows.Forms System.Xml System.IO.Compression System.IO.Compression.FileSystem",resources)
compile_cs('KodiTV.Integration.Local.dll',[root/'Source/Provider.cs'],'Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll','')
compile_cs('MPStandalone.exe',[root/'Source/Host.cs',root/'Source/Lifetime.cs',root/'Source/Backup.cs'],shared+' TvService.dll KodiTV.Integration.Local.dll System.Data.SQLite.dll','System.Data System.Xml System.IO.Compression')

compile_cs('MPStandalone.Bundle.exe',[root/'PVR/Bundle.cs'],'','System.IO.Compression System.IO.Compression.FileSystem System.Windows.Forms',['-target:winexe'])
# Native outer launcher; the SDK apphost retains the embedded Bundle.dll name.
(engine/'MPStandalone.Bundle.exe').rename(engine/'MPStandalone.Bundle.Managed.exe')
with tempfile.TemporaryDirectory(prefix='mp-bootstrap-') as tmp:
    subprocess.run(['cmake','-S',str(root/'PVR/Bootstrap'),'-B',tmp,'-G','Visual Studio 17 2022','-A','x64'],check=True)
    subprocess.run(['cmake','--build',tmp,'--config','Release'],check=True)
    shutil.copyfile(Path(tmp)/'Release/MPStandalone.Bundle.exe',engine/'MPStandalone.Bundle.exe')
shutil.copyfile(root/'PVR/Bootstrap/RuntimeBootstrap.ps1',engine/'RuntimeBootstrap.ps1')
from prepare_plugin import prepare_plugin
with tempfile.TemporaryDirectory() as tmp:
    sources,resources=prepare_plugin(Path(tmp))
    compile_cs('Plugins/TVServerKodi.dll',sources,shared+' Common.Utils.dll Gentle.Provider.SQLite.dll log4net.dll Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll PluginBase.dll SetupControls.dll TvBusinessLayer.dll TVLibrary.dll TvLibrary.Utils.dll',
               'System.Data System.Drawing System.Management System.Security System.Windows.Forms System.Xml',resources)
from prepare_setup import prepare_setup
with tempfile.TemporaryDirectory() as tmp:
    sources,resources=prepare_setup(args.mp1_source.resolve(),args.mp2_server.resolve(),Path(tmp)/'setup')
    compile_cs('MPStandalone.Setup.exe',sources+[root/'Source/Backup.cs'],shared+' TvService.dll KodiTV.Integration.Local.dll System.Data.SQLite.dll Common.Utils.dll DirectShowLib.dll PluginBase.dll SetupControls.dll TvBusinessLayer.dll TvLibrary.Utils.dll TVLibrary.dll',
        'System.Data System.Xml System.Windows.Forms System.Drawing System.Web',
        ['-target:winexe','-main:SetupTv.SetupEntry']+resources)

# Modern .NET does not use legacy assembly binding redirects.
# Keep the appSettings file for the process-local configuration overlay.
config='<configuration><appSettings /></configuration>\n'
for name in ('MPStandalone','MPStandalone.Setup'):
    (engine/(name+'.dll.config')).write_text(config,encoding='utf-8')
# The old template is a build input only; do not duplicate it in the payload.
(engine/'MPStandalone.exe.config').unlink(missing_ok=True)
if os.environ.get('GITHUB_ACTIONS')=='true':
    compile_cs('ModernProbe.exe',[root/'Source/ModernProbe.cs'],'TvControl.dll TvLibrary.Interfaces.dll','')
finish_modern()
# A direct-file package must never inherit the discontinued native server.
for path in engine.rglob('*'):
    if path.is_file():
        name=path.name.lower()
        if name in ('streamingserver.dll','livemedia555.dll','live555.dll','webepg.dll','tvthumbnails.dll','mysql.data.dll','gentle.provider.mysql.dll','gentle.provider.sqlserver.dll','upnp.dll') or name.startswith(('system.data.sqlclient','microsoft.data.sqlclient')):
            raise ValueError('Discontinued dependency in package: '+str(path))
        if path.parent == engine/'Plugins' and path.suffix.lower()=='.dll' and name not in ('tvserverkodi.dll','xmltvimport.dll'):
            raise ValueError('Unsupported standalone plugin: '+str(path))
