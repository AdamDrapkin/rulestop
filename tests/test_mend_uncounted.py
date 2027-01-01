"""A job counts Claude Code's and Codex's records only. When a tool that is not counted ran here since the job was
approved, that is said where the job's figure is used. Records and tool inputs are made up; no tool is started."""
import json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packs", "money"))
from test_codex import count, use
from test_usage import Records, message

SAID = "some use is not counted"
ASK = ("ask", "--for", "a menu", "--tokens", "1000000", "--until", "2099-01-01")


class Uncounted(Records):
    def job(self):
        self.budget(*ASK)
        self.budget("approve", "J-1")

    def used(self):
        self.session("s", message("a", inp=10, out=1, day="2098-01-01"))

    def other(self, tool):
        name = "run_shell_command" if tool == "gemini" else "Bash"
        r = self.run_py("adapt.py", tool, "pre", "--project", self.p, stdin=json.dumps(
            {"session_id": "o", "cwd": self.p, "tool_name": name, "toolName": "bash", "hook_event_name": "PreToolUse",
             "tool_input": {"command": "ls"}, "toolArgs": json.dumps({"command": "ls"})}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def helper(self):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Agent",
                        "tool_input": {"prompt": "look at J-1"}, "transcript_path": os.path.join(self.folder, "s.jsonl")}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def quiet(self):
        self.assertNotIn(SAID, self.helper())
        self.assertNotIn(SAID, self.budget()[1])

    def test_said_at_a_paid_action_and_in_the_table(self):
        self.job()
        self.used()
        self.other("gemini")
        said = self.helper()
        self.assertIn(SAID, said)
        self.assertIn("the gemini command", said)
        self.assertNotIn('"deny"', said)
        table = self.budget()[1]
        self.assertIn(SAID, table)
        self.assertIn("J-1 | a menu | 11 tokens", table)

    def test_said_on_stop_without_a_refusal(self):
        r = self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.job()
        self.used()
        self.other("gemini")
        said = self.helper()
        self.assertIn(SAID, said)
        self.assertNotIn('"deny"', said)

    def test_claude_code_alone_is_quiet(self):
        self.job()
        self.used()
        self.quiet()

    def test_codex_beside_claude_code_is_quiet_as_it_is_counted(self):
        self.job()
        self.used()
        self.env["CODEX_HOME"] = os.path.join(self.top, "codex")
        self.other("codex")
        self.quiet()

    def test_another_tool_that_ran_before_the_approval_is_quiet(self):
        self.budget(*ASK)
        self.other("gemini")
        self.budget("approve", "J-1")
        self.used()
        self.quiet()

    def test_twenty_ordinary_cases_say_nothing(self):
        wrong, cases = [], 0
        self.job()
        self.used()
        for n in range(20):                        # more work of the counted tools, a helper each time
            self.session("s%d" % (n % 3), message("m%d" % n, inp=5, out=n + 1, day="2098-01-02"),
                         helper="h%d" % n if n % 2 else None)
            cases += 1
            if SAID in self.helper():
                wrong.append(n)
        self.assertEqual((cases, wrong), (20, []))


if __name__ == "__main__":
    unittest.main()
