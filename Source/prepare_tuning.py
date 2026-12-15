"""Package only the tuning resources actually read by Host.cs."""
import io
import subprocess
import zipfile
from pathlib import PurePosixPath
from prepare_business import REVISION

BASE = 'TvEngine3/TVLibrary/TVServer.Base/'

def build_tuning(repo, destination):
    data = subprocess.check_output(['git', '-C', str(repo), 'archive',
        '--format=zip', REVISION, BASE + 'TuningParameters', BASE + 'xmltv/xmltv.dtd'])
    with zipfile.ZipFile(io.BytesIO(data)) as upstream, zipfile.ZipFile(
            destination, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as target:
        for info in sorted(upstream.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                continue
            if not info.filename.startswith(BASE):
                raise ValueError('Unexpected tuning source: ' + info.filename)
            name = info.filename[len(BASE):]
            if not (name.startswith('TuningParameters/') or name == 'xmltv/xmltv.dtd'):
                raise ValueError('Unexpected tuning resource: ' + name)
            if '..' in PurePosixPath(name).parts or '\\' in name or ':' in name:
                raise ValueError('Invalid tuning resource: ' + name)
            # Built-in IPTV and internet radio are discontinued. Preserve broadcast definitions.
            if name.startswith(('TuningParameters/dvbip/','TuningParameters/webstreams/')):
                continue
            entry = zipfile.ZipInfo(name)
            entry.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(entry, upstream.read(info))
    print('Built tuning archive directly from upstream source ' + REVISION)
