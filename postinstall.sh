#!/bin/bash
# postinstall.sh – run by the LoxBerry plugin installer after files are copied.

set -e

echo "<INFO> myUplink Bridge: running postinstall"

# Seed the runtime config from the shipped default the first time only.
# On upgrade this is skipped so the user's credentials are preserved.
if [ ! -f "$LBPCONFIG/myuplink.json" ]; then
    if [ -f "$LBPCONFIG/default.json" ]; then
        cp "$LBPCONFIG/default.json" "$LBPCONFIG/myuplink.json"
        echo "<OK> Created default config: $LBPCONFIG/myuplink.json"
    fi
fi

# Tokens file holds OAuth secrets at runtime – never shipped, never world-readable.
if [ ! -f "$LBPCONFIG/tokens.json" ]; then
    echo '{}' > "$LBPCONFIG/tokens.json"
fi
chmod 600 "$LBPCONFIG/myuplink.json" "$LBPCONFIG/tokens.json" 2>/dev/null || true

# Executable bits for daemon and CGIs.
chmod 755 "$LBPBIN/myuplink.py" 2>/dev/null || true
chmod 755 "$LBPHTMLAUTH/index.cgi" "$LBPHTMLAUTH/oauth_callback.cgi" 2>/dev/null || true
chmod 755 "$LBHOMEDIR/system/daemons/plugins/myuplink" 2>/dev/null || true

# Ensure log and data dirs exist before chown so the daemon can write them.
mkdir -p "$LBPLOG"  2>/dev/null || true
mkdir -p "$LBPDATA" 2>/dev/null || true

# All plugin files must be owned by the loxberry user so the daemon can
# read its config and write its log.
chown -R loxberry:loxberry "$LBPCONFIG" "$LBPBIN" "$LBPLOG" "$LBPDATA" 2>/dev/null || true

# Register myUplink with the LoxBerry MQTT Gateway and subscribe to the
# plugin's topic prefix so messages appear in the incoming overview and are
# forwarded to the Loxone Miniserver automatically.
MQTTGW_CFG="${LBHOMEDIR}/config/system/mqttgateway.json"
PLUGIN_CFG="${LBPCONFIG}/myuplink.json"
if [ -f "$MQTTGW_CFG" ] && command -v python3 >/dev/null 2>&1; then
    python3 -c '
import json, os, sys
gw_path     = sys.argv[1]
plugin_path = sys.argv[2]

# Derive the MQTT topic prefix from the plugin config (default: myuplink).
prefix = "myuplink"
try:
    with open(plugin_path) as f:
        prefix = json.load(f).get("Main", {}).get("topicprefix", "myuplink") or "myuplink"
except Exception:
    pass
topic_filter = prefix + "/#"

try:
    with open(gw_path) as f:
        cfg = json.load(f)
except Exception as e:
    print("<WARNING> Could not read " + gw_path + ": " + str(e))
    sys.exit(0)

subs = cfg.setdefault("subscriptions", [])
# Each entry: id = MQTT topic filter shown in Gateway Subscriptions text area,
# toMS = [] means forward to all Miniservers (pipe-syntax for specific ones).
existing = next((s for s in subs if s.get("id") == topic_filter), None)
if existing is None:
    # Remove any legacy entry with just "myuplink" as id (wrong format from old installs).
    cfg["subscriptions"] = [s for s in subs if s.get("id") != "myuplink"]
    cfg["subscriptions"].append({"id": topic_filter, "toMS": []})
    print("<OK> Registered myUplink with MQTT Gateway (topic: " + topic_filter + ")")
else:
    print("<INFO> MQTT Gateway already has topic filter " + topic_filter)
    sys.exit(0)

tmp = gw_path + ".tmp"
with open(tmp, "w") as f:
    json.dump(cfg, f, indent=4)
os.replace(tmp, gw_path)
' "$MQTTGW_CFG" "$PLUGIN_CFG"
else
    echo "<WARNING> MQTT Gateway config not found or python3 unavailable – skipping subscription registration"
fi

echo "<OK> myUplink Bridge: postinstall finished"
exit 0
