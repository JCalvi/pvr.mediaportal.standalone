# MediaPortal PVR Standalone Client

Independent Windows x64 PVR add-on by JCalvi. See DISTRIBUTION.md and SOURCE.md for licence notices and corresponding source.

Stop any other TV server using the same tuner. Disable the original MediaPortal PVR client if installed. This add-on uses its own Kodi settings and `%LOCALAPPDATA%\MPStandalone` profile. Open PVR client-specific settings to configure the tuner. For existing MediaPortal 2.5 installations, see the [user guide](https://github.com/JCalvi/pvr.mediaportal.standalone/blob/main/GUIDE.md#moving-from-mediaportal-25) before first start.

Choose the ZIP matching your Kodi major version. Start Kodi normally. Keep Kodi running and Windows awake for future recordings.

The bundled TV engine supports digital broadcast tuners. Kodi IPTV Simple works independently; analogue and built-in IPTV tuner support are not included.

Version 1.0.10 uses Windows .NET Framework 4.8/4.8.1. No separate .NET 10 download or administrator access is required. Launch via Kodi or Configure.cmd. If setup fails, check `%LOCALAPPDATA%\MPStandalone\Log\MPStandalone.Bundle.log`.

Optional TV preview requires installed x64 DirectShow decoders (LAV Filters x64 recommended). Kodi playback is independent of DirectShow codecs.

Old private .NET 10 caches from previous releases are retained for rollback. See GUIDE.md in the source repository for safe optional cleanup after testing.
