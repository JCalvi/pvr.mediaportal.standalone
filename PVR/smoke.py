"""End-to-end engine test. Run only on a disposable Windows CI runner."""
from pathlib import Path
import os, subprocess, sys, socket, time, hashlib
if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("RUNNER_ENVIRONMENT")!="github-hosted":
    raise SystemExit("Requires a clean GitHub-hosted runner")
root=Path(os.environ['LOCALAPPDATA'])/'MPStandalone'
if (root/'MP2TVE_3.s3db').exists(): raise SystemExit("Expected a clean test profile")
folder=Path(sys.argv[1]).resolve()/'installed'/'pvr.mediaportal.standalone'
version=(folder/'runtime.version').read_text().strip()
runtime=root/'Runtime'
engine=runtime/version/'Engine'
assert version=='1.0.9'
assert (engine.parent/'.payload-sha256').read_text().strip()==hashlib.sha256((folder/'runtime.dat').read_bytes()).hexdigest().upper()
host=engine/'MPStandalone.exe'
bundle=folder/'MPStandalone.Bundle.exe'
def start():
    now=time.monotonic()
    rc=subprocess.run([bundle,'--start'],timeout=425).returncode
    print('Engine start',rc,round(time.monotonic()-now,2),'s',flush=True)
    if rc!=65536+9596: raise RuntimeError('No READY signal or incorrect port')
try:
    import io, zipfile
    subprocess.run([bundle,'--stage'],check=True,timeout=45)
    assert (engine.parent/'.package-path').read_text()==str(folder/'runtime.dat')
    assert not (engine/'Tuning.zip').exists() and not (engine/'Empty.tve3').exists()
    assert not (engine.parent/'Settings.config').exists()
    assert not (root/'MP2TVE_3.s3db').exists()
    dll=engine/'TsWriter.ax'
    original_dll=dll.read_bytes()
    dll.unlink()
    subprocess.run([bundle,'--stage'],check=True,timeout=45)
    assert dll.read_bytes()==original_dll
    damaged=bytearray(original_dll)
    damaged[-1]^=1
    dll.write_bytes(damaged)
    subprocess.run([bundle,'--stage'],check=True,timeout=45)
    assert dll.read_bytes()==original_dll
    subprocess.run([host,'--check'],timeout=45,check=True)
    with zipfile.ZipFile(folder/'runtime.dat') as payload:
        with zipfile.ZipFile(io.BytesIO(payload.read('Engine/Tuning.zip'))) as tuning:
            names=tuning.namelist()
            assert all((root/name).read_bytes()==tuning.read(name) for name in names)
            test_name=next(n for n in names if n.startswith('TuningParameters/dvbt/'))
            missing=root/test_name
            original=tuning.read(test_name)
            custom_name=next(n for n in names if n.startswith('TuningParameters/') and n!=test_name)
    assert (root/'MP2TVE_3.s3db').is_file()
    missing.unlink()
    (root/'xmltv/xmltv.dtd').unlink()
    custom_tuning=root/custom_name
    custom_bytes=custom_tuning.read_bytes()+b'\n'
    custom_tuning.write_bytes(custom_bytes)
    (root/'.tuning-v1').write_text('1')
    (root/'.profile-package').write_text('previous package')
    subprocess.run([host,'--check'],timeout=45,check=True)
    import sqlite3
    backups=list((root/'Backups').glob('BeforeUpdate-*.s3db'))
    assert len(backups)==1
    with sqlite3.connect(backups[0]) as db:
        assert db.execute('pragma integrity_check').fetchone()==('ok',)
    subprocess.run([host,'--check'],timeout=45,check=True)
    assert len(list((root/'Backups').glob('BeforeUpdate-*.s3db')))==1
    assert missing.read_bytes()==original and (root/'xmltv/xmltv.dtd').is_file()
    assert custom_tuning.read_bytes()==custom_bytes
    assert not (root/'.tuning-v1').exists()
    # The installed package is the only source for defaults; it is never
    # expanded into a second runtime copy even after initialization.
    assert not (engine/'Tuning.zip').exists() and not (engine/'Empty.tve3').exists()
    print('Verified fresh initialization, missing-file recovery and custom tuning preservation')
    # Simulate two pre-1.0.3 caches, one unknown folder, and legacy dumps.
    import shutil, zipfile
    previous=runtime/('A'*64)
    obsolete=runtime/('B'*64)
    for target in (previous,obsolete):
        shutil.copytree(engine.parent,target)
    os.utime(obsolete,(time.time()-3600,time.time()-3600))
    # Synthetic legacy cache: change only the PE machine field of a copy,
    # never execute it. No x86 runtime is shipped or needed for this test.
    legacy32=runtime/('C'*64)
    shutil.copytree(engine.parent,legacy32)
    legacy_exe=legacy32/'Engine'/'MPStandalone.exe'
    image=bytearray(legacy_exe.read_bytes())
    pe=int.from_bytes(image[60:64],'little')
    image[pe+4:pe+6]=(0x14c).to_bytes(2,'little')
    legacy_exe.write_bytes(image)
    (runtime/'.last-good').write_text(legacy32.name+'\n')
    unknown=runtime/'user-files'
    unknown.mkdir()
    (unknown/'keep.txt').write_text('do not delete')
    graph=root/'Test tuner - DVBT Graph.grf'
    graph.write_bytes(bytes.fromhex('D0 CF 11 E0 A1 B1 1A E1')+b'generated')
    custom=root/'mygraph.grf'
    custom.write_bytes(graph.read_bytes())
    subprocess.run([bundle,'--stage'],check=True,timeout=45)
    assert previous.exists() and obsolete.exists() and legacy32.exists(), 'Staging must not prune'
    # Start the old hash-named engine before simulating an add-on upgrade.
    oldhost=previous/'Engine'/'MPStandalone.exe'
    assert subprocess.run([oldhost,'--addon-start'],timeout=425).returncode==65536+9596
    try:
        assert subprocess.run([bundle,'--start'],timeout=425).returncode==131072+9596
        assert previous.exists() and obsolete.exists() and legacy32.exists(), 'Active legacy engine must be retained'
    finally:
        subprocess.run([oldhost,'--stop'],timeout=40,check=True)
    start()
    assert previous.exists() and not obsolete.exists() and not legacy32.exists() and unknown.exists()
    assert (unknown/'keep.txt').read_text()=='do not delete'
    assert not graph.exists() and custom.exists()
    start()
    assert previous.exists(), 'Previous good runtime must survive repeated starts'
    assert 'Using runtime ' in (root/'Log'/'RuntimeBootstrap.log').read_text(encoding='utf-8',errors='replace'), 'Native bootstrap must select a Desktop Runtime'
    assert not (root/'AnalogCard').exists(), 'Empty profile must not create analog config folder'
    # Emulate an updated add-on with a different runtime hash. Resolve the
    # actual setup directory in a 64-bit process without opening a GUI in CI.
    import shutil, zipfile
    upgrade=folder.parent/'upgrade'
    upgrade.mkdir()
    shutil.copy2(bundle,upgrade/bundle.name)
    (upgrade/'runtime.version').write_text('1.0.10')
    shutil.copy2(folder/'runtime.dat',upgrade/'runtime.dat')
    for suffix in ('.Managed.exe','.dll','.deps.json','.runtimeconfig.json'):
        shutil.copy2(folder/('MPStandalone.Bundle'+suffix),upgrade/('MPStandalone.Bundle'+suffix))
    shutil.copy2(folder/'RuntimeBootstrap.ps1',upgrade/'RuntimeBootstrap.ps1')
    # Staging a different version while current engine runs is safe.
    assert subprocess.run([upgrade/bundle.name,'--start'],timeout=425).returncode==131072+9596
    assert previous.exists() and (runtime/'1.0.10').exists()
    # An upgraded setup must still resolve to the active engine, not its own staged files.
    # Use a real .NET 10 test process; Windows PowerShell 5.1 cannot load these assemblies.
    probe=Path(__file__).resolve().parents[1]/'Engine/ModernProbe.exe'
    for cwd in (folder,upgrade):
        subprocess.run([probe,'setup-directory',cwd/'MPStandalone.Bundle.dll',str(engine)],check=True,timeout=20)
    # Check the sockets owned by the engine, including any extra TCP listeners.
    check="""$ErrorActionPreference='Stop'
$p=Get-Process -Name MPStandalone | Where-Object { $_.Path -eq $env:EXPECTED_HOST }
if (@($p).Count -ne 1) { throw 'Expected one engine' }
$udp=@(Get-NetUDPEndpoint | Where-Object { $_.OwningProcess -eq $p.Id })
Write-Host ('KodiTV UDP endpoint count '+$udp.Count)
foreach ($u in $udp) {
    Write-Host ('KodiTV UDP '+$u.LocalAddress+' port '+$u.LocalPort)
}
$listeners=@(Get-NetTCPConnection -State Listen -OwningProcess $p.Id)
foreach ($endpoint in $listeners) {
    Write-Host ('KodiTV TCP '+$endpoint.LocalAddress+' port '+$endpoint.LocalPort)
}
if (@($listeners | Where-Object { $_.LocalAddress -ne '127.0.0.1' }).Count) { throw 'Non-local listener' }
if (@($udp | Where-Object { $_.LocalAddress -notin '127.0.0.1','::1' }).Count) { throw 'Non-local UDP endpoint' }
if (9596 -notin $listeners.LocalPort -or 31456 -in $listeners.LocalPort) { throw 'Missing PVR listener or unexpected legacy control listener' }
"""
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',check],
                   env=dict(os.environ,EXPECTED_HOST=str(host)),check=True,timeout=45)
    # Exercise actual IPC from another .NET 10 process.
    subprocess.run([probe,'controller'],check=True,timeout=45)
    with socket.create_connection(('127.0.0.1',9596),timeout=10) as sock:
        with sock.makefile('rb') as lines:
            for command in ['PVRclientXBMC:0-1','GetBackendName:','GetChannelCount:']:
                sock.sendall((command+'\n').encode())
                answer=lines.readline(2048).decode().strip()
                print(command,answer)
                if not answer or (command.startswith('PVRclient') and not answer.startswith('Protocol-Accept:')):
                    raise RuntimeError('Invalid TVServerKodi response')
    # Check both the host and the setup process in the disposable test profile.
    ui=subprocess.Popen([engine/'MPStandalone.Setup.exe','--from-addon'],cwd=engine)
    try:
        time.sleep(4)
        if ui.poll() is not None: raise RuntimeError('Configuration exited early')
        probe_ui=check+"""
$ui=Get-Process -Id $env:SETUP_PID
Write-Host ('SetupTv window '+$ui.MainWindowTitle)
$callbacks=@(Get-NetTCPConnection -State Listen | Where-Object { $_.OwningProcess -eq $ui.Id })
foreach ($cb in $callbacks) { Write-Host ('SetupTv TCP '+$cb.LocalAddress+' port '+$cb.LocalPort) }
if ($callbacks.Count) { throw 'Configuration must not listen on TCP' }
Get-NetUDPEndpoint | Where-Object { $_.OwningProcess -eq $ui.Id } | ForEach-Object { Write-Host ('SetupTv UDP '+$_.LocalAddress+' port '+$_.LocalPort) }
"""
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',probe_ui],
                       env=dict(os.environ,EXPECTED_HOST=str(host),SETUP_PID=str(ui.pid)),check=True,timeout=45)
    finally:
        if ui.poll() is None: ui.terminate()
        ui.wait(timeout=10)
    # Keep a client blocked waiting for its next command during shutdown.
    # The server must close the socket and release its worker without aborting.
    with socket.create_connection(('127.0.0.1',9596),timeout=10) as idle:
        idle.sendall(b'PVRclientXBMC:0-1\n')
        with idle.makefile('rb') as lines:
            assert lines.readline(2048).startswith(b'Protocol-Accept:')
            subprocess.run([host,'--stop'],timeout=40,check=True)
            assert lines.read(1)==b'', 'Listener did not close idle client'
    start()
    assert previous.exists() and not (runtime/'1.0.10').exists(), 'Unstarted upgrade must not displace rollback'
    # Preserve diagnostic dumps when verbose logging is enabled.
    subprocess.run([host,'--stop'],timeout=40,check=True)
    settings=root/'Settings.config'
    settings.write_text(settings.read_text().replace('key="VerboseLogging" value="false"','key="VerboseLogging" value="true"'))
    graph.write_bytes(custom.read_bytes())
    start()
    assert graph.exists(), 'Verbose mode must retain graph diagnostics'
except Exception:
    for name in ['MPStandalone','MPStandalone.Bundle']:
        log=root/'Log'/(name+'.log')
        if log.exists(): print(log.read_text(encoding='utf-8',errors='replace')[-3500:])
    raise
finally:
    subprocess.run([host,'--stop'],timeout=40,check=True)

# Exercise the actual download on a runner that already has a system runtime.
# The test-only switch is honoured only on GitHub-hosted CI.
private_env=dict(os.environ,MPSTANDALONE_TEST_PRIVATE_RUNTIME='1')
cache=runtime/'dotnet'
assert not cache.exists(), 'Expected no private runtime before forced provisioning'
try:
    subprocess.run([bundle,'--stage'],env=private_env,timeout=420,check=True)
    copies=list(cache.glob('10.0.*'))
    assert len(copies)==1, copies
    private=copies[0]
    hashes=(private/'.verified-sha512').read_text().splitlines()
    assert len(hashes)==2 and all(len(x)==128 and all(c in '0123456789abcdefABCDEF' for c in x) for x in hashes)
    assert (private/'dotnet.exe').is_file()
    assert (private/'shared'/'Microsoft.NETCore.App'/private.name/'coreclr.dll').is_file()
    assert (private/'shared'/'Microsoft.WindowsDesktop.App'/private.name/'System.Windows.Forms.dll').is_file()
    assert subprocess.run([bundle,'--start'],env=private_env,timeout=425).returncode==65536+9596
    # Switching to system runtime while the private engine is still active
    # must not delete its loaded runtime.
    subprocess.run([bundle,'--stage'],timeout=45,check=True)
    assert private.exists(), 'Private runtime removed while engine was active'
except Exception:
    log=root/'Log'/'RuntimeBootstrap.log'
    if log.exists(): print(log.read_text(encoding='utf-8',errors='replace')[-12000:],flush=True)
    raise
finally:
    subprocess.run([host,'--stop'],timeout=40,check=True)
subprocess.run([bundle,'--stage'],timeout=45,check=True)
assert not private.exists(), 'Unused private runtime should be removed when system runtime is available'
print('Verified private Core + Desktop provisioning, real engine startup, active runtime preservation and system-runtime cleanup')
