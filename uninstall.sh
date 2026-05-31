#!/bin/bash
# uninstall.sh – run by the LoxBerry plugin installer when the plugin is removed.

echo "<INFO> myUplink Bridge: running uninstall"

# Stop the daemon via wrapper (uses PID file for clean shutdown).
WRAPPER="${LBHOMEDIR:-/opt/loxberry}/system/daemons/plugins/myuplink"
if [ -x "$WRAPPER" ]; then
    "$WRAPPER" stop 2>/dev/null || true
else
    pkill -f "myuplink.py" 2>/dev/null || true
fi

echo "<OK> myUplink Bridge: uninstall finished"
exit 0
