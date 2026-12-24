#!/bin/bash
# Build from the reviewed release tree. Never copy a working directory or user profile.
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
revision=$(git rev-parse --verify HEAD)
# Pin the release build timestamp so documentation-only merges do not change the archive.
export SOURCE_DATE_EPOCH=1798089052
out=${1:-dist}
mkdir -p "$out"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
root=$stage/root
app=$root/usr/share/bubblelights
doc=$root/usr/share/doc/bubblelights
install -d "$root"/{DEBIAN,usr/bin,usr/lib/systemd/user,usr/lib/udev/rules.d,usr/share/applications} "$app" "$doc/examples"
cat > "$root/DEBIAN/control" <<'CONTROL'
Package: bubblelights
Version: 1.0.1-1
Section: utils
Priority: optional
Architecture: all
Maintainer: Bubblelights Maintainers <bubblelights@example.invalid>
Depends: python3 (>= 3.11), python3-gi, python3-dbus, python3-lmdb, gir1.2-gtk-4.0 (>= 4.12), gir1.2-adw-1 (>= 1.5), gir1.2-glib-2.0 (>= 2.80), liquidctl (>= 1.16.0), systemd, udev, dbus-user-session
Description: Desktop RGB lighting for BlueBubbles notifications
 Choose colors and patterns for contacts and group chats with a GNOME
 editor. The user service controls Gigabyte RGB Fusion 5702 LEDs.
CONTROL
for file in bubblelights.py editor.py settings.py picker.py directory_reader.py; do
    git show "$revision:$file" > "$app/$file"
done
# Use the distribution's Python LMDB binding instead of a per-user uv cache.
python3 - "$app/picker.py" <<'PY'
import sys
from pathlib import Path
path = Path(sys.argv[1])
source = path.read_text().replace('import shutil\n', '')
start = source.index('    uv = shutil.which')
end = source.index('stdout=subprocess.PIPE', start)
path.write_text(source[:start] + '''    helper = Path(__file__).resolve().with_name("directory_reader.py")
    result = subprocess.run(["/usr/bin/python3", "-I", "-B", str(helper)],
                            ''' + source[end:])
PY
git show "$revision:70-bubblelights.rules" > "$root/usr/lib/udev/rules.d/70-bubblelights.rules"
git show "$revision:LICENSE" > "$doc/copyright"
git show "$revision:example.toml" > "$doc/examples/example.toml"
git show "$revision:bubblelights.service" |
    sed -e '/^Environment=PATH=/d' -e 's|^ExecStart=.*|ExecStart=/usr/bin/bubblelights listen|' \
        -e '/^\[Unit\]/a ConditionPathExists=%h/.config/bubblelights/config.toml' \
    > "$root/usr/lib/systemd/user/bubblelights.service"
for program in bubblelights editor; do
    name=bubblelights
    if [[ $program == editor ]]; then name=bubblelights-editor; fi
    printf '#!/bin/sh\nexec /usr/bin/python3 -B /usr/share/bubblelights/%s.py "$@"\n' "$program" > "$root/usr/bin/$name"
    chmod 0755 "$root/usr/bin/$name"
done
cat > "$root/usr/share/applications/io.github.bubblelights.Editor.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Bubblelights
Comment=Choose colors and patterns for BlueBubbles notifications
Exec=/usr/bin/bubblelights-editor
Icon=preferences-color
Categories=Utility;
Keywords=RGB;LED;BlueBubbles;
Terminal=false
DESKTOP
cat > "$doc/README.Debian" <<'GUIDE'
Open Bubblelights from GNOME or run bubblelights-editor. Save a rule first.
Run these commands in your graphical session, as your regular user.

    bubblelights check
    systemctl --user daemon-reload
    systemctl --user enable --now bubblelights.service

The listener uses desktop notifications and the optional picker reads
the BlueBubbles Flatpak cache. No server credentials are required.
For USB ID 048d:5702, reboot if the active session lacks device access.

Per-user launchers and services from source installs take priority over
system files. Before switching, disable the old user service and move
its local unit link and launcher aside. Preserve your settings in
~/.config/bubblelights/config.toml. Restart the editor after switching.

Before uninstalling, run systemctl --user disable --now bubblelights.service.
GUIDE
(cd "$root"; find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum > DEBIAN/md5sums)
dpkg-deb --root-owner-group -Zxz --build "$root" "$out/bubblelights_1.0.1-1_all.deb"
