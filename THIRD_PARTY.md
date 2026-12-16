# 1.0.6 digital broadcast release

Castle packages and analogue/IPTV filters are no longer shipped; fixed provider registration replaces the IoC container. log4net remains referenced by Gentle and other legacy logging paths. Source changes are in the build scripts; both Windows candidates passed automated validation. Physical tuner regression testing remains pending. Historical audit follows.

# 1.0.4 x64-only release

The same signed NuGet packages are retained. The x64 SQLite native member is SHA-256-locked to the identical hash observed in both successful preview builds (run 49447207877). All native and rebuilt managed images passed x64 checks; pure IL dependencies are architecture-neutral. Owner confirmed Kodi 21 hardware operation. Historical audit below remains for provenance.

# 1.0.3 housekeeping

No dependency changes; the release uses the same signed and SHA-256-locked inputs as 1.0.2. Source changes and expanded runtime housekeeping tests are documented in CHANGELOG.md. Physical hardware testing of 1.0.3 remains outstanding.

# 1.0.2 candidate dependency refresh

See DISTRIBUTION.md for the new dependency versions. The audit below records historical 1.0.1 evidence, not validation of 1.0.2. Signed package verification and both candidate builds passed (runs 49276050823 and 49276050966). The upstream SQLite public-domain terms are documented in DISTRIBUTION.md and SOURCE.md. Package and DLL hashes are now locked to the verified inputs; exact upstream build reproducibility is not claimed.

# Final 1.0.1 audit update

The historical 1.0.0 audit below is preserved for traceability. Its pending items are superseded by these changes:

- Both native-filter integration builds passed (run 49242593367).
- Both full builds with the thirteen managed assemblies rebuilt from source passed (run 49242940829).
- Exact official NuGet byte matches passed (run 49243173191): Castle.Core lib/net462, Castle.Windsor lib/net462, log4net lib/net45, SQLite lib/net46 and SQLite.Interop build/net46/x86.
- Only those five standard DLLs remain as precompiled dependencies. All other shipped code is rebuilt. The source data is pinned, and the XMLTV DTD and MP2 licence attribution are recorded in DISTRIBUTION.md.
- The corresponding-source map and build instructions are included with the package. Real tuner testing of 1.0.1 is still outstanding; 1.0.0 was tested successfully by the owner.

Current source and release terms: [DISTRIBUTION.md](DISTRIBUTION.md), [SOURCE.md](SOURCE.md).

---

# Runtime source and licensing inventory (working audit)

This document records observed file versions and candidate sources; it is not a declaration that the whole package is cleared for public binary redistribution. It was prepared against the actual successful 1.0.0 Kodi 22 validation package at standalone commit 40c1498fa62b4be7dc46b5ff9af4d90cc697e4d6. The original input hashes are recorded in runtime.sha256; do not substitute files based only on their version strings.

Source pins:
- TVE3 MP2 Core3 3.0.24: https://github.com/MediaPortal/MediaPortal-1/tree/2d5f4c979d00eb3de978ef3a6de4055420b391df
- MP1 1.32 and 1.39: see build.py and Source/backports.py.
- MP2 2.5: https://github.com/MediaPortal/MediaPortal-2/tree/787b308c7c840f1eb1ed60a5b53c0399f46e99cc
- Local source and patches: https://github.com/JCalvi/pvr.mediaportal.standalone

## Managed and data components

| Runtime components | Observed version / origin | Licence evidence and remaining work |
| --- | --- | --- |
| Castle.Core.dll, Castle.Windsor.dll | 5.1.1, 6.0.0 | Apache-2.0; verify exact Windsor release notices; https://github.com/castleproject/Windsor |
| log4net.dll | 2.0.14 | Apache-2.0; notice included |
| Gentle.Common.dll, Gentle.Framework.dll | 1.5.0.29113, MediaPortal patched build | LGPL-2.1 text in pinned upstream Common-MP-TVE3/External/Gentle.NET/Documentation/license.txt; binary blobs match the pinned tree; confirm corresponding modified source and replaceability |
| Gentle.Provider.SQLite.dll | 1.5.0.29087 | LGPL-2.1, same upstream Gentle.NET source directory; exact binary match |
| DirectShowLib.dll | 2.0.0.1408 | Embedded file copyright identifies LGPL-2.1; candidate source Common-MP-TVE3/DirectShowLib; confirm version and notices |
| System.Data.SQLite.dll, x86/SQLite.Interop.dll | 1.0.108.0 | Public domain per file metadata and https://system.data.sqlite.org/home/doc/trunk/www/copyright.wiki ; exact binary match |
| HttpServer.dll | 1.0.0.0, Gauffin Telecom AB | Exact upstream binary match, but corresponding source and licence still unresolved; investigate removal of unused network tuner code |
| Ionic.Zip.dll | 1.7.2.18, Ionic.Zip.Partial.dll | Exact upstream binary match; DotNetZip has MS-PL and additional third-party notices; verify exact partial build provenance or replace |
| Microsoft.Owin.dll, Microsoft.Owin.Hosting.dll, Microsoft.Owin.Host.HttpListener.dll | 4.1.0 | Apache-2.0 family; confirm exact release notices, assess need/security |
| Owin.dll | OWIN interface | https://github.com/owin/owin.dll ; confirm exact version and notices |
| Common.Utils.dll, PluginBase.dll, PowerScheduler.Interfaces.dll, SetupControls.dll, TVDatabase.dll, TvControl.dll, TvLibrary.Interfaces.dll, TvLibrary.Utils.dll, WebEPG.dll | 1.32.000.0, MP2 Core3 | Candidate corresponding GPL source in pinned TVE3 tree. Verify or rebuild from source; preserve API and database schema |
| Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll | 1.0.0.0 | Exact binary match in TVE3 NuGet References; source candidate TvEngine3/TVLibrary/TvLibrary.IntegrationProvider.Interfaces |
| MediaPortal.Utilities.dll, UPnP.dll | 2.5.2401.14759, MP2.5_Final-787b30 | Candidate source projects under MediaPortal/Source/Core in exact MP2 release revision; verify licence and dependency notices |
| Empty.tve3 | Schema 61, empty seed | Exact blob match to MP2.5_Final's MediaPortal/Source/UI/TV/SlimTvService3/Database/MP2TVE_3.s3db |
| Tuning.zip | TVE3 tuning parameters and XMLTV DTD | Generated from pinned TVE3 source by Source/prepare_tuning.py; no longer packages inherited WebEPG assets or unused configuration. Review data-specific and XMLTV DTD notices |
| castle.config, log4net.config, MPIPTVSource.ini | MP2 runtime configuration | log4net.config exact upstream blob match; review remaining configuration provenance |
| KodiTV.exe, KodiTV.Integration.Local.dll, KodiTV.Bundle.exe | Local build | Local source in Source/ and PVR/ |
| TVLibrary.dll, TvService.exe, SetupTv.exe, TvBusinessLayer.dll, Plugins/XmlTvImport.dll | Rebuilt GPL source | See build.py, Source/prepare_*.py; SetupTv and XMLTV still use resources extracted from pinned upstream binaries, to be replaced with editable corresponding resources |
| Plugins/TVServerKodi.dll | 1.32.0.145 | Pinned public plugin source in DISTRIBUTION.md |
| Native Kodi PVR client | Kodi 21 / 22 | Pinned Kodi PVR source, Kodi headers, Live555 and TinyXML; notices copied by PVR/prepare.py |

## Native engine filters

The following are real payload files, not the Kodi client DLL. Matching project paths were located in the pinned TVE3 source tree, but the exact native build revisions and static third-party dependencies must still be confirmed or the files rebuilt. Do not assume all binaries match just because a similarly named source project exists.

| File(s) | Source candidate under DirectShowFilters/ |
| --- | --- |
| TsWriter.ax (3.1.33.30) | TsWriter/MPTSWriter.vcxproj |
| TsReader.ax (5.2.3.43) | TsReader/TsReader.vcxproj |
| TsMuxer.ax | TsMuxer/TsMuxer.vcxproj |
| StreamingServer.dll | StreamingServer/StreamingServer.vcxproj |
| MPFileWriter.ax | MPWriter/source/MPFileWriter.cpp (GPL-2.0-or-later header) |
| MPIPTVSource.ax, MPIPTV_FILE.dll, MPIPTV_HTTP.dll, MPIPTV_RTP.dll, MPIPTV_RTSP.dll, MPIPTV_UDP.dll | MPIPTVSource subprojects |
| dxerr9.dll | DXErr9/source/dxerr9.cpp, includes legacy DirectX error helper; verify static library redistribution or remove if unused |

## Exact upstream binary matches

Git blob hashes calculated from the actual package bytes match these files in the pinned TVE3 tree:
- TvEngine3/TVLibrary/TVDatabase/references/Gentle.Common.dll: 63770da3c303c44f47426dc244c51e0027ebaf1c
- TvEngine3/TVLibrary/TVDatabase/references/Gentle.Framework.dll: df5917ea4f8ff2b7f8450f3da79420778a490305
- TvEngine3/TVLibrary/NuGet/MediaPortal.TvEngine.Core3/References/Gentle.Provider.SQLite.dll: 0bc0c116c869fe7a53f976f48e784acd65ce25f7
- same References folder, System.Data.SQLite.dll: 59f3dcc375988dbd291f100bd06f259b88a887e0
- same References folder, x86/SQLite.Interop.dll: 6376bcb16f130c05a40faf7edf731d15604666f5
- same References folder, Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces.dll: 0563164669cb0df8a7d1b3efc52b8db4fc3da24c
- TvEngine3/TVLibrary/TVServer.Base/HttpServer.dll: 4a306fbe30d7f67e6ea25a523f2021c7ba930be5
- TvEngine3/TVLibrary/TVServer.Base/Ionic.Zip.dll: 4d9873c8d81fa2927d2a43c19c7ac737932f9a8b
- TvEngine3/TVLibrary/TVServer.Base/log4net.config: 36915137db65bd6dc467e0b1b9d00e966f20e209

Exact matches establish provenance, not necessarily redistribution rights or corresponding source completeness.

## Dependency removal after 1.0.0 validation

The actual managed assembly reference graph showed no assembly referencing HttpServer.dll. UPnP, Microsoft OWIN and MediaPortal.Utilities were retained solely by the unused DRI network tuner implementation in TVLibrary. This implementation and its conditional-access branches are now excluded; local Windows BDA detection remains in LocalDeviceDetector. DXErr9 was only imported by HResult for diagnostic text, now replaced with DirectShow/.NET error text. The XMLTV importer now uses .NET Framework ZIP extraction instead of Ionic.Zip. The nine removed assemblies are rejected by package checks. These changes need a fresh Windows build and regression tests; the observations above describe the earlier package.

WebEPG.dll is no longer required: the original GPL Xml profile reader is compiled into TVLibrary, preserving satellite dish/DiSEqC settings without the unused web EPG engine. This is pending compilation testing.

The official MP2.5 release archive (SHA-256 165045043c5e3e914c8c56335091adc8a6993c83566f6c0b718e93069da8b94a) was extracted without running its installer. The public input-recovery workflow 49240876657 verified the exact SHA-256 of every then-required file, including the WinForms resource inputs.

SetupTv and XMLTV UI resources are now generated from the editable .resx files of the pinned MP1 project, replacing binary resource extraction. This change requires compilation and configuration UI testing. The Microsoft DirectShow sample comparison found 63/68 .cpp/.h files identical after line-ending normalisation; the five differences are include style, include guards and MediaPortal's filter-category registration change. The pinned Microsoft MIT licence is included in Notices.

## Native rebuild validation

The source validation at https://github.com/JCalvi/pvr.mediaportal.standalone/actions/runs/49241898735 successfully built the complete native filter set in Win32 Release without the obsolete DirectX NuGet package. The default build now uses the source-built filters instead of the inherited binaries. TsMuxer.ax is excluded: its COM CLSID 511d13f0-8a56-42fa-b151-b72a325cf71a appeared only in the original TsMuxer binary, not in the other actual managed/native payload files, and it is not registered in the standalone activation manifest. The source-built filter package still needs full integration and physical tuner regression testing. DirectShow base class MIT and engine Live555 licence texts accompany the code.

The remaining 13 MediaPortal/Gentle managed DLLs are now built from the pinned Core3 source using Source/build_managed.py. The original Gentle strong-name key is available in the pinned source tree. This change is pending compilation and full smoke validation, including SQLite and the original UI. The Windows Update diagnostic is late-bound to the same Windows COM API to avoid importing obsolete interop metadata.

## Validation status

Both Kodi versions of the SQLite-only candidate compiled and passed engine startup/shutdown, configuration startup, loopback socket and backend protocol smoke tests. The private artifacts have been retained for the owner to test. A real tuner, EPG import and recording test is still required. This audit does not authorize a public binary release until the remaining source/licence issues are resolved.

## 1.0.8 update

The preceding audit records historical versions and is not an inventory of the current payload. The 1.0.8 build uses .NET 10 SDK 10.0.405 and version-pinned Microsoft compatibility packages. Exact restored dependency locks, NuGet metadata and licence/notice files accompany the release. Active engine Live555/RTSP, Castle, external database providers, WebEPG engine and obsolete capture implementations are absent from the prepared runtime. Historical notices remain for attribution. See SOURCE.md and DISTRIBUTION.md for the current source map and validation limits.

## 1.0.10 Framework payload

The current payload uses Windows .NET Framework 4.8/4.8.1, not the .NET 10 compatibility packages described above. The signed log4net 3.6.0 net462 and System.Data.SQLite 2.0.5 net471 members and SourceGear.sqlite3 3.55.0 x64 are hash-locked. See SOURCE.md and DISTRIBUTION.md for current source and licensing details.
