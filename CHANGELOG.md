# Changelog

## 1.0.8 — .NET 10 port (experimental branch)

- Delete discontinued analogue/HD-PVR, DRI and DVB-IP implementations and their project entries from the prepared source tree, without modifying the pinned upstream checkout.
- Remove their tuner configuration and channel-editing forms, controls, resources and packaged DVB-IP tuning lists. Keep existing imported database rows and digital/radio-webstream editors.
- Reject discontinued tuner classes, references and form resources in compiled assemblies during validation.

- Exclude unused analogue/HD-PVR and built-in DVB-IP graph implementations and corresponding configuration pages; preserve imported channel data and digital tuner settings.
- Remove XMLTV's optional PowerScheduler integration while preserving its own scheduling and import/download functions.
- Remove unused service checks, service-controller and performance-counter package references and obsolete declarative CAS attributes. Restrict compatibility package references by project.
- Replace WMI disk-size and default-gateway queries with .NET APIs. Retain WMI device arrival/removal monitoring pending a tested native replacement.
- Update the named-pipe serializer constructor for modern .NET.

- Target .NET 10 Windows Desktop with native x64 apphosts and a framework-dependent deployment.
- Rebuild managed libraries through generated SDK projects; compile editable WinForms resources with the modern SDK.
- Remove the unused SCM/service installation shell and ASP.NET-only Gentle features; use cooperative heartbeat cancellation and named-pipe deadlines.
- Use signed .NET Standard SQLite and log4net package members and collect modern package dependency locks.
- Preserve native DirectShow filters, named-pipe protocol, settings, schema and rollback behavior. No public release until compilation, runtime, UI and tuner regression tests pass.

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
