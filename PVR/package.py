"""Verify the native library and produce one Kodi-installable ZIP."""
from pathlib import Path
import ctypes,hashlib,shutil,subprocess,sys,zipfile,xml.etree.ElementTree as ET
root=Path(__file__).resolve().parents[1]
folder=Path(sys.argv[1]).resolve()
addon=folder/'pvr.mediaportal.standalone'
lib=addon/'pvr.mediaportal.standalone.dll'
shutil.copy(folder/'build/Release'/lib.name,lib)
dll=ctypes.CDLL(str(lib))
assert dll.ADDON_Create
dll.ADDON_GetTypeVersion.restype=ctypes.c_char_p
api=dll.ADDON_GetTypeVersion(107).decode()
manifest=ET.parse(addon/'addon.xml')
assert api==manifest.find(".//import[@addon='kodi.binary.instance.pvr']").get('version')
assert api=={'21':'8.3.0','22':'9.2.0'}[sys.argv[2]]
engine=root/'Engine'
import json
modern=json.loads((root/'modern-files.json').read_text(encoding='utf-8'))
for name in modern['launcher']:
    shutil.copy(engine/name,addon)
assert manifest.getroot().get('id')==addon.name
assert manifest.getroot().get('name')=='MediaPortal PVR Standalone Client'
shutil.copytree(root/'Notices',addon/'Notices')
shutil.copy(root/'LICENSE',addon)
shutil.copy(root/'DISTRIBUTION.md',addon)
shutil.copy(root/'THIRD_PARTY.md',addon)
shutil.copy(root/'BUILDING.md',addon)
shutil.copy(root/'SOURCE.md',addon)
(addon/'SOURCE-REVISION.txt').write_text(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True),encoding='ascii')
shutil.copy(root/'PVR/README.md',addon)
files=[line.split()[2] for line in (root/'runtime.sha256').read_text().splitlines()]
sys.path.insert(0,str(root/'Source'))
from verify_dependencies import OUTPUTS as DEPENDENCY_OUTPUTS, verify
verify(engine,root/'dependency-notices')
shutil.copytree(root/'dependency-notices',addon/'Notices'/'NuGet')
# Preserve all restored package identities and upstream legal material.
from modern_notices import collect
collect(root/'modern-audit',addon/'Notices'/'ModernNuGet')

files += DEPENDENCY_OUTPUTS
from build_filters import OUTPUTS
files += [Path(rel).name for rel in OUTPUTS]
from build_managed import OUTPUTS as MANAGED_OUTPUTS
files += MANAGED_OUTPUTS
files+=modern['engine']+['Tuning.zip','Gentle.template','MPStandalone.dll.config','MPStandalone.Setup.dll.config']
files=sorted(set(files))
assert not any(Path(n).name.startswith(('ModernProbe','CheckKnc','PipeSelfTest','MPStandalone.Bundle')) for n in files)
assert 'MPStandalone.dll' in files and 'MPStandalone.runtimeconfig.json' in files
assert 'MPStandalone.Setup.dll' in files and 'TvService.dll' in files
for name in ('MPStandalone','MPStandalone.Setup'):
    runtime=json.loads((engine/(name+'.runtimeconfig.json')).read_text())
    assert runtime['runtimeOptions']['tfm']=='net10.0'
with zipfile.ZipFile(addon/'runtime.dat','w',compression=8) as z:
    z.write(root/'Settings.config','Settings.config')
    for name in sorted(files):
        assert (engine/name).resolve().is_relative_to(engine) and Path(name).suffix.lower() not in ['.s3db','.log','.vbs']
        z.write(engine/name,'Engine/'+name)
# Inspect the actual payload, including subdirectories, before staging it.
excluded=set('powerscheduler.interfaces.dll system.data.sqlclient.dll microsoft.data.sqlclient.dll system.serviceprocess.servicecontroller.dll system.diagnostics.performancecounter.dll castle.core.dll castle.windsor.dll castle.config mpfilewriter.ax mpiptvsource.ax mpiptv_file.dll mpiptv_http.dll mpiptv_rtp.dll mpiptv_rtsp.dll mpiptv_udp.dll mpiptvsource.ini sqlite.interop.dll tsmuxer.ax webepg.dll httpserver.dll mediaportal.utilities.dll upnp.dll microsoft.owin.dll microsoft.owin.hosting.dll microsoft.owin.host.httplistener.dll owin.dll dxerr9.dll ionic.zip.dll mysql.data.dll gentle.provider.mysql.dll gentle.provider.mysql.interceptor.dll gentle.provider.sqlserver.dll kncbdactrl.dll pdmpgmux.ax tevii.dll hauppauge.dll hcwwintvci.dll ttbdadrvapi_dll.dll ttdvbacc.dll tvthumbnails.dll mediainfo.wrapper.dll mediainfo.dll libcrypto-3.dll libssl-3.dll libcurl.dll'.split())
with zipfile.ZipFile(addon/'runtime.dat') as payload:
    assert 'Engine/TVLibrary.dll' in payload.namelist()
    assert not excluded.intersection(Path(n).name.lower() for n in payload.namelist())
    print('Engine bytes before compression:',sum(i.file_size for i in payload.infolist()))
version=manifest.getroot().get('version')
(addon/'runtime.version').write_text(version+'\n',encoding='ascii')
subprocess.run([addon/'MPStandalone.Bundle.exe','--stage'],check=True,timeout=45)
dest=Path.home()/'AppData/Local/MPStandalone/Runtime'/version
assert (dest/'.payload-sha256').read_text().strip()==hashlib.sha256((addon/'runtime.dat').read_bytes()).hexdigest().upper()
initialization={'Empty.tve3','Tuning.zip'}
assert not (dest/'Settings.config').exists()
assert (dest/'.package-path').read_text()==str(addon/'runtime.dat')
for name in files:
    if name in initialization:
        assert not (dest/'Engine'/name).exists(),name
    else:
        assert (dest/'Engine'/name).read_bytes()==(engine/name).read_bytes(),name
with zipfile.ZipFile(addon/'runtime.dat') as payload:
    assert payload.read('Settings.config')==(root/'Settings.config').read_bytes()
    for name in initialization:
        assert payload.read('Engine/'+name)==(engine/name).read_bytes(),name
print('Verified native DLL, API',api,'and staged',len(files)-len(initialization),'engine files; defaults remain in package')
out=root/'dist'
out.mkdir(exist_ok=True)
target=out/('pvr.mediaportal.standalone-'+manifest.getroot().get('version')+'-Kodi'+sys.argv[2]+'-windows-x64.zip')
with zipfile.ZipFile(target,'w',compression=8) as z:
    for p in sorted(addon.rglob('*')):
        if p.is_file():
            assert p.suffix.lower() not in ('.s3db','.log','.vbs')
            z.write(p,p.relative_to(folder))
with zipfile.ZipFile(target) as z:
    assert z.testzip()==None and 'pvr.mediaportal.standalone/addon.xml' in z.namelist()
    assert not any(name.lower().endswith('.zip') for name in z.namelist())
    assert z.read('pvr.mediaportal.standalone/runtime.dat') == (addon/'runtime.dat').read_bytes()
    installed=folder/'installed'
    installed.mkdir()
    z.extractall(installed)
digest=hashlib.sha256(target.read_bytes()).hexdigest()
target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n',encoding='ascii',newline='\n')
print(target.name,digest)
