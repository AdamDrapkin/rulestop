""""Ask me before" asks the person where the tool can ask, and refuses with that reason where it cannot. Made-up only."""
import json, os, subprocess, sys, unittest

from test_connected_checks import Connected, S

PUBLISH = {"name": "ask-publish", "match": r"(^|[;&|\n]\s*)npm\s+publish\b", "reason": "Ask me before publishing.",
           "fix": "Ask.", "ask": True}
REFUND = {"name": "ask-refund", "tool": "mcp__stripe__create_refund", "reason": "Ask me before a refund.",
          "fix": "Ask.", "ask": True}


class Asking(Connected):
    test_a_tool_is_named_alone = test_the_name_and_every_field_are_read = None
    test_a_yes_or_no_field_is_read = test_a_pattern_that_says_not_is_read_as_before = None
    test_no_match_is_for_connected_tools_only = None

    def said(self, tool, ti, mode="default"):
        body = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool,
                "tool_input": ti, "tool_use_id": "t1", "permission_mode": mode}
        out = subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env,
                             capture_output=True, text=True, input=json.dumps(body)).stdout
        return (json.loads(out).get("hookSpecificOutput") or {}) if out.strip() else {}

    def both_ways(self, tool, ti, reason):
        asked, refused = self.said(tool, ti), self.said(tool, ti, "bypassPermissions")
        self.assertEqual(asked.get("permissionDecision"), "ask", asked)
        self.assertEqual(refused.get("permissionDecision"), "deny", refused)
        self.assertIn(reason, refused["permissionDecisionReason"])

    def test_a_command(self):
        r = self.add(PUBLISH, "--stop", "npm publish", "--pass", "npm test")
        self.assertIn("It is asked about, not refused.", r.stdout)
        self.both_ways("Bash", {"command": "npm publish"}, PUBLISH["reason"])
        for cmd in ("npm test", "npm view left-pad", "grep -rn 'npm publish' docs"):
            self.assertEqual(self.said("Bash", {"command": cmd}), {}, cmd)

    def test_a_connected_tool(self):
        r = self.add(REFUND, "--stop", "mcp__stripe__create_refund {}", "--pass", "mcp__stripe__list_refunds {}")
        self.assertIn("It is asked about, not refused.", r.stdout)
        self.both_ways("mcp__stripe__create_refund", {"charge": "ch_1"}, REFUND["reason"])
        for tool in ("mcp__stripe__list_refunds", "mcp__stripe__retrieve_charge", "mcp__stripe__list_charges"):
            self.assertNotIn("ask-refund", json.dumps(self.said(tool, {})), tool)

    def test_ask_is_yes_or_no(self):
        r = self.add(dict(PUBLISH, ask="yes"), "--stop", "npm publish", "--pass", "npm test")
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
