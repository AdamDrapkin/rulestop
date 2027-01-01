"""Cursor is now Grok Build: one tool. No list of tools may name "Cursor" as a tool of its own. Where the old
command line, the old name or the file is meant, the words say so."""
import json
import os, re, subprocess, unittest

from test_claims import ROOT

OTHERS = r"Claude Code|Codex|Gemini|Grok Build|Copilot|Antigravity|OpenClaw|OpenCode|Hermes"
# the only ways the old name may still be said
MEANT = re.compile(r"Cursor is now Grok Build|formerly Cursor|Cursor's (old command line|file|hooks file|name belongs)"
                   r"|\[Cursor's|Cursor \d{4}\.\d+")
OLD = re.compile(r"\bCursor\b")


def pages():
    names = subprocess.check_output(["git", "ls-files", "*.md", "scripts/*.py", "packs/*.py"], cwd=ROOT, text=True)
    for name in names.splitlines():
        base = os.path.basename(name)
        # reviews quote what a page said then; tests are not read by a person
        if name.startswith(("tests/", "examples/", "docs/verdicts")) or base.startswith("test_"):
            continue
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            yield name, f.read()


class OneTool(unittest.TestCase):
    def test_no_list_of_tools_names_cursor_beside_the_others(self):
        found = []
        for name, text in pages():
            text = re.sub(r'"\s*\n\s*"', "", text)          # a program's long string, written on two lines
            for n, line in enumerate(text.split("\n"), 1):
                for part in re.split(r"(?<=[.!?]) (?=[A-Z])", line):
                    rest = MEANT.sub("", part)
                    row = re.match(r"\s*\|[\s|]*\[?Cursor\b[^'|]*\|", part) or re.search(r"\| Cursor \|", part)
                    listed = OLD.search(rest) and re.search(OTHERS, rest)
                    if row or listed:
                        found.append("%s:%d %s" % (name, n, part[:90]))
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_the_picture_its_words_and_its_short_form_are_one_list(self):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import screen
        self.assertEqual(len(screen.TOOLS), len(set(screen.TOOLS)))
        self.assertNotIn("Cursor", screen.TOOLS)
        with open(os.path.join(ROOT, "docs", "hero.md"), encoding="utf-8") as f:
            said = f.read()
        with open(os.path.join(ROOT, "scripts", "hero.mjs"), encoding="utf-8") as f:
            drawn = json.loads(f.read().split("/* words */", 1)[1].split("/* end */", 1)[0])
        # the picture names no tool the program does not support, and says there are more
        self.assertEqual(sorted(set(drawn["tools"]) - set(screen.TOOLS)), [])
        self.assertEqual(len(drawn["tools"]), len(set(drawn["tools"])))
        self.assertNotIn("Cursor", drawn["tools"])
        self.assertIn("Works in %s and more." % ", ".join(drawn["tools"]), said)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            alt = re.search(r'<img src="docs/hero.png" alt="[^"]*Works in ([^"]*) and more\."', f.read()).group(1)
        self.assertEqual(alt.split(", "), drawn["tools"])


if __name__ == "__main__":
    unittest.main()
