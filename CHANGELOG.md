# Changelog

## 1.0.2 — Dependency refresh

- Update Castle Core to 5.2.1 and log4net to 3.6.0; retain current Castle Windsor 6.0.0.
- Migrate System.Data.SQLite to 2.0.5 with x86 SourceGear.sqlite3 3.55.0; remove SQLite.Interop.dll.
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

- Introduce a separate PVR add-on and engine profile for Windows. Existing KodiTV installations remain separate.
- Compile the TVServerKodi forms from the pinned source project.
- Include licensing notices for Castle Core and Apache log4net.
- Retain local tuner support, channel group selection, guide collection, timeshifting and recording from KodiTV 2.0.7.
