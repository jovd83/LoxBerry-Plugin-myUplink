#!/bin/bash
# preupgrade.sh – stop the running daemon before an in-place upgrade.

echo "<INFO> myUplink Bridge: stopping daemon before upgrade"
WRAPPER="${LBHOMEDIR:-/opt/loxberry}/system/daemons/plugins/myuplink"
if [ -x "$WRAPPER" ]; then
    "$WRAPPER" stop 2>/dev/null || true
else
    pkill -f "myuplink.py" 2>/dev/null || true
fi
exit 0
