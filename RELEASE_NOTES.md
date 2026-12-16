Windows x64 for Kodi 21 Omega and Kodi 22 Piers.

Hotfix for 1.0.8 startup on PCs without an installed .NET 10 Desktop Runtime.

- Download and verify both matching Microsoft .NET Core and Windows Desktop x64 archives before combining them into the private runtime.
- Prefer an installed system runtime; remove unused verified private copies when no standalone engine or configuration process is active.
- Preserve existing profile, channels, schedules, recordings and update backups.
- Add forced private-runtime provisioning and cleanup smoke tests.

The release workflow requires both Kodi targets to build and pass automated tests before publication. Physical tuner and production-profile regression testing remains ongoing. See README.md and GUIDE.md.