# Distribution and third-party components

This independent project is released under [GPLv3](LICENSE). Upstream components retain their original terms. The binary package includes the corresponding source directions in [SOURCE.md](SOURCE.md), build instructions, attribution and licence texts. It does not include any proprietary tuner-driver helpers.

## Release 1.0.1

All MediaPortal/Gentle managed libraries and all shipped native TV-engine filters are compiled from pinned, publicly available sources. SetupTv and XMLTV form resources are generated from editable upstream resources. No inherited MediaPortal executable, filter or managed library remains.

The only five precompiled DLLs are the following exact official NuGet binaries, verified byte-for-byte in [dependency verification run 49243173191](https://github.com/JCalvi/pvr.mediaportal.standalone/actions/runs/49243173191):

| Component | Version | Terms |
| --- | --- | --- |
| Castle.Core.dll | 5.1.1 | Apache-2.0 |
| Castle.Windsor.dll | 6.0.0 | Apache-2.0 |
| log4net.dll | 2.0.14 | Apache-2.0 |
| System.Data.SQLite.dll and x86/SQLite.Interop.dll | 1.0.108.0 | Public domain (core and interop; no EF/LINQ components) |

The four remaining non-binary inputs are editable configuration and an empty schema-61 database from the pinned MP2.5 release, hash checked by runtime.sha256. The seed has no user data. The tuning resources are built from the pinned MediaPortal TVE3 source, including the original unmodified XMLTV DTD by Ed Avis and Gottfried Szing, which is included as separate GPL-covered data. XMLTV's GPLv2 text is provided in Notices. The original data and copyright comments are retained.

MediaPortal 1 and 2 are GPLv3 projects. Gentle and DirectShowLib retain their LGPL-2.1 terms. The engine Live555 GPL/LGPL texts and Microsoft MIT DirectShow sample notice are included. The Kodi PVR upstream licence, client Live555 licence and TinyXML notice are included by PVR/prepare.py. The complete source for the statically linked native libraries and the application, together with build instructions, is available as described in SOURCE.md. The LGPL libraries may be modified and replaced or the combined work rebuilt. No additional restrictions on exercising these rights are imposed.

See [THIRD_PARTY.md](THIRD_PARTY.md) for the component audit and verification history. This is a technical redistribution review based on the pinned upstream licences and verified files, not a legal opinion or a warranty of third-party rights.

## Validation

Both Windows x64 Kodi targets are compiled and smoke-tested before publication. This tests native loading, the appropriate PVR API, the local engine, SQLite and the configuration/backend protocol. Real tuner and recording regression testing on the rebuilt 1.0.1 release remains separate from automated CI.
