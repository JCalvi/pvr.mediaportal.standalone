"""Regression checks against the actual compiled x64 installer payload."""
from pathlib import Path
import sqlite3, zipfile, hashlib, sys
import dnfile
from dncil.cil.body.reader import read_method_body_from_bytes

root = Path(__file__).resolve().parents[1]
engine = root/'Engine'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def check_control(name, expected):
    image=dnfile.dnPE(str(engine/name))
    require(image.FILE_HEADER.Machine==0x8664, name+' must be x64')
    counts=[0,0,0]
    for method in image.net.mdtables.MethodDef:
        if not method.Rva:
            continue
        code=read_method_body_from_bytes(image.get_data(method.Rva,100000)).instructions
        for index, op in enumerate(code):
            if op.mnemonic not in ('newobj','call','callvirt') or op.operand.table!=10:
                continue
            ref=image.net.mdtables.MemberRef.rows[op.operand.rid-1]
            call=str(getattr(ref.Class.row,'TypeName',''))+'.'+str(ref.Name)
            require(call not in ('Dns.GetHostName','Environment.get_MachineName'),name+' uses machine name in '+str(method.Name))
            targets=('VirtualCard..ctor','RemoteControl.set_HostName','VirtualCard.set_RemoteServer')
            if call in targets:
                previous=code[index-1]
                require(previous.mnemonic=='ldstr' and str(image.net.user_strings.get(previous.operand.rid))=='127.0.0.1',
                        name+' unexpected target in '+str(method.Name)+' for '+call)
                counts[targets.index(call)]+=1
    require(counts==expected, name+' review changed control paths '+str(counts))
    print(name,counts,'virtual cards, controller assignments, card server assignments')

def check_database_dependencies():
    forbidden = ('castle.core', 'castle.windsor', 'mysql.data', 'system.data.sqlclient', 'microsoft.data.sqlclient', 'powerscheduler.interfaces', 'system.serviceprocess.servicecontroller', 'system.diagnostics.performancecounter', 'gentle.provider.mysql', 'gentle.provider.sqlserver', 'httpserver', 'upnp', 'microsoft.owin', 'owin', 'mediaportal.utilities', 'ionic.zip', 'dxerr9', 'webepg')
    for path in sorted(engine.rglob('*')):
        if path.suffix.lower() not in ('.dll', '.exe'):
            continue
        require(not any(path.stem.lower().startswith(x) for x in forbidden),
                'Forbidden database provider: ' + str(path))
        image = dnfile.dnPE(str(path))
        try:
            if image.net is None:
                continue
            modules = getattr(image.net.mdtables, 'ModuleRef', None)
            if modules is not None:
                for module in modules.rows:
                    require(str(module.Name).lower() != 'dxerr9.dll', str(path) + ' imports DXErr9')
            refs = getattr(image.net.mdtables, 'AssemblyRef', None)
            if refs is not None:
                for ref in refs.rows:
                    name = str(ref.Name).lower()
                    require(not any(name.startswith(x) for x in forbidden),
                            str(path) + ' references ' + name)
        finally:
            image.close()
    print('Verified no external database-provider assembly references in engine')

def check_discontinued_tuners():
    # Preserve the shared serialized channel/card data types for schema 61
    # imports. Reject executable tuner graphs and their UI, not legacy rows.
    forbidden={'tvcardanalog','analogsubchannel','analogscanning','tvcardhdpvr',
               'hdpvrchannel','tvcarddvbip','tvcarddvbipbuiltin','tvcarddvbipelecard',
               'dvbipscanning','cardanalog','carddvbip','formanalogtuningdetail',
               'formdvbiptuningdetail','thirdpartychecks','tunerdri',
               'radiowebstreamcard','formwebstreamtuningdetail','searchshoutcast',
               'rtspstreaming','rtspstream'}
    for path in sorted(engine.rglob('*.dll')):
        image=dnfile.dnPE(str(path))
        try:
            if image.net is None: continue
            for table_name in ('TypeDef','TypeRef'):
                table=getattr(image.net.mdtables,table_name,None)
                if table is None: continue
                for row in table.rows:
                    require(str(row.TypeName).lower() not in forbidden,
                            str(path)+' contains discontinued tuner type '+str(row.TypeName))
            resources=getattr(image.net.mdtables,'ManifestResource',None)
            if resources is not None:
                for row in resources.rows:
                    name=str(row.Name).lower()
                    require(not any(name.endswith('.'+kind+'.resources') for kind in forbidden),
                            str(path)+' contains discontinued setup resource '+str(row.Name))
        finally: image.close()
    print('Verified obsolete tuner implementations and setup forms absent from compiled assemblies')

sys.path.insert(0,str(root/'Source'))
from verify_dependencies import verify
verify(engine,root/'dependency-notices')
check_database_dependencies()
check_discontinued_tuners()
for path in engine.rglob('*'):
    require(path.name.lower() not in ('streamingserver.dll','livemedia555.dll','live555.dll'),
            'Legacy streaming binary: '+str(path))
# Ensure the shipped controller and service cannot activate the old remoting
# transport. The framework still contains historical types; check actual metadata.
for name in ('TvControl.dll','TvService.dll','MPStandalone.dll','MPStandalone.Setup.dll'):
    image=dnfile.dnPE(str(engine/name))
    try:
        for ref in image.net.mdtables.TypeRef.rows:
            namespace=str(ref.TypeNamespace)
            require(not namespace.startswith('System.Runtime.Remoting') and
                    str(ref.TypeName)!='BinaryFormatter',name+' references legacy transport '+namespace+'.'+str(ref.TypeName))
    finally: image.close()
print('Verified controller, host and configuration have no legacy remoting transport references')
# Every native image and rebuilt managed image must be x64. Only the four
# untouched pure-IL NuGet libraries may use an AnyCPU PE32 container.
from build_filters import OUTPUTS
from build_managed import OUTPUTS as MANAGED
required = {Path(p).name for p in OUTPUTS} | set(MANAGED) | {
    'e_sqlite3.dll','MPStandalone.dll','MPStandalone.Setup.dll','TvService.dll',
    'MPStandalone.exe','MPStandalone.Setup.exe','MPStandalone.Bundle.dll','MPStandalone.Runtime.dll',
    'MPStandalone.Bundle.exe','MPStandalone.Bundle.Managed.exe','KodiTV.Integration.Local.dll','TvBusinessLayer.dll',
    'TVLibrary.dll','TVServerKodi.dll','XmlTvImport.dll'}
for path in engine.rglob('*'):
    if path.suffix.lower() not in ('.dll','.exe','.ax'): continue
    image=dnfile.dnPE(str(path))
    try:
        if path.name in required or image.net is None:
            require(image.FILE_HEADER.Machine==0x8664, 'Non-x64 runtime image: '+str(path))
        else:
            require(image.FILE_HEADER.Machine==0x8664 or
                    (image.net.Flags.CLR_ILONLY and not image.net.Flags.CLR_32BITREQUIRED),
                    '32-bit-only managed dependency: '+str(path))
    finally: image.close()
print('Verified all native and rebuilt managed images are x64')
bootstrap=dnfile.dnPE(str(engine/'MPStandalone.Bundle.exe'))
try:
    require(bootstrap.net is None,'Bootstrap must start without a managed runtime')
finally: bootstrap.close()
require((engine/'RuntimeBootstrap.ps1').is_file(),'Missing private runtime provisioning script')
print('Verified native bootstrap and provisioning script')
for path in engine.rglob('*.dll'):
    if path.name in required and path.name!='e_sqlite3.dll' and path.name!='StreamingServer.dll':
        image=dnfile.dnPE(str(path))
        try:
            require(image.net is not None and b'.NETCoreApp,Version=v10.0' in path.read_bytes(),
                    'Not rebuilt for .NET 10: '+str(path))
        finally: image.close()
print('Verified modern .NET 10 target framework in rebuilt managed assemblies')
check_control('MPStandalone.Setup.dll',[6,4,0])
# RTSP URL methods GetStreamingUrl and GetRecordingUrl no longer forward
# to a slave controller. All remaining assignments must still target loopback.
check_control('TvService.dll',[8,56,2])
check_control('MPStandalone.dll',[0,3,0])
for line in (root/'runtime.sha256').read_text().splitlines():
    digest,_,rel=line.split()
    require(hashlib.sha256((engine/rel).read_bytes()).hexdigest()==digest,rel)
with sqlite3.connect((engine/'Empty.tve3').as_uri()+'?mode=ro&immutable=1',uri=True) as db:
    require(db.execute('pragma integrity_check').fetchone()==('ok',),'Invalid seed')
    require(db.execute('select versionNumber from version').fetchone()==(61,),'Expected schema 61')
    for table in ('channel','recording','schedule','server','card'):
        require(db.execute('select count(*) from '+table).fetchone()==(0,), 'Seed contains '+table)
with zipfile.ZipFile(engine/'Tuning.zip') as z:
    require(z.testzip() is None,'Tuning data damaged')
    names = z.namelist()
    require(len(names) == len(set(names)), 'Duplicate tuning file')
    require(not any(n.lower().startswith('tuningparameters/dvbip/') for n in names),'Obsolete IPTV tuning data')
    require('xmltv/xmltv.dtd' in names and any(n.startswith('TuningParameters/dvbt/') for n in names), 'Missing tuning definitions')
    require(all(n.startswith('TuningParameters/') or n == 'xmltv/xmltv.dtd' for n in names), 'Unexpected legacy tuning data')
if len(sys.argv)>1:
    unpacked=Path(sys.argv[1])
    files={p.relative_to(root) for p in engine.rglob('*') if p.is_file()}
    files.update(map(Path,['1-Check.cmd','2-Console.cmd','Stop.cmd','KeepRunning.cmd','Settings.config','LICENSE','CHANGELOG.md','Installer/Standalone.md']))
    files.discard(Path('Engine/MPStandalone.Bundle.exe'))  # Native add-on only
    actual={p.relative_to(unpacked) for p in unpacked.rglob('*') if p.is_file() and p.relative_to(unpacked).parts[0]!='$PLUGINSDIR'}
    # Some 7-Zip versions reconstruct the uninstaller generated by WriteUninstaller.
    # It is not an application payload and has no source file to compare.
    actual.discard(Path('Uninstall.exe'))
    require(files==actual,'Unexpected installer contents '+str(files^actual))
    for p in files:
        require(p.suffix.lower() not in ('.s3db','.log','.vbs') and (root/p).read_bytes()==(unpacked/p).read_bytes(),str(p))
    print('Verified',len(files),'installer files')
