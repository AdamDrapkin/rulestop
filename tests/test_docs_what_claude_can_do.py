"""docs/what-claude-can-do.md: new words are explained, and the tools of its table are ones connect.py knows."""
import os, re, unittest

from test_claims import ROOT

with open(os.path.join(ROOT, "docs", "what-claude-can-do.md"), encoding="utf-8") as f:
    PAGE = f.read()


class What(unittest.TestCase):
    def test_the_table_names_tools_that_can_be_connected(self):
        with open(os.path.join(ROOT, "scripts", "connect.py"), encoding="utf-8") as f:
            connect = f.read()
        head = re.search(r"^\| \| (.*) \|$", PAGE, re.M).group(1).split(" | ")
        for tool, key in zip(head, ("codex", "cursor", "copilot", "grok")):
            self.assertIn(key, tool.lower())
            self.assertRegex(connect, r"connect\.py [a-z|]*\b%s\b" % key)
        for row in re.findall(r"^\| [^|\n]+\|.*$", PAGE, re.M):
            self.assertEqual(row.count("|"), len(head) + 2, row)

    def test_new_words_are_explained_before_the_first_section_or_at_first_use(self):
        intro = PAGE.split("\n## ")[0]
        for words in ("A terminal is", "An API key is", "A session is", "A research preview or a public beta is"):
            self.assertIn(words, intro)
        for term, explained in (("Remote Control", "Remote Control ("), ("branch", "branch (a separate line"),
                                ("SSH", "(SSH: "), ("WSL", "WSL (Linux"), ("Xcode", "Xcode (Apple's")):
            at = PAGE.index(term)
            self.assertEqual(PAGE.find(explained), at - explained.index(term), term)


if __name__ == "__main__":
    unittest.main()
