"""ports.py names the word it cannot use and never ends with a traceback."""
import os, subprocess, sys, unittest

PORTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "ports.py")


class Ports(unittest.TestCase):
    def test_wrong_words(self):
        for word in ("abc", "\u00b2", "70000"):
            r = subprocess.run([sys.executable, "-B", PORTS, word], capture_output=True, text=True, encoding="utf-8",
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("is not a port number", r.stdout)


if __name__ == "__main__":
    unittest.main()
