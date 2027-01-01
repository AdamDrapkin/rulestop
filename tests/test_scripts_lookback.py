"""scripts/lookback.py --out: why nothing was written is said in words."""
import os, subprocess, sys, tempfile, unittest

from test_claims import S


class Out(unittest.TestCase):
    def run_it(self, out):
        top = tempfile.mkdtemp()
        with open(os.path.join(top, "have.txt"), "w") as f:
            f.write("mine\n")
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "lookback.py"), "--out", out], cwd=top,
                           env=dict(os.environ, CLAUDE_CONFIG_DIR=os.path.join(top, "claude"), CLAUDE_PROJECT_DIR=top),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        with open(os.path.join(top, "have.txt")) as f:
            self.assertEqual(f.read(), "mine\n")
        return r.stdout

    def test_a_file_that_is_there(self):
        self.assertIn("a file of that name is there already", self.run_it("have.txt"))

    def test_a_folder_that_is_not_there(self):
        self.assertIn("the folder it would go in is not there", self.run_it(os.path.join("no", "new.txt")))


if __name__ == "__main__":
    unittest.main()
