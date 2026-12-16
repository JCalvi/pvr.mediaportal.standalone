# SPDX-License-Identifier: GPL-3.0-or-later
# Windows PowerShell 5.1 is supplied by Windows; no .NET 10 dependency here.
param([Parameter(Mandatory=$true)][ValidateSet('start','setup','stage')][string]$Action)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'MPStandalone'
$cache = Join-Path $root 'Runtime\dotnet'
$log = Join-Path $root 'Log\RuntimeBootstrap.log'
function Write-Log([string]$message) {
    try {
        [IO.Directory]::CreateDirectory((Split-Path $log)) | Out-Null
        if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 1MB) {
            Move-Item -LiteralPath $log -Destination ($log + '.old') -Force
        }
        Add-Content -LiteralPath $log -Value ("{0:u} {1}" -f [DateTime]::UtcNow,$message)
    } catch {}
}
function Assert-PlainDirectory([string]$path) {
    if ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Runtime directory is a junction or symbolic link: $path"
    }
}
function Test-X64([string]$path) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { return $false }
    $stream = [IO.File]::OpenRead($path)
    try {
        $reader = New-Object IO.BinaryReader($stream)
        if ($stream.Length -lt 64 -or $reader.ReadUInt16() -ne 0x5a4d) { return $false }
        $stream.Position = 60
        $offset = $reader.ReadInt32()
        if ($offset -lt 64 -or $offset -gt $stream.Length-6) { return $false }
        $stream.Position = $offset
        return ($reader.ReadUInt32() -eq 0x4550 -and $reader.ReadUInt16() -eq 0x8664)
    } finally { $stream.Dispose() }
}
function Test-Runtime([string]$path) {
    if (!$path -or !(Test-Path -LiteralPath $path -PathType Container)) { return $false }
    if (!(Test-X64 (Join-Path $path 'dotnet.exe'))) { return $false }
    $desktop = Join-Path $path 'shared\Microsoft.WindowsDesktop.App'
    if (!(Test-Path -LiteralPath $desktop -PathType Container)) { return $false }
    foreach ($d in (Get-ChildItem -LiteralPath $desktop -Directory)) {
        if ($d.Name -notmatch '^10\.0\.\d+$') { continue }
        $core = Join-Path $path ('shared\Microsoft.NETCore.App\' + $d.Name)
        if ((Test-Path -LiteralPath (Join-Path $d.FullName 'System.Windows.Forms.dll') -PathType Leaf) -and
            (Test-Path -LiteralPath (Join-Path $d.FullName 'Microsoft.WindowsDesktop.App.deps.json') -PathType Leaf) -and
            (Test-X64 (Join-Path $core 'coreclr.dll')) -and
            (Test-Path -LiteralPath (Join-Path $core 'Microsoft.NETCore.App.deps.json') -PathType Leaf) -and
            (Test-X64 (Join-Path $path ('host\fxr\' + $d.Name + '\hostfxr.dll')))) { return $true }
    }
    return $false
}
function Get-SystemRuntime {
    $paths = @()
    $key = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,[Microsoft.Win32.RegistryView]::Registry64)
    try {
        $sub = $key.OpenSubKey('SOFTWARE\dotnet\Setup\InstalledVersions\x64')
        if ($sub) { try { $paths += $sub.GetValue('InstallLocation') } finally { $sub.Dispose() } }
    } finally { $key.Dispose() }
    $paths += (Join-Path $env:ProgramFiles 'dotnet')
    foreach ($path in $paths) {
        if ($path -and (Test-Runtime $path)) { return $path }
    }
    return $null
}
function Get-CachedRuntime {
    foreach ($d in (Get-ChildItem -LiteralPath $cache -Directory | Where-Object {$_.Name -match '^10\.0\.\d+$'} | Sort-Object {[version]$_.Name} -Descending)) {
        Assert-PlainDirectory $d.FullName
        if ((Test-Path -LiteralPath (Join-Path $d.FullName '.verified-sha512') -PathType Leaf) -and (Test-Runtime $d.FullName)) { return $d.FullName }
    }
    return $null
}
# Only remove directories installed by this bootstrap, never arbitrary user
# files. Defer while any standalone process may still have runtime DLLs open.
function Remove-UnusedPrivateRuntimes([string]$keep) {
    if (!(Test-Path -LiteralPath $cache -PathType Container)) { return }
    foreach ($path in @($root,(Split-Path $cache),$cache)) { Assert-PlainDirectory $path }
    if (Get-Process -Name 'MPStandalone','MPStandalone.Setup','MPStandalone.Bundle.Managed','KodiTV','SetupTv' -ErrorAction SilentlyContinue) {
        Write-Log 'Private runtime cleanup deferred: standalone process is active'
        return
    }
    foreach ($d in (Get-ChildItem -LiteralPath $cache -Directory)) {
        if ($d.FullName -eq $keep -or $d.Name -notmatch '^10\.0\.\d+$') { continue }
        try {
            Assert-PlainDirectory $d.FullName
            $marker = Join-Path $d.FullName '.verified-sha512'
            if (!(Test-Path -LiteralPath $marker -PathType Leaf)) { continue }
            if ((Get-Item -LiteralPath $marker -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if ((Get-Content -LiteralPath $marker -Raw).Trim() -notmatch '^[0-9a-fA-F]{128}(?:\r?\n[0-9a-fA-F]{128})?$') { continue }
            if (Get-ChildItem -LiteralPath $d.FullName -Recurse -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } | Select-Object -First 1) { continue }
            $retired = Join-Path $cache ('.retired-' + [guid]::NewGuid().ToString('N'))
            [IO.Directory]::Move($d.FullName,$retired)
            Remove-Item -LiteralPath $retired -Recurse -Force
            Write-Log "Removed unused private runtime $($d.Name)"
        } catch { Write-Log ("Private runtime cleanup deferred: " + $_.Exception.Message) }
    }
}
# Use the inbox .NET Framework cryptography API, not an optional PowerShell cmdlet.
function Get-ArchiveSha512([string]$path) {
    $stream = [IO.File]::OpenRead($path)
    try {
        $sha = [Security.Cryptography.SHA512]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
        finally { $sha.Dispose() }
    } finally { $stream.Dispose() }
}
function Install-LatestRuntime {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $metadata = Invoke-RestMethod -Uri 'https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json' -TimeoutSec 15 -MaximumRedirection 0
    $version = [string]$metadata.'latest-runtime'
    if ($version -notmatch '^10\.0\.\d+$') { throw 'Invalid Microsoft runtime version' }
    $release = @($metadata.releases | Where-Object { $_.windowsdesktop.version -eq $version })
    if ($release.Count -ne 1) { throw 'Missing Windows Desktop runtime release metadata' }
    $expected = "https://builds.dotnet.microsoft.com/dotnet/WindowsDesktop/$version/windowsdesktop-runtime-$version-win-x64.zip"
    $file = @($release[0].windowsdesktop.files | Where-Object { $_.rid -eq 'win-x64' -and $_.url -ceq $expected })
    if ($file.Count -ne 1 -or $file[0].hash -notmatch '^[0-9a-fA-F]{128}$') { throw 'Missing x64 runtime archive or SHA-512' }
    $coreUrl = "https://builds.dotnet.microsoft.com/dotnet/Runtime/$version/dotnet-runtime-$version-win-x64.zip"
    # The runtime metadata also lists apphost packs for win-x64; select the
    # exact runtime archive, rather than every x64 ZIP.
    $core = @($release[0].runtime.files | Where-Object { $_.rid -eq 'win-x64' -and $_.url -ceq $coreUrl })
    if ($core.Count -ne 1 -or $core[0].hash -notmatch '^[0-9a-fA-F]{128}$' -or $release[0].runtime.version -ne $version) { throw 'Missing matching x64 .NET Core runtime archive or SHA-512' }
    $target = Join-Path $cache $version
    if (Test-Path -LiteralPath $target) {
        Assert-PlainDirectory $target
        if ((Test-Path -LiteralPath (Join-Path $target '.verified-sha512') -PathType Leaf) -and (Test-Runtime $target)) { return $target }
        throw "Existing private runtime $target is damaged; rename it after closing Kodi and retry."
    }
    $stage = Join-Path $cache ('.stage-' + [guid]::NewGuid().ToString('N'))
    $archive = $stage + '.zip'
    $coreArchive = $stage + '.core.zip'
    $desktopStage = $stage + '.desktop'
    try {
        Write-Log "Downloading official .NET Core and Windows Desktop runtimes $version"
        Invoke-WebRequest -UseBasicParsing -Uri $coreUrl -OutFile $coreArchive -TimeoutSec 120 -MaximumRedirection 0
        $coreDigest = Get-ArchiveSha512 $coreArchive
        if ($coreDigest -ne $core[0].hash) { throw 'Microsoft Core runtime archive SHA-512 mismatch' }
        Invoke-WebRequest -UseBasicParsing -Uri $expected -OutFile $archive -TimeoutSec 120 -MaximumRedirection 0
        $digest = Get-ArchiveSha512 $archive
        if ($digest -ne $file[0].hash) { throw 'Microsoft Desktop runtime archive SHA-512 mismatch' }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($coreArchive,$stage)
        [IO.Compression.ZipFile]::ExtractToDirectory($archive,$desktopStage)
        # Desktop ZIP contains the WindowsDesktop shared framework, not dotnet.exe,
        # hostfxr or Microsoft.NETCore.App. Preserve the Core host and merge Desktop.
        $desktopFramework = Join-Path $desktopStage 'shared\Microsoft.WindowsDesktop.App'
        [IO.Directory]::Move($desktopFramework,(Join-Path $stage 'shared\Microsoft.WindowsDesktop.App'))
        foreach ($item in (Get-ChildItem -LiteralPath $desktopStage -File)) {
            Copy-Item -LiteralPath $item.FullName -Destination (Join-Path $stage ('WindowsDesktop-' + $item.Name))
        }
        if (!(Test-Runtime $stage)) { throw 'Combined Core and Desktop runtime is not complete x64 .NET 10' }
        [IO.File]::WriteAllLines((Join-Path $stage '.verified-sha512'),[string[]]@($coreDigest,$digest))
        [IO.Directory]::Move($stage,$target)
        return $target
    } finally {
        foreach ($path in @($archive,$coreArchive)) {
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
        }
        foreach ($path in @($stage,$desktopStage)) {
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
        }
    }
}
try {
    if (![Environment]::Is64BitProcess) { throw 'Bootstrap must run in 64-bit Windows PowerShell' }
    $forcePrivate = $env:GITHUB_ACTIONS -eq 'true' -and $env:RUNNER_ENVIRONMENT -eq 'github-hosted' -and $env:MPSTANDALONE_TEST_PRIVATE_RUNTIME -eq '1'
    $gate = New-Object Threading.Mutex($false,'Local\MPStandalone.DotNet10')
    $held = $false
    try {
        try { $held = $gate.WaitOne(420000) } catch [Threading.AbandonedMutexException] { $held = $true }
        if (!$held) { throw 'Another runtime installation did not finish' }
        $runtime = $null
        if (!$forcePrivate) { $runtime = Get-SystemRuntime }
        if ($runtime) {
            Remove-UnusedPrivateRuntimes ''
        } else {
            [IO.Directory]::CreateDirectory($cache) | Out-Null
            foreach ($path in @($root,(Split-Path $cache),$cache)) { Assert-PlainDirectory $path }
            $runtime = Get-CachedRuntime
            $stamp = Join-Path $cache '.last-check'
            $due = !(Test-Path -LiteralPath $stamp) -or (Get-Item -LiteralPath $stamp).LastWriteTimeUtc -lt [DateTime]::UtcNow.AddDays(-7)
            if (!$runtime -or $due) {
                try {
                    $new = Install-LatestRuntime
                    if (!$runtime -or [version](Split-Path $new -Leaf) -ge [version](Split-Path $runtime -Leaf)) { $runtime = $new }
                    [IO.File]::WriteAllText($stamp,[DateTime]::UtcNow.ToString('o'))
                } catch {
                    if (!$runtime) { throw }
                    Write-Log ("Private runtime update deferred: " + $_.Exception.Message)
                }
            }
            Remove-UnusedPrivateRuntimes $runtime
        }
        if (!(Test-Runtime $runtime)) { throw 'No compatible .NET 10 x64 Desktop Runtime' }
        Write-Log "Using runtime $runtime"
        $env:DOTNET_ROOT_X64 = $runtime
        $env:DOTNET_ROOT = $runtime
        $start = New-Object Diagnostics.ProcessStartInfo
        $start.FileName = Join-Path $PSScriptRoot 'MPStandalone.Bundle.Managed.exe'
        $start.Arguments = '--' + $Action
        $start.WorkingDirectory = $PSScriptRoot
        $start.UseShellExecute = $false
        $start.CreateNoWindow = $true
        $child = [Diagnostics.Process]::Start($start)
        try { $child.WaitForExit(); $code = $child.ExitCode } finally { $child.Dispose() }
    } finally { if ($held) { $gate.ReleaseMutex() }; $gate.Dispose() }
    exit $code
} catch {
    Write-Log $_.ToString()
    exit 1
}
