import struct
import unittest
from unittest.mock import patch

import directory_reader as d


class DirectoryTests(unittest.TestCase):
    def test_record(self):
        data = struct.pack("<IHHHHIiI", 16, 8, 8, 0, 4, 0, 12, 4)
        row = d.Record(data + struct.pack("<I", 3) + b"Sam")
        self.assertEqual(row.text(2), "Sam")
        self.assertEqual(row.text(3), "")

    def test_group_titles(self):
        self.assertEqual(d.group_title(["A", "B", "C"]), "A, B & C")
        self.assertEqual(d.group_title(list("ABCDE")), "A, B, C & 2 others")

    def test_directory(self):
        class Row(dict):
            def text(self, prop):
                return self.get(prop, "")

            def integer(self, prop, fmt=None):
                return self.get(prop, 0)

        tables = {18: [(1, Row({2: "Sam Example", 6: "Sam", 15: True}))],
                  7: [(1, Row({3: "123"})), (2, Row({3: "456", 9: "456"}))],
                  3: [(1, Row()), (2, Row({25: 43})), (3, Row({16: "Team"})),
                      (4, Row({24: 1, 16: "Deleted"}))]}
        relations = {1: {1: [1], 2: [1, 2], 3: [1, 2], 4: [1, 2]}, 2: {1: [1]}}
        with patch.object(d, "entities", lambda _, i: tables[i]), \
             patch.object(d, "links", lambda _, i: relations[i]):
            self.assertEqual(d.collect(None), {"person": ["Sam"], "group": ["Sam & 456", "Team"]})
