"""Build a local-only KodiTV client from pinned upstream code."""
from pathlib import Path
import re, shutil, sys, xml.etree.ElementTree as ET
base=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve()
sdk=Path(sys.argv[2]).resolve()/'xbmc/addons/kodi-dev-kit/include'
tiny=Path(sys.argv[3]).resolve()
out=Path(sys.argv[4]).resolve()
out.mkdir(parents=True)
shutil.copytree(src/'src',out/'src')
shutil.copy(base/'LocalEngine.cpp',out/'src')
cmake=(src/'CMakeLists.txt').read_text()
cmake=cmake[cmake.index('set(LIVE555_INCLUDE_DIR'):cmake.index('build_addon(')]
cmake=cmake[:cmake.index('if(WIN32)\n# Misc files')]+cmake[cmake.index('# TSReader sources'):]
(out/'CMakeLists.txt').write_text(f'''cmake_minimum_required(VERSION 3.18)
project(KodiTV LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(KODI_INCLUDE_DIR "{sdk.as_posix()}/kodi")
set(TINYXML_INCLUDE_DIR "{tiny.as_posix()}")
'''+cmake+'''
add_library(pvr.mediaportal.standalone SHARED ${MPTV_SOURCES} src/LocalEngine.cpp
  ${TINYXML_INCLUDE_DIR}/tinyxml.cpp ${TINYXML_INCLUDE_DIR}/tinyxmlerror.cpp
  ${TINYXML_INCLUDE_DIR}/tinystr.cpp ${TINYXML_INCLUDE_DIR}/tinyxmlparser.cpp)
target_compile_definitions(pvr.mediaportal.standalone PRIVATE BUILD_KODI_ADDON TARGET_WINDOWS TARGET_WINDOWS_DESKTOP
  TIXML_USE_STL NOMINMAX _CRT_SECURE_NO_WARNINGS _SILENCE_CXX17_ITERATOR_BASE_CLASS_DEPRECATION_WARNING
  ADDON_GLOBAL_VERSION_GENERAL_USED ADDON_GLOBAL_VERSION_GUI_USED ADDON_GLOBAL_VERSION_FILESYSTEM_USED
  ADDON_GLOBAL_VERSION_TOOLS_USED ADDON_GLOBAL_VERSION_NETWORK_USED ADDON_INSTANCE_VERSION_PVR_USED)
target_link_libraries(pvr.mediaportal.standalone PRIVATE ws2_32)
target_compile_options(pvr.mediaportal.standalone PRIVATE /MP /utf-8)
''')
def edit(name,*changes):
    p=out/'src'/name
    s=p.read_text(encoding='utf-8-sig')
    for old,new in changes:
        if s.count(old)!=1: raise ValueError((name,old))
        s=s.replace(old,new)
    p.write_text(s,encoding='utf-8')
# The task queue's tokens are already intptr_t; keep all their bits on Win64.
edit('lib/live555/BasicUsageEnvironment/BasicTaskScheduler0.cpp',
     ('fDelayQueue.removeEntry((long)prevTask)', 'fDelayQueue.removeEntry(reinterpret_cast<intptr_t>(prevTask))'))
# RTCP stores unsigned 32-bit SSRC/time values as opaque integer keys, not
# dereferenceable pointers. Use a pointer-sized round trip in both directions.
edit('lib/live555/liveMedia/RTCP.cpp',
     ('fTable->Lookup((char*)(long)ssrc)', 'fTable->Lookup(reinterpret_cast<char*>(static_cast<uintptr_t>(ssrc)))'),
     ('fTable->Add((char*)(long)ssrc, (void*)(long)curTimeCount)', 'fTable->Add(reinterpret_cast<char*>(static_cast<uintptr_t>(ssrc)), reinterpret_cast<void*>(static_cast<uintptr_t>(curTimeCount)))'),
     ('fTable->Remove((char*)(long)ssrc)', 'fTable->Remove(reinterpret_cast<char*>(static_cast<uintptr_t>(ssrc)))'),
     ('unsigned long timeCount;', 'uintptr_t timeCount;'),
     ('(unsigned long)(iter->next(key))', 'reinterpret_cast<uintptr_t>(iter->next(key))'),
     ('"reap: checking SSRC 0x%lx: %ld (threshold %d)\\n", (unsigned long)key, timeCount, threshold', '"reap: checking SSRC 0x%llx: %llu (threshold %u)\\n", static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(key)), static_cast<unsigned long long>(timeCount), threshold'),
     ('(unsigned long)threshold', 'static_cast<uintptr_t>(threshold)'),
     ('unsigned long ssrc = (unsigned long)key;', 'uintptr_t ssrc = reinterpret_cast<uintptr_t>(key);'))
# Convert the pinned legacy Windows text to the encoding selected by /utf-8.
header=out/'src/lib/tsreader/TSHeader.cpp'
raw=header.read_bytes()
try:
    raw.decode('utf-8-sig')
except UnicodeDecodeError:
    header.write_text(raw.decode('cp1252').replace('\r\n','\n').replace('\r','\n'),encoding='utf-8')
# The same ONE_WORD_HASH_KEYS convention is used by the Kodi client.
def scalar_keys(name, changes):
    path=out/'src/lib/live555'/name
    raw=path.read_bytes()
    for old,new,count in changes:
        old,new=old.encode('ascii'),new.encode('ascii')
        if raw.count(old)!=count: raise ValueError('Unexpected scalar key '+name+': '+repr(old))
        raw=raw.replace(old,new)
    path.write_bytes(raw)
scalar_keys('groupsock/Groupsock.cpp', [["(char*)(long)sock","reinterpret_cast<char*>(static_cast<intptr_t>(sock))",5]])
scalar_keys('groupsock/NetInterface.cpp', [["(char*)(long)(port.num())","reinterpret_cast<char*>(static_cast<uintptr_t>(port.num()))",2],["(char*)(long)(sock->port().num())","reinterpret_cast<char*>(static_cast<uintptr_t>(sock->port().num()))",1]])
scalar_keys('liveMedia/RTPInterface.cpp', [["(char const*)(long)sockNum","reinterpret_cast<char const*>(static_cast<intptr_t>(sockNum))",2],["(char const*)(long)(sockNum)","reinterpret_cast<char const*>(static_cast<intptr_t>(sockNum))",1],["(char const*)(long)streamChannelId","reinterpret_cast<char const*>(static_cast<uintptr_t>(streamChannelId))",3]])
scalar_keys('liveMedia/RTPSink.cpp', [["long SSRC_long = (long)SSRC;","uintptr_t SSRC_long = static_cast<uintptr_t>(SSRC);",3]])
scalar_keys('liveMedia/RTPSource.cpp', [["long SSRC_long = (long)SSRC;","uintptr_t SSRC_long = static_cast<uintptr_t>(SSRC);",3]])
scalar_keys('liveMedia/MediaSession.cpp', [["(char const*)key","reinterpret_cast<char const*>(static_cast<uintptr_t>(key))",2]])
scalar_keys('liveMedia/MPEG2TransportStreamFramer.cpp', [["(char*)pid","reinterpret_cast<char*>(static_cast<uintptr_t>(pid))",2]])
# The upstream MSVC release macro expands to a comma expression, which
# evaluates discarded arguments. A variadic no-op matches the other compiler
# branch and leaves the existing TSREADER_DEBUG logging path unchanged.
edit('lib/tsreader/TSDebug.h',
     ('#ifdef _MSC_VER\n#define TSDEBUG\n#else\n#define TSDEBUG(...)\n#endif', '#define TSDEBUG(...) ((void)0)'))
edit('addon.cpp',('#include "addon.h"','#include "addon.h"\nint StartLocalEngine();'),
     ('    /* Connect to ARGUS TV */','''    const int port = StartLocalEngine();
    if (!port) return ADDON_STATUS_UNKNOWN;
    CSettings::Get().SetLocalPort(port);'''),
     ('Creating MediaPortal PVR-Client','Creating MediaPortal PVR Standalone client'))
edit('settings.h',('  bool Load();','  bool Load();\n  void SetLocalPort(int port) { m_szHostname = "127.0.0.1"; m_iPort = port; }'))
p=out/'src/settings.cpp'
s=p.read_text()
s=s[:s.index('  if (kodi::addon::CheckSettingString("host"')]+s[s.index('  /* Read setting "timeout"'):]
s=s[:s.index('  if (settingName == "host")')]+s[s.index('  else if (settingName == "ftaonly")'):].replace('else if','if',1)
p.write_text(s)
edit('pvrclient-mediaportal.h',('  ADDON_STATUS TryConnect();','''  ADDON_STATUS TryConnect();
  PVR_ERROR CallSettingsMenuHook(const kodi::addon::PVRMenuhook&) override;'''))
edit('pvrclient-mediaportal.cpp',
     ('#include <kodi/General.h>', '#include <kodi/General.h>\n#include <algorithm>\n#include <kodi/gui/dialogs/Select.h>'),
    ('  m_iCurrentChannel        = -1;', '''  AddMenuHook(kodi::addon::PVRMenuhook(1, 30991, PVR_MENUHOOK_SETTING));
  AddMenuHook(kodi::addon::PVRMenuhook(2, 30992, PVR_MENUHOOK_SETTING));
  AddMenuHook(kodi::addon::PVRMenuhook(3, 30993, PVR_MENUHOOK_SETTING));
  m_iCurrentChannel        = -1;'''),
     ('cPVRClientMediaPortal::~cPVRClientMediaPortal()', (base/'GroupPicker.inc').read_text(encoding='utf-8')+'\ncPVRClientMediaPortal::~cPVRClientMediaPortal()'),
     ('// Wait for 1 minute before re-trying\n      std::this_thread::sleep_for(std::chrono::milliseconds(60000));','''// Keep disconnect responsive if the local server restarts.
      for (int i=0; i<20 && m_running; ++i)
        std::this_thread::sleep_for(std::chrono::milliseconds(100));'''))
package=out/'pvr.mediaportal.standalone'
assets=src/'pvr.mediaportal.tvserver'
shutil.copytree(assets/'resources',package/'resources')
shutil.copy(src/'LICENSE.md',package/'PVR-LICENSE.md')
shutil.copy(src/'src/lib/live555/liveMedia/COPYING',package/'Live555-LICENSE.txt')
shutil.copy(base/'Configure.cmd',package)
shutil.copy(tiny/'readme.txt',package/'TinyXML.txt')
p=package/'resources/settings.xml'
xml=ET.parse(p)
for group in xml.iter('group'):
    for setting in list(group):
        if setting.get('id') in ['host','port']:
            group.remove(setting)
        elif setting.get('id') in ['tvgroup','radiogroup']:
            setting.set('help','30996')
xml.write(p,encoding='utf-8',xml_declaration=True)
po=package/'resources/language/resource.language.en_gb/strings.po'
with po.open('a',encoding='utf-8') as f:
    f.write('\n\nmsgctxt "#30991"\nmsgid "Configure standalone TV"\nmsgstr ""\n')
    for label, message in enumerate(['Standalone TV – Choose TV group', 'Standalone TV – Choose radio group',
                                     'All channels (no filter)', 'Could not load channel groups',
                                     'Choose a group under PVR & Live TV > General > Client specific settings, or enter names separated by semicolons here.'], 30992):
        f.write(f'\nmsgctxt "#{label}"\nmsgid "{message}"\nmsgstr ""\n')
versions=(sdk/'kodi/versions.h').read_text()
def define(key):
    return re.search(r'#define\s+'+key+r'\s+"([^"]+)"',versions)[1]
addon=ET.Element('addon',{'id':'pvr.mediaportal.standalone','name':'MediaPortal PVR Standalone Client','version':'1.0.10','provider-name':'JCalvi'})
req=ET.SubElement(addon,'requires')
for dep in ['GLOBAL_VERSION_'+k for k in ['MAIN','GENERAL','GUI','FILESYSTEM','NETWORK','TOOLS']]+['INSTANCE_VERSION_PVR']:
    name='ADDON_'+dep
    ET.SubElement(req,'import',addon=define(name+'_XML_ID'),version=define(name))
ET.SubElement(addon,'extension',point='kodi.pvrclient',library_windows='pvr.mediaportal.standalone.dll')
meta=ET.SubElement(addon,'extension',point='xbmc.addon.metadata')
ET.SubElement(meta,'platform').text='windows-x86_64'
ET.SubElement(meta,'summary',lang='en_GB').text='Live TV and recordings with a built-in Windows TV server'
ET.SubElement(meta,'description',lang='en_GB').text='Independent project by JCalvi. Starts a local TV engine automatically. Use Configure standalone TV in PVR client-specific settings to scan channels.'
ET.SubElement(meta,'license').text='GPL-3.0-or-later and bundled third-party licences'
ET.indent(addon)
ET.ElementTree(addon).write(package/'addon.xml',encoding='utf-8',xml_declaration=True)
