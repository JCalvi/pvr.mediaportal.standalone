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
    build_library(args.mp1_source.resolve(),compile_cs)
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        check=engine/'CheckKnc.exe'
        compile_cs(check.name,[root/'Source/CheckKnc.cs'],'','')
        try:
            subprocess.run([check],cwd=engine,check=True,timeout=20)
        finally:
            check.unlink()
    compile_cs('TvService.exe', sorted(folder.rglob('*.cs')), shared+' Common.Utils.dll PluginBase.dll TvBusinessLayer.dll TvLibrary.Utils.dll TVLibrary.dll DirectShowLib.dll',
               'System.Data System.Xml System.ServiceProcess System.Configuration.Install System.Management System.Runtime.Remoting System.Windows.Forms System.Drawing')
    from backports import xmltv
    sources,resources=xmltv(args.mp1_source.resolve(),args.mp2_server.resolve(),folder)
    compile_cs("Plugins/XmlTvImport.dll",sources,shared+" Common.Utils.dll SetupControls.dll TvBusinessLayer.dll PluginBase.dll PowerScheduler.Interfaces.dll","System.Data System.Drawing System.Web System.Windows.Forms System.Xml System.IO.Compression System.IO.Compression.FileSystem",resources)
compile_cs('KodiTV.Integration.Local.dll',[root/'Source/Provider.cs'],'Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll','')
compile_cs('MPStandalone.exe',[root/'Source/Host.cs',root/'Source/Lifetime.cs',root/'Source/Backup.cs'],shared+' TvService.exe KodiTV.Integration.Local.dll System.Data.SQLite.dll','System.Data System.Xml System.ServiceProcess System.IO.Compression')

compile_cs('MPStandalone.Bundle.exe',[root/'PVR/Bundle.cs'],'','System.IO.Compression System.IO.Compression.FileSystem System.Windows.Forms',['-target:winexe'])
from prepare_plugin import prepare_plugin
with tempfile.TemporaryDirectory() as tmp:
    sources,resources=prepare_plugin(Path(tmp))
    compile_cs('Plugins/TVServerKodi.dll',sources,shared+' Common.Utils.dll Gentle.Provider.SQLite.dll log4net.dll Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll PluginBase.dll SetupControls.dll TvBusinessLayer.dll TVLibrary.dll TvLibrary.Utils.dll',
               'System.Data System.Drawing System.Management System.Security System.Windows.Forms System.Xml System.Runtime.Remoting',resources)
from prepare_setup import prepare_setup
with tempfile.TemporaryDirectory() as tmp:
    sources,resources=prepare_setup(args.mp1_source.resolve(),args.mp2_server.resolve(),Path(tmp)/'setup')
    compile_cs('MPStandalone.Setup.exe',sources+[root/'Source/Backup.cs'],shared+' TvService.exe KodiTV.Integration.Local.dll System.Data.SQLite.dll Common.Utils.dll DirectShowLib.dll PluginBase.dll SetupControls.dll TvBusinessLayer.dll TvLibrary.Utils.dll TVLibrary.dll',
        'System.Data System.Xml System.ServiceProcess System.Management System.Runtime.Remoting System.Windows.Forms System.Drawing System.Web System.Web.Services System.Deployment',
        ['-target:winexe','-main:SetupTv.SetupEntry']+resources)

# Setup is a remoting client. Only the host may bind the controller endpoint.
# All managed engine code is rebuilt; redirect any third-party strong-name
# references to the actual NuGet assembly identity, not the package version.
import re
config=(root/'templates/MPStandalone.exe.config').read_text()
for name in ('log4net','System.Data.SQLite'):
    env=dict(os.environ, MP_ASSEMBLY=str(engine/(name+'.dll')))
    identity=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',
        "$a=[Reflection.AssemblyName]::GetAssemblyName($env:MP_ASSEMBLY); "
        "$a.Version.ToString(); [BitConverter]::ToString($a.GetPublicKeyToken()).Replace('-','').ToLowerInvariant()"],
        env=env,text=True).splitlines()
    version,token=identity
    if token:
        binding=f'<dependentAssembly><assemblyIdentity name="{name}" publicKeyToken="{token}" culture="neutral" /><bindingRedirect oldVersion="0.0.0.0-{version}" newVersion="{version}" /></dependentAssembly>'
        config=config.replace('</assemblyBinding>',binding+'\n    </assemblyBinding>')
(engine/'MPStandalone.exe.config').write_text(config)
start=config.index('<system.runtime.remoting>')
end=config.index('</system.runtime.remoting>')+len('</system.runtime.remoting>')
(engine/'MPStandalone.Setup.exe.config').write_text(config[:start]+config[end:])
