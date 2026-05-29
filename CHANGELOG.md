# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html)

## [Unreleased]

## [1.0.0] - 2026-05-29

### Added
- Initial release of the myUplink Bridge LoxBerry plugin.
- OAuth2 authorization-code login and automatic token refresh via the
  myUplink cloud API (`/oauth/authorize`, `/oauth/token`).
- Python bridge daemon polling all systems/devices and publishing each data
  point to the LoxBerry MQTT Gateway:
  `myuplink/<deviceId>/<parameterId>` (retained),
  `myuplink/<deviceId>/connectionState`,
  `myuplink/<deviceId>/points_json` (full snapshot).
- Bidirectional control: Loxone writes on `.../<parameterId>/set` are
  PATCHed back to the myUplink API, gated by an "Allow writes" setting.
- Automatic MQTT broker credential discovery from the MQTT Gateway plugin.
- Perl web UI for credentials, poll interval, topic prefix, MQTT broker
  override, and OAuth connect / re-authorize.
- Install, pre-upgrade, and uninstall lifecycle hooks.
- Language files for English and German.
- GitHub Actions validation workflow (`validate.yml`).
- PowerShell release-build script (`scripts/build_release.ps1`).

[Unreleased]: https://github.com/jovd83/LoxBerry-Plugin-myUplink/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/jovd83/LoxBerry-Plugin-myUplink/releases/tag/v1.0.0
