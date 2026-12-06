#!/bin/sh
# Runs as root on the Deck (scripts/deploy.sh): replace the plugin from the uploaded zip and restart Decky.
set -eu
zip=/tmp/xreal-deck.zip
plugins=/home/deck/homebrew/plugins
if [ -d "$plugins/xreal-deck" ]; then rm -r "$plugins/xreal-deck"; fi
python3 -m zipfile -e "$zip" "$plugins/"
rm "$zip"
systemctl restart plugin_loader
