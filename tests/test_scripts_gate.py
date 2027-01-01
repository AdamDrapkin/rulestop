"""gate.sh and gate.py, run by hand: what it says when it cannot do its job, and when the settings are broken."""
import os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_claims as t  # noqa: E402


class Gate(t.Base):
    def gate(self, *args):
        return self.run_py("gate.py", *args)

    def test_a_wrong_word_is_named(self):
        r = self.gate("commit", "a good reason")
        self.assertEqual(r.returncode, 2)
        self.assertIn('"commit" is not merge, push or deploy', r.stderr)
        self.assertIn("usage: gate.sh", r.stderr)

    def test_a_reason_that_is_too_short_is_said(self):
        r = self.gate("push", "x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("reason", r.stderr.split("usage:")[0])

    def test_broken_settings_are_said_beside_the_logged_reason(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{bad")
        r = self.gate("push", "try with broken settings")
        self.assertIn("enforcement.json cannot be read", r.stdout + r.stderr)
        self.assertNotIn("It covers one push", r.stdout)

    def test_a_log_that_cannot_be_written_is_said_without_a_traceback(self):
        os.mkdir(os.path.join(self.p, ".rulestop", "gate-log.tsv"))
        r = self.gate("push", "try with no log")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("was not written", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
