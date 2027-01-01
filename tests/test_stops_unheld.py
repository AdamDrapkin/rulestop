"""A rule no check can hold without stopping honest messages is said so when it is made."""
import os, unittest

from test_claims import ROOT


class Unheld(unittest.TestCase):
    def test_add_check_says_nothing_holds_it(self):
        with open(os.path.join(ROOT, "skills", "add-check", "SKILL.md"), encoding="utf-8") as f:
            text = " ".join(f.read().split())
        for words in ("Rules no check holds", "offer is never told to another", "Nothing checks this rule",
                      "Do not offer a form or a pattern"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
