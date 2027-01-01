"""An install from a folder runs that folder, not the copy in the cache: the pages say so for both ways of installing."""
import os, unittest

from test_claims import ROOT


class BothWays(unittest.TestCase):
    def test_each_page_says_which_files_run_and_what_r_is(self):
        for name in ("README.md", os.path.join("docs", "install.md")):
            with self.subTest(name), open(os.path.join(ROOT, name), encoding="utf-8") as f:
                text = " ".join(f.read().split()).lower()
                for words in ("added from a folder", "runs the files in that folder, not the copy in the cache",
                              "set `R` to that folder", "added from GitHub"):
                    self.assertIn(words.lower(), text)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
