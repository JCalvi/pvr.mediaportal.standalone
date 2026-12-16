"""Build one Windows x64 add-on in a fresh checkout with user-supplied non-binary MP2 inputs."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

PINS = {
    '21': ('a3a448d26b8d560a65655dab2cd122994dc4e146','b1e39354c8d042092566b1055400ada0c59ba05c'),
    '22': ('1ca8866afdedd2784a25258988ac11ff9c1ec79b','62332accd6b3900a56514c0887d6a38ea92139a6'),
}
def run(*args):
    subprocess.run(args,check=True)

def checkout(folder, repo, sha, sparse=()):
    run('git','init','-q',folder)
    def git(*args):
        run('git','-C',folder,*args)
    git('remote','add','origin','https://github.com/'+repo+'.git')
    git('fetch','--depth=1','--filter=blob:none','origin',sha)
    if sparse:
        git('sparse-checkout','set',*sparse)
    git('checkout','--detach','FETCH_HEAD')
    if subprocess.check_output(['git','-C',folder,'rev-parse','HEAD'],text=True).strip()!=sha:
        raise ValueError('Unexpected revision for '+repo)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kodi',choices=PINS)
    parser.add_argument('mp2_server',type=Path)
    args=parser.parse_args()
    inputs=args.mp2_server.resolve()
    os.chdir(Path(__file__).resolve().parent)
    if sys.platform!='win32' or sys.maxsize<=2**32 or not __debug__:
        raise SystemExit('Use Windows x64 Python with assertions enabled')
    for folder in ('Engine','upstream','client','tiny','sdk','native','dist','filter-source','filter-output'):
        if Path(folder).exists():
            raise SystemExit('Start in a fresh checkout. Already exists: '+folder)
    for line in Path('runtime.sha256').read_text().splitlines():
        if not (inputs/line.split()[1]).is_file():
            raise SystemExit('Missing MP2 input: '+line.split()[1])
    pf=Path(os.environ['ProgramFiles(x86)'])
    vswhere=pf/'Microsoft Visual Studio/Installer/vswhere.exe'
    vs=subprocess.check_output([vswhere,'-latest','-products','*','-requires','Microsoft.Component.MSBuild','-property','installationPath'],text=True).strip()
    compiler=Path(vs)/'MSBuild/Current/Bin/Roslyn/csc.exe'
    framework=pf/'Reference Assemblies/Microsoft/Framework/.NETFramework/v4.8'
    checkout('upstream','MediaPortal/MediaPortal-1','d1f11e283bd918521b1613b3488fe417fa2e5157',
             ['TvEngine3/TVLibrary/'+p for p in ('SetupTv','TvService','Plugins/XmlTvImport')]+['Common-MP-TVE3'])
    run('git','-C','upstream','fetch','--depth=1','--filter=blob:none','origin','refs/tags/Release_1.39.0:refs/tags/Release_1.39.0')
    # MP2 Core3 3.0.24 SQLite business layer.
    run('git','-C','upstream','fetch','--depth=1','--filter=blob:none','origin','2d5f4c979d00eb3de978ef3a6de4055420b391df')
    py=sys.executable
    # Rebuild native engine filters from corresponding source; no inherited AX/DLLs.
    os.environ['PATH']=str(Path(vs)/'MSBuild/Current/Bin')+os.pathsep+os.environ['PATH']
    run(py,'Source/build_filters.py','filter-source','filter-output')
    run(py,'Source/build.py',inputs,'upstream','--compiler',compiler,'--framework',framework,'--filters',Path('filter-output').resolve())
    run(py,'Installer/verify.py')
    sdk,pvr=PINS[args.kodi]
    checkout('sdk','xbmc/xbmc',sdk,['xbmc/addons/kodi-dev-kit'])
    checkout('client','kodi-pvr/pvr.mediaportal.tvserver',pvr)
    checkout('tiny','robotology-dependencies/tinyxml','f83a543bb42d3c75be3b7c1f9f74e1f8d5e6f86a')
    run(py,'PVR/prepare.py','client','sdk','tiny','native')
    run('cmake','-S','native','-B','native/build','-G','Visual Studio 17 2022','-A','x64')
    run('cmake','--build','native/build','--config','Release','--parallel','3')
    run(py,'PVR/package.py','native',args.kodi)

if __name__=='__main__':
    main()
