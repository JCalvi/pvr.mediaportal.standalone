# Distribution and third-party components

This independent project is released under [GPLv3](LICENSE). Upstream components retain their original terms. The binary package includes the corresponding source directions in [SOURCE.md](SOURCE.md), build instructions, attribution and licence texts. It does not include any proprietary tuner-driver helpers.

## 1.0.10 x64 release

All MediaPortal/Gentle managed libraries and all shipped native TV-engine filters are compiled from pinned, publicly available sources. SetupTv and XMLTV form resources are generated from editable upstream resources. No inherited MediaPortal executable, filter or managed library remains.

The release uses the following three precompiled DLLs from version-pinned NuGet packages. The build verifies package signatures, records SHA-256 values, verifies staged DLLs against the extracted bytes, and includes packaged upstream notices. This is a new validation, not the earlier 1.0.1 binary identity audit.

| Component | Version | Terms |
| --- | --- | --- |
| log4net.dll | 3.6.0 | Apache-2.0 |
| System.Data.SQLite.dll | 2.0.5 | Public domain ([upstream copyright](https://system.data.sqlite.org/home/doc/trunk/www/copyright.wiki)) |
| e_sqlite3.dll (x64, SourceGear.sqlite3) | 3.55.0 | Public domain ([package licence](https://www.nuget.org/packages/SourceGear.sqlite3/3.55.0/License)) |

The two remaining non-binary inputs are editable configuration and an empty schema-61 database from the pinned MP2.5 release, hash checked by runtime.sha256. The seed has no user data. The tuning resources are built from the pinned MediaPortal TVE3 source, including the original unmodified XMLTV DTD by Ed Avis and Gottfried Szing, which is included as separate GPL-covered data. XMLTV's GPLv2 text is provided in Notices. The original data and copyright comments are retained.

MediaPortal 1 and 2 are GPLv3 projects. Gentle and DirectShowLib retain their LGPL-2.1 terms. Historical engine Live555 GPL/LGPL texts and Microsoft MIT DirectShow sample notice are included. The Kodi PVR upstream licence, client Live555 licence and TinyXML notice are included by PVR/prepare.py. The complete source for the statically linked native libraries and the application, together with build instructions, is available as described in SOURCE.md. The LGPL libraries may be modified and replaced or the combined work rebuilt. No additional restrictions on exercising these rights are imposed.

See [THIRD_PARTY.md](THIRD_PARTY.md) for the component audit and verification history. This is a technical redistribution review based on the pinned upstream licences and verified files, not a legal opinion or a warranty of third-party rights.

## Validation

Both x64 Kodi targets passed native architecture verification, SQLite, DirectShow activation, loopback backend, configuration and housekeeping tests in preview run 49447207877. The owner confirmed the Kodi 21 x64 preview works on physical hardware. The release repeats both builds and regression tests, including removal of recognised obsolete x86 caches after successful x64 startup. The exact x64 SQLite DLL hash, observed in both preview builds, is locked along with its signed package and the four unchanged managed dependencies. No schema changes or x86-only binaries are shipped. Exact upstream SQLite build reproducibility is not claimed. Optional vendor-specific hardware and the Kodi 22 target have not been physically tested in this release.

1.0.5 changes resource staging only; the locked dependencies and original source inputs remain unchanged. The release repeats both Windows builds and adds profile initialization and missing-resource recovery checks.

1.0.6 removes Castle and the analogue/IPTV native filters, retaining log4net and the SQLite packages with unchanged signed package and DLL hashes. Both candidate builds passed automated validation; physical tuner regression testing remains pending.

1.0.7 changes the local control transport only, using the existing .NET Framework 4.8 named pipe and data-contract facilities. No new third-party dependencies. Both Windows candidate builds passed automated validation. Physical tuner regression testing remains pending.

## .NET 10 release audit

Additional Microsoft SDK package references are version-pinned and restored from NuGet with signature verification required. The release package includes restored dependency locks, upstream NuGet package metadata and licence/notice files. The framework-dependent engine does not redistribute the Desktop Runtime: the bootstrap downloads it separately from Microsoft and verifies the published SHA-512. See SOURCE.md for source locations.

Build #72 passed both Kodi targets with zero warnings and errors; native bootstrap selection with an installed runtime, IPC, clean database initialization, backup and simulated upgrade/rollback passed. Physical hardware regression, production database migration, XMLTV network download and provisioning on a clean PC remain unverified. Release publication was authorised by the project owner. This is not a claim of complete hardware or legal validation.

## 1.0.9 runtime bootstrap hotfix

Provision both official Microsoft x64 Core and Desktop runtime archives, check their SHA-512 hashes, and remove unused verified private runtime copies when a compatible system installation is present. Release validation includes forced private provisioning on CI. The physical tuner and production-profile tests remain separate.

## 1.0.10 Framework 4.8 release

The current engine uses the Windows Framework 4.8 CLR, without redistributing or downloading a separate runtime. The same signed NuGet package versions are used with the locked Framework-compatible log4net and SQLite member hashes. Both preview targets passed run 49785761131, including actual CLR loading, named-pipe security, configuration and no private runtime provisioning. The owner reported successful physical testing of the preview. The release requires both targets to pass again with compiler warnings treated as errors. XMLTV network downloads and comprehensive production-profile migration remain separate validation areas.
