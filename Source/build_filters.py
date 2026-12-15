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
    'LiveMedia555/LiveMedia555.vcxproj',
    'TsWriter/MPTSWriter.vcxproj',
    'TsReader/TsReader.vcxproj',
    'StreamingServer/StreamingServer.vcxproj',
]
OUTPUTS = [
    'TsWriter/bin/Release/TsWriter.ax',
    'TsReader/bin/Release/TsReader.ax',
    'StreamingServer/bin/Release/StreamingServer.dll',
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
    streaming=filters/'StreamingServer/Source/main.cpp'
    text=streaming.read_bytes().decode('latin-1')
    old=r'%s\\Team MediaPortal\\MediaPortal TV Server\\log\\streaming server.Log'
    if text.count(old)!=2: raise ValueError('Unexpected streaming log paths')
    text=text.replace(old,r'%s\\MPStandalone\\Log\\StreamingServer.log').replace('CSIDL_COMMON_APPDATA','CSIDL_LOCAL_APPDATA')
    streaming.write_bytes(text.encode('latin-1'))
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
    native_edit('LiveMedia555/liveMedia/OggFileSink.cpp',
                ('(u_int64_t)(1 << KFGSHIFT)', '(u_int64_t(1) << KFGSHIFT)'))
    native_edit('LiveMedia555/liveMedia/H263plusVideoStreamParser.cpp',
                ('      fprintf(stderr, "%s: Buffer too small (%u)', '      fprintf(stderr, "%s: Buffer too small (%td)'),
                ('    fprintf(stderr, "%s: Buffer too small (%u)', '    fprintf(stderr, "%s: Buffer too small (%td)'))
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
    native_edit('StreamingServer/Source/TSThread.cpp',
                ('unsigned long m_threadHandle = _beginthread', 'uintptr_t threadToken = _beginthread'),
                ('if (m_threadHandle == (unsigned long)INVALID_HANDLE_VALUE)', 'if (threadToken == static_cast<uintptr_t>(-1))'))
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
    scalar_keys('LiveMedia555/liveMedia/MatroskaFile.cpp', [["(char const*)newTrack->trackNumber","reinterpret_cast<char const*>(static_cast<uintptr_t>(newTrack->trackNumber))",1],["(char const*)trackNumber","reinterpret_cast<char const*>(static_cast<uintptr_t>(trackNumber))",5]])
    scalar_keys('LiveMedia555/liveMedia/OggFile.cpp', [["(char const*)newTrack->trackNumber","reinterpret_cast<char const*>(static_cast<uintptr_t>(newTrack->trackNumber))",1],["(char const*)trackNumber","reinterpret_cast<char const*>(static_cast<uintptr_t>(trackNumber))",4],["(char const*)resultTrackNumber","reinterpret_cast<char const*>(static_cast<uintptr_t>(resultTrackNumber))",1]])
    scalar_keys('LiveMedia555/liveMedia/MediaSession.cpp', [["(char const*)key","reinterpret_cast<char const*>(static_cast<uintptr_t>(key))",2]])
    scalar_keys('LiveMedia555/liveMedia/MPEG2TransportFileServerMediaSubsession.cpp', [["(char const*)clientSessionId","reinterpret_cast<char const*>(static_cast<uintptr_t>(clientSessionId))",2]])
    scalar_keys('LiveMedia555/liveMedia/MPEG2TransportStreamFramer.cpp', [["(char*)pid","reinterpret_cast<char*>(static_cast<uintptr_t>(pid))",2]])
    scalar_keys('LiveMedia555/liveMedia/OnDemandServerMediaSubsession.cpp', [["(char const*)clientSessionId","reinterpret_cast<char const*>(static_cast<uintptr_t>(clientSessionId))",4]])
    scalar_keys('LiveMedia555/liveMedia/PassiveServerMediaSubsession.cpp', [["(char const*)clientSessionId","reinterpret_cast<char const*>(static_cast<uintptr_t>(clientSessionId))",4]])
    scalar_keys('LiveMedia555/liveMedia/RTPSink.cpp', [["long SSRC_long = (long)SSRC;","uintptr_t SSRC_long = static_cast<uintptr_t>(SSRC);",3]])
    scalar_keys('LiveMedia555/liveMedia/RTPSource.cpp', [["long SSRC_long = (long)SSRC;","uintptr_t SSRC_long = static_cast<uintptr_t>(SSRC);",3]])
    scalar_keys('LiveMedia555/liveMedia/RTCP.cpp', [["(char*)(long)ssrc","reinterpret_cast<char*>(static_cast<uintptr_t>(ssrc))",3],["(void*)(long)curTimeCount","reinterpret_cast<void*>(static_cast<uintptr_t>(curTimeCount))",1]])
    scalar_keys('LiveMedia555/groupsock/Groupsock.cpp', [["(char*)(long)sock","reinterpret_cast<char*>(static_cast<intptr_t>(sock))",5]])
    scalar_keys('LiveMedia555/groupsock/NetInterface.cpp', [["(char*)(long)(port.num())","reinterpret_cast<char*>(static_cast<uintptr_t>(port.num()))",2],["(char*)(long)(sock->port().num())","reinterpret_cast<char*>(static_cast<uintptr_t>(sock->port().num()))",1]])
    scalar_keys('LiveMedia555/liveMedia/RTPInterface.cpp', [["(char const*)(long)sockNum","reinterpret_cast<char const*>(static_cast<intptr_t>(sockNum))",2],["(char const*)(long)(sockNum)","reinterpret_cast<char const*>(static_cast<intptr_t>(sockNum))",1],["(char const*)(long)streamChannelId","reinterpret_cast<char const*>(static_cast<uintptr_t>(streamChannelId))",3]])
    scalar_keys('LiveMedia555/liveMedia/RTSPServer.cpp', [["(char const*)socketNum","reinterpret_cast<char const*>(static_cast<intptr_t>(socketNum))",7]])
    scalar_keys('StreamingServer/Source/TsMPEG2TransportStreamFramer.cpp', [["(char*)pid","reinterpret_cast<char*>(static_cast<uintptr_t>(pid))",2]])
    # Log numeric MPEG start codes as numbers, not invented addresses.
    native_edit('LiveMedia555/liveMedia/MPEG1or2VideoRTPSink.cpp',
                ('<< (void*)startCode', '<< startCode'))
    native_edit('LiveMedia555/liveMedia/MPEG1or2VideoStreamFramer.cpp',
                ('<< (void*)next4Bytes', '<< next4Bytes'))
    native_edit('LiveMedia555/liveMedia/MPEG4VideoStreamFramer.cpp',
                ('<< (void*)next4Bytes', '<< next4Bytes'))
    # The upstream example DeviceSource has no input data. Its zero-length
    # frame must not pass an invalid placeholder address to memmove.
    native_edit('LiveMedia555/liveMedia/DeviceSource.cpp',
                ('(u_int8_t*)0xDEADBEEF', 'NULL'),
                ('memmove(fTo, newFrameDataStart, fFrameSize);',
                 'if (fFrameSize != 0 && newFrameDataStart != NULL) memmove(fTo, newFrameDataStart, fFrameSize);'))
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
    scalar_keys('LiveMedia555/liveMedia/RTSPRegisterSender.cpp', [["unsigned fakeRTSPURLSize","size_t fakeRTSPURLSize",1],["unsigned proxyURLSuffixParameterSize","size_t proxyURLSuffixParameterSize",2],["unsigned transportHeaderSize","size_t transportHeaderSize",2]])
    scalar_keys('LiveMedia555/liveMedia/ServerMediaSession.cpp', [["unsigned ipAddressStrSize","size_t ipAddressStrSize",1],["unsigned const sourceFilterFmtSize","size_t const sourceFilterFmtSize",1],["unsigned sdpLength","size_t sdpLength",1],["unsigned mediaSDPLength","size_t mediaSDPLength",1]])
    scalar_keys('LiveMedia555/liveMedia/RTPSink.cpp', [["unsigned rtpmapFmtSize","size_t rtpmapFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/H265VideoRTPSink.cpp', [["unsigned fmtpFmtSize","size_t fmtpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/H264VideoRTPSink.cpp', [["unsigned fmtpFmtSize","size_t fmtpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/MPEG4ESVideoRTPSink.cpp', [["unsigned fmtpFmtSize","size_t fmtpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/MPEG4GenericRTPSink.cpp', [["unsigned fmtpFmtSize","size_t fmtpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/MPEG4LATMAudioRTPSink.cpp', [["unsigned fmtpFmtSize","size_t fmtpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/TheoraVideoRTPSink.cpp', [["unsigned fmtpSDPLineMaxSize","size_t fmtpSDPLineMaxSize",1]])
    scalar_keys('LiveMedia555/liveMedia/VorbisAudioRTPSink.cpp', [["unsigned fmtpSDPLineMaxSize","size_t fmtpSDPLineMaxSize",1]])
    scalar_keys('LiveMedia555/liveMedia/DVVideoRTPSink.cpp', [["unsigned fmtpSDPFmtSize","size_t fmtpSDPFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/OnDemandServerMediaSubsession.cpp', [["unsigned sdpFmtSize","size_t sdpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/PassiveServerMediaSubsession.cpp', [["unsigned sdpFmtSize","size_t sdpFmtSize",1]])
    scalar_keys('LiveMedia555/liveMedia/RTCP.cpp', [["unsigned length = strlen((char const*)value);","size_t length = strlen((char const*)value);",1]])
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
