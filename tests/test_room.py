"""The check keeps what goes to and from guard.py in files. A temp folder that is full or may not be written must not
leave the check broken: .rulestop takes its place, and the temp folder takes .rulestop's (backstop.room)."""
import json, os, subprocess, sys, time, unittest

from test_claims import S, Base

# a folder named in SHUT ("temp", "rulestop", or both) is full: a file can be made in it, but nothing written
FULL = """import errno, os, tempfile
_made = tempfile.TemporaryFile
def TemporaryFile(*args, **kw):
    f = _made(*args, **kw)
    where = "rulestop" if os.path.basename(str(kw.get("dir") or "")) == ".rulestop" else "temp"
    if where not in os.environ.get("SHUT", ""):
        return f
    def write(data):
        raise OSError(errno.ENOSPC, "No space left on device")
    f.write = write
    return f
tempfile.TemporaryFile = TemporaryFile
"""
KEY = "-----BEGIN " + "OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ\n"

# what people do all day: each must pass, and without a warning, whichever folder is full
ORDINARY = [("Bash", {"command": c}) for c in (
    "ls", "ls -la", "pwd", "cat notes.txt", "head -5 notes.txt", "tail -5 notes.txt", "wc -l notes.txt",
    "grep -n hello notes.txt", "find . -name '*.txt'", "git status", "git log --oneline", "git diff", "git add notes.txt",
    "git commit -m two", "git branch", "mkdir -p build", "touch build/a", "echo hello", "python3 --version",
    "sort notes.txt | uniq", "date", "du -sh .")]
ORDINARY += [("Read", {"file_path": "notes.txt"}), ("Grep", {"pattern": "hello"}), ("Glob", {"pattern": "*.txt"}),
             ("Write", {"file_path": "new.txt", "content": "hello\n" * 40000})]


class Room(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        for name, text in (("notes.txt", "hello\n"), ("id_made_up", KEY)):
            with open(os.path.join(self.p, name), "w", encoding="utf-8") as f:
                f.write(text)
        site = os.path.join(self.top, "site")
        os.mkdir(site)
        with open(os.path.join(site, "sitecustomize.py"), "w", encoding="utf-8") as f:
            f.write(FULL)
        self.env["PYTHONPATH"] = site

    def pre(self, tool, ti, shut="", script="backstop.py", args=()):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti,
             "permission_mode": "default"}
        return subprocess.run([sys.executable, "-B", os.path.join(S, script)] + list(args), cwd=self.p,
                              env=dict(self.env, SHUT=shut), input=json.dumps(d), capture_output=True, text=True,
                              timeout=30)

    def held(self, r):
        return r.returncode == 2 or '"deny"' in r.stdout or '"ask"' in r.stdout

    def left(self):
        return sorted(os.listdir(os.path.join(self.p, ".rulestop")))

    def test_a_key_read_is_refused_with_the_temp_folder_full(self):
        for shut in ("", "temp", "rulestop"):
            r = self.pre("Bash", {"command": "cat id_made_up"}, shut)
            self.assertTrue(self.held(r), (shut, r.returncode, r.stdout, r.stderr))
            self.assertNotIn("check broke", r.stdout + r.stderr, shut)

    def test_it_is_refused_through_adapt_too(self):
        r = self.pre("Bash", {"command": "cat id_made_up"}, "temp", "adapt.py", ["codex", "pre", "--project", self.p])
        self.assertIn('"deny"', r.stdout, r.stderr)
        self.assertNotIn("check broke", r.stdout)

    def test_a_temp_folder_that_cannot_be_written(self):
        with open(os.path.join(self.top, "site", "sitecustomize.py"), "a", encoding="utf-8") as f:
            f.write("\ntempfile.tempdir = __file__\n")            # a file, so nothing can be made in it
        r = self.pre("Bash", {"command": "cat id_made_up"})
        self.assertTrue(self.held(r), (r.returncode, r.stdout, r.stderr))
        self.assertNotIn("check broke", r.stdout + r.stderr)

    def test_no_file_is_left(self):
        before = self.left()
        self.pre("Bash", {"command": "ls"})
        after = self.left()
        self.pre("Bash", {"command": "ls"}, "temp")
        self.assertEqual(self.left(), after)
        self.assertLessEqual(set(after) - set(before), {"log.jsonl", "state", "sessions"})

    def test_ordinary_work_passes_with_either_folder_full(self):
        for shut in ("temp", "rulestop"):
            for tool, ti in ORDINARY:
                r = self.pre(tool, ti, shut)
                self.assertFalse(self.held(r), (shut, tool, str(ti)[:80], r.stdout, r.stderr))
                self.assertNotIn("check broke", r.stdout, (shut, tool))

    def test_with_both_full_it_says_what_is_wrong_and_what_to_do(self):
        for tool, ti, code in (("Bash", {"command": "rm -rf build"}, 2), ("Bash", {"command": "git push"}, 2),
                               ("Read", {"file_path": "id_rsa"}, 2), ("Bash", {"command": "cat id_made_up"}, 0)):
            r = self.pre(tool, ti, "temp rulestop")
            said = r.stderr + r.stdout
            self.assertEqual(r.returncode, code, (tool, ti, said))
            self.assertIn("could not write its working files", said)
            self.assertIn("free some disk space", said)
        self.assertIn("This action was not checked", said)


if __name__ == "__main__":
    unittest.main()
