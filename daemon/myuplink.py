#!/usr/bin/env python3
"""
myUplink Bridge daemon for LoxBerry.

Polls the myUplink cloud API for the user's heat-pump systems and publishes
every device data point to the LoxBerry MQTT Gateway (which forwards to the
Loxone Miniserver). Commands written by Loxone to the
  <prefix>/<deviceId>/<parameterId>/set
topics are translated into PATCH calls back to the myUplink API.

OAuth2 flow (authorization-code grant) is handled in the web UI; this daemon
only refreshes the stored access token using the saved refresh token.

API surface (myUplink API v2):
  POST  https://api.myuplink.com/oauth/token  (grant_type=refresh_token)
  GET   https://api.myuplink.com/v2/systems/me
  GET   https://api.myuplink.com/v2/devices/{deviceId}/points
  PATCH https://api.myuplink.com/v2/devices/{deviceId}/points
  Scopes: READSYSTEM  WRITESYSTEM  offline_access
"""

import json
import os
import pwd
import re
import signal
import sys
import time

import requests

try:
    import paho.mqtt.client as mqtt
except ImportError:
    sys.stderr.write("FATAL: python3-paho-mqtt is not installed\n")
    sys.exit(1)

API_BASE  = "https://api.myuplink.com"
TOKEN_URL = API_BASE + "/oauth/token"

# ---------------------------------------------------------------------------
# LoxBerry path environment variables — injected by the daemon wrapper script.
# Variable names match what the wrapper exports (LBPCONFIGDIR, LBPLOGDIR, …).
# ---------------------------------------------------------------------------
LBHOMEDIR    = os.environ.get("LBHOMEDIR",   "/opt/loxberry")
LBPCONFIGDIR = os.environ.get("LBPCONFIGDIR",
               os.path.join(LBHOMEDIR, "config/plugins/myuplink"))
LBPLOGDIR    = os.environ.get("LBPLOGDIR",
               os.path.join(LBHOMEDIR, "log/plugins/myuplink"))
LBPDATADIR   = os.environ.get("LBPDATADIR",
               os.path.join(LBHOMEDIR, "data/plugins/myuplink"))

CONFIG_FILE = os.path.join(LBPCONFIGDIR, "myuplink.json")
TOKENS_FILE = os.path.join(LBPCONFIGDIR, "tokens.json")
LOG_FILE    = os.path.join(LBPLOGDIR,    "myuplink.log")
CACHE_FILE  = os.path.join(LBPDATADIR,   "points_cache.json")

_running = True
_device_errors = {}  # device_id -> consecutive error count for log dampening


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
def log(level, msg):
    line = "%s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), level, msg)
    try:
        os.makedirs(LBPLOGDIR, exist_ok=True)
        with open(LOG_FILE, "a") as fh:
            fh.write(line)
    except OSError:
        pass
    sys.stdout.write(line)
    sys.stdout.flush()


# ---------------------------------------------------------------------------
# Config / tokens helpers
# ---------------------------------------------------------------------------
def load_json(path, default):
    try:
        with open(path) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def save_tokens(tokens):
    tmp = TOKENS_FILE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(tokens, fh)
    os.replace(tmp, TOKENS_FILE)
    try:
        os.chmod(TOKENS_FILE, 0o600)
    except OSError:
        pass
    # When the daemon runs as root (e.g. Docker sandbox via docker exec), the file
    # becomes root:root 600 and the CGI (Apache/loxberry user) can no longer read it,
    # causing "Not authorized" after the first token refresh (~1 hour). Chown to
    # loxberry if that user exists; silently skip if already the right owner or if
    # chown is not permitted (production wrapper runs as loxberry — no issue there).
    try:
        loxberry_uid = pwd.getpwnam("loxberry").pw_uid
        loxberry_gid = pwd.getpwnam("loxberry").pw_gid
        if os.stat(TOKENS_FILE).st_uid != loxberry_uid:
            os.chown(TOKENS_FILE, loxberry_uid, loxberry_gid)
    except (KeyError, OSError):
        pass


# ---------------------------------------------------------------------------
# MQTT broker resolution — prefer LoxBerry MQTT Gateway creds so the user
# never has to retype them; fall back to explicit plugin config overrides.
# ---------------------------------------------------------------------------
def resolve_mqtt(cfg):
    m = cfg.get("Mqtt", {})
    if not m.get("usegatewaycreds", True):
        return (
            m.get("brokerhost") or "localhost",
            int(m.get("brokerport") or 1883),
            m.get("brokeruser") or None,
            m.get("brokerpass") or None,
        )

    candidates = [
        os.path.join(LBHOMEDIR, "config/system/mqtt/mqtt.json"),
        os.path.join(LBHOMEDIR, "config/plugins/mqttgateway/mqtt.json"),
        os.path.join(LBHOMEDIR, "config/system/general.json"),
    ]
    for path in candidates:
        data = load_json(path, None)
        if not data:
            continue
        node = data.get("Mqtt", data) if isinstance(data, dict) else {}
        host = (
            node.get("brokerhost")
            or node.get("Brokeraddress")
            or node.get("Brokerhost")
        )
        if not host:
            continue
        port = node.get("brokerport") or node.get("Brokerport") or 1883
        if ":" in str(host):
            host, _, p = str(host).partition(":")
            port = p or port
        user = node.get("brokeruser") or node.get("Brokeruser") or None
        pw   = node.get("brokerpass") or node.get("Brokerpass") or None
        log("<INFO>", "MQTT Gateway broker %s:%s from %s" % (host, port, path))
        return host, int(port), user or None, pw or None

    log("<WARNING>", "MQTT Gateway creds not found, defaulting to localhost:1883")
    return "localhost", 1883, None, None


# ---------------------------------------------------------------------------
# OAuth token handling
# ---------------------------------------------------------------------------
def ensure_access_token(cfg, tokens):
    """Return a valid access token, refreshing if needed. None if not authorized."""
    now = int(time.time())
    if tokens.get("access_token") and now < tokens.get("expires_at", 0) - 60:
        return tokens["access_token"]

    refresh = tokens.get("refresh_token")
    if not refresh:
        log("<ERROR>", "No refresh token – authorize the plugin in the web UI first")
        return None

    # myUplink requires client credentials as HTTP Basic Auth (client_secret_basic).
    # Sending them in the POST body returns 400 invalid_client.
    # api.myuplink.com is also behind Cloudflare — realistic UA avoids error 1010.
    import base64 as _b64

    main = cfg.get("Main", {})
    client_id     = main.get("clientid",     "")
    client_secret = main.get("clientsecret", "")
    basic = _b64.b64encode(("%s:%s" % (client_id, client_secret)).encode()).decode()

    try:
        resp = requests.post(
            TOKEN_URL,
            data={"grant_type": "refresh_token", "refresh_token": refresh},
            headers={
                "Authorization": "Basic " + basic,
                "User-Agent":    "Mozilla/5.0 (compatible; LoxBerry-myUplink/1.0; +https://loxberry.de)",
                "Accept":        "application/json",
            },
            timeout=30,
        )
    except requests.RequestException as exc:
        log("<ERROR>", "Token refresh request failed: %s" % exc)
        return None

    if resp.status_code != 200:
        log("<ERROR>", "Token refresh rejected (%s): %s" % (resp.status_code, resp.text[:200]))
        return None

    data = resp.json()
    tokens["access_token"] = data["access_token"]
    if data.get("refresh_token"):
        tokens["refresh_token"] = data["refresh_token"]
    tokens["expires_at"] = int(time.time()) + int(data.get("expires_in", 3600))
    save_tokens(tokens)
    log("<OK>", "Access token refreshed")
    return tokens["access_token"]


_API_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LoxBerry-myUplink/1.0; +https://loxberry.de)",
    "Accept":     "application/json",
}


def api_get(token, path):
    headers = dict(_API_HEADERS)
    headers["Authorization"] = "Bearer " + token
    resp = requests.get(API_BASE + path, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()


def api_patch_points(token, device_id, payload):
    headers = dict(_API_HEADERS)
    headers["Authorization"] = "Bearer " + token
    headers["Content-Type"]  = "application/json"
    return requests.patch(
        API_BASE + "/v2/devices/%s/points" % device_id,
        headers=headers,
        data=json.dumps(payload),
        timeout=30,
    )


# ---------------------------------------------------------------------------
# MQTT publishing
# ---------------------------------------------------------------------------
TOPIC_SAFE = re.compile(r"[^A-Za-z0-9_\-]")


def safe(token_str):
    return TOPIC_SAFE.sub("_", str(token_str))


def update_points_cache(devices_data):
    """Write discovered parameters to data dir so the UI can render checkboxes."""
    try:
        os.makedirs(LBPDATADIR, exist_ok=True)
        payload = {
            "devices":  devices_data,
            "updated":  time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        tmp = CACHE_FILE + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(payload, fh, indent=2)
        os.replace(tmp, CACHE_FILE)
        os.chmod(CACHE_FILE, 0o644)
    except OSError as exc:
        log("<WARNING>", "Could not write points cache: %s" % exc)


def publish_points(client, prefix, device_id, points, excluded):
    """Publish device points to MQTT, skipping any in the excluded set.

    excluded: set of "deviceId/parameterId" strings; empty = publish all.
    """
    base     = "%s/%s" % (prefix, safe(device_id))
    snapshot = {}
    for p in points:
        pid = p.get("parameterId")
        if pid is None:
            continue
        key = "%s/%s" % (device_id, str(pid))
        if key in excluded:
            continue
        value = p.get("value")
        if value is None:
            value = p.get("strVal")
        topic = "%s/%s" % (base, safe(pid))
        client.publish(topic, str(value), retain=True)
        snapshot[str(pid)] = {
            "name":     p.get("parameterName"),
            "value":    value,
            "unit":     p.get("parameterUnit"),
            "writable": p.get("writable"),
        }
    client.publish(base + "/points_json", json.dumps(snapshot), retain=True)


# ---------------------------------------------------------------------------
# Command handler: Loxone → myUplink
# ---------------------------------------------------------------------------
def make_on_message(state):
    def on_message(client, userdata, message):
        cfg = state["cfg"]
        if not cfg.get("Main", {}).get("writeenabled", False):
            log("<WARNING>", "Write disabled – ignoring command on %s" % message.topic)
            return
        # topic format: <prefix>/<deviceId>/<parameterId>/set
        parts = message.topic.split("/")
        if len(parts) < 4 or parts[-1] != "set":
            return
        device_id    = parts[-3]
        parameter_id = parts[-2]
        payload      = message.payload.decode("utf-8", "ignore").strip()

        token = ensure_access_token(cfg, state["tokens"])
        if not token:
            return

        try:
            value = float(payload)
            if value.is_integer():
                value = int(value)
        except ValueError:
            value = payload

        log("<INFO>", "Writing %s=%s to device %s" % (parameter_id, value, device_id))
        try:
            resp = api_patch_points(token, device_id, {parameter_id: value})
        except requests.RequestException as exc:
            log("<ERROR>", "Write request failed: %s" % exc)
            return
        if resp.status_code not in (200, 202):
            log("<ERROR>", "Write rejected (%s): %s" % (resp.status_code, resp.text[:200]))
            return
        log("<OK>", "Write accepted for %s/%s" % (device_id, parameter_id))
    return on_message


# ---------------------------------------------------------------------------
# Main poll cycle
# ---------------------------------------------------------------------------
def poll_once(client, cfg, tokens):
    token = ensure_access_token(cfg, tokens)
    if not token:
        return
    main   = cfg.get("Main", {})
    prefix = main.get("topicprefix", "myuplink")
    excluded = set(main.get("excludedparams") or [])

    try:
        systems = api_get(token, "/v2/systems/me")
    except requests.RequestException as exc:
        log("<ERROR>", "Failed to fetch systems: %s" % exc)
        return

    cache_devices = []
    for system in systems.get("systems", []):
        system_name = system.get("name", "")
        for device in system.get("devices", []):
            device_id   = device.get("id")
            device_name = device.get("product", {}).get("name", "") or device_id
            if not device_id:
                continue
            base = "%s/%s" % (prefix, safe(device_id))
            client.publish(base + "/connectionState",
                           str(device.get("connectionState", "")), retain=True)
            try:
                points = api_get(token, "/v2/devices/%s/points" % device_id)
            except requests.RequestException as exc:
                _device_errors[device_id] = _device_errors.get(device_id, 0) + 1
                n = _device_errors[device_id]
                if n == 1 or n % 10 == 0:
                    log("<ERROR>", "Failed to fetch points for %s: %s (failure #%d)" % (device_id, exc, n))
                continue
            _device_errors.pop(device_id, None)

            cache_devices.append({
                "id":     device_id,
                "name":   device_name,
                "system": system_name,
                "params": [
                    {
                        "id":       str(p["parameterId"]),
                        "name":     p.get("parameterName", ""),
                        "unit":     p.get("parameterUnit", ""),
                        "writable": bool(p.get("writable")),
                    }
                    for p in points
                    if p.get("parameterId") is not None
                ],
            })
            publish_points(client, prefix, device_id, points, excluded)

    update_points_cache(cache_devices)
    log("<INFO>", "Poll cycle complete")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def handle_signal(signum, frame):
    global _running
    log("<INFO>", "Signal %s received – shutting down" % signum)
    _running = False


def main():
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT,  handle_signal)

    cfg    = load_json(CONFIG_FILE, {})
    tokens = load_json(TOKENS_FILE, {})
    if not cfg:
        log("<ERROR>", "Config %s missing – configure the plugin first" % CONFIG_FILE)
        sys.exit(1)

    prefix        = cfg.get("Main", {}).get("topicprefix",   "myuplink")
    poll_interval = int(cfg.get("Main", {}).get("pollinterval", 60))
    host, port, user, pw = resolve_mqtt(cfg)

    state = {"cfg": cfg, "tokens": tokens}

    # Build MQTT client (compatible with paho-mqtt 1.x and 2.x).
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1,
                             client_id="loxberry-myuplink")
    except (AttributeError, TypeError):
        client = mqtt.Client(client_id="loxberry-myuplink")

    if user:
        client.username_pw_set(user, pw)
    client.on_message = make_on_message(state)

    def on_connect(c, userdata, flags, rc, *args):
        if rc == 0:
            sub = "%s/+/+/set" % prefix
            c.subscribe(sub)
            log("<OK>", "Connected to MQTT %s:%s – subscribed %s" % (host, port, sub))
        else:
            log("<ERROR>", "MQTT connect failed rc=%s" % rc)

    client.on_connect = on_connect
    client.reconnect_delay_set(min_delay=1, max_delay=60)

    while _running:
        try:
            client.connect(host, port, keepalive=60)
            break
        except OSError as exc:
            log("<ERROR>", "MQTT connect error: %s – retrying in 10 s" % exc)
            time.sleep(10)

    client.loop_start()
    log("<INFO>", "myUplink Bridge started (poll every %s s)" % poll_interval)

    next_poll = 0
    while _running:
        now = time.time()
        if now >= next_poll:
            # Reload config each cycle so UI changes take effect without restart.
            state["cfg"]    = load_json(CONFIG_FILE, cfg)
            state["tokens"] = load_json(TOKENS_FILE, tokens)
            poll_interval   = int(state["cfg"].get("Main", {}).get("pollinterval", 60))
            poll_once(client, state["cfg"], state["tokens"])
            next_poll = now + poll_interval
        time.sleep(1)

    client.loop_stop()
    client.disconnect()
    log("<INFO>", "myUplink Bridge stopped")


if __name__ == "__main__":
    main()
