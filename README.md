# MediaPortal PVR Standalone Client

Watch, pause and record digital broadcast TV in Kodi on the same Windows PC as your tuner. This independent community project by JCalvi combines the PVR client and local TV engine. It is unaffiliated with Team MediaPortal and Team Kodi.

**Windows x64 · Kodi 21 Omega and 22 Piers**

The engine starts with Kodi. No separate service, launcher or MediaPortal installation is required for playback. Only local clients can connect. Configuration uses a private Windows named pipe; Kodi playback uses the local PVR protocol. A running engine is required for recording and guide collection.

## Getting started

1. Download the matching Kodi 21 or 22 Windows x64 ZIP from [Releases](https://github.com/JCalvi/pvr.mediaportal.standalone/releases), or install via the [JCalvi Kodi Repository](https://jcalvi.github.io/kodi-repo/). The source ZIP is for developers, not installation.
2. Stop any other TV server using the same tuner. If you are switching from MediaPortal, see [Moving from MediaPortal 2.5](GUIDE.md#moving-from-mediaportal-25) before the first start. Disable the original MediaPortal PVR client if installed; IPTV Simple can remain enabled.
3. Select **Add-ons → Install from zip file** and choose the matching release ZIP (or choose Install from repository → JCalvi Kodi Repository → PVR clients). Enable **MediaPortal PVR Standalone Client** under **My add-ons → PVR clients**.
4. Open **Settings → PVR & Live TV → General → Client specific settings → Configure standalone TV**. Scan only if you have no channels. Restart Kodi and open **TV → Channels**.

Built-in analogue TV and IPTV tuners are not supported; Kodi IPTV Simple can be used independently. You need a local Windows BDA tuner with drivers, .NET Framework 4.8, and the x64 Visual C++ 2015–2022 runtime. From 1.0.4 the add-on, launcher, TV engine, configuration tool and native filters all run as x64. There is no 32-bit edition. Existing profiles and schema 61 are retained.

[User guide](GUIDE.md) · [Build instructions](BUILDING.md) · [Changes](CHANGELOG.md) · [Licence](LICENSE) · [Third-party components](DISTRIBUTION.md) · [Corresponding source](SOURCE.md)

## .NET 10 preview

The `net10-preview` branch targets the x64 .NET 10 Windows Desktop runtime rather than .NET Framework. This is an experimental port, not a public release. Existing Kodi repository installations remain on 1.0.7 until the migration is validated. Install the Microsoft .NET 10 Desktop Runtime (x64) to test a successful preview package.
