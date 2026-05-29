# LoxBerry Plugin – myUplink Bridge

[![Validate Plugin](https://github.com/jovd83/LoxBerry-Plugin-myUplink/actions/workflows/validate.yml/badge.svg)](https://github.com/jovd83/LoxBerry-Plugin-myUplink/actions/workflows/validate.yml)
[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Couple a **myUplink-connected heat pump** (NIBE, CTC, and other myUplink brands)
to a **Loxone Miniserver**. The plugin polls the
[myUplink cloud API](https://dev.myuplink.com), publishes every device data point
to the **LoxBerry MQTT Gateway**, and writes setpoints back to the heat pump when
Loxone changes a value.

> The MQTT Gateway forwards topics to Loxone, so no additional Loxone-side software
> is required beyond Virtual Inputs / Virtual Outputs.

## Features

- OAuth2 (authorization-code) login – handled in the web UI, runs unattended thereafter.
- Automatic access-token refresh; authorize once and the bridge keeps going.
- Polls all systems and devices on your myUplink account on a configurable interval.
- Publishes each data point to `myuplink/<deviceId>/<parameterId>` (retained) plus a
  `points_json` full-snapshot topic and a `connectionState` topic.
- Optional bidirectional control: Loxone writes to `.../<parameterId>/set` and the
  bridge PATCHes the value back to myUplink (gated by an "Allow writes" switch).
- Reads MQTT broker credentials directly from the LoxBerry MQTT Gateway.

## Requirements

- LoxBerry 3.0.0 or newer
- The **MQTT Gateway** plugin installed and running
- A free developer application at <https://dev.myuplink.com> (Client ID + Secret)
- Python packages `requests` and `paho-mqtt` (installed automatically via the `apt` file)

## Installation

1. Download the latest installable ZIP from the
   [Releases](https://github.com/jovd83/LoxBerry-Plugin-myUplink/releases) page.
2. In LoxBerry: **Plugin install** → upload the ZIP.
3. Open the plugin page from the LoxBerry main menu.

## Configuration

1. At <https://dev.myuplink.com> create an application and copy its **Client ID**
   and **Client Secret**.
2. Register the **Callback URL** shown in the plugin as the application's redirect URI,
   e.g. `http://<loxberry-ip>/admin/plugins/myuplink/oauth_callback.cgi`.
3. Paste Client ID + Secret, set the poll interval and topic prefix, and **Save**.
4. Click **Connect to myUplink**, log in with your myUplink credentials, and approve
   access. You are redirected back and the page shows **Authorized**.
5. (Optional) Tick **Allow writes from Loxone** to enable control from the Miniserver.

## MQTT topics

| Topic | Direction | Meaning |
|-------|-----------|---------|
| `myuplink/<deviceId>/<parameterId>` | plugin → Loxone | Current parameter value (retained) |
| `myuplink/<deviceId>/connectionState` | plugin → Loxone | Device online / offline state |
| `myuplink/<deviceId>/points_json` | plugin → Loxone | Full JSON snapshot of all points |
| `myuplink/<deviceId>/<parameterId>/set` | Loxone → plugin | Write a new setpoint |

`<parameterId>` values come from the myUplink API (e.g. `40067` for outdoor temperature).
Inspect `points_json` after the first poll to discover what your unit exposes.

## Loxone Config setup

1. In the MQTT Gateway, subscribe to `myuplink/#` and enable forwarding to
   Virtual Inputs.
2. In Loxone Config, create **Virtual Inputs** for each parameter topic you need
   (e.g. hot-water temperature, outdoor temperature).
3. For control, create **Virtual Outputs** publishing to `.../<parameterId>/set`
   (e.g. hot-water target setpoint).

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| "Not authorized" | Save Client ID/Secret first, then click *Connect*. Check the Callback URL is registered verbatim in the myUplink portal. |
| No data arriving | Check the plugin log (LoxBerry log viewer) and that the MQTT Gateway is running. |
| Writes are ignored | The "Allow writes from Loxone" switch must be enabled in the plugin settings. |

## License

[MIT](LICENSE) © 2026 Jochim Vandorpe
