"""Small faults a new user meets first: each test failed before its mend."""
import os, subprocess, sys, tempfile, unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


class SmallFaults(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.project = os.path.join(box.name, "project")
        home = os.path.join(box.name, "home")
        os.makedirs(self.project)
        os.makedirs(home)
        self.env = dict(os.environ, HOME=home, USERPROFILE=home, CLAUDE_PROJECT_DIR=self.project)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True, env=self.env)

    def run_script(self, name, *words):
        return subprocess.run([sys.executable, "-B", os.path.join(SCRIPTS, name)] + list(words), cwd=self.project,
                              env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)

    def test_doctor_piped_into_a_reader_that_stops_early(self):
        p = subprocess.Popen([sys.executable, "-B", os.path.join(SCRIPTS, "doctor.py")], cwd=self.project,
                             env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
        p.stdout.close()                       # as `| head` does once it has its lines
        said = p.stderr.read().decode("utf-8", "replace")
        p.stderr.close()
        p.wait(timeout=120)
        self.assertNotIn("Traceback", said)
        self.assertNotIn("BrokenPipe", said)

    def test_a_negative_time_limit_is_refused_and_zero_is_not(self):
        bad = self.run_script("lookback.py", "--seconds", "-1")
        self.assertEqual(bad.returncode, 2, bad.stdout)
        self.assertIn("--seconds", bad.stderr)
        self.assertEqual(self.run_script("lookback.py", "--seconds", "0").returncode, 0)

    def test_start_run_again_says_the_settings_cannot_be_read(self):
        words = ("--decide", "--what", "a", "--for", "b", "--never", "c", "--proof", "d", "--cost", "e")
        self.assertEqual(self.run_script("start.py", *words).returncode, 0)
        fine = self.run_script("start.py")
        self.assertNotIn("cannot be read", fine.stdout)
        with open(os.path.join(self.project, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{bad")
        again = self.run_script("start.py")
        self.assertIn("cannot be read", again.stdout)
        self.assertIn("enforcement.json", again.stdout)


if __name__ == "__main__":
    unittest.main()
