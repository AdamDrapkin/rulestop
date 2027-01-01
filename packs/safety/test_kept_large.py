"""The keep-list past what it reads: an archive over 20 MB and a loop over more than 200 names are asked about. Archives and files are made here; no command is run."""
import json, os, subprocess, sys, tarfile, unittest, zipfile

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))
for folder_ in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tests")):
    sys.path.insert(0, folder_)
from test_claims import Base, S  # noqa: E402

MANY = " ".join("n%d.txt" % i for i in range(250))


class Large(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        for folder_ in ("old", "build", "src"):
            os.makedirs(os.path.join(self.p, folder_))
        self.put("old/keep.txt", "kept\n")
        self.put("src/m.py", "x\n")
        for args in (("--pack", "safety"), ("--archive-first", "old")):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        blank = os.path.join(self.top, "blank")
        with open(blank, "wb") as f:
            f.write(os.urandom(21000000))
        with zipfile.ZipFile(os.path.join(self.p, "big.zip"), "w") as z:
            z.write(blank, "blank")
            z.writestr("keep.txt", "zipped\n")
        with zipfile.ZipFile(os.path.join(self.p, "other.zip"), "w") as z:
            z.write(blank, "blank")
            z.writestr("x.txt", "zipped\n")
        with tarfile.open(os.path.join(self.p, "big.tar"), "w") as t:
            t.add(blank, "blank")
        for name, many in (("many.zip", ["n%d" % i for i in range(5001)] + ["keep.txt"]),
                           ("fine.zip", ["pages/n%d" % i for i in range(5001)])):
            with zipfile.ZipFile(os.path.join(self.p, name), "w") as z:
                for n in many:
                    z.writestr(n, "")

    def asked(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("Rulestop asks you", r.stderr)

    def passes(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_an_archive_past_what_is_read_is_asked_about(self):
        self.asked(["unzip -o big.zip -d old", "unzip -o many.zip -d old", "tar -xf big.tar -C old",
                    "cd old && unzip -o ../big.zip"])

    def test_a_loop_past_what_is_read_is_asked_about(self):
        self.asked(["for f in %s old/keep.txt; do rm \"$f\"; done" % MANY,
                    "for f in %s old/keep.txt; do : > $f; done" % MANY,
                    "for f in %s old/keep.txt\ndo\n  rm ${f}\ndone" % MANY])

    def test_ordinary_actions_pass(self):
        os.makedirs(os.path.join(self.p, "logs"))
        for i in range(260):
            self.put("logs/%d.log" % i, "x\n")
        self.passes(["unzip -l big.zip", "unzip big.zip -d build", "unzip -o big.zip -d build", "unzip -o other.zip -d build",
                     "unzip -o other.zip -d old", "unzip -o fine.zip -d old", "tar -tf big.tar", "tar -xf big.tar -C build",
                     "tar -xkf big.tar -C build", "tar -czf out.tar.gz src", "zip -r out.zip src",
                     "for f in %s; do rm \\\"$f\\\"; done" % MANY, "for f in %s; do echo $f; done" % MANY,
                     "for f in %s old/keep.txt; do cat $f; done" % MANY, "for f in %s old/keep.txt; do cp $f build; done" % MANY,
                     "for f in logs/*.log; do rm $f; done", "for f in $(ls logs); do rm logs/$f; done",
                     "for f in {1..300}; do touch build/$f; done", "for f in a b c; do rm $f; done",
                     "for f in src/*.py; do wc -l $f; done", "for f in $(ls old); do cat old/$f; done", "ls -R",
                     "git status"])


class Many(Base):
    """A command over many files starts git a few times, not once for each file: one start for each of 260 files would
    take too long for the check."""
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        os.makedirs(os.path.join(self.p, "logs"))
        os.makedirs(os.path.join(self.p, "kept"))
        for i in range(260):
            self.put("logs/%d.log" % i, "x\n")
        self.put("logs/caf\u00e9.log", "x\n")
        self.sh("git add -A && git commit -qm logs")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["safety"]["archive_first"] = ["kept"]
        self.put(path, json.dumps(d))

    def starts(self, cmd):
        """How often the check starts git for this command."""
        code = ("import sys, json, subprocess; sys.path.insert(0, sys.argv[1]); n = [0]; was = subprocess.Popen.__init__\n"
                "def init(self, args, *a, **k):\n"
                "    n[0] += 1 if isinstance(args, list) and args[0] == 'git' else 0\n"
                "    was(self, args, *a, **k)\n"
                "subprocess.Popen.__init__ = init\n"
                "import atexit; atexit.register(lambda: print('STARTS', n[0], file=sys.stderr))\n"
                "import runpy; sys.argv = [sys.argv[1] + '/guard.py']; runpy.run_path(sys.argv[0], run_name='__main__')\n")
        r = subprocess.run([sys.executable, "-B", "-c", code, S], cwd=self.p, env=self.env, capture_output=True, text=True, encoding="utf-8",
                           input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p, "tool_name": "Bash",
                                             "tool_input": {"command": cmd}}))
        self.assertIn("STARTS", r.stderr)
        return int(r.stderr.split("STARTS")[1].split()[0])

    def test_few_starts_of_git(self):
        for cmd in ("for f in logs/*.log; do rm $f; done", "rm logs/*.log"):
            self.assertAllowed(self.bash(cmd))
            self.assertLess(self.starts(cmd), 80, cmd)

    def test_a_changed_file_far_down_is_seen(self):
        # the loop: the first 200 names are read, and past them the person is asked
        for name, looped in (("250.log", 2), ("0.log", 2), ("99.log", 3), ("caf\u00e9.log", 3)):
            self.put("logs/" + name, "changed\n")
            for cmd, want in (("for f in logs/*.log; do rm $f; done", looped), ("rm logs/*.log", 2)):
                with self.subTest(name=name, cmd=cmd):
                    r = self.bash(cmd)
                    self.assertEqual(r.returncode, want, r.stdout + r.stderr)
                    self.assertIn("not committed" if want == 3 else "wipe-work", r.stdout + r.stderr)
            self.sh("git checkout -q -- logs")

    def test_a_kept_file_far_down_is_seen(self):
        self.put("kept/one.txt", "x\n")
        for cmd, want in (("for f in logs/*.log kept/one.txt; do rm $f; done", 3), ("rm logs/*.log kept/one.txt", 2), ("rm -r logs kept", 2)):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, want, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
