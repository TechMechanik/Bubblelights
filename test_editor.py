"""Run with /usr/bin/python3 test_editor.py on a graphical desktop."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from editor import Adw, Editor, Gdk, GLib, Gtk, b, rgba, settings


def settle(seconds=.15):
    ctx = GLib.MainContext.default()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        ctx.iteration(False)
        time.sleep(.003)


@unittest.skipUnless(Gtk.init_check() and Gdk.Display.get_default(), "Needs a display")
class EditorTest(unittest.TestCase):
    def wait_for_stop(self, window):
        deadline = time.monotonic() + 3
        while window.active and time.monotonic() < deadline:
            settle(.025)
        self.assertIsNone(window.active)

    def test_draft(self):
        app = Adw.Application()
        app.register()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_bytes(Path("example.toml").read_bytes())
            window = Editor(app, path)
            window.present()
            settle(.5)
            self.addCleanup(window.destroy)
            window.add("group")
            window.name.set_text("Cycling")
            window.pattern.set_selected(1)
            window.change_palette(None)
            window.save()
            self.assertEqual(len(settings.read(path)[1]["rule"]), 4)
            window.start(False)
            settle()
            self.assertTrue(window.active)
            window.stop.emit("clicked")
            self.wait_for_stop(window)
            with patch.object(b, "exclusive_play") as play:
                window.start(True)
                self.wait_for_stop(window)
                play.assert_called_once()
            window.remove()
            window.save()
            self.assertEqual(len(b.load(path)[1]), 3)
            window.add("person")
            window.name.set_text("Lee")
            window.pattern.set_selected(2)
            window.palette.get_first_child().get_first_child().set_rgba(
                rgba("ABCDEF"))
            window.save()
            self.assertEqual(b.load(path)[1]["lee"][2], ["ABCDEF"])
            window.reload()
            self.assertFalse(window.dirty)


if __name__ == "__main__":
    unittest.main()
