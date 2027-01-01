"""Someone who pasted an older form of a check that stops harmless work is told once what to put in its place.
The entries are ones made-up businesses pasted."""
import json, unittest

from test_repairs import Own

PRINT = {"name": "no-print-in-app", "tool": "Write|Edit|MultiEdit", "reason": "No print debugging left in app/.",
         "match": "(?s)(?<![A-Za-z])app/.*\\bprint\\(|\\bprint\\(.*(?<![A-Za-z])app/", "fix": "Use the logger.", "mode": "block"}
FREE = {"name": "no-free-forever", "tool": "Write|Edit|MultiEdit|Bash", "match": "(?i)free forever",
        "reason": "The store listing never says free forever.", "fix": "Reword it.", "mode": "block"}
SIGNED = {"name": "signed-unchanged", "files": "matters/", "keep": "^Signed ", "reason": "A signed document is not changed.",
          "fix": "Make a new version.", "mode": "block"}
KEYS = {"name": "no-keys", "tool": "Write|Edit", "match": "(?i)token\\s*=\\s*\\S{16,}", "reason": "No keys.", "fix": "No.",
        "mode": "block"}
HEALTH = {"name": "no-health-mail", "tool": "mcp__.*__send.*", "match": "allergy", "reason": "No.", "fix": "No.", "mode": "block"}


class Older(Own):
    def setUp(self):
        super().setUp()
        self.put("app/a.py", "x = 1\n")
        self.put("store/l.txt", "x\n")
        self.put("matters/signed.md", "Signed 2 November\n")
        self.checks(PRINT, FREE, SIGNED, KEYS, HEALTH)

    def told(self, tool, ti):
        out = self.hook(tool, ti).stdout.strip()
        return json.loads(out).get("systemMessage", "") if out else ""

    def write(self, name, text):
        return self.told("Write", {"file_path": self.at(name), "content": text})

    def once(self, call, *words):
        first, again = call(), call()
        for w in words:
            self.assertIn(w, first)
        self.assertNotIn("\n", first)
        self.assertNotIn("in place of", again)

    def test_words_for_a_folder_named_in_the_pattern(self):
        self.once(lambda: self.write("docs/plan.md", "Remove print( from app/.\n"), "no-print-in-app", "in place of",
                  '"files": "app/", "no": "\\\\bprint\\\\("')

    def test_words_for_a_folder_named_in_the_reason(self):
        self.once(lambda: self.write("roadmap.md", "Never free forever.\n"), "no-free-forever",
                  '"files": "store/", "no": "(?i)free forever"')

    def test_lines_of_a_signed_document(self):
        self.once(lambda: self.told("Bash", {"command": "cp x matters/signed.md"}), "signed-unchanged", '"never": "edit"')

    def test_other_entries_are_not_told(self):
        self.assertNotIn("in place of", self.write("k.py", "token = abcdefghijklmnopqrstu\n"))
        self.assertNotIn("in place of", self.told("mcp__m__send", {"to": "a@b.example", "body": "allergy"}))


    def test_setup_says_it_once_and_changes_nothing(self):
        before = open(self.at(".rulestop/checks.json")).read()
        first, again = self.run_py("setup.py").stdout, self.run_py("setup.py").stdout
        for name in ("no-print-in-app", "no-free-forever", "signed-unchanged"):
            self.assertEqual(sum(name in l and "in place of" in l for l in first.split("\n")), 1, first)
        self.assertNotIn("in place of", again)
        self.assertNotIn("in place of", self.write("roadmap.md", "Never free forever.\n"))
        self.assertEqual(open(self.at(".rulestop/checks.json")).read(), before)


if __name__ == "__main__":
    unittest.main()
