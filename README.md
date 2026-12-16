# MediaPortal PVR Standalone Client

Watch, pause and record digital broadcast TV in Kodi on the same Windows PC as your tuner. This independent community project by JCalvi combines the PVR client and local TV engine. It is unaffiliated with Team MediaPortal and Team Kodi.

**Version 1.0.10 · Windows x64 · Kodi 21 Omega and 22 Piers**

The engine starts with Kodi. No separate service, launcher or MediaPortal installation is required for playback. Only local clients can connect. Configuration uses a private Windows named pipe; Kodi playback uses the local PVR protocol. A running engine is required for recording and guide collection.

## Getting started

1. Download the matching Kodi 21 or 22 Windows x64 ZIP from [Releases](https://github.com/JCalvi/pvr.mediaportal.standalone/releases), or install via the [JCalvi Kodi Repository](https://jcalvi.github.io/kodi-repo/). The source ZIP is for developers, not installation.
2. Stop any other TV server using the same tuner. If you are switching from MediaPortal, see [Moving from MediaPortal 2.5](GUIDE.md#moving-from-mediaportal-25) before the first start. Disable the original MediaPortal PVR client if installed; IPTV Simple can remain enabled.
3. Select **Add-ons → Install from zip file** and choose the matching release ZIP (or choose Install from repository → JCalvi Kodi Repository → PVR clients). Enable **MediaPortal PVR Standalone Client** under **My add-ons → PVR clients**.
4. Open **Settings → PVR & Live TV → General → Client specific settings → Configure standalone TV**. Scan only if you have no channels. Restart Kodi and open **TV → Channels**.

Built-in analogue TV and IPTV tuners are not supported; Kodi IPTV Simple can be used independently. You need a local Windows BDA tuner with drivers and the x64 Visual C++ 2015–2022 runtime. Version 1.0.10 uses the Windows-included .NET Framework 4.8 or 4.8.1. No separate modern .NET runtime is required. From 1.0.4 the add-on, launcher, TV engine, configuration tool and native filters all run as x64. There is no 32-bit edition. Existing profiles and schema 61 are retained.

[User guide](GUIDE.md) · [Build instructions](BUILDING.md) · [Changes](CHANGELOG.md) · [Licence](LICENSE) · [Third-party components](DISTRIBUTION.md) · [Corresponding source](SOURCE.md)

## What's new in 1.0.10

The TV engine and configuration tool retain MediaPortal TVE3 1.39.0, the x64 local named-pipe controller, SQLite schema 61 and local file playback. They now target Windows .NET Framework 4.8 instead of .NET 10. The application needs no separate runtime download, and the tested preview occupied approximately 12 MB for the installed add-on and staged engine combined, excluding profile data. Active RTSP, internet radio, obsolete service management and legacy plugin loading remain removed; digital broadcast TV/radio, DVB EPG and XMLTV remain supported. Both preview builds passed automated regression tests and the owner reported successful physical testing. The release workflow repeats the tests and rejects C# compiler warnings. Back up your profile before upgrading; actual production-profile migration and XMLTV network import are not exhaustively tested.

The optional Setup TV live preview needs compatible **64-bit DirectShow decoders** installed on Windows. [LAV Filters x64](https://github.com/Nevcairiel/LAVFilters/releases) is recommended for MPEG-2 and H.264. The bundled x64 TsReader handles the live timeshift buffer. Kodi playback does not need LAV Filters.

If you upgraded from 1.0.8 or 1.0.9, the old private .NET 10 cache is retained for rollback. Once you are satisfied with 1.0.10 and no longer need that rollback, close Kodi and Configuration, wait for MPStandalone.exe to exit, and remove only `%LOCALAPPDATA%\MPStandalone\Runtime\dotnet` if present. Do not remove the profile or system-wide runtimes used by other apps.
