# Changelog

## 0.1.0 / Debian390.157+gf117.1

- Export the tested Linux6.14 compatibility and exact-board95/103/104 thermal
  patch relative to official NVIDIA390.157, including Debian compatibility work.
- Include independent factory-fastest fan control and85/82°C guardian behavior.
- Build an offline amd64 Debian package with private64/32-bit NVIDIA libraries.
- Add explicit configuration, detected destination filesystem identifiers,
  fallback-preserving boot entry, backed-up changes and guarded removal.
- Exclude development autologin, autoresume, raw evidence and machine boot images.
- Strip debug-only sections with allocated-section comparison and audit both
  source and extracted package for private identifiers and credentials.
- Document aggregate hardware tests,11 installer/safety tests, reproduction,
  license boundaries and limitations, including no complete103°C GPU pause.
