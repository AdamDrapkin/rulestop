"""Who made Grok Build's file is written in the file; two files are written together or not at all."""
import os, shutil, subprocess, sys, tempfile, unittest

from test_adapters import FILES, Tools
from test_claims import Base, ROOT
import test_seen_install_hooks as seen

GROK, CURSOR = FILES["grok"], FILES["cursor"]
# connect.py with one thing about the disk made false, so the case is the same for root
BROKEN = """import os, sys
sys.argv = ["connect.py"] + sys.argv[1:]
sys.path.insert(0, %r)
import connect, lib
%s
sys.exit(connect.main(sys.argv[1:]))
"""


class Mend(Tools, Base):
    def there(self, name, at=None):
        return os.path.exists(os.path.join(at or self.p, name))

    def git(self, *args, at=None):
        subprocess.run(["git", "-C", at or self.p, "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(args),
                       check=True, capture_output=True)

    def at(self, folder, *words):
        old, self.p = self.p, folder
        try:
            return self.connect(*words)
        finally:
            self.p = old

    def worktree(self):
        if not self.there(".git"):
            self.git("init", "-q")
        self.git("commit", "-qm", "i", "--allow-empty")
        other = os.path.join(tempfile.mkdtemp(), "w")
        self.addCleanup(shutil.rmtree, os.path.dirname(other), True)
        self.git("worktree", "add", "-q", other)
        return other

    def broken(self, change, *words):
        code = BROKEN % (os.path.join(ROOT, "scripts"), change)
        return subprocess.run([sys.executable, "-c", code] + list(words), capture_output=True, text=True,
                              cwd=self.p, env=dict(os.environ, CLAUDE_PROJECT_DIR=self.p))

    # 1: linked worktrees
    def test_1a_a_worktrees_cursor_never_takes_mains_own_grok(self):
        self.connect("grok")
        w = self.worktree()
        self.at(w, "cursor")
        self.connect("cursor", "--remove")
        self.assertTrue(self.there(GROK))

    def test_1b_mains_cursor_takes_its_own_grok_whatever_a_worktree_did(self):
        self.connect("cursor")
        w = self.worktree()
        self.at(w, "grok")
        self.connect("cursor", "--remove")
        self.assertFalse(self.there(GROK))
        self.at(w, "cursor", "--remove")
        self.assertTrue(self.there(GROK, w))

    def test_1c_cursor_in_both_folders(self):
        self.connect("cursor")
        w = self.worktree()
        self.at(w, "cursor")
        self.at(w, "cursor", "--remove")
        self.connect("cursor", "--remove")
        self.assertFalse(self.there(GROK))
        self.assertFalse(self.there(GROK, w))

    # 2: a clone
    def test_2_a_clone_takes_out_what_cursor_wrote(self):
        self.git("init", "-q")
        self.connect("cursor")
        self.git("add", "-A")
        self.git("commit", "-qm", "i")
        for first in ((), ("cursor",)):
            to = os.path.join(tempfile.mkdtemp(), "c")
            self.addCleanup(shutil.rmtree, os.path.dirname(to), True)
            self.git("clone", "-q", self.p, to)
            for word in first:
                self.at(to, word)
            self.at(to, "cursor", "--remove")
            self.assertFalse(self.there(GROK, to), first)
            self.assertFalse(self.there(CURSOR, to), first)

    def test_grok_after_cursor_is_the_persons_own_and_the_output_says_how_to_take_it_out(self):
        self.connect("cursor")
        self.connect("grok")
        self.connect("cursor")
        r = self.connect("cursor", "--remove")
        self.assertTrue(self.there(GROK))
        self.assertIn(GROK, r.stdout)
        self.assertIn("grok --remove", r.stdout)

    def test_the_marked_lines_still_check(self):
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.p)
        self.connect("cursor")
        self.assertIn(" grok pre from-cursor", self.get(GROK))
        self.assertIn("may not", seen.Fresh.hooked(self, "grok", "rm -rf .rulestop") or "")
        self.assertIsNone(seen.Fresh.hooked(self, "grok", "ls"))

    # 7: after --forget
    def test_7_a_grok_file_that_arrives_after_forget_stays(self):
        self.connect("grok")
        theirs = self.get(GROK)
        self.connect("grok", "--remove")
        self.connect("cursor")
        self.run_py("setup.py", "--forget")
        os.makedirs(os.path.dirname(os.path.join(self.p, GROK)), exist_ok=True)
        self.put(GROK, theirs)
        self.connect("cursor", "--remove")
        self.assertTrue(self.there(GROK))

    # 3: both files or neither
    def nothing_written(self, r):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("Nothing was changed", r.stdout)
        self.assertFalse(self.there(CURSOR))

    def test_3_grok_is_a_plain_file(self):
        for name in (".grok", ".grok/hooks"):
            shutil.rmtree(os.path.join(self.p, ".grok"), True)
            os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
            self.put(name, "x")
            self.nothing_written(self.connect("cursor"))
            os.remove(os.path.join(self.p, name))

    def test_3_the_wrong_shape(self):
        os.makedirs(os.path.dirname(os.path.join(self.p, GROK)))
        for text in ('{"hooks": [1]}', '{"hooks": {"PreToolUse": 5}}'):
            self.put(GROK, text)
            self.nothing_written(self.connect("cursor"))
            self.assertEqual(self.get(GROK), text)

    def test_3_cannot_be_written(self):
        self.nothing_written(self.broken(
            "real = os.access\nos.access = lambda p, m, **k: False if '.grok' in str(p) else real(p, m, **k)\nos.makedirs(os.path.join(os.getcwd(), '.grok', 'hooks'), exist_ok=True)",
            "cursor"))

    FAIL = ("real = lib.write_whole\ndef no(p, *a, **k):\n"
            "    if str(p).replace(os.sep, '/').endswith('rulestop.json'): raise OSError(28, 'no space')\n"
            "    return real(p, *a, **k)\nlib.write_whole = no")

    def test_3_the_second_write_fails(self):
        r = self.broken(self.FAIL, "cursor")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Connected now: .cursor/hooks.json", r.stdout)
        self.assertIn("NOT connected: " + GROK, r.stdout)

    def test_3_the_second_removal_fails(self):
        self.connect("cursor")
        r = self.broken("real = os.remove\ndef no(p):\n    if str(p).endswith('rulestop.json'): raise OSError(13, 'denied')\n"
                        "    return real(p)\nos.remove = no", "cursor", "--remove")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Taken out: .cursor/hooks.json", r.stdout)
        self.assertIn("STILL connected: " + GROK, r.stdout)

    # 6: the doctor
    ONLY = "its terminal (the command grok) runs no check"

    def test_6_quiet_after_a_deliberate_grok_remove(self):
        self.connect("cursor")
        self.connect("grok", "--remove")
        self.assertNotIn(self.ONLY, self.run_py("doctor.py").stdout)
        self.connect("cursor")                  # connected again, then lost: it speaks again
        os.remove(os.path.join(self.p, GROK))
        self.assertIn(self.ONLY, self.run_py("doctor.py").stdout)

    def test_6_the_persons_own_adapter_is_not_ours(self):
        os.makedirs(os.path.join(self.p, ".cursor"))
        self.put(CURSOR, '{"version": 1, "hooks": {"stop": [{"command": "python3 my_adapt.py"}]}}')
        out = self.run_py("doctor.py").stdout
        self.assertNotIn(self.ONLY, out)
        self.assertNotIn("Other tool: cursor", out)


if __name__ == "__main__":
    unittest.main()
