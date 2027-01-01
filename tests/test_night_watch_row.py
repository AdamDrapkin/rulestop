import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class NightWatchRow(unittest.TestCase):
    def test_the_row_names_a_check_the_pack_has(self):
        name = re.search(r'\("night-watch", "([^"]+)"', read("tests", "real", "pack_cases.py")).group(1)
        self.assertIn("\n- %s:" % name, read("packs", "night-watch", "rules.md"))


if __name__ == "__main__":
    unittest.main()
