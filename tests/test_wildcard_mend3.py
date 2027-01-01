"""A pattern without a slash means that name in every folder, as in git's ignore file."""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import test_wildcard_mend as first  # noqa: E402

DEPTHS = ("", "one/", "one/two/three/")


class Wild(first.Wild):
    def put_file(self, name, text="keep me\n"):
        os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
        self.put(os.path.join(self.p, name), text)

    def add(self, files, kind="no", name="c1", code=0):
        entry = {"name": name, "reason": "r.", "fix": "f.", "files": files, "mode": "block"}
        entry[kind] = "TODO" if kind == "no" else "delete"
        lines = ["--stop", "# TODO x", "--pass", "done"] if kind == "no" else []
        r = self.run_py("setup.py", "--add-check", json.dumps(entry), *lines)
        if code == 0:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def refused(self, tool, ti):
        r = self.run_py("backstop.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p,
                                                         "tool_name": tool, "tool_input": ti}))
        return '"deny"' in r.stdout or r.returncode == 2

    def writes(self, name):
        return self.refused("Write", {"file_path": os.path.join(self.p, name), "content": "# TODO x\n"})

    def removes(self, name):
        return self.refused("Bash", {"command": "rm " + name})


class Everywhere(Wild):
    def test_a_write_check_holds_in_every_folder(self):
        cases = (("*.py", "c.py"), ("*.lock", "Gemfile.lock"), ("package*.json", "package.json"), ("*.test.*", "c.test.py"))
        for k, (pattern, file) in enumerate(cases):
            for d in DEPTHS:
                self.put_file(d + file)
            self.assertIn("Added as a check", self.add(pattern, name="w%d" % k))
            for d in DEPTHS:
                with self.subTest(pattern, d=d):
                    self.assertTrue(self.writes(d + file))
            with self.subTest(pattern + " new file, new folder"):
                self.assertTrue(self.writes("fresh/deeper/" + file))

    def test_a_delete_check_holds_in_every_folder(self):
        for d in DEPTHS:
            self.put_file(d + "notes.md")
        self.add("*.md", "never")
        for d in DEPTHS:
            with self.subTest(d):
                self.assertTrue(self.removes(d + "notes.md"))
        self.assertTrue(self.refused("Bash", {"command": "rm -r one"}))

    def test_a_plain_name_is_that_name_everywhere(self):
        self.put_file("sub/menu.txt")
        self.add("menu.txt", "never")
        self.assertTrue(self.removes("sub/menu.txt"))
        self.put_file("sub/other.txt")
        self.assertFalse(self.removes("sub/other.txt"))

    def test_a_slash_in_front_is_the_top_folder_only(self):
        for d in DEPTHS:
            self.put_file(d + "c.py")
        self.assertIn("Added as a check", self.add("/*.py"))
        self.assertTrue(self.writes("c.py"))
        self.assertFalse(self.writes("one/c.py"))

    def test_a_folder_in_it_is_that_folder(self):
        for d in ("src/", "one/src/"):
            self.put_file(d + "c.py")
        self.add("src/*.py")
        self.assertTrue(self.writes("src/c.py"))
        self.assertFalse(self.writes("one/src/c.py"))

    def test_installed_packages_are_not_meant(self):
        self.put_file("package.json")
        self.put_file("node_modules/x/package.json")
        self.add("package*.json", "never")
        self.assertFalse(self.refused("Bash", {"command": "rm -r node_modules"}))

    def test_the_answer_says_where_and_about_dot_files(self):
        self.put_file("c.json")
        said = self.add("*.json")
        self.assertIn("every folder", said)
        self.assertIn("begins with a dot are covered", said)
        self.put_file("config/c.json")
        self.assertIn("begins with a dot are not covered", self.add("config/*.json", name="c2"))


class Said(Wild):
    def checks(self, files):
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), json.dumps(
            [{"name": "hand", "reason": "r.", "fix": "f.", "files": files, "no": "TODO", "mode": "block"}]))
        self.approve()

    def say(self, script, *args):
        r = self.run_py(script, *args)
        return r.stdout + r.stderr

    def test_an_unjudged_check_tied_to_no_rule_is_said(self):
        self.checks("src/{a,b}.py")
        for script in ("locks.py", "doctor.py", "report.py"):
            with self.subTest(script):
                self.assertIn("cannot be judged", self.say(script))

    def test_a_check_that_now_covers_more_is_said_once(self):
        self.checks("*.py")
        self.assertIn("now means that name in every folder", self.say("doctor.py"))
        self.assertNotIn("now means that name in every folder", self.say("doctor.py"))
        self.checks("*.md")
        os.remove(os.path.join(self.p, ".rulestop", "state", "wider.json"))
        self.assertIn("now means that name in every folder", self.say("setup.py"))


if __name__ == "__main__":
    unittest.main()
