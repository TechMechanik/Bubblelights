import tempfile
import unittest
from pathlib import Path

import settings
import bubblelights as b


class SettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "private/config.toml"
        self.original, self.data = settings.read(self.path)

    def test_roundtrip(self):
        self.data["rule"].append({"group": 'Café "Friends"', "colors": ["#112233"]})
        raw = settings.save(self.path, self.original, self.data)
        self.assertEqual(settings.read(self.path), (raw, self.data))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertIsNotNone(b.match('Café "Friends": Jo', b.load(self.path)[1]))
        self.data["rule"].clear()
        settings.save(self.path, raw, self.data)
        self.assertEqual(b.load(self.path), ("00FF00", {}))

    def test_invalid_and_external_changes(self):
        raw = settings.save(self.path, b"", self.data)
        self.data["rule"] = [{"person": name, "colors": ["#FFFFFF"]}
                             for name in ["Alex", "alex"]]
        with self.assertRaises(ValueError):
            settings.save(self.path, raw, self.data)
        self.assertEqual(self.path.read_bytes(), raw)
        self.data["rule"].pop()
        self.path.write_bytes(b"# changed")
        with self.assertRaises(ValueError):
            settings.save(self.path, raw, self.data)
        self.assertEqual(self.path.read_bytes(), b"# changed")
