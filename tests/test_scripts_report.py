"""report.py run by hand: a damaged log line, broken settings and a subfolder."""
import os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_claims as t  # noqa: E402

LOG = ('{"time":"2026-12-24T10:00:00","group":"gate","result":"block","text":"no reason","tried":"git push"}\n'
       '{"time":"x","group":"gate","result":"block","tried":"git push"}\n')


class Report(t.Base):
    def log(self):
        os.makedirs(os.path.join(self.p, ".rulestop", "log"), exist_ok=True)
        with open(os.path.join(self.p, ".rulestop", "log", "2026-12-24.jsonl"), "w") as f:
            f.write(LOG)

    def test_a_damaged_line_is_left_out(self):
        self.log()
        r = self.run_py("report.py", "--daily")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2026-12-24, the newest day", r.stdout)
        self.assertNotIn("to x", self.run_py("report.py").stdout)

    def test_broken_settings_are_said(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{bad")
        self.assertIn("enforcement.json cannot be read", self.run_py("report.py").stdout)

    def test_from_a_subfolder_the_project_log_is_read(self):
        self.log()
        sub = os.path.join(self.p, "sub")
        os.mkdir(sub)
        r = subprocess.run([sys.executable, os.path.join(t.S, "report.py")], cwd=sub,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=sub), capture_output=True, text=True)
        self.assertIn("git push", r.stdout)


if __name__ == "__main__":
    unittest.main()
