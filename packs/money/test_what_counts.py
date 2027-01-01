"""For each tool Rulestop knows, the pages and the program say whether its use can be counted."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT, S
from test_usage import Records, message

NAMES = {"codex": "Codex", "cursor": "Cursor's old command line", "antigravity": "Antigravity", "gemini": "the gemini command", "grok": "Grok Build",
         "copilot": "Copilot CLI", "openclaw": "OpenClaw", "hermes": "Hermes Agent", "opencode": "OpenCode"}
COUNTED = ("Claude Code", "Codex")


def page(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class WhatCounts(Records):
    def test_every_tool_has_a_row_on_both_pages(self):
        sys.path.insert(0, S)
        import adapters, usage
        self.assertEqual(set(adapters.ALL), set(NAMES))                    # a new tool needs a row and a name here
        for name in ("Claude Code",) + tuple(n for n in NAMES.values() if n != "the gemini command"):
            for text in (page("docs", "limits.md"), page("packs", "money", "README.md")):
                row = re.search(r"(?m)^\| %s \| (Yes|No)\b" % name, text)
                self.assertTrue(row, name)
                self.assertEqual(row.group(1), "Yes" if name in COUNTED else "No", name)
            self.assertEqual(name in usage.NOT_COUNTED, name not in COUNTED, name)

    def test_the_program_names_what_it_did_not_count(self):
        self.session("s", message("a", out=1))
        self.assertIn("OpenClaw, Hermes Agent, OpenCode", self.budget("used")[1])
# rulestop: whole
