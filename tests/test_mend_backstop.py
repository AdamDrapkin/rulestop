"""When the check itself breaks, a plain deploy is still refused."""
import json, os, shutil, subprocess, sys, tempfile, unittest

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


class BrokenCheckDeploys(unittest.TestCase):
    def setUp(self):
        self.p = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.p, ".rulestop"))
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{}")
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.p, RULESTOP_CHECK_SECONDS="0.001",
                        RULESTOP_MEMORY=tempfile.mkdtemp())

    def stalled(self, cmd):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": cmd}}
        r = subprocess.run([sys.executable, "-B", S + "/backstop.py"], cwd=self.p, input=json.dumps(d),
                           capture_output=True, text=True, env=self.env)
        return r.returncode == 2 or '"deny"' in r.stdout

    def test_plain_deploys_are_refused(self):
        for cmd in ("vercel", "npx vercel", "bunx vercel", "cd web && vercel", "vercel;", "sh deploy.sh",
                    "bash scripts/deploy.sh", "./deploy.sh", "npm test && ./scripts/publish-site.sh prod",
                    "zsh release.sh"):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.stalled(cmd))

    def test_no_shell_line_passes_without_an_answer(self):
        for cmd in ("ls", "cat deploy.sh", "vercel ls", "git log --oneline", "head -5 deploy.sh"):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.stalled(cmd))

    def test_what_could_change_waits_for_an_answer(self):
        """No answer in time: nothing that could change or send something goes on unchecked."""
        for cmd in ("sh build.sh", "bash test.sh", "./run.sh", "npm install vercel", "vim release.sh", "git add deploy.sh",
                    "chmod +x deploy.sh", "python3 app.py", "sh tests.sh", "npm run build", "bash -n deploy.sh"):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.stalled(cmd))


if __name__ == "__main__":
    unittest.main()
