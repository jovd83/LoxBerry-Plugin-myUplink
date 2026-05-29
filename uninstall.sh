#!/bin/bash
# uninstall.sh – run by the LoxBerry plugin installer when the plugin is removed.

echo "<INFO> myUplink Bridge: running uninstall"

# Stop the daemon (belt-and-braces; LoxBerry's supervisor also stops it).
pkill -f "myuplink-daemon" 2>/dev/null || true

echo "<OK> myUplink Bridge: uninstall finished"
exit 0
