"""scripts/relay.py status and stop only look: in a folder no relay ran in they write nothing."""
import os, subprocess, sys, tempfile, unittest

from test_claims import S


class Looking(unittest.TestCase):
    def test_nothing_is_made_in_an_empty_folder(self):
        for word in ("status", "stop"):
            top = tempfile.mkdtemp()
            r = subprocess.run([sys.executable, "-B", os.path.join(S, "relay.py"), word], cwd=top,
                               env=dict(os.environ, CLAUDE_PROJECT_DIR=top), capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, r.stdout), (0, "No relay is running here.\n"), r.stderr)
            self.assertEqual(os.listdir(top), [], word)


if __name__ == "__main__":
    unittest.main()
