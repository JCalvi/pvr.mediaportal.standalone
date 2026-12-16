"""Collect restored NuGet lock files and upstream legal metadata."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

def collect(audit, destination):
    destination.mkdir(parents=True, exist_ok=True)
    packages=set()
    for lock in sorted(audit.glob('*.packages.lock.json')):
        shutil.copyfile(lock,destination/lock.name)
        for graph in json.loads(lock.read_text(encoding='utf-8'))['dependencies'].values():
            for name,record in graph.items():
                if record.get('resolved') and record.get('contentHash'):
                    packages.add((name.lower(),record['resolved']))
    if not packages:
        raise ValueError('Missing restored package identities')
    global_path=os.environ.get('NUGET_PACKAGES')
    if not global_path:
        line=subprocess.check_output(['dotnet','nuget','locals','global-packages','--list'],text=True).strip()
        global_path=line.split(': ',1)[1]
    for name,version in sorted(packages):
        archive=Path(global_path)/name/version/(name+'.'+version+'.nupkg')
        if not archive.is_file():
            raise ValueError('Missing restored package '+str(archive))
        target=destination/(name+'-'+version)
        target.mkdir()
        with zipfile.ZipFile(archive) as package:
            for index,entry in enumerate(package.namelist()):
                leaf=Path(entry).name
                if not entry.endswith('/') and (leaf.lower().endswith('.nuspec') or leaf.lower().startswith(('license','licence','notice','thirdpartynotice','third-party-notice','copying'))):
                    (target/(str(index)+'-'+leaf)).write_bytes(package.read(entry))
        if not any(target.glob('*.nuspec')):
            raise ValueError('Missing package metadata: '+name)
    print('Collected restored NuGet metadata and notices for',len(packages),'packages')
