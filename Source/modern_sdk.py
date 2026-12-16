"""Build the source-prepared TV engine against the modern Windows Desktop SDK.

This is an experimental framework-dependent port, not a Framework compatibility
host. Every rebuilt managed assembly is compiled for net10.0-windows; apphosts
are Windows x64. The ordinary native filter and Kodi builds are unchanged.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from modern_port import port_source

ROOT=Path(__file__).resolve().parents[1]
ENGINE=ROOT/'Engine'
SDK_VERSION='10.0.405'
PACKAGE_VERSION='10.0.16'
PACKAGES=(
    'System.Configuration.ConfigurationManager',
    'System.Management',
    'System.Resources.Extensions',
)
ASSEMBLIES=set()
FILES=set()
LAUNCHER=set()
AUDIT=ROOT/'modern-audit'

def run(*args, **kwargs):
    return subprocess.run([str(x) for x in args],check=True,**kwargs)

def prepare():
    version=subprocess.check_output(['dotnet','--version'],text=True,cwd=ROOT).strip()
    if version!=SDK_VERSION:
        raise RuntimeError('Expected .NET SDK '+SDK_VERSION+'; found '+version)
    AUDIT.mkdir(exist_ok=True)
    # Code referenced by the older application, but not part of the transport.
    compile_cs('MPStandalone.Runtime.dll',[ROOT/'Source/ModernRuntime.cs'],'','')

def put(source,target):
    target.parent.mkdir(exist_ok=True,parents=True)
    if target.exists():
        if source.read_bytes()!=target.read_bytes():
            raise ValueError('Conflicting runtime output: '+str(target))
    else:
        shutil.copyfile(source,target)

def compile_cs(output,sources,references,framework,extra=()):
    output=output.replace('TvService.exe','TvService.dll')
    path=Path(output)
    name=path.stem
    launcher=name=='MPStandalone.Bundle'
    test=name in ('CheckKnc','PipeSelfTest','ModernProbe')
    is_exe=path.suffix.lower()=='.exe'
    winexe='-target:winexe' in extra
    props={
        'TargetFramework':'net10.0-windows',
        'RuntimeIdentifier':'win-x64',
        'PlatformTarget':'x64',
        'SelfContained':'false',
        'UseAppHost':'true' if is_exe else 'false',
        'UseWindowsForms':'true',
        'OutputType':'WinExe' if winexe else ('Exe' if is_exe else 'Library'),
        'AssemblyName':name,
        'EnableDefaultItems':'false',
        'GenerateAssemblyInfo':'false',
        'ImplicitUsings':'disable',
        'Nullable':'disable',
        'AllowUnsafeBlocks':'true' if '-unsafe' in extra else 'false',
        'GenerateResourceUsePreserializedResources':'true',
        'CopyLocalLockFileAssemblies':'true',
        'RestorePackagesWithLockFile':'true',
        'DebugType':'none',
        'DebugSymbols':'false',
        'Deterministic':'true',
        'NuGetAudit':'true',
        'NuGetAuditMode':'all',
        'DefineConstants':'TRACE;NET10_0;NET;NETCOREAPP',
    }
    if name in ('MPStandalone','MPStandalone.Setup'):
        props['ApplicationManifest']=str(ROOT/'Source/Filters.manifest')
    with tempfile.TemporaryDirectory(prefix='mp-net10-') as temp:
        work=Path(temp)
        out=work/'output'
        srcdir=work/'src';srcdir.mkdir()
        project=ET.Element('Project',Sdk='Microsoft.NET.Sdk')
        p=ET.SubElement(project,'PropertyGroup')
        for key,value in props.items(): ET.SubElement(p,key).text=value
        items=ET.SubElement(project,'ItemGroup')
        for i,source in enumerate(sources):
            source=Path(source)
            dest=srcdir/(str(i)+'-'+source.name)
            raw=source.read_bytes()
            if raw.startswith((b'\xff\xfe',b'\xfe\xff')):
                text=raw.decode('utf-16')
            else:
                try:
                    text=raw.decode('utf-8-sig')
                except UnicodeDecodeError:
                    # Legacy Western Windows source predates UTF-8. Never
                    # discard characters; log the file and decode strictly.
                    print('Decoding legacy Windows-1252 source:',source,flush=True)
                    text=raw.decode('cp1252')
            text=text.replace('\r\n','\n').replace('\r','\n')
            text=port_source(source,text,name)
            if name in ('MPStandalone','MPStandalone.Setup','MPStandalone.Bundle'):
                import re
                text=re.sub(r'(?m)^[ \t]*\[assembly:\s*(?:System\.Reflection\.)?Assembly(?:FileVersion|InformationalVersion|Product)(?:Attribute)?\s*\([^\n]*\)\][ \t]*
            ET.SubElement(items,'Compile',Include=str(dest))
        # Legacy assembly metadata is intentionally retained, so the SDK's
        # generated assembly info is disabled. Restore the platform contract
        # normally emitted by the SDK, without suppressing platform analysis.
        platform=srcdir/'StandalonePlatform.cs'
        platform.write_text('[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows7.0")]\n',encoding='utf-8')
        ET.SubElement(items,'Compile',Include=str(platform))
        if name in ('MPStandalone','MPStandalone.Setup','MPStandalone.Bundle'):
            version=srcdir/'StandaloneVersion.cs'
            version.write_text('[assembly: System.Reflection.AssemblyProduct("MediaPortal TV Server Standalone")]\n[assembly: System.Reflection.AssemblyFileVersion("1.39.0.0")]\n[assembly: System.Reflection.AssemblyInformationalVersion("1.39.0-1.0.8")]\n',encoding='utf-8')
            ET.SubElement(items,'Compile',Include=str(version))
        for opt in extra:
            if opt.startswith('-define:'):
                p.find('DefineConstants').text+=';'+opt.split(':',1)[1]
            elif opt.startswith('-main:'):
                ET.SubElement(p,'StartupObject').text=opt.split(':',1)[1]
            elif opt.startswith('-keyfile:'):
                ET.SubElement(p,'SignAssembly').text='true'
                ET.SubElement(p,'AssemblyOriginatorKeyFile').text=str(Path(opt.split(':',1)[1]).resolve())
            elif opt.startswith('-win32icon:'):
                ET.SubElement(p,'ApplicationIcon').text=str(Path(opt.split(':',1)[1]).resolve())
            elif opt.startswith(('-resource:','-resx:')):
                filename,logical=opt.split(':',1)[1].rsplit(',',1)
                item=ET.SubElement(items,'EmbeddedResource',Include=str(Path(filename).resolve()))
                ET.SubElement(item,'LogicalName').text=logical
                ET.SubElement(item,'WithCulture').text='false'
            elif opt not in ('-unsafe','-target:winexe','-noconfig'):
                raise ValueError('Unsupported modern compiler option '+opt)
        refs={r.replace('TvService.exe','TvService.dll') for r in references.split()}
        if not launcher and name!='MPStandalone.Runtime':
            refs.add('MPStandalone.Runtime.dll')
        # Include all already rebuilt application libraries in the executable
        # dependency manifest; runtime plugin loading still uses the fixed paths.
        if is_exe and not launcher and not test:
            refs.update(ASSEMBLIES)
        for ref in sorted(refs):
            file=(ENGINE/ref).resolve()
            if not file.is_file(): raise ValueError('Missing assembly '+str(file))
            item=ET.SubElement(items,'Reference',Include=file.stem)
            ET.SubElement(item,'HintPath').text=str(file)
            ET.SubElement(item,'Private').text='true'
        if not launcher:
            # Keep only the compatibility packages actually needed by this
            # compilation; referenced libraries carry their own assembly refs.
            selected={'System.Configuration.ConfigurationManager'}
            if 'System.Management' in framework.split():
                selected.add('System.Management')
            if any(opt.startswith('-resx:') for opt in extra):
                selected.add('System.Resources.Extensions')
            for package in sorted(selected):
                if package not in PACKAGES: raise ValueError('Unknown package '+package)
                ET.SubElement(items,'PackageReference',Include=package,Version='['+PACKAGE_VERSION+']')
        csproj=work/(name+'.csproj')
        ET.ElementTree(project).write(csproj,encoding='utf-8',xml_declaration=True)
        # The candidate records the complete restored dependency graph. No
        # release until these locks and package notices have been reviewed.
        print('Modern SDK building',output,flush=True)
        try:
            run('dotnet','build',csproj,'-c','Release','-o',out,
                '-p:RestoreConfigFile='+str(ROOT/'Source/ModernNuGet.Config'),'--nologo',
                '-v:minimal',cwd=ROOT)
        finally:
            lock=work/'packages.lock.json'
            if lock.exists(): shutil.copyfile(lock,AUDIT/(name+'.packages.lock.json'))
        main=out/(name+'.dll')
        if not main.is_file(): raise ValueError('Missing modern output '+str(main))
        destination=ENGINE/path.parent/main.name
        put(main,destination)
        if not launcher and not test:
            ASSEMBLIES.add(path.as_posix().replace('.exe','.dll')) if not is_exe else None
            FILES.add(destination.relative_to(ENGINE).as_posix())
        for file in out.rglob('*'):
            if not file.is_file() or file==main: continue
            rel=file.relative_to(out)
            if file.suffix.lower() in ('.pdb','.xml','.lib','.exp') or file.name.endswith('.config'):continue
            if file.name==name+'.exe' or file.name in (name+'.deps.json',name+'.runtimeconfig.json'):
                if is_exe:
                    dest=ENGINE/path.parent/file.name
                    put(file,dest)
                    if not launcher and not test: FILES.add(dest.relative_to(ENGINE).as_posix())
                continue
            # Other rebuilt libraries already have their intended locations.
            match=next((a for a in ASSEMBLIES if Path(a).name==file.name),None)
            if match:
                if file.read_bytes()!=(ENGINE/match).read_bytes():
                    raise ValueError('Different referenced assembly '+file.name)
                continue
            if launcher:
                raise ValueError('Unexpected external launcher dependency '+str(rel))
            dest=ENGINE/rel
            put(file,dest)
            if not test: FILES.add(dest.relative_to(ENGINE).as_posix())
        if launcher:
            LAUNCHER.update(name+x for x in ('.exe','.Managed.exe','.dll','.deps.json','.runtimeconfig.json'))
            LAUNCHER.add('RuntimeBootstrap.ps1')
        if is_exe and not (ENGINE/path).is_file():
            raise ValueError('Missing Windows apphost '+output)
        if not is_exe and not test:
            ASSEMBLIES.add(path.as_posix())

def finish():
    if not LAUNCHER: raise ValueError('Missing modern launcher')
    (ROOT/'modern-files.json').write_text(json.dumps(dict(engine=sorted(FILES),launcher=sorted(LAUNCHER)),indent=2)+'\n',encoding='utf-8')
    print('Modern payload',len(FILES),'SDK-built or restored files; launcher',sorted(LAUNCHER),flush=True)
, '', text)
            dest.write_text(text,encoding='utf-8-sig')
            ET.SubElement(items,'Compile',Include=str(dest))
        # Legacy assembly metadata is intentionally retained, so the SDK's
        # generated assembly info is disabled. Restore the platform contract
        # normally emitted by the SDK, without suppressing platform analysis.
        platform=srcdir/'StandalonePlatform.cs'
        platform.write_text('[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows7.0")]\n',encoding='utf-8')
        ET.SubElement(items,'Compile',Include=str(platform))
        for opt in extra:
            if opt.startswith('-define:'):
                p.find('DefineConstants').text+=';'+opt.split(':',1)[1]
            elif opt.startswith('-main:'):
                ET.SubElement(p,'StartupObject').text=opt.split(':',1)[1]
            elif opt.startswith('-keyfile:'):
                ET.SubElement(p,'SignAssembly').text='true'
                ET.SubElement(p,'AssemblyOriginatorKeyFile').text=str(Path(opt.split(':',1)[1]).resolve())
            elif opt.startswith('-win32icon:'):
                ET.SubElement(p,'ApplicationIcon').text=str(Path(opt.split(':',1)[1]).resolve())
            elif opt.startswith(('-resource:','-resx:')):
                filename,logical=opt.split(':',1)[1].rsplit(',',1)
                item=ET.SubElement(items,'EmbeddedResource',Include=str(Path(filename).resolve()))
                ET.SubElement(item,'LogicalName').text=logical
                ET.SubElement(item,'WithCulture').text='false'
            elif opt not in ('-unsafe','-target:winexe','-noconfig'):
                raise ValueError('Unsupported modern compiler option '+opt)
        refs={r.replace('TvService.exe','TvService.dll') for r in references.split()}
        if not launcher and name!='MPStandalone.Runtime':
            refs.add('MPStandalone.Runtime.dll')
        # Include all already rebuilt application libraries in the executable
        # dependency manifest; runtime plugin loading still uses the fixed paths.
        if is_exe and not launcher and not test:
            refs.update(ASSEMBLIES)
        for ref in sorted(refs):
            file=(ENGINE/ref).resolve()
            if not file.is_file(): raise ValueError('Missing assembly '+str(file))
            item=ET.SubElement(items,'Reference',Include=file.stem)
            ET.SubElement(item,'HintPath').text=str(file)
            ET.SubElement(item,'Private').text='true'
        if not launcher:
            # Keep only the compatibility packages actually needed by this
            # compilation; referenced libraries carry their own assembly refs.
            selected={'System.Configuration.ConfigurationManager'}
            if 'System.Management' in framework.split():
                selected.add('System.Management')
            if any(opt.startswith('-resx:') for opt in extra):
                selected.add('System.Resources.Extensions')
            for package in sorted(selected):
                if package not in PACKAGES: raise ValueError('Unknown package '+package)
                ET.SubElement(items,'PackageReference',Include=package,Version='['+PACKAGE_VERSION+']')
        csproj=work/(name+'.csproj')
        ET.ElementTree(project).write(csproj,encoding='utf-8',xml_declaration=True)
        # The candidate records the complete restored dependency graph. No
        # release until these locks and package notices have been reviewed.
        print('Modern SDK building',output,flush=True)
        try:
            run('dotnet','build',csproj,'-c','Release','-o',out,
                '-p:RestoreConfigFile='+str(ROOT/'Source/ModernNuGet.Config'),'--nologo',
                '-v:minimal',cwd=ROOT)
        finally:
            lock=work/'packages.lock.json'
            if lock.exists(): shutil.copyfile(lock,AUDIT/(name+'.packages.lock.json'))
        main=out/(name+'.dll')
        if not main.is_file(): raise ValueError('Missing modern output '+str(main))
        destination=ENGINE/path.parent/main.name
        put(main,destination)
        if not launcher and not test:
            ASSEMBLIES.add(path.as_posix().replace('.exe','.dll')) if not is_exe else None
            FILES.add(destination.relative_to(ENGINE).as_posix())
        for file in out.rglob('*'):
            if not file.is_file() or file==main: continue
            rel=file.relative_to(out)
            if file.suffix.lower() in ('.pdb','.xml','.lib','.exp') or file.name.endswith('.config'):continue
            if file.name==name+'.exe' or file.name in (name+'.deps.json',name+'.runtimeconfig.json'):
                if is_exe:
                    dest=ENGINE/path.parent/file.name
                    put(file,dest)
                    if not launcher and not test: FILES.add(dest.relative_to(ENGINE).as_posix())
                continue
            # Other rebuilt libraries already have their intended locations.
            match=next((a for a in ASSEMBLIES if Path(a).name==file.name),None)
            if match:
                if file.read_bytes()!=(ENGINE/match).read_bytes():
                    raise ValueError('Different referenced assembly '+file.name)
                continue
            if launcher:
                raise ValueError('Unexpected external launcher dependency '+str(rel))
            dest=ENGINE/rel
            put(file,dest)
            if not test: FILES.add(dest.relative_to(ENGINE).as_posix())
        if launcher:
            LAUNCHER.update(name+x for x in ('.exe','.dll','.deps.json','.runtimeconfig.json'))
        if is_exe and not (ENGINE/path).is_file():
            raise ValueError('Missing Windows apphost '+output)
        if not is_exe and not test:
            ASSEMBLIES.add(path.as_posix())

def finish():
    if not LAUNCHER: raise ValueError('Missing modern launcher')
    (ROOT/'modern-files.json').write_text(json.dumps(dict(engine=sorted(FILES),launcher=sorted(LAUNCHER)),indent=2)+'\n',encoding='utf-8')
    print('Modern payload',len(FILES),'SDK-built or restored files; launcher',sorted(LAUNCHER),flush=True)
