"""Recover exact build inputs from the official MP2.5 release, without installing it.

This is an input preparation tool, not a redistribution clearance.
Run on a disposable Windows build host.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MP2_URL = 'https://github.com/MediaPortal/MediaPortal-2/releases/download/MP2.5_Final/MediaPortal2-2.5.zip'
LESSMSI_URL = 'https://github.com/activescott/lessmsi/releases/download/v2.12.10/lessmsi-v2.12.10.zip'
LESSMSI_SHA256 = 'b4848a10ddd66ef34310d1266b69a4cc96b77aba7c35297c490a34ea52b17016'

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def download(url, destination, size, sha=None):
    request = urllib.request.Request(url, headers={'User-Agent': 'MPStandalone-build'})
    with urllib.request.urlopen(request, timeout=120) as response, destination.open('wb') as output:
        import shutil
        shutil.copyfileobj(response, output)
    if destination.stat().st_size != size or (sha and digest(destination) != sha):
        raise ValueError('Unexpected download: ' + str(destination))
    print(destination.name, digest(destination), flush=True)

def run(*args):
    subprocess.run([str(a) for a in args], check=True)

def only(paths, label):
    paths = list(paths)
    if len(paths) != 1:
        raise ValueError('Expected one ' + label + ': ' + str(paths))
    return paths[0]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True)
    dest = args.destination.resolve()
    dest.mkdir(parents=True)
    mp2 = work / 'MediaPortal2-2.5.zip'
    less = work / 'lessmsi.zip'
    download(MP2_URL, mp2, 223135428, '165045043c5e3e914c8c56335091adc8a6993c83566f6c0b718e93069da8b94a')
    download(LESSMSI_URL, less, 742702, LESSMSI_SHA256)
    with zipfile.ZipFile(mp2) as archive:
        archive.extractall(work / 'bundle')
    with zipfile.ZipFile(less) as archive:
        archive.extractall(work / 'lessmsi')
    exe = only((work / 'bundle').rglob('*.exe'), 'MP2 bundle')
    tool = only((work / 'lessmsi').rglob('lessmsi.exe'), 'lessmsi')
    wixdir = work / 'wix'
    run('dotnet', 'tool', 'install', 'wix', '--version', '4.0.5', '--tool-path', wixdir)
    run(wixdir / 'wix.exe', 'burn', 'extract', exe, '-o', work / 'msis', '-oba', work / 'ba')
    # Extract the payload with lessmsi; do not run the MediaPortal installer.
    msis = list((work / 'msis').rglob('*.msi'))
    if not msis:
        raise ValueError('No MSI extracted from MP2 bundle')
    for i, msi in enumerate(msis):
        target = work / ('msi-' + str(i))
        target.mkdir()
        run(tool, 'x', msi, str(target) + chr(92))
    files = {}
    for directory in work.glob('msi-*'):
        for p in directory.rglob('*'):
            if p.is_file():
                files.setdefault(p.name.lower(), []).append(p)
    required = [(h, src) for h, src, _ in
                (line.split() for line in (ROOT / 'runtime.sha256').read_text().splitlines())]
    required += [
        ('fe83cfc2c9259b5d33971082f300e5d139e974eca3a5fe44e7fc9cdf5fffa12f', 'Plugins/SlimTv.Service3/SetupTv.exe'),
        ('d5007bf5c11056846a587b5612247460ae9f9cf741e8b234276d98b14f827560', 'Plugins/SlimTv.Service3/Plugins/XmlTvImport.dll'),
    ]
    import shutil
    missing = []
    for expected, name in required:
        candidates = files.get(Path(name).name.lower(), [])
        match = next((p for p in candidates if digest(p) == expected), None)
        if match is None:
            missing.append(name)
            print('MISSING:', name, [(str(p.relative_to(work)), digest(p)) for p in candidates], flush=True)
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(match, target)
        print('Verified:', name, expected, flush=True)
    if missing:
        raise ValueError('Official release does not match required inputs: ' + ', '.join(missing))

if __name__ == '__main__':
    main()
