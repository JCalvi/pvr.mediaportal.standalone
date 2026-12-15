"""Compile WinForms resources from editable upstream project inputs."""
import os
import re
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

def generate_resources(project, work, exclude=()):
    root = ET.parse(project).getroot()
    ns = root.findtext('.//{*}RootNamespace')
    if not ns:
        raise ValueError('Missing root namespace: '+str(project))
    sdk = Path(os.environ['ProgramFiles(x86)'])/'Microsoft SDKs/Windows/v10.0A/bin/NETFX 4.8 Tools'
    resgen = sdk/'resgen.exe'
    resources = []
    names = set()
    for item in root.findall('.//{*}EmbeddedResource'):
        rel = Path(item.attrib['Include'].replace(chr(92),'/'))
        if rel.suffix.lower() != '.resx' or rel.as_posix() in exclude:
            continue
        src = project.parent/rel
        logical = item.findtext('{*}LogicalName')
        manifest = item.findtext('{*}ManifestResourceName')
        dependent = item.findtext('{*}DependentUpon')
        if logical:
            name = logical
        elif manifest:
            name = manifest+'.resources'
        elif dependent:
            code = (src.parent/dependent).read_text(encoding='utf-8-sig')
            namespace = re.search(r'^\s*namespace\s+([\w.]+)',code,re.M)
            klass = re.search(r'^\s*(?:(?:public|internal|private|protected|partial|sealed|abstract|static)\s+)*class\s+(\w+)',code,re.M)
            if not namespace or not klass:
                raise ValueError('Cannot determine resource name for '+str(src))
            name = namespace[1]+'.'+klass[1]+'.resources'
        else:
            name = ns+'.'+'.'.join(rel.with_suffix('').parts)+'.resources'
        if name in names or '/' in name or chr(92) in name:
            raise ValueError('Duplicate or invalid resource name '+name)
        names.add(name)
        target = work/name
        # Let the modern SDK compile the editable resx with its supported resource writer.
        resources.append('-resx:'+str(src.resolve())+','+name)
    if not resources:
        raise ValueError('No resources compiled: '+str(project))
    print('Generated',len(resources),'editable resources for',project.stem,flush=True)
    return resources
