# Distribution and third-party components

This independent project is released under [GPLv3](LICENSE). Upstream components retain their original terms. The binary package includes the corresponding source directions in [SOURCE.md](SOURCE.md), build instructions, attribution and licence texts. It does not include any proprietary tuner-driver helpers.

## 1.0.4 x64 experimental build (not cleared for publication)

All MediaPortal/Gentle managed libraries and all shipped native TV-engine filters are compiled from pinned, publicly available sources. SetupTv and XMLTV form resources are generated from editable upstream resources. No inherited MediaPortal executable, filter or managed library remains.

The release uses the following five precompiled DLLs from version-pinned NuGet packages. The build verifies package signatures, records SHA-256 values, verifies staged DLLs against the extracted bytes, and includes packaged upstream notices. This is a new validation, not the earlier 1.0.1 binary identity audit.

| Component | Version | Terms |
| --- | --- | --- |
| Castle.Core.dll | 5.2.1 | Apache-2.0 |
| Castle.Windsor.dll | 6.0.0 | Apache-2.0 |
| log4net.dll | 3.6.0 | Apache-2.0 |
| System.Data.SQLite.dll | 2.0.5 | Public domain ([upstream copyright](https://system.data.sqlite.org/home/doc/trunk/www/copyright.wiki)) |
| e_sqlite3.dll (x64, SourceGear.sqlite3) | 3.55.0 | Public domain ([package licence](https://www.nuget.org/packages/SourceGear.sqlite3/3.55.0/License)) |

The four remaining non-binary inputs are editable configuration and an empty schema-61 database from the pinned MP2.5 release, hash checked by runtime.sha256. The seed has no user data. The tuning resources are built from the pinned MediaPortal TVE3 source, including the original unmodified XMLTV DTD by Ed Avis and Gottfried Szing, which is included as separate GPL-covered data. XMLTV's GPLv2 text is provided in Notices. The original data and copyright comments are retained.

MediaPortal 1 and 2 are GPLv3 projects. Gentle and DirectShowLib retain their LGPL-2.1 terms. The engine Live555 GPL/LGPL texts and Microsoft MIT DirectShow sample notice are included. The Kodi PVR upstream licence, client Live555 licence and TinyXML notice are included by PVR/prepare.py. The complete source for the statically linked native libraries and the application, together with build instructions, is available as described in SOURCE.md. The LGPL libraries may be modified and replaced or the combined work rebuilt. No additional restrictions on exercising these rights are imposed.

See [THIRD_PARTY.md](THIRD_PARTY.md) for the component audit and verification history. This is a technical redistribution review based on the pinned upstream licences and verified files, not a legal opinion or a warranty of third-party rights.

## Validation

Both Windows x64 Kodi targets are compiled and smoke-tested before publication. This tests native loading, the appropriate PVR API, the local engine, SQLite and the configuration/backend protocol. The owner confirmed 1.0.2 works on physical hardware. 1.0.3 changes housekeeping only, with unchanged locked third-party dependencies and schema. Its physical tuner and recording regression testing remains separate from automated CI. The signed package identity and both candidate builds passed in runs 49276050823 and 49276050966. The release build additionally verifies the exact package and DLL hashes recorded in dependencies.lock.json and repeats smoke tests. Physical hardware testing of 1.0.3 remains outstanding; exact upstream SQLite build reproducibility is not claimed.

The x64 candidate retains the exact signed NuGet package hash from 1.0.3 and extracts its Windows x64 SQLite member. Its separate DLL hash must be reviewed and locked before release. Actual tuner and cross-architecture upgrade tests are pending.
