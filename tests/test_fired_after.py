"""The doctor still says a check ran after the action it checked has finished."""
import json, os, subprocess, sys, tempfile, unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


class FiredAfter(unittest.TestCase):
    def test_a_finished_command_is_still_seen(self):
        home, project = tempfile.mkdtemp(), tempfile.mkdtemp()
        env = dict(os.environ, HOME=home, CLAUDE_PROJECT_DIR=project)
        env.pop("CLAUDE_CONFIG_DIR", None)
        env.pop("RULESTOP_MEMORY", None)

        def run(script, data=None):
            return subprocess.run([sys.executable, os.path.join(SCRIPTS, script)], cwd=project, env=env, timeout=60,
                                  input=json.dumps(data) if data else "", capture_output=True, text=True).stdout

        run("setup.py")
        call = {"tool_name": "Bash", "tool_input": {"command": "ls"}, "tool_use_id": "t1", "cwd": project,
                "session_id": "s"}
        run("guard.py", dict(call, hook_event_name="PreToolUse"))
        run("guard.py", dict(call, hook_event_name="PostToolUse"))
        self.assertIn("Fired: yes", run("doctor.py"))


if __name__ == "__main__":
    unittest.main()
