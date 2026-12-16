# Changelog

## 1.0.10 — Windows Framework 4.8

- Rebuild the current TVE3 1.39.0 engine against the Windows-included Framework 4.8; remove private modern-runtime provisioning from the installed add-on.
- Retain x64 native filters, SQLite schema 61, local named-pipe control and existing feature removals.
- Use ZipArchive streams rather than the incompatible ZIP helper assembly; enforce warning-free C# builds.
- Verify actual Framework CLR loading, configuration, IPC and absence of private runtime provisioning. Measure installed footprint.
- Preserve existing private modern-runtime caches for rollback; document optional cleanup.

## 1.0.9 — Private runtime hotfix

- Download matching .NET Core and Windows Desktop x64 archives separately, verify both SHA-512 checksums and combine them into the private runtime.
- Prefer system-wide .NET 10 and remove unused verified private runtime copies when safe; preserve active engine/configuration sessions.
- Exercise real private runtime provisioning, engine startup and cleanup in CI even when a system runtime is installed.
- Install the pinned .NET 10 SDK in the auxiliary dependency and public-input workflows.

## 1.0.8 — .NET 10 / TVE3 1.39.0

- Upgrade the controller, setup UI and XMLTV source to MediaPortal TVE3 1.39.0. Display product version 1.39.0-1.0.8; Kodi add-on version remains 1.0.8.
- Rebuild managed assemblies for .NET 10 Windows Desktop x64, using signed, version-pinned SQLite, log4net and Microsoft compatibility packages.
- Start through a native x64 bootstrap; prefer a system Desktop Runtime, otherwise download a SHA-512-verified private runtime without elevation. Reuse the private runtime and check for updates weekly.
- Remove active RTSP/Live555 transport, internet radio/web streams, analogue/HD-PVR, built-in DVB-IP and DRI network tuner implementations, obsolete service installation and recording thumbnail generation. Restrict plugin loading to TVServerKodi and XMLTV.
- Keep named-pipe control, direct file timeshifting and recordings, digital tuner and conditional-access support, DVB EPG, XMLTV and required satellite dish settings.
- Keep SQLite schema 61 and add the DVB-C symbol-rate multiplier column when absent; preserve profile and upgrade backups.
- Use automatic DirectShow decoder and renderer selection for optional Setup TV preview. Install x64 LAV Filters if compatible system decoders are absent.
- Guard TechnoTrend optional native driver access and repeated disposal; remove temporary migration diagnostics.
- Both Kodi 21 and 22 automated candidate builds passed with zero warnings/errors, including native bootstrap selection, clean database creation, backup, local IPC and runtime upgrade/rollback checks. Physical tuner, actual production-profile migration, network XMLTV and private-runtime download tests remain outstanding.

## 1.0.7 — Local controller IPC

- Replace .NET Remoting TCP channels and callback listeners with a versioned, current-user/session named pipe.
- Generate strongly typed client and server operations from the pinned TV controller interface; retain ref/out arguments and polymorphic tuner/channel data.
- Deliver conditional-access menu notifications as bounded value snapshots over the same pipe; no remote object activation or BinaryFormatter.
- Call the controller directly within the engine and bundled plugins.
- Preserve the Kodi PVR and RTSP loopback protocols, database schema, settings and update backups.
- Test controller serialization, callback delivery, actual engine IPC and the absence of legacy TCP control listeners before publication.

## 1.0.6 — Digital broadcast and runtime integrity

- Remove built-in IPTV and analogue/capture tuner discovery and their native/configuration files; retain digital BDA, satellite and configuration previews.
- Register the fixed local integration provider without Castle; remove Castle Core, Windsor and castle.config. Retain log4net and its configuration for the remaining legacy logging paths.
- Brand host, launcher, configuration executables and their managed logs as MPStandalone.
- Verify immutable staged engine content against its matching installed package; atomically replace a damaged inactive cache without touching profile data.
- Create integrity-checked database backups before initialization of a changed package; retain five update snapshots independently of configuration backups.
- Redirect retained native filter log paths into the private profile.
- Both Kodi candidate builds passed automated tests; physical tuner regression testing remains pending.

## 1.0.5 — Compact runtime

- Keep the tuning archive, empty database seed and default settings in the installed package only; do not extract a duplicate into the runtime cache.
- Restore missing tuning resources individually, preserve custom files, and retire the extraction marker.
- Verify the exact installed package hash when initializing the profile; preserve the existing database and MediaPortal import behavior.
- Test clean initialization, resource recovery, custom tuning preservation and runtime cache housekeeping.

## 1.0.4 — Native x64 engine

- Compile the host, setup, bundle, rebuilt managed libraries, and all native DirectShow filters for x64.
- Use the x64 native SQLite member from the same signed SHA-256-pinned package.
- Preserve schema 61 and all user data; verify architecture, engine startup and backend protocol in CI. Both x64 preview builds passed CI, and the owner confirmed Kodi 21 works on physical hardware.

- Remove recognised obsolete x86 runtime caches only after successful x64 startup; preserve previous x64 caches and all user data. Lock the exact x64 SQLite DLL hash and retire historical release workflows.
- Use Node.js 24 artifact actions in release CI.

## 1.0.3 — Runtime housekeeping

- Use readable runtime version folders with retained SHA-256 identity and collision-safe suffixes for different same-version builds.
- Keep the active engine and previous known-good cache; prune recognised obsolete runtimes only after a successful start of the installed engine. Never prune on staging or reuse of an older active engine.
- Save DirectShow graph dumps only in verbose mode; clear recognised old graph dumps when normal startup succeeds.
- Avoid creating analogue configuration files during discovery; preserve existing analogue settings and actual graph/configuration writes.
- Rotate Bundle.log using the same 2 MiB / three-backup policy as engine and setup logs.
- Extend Windows integration tests to cover runtime cache cleanup, active-engine reuse, repeated starts, unknown folders, and verbose diagnostics. No dependency or database-schema changes.

## 1.0.2 — Dependency refresh

- Update Castle Core to 5.2.1 and log4net to 3.6.0; retain current Castle Windsor 6.0.0.
- Update System.Data.SQLite to 2.0.5 with x86 SourceGear.sqlite3 3.55.0; remove SQLite.Interop.dll.
- Acquire signed, version-pinned NuGet packages directly, verify staged bytes, lock package and DLL hashes to the validated candidate, and include upstream notices.
- Rebuild both Kodi versions and require Windows smoke tests before publication. Physical tuner regression testing remains required.

## 1.0.1 — Source and dependency cleanup

- SQLite-only business layer; remove MySQL and unused DRI networking, legacy ZIP and DXErr9 libraries, and WebEPG engine.
- Generate tuning data and WinForms resources directly from editable pinned source.
- Build required x86 filters from pinned MediaPortal source with the Windows SDK. Omit the unreferenced TsMuxer filter.
- Rebuild the remaining 13 MediaPortal and Gentle libraries from pinned source; the five retained third-party DLLs exactly match official NuGet packages.
- Publish licence notices and exact corresponding-source directions.
- Recover remaining original inputs from the SHA-256-pinned official MP2.5 release without installing it.

## 1.0.0 — Preview

- Introduce a standalone PVR add-on and engine profile for Windows.
- Compile the TVServerKodi forms from the pinned source project.
- Include licensing notices for Castle Core and Apache log4net.
- Provide local tuner support, channel group selection, guide collection, timeshifting and recording.
