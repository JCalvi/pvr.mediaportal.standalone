# MediaPortal PVR Standalone Client

Watch, pause and record digital broadcast TV in Kodi on the same Windows PC as your tuner. This independent community project by JCalvi combines the PVR client and local TV engine. It is unaffiliated with Team MediaPortal and Team Kodi.

**Version 1.0.9 · Windows x64 · Kodi 21 Omega and 22 Piers**

The engine starts with Kodi. No separate service, launcher or MediaPortal installation is required for playback. Only local clients can connect. Configuration uses a private Windows named pipe; Kodi playback uses the local PVR protocol. A running engine is required for recording and guide collection.

## Getting started

1. Download the matching Kodi 21 or 22 Windows x64 ZIP from [Releases](https://github.com/JCalvi/pvr.mediaportal.standalone/releases), or install via the [JCalvi Kodi Repository](https://jcalvi.github.io/kodi-repo/). The source ZIP is for developers, not installation.
2. Stop any other TV server using the same tuner. If you are switching from MediaPortal, see [Moving from MediaPortal 2.5](GUIDE.md#moving-from-mediaportal-25) before the first start. Disable the original MediaPortal PVR client if installed; IPTV Simple can remain enabled.
3. Select **Add-ons → Install from zip file** and choose the matching release ZIP (or choose Install from repository → JCalvi Kodi Repository → PVR clients). Enable **MediaPortal PVR Standalone Client** under **My add-ons → PVR clients**.
4. Open **Settings → PVR & Live TV → General → Client specific settings → Configure standalone TV**. Scan only if you have no channels. Restart Kodi and open **TV → Channels**.

Built-in analogue TV and IPTV tuners are not supported; Kodi IPTV Simple can be used independently. You need a local Windows BDA tuner with drivers and the x64 Visual C++ 2015–2022 runtime. Version 1.0.9 uses .NET 10 Windows Desktop, automatically provisioned if needed. From 1.0.4 the add-on, launcher, TV engine, configuration tool and native filters all run as x64. There is no 32-bit edition. Existing profiles and schema 61 are retained.

[User guide](GUIDE.md) · [Build instructions](BUILDING.md) · [Changes](CHANGELOG.md) · [Licence](LICENSE) · [Third-party components](DISTRIBUTION.md) · [Corresponding source](SOURCE.md)

## What's new in 1.0.9

The TV engine and configuration tool now use MediaPortal TVE3 1.39.0 with a .NET 10 x64 host, SQLite and local file playback. Active RTSP, internet radio, obsolete service management and legacy plugin loading have been removed; digital broadcast TV/radio, DVB EPG and XMLTV remain supported. Both Kodi builds passed automated tests (including clean database initialization, backup and upgrade simulation). Physical tuner regression, private runtime download on a clean PC and XMLTV network import testing remain outstanding. Back up your profile before upgrading. The native bootstrap prefers an installed .NET 10 Desktop Runtime (x64). If none is available, it downloads the official matching Microsoft x64 .NET Core and Windows Desktop Runtime archives, verifies both published SHA-512 checksums, and installs it privately under `%LOCALAPPDATA%\MPStandalone\Runtime\dotnet`. The first launch may take longer; subsequent launches reuse the runtime. Private runtime updates are checked weekly when the system runtime is unavailable. No administrator access or system-wide .NET installation is required. Start through Kodi or Configure.cmd rather than directly opening the internal staged engine executables.

The optional Setup TV live preview needs compatible **64-bit DirectShow decoders** installed on Windows. [LAV Filters x64](https://github.com/Nevcairiel/LAVFilters/releases) is recommended for MPEG-2 and H.264. The bundled x64 TsReader handles the live timeshift buffer. Kodi playback does not need LAV Filters.

When a compatible system-wide .NET 10 x64 Desktop Runtime is available, the launcher prefers it and removes its unused, verified private runtime copies after the TV engine and configuration tool have stopped. It never removes system-wide runtimes or profile data.
