"""Disk care: the pack is off at the start, and its program lists and removes nothing."""
import contextlib, io, os, subprocess, sys, unittest

from test_keep import HERE, ROOT, LATER, Made, care, WINDOWS

import packs

PROGRAM = os.path.join(HERE, "care.py")
# The program as a person runs it, with the clock moved on, so that what was just made counts as old.
RUN = """import io, runpy, sys, time
real, on, tty = time.time, float(sys.argv.pop(1)), sys.argv.pop(1) == "tty"
time.time = lambda: real() + on
class Keys(io.StringIO):
    def isatty(self): return tty
sys.stdin = Keys()
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class Run(Made):
    def program(self, *args, later=LATER, tty=True, agent=False):
        env = {k: v for k, v in self.env.items() if k != "CLAUDECODE"}
        if agent:
            env["CLAUDECODE"] = "1"
        return subprocess.run([sys.executable, "-B", "-c", RUN, str(later), "tty" if tty else "no", PROGRAM] + list(args),
                              cwd=self.p, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)


class Lists(Run):
    def test_off_at_the_start(self):
        self.assertIn("disk-care", packs.names())
        self.assertNotIn("disk-care", packs.on())

    def test_a_long_kept_list_is_told_by_reason(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            care.show([], [("/made-up/%d" % i, "it has unsaved or ignored files, for example %d.txt" % i) for i in range(40)]
                      + [("/made-up/locked", "it is locked")])
        said = out.getvalue()
        self.assertLess(len(said.splitlines()), 12, said)
        self.assertIn("40 because it has unsaved or ignored files", said)
        self.assertIn("/made-up/locked", said)
        self.assertIn("41 kept", said)
        self.assertIn("list --all", said)

    def test_the_list_says_what_how_much_and_why_and_removes_nothing(self):
        done, new, old = self.copy("done"), self.copy("new"), self.left("session-1")
        self.write(os.path.join(new, "draft.txt"))
        r = self.program()
        self.assertEqual(r.returncode, 0, r.stderr)
        may, kept = r.stdout.split("Kept:")
        for words in (done, "joined into main", "KB"):
            self.assertIn(words, may)
        if WINDOWS:                              # no temp folder there, and no command to remove anything
            self.assertNotIn(old, r.stdout)
            self.assertIn("so nothing can be removed", r.stdout)
            self.assertNotRegex(r.stdout, r" remove [0-9a-f]{10}")
        else:
            for words in (old, "unchanged for over 24 hours"):
                self.assertIn(words, may)
        self.assertNotIn(new, may)
        self.assertIn("%s: it has unsaved" % new, kept)
        for path in (done, new, old):
            self.assertTrue(os.path.isdir(path), path)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
