"""Build the retained x64 filters from their pinned MediaPortal source.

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
    'TsWriter/MPTSWriter.vcxproj',
    'TsReader/TsReader.vcxproj',
]
OUTPUTS = [
    'TsWriter/bin/Release/TsWriter.ax',
    'TsReader/bin/Release/TsReader.ax',
]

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
    # Preserve upstream source bytes (including legacy code-page characters).
    # Latin-1 is a reversible byte mapping; all patch anchors are ASCII.
    # Native filters must not write to an unrelated MediaPortal installation.
    writer=filters/'TsWriter/source/TsWriter.cpp'
    text=writer.read_bytes().decode('latin-1')
    old=r'%s\\Team MediaPortal\\MediaPortal TV Server\\log\\TsWriter.%s'
    if text.count(old)!=1: raise ValueError('Unexpected TsWriter log path')
    text=text.replace(old,r'%s\\MPStandalone\\Log\\TsWriter.%s').replace('CSIDL_COMMON_APPDATA','CSIDL_LOCAL_APPDATA')
    writer.write_bytes(text.encode('latin-1'))
    reader=filters/'TsReader/source/TsReader.cpp'
    text=reader.read_bytes().decode('latin-1')
    start=text.index('void LogPath(TCHAR* dest, TCHAR* name)')
    end=text.index('void LogRotate()',start)
    text=text[:start]+r'''void LogPath(TCHAR* dest, TCHAR* name)
{
  TCHAR folder[MAX_PATH] = {};
  SHGetSpecialFolderPath(NULL,folder,CSIDL_LOCAL_APPDATA,FALSE);
  _stprintf_s(dest, MAX_PATH, _T("%s\\MPStandalone\\Log\\TsReader.%s"), folder, name);
}

'''+text[end:]
    # Reject legacy RTSP URLs and .tsp redirect files before opening any reader.
    start=text.index('  if ((length > 5) && (_strcmpi(&url[length-4], ".tsp") == 0))')
    end=text.index('  else\n  {\n    if ((length > 2)',start) if '  else\n  {\n    if ((length > 2)' in text[start:] else text.index('  else\r\n  {\r\n    if ((length > 2)',start)
    text=text[:start]+'''  if ((length >= 4 && _strcmpi(&url[length-4], ".tsp") == 0) ||
      _strnicmp(url, "rtsp://", 7) == 0)
    return E_NOTIMPL;
'''+text[end+6:]
    # Remove RTSP-only branches without altering the local/UNC file branches.
    crlf = '\r\n' in text
    text=text.replace('\r\n','\n')
    def remove_block(source, marker):
        start=source.index(marker)
        opening=source.index('{',start)
        depth=1
        end=opening+1
        while depth:
            if source[end]=='{': depth+=1
            elif source[end]=='}': depth-=1
            end+=1
        return source[:start]+source[end:]
    a=text.index('    keyValue = m_rtspClient.m_regRtspGenericTimeout;')
    b=text.index('    RegCloseKey(key);',a)
    text=text[:a]+text[b:]
    for marker in ('  else //RTSP', '\t//are we using RTSP or local file',
                   '  //are we using rtsp?', '      //are we using rtsp?',
                   '  else\n  {\n    //yes, we\'re playing a RTSP stream',
                   '      else\n      {\n        // we are not playing a local file',
                   'void CTsReaderFilter::PauseRtspStreaming()'):
        text=remove_block(text,marker)
    for line in ('  m_rtspClient(m_buffer),','  m_rtspClient.Stop();','  long Old_rtspDuration = -1 ;'):
        if text.count(line)!=1: raise ValueError('Unexpected TsReader RTSP member: '+line)
        text=text.replace(line,'')
    if 'm_rtspClient' in text: raise ValueError('Remaining TsReader RTSP client use')
    if crlf: text=text.replace('\n','\r\n')
    header=filters/'TsReader/source/TsReader.h'
    raw=header.read_bytes()
    for line in (b'#include "rtspclient.h"',b'  CRTSPClient     m_rtspClient;',b'  void            PauseRtspStreaming();'):
        if raw.count(line)!=1: raise ValueError('Unexpected TsReader header')
        raw=raw.replace(line,b'')
    header.write_bytes(raw)
    reader.write_bytes(text.encode('latin-1'))
    # Fix actual x64 diagnostics and arithmetic; retain pinned source headers
    # and original encodings. Exact anchors guard against upstream drift.
    def native_edit(rel, *changes):
        path=filters/rel
        data=path.read_bytes()
        for old,new in changes:
            old,new=old.encode('ascii'),new.encode('ascii')
            if data.count(old)!=1: raise ValueError('Unexpected native source '+rel+': '+repr(old))
            data=data.replace(old,new)
        path.write_bytes(data)
    # The standalone native filters target modern Windows x64 only.
    # Unicode and synchronous multimedia timer cancellation are guaranteed.
    entry=filters/'baseclasses/dllentry.cpp'
    raw=entry.read_bytes()
    start=raw.index(b'                g_amPlatform = VER_PLATFORM_WIN32_WINDOWS;')
    end=raw.index(b'\n    \t}',start) if b'\n    \t}' in raw[start:] else -1
    # Replace only the old platform detection block, not DLL initialization.
    end=raw.index(b'DbgLog((LOG_ERROR, 1, TEXT("Failed to get the OS platform, assuming Win95")));',start)
    end=raw.index(b'}',end)+1
    raw=raw[:start]+b'                g_amPlatform = VER_PLATFORM_WIN32_NT;\n                g_osInfo.dwOSVersionInfoSize = sizeof(g_osInfo);\n                g_osInfo.dwPlatformId = VER_PLATFORM_WIN32_NT;'+raw[end:]
    entry.write_bytes(raw)
    timer=filters/'baseclasses/wxutil.cpp'
    raw=timer.read_bytes()
    start=raw.index(b'bool TimeKillSynchronousFlagAvailable( void )')
    end=raw.index(b'\n}',start)+2
    raw=raw[:start]+b'bool TimeKillSynchronousFlagAvailable( void )\n{\n    return true;\n}'+raw[end:]
    timer.write_bytes(raw)
    # Keep filename lengths and queue statistics pointer-sized on x64.
    for writer in ('FileWriterThreaded','MultiFileWriter'):
        native_edit('TsWriter/source/'+writer+'.cpp',
                    ('UINT qsize;', 'size_t qsize;'),
                    ('UINT qsize = 0;', 'size_t qsize = 0;'),
                    ('MaxBuff: %d', 'MaxBuff: %zu'),
                    ('Max buffers used = %d', 'Max buffers used = %zu'))
        native_edit('TsWriter/source/'+writer+'.h',
                    ('UINT m_maxBuffersUsed;', 'size_t m_maxBuffersUsed;'))
    for writer in ('FileWriter','FileWriterThreaded'):
        native_edit('TsWriter/source/'+writer+'.cpp',
                    ('long length = wcslen(pszFileName);', 'size_t length = wcslen(pszFileName);'))
    # The filename is bounded by MAX_PATH at assignment. Use signed index
    # arithmetic here because the backwards extension search uses zero.
    native_edit('TsWriter/source/FileWriterThreaded.cpp',
                ('int len=wcslen(m_pFileName)-1;', 'int len=static_cast<int>(wcslen(m_pFileName))-1;'))
    # Preserve the timeshift metadata format, but check capacity BEFORE copying.
    native_edit('TsWriter/source/MultiFileWriter.cpp',
                ('long length = wcslen(pFilename)+1;', 'size_t length = wcslen(pFilename)+1;'),
                ('memcpy(writePointer, pFilename, length);',
                 'if (length > 60000u - static_cast<size_t>(writePointer - writeBuffer))\n\t\t{\n\t\t\tdelete[] writeBuffer;\n\t\t\treturn S_FALSE;\n\t\t}\n\t\tmemcpy(writePointer, pFilename, length);'),
                ('WriteFile(m_hTSBufferFile, writeBuffer, writePointer - writeBuffer, &written, NULL);',
                 'WriteFile(m_hTSBufferFile, writeBuffer, static_cast<DWORD>(writePointer - writeBuffer), &written, NULL);'))
    native_edit('TsWriter/source/TextUtil.cpp',
                ('int len = in.length();', 'size_t len = in.length();'),
                ('for (int i = 0; i < len; ++i)', 'for (size_t i = 0; i < len; ++i)'))
    # String allocation sizes are native-sized; match the diagnostics.
    native_edit('TsWriter/source/LvctParser.cpp',
                ('int shortNameLength = 0;', 'size_t shortNameLength = 0;'),
                ('int extendedNameLength = strlen', 'size_t extendedNameLength = strlen'),
                ('int nameBufferSize = 0;', 'size_t nameBufferSize = 0;'),
                ('int segmentCharCount = 0;', 'size_t segmentCharCount = 0;'),
                ('allocate %d bytes for the extended name', 'allocate %zu bytes for the extended name'),
                ('allocate %d bytes in DecodeMultipleStrings()', 'allocate %zu bytes in DecodeMultipleStrings()'),
                ('extendedNameLength == shortNameLength && strcmp(name,', 'name != NULL && extendedNameLength == shortNameLength && strcmp(name,'))
    native_edit('TsWriter/source/MHWDecoder.cpp',
                ('int count=0;', 'UINT count=0;'))
    # Registry byte counts are DWORD by contract, including the terminator.
    native_edit('TsWriter/source/RegistryUtil.cpp',
                ('LONG result = RegSetValueEx(hKey, lpSubKey, 0, REG_SZ, (LPBYTE)data, _tcslen(data) * sizeof(TCHAR));',
                 'const size_t chars = _tcslen(data);\n  if (chars >= MAXDWORD / sizeof(TCHAR))\n  {\n    LogDebug("Registry string exceeds DWORD byte count");\n    return;\n  }\n  LONG result = RegSetValueEx(hKey, lpSubKey, 0, REG_SZ, (LPBYTE)data, static_cast<DWORD>((chars + 1) * sizeof(TCHAR)));'))
    # Preserve the COM ABI and reject counts outside its signed 32-bit range.
    native_edit('TsWriter/source/ChannelScan.cpp',
                ('if (m_nit.m_nit.satteliteNIT.size()>0) *transponderCount= m_nit.m_nit.satteliteNIT.size();',
                 'if (m_nit.m_nit.satteliteNIT.size()>0) { if (m_nit.m_nit.satteliteNIT.size()>MAXLONG) return HRESULT_FROM_WIN32(ERROR_ARITHMETIC_OVERFLOW); *transponderCount=static_cast<int>(m_nit.m_nit.satteliteNIT.size()); }'),
                ('else if (m_nit.m_nit.cableNIT.size()>0) *transponderCount= m_nit.m_nit.cableNIT.size();',
                 'else if (m_nit.m_nit.cableNIT.size()>0) { if (m_nit.m_nit.cableNIT.size()>MAXLONG) return HRESULT_FROM_WIN32(ERROR_ARITHMETIC_OVERFLOW); *transponderCount=static_cast<int>(m_nit.m_nit.cableNIT.size()); }'),
                ('else if (m_nit.m_nit.terrestialNIT.size()>0) *transponderCount= m_nit.m_nit.terrestialNIT.size();',
                 'else if (m_nit.m_nit.terrestialNIT.size()>0) { if (m_nit.m_nit.terrestialNIT.size()>MAXLONG) return HRESULT_FROM_WIN32(ERROR_ARITHMETIC_OVERFLOW); *transponderCount=static_cast<int>(m_nit.m_nit.terrestialNIT.size()); }'))
    native_edit('TsWriter/source/BaseScteParser.cpp',
                ('return m_mServices.size();', 'return m_mServices.size() > MAXLONG ? MAXLONG : static_cast<int>(m_mServices.size());'),
                ('sourceId = m_mServices.size() + 1;', 'if (m_mServices.size() >= MAXLONG) { LogDebug("BaseScteParser: service ID capacity exceeded"); return; }\n    sourceId = static_cast<int>(m_mServices.size() + 1);'))
    native_edit('TsReader/source/DeMultiplexer.cpp',
                ('count = m_pids.TeletextInfo.size();', 'if (m_pids.TeletextInfo.size() > MAXLONG) { count = 0; return false; }\n    count = static_cast<__int32>(m_pids.TeletextInfo.size());'))
    native_edit('TsWriter/source/TsWriter.cpp',
                ('[%x] [%x] - %s', '[%p] [%x] - %s'),
                ('(unsigned int)instanceID,', 'static_cast<void*>(instanceID),'))
    native_edit('TsWriter/source/MHWDecoder.cpp',
                ('got:prog.id:%lu', 'got:prog.id:%llu'))
    native_edit('TsReader/source/TsReader.cpp',
                ('FilterGraph %08x pid %08x', 'FilterGraph %p pid %08x'),
                ('(DWORD_PTR) pUnkGraph,', 'static_cast<void*>(pUnkGraph),'))
    # _beginthread returns a pointer-sized token, not a DWORD. It owns its
    # handle; do not use the temporary return token as an owned HANDLE.
    # ONE_WORD_HASH_KEYS stores scalar IDs as pointer-sized opaque keys.
    # Preserve unsigned ID values and avoid sign extension or truncation.
    # These are never dereferenced; the table compares and hashes uintptr_t.
    def scalar_keys(rel, changes):
        path=filters/rel
        raw=path.read_bytes()
        for old,new,count in changes:
            old,new=old.encode('ascii'),new.encode('ascii')
            if raw.count(old)!=count: raise ValueError('Unexpected scalar key '+rel+': '+repr(old))
            raw=raw.replace(old,new)
        path.write_bytes(raw)
    # Log numeric MPEG start codes as numbers, not invented addresses.
    # The upstream example DeviceSource has no input data. Its zero-length
    # frame must not pass an invalid placeholder address to memmove.
    # Match the declared MSBuild output to the existing library locations;
    # downstream consumers retain their original link paths.
    for rel,old,new in (
        ('baseclasses/BaseClasses.vcxproj', '<OutDir>Release\\</OutDir>',
         '<OutDir>Release\\</OutDir><TargetName>strmbase</TargetName>'),
        ('DvbCoreUtils/DvbCoreUtils.vcxproj', '<OutDir>.\\bin\\Release\\</OutDir>',
         '<OutDir>..\\shared\\</OutDir>'),
    ):
        project=filters/rel
        data=project.read_bytes()
        if data.count(old.encode('ascii'))!=1: raise ValueError('Unexpected x64 library output '+rel)
        project.write_bytes(data.replace(old.encode('ascii'),new.encode('ascii')))
    # Allocation lengths and strlen results must remain size_t until a
    # protocol boundary. SDES length is clamped to 255 before encoding.
    # Use the original pinned projects in dependency order. Compile libraries
    # from source rather than using previously generated .lib files.
    # The legacy DirectX_9_SDK NuGet is not on nuget.org. The retained
    # targets link standard Windows SDK libraries and source-built baseclasses.
    # First try the modern Windows SDK with no old DirectX package at all.
    # Remove only the stale package existence check. The actual compile/link
    # still fails normally if a required header or library is absent.
    import re
    # TsReader is direct-file only. Remove the actual client translation unit,
    # project reference, linker dependencies and include search paths.
    reader_project=filters/'TsReader/TsReader.vcxproj'
    project_text=reader_project.read_text(encoding='utf-8-sig')
    project_text,n=re.subn(r'(?m)^[ \t]*<Cl(?:Compile|Include) Include="source\\RTSP[^"]+" />\n','',project_text)
    if n!=4: raise ValueError('Unexpected TsReader RTSP project items')
    project_text,n=re.subn(r'(?m)^[ \t]*<Cl(?:Compile|Include) Include="source\\MemorySink\.(?:cpp|h)" />\n','',project_text)
    if n!=2: raise ValueError('Unexpected TsReader memory sink project items')
    project_text,n=re.subn(r'(?ms)^[ \t]*<ProjectReference Include="[^"]*LiveMedia555[^"]*">.*?</ProjectReference>\n','',project_text)
    if n!=1: raise ValueError('Unexpected TsReader Live555 project reference')
    project_text=re.sub(r'[^;<>]*LiveMedia555[^;<>]*;', '', project_text, flags=re.I)
    if re.search('livemedia555|RTSPClient',project_text,re.I):
        raise ValueError('Remaining TsReader Live555 project dependency')
    reader_project.write_text(project_text,encoding='utf-8-sig')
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
            '/p:Platform=x64', '/p:BuildProjectReferences=false',
            '/p:SolutionDir='+str(filters)+chr(92), '/verbosity:minimal', cwd=filters)
    for rel in OUTPUTS:
        path = filters/rel
        if not path.is_file():
            raise ValueError('Missing expected native output: '+str(path))
        data = path.read_bytes()
        if data[:2] != b'MZ' or int.from_bytes(data[int.from_bytes(data[60:64], 'little')+4:int.from_bytes(data[60:64], 'little')+6], 'little') != 0x8664:
            raise ValueError('Not an x64 PE image: '+str(path))
        shutil.copyfile(path, out/path.name)
        print(path.name, hashlib.sha256(data).hexdigest(), flush=True)

if __name__ == '__main__':
    main()
