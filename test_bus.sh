#!/bin/bash
# Always isolate synthetic notifications from the desktop.
if [[ ${1:-} != --isolated ]]; then exec dbus-run-session -- bash "$0" --isolated; fi
set -eu
temp=$(mktemp -d)
export PATH="$temp:$PATH" OUTPUT="$temp/colors"
printf '%s\n' '#!/bin/bash' 'echo "${!#}" >> "$OUTPUT"' > "$temp/liquidctl"
chmod +x "$temp/liquidctl"
./bubblelights.py --config example.toml listen > "$temp/status" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true; rm -rf "$temp"' EXIT
for i in {1..50}; do
    grep -q Listening "$temp/status" && break
    sleep .1
done
grep -q Listening "$temp/status"
/usr/bin/python3 - <<'PY'
import dbus
bus = dbus.SessionBus()
for app, title in [('Other', 'Alex Example'), ('bluebubbles', 'Unknown'),
                   ('bluebubbles', 'Book Club: Jo')]:
    bus.call_async('org.freedesktop.Notifications', '/org/freedesktop/Notifications',
                   'org.freedesktop.Notifications', 'Notify', 'susssasa{sv}i',
                   (app, 0, '', title, 'Alex Example', [], {}, -1), None, None)
bus.flush()
PY
for i in {1..60}; do
    if grep -qs 00FF00 "$OUTPUT"; then break; fi
    sleep .1
done
diff -u <(printf '%s\n' 00FFFF 8000FF 00FFFF 8000FF 00FF00) "$OUTPUT"
