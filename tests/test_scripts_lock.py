"""scripts/lock.py: --help says what each option does, and a name that is not set is not passed over in silence."""
import os, subprocess, sys, tempfile, unittest

from test_claims import S


def lock(*args, **env):
    top = tempfile.mkdtemp()
    return subprocess.run([sys.executable, "-B", os.path.join(S, "lock.py")] + list(args), cwd=top,
                          env=dict({k: v for k, v in os.environ.items() if k != "NOT_SET_NAME"}, **env),
                          capture_output=True, text=True, timeout=60)


class Said(unittest.TestCase):
    def test_help_says_what_each_option_does(self):
        out = " ".join(lock("--help").stdout.split())
        for words in ("one more address the tool may reach", "pass this environment variable in",
                      "the tool sees a stand-in value", "may be read, never written"):
            self.assertIn(words, out)

    @unittest.skipIf(os.name == "nt", "there is no lock on Windows")
    def test_a_name_that_is_not_set_is_said(self):
        for flag in ("--env", "--mask"):
            r = lock(flag, "NOT_SET_NAME", "--", "claude")
            self.assertIn("NOT_SET_NAME is not set in this terminal", r.stdout)
            self.assertEqual(r.returncode, 2)      # an empty folder: nothing is started


if __name__ == "__main__":
    unittest.main()
