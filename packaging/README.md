# Bubblelights for Debian-based desktops

Download [bubblelights_1.0.0-1_all.deb](https://github.com/TechMechanik/Bubblelights/releases/download/v1.0.0/bubblelights_1.0.0-1_all.deb). Run the following from its download folder on a recent GNOME desktop. APT checks the distribution's dependencies before installing.

```sh
echo '85d3ae57c0572418b37bc7bc52b6b82dc5f76c1c1cfbcefb03b6ede428d904d8  bubblelights_1.0.0-1_all.deb' | sha256sum -c -
sudo apt install ./bubblelights_1.0.0-1_all.deb
```

**Switching from a source checkout?** Per-user launcher and service files take precedence. Close the old editor and disable the previous listener with `systemctl --user disable --now bubblelights.service`. Move the old launcher and unit symlink aside if present. Keep `~/.config/bubblelights/config.toml` to retain your rules.

Open **Bubblelights** from GNOME or run `bubblelights-editor`. Save your first rule, then start the listener as your desktop user.

```sh
bubblelights check
systemctl --user daemon-reload
systemctl --user enable --now bubblelights.service
```

Reboot if the active user lacks access to the 048d:5702 device. See the [first pattern guide](../README.md#your-first-pattern) for an example.

## Rebuild

Run `./packaging/build-deb.sh` from the repository root with Bash, Git, Python 3, GNU coreutils and dpkg-deb available. The optional argument sets the output directory (default `dist/`). The script requires the v1.0.0 tag and checks its commit ID.

The package uses the distribution's Python LMDB binding instead of invoking uv for the contact picker. It includes a system-wide desktop launcher, an opt-in systemd user unit, a udev rule and example settings. It never copies files from the user's profile. Rebuilds with the same toolchain should produce the same SHA-256 digest.
