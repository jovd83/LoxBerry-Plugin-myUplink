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

# Make daemon and CGIs executable.
chmod 755 "$LBPBIN/myuplink-daemon" 2>/dev/null || true
chmod 755 "$LBPHTMLAUTH/index.cgi" "$LBPHTMLAUTH/oauth_callback.cgi" 2>/dev/null || true

mkdir -p "$LBPLOG" 2>/dev/null || true

echo "<OK> myUplink Bridge: postinstall finished"
exit 0
