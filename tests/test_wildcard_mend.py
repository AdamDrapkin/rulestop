"""A check on a pattern of files says what it judges and what it does not, wherever it answers. All made up."""
import json, os, unittest

from test_locks_mend2 import OFFER, Mend2

CODE = {"name": "no-todo", "files": "src/*.py", "no": "TODO", "reason": "No TODO.", "fix": "Ask.", "mode": "watch"}
PART = "only a file already there that fits src/*.py is judged, a new one is not"
ORDINARY = ("ls", "git status", "git diff", "cat menu.txt", "npm test", "mkdir out", "echo done", "git add -A",
            "head -5 menu.txt", "git log --oneline")


class Wild(Mend2):
    def write(self, name, text):
        return self.hook("Write", {"file_path": os.path.join(self.p, name), "content": text})

    def there(self, **more):
        self.put("src/a.py", "x = 1\n")
        return self.added(dict(CODE, **more), "x = 2  # TODO", "x = 2", "No TODO in the code")

    def used(self):
        return self.seen([("Edit", {"file_path": os.path.join(self.p, "src/a.py")})], "no-todo")

    def test_b1_it_is_offered_as_holding_new_files_too(self):
        self.there()
        out = self.used()
        self.assertIn(OFFER, out)
        self.assertNotIn(PART, out)

    def test_b1_a_stop_refuses_a_new_file_as_an_old_one(self):
        out = self.there(mode="block")
        self.assertNotIn(PART, out)
        self.assertRefused(self.write("src/a.py", "x = 1  # TODO\n"))
        self.assertRefused(self.write("src/new.py", "x = 1  # TODO\n"))

    def test_b1_the_list_and_the_doctor_say_no_limit(self):
        self.there(mode="block")
        for out in (self.listed(), self.run_py("doctor.py").stdout, self.run_py("report.py").stdout):
            self.assertNotIn(PART, out)

    def test_b1_with_no_file_there_the_first_new_one_is_judged(self):
        self.added(dict(CODE, mode="block"), "x = 2  # TODO", "x = 2", "No TODO in the code")
        self.assertRefused(self.write("src/first.py", "x = 1  # TODO\n"))

    def test_b2_the_reason_is_the_wildcard_not_the_tool(self):
        self.assertNotIn("tool does not carry", self.there())

    def test_b2_no_line_on_record_is_said(self):
        self.put(".rulestop/checks.json", json.dumps([{"name": "by-hand", "match": r"(^|[;&|]\s*)npm\s+publish", "reason": "no.",
                                                       "fix": "Ask.", "mode": "watch"}]))
        r = self.run_py("setup.py", "--change-check", json.dumps(
            {"name": "by-hand", "match": r"(^|[;&|]\s*)npm\s+publish", "reason": "Not by hand.", "fix": "Ask.", "mode": "watch"}))
        self.assertIn("no tried line is on record", r.stdout)

    def test_b3_a_programs_write_is_said_to_be_unread(self):
        self.put("site/a.html", "a\n")
        self.added({"name": "no-blink", "files": "site/a.html", "no": "blink", "reason": "No blink.", "fix": "Ask.",
                    "mode": "watch"}, "<blink>", "<p>")
        out = self.seen([("Bash", {"command": "python3 -c \"open('site/a.html','w').write('x')\""})], "no-blink")
        self.assertIn("20 calls could not be judged", out)
        self.assertIn("a program", out)

    def test_b4_a_fresh_project_has_no_note(self):
        self.assertNotIn("headings or other text", self.listed())
        self.put("RULES.md", "\nA sentence of my own.\n", "a")
        self.assertIn("1 lines of headings or other text", self.listed())

    def test_ten_ordinary_uses(self):
        self.there(mode="block")
        for command in ORDINARY:
            self.assertAllowed(self.bash(command))


def load_tests(loader, tests, pattern):                 # the tests of the class it borrows from are run in their own file
    return unittest.TestSuite(Wild(n) for n in vars(Wild) if n.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
