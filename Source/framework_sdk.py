"""Compile the current source-prepared engine for the Windows inbox CLR 4."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from modern_port import port_source

ROOT=Path(__file__).resolve().parents[1]
ENGINE=ROOT/'Engine'
FILES=set()
LAUNCHER=set()
COMPILER=None
FRAMEWORK=None

def prepare(compiler,framework,upstream):
    global COMPILER,FRAMEWORK
    COMPILER=Path(compiler).resolve()
    FRAMEWORK=Path(framework).resolve()
    if not (FRAMEWORK/'mscorlib.dll').is_file() or not COMPILER.is_file():
        raise ValueError('Missing Framework 4.8 targeting pack or Roslyn compiler')
    # Gentle is strong-named; its new configuration helper must be strong-named
    # too on Framework CLR. Reuse the pinned upstream build key.
    from prepare_business import REVISION
    keypath='Common-MP-TVE3/External/Gentle.NET/Source/Gentle.Common/Gentle.snk'
    with tempfile.TemporaryDirectory(prefix='mp-net48-key-') as tmp:
        key=Path(tmp)/'Gentle.snk'
        key.write_bytes(subprocess.check_output(['git','-C',str(upstream),'show',REVISION+':'+keypath]))
        compile_cs('MPStandalone.Runtime.dll',[ROOT/'Source/ModernRuntime.cs'],'','',['-keyfile:'+str(key)])

def compile_cs(output,sources,references,framework,extra=()):
    path=Path(output)
    name=path.stem
    launcher=name=='MPStandalone.Bundle'
    test=name in ('CheckKnc','PipeSelfTest','ModernProbe')
    exe=path.suffix.lower()=='.exe'
    flags=['-nologo','-platform:x64','-optimize+','-deterministic+','-langversion:latest',
           '-nostdlib','-define:TRACE;NETFRAMEWORK;NET48','-out:'+str(ENGINE/path)]
    if not exe: flags.append('-target:library')
    if name in ('MPStandalone','MPStandalone.Setup'):
        flags.append('-win32manifest:'+str(ROOT/'Source/Filters.manifest'))
    refs=set(('mscorlib System System.Core System.Configuration System.Data System.Xml '
              'System.Xml.Linq System.Data.DataSetExtensions System.Runtime.Serialization '
              'System.Net.Http System.Drawing System.Windows.Forms System.Security '
              'System.IO.Compression System.IO.Compression.FileSystem Microsoft.CSharp '
              +framework).split())
    for ref in sorted(refs):
        file=FRAMEWORK/(ref+'.dll')
        if not file.is_file(): raise ValueError('Missing Framework reference '+str(file))
        flags.append('-r:'+str(file))
    managed=set(references.split())
    if not launcher and name!='MPStandalone.Runtime':
        managed.add('MPStandalone.Runtime.dll')
    for ref in sorted(managed):
        file=ENGINE/ref
        if not file.is_file(): raise ValueError('Missing managed reference '+str(file))
        flags.append('-r:'+str(file))
    resgen=Path(os.environ['ProgramFiles(x86)'])/'Microsoft SDKs/Windows/v10.0A/bin/NETFX 4.8 Tools/resgen.exe'
    with tempfile.TemporaryDirectory(prefix='mp-net48-') as tmp:
        work=Path(tmp)
        copied=[]
        for i,source in enumerate(sources):
            source=Path(source)
            raw=source.read_bytes()
            if raw.startswith((b'\xff\xfe',b'\xfe\xff')):
                text=raw.decode('utf-16')
            else:
                try: text=raw.decode('utf-8-sig')
                except UnicodeDecodeError:
                    print('Decoding legacy Windows-1252 source:',source,flush=True)
                    text=raw.decode('cp1252')
            text=text.replace('\r\n','\n').replace('\r','\n')
            text=port_source(source,text,name)
            text=re.sub(r'(?m)^[ \t]*\[assembly:\s*(?:System\.Runtime\.Versioning\.)?TargetFramework(?:Attribute)?\s*\([^\n]*\)\][ \t]*\n','',text)
            if name in ('MPStandalone','MPStandalone.Setup','MPStandalone.Bundle'):
                text=re.sub(r'(?m)^[ \t]*\[assembly:\s*(?:System\.Reflection\.)?Assembly(?:FileVersion|InformationalVersion|Product)(?:Attribute)?\s*\([^\n]*\)\][ \t]*$','',text)
            dest=work/(str(i)+'-'+source.name)
            dest.write_text(text,encoding='utf-8-sig')
            copied.append(str(dest))
        meta=work/'StandaloneTarget.cs'
        metadata='[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8")]\n'
        if name in ('MPStandalone','MPStandalone.Setup','MPStandalone.Bundle'):
            metadata+='[assembly: System.Reflection.AssemblyProduct("MediaPortal TV Server Standalone")]\n[assembly: System.Reflection.AssemblyFileVersion("1.39.0.0")]\n[assembly: System.Reflection.AssemblyInformationalVersion("1.39.0-1.0.10")]\n'
        meta.write_text(metadata,encoding='utf-8-sig')
        copied.append(str(meta))
        for i,opt in enumerate(extra):
            if opt.startswith('-resx:'):
                filename,logical=opt.split(':',1)[1].rsplit(',',1)
                resource=work/(str(i)+'.resources')
                subprocess.run([str(resgen),'/useSourcePath',filename,str(resource)],check=True)
                flags.append('-resource:'+str(resource)+','+logical)
            elif opt!='-noconfig':
                flags.append(opt)
        rsp=work/'compile.rsp'
        rsp.write_text('\n'.join(subprocess.list2cmdline([arg]) for arg in flags+copied),encoding='utf-8-sig')
        print('Framework 4.8 building',output,flush=True)
        subprocess.run([str(COMPILER),'-noconfig','@'+str(rsp)],cwd=ENGINE,check=True)
    if not (ENGINE/path).is_file(): raise ValueError('Missing Framework output '+output)
    if launcher: LAUNCHER.add(path.as_posix())
    elif not test: FILES.add(path.as_posix())

def finish():
    if not LAUNCHER: raise ValueError('Missing Framework launcher')
    (ROOT/'framework-files.json').write_text(json.dumps(dict(engine=sorted(FILES),launcher=sorted(LAUNCHER)),indent=2)+'\n',encoding='utf-8')
    print('Framework payload',len(FILES),'rebuilt files; launcher',sorted(LAUNCHER),flush=True)
