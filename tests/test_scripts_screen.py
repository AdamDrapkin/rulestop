"""screen.py does what its help says, and says so plainly when it cannot."""
import os, subprocess, sys, unittest

from test_claims import ROOT


def run(*args):
    return subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "screen.py")] + list(args),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)


class Words(unittest.TestCase):
    def test_a_wrong_word_is_refused(self):
        for args in (("bogus",), ("--colour",), ("--width", "40", "more")):
            r = run(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("not an option", r.stdout)

    def test_width_needs_a_number(self):
        for args in (("--width",), ("--width", "abc")):
            r = run(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("--width needs a number", r.stdout)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
