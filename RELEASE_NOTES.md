Windows x64 for Kodi 21 Omega and Kodi 22 Piers.

- MediaPortal TVE3 1.39.0 / standalone 1.0.8, rebuilt for .NET 10.
- Native bootstrap prefers an installed x64 Desktop Runtime or provisions a verified private runtime automatically.
- Local file timeshifting and recording, SQLite, digital broadcast TV/radio, DVB EPG and XMLTV. Legacy RTSP, web radio, unnecessary service components and unsupported plugins removed.
- Optional Setup TV preview uses installed x64 DirectShow decoders (LAV Filters recommended).
- Existing profile and schema 61 retained with update backups. Back up your profile before upgrading.

Both candidate builds passed automated compilation and smoke tests. Physical tuner regression, production-profile migration, XMLTV network import and first-time private runtime provisioning have not been comprehensively tested. See README.md, GUIDE.md and SOURCE.md.