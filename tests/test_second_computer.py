"""A project set up on one computer and cloned on another: the checks hold there at once, the project's own command
is not run without a yes given there, and the person is told once what to run."""
import json, os, subprocess, sys, unittest

from test_claims import S, Base


class SecondComputer(Base):
    def clone(self, command=None):
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        if command:
            c["test_command"] = command
        with open(path, "w", encoding="utf-8") as f:
            json.dump(c, f)
        self.sh("git add -A && git commit -qm s")
        self.b = os.path.join(self.top, "b")
        self.sh('git clone -q . "%s"' % self.b.replace("\\", "/"))
        self.env = dict(self.env, CLAUDE_PROJECT_DIR=self.b, RULESTOP_MEMORY=os.path.join(self.top, "memory-b"))

    def call(self, command):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.b, "tool_name": "Bash",
             "tool_input": {"command": command}, "permission_mode": "default"}
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "guard.py")], cwd=self.b, env=self.env,
                           input=json.dumps(d), capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_told_once_what_to_run_and_the_checks_hold(self):
        self.clone("echo ran > marker.txt")
        first = json.loads(self.call("ls"))["systemMessage"]
        self.assertIn("echo ran > marker.txt", first)
        self.assertIn("--approve-command", first)
        self.assertEqual(self.call("ls"), "")
        self.assertIn('"deny"', self.call("git push origin main"))
        self.assertFalse(os.path.exists(os.path.join(self.b, "marker.txt")))

    def test_a_project_with_no_command_of_its_own_says_nothing(self):
        self.clone()
        self.assertEqual(self.call("ls"), "")
        self.assertIn('"deny"', self.call("git push origin main"))


if __name__ == "__main__":
    import unittest
    unittest.main()
