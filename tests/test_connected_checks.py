"""A check of the person's on a connected tool: by the tool's name alone, or on any field of the call. Made-up only."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S

REFUND = {"name": "no-refunds", "tool": "mcp__stripe__create_refund", "reason": "Refunds are the person's.",
          "fix": "Ask them.", "mode": "block"}
PUBLIC = {"name": "no-public", "tool": "Bash|mcp__.*", "match": "create_permission|\"type\": \"anyone\"",
          "reason": "Nothing is shared with everyone.", "fix": "Share with one person.", "mode": "block"}
ALL = {"name": "no-reply-all", "tool": "mcp__gmail__.*", "match": "(?i)reply_?all\"?: true",
       "reason": "No reply to all.", "fix": "Reply to one.", "mode": "block"}


class Connected(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        self.assertEqual(self.run_py("setup.py").returncode, 0)

    def add(self, entry, *more):
        return self.run_py("setup.py", "--add-check", json.dumps(entry), *more)

    def refused(self, tool, ti):
        body = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool,
                "tool_input": ti, "tool_use_id": "t1"}
        out = subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env,
                             capture_output=True, text=True, input=json.dumps(body)).stdout
        return "your check" in out and '"deny"' in out

    def test_a_tool_is_named_alone(self):
        r = self.add(REFUND, "--stop", 'mcp__stripe__create_refund {"charge": "ch_1"}',
                     "--pass", 'mcp__stripe__list_refunds {}')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Refused from now on, as tried: mcp__stripe__create_refund", r.stdout)
        self.assertTrue(self.refused("mcp__stripe__create_refund", {"charge": "ch_1"}))
        self.assertFalse(self.refused("mcp__stripe__list_refunds", {}))            # three honest calls
        self.assertFalse(self.refused("mcp__stripe__retrieve_charge", {"charge": "ch_1"}))
        self.assertFalse(self.refused("Bash", {"command": "echo mcp__stripe__create_refund"}))

    def test_the_name_and_every_field_are_read(self):
        r = self.add(PUBLIC, "--stop", 'mcp__drive__create_permission {"file_id": "f1", "type": "anyone"}',
                     "--pass", "ls -la")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Refused from now on, as tried", r.stdout)
        self.assertTrue(self.refused("mcp__drive__create_permission", {"file_id": "f1", "role": "reader"}))
        self.assertTrue(self.refused("mcp__drive__share", {"grants": [{"type": "anyone"}]}))
        self.assertFalse(self.refused("mcp__drive__share", {"type": "user", "email": "ann@example.com"}))
        self.assertFalse(self.refused("mcp__drive__read_file", {"file_id": "f1"}))
        self.assertFalse(self.refused("Bash", {"command": "git status"}))

    def test_a_yes_or_no_field_is_read(self):
        r = self.add(ALL, "--stop", 'mcp__gmail__reply {"body": "ok", "replyAll": true}',
                     "--pass", 'mcp__gmail__reply {"body": "ok", "replyAll": false}')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.refused("mcp__gmail__reply", {"body": "ok", "replyAll": True}))
        self.assertFalse(self.refused("mcp__gmail__reply", {"body": "ok", "replyAll": False}))
        self.assertFalse(self.refused("mcp__gmail__reply", {"body": "please reply to all of them"}))
        self.assertFalse(self.refused("mcp__gmail__search", {"q": "replyAll"}))

    def test_a_pattern_that_says_not_is_read_as_before(self):
        entry = dict(ALL, name="only-acme", match=r"^(?!.*@example\.com)")
        r = self.add(entry, "--stop", "x@example.net", "--pass", "ann@example.com")
        self.assertFalse(self.refused("mcp__gmail__send", {"to": "ann@example.com", "body": "hi"}), r.stdout)

    def test_no_match_is_for_connected_tools_only(self):
        for tool in ("Bash", "Write", "mcp__.*|Bash", ".*", None):
            entry = {k: v for k, v in dict(REFUND, tool=tool).items() if v}
            r = self.add(entry, "--stop", "rm x", "--pass", "ls")
            self.assertNotEqual(r.returncode, 0, tool)
        r = self.add(dict(REFUND, tool="mcp__.*"), "--stop", "mcp__a__b {}", "--pass", "ls")
        self.assertIn("ordinary reading", r.stdout)


if __name__ == "__main__":
    unittest.main()
