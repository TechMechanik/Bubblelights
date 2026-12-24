#!/bin/sh
set -eu
cd "$(dirname "$0")"
dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$dir"
cat > "$dir/io.github.bubblelights.Editor.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=Bubblelights
Comment=Choose BlueBubbles notification colors and lighting patterns
Exec=/usr/bin/python3 "$PWD/editor.py"
Icon=preferences-color
Categories=Utility;
Keywords=RGB;LED;BlueBubbles;
Terminal=false
ENTRY
