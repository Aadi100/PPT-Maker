#!/usr/bin/env bash
# Installs the bundled Urdu fonts and the font-name mapping used when the server makes PDFs.
# Run once as the user that runs the app (no sudo needed), or as root to install for everyone.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$(id -u)" = "0" ]; then
  FONT_DIR=/usr/local/share/fonts/radixyn; CONF_DIR=/etc/fonts/conf.d
else
  FONT_DIR="$HOME/.local/share/fonts/radixyn"; CONF_DIR="$HOME/.config/fontconfig/conf.d"
fi
mkdir -p "$FONT_DIR" "$CONF_DIR"
cp "$HERE"/app/assets/fonts/*.ttf "$FONT_DIR"/
cp "$HERE"/deploy/60-radixyn-slides.conf "$CONF_DIR"/
fc-cache -f >/dev/null
echo "Fonts installed. Check: fc-match 'Urdu Typesetting' -> $(fc-match 'Urdu Typesetting')"
