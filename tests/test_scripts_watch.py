"""scripts/watch.py --once: a look that failed does not end as if it had gone well."""
import os, subprocess, sys, unittest

from test_watch import Watch as Base
from test_claims import S


class Failed(Base):
    def code(self):
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"}
        return subprocess.run([sys.executable, "-B", os.path.join(S, "watch.py"), "--once", "--project", self.p],
                              cwd=self.top, env=env, capture_output=True, text=True, timeout=30)

    def test_a_command_that_ends_with_an_error_ends_with_one(self):
        self.command(command='"%s" -c "raise SystemExit(3)"' % sys.executable.replace("\\", "/"))
        r = self.code()
        self.assertIn("code 3", r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_a_command_that_cannot_start_ends_with_one(self):
        self.command(command=os.path.join(self.top, "no-such-program").replace("\\", "/"))
        r = self.code()
        self.assertIn("did not work", r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout)


del Base

if __name__ == "__main__":
    unittest.main()
