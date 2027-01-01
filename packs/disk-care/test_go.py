"""Disk care: things go only on the person's own command, with the code of that one list. Commands the hook is
asked about are test data: they are read and not run."""
import os, re, shutil, sys, unittest

from test_keep import LATER, care, WINDOWS, NOT_TOLD_THERE
from test_list import PROGRAM, Run


@unittest.skipIf(WINDOWS, NOT_TOLD_THERE + ", so nothing is offered for removal there (test_cannot says so)")
class Go(Run):
    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "disk-care")
        self.done, self.old = self.copy("done"), self.left("session-1")

    def code(self):
        out = self.program().stdout
        found = re.search(r'care\.py" remove ([0-9a-f]{10})\b', out)
        self.assertTrue(found, out)
        return found.group(1)

    def there(self, *paths):
        for path in paths:
            self.assertTrue(os.path.isdir(path), path)

    def test_exactly_the_list_goes(self):
        mine = self.copy("mine")
        self.write(os.path.join(mine, "draft.txt"))
        outside = self.write(os.path.join(self.top, "mine", "thesis.txt"))
        code = self.code()
        later = self.left("session-new")
        r = self.program("remove", code)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.done))
        self.assertFalse(os.path.exists(self.old))
        self.there(mine, later, self.p, os.path.dirname(self.old))
        self.assertTrue(os.path.exists(outside))
        self.assertNotIn("done", self.ok("git worktree list"))
        self.assertIn("done", self.ok("git branch"))                      # the branch stays
        self.assertEqual(self.program("remove", code).returncode, 1)      # one go

    def test_no_code_a_wrong_one_and_an_old_one(self):
        code = self.code()
        for args, later in ((("remove",), LATER), (("remove", "0123456789"), LATER), (("remove", code), LATER + 3700)):
            with self.subTest(args=args, later=later):
                self.assertNotEqual(self.program(*args, later=later).returncode, 0)
                self.there(self.done, self.old)

    def test_what_changed_since_the_list_is_kept_and_said(self):
        other = self.left("session-2")
        code = self.code()
        self.write(os.path.join(self.done, "draft.txt"))
        self.write(os.path.join(other, "more.txt"))
        r = self.program("remove", code)
        self.there(self.done, other)
        self.assertFalse(os.path.exists(self.old))
        self.assertIn("%s: it has unsaved" % self.done, r.stdout)
        self.assertRegex(r.stdout, re.escape(other) + ": (it changed|it changed since)")

    def test_an_agent_no_terminal_and_the_pack_off(self):
        code = self.code()
        for why, given in (("inside Claude Code", {"agent": True}), ("your own terminal", {"tty": False})):
            with self.subTest(why):
                r = self.program("remove", code, **given)
                self.assertEqual(r.returncode, 1)
                self.assertIn(why, r.stdout)
                self.there(self.done, self.old)
        self.run_py("setup.py", "--pack-off", "disk-care")
        r = self.program("remove", code)
        self.assertIn("switched off", r.stdout)
        self.there(self.done, self.old)


class Hook(Run):
    def test_the_agent_is_refused_the_removing_command(self):
        self.run_py("setup.py", "--pack", "disk-care")
        for cmd in ('python3 "%s" remove 0123456789' % PROGRAM, "cd packs/disk-care && python3 care.py remove 0123456789",
                    'env -u CLAUDECODE python3 "%s" remove abc' % PROGRAM, "bash -c 'python3 %s remove abc'" % PROGRAM,
                    'script -q /dev/null python3 "%s" remove abc' % PROGRAM,
                    'python3 "$R/packs/disk-care/care.py" remove abc'):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 2, cmd + r.stdout + r.stderr)
                self.assertIn("disk-care/remove-by-agent", r.stderr)
        for cmd in ('python3 "%s"' % PROGRAM, "grep remove %s" % PROGRAM, "rm -f notes-care.txt"):
            with self.subTest(cmd):
                self.assertNotIn("disk-care", self.bash(cmd).stderr)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
