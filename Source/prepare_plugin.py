"""Build the local-only TVServerKodi transport from a pinned source revision."""
from pathlib import Path
import os, subprocess, xml.etree.ElementTree as ET


revision='16068b52da0f55cafb928e024e8010eb5754db44'

def prepare_plugin(work):
    checkout=work/'plugin'
    def git(*args):
        return subprocess.check_output(['git','-C',str(checkout),*args],text=True).strip()
    checkout.mkdir()
    git('init','-q')
    git('remote','add','origin','https://github.com/JCalvi/MPTVE3PluginKodi.git')
    git('fetch','--depth=1','origin',revision)
    if git('rev-parse','FETCH_HEAD')!=revision: raise ValueError('Unexpected plugin revision')
    git('checkout',revision,'--','TVServerKodi/*.cs','TVServerKodi/Forms/*.resx','TVServerKodi/TVServerKodi.csproj')
    src=checkout/'TVServerKodi'
    proj=ET.parse(src/'TVServerKodi.csproj')
    sources=[src/item.get('Include').replace('\\','/') for item in proj.findall('.//{*}Compile')]
    listener=src/'Listener.cs'
    if listener not in sources: raise ValueError('Missing listener')
    # Use the reviewed cooperative listener for the pinned plugin. The wire
    # protocol and command handlers remain upstream.
    original=listener.read_text(encoding='utf-8-sig')
    if original.count('.Abort()')!=2: raise ValueError('Unexpected pinned listener')
    text=Path(__file__).with_name('ModernKodiListener.cs').read_text(encoding='utf-8')
    if 'IPAddress.Any' in text or 'IPv6Any' in text: raise ValueError('Unexpected wildcard listener')
    listener.write_text(text,encoding='utf-8-sig')
    # Generate WinForms resources from the pinned project's editable files.
    sdk=Path(os.environ['ProgramFiles(x86)'])/'Microsoft SDKs/Windows/v10.0A/bin/NETFX 4.8 Tools'
    resources=[]
    for form in ['CreateShareForm','SetupForm']:
        name='TVServerKodi.Forms.'+form+'.resources'
        path=work/name
        resources.append('-resx:'+str((src/'Forms'/(form+'.resx')).resolve())+','+name)
    return sources,resources
