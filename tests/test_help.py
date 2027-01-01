"""--help, -h or an option a script does not know changes nothing."""
import os

from test_claims import Base

QUIET = ("--help", "-h")


class Help(Base):
    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.p) for d, _, fs in os.walk(self.p) for f in fs)

    def test_setup_help_changes_nothing(self):
        before = self.files()
        for args in (["--help"], ["-h"], ["--git-hooks", "--help"]):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("--git-hooks", r.stdout)
            self.assertEqual(self.files(), before, args)

    def test_setup_unknown_option_names_itself(self):
        before = self.files()
        for args in (["--git-hook"], ["banana"], ["--pack", "safety", "--quiet"]):
            r = self.run_py("setup.py", *args)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertIn(args[-1], r.stdout)
            self.assertIn("--git-hooks", r.stdout)
            self.assertEqual(self.files(), before, args)

    def test_other_scripts(self):
        before = self.files()
        for args in (["connect.py", "codex", "--help"], ["connect.py", "codex", "--remve"], ["organize.py", "undo", "--help"],
                     ["organize.py", "plan", "--dry"], ["organize.py", "apply", "--help"], ["gate.py", "merge", "--help"]):
            r = self.run_py(*args)
            self.assertEqual(r.returncode == 0, args[-1] in QUIET, "%s: %s%s" % (args, r.stdout, r.stderr))
            self.assertEqual(self.files(), before, args)


if __name__ == "__main__":
    import unittest
    unittest.main()
