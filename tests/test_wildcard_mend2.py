"""A pattern of files is tried as it is added: "now holds" only where a refusal and a pass were both seen. All made up."""
import json, unittest

from test_wildcard_mend import ORDINARY, Wild

# twelve forms people write: (the pattern, a file a person means by it, whether it can be judged as written)
FORMS = (("src/a.py", "src/a.py", True), ("src/*.py", "src/a.py", True), ("*.md", "menu.md", True),
         ("docs/*", "docs/a.txt", True), ("src/", "src/a.py", True), ("src/**", "src/deep/a.py", True),
         ("page-?.html", "page-1.html", True), ("notes-[0-9].md", "notes-3.md", True),
         ("src/{a,b}.py", "src/a.py", False), ("src/**/*.py", "src/a.py", True),
         ("!src/*.py", "src/a.py", False), ("src/*.py, docs/*.md", "src/a.py", False))


class Forms(Wild):
    def entry(self, files, mode="block"):
        return {"name": "no-todo", "files": files, "no": "TODO", "reason": "No TODO.", "fix": "Ask.", "mode": mode}

    def add(self, files, mode="block"):
        r = self.run_py("setup.py", "--add-check", json.dumps(self.entry(files, mode)), "--stop", "x  # TODO",
                        "--pass", "x = 2")
        return r.returncode, r.stdout + r.stderr

    def test_twelve_forms(self):
        for files, meant, judged in FORMS:
            with self.subTest(files=files):
                self.put(".rulestop/checks.json", "[]")
                self.put(meant, "x = 1\n")
                code, out = self.add(files)
                if judged:
                    self.assertEqual(code, 0, out)
                    self.assertIn("Added as a check", out)
                    self.assertRefused(self.write(meant, "x = 1  # TODO\n"))
                    self.assertAllowed(self.write(meant, "x = 2\n"))
                else:
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("cannot judge", out)
                    self.assertNotIn("Added as a check", out)
                    self.assertEqual(json.loads(self.get(".rulestop/checks.json")), [])

    def test_b1_on_watch_it_is_added_and_says_it_judges_nothing(self):
        self.put("src/a.py", "x = 1\n")
        code, out = self.add("src/{a,b}.py", "watch")
        self.assertEqual(code, 0, out)
        self.assertIn("cannot judge", out)
        self.assertNotIn("Added as a check", out)
        self.assertNotIn("as tried on made-up lines", out)

    def test_b1_one_written_by_hand_is_not_called_refused_anywhere(self):
        self.put("src/a.py", "x = 1\n")
        self.put("RULES.md", "| id | rule | scope | origin | evidence | backing | check |\n|-|-|-|-|-|-|-|\n"
                             "| D-001 | No TODO | all | OWN |  |  | no-todo |\n")
        self.put(".rulestop/checks.json", json.dumps([self.entry("src/{a,b}.py")]))
        out = self.listed()
        self.assertNotIn("HELD by a check that refuses", out)
        self.assertIn("braces", out)
        self.assertIn("braces", self.run_py("doctor.py").stdout)
        r = self.run_py("setup.py", "--change-check", json.dumps(self.entry("src/{a,b}.py")))
        self.assertIn("cannot judge", r.stdout + r.stderr)

    def test_b2_no_file_fits_is_said_and_a_new_one_there_is_judged(self):
        self.put("src/a.py", "x = 1\n")
        r = self.run_py("setup.py", "--add-check", json.dumps(self.entry("SRC/*.py")), "--add-rule", "No TODO in code",
                        "--stop", "x  # TODO", "--pass", "x = 2")
        code, out = r.returncode, r.stdout + r.stderr
        self.assertEqual(code, 0, out)
        self.assertIn("look at the spelling", out)
        self.assertRefused(self.write("SRC/new.py", "x = 1  # TODO\n"))


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(Forms(n) for n in vars(Forms) if n.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
