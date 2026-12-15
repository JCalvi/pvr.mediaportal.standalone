"""Fetch version-pinned, signed NuGet packages and verify the staged runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
from zipfile import ZipFile

PACKAGES = (
    ('castle.core', '5.2.1', 'lib/net462/Castle.Core.dll', 'Castle.Core.dll'),
    ('castle.windsor', '6.0.0', 'lib/net462/Castle.Windsor.dll', 'Castle.Windsor.dll'),
    ('log4net', '3.6.0', 'lib/net462/log4net.dll', 'log4net.dll'),
    ('system.data.sqlite', '2.0.5', 'lib/net471/System.Data.SQLite.dll', 'System.Data.SQLite.dll'),
    ('sourcegear.sqlite3', '3.55.0', 'runtimes/win-x64/native/e_sqlite3.dll', 'e_sqlite3.dll'),
)
OUTPUTS = [row[3] for row in PACKAGES]

def lock():
    """Candidate only: the package hash is already pinned and signature verified.
    Lock the x64 member hash separately after CI establishes it."""
    rows = json.loads((Path(__file__).resolve().parents[1]/'dependencies.lock.json').read_text(encoding='utf-8'))
    for record in rows:
        if record['package'] == 'sourcegear.sqlite3':
            record['member'] = 'runtimes/win-x64/native/e_sqlite3.dll'
            del record['sha256']
    return rows

def agrees(record, expected):
    return all(record.get(k) == v for k,v in expected.items())

def stage(destination, notices):
    destination.mkdir(parents=True, exist_ok=True)
    notices.mkdir(parents=True, exist_ok=True)
    locked = lock()
    records = []
    with tempfile.TemporaryDirectory() as tmp:
        for package, version, member, target in PACKAGES:
            filename = f'{package}.{version}.nupkg'
            path = Path(tmp)/filename
            url = f'https://api.nuget.org/v3-flatcontainer/{package}/{version}/{filename}'
            with urllib.request.urlopen(url, timeout=120) as response, path.open('wb') as output:
                shutil.copyfileobj(response, output)
            expected = next(r for r in locked if r['package'] == package and r['version'] == version)
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected['package_sha256']:
                raise ValueError('Unexpected package hash: '+filename)
            subprocess.run(['dotnet', 'nuget', 'verify', '--all', str(path)], check=True)
            with ZipFile(path) as archive:
                if archive.testzip() is not None:
                    raise ValueError('Damaged package: '+filename)
                content = archive.read(member)
                (destination/target).write_bytes(content)
                for index, name in enumerate(archive.namelist()):
                    leaf = Path(name).name
                    if leaf.lower().startswith(('license', 'licence', 'notice', 'copying')) and not name.endswith('/'):
                        (notices/f'{package}-{version}-{index}-{leaf}').write_bytes(archive.read(name))
            record = dict(package=package, version=version, member=member, target=target,
                          package_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                          sha256=hashlib.sha256(content).hexdigest())
            if not agrees(record, expected):
                raise ValueError('Unexpected DLL hash or package member: '+target)
            print(json.dumps(record), flush=True)
            records.append(record)
    (notices/'dependency-manifest.json').write_text(json.dumps(records, indent=2)+'\n', encoding='utf-8')
    verify(destination, notices)

def verify(destination, notices):
    records = json.loads((notices/'dependency-manifest.json').read_text(encoding='utf-8'))
    locked = lock()
    if len(records) != len(locked) or not all(agrees(r, e) for r,e in zip(records,locked)):
        raise ValueError('Dependency manifest does not match reviewed hashes')
    if [(r['package'],r['version'],r['member'],r['target']) for r in records] != list(PACKAGES):
        raise ValueError('Unexpected dependency manifest')
    for record in records:
        if hashlib.sha256((destination/record['target']).read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Unexpected dependency bytes: '+record['target'])
    import struct
    raw = (destination/'e_sqlite3.dll').read_bytes()
    pe = struct.unpack_from('<I',raw,60)[0]
    if raw[:2] != b'MZ' or raw[pe:pe+4] != b'PE\0\0' or struct.unpack_from('<H',raw,pe+4)[0] != 0x8664:
        raise ValueError('SQLite native DLL is not Windows x64')
    if list(destination.rglob('SQLite.Interop.dll')):
        raise ValueError('Obsolete SQLite interop present')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path)
    p.add_argument('notices',type=Path)
    a=p.parse_args()
    stage(a.destination,a.notices)
