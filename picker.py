"""Search the local directory, retaining only the selected title in the draft."""
import json
from pathlib import Path
import shutil
import subprocess
import threading

import gi
gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, GLib, Gtk


def names(kind):
    uv = shutil.which("uv") or str(Path.home() / ".local/bin/uv")
    helper = Path(__file__).resolve().with_name("directory_reader.py")
    result = subprocess.run([uv, "run", "--offline", "--no-project", "--no-config",
                             "--with", "lmdb==3.0.0", "python", "-I", str(helper)],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            check=True, timeout=10)
    return json.loads(result.stdout)[kind]


class Picker(Adw.Dialog):
    def __init__(self, kind, choose, configured):
        group = kind == "group"
        super().__init__(title="BlueBubbles groups" if group else "BlueBubbles contacts",
                         content_width=470, content_height=560)
        self.choose = choose
        self.configured = configured
        self.closed = False
        self.connect("closed", self.dismissed)
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_start=16, margin_end=16, margin_top=8, margin_bottom=16)
        view.set_content(box)
        self.search = Gtk.SearchEntry(placeholder_text="Search groups" if group else "Search contacts")
        self.search.connect("search-changed", self.filter)
        self.search.connect("activate", self.first)
        box.append(self.search)
        self.status = Gtk.Label(label="Loading from BlueBubbles…", xalign=0,
                                wrap=True, css_classes=["dim-label"])
        box.append(self.status)
        self.listing = Gtk.ListBox(valign=Gtk.Align.START, selection_mode=Gtk.SelectionMode.NONE,
                                   css_classes=["boxed-list"])
        self.listing.connect("row-activated", lambda _, row: self.finish(row.get_title()))
        self.scroll = Gtk.ScrolledWindow(child=self.listing, vexpand=True,
                                          hscrollbar_policy=Gtk.PolicyType.NEVER)
        box.append(self.scroll)
        manual = Gtk.Button(label="Enter name manually")
        manual.connect("clicked", lambda *_: self.finish(None))
        box.append(manual)
        self.rows = []
        threading.Thread(target=self.fetch, args=(kind,), daemon=True).start()

    def dismissed(self, *_):
        self.closed = True

    def fetch(self, kind):
        try:
            items = names(kind)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError):
            items = None
        GLib.idle_add(self.populate, items)

    def populate(self, items):
        if self.closed:
            return
        if not items:
            self.status.set_text("No entries found." if items == [] else
                                 "Couldn’t load the local directory. Open BlueBubbles and try again.")
            self.search.set_sensitive(False)
            return
        seen = set()
        for name in items:
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            row = Adw.ActionRow(title=name, use_markup=False, activatable=True)
            if key in self.configured:
                row.add_suffix(Gtk.Label(label="Configured", css_classes=["dim-label"]))
            self.listing.append(row)
            self.rows.append((key, row))
        self.filter()

    def filter(self, *_):
        if not self.rows:
            return
        term = self.search.get_text().strip().casefold()
        count = 0
        for key, row in self.rows:
            row.set_visible(term in key)
            count += int(term in key)
        self.status.set_text(f"{count} of {len(self.rows)}" if count else "No matches")
        self.scroll.get_vadjustment().set_value(0)

    def first(self, *_):
        self.filter()
        for _, row in self.rows:
            if row.get_visible():
                self.finish(row.get_title())
                break

    def finish(self, name):
        self.close()
        self.choose(name)
