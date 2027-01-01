"""The faults of the fourth check: one reading of "files", new files, brackets, a broken file."""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import test_wildcard_mend3 as third  # noqa: E402


class Faults(third.Wild):
    def test_1_a_slash_in_front_is_the_top_of_the_project(self):
        k = 0
        for files, name in (("/bin/run.sh", "bin/run.sh"), ("/var/app.json", "var/app.json"), ("/srv/data/", "srv/data/a.txt"),
                            ("/lib/*.py", "lib/a.py"), ("/etc/*.conf", "etc/a.conf"), ("/opt/keys/*.pem", "opt/keys/a.pem")):
            for kind in ("no", "never"):
                k += 1
                self.put_file(name)
                with self.subTest(files, kind=kind):
                    self.assertIn("Added as a check", self.add(files, kind, name="s%d" % k))
                    self.assertTrue(self.writes(name) if kind == "no" else self.removes(name))

    def test_1_the_full_folder_of_the_project_and_a_path_elsewhere(self):
        self.put_file("keep/a.txt")
        self.add(os.path.join(os.path.realpath(self.p), "keep/a.txt"), "never")
        self.assertTrue(self.removes("keep/a.txt"))
        for k, files in enumerate(("~/elsewhere-made-up.txt", "C:/x/a.txt")):
            with self.subTest(files):
                self.assertIn("outside", self.add(files, "never", name="o%d" % k, code=1))

    def test_2_a_broken_checks_file_does_not_end_the_list(self):
        self.add("*.md", "never")
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), "{ broken")
        for args in (("locks.py",), ("doctor.py",), ("report.py",)):
            with self.subTest(args):
                r = self.run_py(*args)
                self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-900:])

    def test_3_question_marks_and_brackets_hold_a_delete(self):
        for k, (files, name) in enumerate((("page-?.html", "page-1.html"), ("notes-[0-9].md", "notes-4.md"),
                                           ("data[1].csv", "data1.csv"), ("src/[ab].py", "src/b.py"),
                                           ("src/[!a].py", "src/z.py"), ("v[QR].txt", "vQ.txt"))):
            self.put_file(name)
            with self.subTest(files):
                self.assertIn("Added as a check", self.add(files, "never", name="q%d" % k))
                self.assertTrue(self.removes(name))

    def test_4_a_new_file_under_a_folder_pattern(self):
        self.put_file("data/old.csv")
        said = self.add("data/*.csv")
        self.assertNotIn("in part", said)
        self.assertTrue(self.writes("data/new.csv"))
        self.assertTrue(self.refused("Bash", {"command": "echo '# TODO x' > data/other.csv"}))
        for name in ("data/.hid.csv", "data/sub/new.csv", "new.csv", "data/new.txt"):
            with self.subTest(name):
                self.assertFalse(self.writes(name))

    def test_4_stars_for_any_folders_and_no_file_yet(self):
        self.assertIn("Added as a check", self.add("src/**/*.ts"))
        for name in ("src/a.ts", "src/x/y/a.ts"):
            with self.subTest(name):
                self.assertTrue(self.writes(name))
        self.assertFalse(self.writes("lib/a.ts"))

    def test_4_removing_the_folder_of_a_two_star_pattern(self):
        self.put_file("src/a.py")
        self.put_file("lib/x/y/b.py")
        self.add("src/**/*.py", "never", name="d1")
        self.add("lib/**/*.py", "never", name="d2")
        for line in ("rm -rf src", "rm -rf lib", "rm lib/x/y/b.py"):
            with self.subTest(line):
                self.assertTrue(self.refused("Bash", {"command": line}))

    def test_5_brackets_are_said(self):
        self.put_file("page1.md")
        self.assertIn("brackets themselves", self.add("page[1].md"))
        self.assertIn("brackets themselves", self.add("[id].tsx", name="c2"))
        self.assertTrue(self.writes("i.tsx"))

    def test_6_a_slash_only_at_the_end_means_such_folders_everywhere(self):
        self.put_file("a/b.log/x.txt")
        self.assertIn("Added as a check", self.add("*.log/"))
        for name in ("a/b.log/x.txt", "c.log/new.txt", "d/e/f.log/g/h.txt"):
            with self.subTest(name):
                self.assertTrue(self.writes(name))
        self.assertFalse(self.writes("a/plain.log"))

    def test_ordinary_uses_still_pass(self):
        self.put_file("data/a.csv")
        self.put_file("bin/run.sh")
        self.put_file("src/app.py")
        self.put_file("notes.txt")
        self.add("data/*.csv", "never")
        self.add("/bin/run.sh", "never", name="c2")
        for line in ("rm notes.txt", "cat data/a.csv", "cp data/a.csv /tmp/copy.csv", "bash bin/run.sh", "rm -rf build",
                     "rm src/app.py", "git status", "ls /bin", "cat /etc/hosts", "echo done > out.txt"):
            with self.subTest(line):
                self.assertFalse(self.refused("Bash", {"command": line}))


del third
if __name__ == "__main__":
    unittest.main()
