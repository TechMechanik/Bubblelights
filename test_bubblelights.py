import unittest
from pathlib import Path
from unittest.mock import Mock
import bubblelights as b


class Tests(unittest.TestCase):
    def setUp(self):
        self.base, self.rules = b.load(Path(__file__).with_name("example.toml"))

    def test_contact(self):
        self.assertEqual(b.match(" ALEX Example ", self.rules)[0], "person")
        self.assertIsNone(b.match("Alex Example: Pat", self.rules))
        self.assertIsNone(b.match("Other: Alex Example", self.rules))
        self.assertIsNone(b.match("Alex", self.rules))

    def test_group(self):
        for title in ["Book Club", "Book Club: Jo"]:
            self.assertEqual(b.match(title, self.rules)[0], "group")
        self.assertIsNone(b.match("Book Clubhouse: Jo", self.rules))

    def test_patterns(self):
        flash, cycle, solid = self.rules.values()
        self.assertEqual(list(b.frames(flash)), [("FF1493", 350), ("000000", 350)] * 2
                         + [("FF1493", 5350)])
        self.assertEqual(list(b.frames(cycle)), [("00FFFF", 600), ("8000FF", 600),
                                                ("00FFFF", 600), ("8000FF", 1600)])
        self.assertEqual(list(b.frames(solid)), [("FF8800", 3000)])

    def test_restore_on_stop_and_error(self):
        output = Mock()
        b.play(self.base, self.rules["book club"], output, lambda _: True)
        self.assertEqual(output.call_count, 2)
        output.assert_called_with("00FF00")
        output.side_effect = [OSError(), None]
        with self.assertRaises(OSError):
            b.play(self.base, self.rules["book club"], output)
        output.assert_called_with("00FF00")

    def test_invalid_color(self):
        with self.assertRaises(ValueError):
            b.color("pink")


if __name__ == "__main__":
    unittest.main()
