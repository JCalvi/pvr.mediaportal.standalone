# Corresponding source and build instructions

This is the source map for MediaPortal PVR Standalone Client 1.0.8 (x64 only). The local project's GPLv3 source is published at https://github.com/JCalvi/pvr.mediaportal.standalone. The release tag v1.0.8 and attached source ZIP will contain the complete local build scripts, integration code and modifications. BUILDING.md gives the compilation and installation instructions. The instructions below identify the additional corresponding upstream sources; all are obtainable without credentials or payment.

| Component | Exact source |
| --- | --- |
| MediaPortal TV engine, setup UI, XMLTV plug-in and selected entity (MP1 1.39.0) | https://github.com/MediaPortal/MediaPortal-1/tree/d1f11e283bd918521b1613b3488fe417fa2e5157 |
| SQLite business layer, managed MediaPortal and Gentle libraries, native filters and DirectShow base classes | https://github.com/MediaPortal/MediaPortal-1/tree/2d5f4c979d00eb3de978ef3a6de4055420b391df |
| Empty schema-61 database and original runtime configuration | https://github.com/MediaPortal/MediaPortal-2/tree/787b308c7c840f1eb1ed60a5b53c0399f46e99cc |
| TVServerKodi | https://github.com/JCalvi/MPTVE3PluginKodi/tree/16068b52da0f55cafb928e024e8010eb5754db44 |
| Kodi 21 PVR client | https://github.com/kodi-pvr/pvr.mediaportal.tvserver/tree/b1e39354c8d042092566b1055400ada0c59ba05c |
| Kodi 22 PVR client | https://github.com/kodi-pvr/pvr.mediaportal.tvserver/tree/62332accd6b3900a56514c0887d6a38ea92139a6 |
| Kodi 21 development kit | https://github.com/xbmc/xbmc/tree/a3a448d26b8d560a65655dab2cd122994dc4e146 |
| Kodi 22 development kit | https://github.com/xbmc/xbmc/tree/1ca8866afdedd2784a25258988ac11ff9c1ec79b |
| TinyXML | https://github.com/robotology-dependencies/tinyxml/tree/f83a543bb42d3c75be3b7c1f9f74e1f8d5e6f86a |
| Microsoft DirectShow sample comparison | https://github.com/microsoft/Windows-classic-samples/tree/434f6002bdf9cf9829406c3ff2b33387982d6168 |
| Microsoft .NET compatibility packages | https://github.com/dotnet/runtime ; exact restored package IDs, versions, content hashes and upstream package metadata included in Notices/ModernNuGet |
| Microsoft Windows Desktop Runtime (downloaded separately, not included) | https://github.com/dotnet/runtime ; https://github.com/dotnet/winforms ; https://github.com/dotnet/wpf ; https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json |
| Apache log4net 3.6.0 | https://release-catalog.apache.org/logging-log4net/3.6.0/index.html |
| System.Data.SQLite 2.0.5 | https://www.nuget.org/packages/System.Data.SQLite/2.0.5 ; public source repository https://system.data.sqlite.org/home/doc/trunk/www/source.wiki (release-day code check-in 02288a600e; exact package-build revision not independently established) |
| SourceGear.sqlite3 3.55.0 (native e_sqlite3.dll) | https://www.nuget.org/packages/SourceGear.sqlite3/3.55.0 ; https://sqlite.org/releaselog/3_55_0.html ; https://sqlite.org/src/info/c63252be05c68d554991a6c822b67595ea358916c16f2c27d1c611000e56a985 |

For each GitHub tree, use Code → Download ZIP or fetch the specified revision using Git. The build scripts automatically obtain and patch these revisions. The SQLite source repository and version-specific native release page above provide the upstream source and build information. The original MP2.5 installer archive is used only to recover the SHA-256-pinned editable data; Source/recover_inputs.py does not execute that installer.

The release's binary assets include this source map, build instructions, notices, and a SOURCE-REVISION.txt identifying the exact local build commit. The corresponding source and build instructions are available free of charge from the indicated locations. No private archive is needed. The public-domain SQLite packages are exact signed NuGet inputs locked in dependencies.lock.json. The native package publisher identifies its SQLite version; the exact managed package build revision and native compiler flags have not been independently reconstructed. The underlying code is public domain; this is not a claim of bit-reproducible upstream builds. Users may modify, rebuild, replace or relink the covered components under the applicable licences. No proprietary tuner-driver files are distributed.

If an upstream source URL becomes unavailable, please raise an issue at https://github.com/JCalvi/pvr.mediaportal.standalone/issues so the matching source can be made available.
