"""Failed turns, sessions that end with work open, and the list of helpers."""
import json, os, unittest

from test_claims import Base


class Events(Base):
    def tell(self, event, **d):
        d = dict({"hook_event_name": event, "session_id": "s1", "cwd": self.p}, **d)
        r = self.run_py("events.py", stdin=json.dumps(d))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def page(self, script, *args):
        r = self.run_py(script, *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def commit(self):
        self.sh("git add -A . && git commit -qm two")

    def test_a_failed_turn_is_kept_and_shown(self):
        self.tell("StopFailure", error="rate_limit", error_details="429 Too Many Requests")
        for script in ("now.py", "report.py"):
            self.assertIn("rate_limit", self.page(script), script)

    def test_a_session_that_ends_with_work_open(self):
        self.commit()
        self.put("half.txt", "x")
        self.tell("SessionEnd", reason="prompt_input_exit")
        for script in ("now.py", "report.py"):
            self.assertIn("1 file not committed", self.page(script), script)

    def test_a_session_that_ends_with_nothing_open_says_nothing(self):
        self.commit()
        self.tell("SessionEnd", reason="other")
        self.assertNotIn("ended", self.page("now.py") + self.page("report.py"))

    def test_helpers_with_task_start_end_result(self):
        self.tell("SubagentStart", agent_id="a1", agent_type="checker")
        self.tell("SubagentStart", agent_id="a2", agent_type="builder")
        self.tell("PostToolUse", tool_name="Agent", tool_input={"description": "Read the diff"},
                  tool_response={"agentId": "a1", "status": "async_launched"})
        self.tell("SubagentStop", agent_id="a2", agent_type="builder", last_assistant_message="Built it.\nMore.")
        self.tell("SubagentStop", agent_id="inner", agent_type="", last_assistant_message="never started")
        now = self.page("now.py")
        self.assertIn("Helpers running", now)
        self.assertRegex(now, r"checker, since \d\d:\d\d: Read the diff")
        self.assertNotIn("builder, since", now)
        listed = self.page("events.py", "list")
        self.assertRegex(listed, r"builder.*ended \d\d:\d\d: Built it\.")
        self.assertIn("still running", listed)
        self.assertNotIn("never started", listed)
        self.tell("SessionEnd", reason="other")
        self.assertNotIn("Helpers running", self.page("now.py"))
        self.assertIn("no end heard", self.page("events.py", "list"))

    def test_no_key_is_kept(self):
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        self.tell("SubagentStart", agent_id="a1", agent_type="checker")
        self.tell("SubagentStop", agent_id="a1", agent_type="checker", last_assistant_message="Key: " + key)
        self.tell("StopFailure", error="unknown", error_details=key)
        self.assertNotIn(key, self.page("events.py", "list") + self.page("report.py"))


if __name__ == "__main__":
    unittest.main()
