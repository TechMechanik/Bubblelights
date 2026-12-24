<h1 align="center"><img src="docs/bubblelights.svg" alt="Bubblelights" width="100%"></h1>

<p align="center">
  <strong>See who texted you at a glance.</strong><br>
  Turn BlueBubbles notifications into RGB lighting patterns on Linux.
</p>

<p align="center">
  <a href="#before-you-start">Compatibility</a> ·
  <a href="#install-on-gnome">Install</a> ·
  <a href="#your-first-pattern">First pattern</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="#troubleshooting">Troubleshooting</a>
</p>

<p align="center">
  <img src="docs/editor.png" width="680" alt="Bubblelights editor showing a Book Club group chat with a cyan and violet cycle, two repetitions, and a green return color">
</p>

Three pink flashes for a friend. Cyan and violet for the book club. A steady amber glow for the family chat. When the pattern ends, your lights return to the color you chose.

## Before you start

**You can try the on-screen preview without an RGB controller.** For a physical light alert, check the controller model first. The listener drives all channels together.

| Component | What you need |
| --- | --- |
| Lighting | Gigabyte RGB Fusion 2.0 **5702** USB controller, ID `048d:5702` |
| Desktop | GNOME on Linux with a systemd user session and a session bus that allows D-Bus monitoring |
| Editor | Python 3.11+, GTK 4.12+, libadwaita 1.5+ and PyGObject |
| Notifications | BlueBubbles Desktop with Linux notifications enabled |
| Optional picker | A synced BlueBubbles Flatpak installation. The reader uses the [2.1.6 cache format](https://github.com/BlueBubblesApp/bluebubbles-app/blob/f931e26a1b7c4e8b87047b701ad356cd7850971d/lib/generated/objectbox-model.json). Manual entry works without it. |

## Install on GNOME

These steps use Ubuntu packages and run Bubblelights from source. Run these commands as your desktop user with GitHub access to this repository. Only the package installation and optional device permission rule need administrator access.

### 1. Get the editor

Use a recent Ubuntu release with the versions listed above. If your distribution doesn't package `uv`, follow the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/) and omit it from the package list.

```sh
sudo apt install git python3-gi python3-dbus gir1.2-gtk-4.0 gir1.2-adw-1 uv
mkdir -p "$HOME/Projects"
git clone https://github.com/TechMechanik/Bubblelights.git "$HOME/Projects/bubblelights"
cd "$HOME/Projects/bubblelights"
./install-editor.sh
```

Already have the source? Run `./install-editor.sh` from the project folder. The launcher points to that folder, and the service expects `~/Projects/bubblelights`. Keep it in place. If you use another directory, adjust `ExecStart` in [bubblelights.service](bubblelights.service) before enabling it.

### 2. Prepare the contact picker

Open BlueBubbles and let your chats sync. Run this once while online to cache the Python dependency. Skip this step if you prefer to enter names yourself.

```sh
uv run --no-project --no-config --with lmdb==3.0.0 python -I -c 'import lmdb'
```

### 3. Check your lights

This command caches the lighting tool and lists detected devices. It leaves the current color alone.

```sh
uvx --from liquidctl==1.16.0 liquidctl list
```

Look for **Gigabyte RGB Fusion 2.0 5702 Controller**. If it's missing, use **Preview** in the editor while you check your hardware. If you already have `liquidctl` on your PATH, Bubblelights uses that copy first.

<details>
<summary><strong>Controller detected but access denied?</strong></summary>

Review the [udev rule](70-bubblelights.rules). It grants the active local user access to the matching HID device. Install the rule from the project folder and reboot.

```sh
sudo install -o root -g root -m 0644 70-bubblelights.rules /etc/udev/rules.d/70-bubblelights.rules
```

After reboot, open Bubblelights as your regular user.

</details>

## Your first pattern

Open **Bubblelights** from the GNOME app menu or run `./editor.py` in the project folder.

1. **Pick a conversation.** Choose **Add person** or **Add group**. Search for a name and select it. For manual entry, use the name shown in the desktop notification.
2. **Pick a pattern.** Click the color swatch. For the book club example, choose **Cycle**, set the first color to `#00FFFF`, then use **Add color** for `#8000FF`.
3. **Set the rhythm.** Try **2** repetitions, a **600 ms** step and a **1000 ms** hold. Choose the **Return color** in the sidebar.
4. **Try it out.** **Preview** plays on screen. **Test on LEDs** changes the actual lights and finishes at the selected return color, even before you save. **Stop** ends a preview early.
5. **Save** writes all your rules. **Revert** discards unsaved changes. You can close the editor once you've saved.

| Pattern | What you'll see | Try it for |
| --- | --- | --- |
| **Flash** | A dark interval between each color | Three quick pink flashes |
| **Cycle** | One color follows the next without a dark interval | Cyan and violet for the book club |
| **Solid** | One color stays on for the hold time | A quiet amber signal |

### Start listening at login

After saving your first rule, run these commands once. The listener starts immediately and runs independently of the editor.

```sh
cd "$HOME/Projects/bubblelights"
./bubblelights.py check
systemctl --user enable --now "$PWD/bubblelights.service"
systemctl --user is-active bubblelights.service
```

Look for `active`. Switch away from the selected chat and have someone send a message. A matching desktop notification should play the pattern. Later edits take effect on the next notification after **Save**.

## How matching works

A person rule matches a direct notification title. A **Book Club** group rule matches both `Book Club` and `Book Club: Jo`. Exact titles take priority. Capitalization and surrounding spaces don't matter.

BlueBubbles can suppress notifications for muted or open chats. Calls and reactions with the same title can also trigger a pattern. Conversations with identical titles share a rule. If a group changes its name, use **Choose…** to update the rule.

## Privacy

Bubblelights works locally. It needs no BlueBubbles server password or API key.

- **Notifications.** The listener filters the session bus for BlueBubbles notification calls. Payloads pass through memory. It matches titles and does not log message text or titles. The app name filters notifications but cannot authenticate their sender.
- **Directory.** Opening a picker runs an offline reader against the local Flatpak cache at `~/.var/app/app.bluebubbles.BlueBubbles/data/bluebubbles/objectbox`. It reads contact, handle, chat and relationship records. It skips deleted chats and does not query message rows.
- **Settings.** Saved names, colors and timings live in plain text at `~/.config/bubblelights/config.toml`. The editor writes the file with owner-only permissions. Keep it out of bug reports and use fictional names in screenshots.

## Troubleshooting

| Symptom | First thing to check |
| --- | --- |
| No contacts or groups | Open BlueBubbles, let it sync, then reopen the picker. Repeat the [picker setup](#2-prepare-the-contact-picker) if the uv cache was cleared. |
| Preview works but the LEDs stay dark | Check the controller name and permissions in [Check your lights](#3-check-your-lights). |
| LED test works but messages do nothing | Check that a desktop notification appeared, compare its title with the rule, then check the service below. |
| Some alerts get skipped | One matching effect can wait while another plays. Further matches during that burst are dropped. Try shorter holds. |

```sh
systemctl --user status bubblelights.service
journalctl --user -u bubblelights.service -n 30 --no-pager
```

## Reference

<details>
<summary><strong>Configure rules in TOML or preview from a terminal</strong></summary>

See [example.toml](example.toml) for all three patterns. Use one unique name per rule. The editor rewrites the file when saving, so comments are lost.

```toml
base = "#00FF00"

[[rule]]
group = "Book Club"
pattern = "cycle"
colors = ["#00FFFF", "#8000FF"]
repeat = 2
step_ms = 600
hold_ms = 1000
```

| Setting | Range | Default |
| --- | --- | --- |
| `colors` | 1–16 six-digit RGB colors, exactly one for solid | Required |
| `repeat` | 1–20 runs through the palette | 3 |
| `step_ms` | 200–5000 ms per step, plus controller overhead | 350 |
| `hold_ms` | 0–60000 ms extra on the final color, positive for solid | 1500 |

Solid uses only the hold time. The following preview changes the physical lights. Rule numbers start at 1.

```sh
./bubblelights.py check
./bubblelights.py preview 1
```

</details>

<details>
<summary><strong>Run tests without lighting hardware</strong></summary>

Run from a graphical session for the GTK test. The integration test needs `dbus-run-session` and `dbus-daemon`. It uses a private bus, synthetic notifications and a fake lighting controller.

```sh
/usr/bin/python3 -m unittest
bash test_bus.sh
```

</details>

<details>
<summary><strong>Stop the listener or uninstall</strong></summary>

```sh
systemctl --user disable --now bubblelights.service
```

For a full uninstall, remove the launcher at `${XDG_DATA_HOME:-$HOME/.local/share}/applications/io.github.bubblelights.Editor.desktop` and any remaining service symlink at `~/.config/systemd/user/bubblelights.service`. If you installed the device rule solely for Bubblelights, remove `/etc/udev/rules.d/70-bubblelights.rules` and reboot. Keep your private settings folder if you want to reuse your rules.

</details>
