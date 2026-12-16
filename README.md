# Framework 4.8 experimental preview

This branch is based on stable 1.0.9 and investigates using the Windows inbox .NET Framework 4.8 instead of the separately downloaded .NET 10 Desktop Runtime. It is not a published release. The candidate version is 1.0.10, Windows x64, Kodi 21 and 22.

The current source-prepared MediaPortal 1.39 engine, SQLite schema 61, local named-pipe controller, native filters, and feature removals remain in scope. The .NET 10 SDK remains a build-runner tool for signed NuGet verification; it is not part of the installed preview. CI must verify actual Framework CLR loading, package integrity, startup, configuration, IPC, and installed size. Physical tuner testing remains necessary. Existing private runtime caches from 1.0.9 are intentionally retained for rollback during this experiment.

Stable installation instructions and release assets remain on main.
