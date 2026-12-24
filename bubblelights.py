#!/usr/bin/python3
"""Translate BlueBubbles notification titles to RGB Fusion effects."""
import argparse
import fcntl
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import tomllib
from pathlib import Path

CONFIG = Path.home() / ".config/bubblelights/config.toml"
DEVICE = "Gigabyte RGB Fusion 2.0 5702"
APP_NAMES = ("bluebubbles", "BlueBubbles", "app.bluebubbles.BlueBubbles")
STOP = threading.Event()
PENDING = queue.Queue(maxsize=1)


def color(value):
    if not isinstance(value, str) or not re.fullmatch("#?[0-9a-fA-F]{6}", value):
        raise ValueError("Expected a six-digit RGB color")
    return value.lstrip("#").upper()


def load(path):
    with path.open("rb") as stream:
        config = tomllib.load(stream)
    return validate(config)


def validate(config):
    if set(config) - {"base", "rule"} or not isinstance(config.get("rule"), list):
        raise ValueError("Expected base and a rule list")
    rules = {}
    for rule in config["rule"]:
        kind, = set(rule) & {"person", "group"}
        if set(rule) - {kind, "colors", "pattern", "repeat", "step_ms", "hold_ms"}:
            raise ValueError("Unknown rule field")
        name = rule[kind].strip().casefold()
        if not name or name in rules:
            raise ValueError("Missing or duplicate name")
        colors = rule["colors"]
        if not isinstance(colors, list) or not 1 <= len(colors) <= 16:
            raise ValueError("Expected 1–16 colors")
        pattern = rule.get("pattern", "flash")
        if pattern not in ("flash", "solid", "cycle"):
            raise ValueError("Unknown pattern")
        if pattern == "solid" and len(colors) != 1:
            raise ValueError("Solid takes one color")
        repeat = rule.get("repeat", 3)
        step = rule.get("step_ms", 350)
        hold = rule.get("hold_ms", 1500)
        for value, low, high in [(repeat, 1, 20), (step, 200, 5000), (hold, 0, 60000)]:
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Invalid timing or repetition count")
        if pattern == "solid" and not hold:
            raise ValueError("Solid needs a hold time")
        rules[name] = (kind, pattern, list(map(color, colors)), repeat, step, hold)
    return color(config["base"]), rules


def match(title, rules):
    title = title.strip().casefold()
    if title in rules:
        return rules[title]
    group, sep, sender = title.rpartition(": ")
    if sep and sender and group in rules and rules[group][0] == "group":
        return rules[group]


def frames(rule):
    _, pattern, colors, repeat, step, hold = rule
    if pattern == "solid":
        yield colors[0], hold
        return
    sequence = colors * repeat
    for i, rgb in enumerate(sequence):
        last = i == len(sequence) - 1
        yield rgb, step + (hold if last else 0)
        if pattern == "flash" and not last:
            yield "000000", step


def write(rgb):
    binary = shutil.which("liquidctl")
    uvx = shutil.which("uvx") or str(Path.home() / ".local/bin/uvx")
    cmd = [binary] if binary else [uvx, "--offline", "--from", "liquidctl==1.16.0", "liquidctl"]
    subprocess.run(cmd + ["--match", DEVICE, "set", "sync", "color", "fixed", rgb],
                   check=True, timeout=6, stdout=subprocess.DEVNULL)


def play(base, rule, output=write, wait=STOP.wait):
    try:
        for rgb, ms in frames(rule):
            output(rgb)
            if wait(ms / 1000):
                break
    finally:
        output(base)


def exclusive_play(base, rule, wait=STOP.wait, *, blocking=True):
    folder = Path(os.environ.get("XDG_RUNTIME_DIR", Path.home() / ".cache"))
    folder.mkdir(exist_ok=True)
    with (folder / "bubblelights.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB)
        play(base, rule, wait=wait)


def worker():
    while not STOP.is_set():
        try:
            base, rule = PENDING.get(timeout=0.25)
        except queue.Empty:
            continue
        try:
            exclusive_play(base, rule)
        except Exception as exc:
            print(f"Effect failed ({type(exc).__name__}). Check config and device access.",
                  file=sys.stderr, flush=True)


def listen(path):
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib, GLibUnix

    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus(private=True)
    loop = GLib.MainLoop()

    def receive(connection, message):
        if message.is_method_call("org.freedesktop.Notifications", "Notify"):
            args = message.get_args_list()
            if len(args) == 8 and args[0] in APP_NAMES and isinstance(args[3], str):
                try:
                    base, rules = load(path)
                    rule = match(args[3], rules)
                    if rule:
                        PENDING.put_nowait((base, rule))
                except queue.Full:
                    pass
                except (KeyError, ValueError, TypeError, AttributeError, OSError):
                    print("Check lighting config", file=sys.stderr)
        return dbus.lowlevel.HANDLER_RESULT_HANDLED

    bus.add_message_filter(receive)
    filters = ["type='method_call',interface='org.freedesktop.Notifications',"
               f"member='Notify',path='/org/freedesktop/Notifications',arg0='{app}'"
               for app in APP_NAMES]
    bus.call_blocking("org.freedesktop.DBus", "/org/freedesktop/DBus",
                      "org.freedesktop.DBus.Monitoring", "BecomeMonitor",
                      "asu", (filters, 0))
    thread = threading.Thread(target=worker)
    thread.start()
    for sig in (signal.SIGINT, signal.SIGTERM):
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, sig, loop.quit)
    print("Listening for BlueBubbles notifications", flush=True)
    try:
        loop.run()
    finally:
        STOP.set()
        thread.join()
        bus.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("action", choices=["check", "preview", "listen"])
    parser.add_argument("number", type=int, nargs="?", default=1)
    args = parser.parse_args()
    try:
        base, rules = load(args.config)
    except (KeyError, ValueError, TypeError, AttributeError, OSError):
        parser.error("Invalid or missing config. Compare with example.toml.")
    if args.action == "check":
        print(f"Valid configuration with {len(rules)} rule(s)")
    elif args.action == "preview":
        if not 1 <= args.number <= len(rules):
            parser.error("Rule number out of range")
        exclusive_play(base, list(rules.values())[args.number - 1])
    else:
        listen(args.config)


if __name__ == "__main__":
    main()
