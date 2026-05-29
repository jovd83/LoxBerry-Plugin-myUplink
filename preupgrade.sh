#!/bin/bash
# preupgrade.sh – stop the running daemon before an in-place upgrade.

echo "<INFO> myUplink Bridge: stopping daemon before upgrade"
pkill -f "myuplink-daemon" 2>/dev/null || true
exit 0
