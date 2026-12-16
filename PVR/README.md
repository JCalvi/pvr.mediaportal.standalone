# MediaPortal PVR Standalone Client

Independent Windows x64 PVR add-on by JCalvi. See DISTRIBUTION.md and SOURCE.md for licence notices and corresponding source.

Stop any other TV server using the same tuner. Disable the original MediaPortal PVR client if installed. This add-on uses its own Kodi settings and `%LOCALAPPDATA%\MPStandalone` profile. Open PVR client-specific settings to configure the tuner. For existing MediaPortal 2.5 installations, see the [user guide](https://github.com/JCalvi/pvr.mediaportal.standalone/blob/main/GUIDE.md#moving-from-mediaportal-25) before first start.

Choose the ZIP matching your Kodi major version. Start Kodi normally. Keep Kodi running and Windows awake for future recordings.

The bundled TV engine supports digital broadcast tuners. Kodi IPTV Simple works independently; analogue and built-in IPTV tuner support are not included.

.NET 10 (version 1.0.9): an installed x64 .NET 10 Desktop Runtime is preferred; otherwise the native bootstrap downloads and verifies a private Microsoft runtime on first launch. No admin access is required. Launch via Kodi or Configure.cmd. If setup fails, check `%LOCALAPPDATA%\MPStandalone\Log\RuntimeBootstrap.log`.

Optional TV preview requires installed x64 DirectShow decoders (LAV Filters x64 recommended). Kodi playback is independent of DirectShow codecs.

When a compatible system-wide .NET 10 x64 Desktop Runtime is available, the launcher prefers it and removes its unused, verified private runtime copies after the TV engine and configuration tool have stopped. It never removes system-wide runtimes or profile data.
