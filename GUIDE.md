# MediaPortal PVR Standalone Client user guide

## Getting started

Install the Windows x64 add-on matching your Kodi major version, either from the JCalvi Kodi Repository or from the release ZIP. Stop any other TV server using the same tuner. For a new installation, open Configuration and scan for channels. If you already use MediaPortal 2.5, see [Moving from MediaPortal 2.5](#moving-from-mediaportal-25) before starting the add-on for the first time.

## Runtime and upgrade

Version 1.0.9 prefers an installed x64 .NET 10 Desktop Runtime and automatically downloads verified matching Core and Desktop archives if needed. The first start needs internet access if no compatible runtime exists. Private copies are stored under `Runtime\dotnet` in the profile and checked for updates weekly. No administrator access is required. Launch via Kodi or `Configure.cmd`. Back up the profile with Kodi and the engine stopped before upgrading from 1.0.7; the engine also creates update snapshots. Actual migration of existing production profiles has not yet been comprehensively tested.

Optional live TV preview in Configuration requires compatible x64 DirectShow decoders. Install [LAV Filters x64](https://github.com/Nevcairiel/LAVFilters/releases) if video is missing. Kodi playback does not require these codecs.

## Configuration

Use **Settings → PVR & Live TV → General → Client specific settings** at Standard settings level or higher. If more than one client supplies an action, select **Configure standalone TV**. After an add-on update, Configuration uses the running engine’s version until that engine exits. Stop playback before changing tuner settings. Configuration can appear behind Kodi in fullscreen mode. Press Alt+Tab to switch windows.

To configure with Kodi closed, wait for MPStandalone.exe to exit and run `Configure.cmd` from the installed add-on folder. The default folder is `%APPDATA%\Kodi\addons\pvr.mediaportal.standalone`. Configuration starts a temporary engine when run this way. Some edits apply immediately. The five latest configuration snapshots and five latest update snapshots are kept under Backups.

## Choose a channel group

Open **Settings → PVR & Live TV → General → Client specific settings** and select **Standalone TV – Choose TV group** or **Standalone TV – Choose radio group**. Select a group such as **Favourites** to import its channels. **All channels (no filter)** clears the filter. Back cancels. The TV engine requests a channel refresh after a change. Restart Kodi if the previous list remains visible.

The picker shares the existing add-on setting. Existing filters survive updates. For multiple groups, use the text field in **Configure** and separate names with semicolons, then restart Kodi.

## Programme guide

For broadcast listings, open **DVB EPG → TV Epg grabber** and select the channels you want. If you only enable grabbing while idle, give the TV engine time to collect listings with a tuner free. Closing the TV engine stops guide collection.

For an external XMLTV feed, enable **XmlTv** under **Plugins**, close Configuration and reopen it. Set the guide folder and match tuner channels to guide IDs under **Plugins → XmlTv → Mappings**.

## Recordings

Set recording folders and retention rules under **Recording**. Check free space before scheduling a programme. A normal stop allows an active recording to finish. A timer that starts later needs the TV engine running at that time.

Leave Kodi running for future timers. The TV engine cannot wake the PC or start automatically after a reboot. Try a short recording across Kodi shutdown before relying on unattended timers.

## Files and backups

Open `%LOCALAPPDATA%\MPStandalone` in File Explorer under the same Windows account you use for Kodi.

| Location | Contents |
| --- | --- |
| `MP2TVE_3.s3db` | Channels, groups, schedules and recording details |
| `Backups\` | Automatic database snapshots, excluding video files |
| `Recordings\` | Default recording location |
| `Timeshift\` | Temporary live TV buffer |
| `Settings.config` | Timeshift path and logging options |
| `Log\MPStandalone.log` and `Log\MPStandalone.Setup.log` | Engine and configuration diagnostics |
| `Log\RuntimeBootstrap.log` | Runtime detection and provisioning diagnostics |

Stop the TV engine before copying or restoring the profile. Back up recordings stored outside it separately. Uninstalling the add-on leaves this profile in place. Runtime contains versioned copies of the x64 engine (for example `Runtime\1.0.9\Engine`). The launcher verifies the staged engine against the installed package and repairs missing or changed files only when the affected engine and configuration are inactive. It retains the active runtime and, when available, one previous known-good x64 cache. It removes recognised obsolete caches only after successful startup, and defers cleanup while another engine or configuration session is active. Unknown folders, reparse points, user-supplied drivers and profile data are left untouched. Runtime can be recreated from the installed add-on; it is not a substitute for a database backup. Only remove it manually when Kodi, Configuration and the TV engine are fully stopped.

The installed add-on package retains the original tuning definitions, XMLTV DTD, default settings and empty database template. They are not duplicated in the runtime cache. The engine creates its private database only if none exists (or imports an eligible MediaPortal database), and restores missing tuning files at startup without overwriting customised ones. Use Kodi or Configure.cmd to start the engine from the installed package.

Native TsWriter, TsReader and streaming diagnostics use the profile's Log folder. Graph dumps are generated only with VerboseLogging enabled. Recognised old DirectShow graph dumps are removed on normal engine startup, but other files are left alone. Existing analogue configuration files are preserved; new defaults are no longer written just for tuner discovery. KodiTV, SetupTv and Bundle logs each rotate at 2 MiB with three previous files.

To move the buffer, set `TimeshiftDirectory` in the profile’s `Settings.config` while the TV engine is stopped. Choose an empty, dedicated local folder. The TV engine manages the files in that folder.

## Moving from MediaPortal 2.5

Stop MP2 Server before starting the add-on for the first time. If no standalone database exists, the TV engine copies the local MP2 TV database from ProgramData when available. Otherwise it creates an empty database. Existing standalone profiles always take precedence. The importer expects TVE3 schema 61 and a single master server.

Keep MP2 stopped while testing the TV engine. Check your channels, schedules, recording folders and guide settings. The databases are independent, but imported recordings can still point to the original video files. **Deleting or expiring those recordings can remove the original files.** Review retention settings before enabling recordings.

To return to MP2, stop the TV engine and confirm MPStandalone.exe has exited before starting MP2. Changes made in the TV engine do not sync back to MP2.

## Troubleshooting

- **Kodi refuses the ZIP** — Check the Kodi major version, Windows x64 architecture and that you downloaded the PVR add-on ZIP rather than the GitHub source archive.
- **Engine unavailable** — Stop any other TV server and close standalone configuration sessions. Restart Kodi. Check `Log\MPStandalone.log`, `Log\MPStandalone.Bundle.log` and Kodi’s log. Allow active recordings to finish before stopping the engine.
- **No channels** — Confirm that the channels are visible and mapped to enabled tuners. Clear any incorrect TV group filter. Close Configuration, exit Kodi, wait for MPStandalone.exe to exit and start Kodi again.
- **No live picture** — Stop playback and use **Manual Control** to test a known channel. Check the tuner drivers and the x64 Visual C++ runtime.
- **Configuration stops responding** — Check `Log\MPStandalone.Setup.log` for a status refresh taking longer than five seconds. It records the last polling stage.
- **More detail needed** — Set `VerboseLogging` to `true` in the profile’s `Settings.config` while stopped, then restart Kodi. Turn it off after reproducing the issue.

## Network settings

The client obtains the active port from the local TV engine at startup. TVServerKodi defaults to port 9596. The configuration utility uses a versioned Windows named pipe restricted to the current Windows user and session. It does not open a TCP listener. Internal engine calls use the controller directly. The bundled plugin and RTSP streaming use IPv4 loopback only. A previously saved LAN streaming address is ignored. No inbound LAN rule is needed for local playback. Remote TV clients cannot connect to this build. Automatic discovery of network OCUR/DRI tuners is disabled. Local Windows tuners and separate Kodi IPTV clients remain available.

## Hardware and recording previews

The TV engine targets free-to-air digital TV using Windows BDA drivers. Analogue and built-in IPTV tuner discovery are disabled; the corresponding native filters are not shipped. Use Kodi IPTV Simple for IPTV. Existing MediaPortal data is retained. Optional vendor-specific CI/CAM and satellite helpers are not bundled.

The TV engine supports scheduled recordings and timeshifting. It does not generate recording contact sheets. Kodi handles channel logos separately.

### Optional KNC ONE support

Only owners of supported KNC tuners who use vendor-specific CI or satellite controls need the helper. Close Kodi and Configuration and wait for recordings to finish and MPStandalone.exe to exit. Place your own trusted, compatible 64-bit vendor file at `%LOCALAPPDATA%\MPStandalone\Drivers\x64\KNCBDACTRL.dll`. Create the folders if necessary. Start Kodi again.

The engine skips KNC detection when the helper is absent. If it cannot load the file or find a required function, it skips the vendor controls. To revert, close the engine and remove the optional file. Leave the versioned Runtime folders alone.

## .NET 10 preview prerequisite

The framework-dependent preview requires the current Microsoft .NET 10 Desktop Runtime for Windows x64. The native filters, named pipe, database and settings retain their current formats. Do not install this preview on a working profile without a backup. Legacy resource conversion, vendor-specific tuner shutdown and hardware testing must be verified before public release.

When a compatible system-wide .NET 10 x64 Desktop Runtime is available, the launcher prefers it and removes its unused, verified private runtime copies after the TV engine and configuration tool have stopped. It never removes system-wide runtimes or profile data.
