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

# All plugin files must be owned by the loxberry user so the daemon can
# read its config and write its log.
chown -R loxberry:loxberry "$LBPCONFIG" "$LBPBIN" "$LBPLOG" "$LBPDATA" 2>/dev/null || true
mkdir -p "$LBPLOG" 2>/dev/null || true

# Register myUplink with the LoxBerry MQTT Gateway so the plugin's topics
# are forwarded to the Loxone Miniserver automatically.
MQTTGW_CFG="${LBHOMEDIR}/config/system/mqttgateway.json"
if [ -f "$MQTTGW_CFG" ] && command -v python3 >/dev/null 2>&1; then
    python3 -c '
import json, os, sys
p = sys.argv[1]
try:
    with open(p) as f:
        cfg = json.load(f)
except Exception as e:
    print("<WARNING> Could not read " + p + ": " + str(e))
    sys.exit(0)
subs = cfg.setdefault("subscriptions", [])
if any(s.get("id") == "myuplink" for s in subs):
    print("<INFO> myUplink already registered with MQTT Gateway")
    sys.exit(0)
subs.append({"id": "myuplink", "toMS": []})
tmp = p + ".tmp"
with open(tmp, "w") as f:
    json.dump(cfg, f, indent=4)
os.replace(tmp, p)
print("<OK> Registered myUplink with MQTT Gateway")
' "$MQTTGW_CFG"
else
    echo "<WARNING> MQTT Gateway config not found or python3 unavailable – skipping subscription registration"
fi

echo "<OK> myUplink Bridge: postinstall finished"
exit 0
