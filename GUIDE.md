# MediaPortal PVR Standalone Client user guide

## Switching from KodiTV

The new ID is `pvr.mediaportal.standalone`. The engine still runs as KodiTV.exe. The new client does not automatically use the old client's settings or KodiTV database.

1. Finish recordings, disable KodiTV and exit Kodi and Configuration. Wait for KodiTV.exe to exit. Back up your Kodi profile, %LOCALAPPDATA%\KodiTV and recordings.
2. For a clean setup, skip the copies. Otherwise, before the first start, create the destination folders and copy the files in the table. Keep your originals. Stop if the destination already contains data. Use the active Kodi user profile for portable or multi-profile installations.
3. Install and enable only the new TV client for these tuners. Check the channel group, recording folders, schedules and retention settings. Do not run both engines together.

| File | Copy from | Copy to |
| --- | --- | --- |
| settings.xml, if present | %APPDATA%\Kodi\userdata\addon_data\pvr.koditv | %APPDATA%\Kodi\userdata\addon_data\pvr.mediaportal.standalone |
| MP2TVE_3.s3db | %LOCALAPPDATA%\KodiTV | %LOCALAPPDATA%\MPStandalone |

Copy the database only after a clean shutdown. If a nonempty WAL or journal remains, use a consistent SQLite backup instead. Leave Runtime, Timeshift, Gentle.config and old logs behind. The new profile creates its own Settings.config. Configure custom timeshift paths separately.

**Recordings can still refer to the original video files.** Deleting or expiring a recording in either profile can delete the shared video. Keep backups. Kodi may assign different channel references, so check favourites and timers. For rollback, disable the new client and close Kodi completely before enabling the old one.

## Configuration

Use **Settings → PVR & Live TV → General → Client specific settings** at Standard settings level or higher. If more than one client supplies an action, select **Configure standalone TV**. After an add-on update, Configuration uses the running engine’s version until that engine exits. Stop playback before changing tuner settings. Configuration can appear behind Kodi in fullscreen mode. Press Alt+Tab to switch windows.

To configure with Kodi closed, wait for KodiTV.exe to exit and run `Configure.cmd` from the installed add-on folder. The default folder is `%APPDATA%\Kodi\addons\pvr.mediaportal.standalone`. Configuration starts a temporary engine when run this way. Some edits apply immediately. The five latest automatic snapshots are kept under Backups.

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
| `Log\KodiTV.log` and `Log\SetupTv.log` | Engine and configuration diagnostics |

Stop the TV engine before copying or restoring the profile. Back up recordings stored outside it separately. Uninstalling the add-on leaves this profile in place. From 1.0.3, Runtime normally contains readable version folders (for example `Runtime\1.0.3\Engine`). The payload SHA-256 is still checked against a marker; a different build with the same version receives a hash suffix instead of replacing the existing files. After the new engine reports ready, the launcher keeps the active and previous known-good runtimes and removes older recognised caches. From 1.0.4, once the installed x64 engine reports ready, recognised old x86 runtime caches are also removed; only an x64 runtime is eligible for retention as the previous cache. A first upgrade may therefore leave just the current runtime. Historical release ZIPs remain available for manual rollback. User-supplied vendor DLLs and all profile data are left untouched. Cleanup is deferred while an older engine or configuration tool is active and ignores unknown folders and reparse points. An active recording can finish on the old engine. To roll back, exit Kodi and Configuration, let recordings finish and reinstall the previous add-on ZIP; retaining a cache alone is not a database backup. You may remove Runtime manually only when Kodi, Configuration and the engine are stopped; the installed version is recreated on the next start. Leave the rest of the profile intact.

Graph dumps are generated only with VerboseLogging enabled. Recognised old DirectShow graph dumps are removed on normal engine startup, but other files are left alone. Existing analogue configuration files are preserved; new defaults are no longer written just for tuner discovery. KodiTV, SetupTv and Bundle logs each rotate at 2 MiB with three previous files.

To move the buffer, set `TimeshiftDirectory` in the profile’s `Settings.config` while the TV engine is stopped. Choose an empty, dedicated local folder. The TV engine manages the files in that folder.

## Moving from MediaPortal 2.5

Stop MP2 Server before starting the add-on for the first time. If no standalone database exists, the TV engine copies the local MP2 TV database from ProgramData when available. Otherwise it creates an empty database. Existing standalone profiles always take precedence. The importer expects TVE3 schema 61 and a single master server.

Keep MP2 stopped while testing the TV engine. Check your channels, schedules, recording folders and guide settings. The databases are independent, but imported recordings can still point to the original video files. **Deleting or expiring those recordings can remove the original files.** Review retention settings before enabling recordings.

To return to MP2, stop the TV engine and confirm KodiTV.exe has exited before starting MP2. Changes made in the TV engine do not sync back to MP2.

## Troubleshooting

- **Kodi refuses the ZIP** — Check the Kodi major version, Windows x64 architecture and that you downloaded the PVR add-on ZIP rather than the GitHub source archive.
- **Engine unavailable** — Stop MP2, older TV engine instances and standalone configuration sessions. Restart Kodi. Check `Log\KodiTV.log`, `Log\Bundle.log` and Kodi’s log. Allow recordings to finish before switching versions.
- **No channels** — Confirm that the channels are visible and mapped to enabled tuners. Clear any incorrect TV group filter. Close Configuration, exit Kodi, wait for KodiTV.exe to exit and start Kodi again.
- **No live picture** — Stop playback and use **Manual Control** to test a known channel. Check the tuner drivers and the x64 Visual C++ runtime.
- **Configuration stops responding** — Check `Log\SetupTv.log` for a status refresh taking longer than five seconds. It records the last polling stage.
- **More detail needed** — Set `VerboseLogging` to `true` in the profile’s `Settings.config` while stopped, then restart Kodi. Turn it off after reproducing the issue.

## Network settings

The client obtains the active port from the local TV engine at startup. TVServerKodi defaults to port 9596. TV control uses 127.0.0.1 on port 31456. The bundled plugin and RTSP streaming use IPv4 loopback only. A previously saved LAN streaming address is ignored. No inbound LAN rule is needed for local playback. Remote TV clients cannot connect to this build. Automatic discovery of network OCUR/DRI tuners is disabled. Local Windows tuners and separate Kodi IPTV clients remain available.

## Hardware and recording previews

The TV engine targets free-to-air digital TV using Windows BDA drivers. The package omits the CyberLink analogue muxer and vendor helpers for analogue encoder controls, CI/CAM and satellite equipment.

The TV engine supports scheduled recordings and timeshifting. It does not generate recording contact sheets. Kodi handles channel logos separately.

### Optional KNC ONE support

Only owners of supported KNC tuners who use vendor-specific CI or satellite controls need the helper. Close Kodi and Configuration and wait for recordings to finish and KodiTV.exe to exit. Place your own trusted, compatible 64-bit vendor file at `%LOCALAPPDATA%\MPStandalone\Drivers\x64\KNCBDACTRL.dll`. Create the folders if necessary. Start Kodi again.

The engine skips KNC detection when the helper is absent. If it cannot load the file or find a required function, it skips the vendor controls. To revert, close the engine and remove the optional file. Leave the versioned Runtime folders alone.
