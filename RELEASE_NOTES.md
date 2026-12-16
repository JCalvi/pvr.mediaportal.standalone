Windows x64 for Kodi 21 Omega and Kodi 22 Piers.

- Retarget the MediaPortal TVE3 1.39.0 engine to Windows .NET Framework 4.8/4.8.1. No separate .NET 10 runtime or first-start download is needed.
- Retain SQLite schema 61, named-pipe control, native filters, digital TV/radio and XMLTV support, existing settings and recordings.
- Remove the mismatched ZIP helper assembly dependency; keep package integrity and extraction path checks. C# compiler warnings are treated as errors.
- The tested preview occupied approximately 12 MB installed (add-on and staged engine, excluding profile data). The owner reported successful physical testing; both Kodi preview targets passed CI.
- Prior private .NET 10 caches are kept for rollback. See GUIDE.md for optional cleanup after testing.

The release workflow requires both Kodi targets to compile and pass automated tests before publication. Comprehensive production-profile migration and XMLTV network import testing remain separate.
