# Source and third-party components

This source tree contains build scripts, modifications, application source and notices. It excludes compiled runtime inputs, personal profiles, recordings, databases and prior binary releases. The project uses [GPLv3](LICENSE). Upstream components retain their own licences.

- [MediaPortal](https://github.com/MediaPortal/MediaPortal-1) 1.32 with selected changes from 1.39. See Source/prepare_library.py, Source/backports.py and Source/prepare_service.py.
- The SQLite-capable business layer is rebuilt from [MP2 Core3 3.0.24 source](https://github.com/MediaPortal/MediaPortal-1/tree/2d5f4c979d00eb3de978ef3a6de4055420b391df) by Source/prepare_business.py. The SQLite EPG importer is retained; the MySQL connector and SQL Server EPG import branch are excluded. Build verification rejects external database-provider assembly references.
- [TVServerKodi](https://github.com/JCalvi/MPTVE3PluginKodi/tree/16068b52da0f55cafb928e024e8010eb5754db44) supplies plugin source and editable forms.
- [MediaPortal PVR client](https://github.com/kodi-pvr/pvr.mediaportal.tvserver), Live555, [Kodi headers](https://github.com/xbmc/xbmc) and [TinyXML](https://github.com/robotology-dependencies/tinyxml) are pinned in build.py. PVR/prepare.py applies the client changes and copies the client, Live555 and TinyXML licences.
- Castle Core 5.1.1 and log4net 2.0.14 notices are in [Notices](Notices). The full prebuilt input list is in [runtime.sha256](runtime.sha256).

- [Runtime source and licensing inventory](THIRD_PARTY.md) identifies versions, exact upstream binary matches, and remaining verification items.
- Tuning data is built directly from pinned upstream source instead of redistributing the original bundled ProgramData.zip. The Gentle.NET LGPL-2.1 text is now included.

## Binary distribution

This source preview does not include a public binary release. Before distributing a compiled package, verify the terms of all supplied components, including native filters and tuning data. The SQLite-only business-layer rebuild requires Windows compilation and runtime/EPG regression testing before binary distribution. Include the required attribution, matching source, build instructions and notices for the actual versions shipped. The optional KNC driver is user-supplied and excluded.
