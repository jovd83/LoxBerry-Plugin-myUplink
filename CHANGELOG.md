# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html)

## [Unreleased]

### Added

### Changed

### Fixed

### Removed

## [1.1.1] - 2026-05-31

### Added
- **Screenshots** — README now includes all 8 labelled screenshots covering the full
  setup journey (credentials, OAuth consent, authorization, parameter filter, MQTT output).
- **Compatible devices section** — README lists all NIBE Group brands (NIBE, CTC, Novelan,
  Alpha Innotec, Perfica) with representative model families.

### Fixed
- **Token ownership after daemon-as-root write** — `save_tokens()` now calls `os.chown()`
  to restore `loxberry:loxberry` ownership whenever the file's UID doesn't already match.
  Without this, a daemon started as root (e.g. via `docker exec`) would write
  `tokens.json` as `root:root 600` after the first access-token refresh (~1 h), making
  it unreadable by the CGI (Apache/loxberry) and causing "Not authorized" in the UI.
- **OAuth CSRF protection** — `index.cgi` now generates a per-render random state nonce
  and writes it to `oauth_state.tmp`; `oauth_callback.cgi` validates and consumes it.
  Previously the state was the constant string `"loxberry"`.
- **Daemon not stopped on upgrade/uninstall** — `preupgrade.sh` and `uninstall.sh` were
  calling `pkill -f "myuplink-daemon"` which matched nothing (the process is `python3
  myuplink.py`). Both scripts now delegate to the daemon wrapper's `stop` command, which
  uses the PID file for a clean, reliable shutdown.
- **Non-atomic token write** — `oauth_callback.cgi` now writes `tokens.json.tmp` then
  atomically replaces `tokens.json`, consistent with the daemon's own token-save logic.
- **Poll interval not validated** — values below 10 s are now clamped to 60 s.
- **MQTT topic prefix not sanitized** — wildcard/separator characters (`#`, `+`, `/`,
  space) are stripped from the prefix on save to prevent malformed MQTT topics.
- **Cache file permissions** — `points_cache.json` is now `chmod 0o644` after write so
  the CGI (running as `loxberry`) can always read it regardless of the daemon's UID.
- **API error log spam** — repeated per-device poll failures are now dampened: the first
  failure is always logged; subsequent identical failures are logged every 10th occurrence.

### Removed
- `scripts/build_release.ps1` — deleted; it produced ZIPs with Windows backslash paths
  that broke the LoxBerry Linux installer and was missing `system/` from its ship list.
  Use `scripts/build_release.py` exclusively.

## [1.1.0] - 2026-05-29

### Added
- **Parameter filter UI** — new "Parameter filter" tab on the settings page shows
  all discovered device parameters as labelled checkboxes grouped by device.
  Writable parameters are tagged with a green **W** badge. "Select all / Select none"
  buttons per device make bulk editing easy.
- Daemon writes `points_cache.json` to the plugin data directory after each
  successful poll so the UI always shows live parameter names and units.
- `excludedparams` config key (array of `"deviceId/parameterId"` strings) lets
  users suppress individual parameters from being published to MQTT without
  restarting the daemon — config is re-read every poll cycle.

### Changed
- Settings page reorganised into tabs (Settings / Parameter filter) for clarity.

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

[Unreleased]: https://github.com/jovd83/LoxBerry-Plugin-myUplink/compare/v1.1.1...HEAD
[1.1.1]: https://github.com/jovd83/LoxBerry-Plugin-myUplink/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/jovd83/LoxBerry-Plugin-myUplink/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/jovd83/LoxBerry-Plugin-myUplink/releases/tag/v1.0.0
