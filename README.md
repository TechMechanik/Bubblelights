# Bubblelights

Give each BlueBubbles conversation a desktop lighting pattern. A Linux user service watches BlueBubbles notification titles on the session bus and drives all lighting channels of a Gigabyte RGB Fusion 2.0 5702 controller (048d:5702) through liquidctl.

## Desktop editor

Run `./install-editor.sh` from this checkout and open **Bubblelights** from the GNOME app menu. Alternatively run `./editor.py`. The editor uses GTK 4.12+ and libadwaita 1.5+ through PyGObject (Ubuntu packages gir1.2-gtk-4.0 and gir1.2-adw-1). Keep the checkout in place. After upgrading from the CLI-only version, restart the listener once with `systemctl --user restart bubblelights.service`.

Choose **Add person** or **Add group**, search the local BlueBubbles directory and select a name. **Choose…** changes an existing rule. Selecting a configured name opens its rule. Manual entry is available for missing names. Click a color swatch to edit it. Choose a pattern and adjust the timings. **Preview** plays the draft on screen. **Test on LEDs** runs it on the controller and ends at the selected return color, even if unsaved. **Stop** ends playback early. The listener waits for hardware tests to finish.

**Save** writes all conversations together. **Revert** reloads the last saved version. Saving rewrites the TOML and drops comments. Removing every rule disables matching. The editor and listener run independently.

## Manual configuration

Edit `~/.config/bubblelights/config.toml`. Changes take effect on the next notification. Start with [example.toml](example.toml). Keep real names in the private config, outside Git.

```toml
base = "#00FF00"

[[rule]]
person = "Alex Example"
pattern = "flash"
colors = ["#FF1493"]
repeat = 3
step_ms = 350
hold_ms = 5000

[[rule]]
group = "Book Club"
pattern = "cycle"
colors = ["#00FFFF", "#8000FF"]
repeat = 2
step_ms = 600
hold_ms = 1000
```

Use one unique person or group name per rule, matching the desktop notification title. Matching ignores case and surrounding spaces. Exact matches win. A group also matches `Book Club: Jo`. A person rule only matches a direct title. A group sender's first name cannot reliably identify a person.

| Pattern | Behavior |
| --- | --- |
| flash | Alternate colors with dark intervals, then hold the last color |
| cycle | Step through the palette without dark intervals, then hold the last color |
| solid | Hold one color for hold_ms |

Colors use six RGB hex digits. Supply 1–16 colors. Repeat the palette 1–20 times (default 3). Each step lasts 200–5000 ms (default 350) plus controller overhead. The final hold adds 0–60000 ms (default 1500, positive for solid). Every effect returns to the configured base. Solid ignores repeat and step_ms. One matching effect can wait behind the current one. Further matches during that burst are dropped.

## Install on a GNOME desktop

Use Python 3.11+ with dbus-python, PyGObject and GLibUnix, systemd user services, and liquidctl. On Ubuntu install python3-dbus and python3-gi. Either install liquidctl on PATH or use uv and prime its offline cache as below. The service expects this checkout at `~/Projects/bubblelights`. Adjust ExecStart for another path.

```sh
cd ~/Projects/bubblelights
uvx --from liquidctl==1.16.0 liquidctl list
install -d -m 700 ~/.config/bubblelights
# First setup only. Preserve an existing config.
test -e ~/.config/bubblelights/config.toml || install -m 600 example.toml ~/.config/bubblelights/config.toml
```

If the controller is root-only, review and install the included udev rule. This gives the active local session read/write access to this device model on the next boot. No root service is needed.

```sh
sudo install -o root -g root -m 0644 70-bubblelights.rules /etc/udev/rules.d/70-bubblelights.rules
```

Edit the private config, then run these commands from the checkout.

```sh
./bubblelights.py check
./bubblelights.py preview 1  # one-based rule number, changes real lights
systemctl --user enable --now "$PWD/bubblelights.service"
systemctl --user status bubblelights.service
```

To stop and disable, run `systemctl --user disable --now bubblelights.service`. If removing the checkout, remove the bubblelights.service symlink in ~/.config/systemd/user. Remove the installed 70-bubblelights.rules file if no longer needed.

## Scope and privacy

The listener uses D-Bus BecomeMonitor with filters for BlueBubbles Notify calls. The bus must allow monitoring. Notification payloads pass through memory. Only the title is matched, and neither titles nor bodies are written to logs. The app name is a filter, not authentication. No BlueBubbles credentials or server connection are needed.

Only notifications actually emitted by BlueBubbles trigger effects. Muted or open chats may be silent. Reactions, calls or duplicate display names with matching titles can also trigger a rule. Check the displayed title and BlueBubbles notification settings if a rule is missed. Title handling follows [BlueBubbles Desktop 2.1.6 build 96](https://github.com/BlueBubblesApp/bluebubbles-app/blob/f931e26a1b7c4e8b87047b701ad356cd7850971d/lib/services/backend/notifications/notifications_service.dart#L408-L469).

## Test without hardware

```sh
/usr/bin/python3 -m unittest
bash test_bus.sh
```

The second test needs dbus-run-session and dbus-daemon. It starts an isolated bus and a fake liquidctl, sends synthetic notifications and verifies the exact output sequence including the base color.

## Local BlueBubbles directory

The picker reads the Linux Flatpak cache at ~/.var/app/app.bluebubbles.BlueBubbles/data/bluebubbles/objectbox each time it opens. Install uv and prepare the isolated reader dependency once before using the picker.

```sh
uv run --no-project --no-config --with lmdb==3.0.0 python -I -c 'import lmdb'
```

At runtime the reader runs offline in a separate process. It selects contacts, handles, chats and their links, skipping deleted chats. Unsaved direct contacts may appear as addresses. Generated group names follow the desktop client's participant naming convention. No message rows are queried. Only names you save go into the private settings file.

This uses the internal [Desktop 2.1.6 schema](https://github.com/BlueBubblesApp/bluebubbles-app/blob/f931e26a1b7c4e8b87047b701ad356cd7850971d/lib/generated/objectbox-model.json). Updates to BlueBubbles can change the format. Results depend on what has synced locally. Identical titles cannot be distinguished by the notification listener. For a renamed group, open its rule and choose its new name.
