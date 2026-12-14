"""Build the retained x86 filters from their pinned MediaPortal source.

Experimental validation only. These files replace inherited binaries only
after API, hardware, and licence checks; never publish on build success alone.
"""
import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

REVISION = '2d5f4c979d00eb3de978ef3a6de4055420b391df'
MS_REVISION = '434f6002bdf9cf9829406c3ff2b33387982d6168'
MS_SAMPLE = 'Samples/Win7Samples/multimedia/directshow/baseclasses'
PROJECTS = [
    'baseclasses/BaseClasses.vcxproj',
    'DvbCoreUtils/DvbCoreUtils.vcxproj',
    'LiveMedia555/LiveMedia555.vcxproj',
    'TsWriter/MPTSWriter.vcxproj',
    'TsReader/TsReader.vcxproj',
    'StreamingServer/StreamingServer.vcxproj',
    'MPWriter/MPWriter.vcxproj',
    'TsMuxer/TsMuxer.vcxproj',
    'MPIPTVSource/MPIPTVSource/MPIPTVSource.vcxproj',
    'MPIPTVSource/MPIPTV_UDP/MPIPTV_UDP.vcxproj',
    'MPIPTVSource/MPIPTV_FILE/MPIPTV_FILE.vcxproj',
    'MPIPTVSource/MPIPTV_HTTP/MPIPTV_HTTP.vcxproj',
    'MPIPTVSource/MPIPTV_RTP/MPIPTV_RTP.vcxproj',
    'MPIPTVSource/MPIPTV_RTSP/MPIPTV_RTSP.vcxproj',
]
OUTPUTS = [
    'TsWriter/bin/Release/TsWriter.ax',
    'TsReader/bin/Release/TsReader.ax',
    'StreamingServer/bin/Release/StreamingServer.dll',
    'MPWriter/bin/Release/MPFileWriter.ax',
    'TsMuxer/bin/Release/TsMuxer.ax',
] + [f'MPIPTVSource/bin/Release/{name}' for name in (
    'MPIPTVSource.ax', 'MPIPTV_FILE.dll', 'MPIPTV_HTTP.dll',
    'MPIPTV_RTP.dll', 'MPIPTV_RTSP.dll', 'MPIPTV_UDP.dll')]

def run(*args, cwd=None):
    subprocess.run([str(a) for a in args], check=True, cwd=cwd)

def fetch(folder, repository, revision, paths):
    folder.mkdir()
    run('git', 'init', '-q', folder)
    run('git', '-C', folder, 'remote', 'add', 'origin', 'https://github.com/'+repository+'.git')
    run('git', '-C', folder, 'fetch', '--depth=1', '--filter=blob:none', 'origin', revision)
    run('git', '-C', folder, 'sparse-checkout', 'set', *paths)
    run('git', '-C', folder, 'checkout', '--detach', 'FETCH_HEAD')
    actual = subprocess.check_output(['git', '-C', str(folder), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != revision:
        raise ValueError('Wrong upstream revision: ' + actual)

def compare_baseclasses(mp, ms):
    # The Windows samples are MIT-licensed. Identify any genuinely modified
    # files rather than assuming the MediaPortal copy is identical.
    other = {p.name.lower(): p for p in ms.iterdir() if p.is_file()}
    different = []
    for path in sorted(mp.iterdir()):
        if path.suffix.lower() not in ('.h', '.cpp'):
            continue
        original = other.get(path.name.lower())
        if original is None or path.read_bytes().replace(b'\r\n', b'\n') != original.read_bytes().replace(b'\r\n', b'\n'):
            different.append(path.name)
    print('BaseClasses differing after CRLF normalization:', ', '.join(different) or 'none', flush=True)
    return different

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True)
    out = args.output.resolve()
    out.mkdir(parents=True)
    mp, ms = work/'mp', work/'ms'
    fetch(mp, 'MediaPortal/MediaPortal-1', REVISION, ['DirectShowFilters'])
    fetch(ms, 'microsoft/Windows-classic-samples', MS_REVISION, [MS_SAMPLE])
    filters = mp/'DirectShowFilters'
    compare_baseclasses(filters/'baseclasses', ms/MS_SAMPLE)
    # Use the original pinned projects in dependency order. Compile libraries
    # from source rather than using previously generated .lib files.
    # The legacy DirectX_9_SDK NuGet is not on nuget.org. The retained
    # targets link standard Windows SDK libraries and source-built baseclasses.
    # First try the modern Windows SDK with no old DirectX package at all.
    # Remove only the stale package existence check. The actual compile/link
    # still fails normally if a required header or library is absent.
    import re
    for rel in PROJECTS:
        project = filters/rel
        text = project.read_text(encoding='utf-8-sig')
        if 'EnsureNuGetPackageBuildImports' in text:
            target = re.search(r'  <Target Name="EnsureNuGetPackageBuildImports"[^>]*>.*?</Target>', text, re.S)
            if not target or 'DirectX_9_SDK.10.6.0' not in target[0]:
                raise ValueError('Unexpected NuGet prerequisite in '+rel)
            text = text[:target.start()] + text[target.end():]
            project.write_text(text, encoding='utf-8-sig')
    for rel in PROJECTS:
        print('Building', rel, flush=True)
        run('msbuild', filters/rel, '/nologo', '/m:2', '/p:Configuration=Release',
            '/p:Platform=Win32', '/p:BuildProjectReferences=false',
            '/p:SolutionDir='+str(filters)+chr(92), '/verbosity:minimal', cwd=filters)
    for rel in OUTPUTS:
        path = filters/rel
        if not path.is_file():
            raise ValueError('Missing expected native output: '+str(path))
        data = path.read_bytes()
        if data[:2] != b'MZ' or int.from_bytes(data[int.from_bytes(data[60:64], 'little')+4:int.from_bytes(data[60:64], 'little')+6], 'little') != 0x14c:
            raise ValueError('Not an x86 PE image: '+str(path))
        shutil.copyfile(path, out/path.name)
        print(path.name, hashlib.sha256(data).hexdigest(), flush=True)

if __name__ == '__main__':
    main()
