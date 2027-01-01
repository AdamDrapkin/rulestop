"""A long path in a refusal shows that it is cut, and its end can still be read."""
import os
import unittest

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

LONG = "../" + "a-long-made-up-folder/" * 6 + "the-end-folder"


class CutPath(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_long_path_is_marked_and_keeps_its_end(self):
        for cmd in ("rm -rf " + LONG, 'rm -rf "$NOT_SET_HERE/%s"' % LONG[3:]):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertRefused(r, "safety/delete-outside")
                self.assertIn("...", r.stderr)
                self.assertIn("a-long-made-up-folder/the-end-folder", r.stderr)

    def test_a_short_path_is_told_whole(self):
        r = self.bash("rm -rf ../old-exports")
        self.assertRefused(r, "(../old-exports).")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
