"""Verify inherited third-party DLLs against exact official NuGet packages.

The MP2 inputs are independently hash-pinned. Do not silently replace a
mismatched library or infer a matching source version from its filename.
"""
import argparse
import hashlib
import io
from pathlib import Path
import urllib.request
from zipfile import ZipFile

PACKAGES = [
    ('castle.core','5.1.1', {'Castle.Core.dll'}),
    ('castle.windsor','6.0.0', {'Castle.Windsor.dll'}),
    ('log4net','2.0.14', {'log4net.dll'}),
    ('system.data.sqlite.core','1.0.108', {'System.Data.SQLite.dll','SQLite.Interop.dll'}),
]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    args=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    expected={Path(dst).name.lower():(digest,src) for digest,src,dst in
              (line.split() for line in (root/'runtime.sha256').read_text().splitlines())}
    unresolved=[]
    for package,version,names in PACKAGES:
        url=f'https://api.nuget.org/v3-flatcontainer/{package}/{version}/{package}.{version}.nupkg'
        with urllib.request.urlopen(url,timeout=90) as response:
            data=response.read()
        print(package,version,'nupkg sha256',hashlib.sha256(data).hexdigest(),flush=True)
        with ZipFile(io.BytesIO(data)) as archive:
            for name in sorted(names):
                digest,src=expected[name.lower()]
                actual=hashlib.sha256((args.inputs/src).read_bytes()).hexdigest()
                if actual!=digest:
                    raise ValueError('Wrong inherited input: '+name)
                candidates=[n for n in archive.namelist() if Path(n).name.lower()==name.lower()]
                matches=[n for n in candidates if hashlib.sha256(archive.read(n)).hexdigest()==digest]
                print(name, 'exact matches', matches,flush=True)
                if not matches:
                    unresolved.append(name)
            for n in archive.namelist():
                if Path(n).name.lower().startswith(('license','notice')):
                    print('Upstream notice:',n,flush=True)
    if unresolved:
        raise ValueError('Package identity not confirmed: '+', '.join(unresolved))

if __name__=='__main__':
    main()
