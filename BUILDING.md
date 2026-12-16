# Building the standalone client

Use a fresh checkout per target. Install Visual Studio 2022 with Desktop development with C++, the .NET Framework 4.8 targeting pack and SDK tools including ResGen, Windows x64 Python 3.12, Git, CMake and the exact .NET SDK 10.0.405 and x64 Windows Desktop Runtime. Use a disposable Windows build account. Packaging stages a runtime in the current account's local application data.

Supply the two original non-binary MediaPortal 2.5 Server inputs locally. The source installer is historical; no executable or DLL from it is included in the runtime. The argument must point to the directory containing Plugins/SlimTv.Service3. See [runtime.sha256](runtime.sha256) for the two exact non-binary inputs. The three precompiled DLLs are downloaded separately from signed, version-pinned NuGet packages by Source/verify_dependencies.py. Package and DLL hashes plus upstream notices are included in the output. The tuning archive is generated directly from the pinned TVE3 source; ProgramData.zip is not required. SetupTv and XMLTV form resources are generated with ResGen from the pinned editable source projects. The original MPStandalone.Setup.exe and XmlTvImport.dll are no longer build inputs. These inputs are not hosted here. An updated, customised or previously run installation may fail hash checks. Never substitute a personal database or bypass the checks.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install dnfile==0.18.0 dncil==1.0.2
.\.venv\Scripts\python.exe build.py 21 "D:\BuildInputs\MP2-Server"
```

Use 22 in a separate checkout for Piers. The build fetches pinned upstream sources, builds the Win32 filters via Source/build_filters.py, compiles the engine and native client and checks the package. Find the ZIP and SHA-256 file under dist. The expected PVR APIs are 8.3.0 for Omega and 9.2.0 for Piers.

The Windows integration smoke test requires a disposable GitHub-hosted runner and an empty engine profile. Test tuning, channel changes, pausing, playback after configuration and a short recording on physical hardware before relying on timers.

## Public input recovery

`python Source/recover_inputs.py D:\\BuildInputs\\MP2-Server D:\\BuildInputs\\ExtractWork` attempts to recover the identical inputs from the official MP2.5 .NET Framework release, using WiX bundle extraction and lessmsi without installing the product. Every selected file must match the pinned SHA-256 before use. The [public input recovery workflow](https://github.com/JCalvi/pvr.mediaportal.standalone/actions/runs/49240876657) verified every required input from the official MP2.5 release. Both the complete release archive and selected input files are now SHA-256 pinned. This establishes provenance and reproducible inputs, not redistribution clearance. Use a disposable build machine.

## .NET 10 build

The release pins .NET SDK 10.0.405 in global.json. Generated SDK projects target net10.0-windows, win-x64, framework-dependent apphosts. The old Visual Studio toolchain still builds native filters and the Kodi C++ client. The modern SDK compiles editable form resources. `modern-audit/` records restored package locks; `modern-files.json` records the explicit package manifest. The two managed NuGet package members target netstandard2.0 and their exact hashes are locked. The package includes restored NuGet licence/notice metadata and the dependency lock files. The native bootstrap is built with CMake and the static MSVC runtime; runtime provisioning uses Windows PowerShell 5.1. No unsafe BinaryFormatter compatibility package is permitted.
