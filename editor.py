#!/usr/bin/python3
"""Native editor for Bubblelights."""
import subprocess
import threading

import gi
gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango

import bubblelights as b
import settings
from picker import Picker

PATTERNS = ("flash", "cycle", "solid")


def column(gap=10):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=gap)


def pad(widget, size):
    widget.set_margin_start(size)
    widget.set_margin_end(size)
    widget.set_margin_top(size)
    widget.set_margin_bottom(size)
    return widget


def label(text, style=None):
    item = Gtk.Label(label=text, xalign=0, hexpand=True)
    if style:
        item.add_css_class(style)
    return item


def button(text, action, style=None):
    item = Gtk.Button(label=text)
    if style:
        item.add_css_class(style)
    item.connect("clicked", lambda *_: action())
    return item


def line(*items):
    box = Gtk.Box(spacing=10)
    for item in items:
        box.append(item)
    return box


def clear(box):
    while child := box.get_first_child():
        box.remove(child)


def rgba(value):
    result = Gdk.RGBA()
    result.parse("#" + b.color(value))
    return result


def picker(value, update, title):
    item = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False, title=title),
                                 rgba=rgba(value), tooltip_text=title)

    def picked(widget, *_):
        c = widget.get_rgba()
        update("#" + "".join(f"{round(v * 255):02X}" for v in (c.red, c.green, c.blue)))
    item.connect("notify::rgba", picked)
    return item


class Editor(Adw.ApplicationWindow):
    def __init__(self, app, path=b.CONFIG):
        super().__init__(application=app, title="Bubblelights", default_width=880,
                         default_height=690)
        self.path = path
        self.active = None
        self.dirty = False
        self.led = "000000"
        self.connect("close-request", self.close_requested)
        self.overlay = Adw.ToastOverlay()
        self.set_content(self.overlay)
        layout = column(0)
        self.overlay.set_child(layout)
        header = Adw.HeaderBar()
        self.save_button = button("Save", self.save, "suggested-action")
        self.reset = button("Revert", self.reload)
        header.pack_end(self.save_button)
        header.pack_start(self.reset)
        layout.append(header)
        self.body = Gtk.Box(vexpand=True)
        layout.append(self.body)
        side = pad(column(14), 16)
        side.set_hexpand(False)
        side.set_size_request(228, -1)
        side.append(label("Conversations", "title-3"))
        self.listing = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.listing.connect("row-selected", self.select)
        side.append(Gtk.ScrolledWindow(child=self.listing, vexpand=True,
                    hscrollbar_policy=Gtk.PolicyType.NEVER))
        side.append(line(*[button(text, lambda k=kind: self.pick(k))
                           for text, kind in [("Add person", "person"), ("Add group", "group")]]))
        side.append(Gtk.Separator())
        self.base_row = Gtk.Box(spacing=8)
        side.append(self.base_row)
        self.body.append(side)
        self.body.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        self.form = pad(column(14), 26)
        self.scroll = Gtk.ScrolledWindow(child=self.form, hexpand=True,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.body.append(self.scroll)
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(self.get_display(), self.css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.reload()

    def notice(self, text):
        self.overlay.add_toast(Adw.Toast(title=text, use_markup=False))

    def reload(self):
        try:
            self.original, self.data = settings.read(self.path)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.notice("Cannot read settings. Check the configuration file.")
            self.body.set_sensitive(False)
            self.save_button.set_sensitive(False)
            return
        self.body.set_sensitive(True)
        self.rules = self.data["rule"]
        clear(self.base_row)
        self.base_row.append(label("Return color"))
        self.base_row.append(picker(self.data["base"], self.base_changed, "Return color"))
        self.changed(False)
        self.refresh(0)

    def changed(self, dirty=True):
        self.dirty = dirty
        self.reset.set_sensitive(dirty)
        self.save_button.set_sensitive(dirty)

    def base_changed(self, value):
        self.data["base"] = value
        self.changed()

    def save(self):
        try:
            self.original = settings.save(self.path, self.original, self.data)
        except ValueError as exc:
            self.notice(str(exc))
            return
        except OSError:
            self.notice("Could not save. Check folder permissions.")
            return
        self.changed(False)
        self.notice("Saved for the next notification")

    def refresh(self, index):
        clear(self.listing)
        for rule in self.rules:
            title = label("", "heading")
            title.set_ellipsize(Pango.EllipsizeMode.END)
            title.set_max_width_chars(18)
            subtitle = label("", "dim-label")
            text = column(3)
            text.append(title)
            text.append(subtitle)
            icon = Gtk.Image(pixel_size=20)
            row = Gtk.ListBoxRow(child=pad(line(icon, text), 6))
            row.summary = title, subtitle, icon
            self.listing.append(row)
            self.summary(row, rule)
        if self.rules:
            self.listing.select_row(self.listing.get_row_at_index(min(index, len(self.rules)-1)))
        else:
            clear(self.form)
            self.form.append(Adw.StatusPage(title="No conversations",
                             description="Add a person or group to choose their lighting.",
                             icon_name="system-users-symbolic", vexpand=True))

    def summary(self, row, rule):
        title, subtitle, icon = row.summary
        group = "group" in rule
        name = rule["group" if group else "person"]
        title.set_text(name or "New conversation")
        title.set_tooltip_text(name)
        icon.set_from_icon_name("system-users-symbolic" if group else "avatar-default-symbolic")
        subtitle.set_text(("Group" if group else "Person") + " · " +
                          rule.get("pattern", "flash").capitalize())

    def pick(self, kind, replace=False):
        existing = {r.get("person", r.get("group", "")).strip().casefold(): i
                    for i, r in enumerate(self.rules)}

        def choose(name):
            if name and name.casefold() in existing:
                index = existing[name.casefold()]
                self.listing.select_row(self.listing.get_row_at_index(index))
                self.notice("Opened the existing rule for this name")
            elif replace:
                if name:
                    self.name.set_text(name)
                self.name.grab_focus()
            else:
                self.add(kind)
                if name:
                    self.name.set_text(name)

        dialog = Picker(kind, choose, existing)
        dialog.present(self)
        dialog.search.grab_focus()
        return dialog

    def add(self, kind):
        self.rules.append({kind: "", "colors": ["#FF1493"], "pattern": "flash"})
        self.changed()
        self.refresh(len(self.rules)-1)
        self.name.grab_focus()

    def remove(self):
        self.rules.pop(self.index)
        self.changed()
        self.refresh(self.index)

    def select(self, listing, row):
        if row is None:
            return
        self.index = row.get_index()
        self.rule = rule = self.rules[self.index]
        clear(self.form)
        self.scroll.get_vadjustment().set_value(0)
        kind = "person" if "person" in rule else "group"
        self.form.append(line(label("Person" if kind == "person" else "Group chat", "title-1"),
                              button("Remove", self.remove, "destructive-action")))
        self.name = Gtk.Entry(hexpand=True, text=rule[kind], placeholder_text="Name as shown in BlueBubbles")
        self.name.connect("changed", lambda w: self.update(kind, w.get_text()))
        self.form.append(line(self.name, button("Choose…", lambda: self.pick(kind, True))))
        self.form.append(label("Use the exact notification name, including spaces.", "dim-label"))
        self.pattern = Gtk.DropDown.new_from_strings(["Flash", "Cycle", "Solid"])
        self.pattern.set_selected(PATTERNS.index(rule.get("pattern", "flash")))
        self.pattern.connect("notify::selected", self.pattern_changed)
        self.form.append(line(label("Pattern", "heading"), self.pattern))
        self.palette = column(6)
        self.form.append(self.palette)
        self.timing = column(8)
        self.form.append(self.timing)
        self.controls()
        self.form.append(Gtk.Separator())
        self.strip = Gtk.Box(homogeneous=True, height_request=62, css_classes=["light-strip"])
        for _ in range(16):
            self.strip.append(Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                                      css_classes=["bulb"]))
        self.form.append(self.strip)
        self.status = label("", "dim-label")
        self.form.append(self.status)
        self.preview = button("Preview", lambda: self.start(False))
        self.test = button("Test on LEDs", lambda: self.start(True))
        self.stop = button("Stop", lambda: self.active.set())
        self.stop.set_sensitive(False)
        self.buttons = line(self.preview, self.test, self.stop)
        self.form.append(self.buttons)
        self.idle_color()

    def update(self, key, value):
        self.rule[key] = value
        self.summary(self.listing.get_selected_row(), self.rule)
        self.changed()

    def pattern_changed(self, widget, *_):
        pattern = PATTERNS[widget.get_selected()]
        self.update("pattern", pattern)
        if pattern == "solid":
            self.update("colors", self.rule["colors"][:1])
            if self.rule.get("hold_ms") == 0:
                self.update("hold_ms", 1500)
        self.controls()

    def controls(self):
        clear(self.timing)
        self.swatches()
        solid = self.rule.get("pattern") == "solid"
        for key, title, default, low, high, step in [
            ("repeat", "Repetitions", 3, 1, 20, 1),
            ("step_ms", "Step (ms)", 350, 200, 5000, 50),
            ("hold_ms", "Hold (ms)", 1500, int(solid), 60000, 100)
        ]:
            if solid and key != "hold_ms":
                continue
            spin = Gtk.SpinButton.new_with_range(low, high, step)
            spin.set_value(self.rule.get(key, default))
            spin.set_tooltip_text(title)
            spin.connect("value-changed", lambda w, k=key: self.update(k, w.get_value_as_int()))
            self.timing.append(line(label(title), spin))

    def swatches(self):
        clear(self.palette)
        colors = self.rule["colors"]
        for i, value in enumerate(colors):
            text = label("#" + b.color(value))
            def edit(rgb, index=i, caption=text):
                colors[index] = rgb
                caption.set_text(rgb)
                self.changed()
                self.idle_color()
            row = line(picker(value, edit, f"Color {i+1}"), text)
            if len(colors) > 1:
                row.append(button("Remove color", lambda n=i: self.change_palette(n), "flat"))
            if i == 0 and len(colors) < 16 and self.rule.get("pattern") != "solid":
                row.append(button("Add color", lambda: self.change_palette(None)))
            self.palette.append(row)

    def change_palette(self, index):
        colors = self.rule["colors"]
        if index is None:
            colors.append("#00BFFF" if colors[-1] != "#00BFFF" else "#FFAA00")
        else:
            colors.pop(index)
        self.changed()
        self.swatches()
        self.idle_color()

    def idle_color(self):
        self.display(self.rule["colors"][0], "Ready")

    def display(self, rgb, state):
        self.led = b.color(rgb)
        self.status.set_text(f"{state}   ·   #{self.led}")
        self.css.load_from_string(f"""
            .light-strip {{ background: #12141D; border-radius: 12px; padding: 0 10px; }}
            .bulb {{ min-width: 15px; min-height: 15px; border-radius: 50%;
                     background: #{self.led}; box-shadow: 0 0 10px #{self.led}88; }}
        """)

    def start(self, hardware):
        draft = dict(self.rule)
        draft["person" if "person" in draft else "group"] = "Preview"
        base, rules = b.validate({"base": self.data["base"], "rule": [draft]})
        self.active = event = threading.Event()
        self.busy(True)

        def run():
            error = None
            try:
                if hardware:
                    b.exclusive_play(base, rules["preview"], wait=event.wait, blocking=False)
                else:
                    for rgb, duration in b.frames(rules["preview"]):
                        GLib.idle_add(self.display, rgb, "Preview")
                        if event.wait(duration / 1000):
                            break
            except BlockingIOError:
                error = "LEDs busy. Try again after the current pattern."
            except (OSError, subprocess.SubprocessError):
                error = "LED test failed. Check liquidctl and controller access."
            finally:
                GLib.idle_add(self.finished, base, error)

        self.status.set_text("Testing on LEDs…" if hardware else "Previewing…")
        threading.Thread(target=run).start()

    def busy(self, running):
        self.body.get_first_child().set_sensitive(not running)
        self.reset.set_sensitive(not running and self.dirty)
        self.save_button.set_sensitive(not running and self.dirty)
        child = self.form.get_first_child()
        while child and child != self.strip:
            child.set_sensitive(not running)
            child = child.get_next_sibling()
        self.preview.set_sensitive(not running)
        self.test.set_sensitive(not running)
        self.stop.set_sensitive(running)

    def finished(self, base, error):
        self.active = None
        self.busy(False)
        self.display(base, "Return color")
        if error:
            self.notice(error)

    def close_requested(self, *_):
        if self.active:
            self.active.set()
            self.notice("Stopping preview. Close again when ready.")
            return True
        if not self.dirty:
            return False
        dialog = Adw.AlertDialog(heading="Discard unsaved changes?")
        dialog.add_response("cancel", "Keep editing")
        dialog.add_response("discard", "Discard")
        dialog.set_close_response("cancel")
        dialog.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _, answer: self.destroy() if answer == "discard" else None)
        dialog.present(self)
        return True


if __name__ == "__main__":
    app = Adw.Application(application_id="io.github.bubblelights.Editor")
    app.connect("activate", lambda a: (a.get_active_window() or Editor(a)).present())
    app.run()
