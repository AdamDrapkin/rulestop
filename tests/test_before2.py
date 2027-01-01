"""Line 11: a connected tool nobody knows is asked about once, and the answer is kept."""
import json, unittest

from test_before import Asks


class UnknownTool(Asks):
    TOOL = "mcp__box__frobnicate"

    def ran(self):
        self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": self.p,
                                                  "tool_name": self.TOOL, "tool_input": {"x": "1"}}))

    def test_asked_until_it_ran_once(self):
        r = self.hook(self.TOOL, {"x": "1"})
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(self.hook(self.TOOL, {"x": "1"}).returncode, 3)      # not answered yet, so asked again
        self.ran()
        self.passes_tool()
        self.assertIn(self.TOOL, self.get(".rulestop/tools.json"))

    def passes_tool(self):
        self.assertAllowed(self.hook(self.TOOL, {"x": "1"}))

    def test_told_at_setup(self):
        self.assertEqual(self.run_py("setup.py", "--tool", self.TOOL + "=sends").returncode, 0)
        self.passes_tool()
        self.assertEqual(self.run_py("setup.py", "--tool", "nonsense").returncode, 1)
        self.asked("python3 setup.py --tool mcp__a__b=reads", word="connected tool")

    def test_known_tools_are_not_asked(self):
        self.assertAllowed(self.hook("mcp__box__read_file", {"path": "a"}))


if __name__ == "__main__":
    unittest.main()
