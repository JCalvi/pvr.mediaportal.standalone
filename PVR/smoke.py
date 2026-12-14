"""End-to-end engine test. Run only on a disposable Windows CI runner."""
from pathlib import Path
import os, subprocess, sys, socket, time, hashlib
if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("RUNNER_ENVIRONMENT")!="github-hosted":
    raise SystemExit("Requires a clean GitHub-hosted runner")
root=Path(os.environ['LOCALAPPDATA'])/'MPStandalone'
if (root/'MP2TVE_3.s3db').exists(): raise SystemExit("Expected a clean test profile")
folder=Path(sys.argv[1]).resolve()/'installed'/'pvr.mediaportal.standalone'
engine=root/'Runtime'/hashlib.sha256((folder/'runtime.dat').read_bytes()).hexdigest().upper()/'Engine'
host=engine/'KodiTV.exe'
bundle=folder/'KodiTV.Bundle.exe'
def start():
    now=time.monotonic()
    rc=subprocess.run([bundle,'--start'],timeout=155).returncode
    print('Engine start',rc,round(time.monotonic()-now,2),'s',flush=True)
    if rc!=65536+9596: raise RuntimeError('No READY signal or incorrect port')
try:
    subprocess.run([host,'--check'],timeout=45,check=True)
    start()
    start()
    # Emulate an updated add-on with a different runtime hash. Resolve the
    # actual setup directory in a 32-bit process without opening a GUI in CI.
    import shutil, zipfile
    upgrade=folder.parent/'upgrade'
    upgrade.mkdir()
    shutil.copy2(bundle,upgrade/bundle.name)
    with zipfile.ZipFile(upgrade/'runtime.dat','w') as payload:
        payload.writestr('Engine/update.txt','next version')
    ps=Path(os.environ['WINDIR'])/'SysWOW64/WindowsPowerShell/v1.0/powershell.exe'
    probe="""$ErrorActionPreference='Stop'
$a=[Reflection.Assembly]::LoadFrom((Join-Path $pwd 'KodiTV.Bundle.exe'))
$m=$a.GetType('Bundle').GetMethod('SetupDirectory', [System.Reflection.BindingFlags]'NonPublic,Static')
$d=$m.Invoke($null,$null)
if ($d -ne $env:EXPECTED_ENGINE) { throw ('Wrong SetupTv directory '+$d) }
Write-Host 'SetupTv matched the active runtime across upgrade'
"""
    for cwd in (folder,upgrade):
        subprocess.run([ps,'-NoProfile','-NonInteractive','-Command',probe],cwd=cwd,
                       env=dict(os.environ,EXPECTED_ENGINE=str(engine)),check=True,timeout=20)
    # Check the sockets owned by the engine, including any extra TCP listeners.
    check="""$ErrorActionPreference='Stop'
$p=Get-Process -Name KodiTV | Where-Object { $_.Path -eq $env:EXPECTED_HOST }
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
if (9596 -notin $listeners.LocalPort -or 31456 -notin $listeners.LocalPort) { throw 'Missing local listener' }
"""
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',check],
                   env=dict(os.environ,EXPECTED_HOST=str(host)),check=True,timeout=45)
    with socket.create_connection(('127.0.0.1',9596),timeout=10) as sock:
        with sock.makefile('rb') as lines:
            for command in ['PVRclientXBMC:0-1','GetBackendName:','GetChannelCount:']:
                sock.sendall((command+'\n').encode())
                answer=lines.readline(2048).decode().strip()
                print(command,answer)
                if not answer or (command.startswith('PVRclient') and not answer.startswith('Protocol-Accept:')):
                    raise RuntimeError('Invalid TVServerKodi response')
    # Check both the host and the setup process in the disposable test profile.
    ui=subprocess.Popen([engine/'SetupTv.exe','--from-addon'],cwd=engine)
    try:
        time.sleep(4)
        if ui.poll() is not None: raise RuntimeError('Configuration exited early')
        probe_ui=check+"""
$ui=Get-Process -Id $env:SETUP_PID
Write-Host ('SetupTv window '+$ui.MainWindowTitle)
$callbacks=@(Get-NetTCPConnection -State Listen | Where-Object { $_.OwningProcess -eq $ui.Id })
foreach ($cb in $callbacks) { Write-Host ('SetupTv TCP '+$cb.LocalAddress+' port '+$cb.LocalPort) }
if (!$callbacks.Count -or @($callbacks | Where-Object { $_.LocalAddress -ne '127.0.0.1' }).Count) { throw 'Expected local configuration callback' }
Get-NetUDPEndpoint | Where-Object { $_.OwningProcess -eq $ui.Id } | ForEach-Object { Write-Host ('SetupTv UDP '+$_.LocalAddress+' port '+$_.LocalPort) }
"""
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',probe_ui],
                       env=dict(os.environ,EXPECTED_HOST=str(host),SETUP_PID=str(ui.pid)),check=True,timeout=45)
    finally:
        if ui.poll() is None: ui.terminate()
        ui.wait(timeout=10)
    subprocess.run([host,'--stop'],timeout=40,check=True)
    start()
except Exception:
    for name in ['KodiTV','Bundle']:
        log=root/'Log'/(name+'.log')
        if log.exists(): print(log.read_text(encoding='utf-8',errors='replace')[-3500:])
    raise
finally:
    subprocess.run([host,'--stop'],timeout=40,check=True)
