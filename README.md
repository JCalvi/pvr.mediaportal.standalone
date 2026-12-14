# MediaPortal PVR Standalone Client

Watch, pause and record digital TV in Kodi on the same Windows PC as your tuner. This independent community project by JCalvi combines the PVR client and local TV engine. It is unaffiliated with Team MediaPortal and Team Kodi.

**Source preview · Windows x64 · Kodi 21 Omega and 22 Piers**

The engine starts with Kodi. No separate service, launcher or MediaPortal installation is required for playback. Only local clients can connect. A running engine is required for recording and guide collection.

## Getting started

1. [Build the add-on](BUILDING.md) for your Kodi version. The source download cannot be installed directly in Kodi. The build requires separately supplied MediaPortal components.
2. [Migrate your profile](GUIDE.md) if you previously used KodiTV. Stop other TV servers using the same tuner and disable the original MediaPortal PVR Client and KodiTV. You can leave IPTV Simple enabled.
3. Select **Add-ons → Install from zip file** and choose the matching ZIP from `dist`. Enable **MediaPortal PVR Standalone Client** under **My add-ons → PVR clients**.
4. Open **Settings → PVR & Live TV → General → Client specific settings → Configure standalone TV**. Scan only if you have no channels. Restart Kodi and open **TV → Channels**.

You need a local Windows BDA tuner with drivers, .NET Framework 4.8, and the x86 and x64 Visual C++ 2015–2022 runtimes. The native add-on is x64 and the local TV engine runs as a separate x86 process.

[User guide](GUIDE.md) · [Build instructions](BUILDING.md) · [Changes](CHANGELOG.md) · [Licence](LICENSE) · [Third-party components](DISTRIBUTION.md)
