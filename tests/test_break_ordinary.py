"""An ordinary working day at a small business, and the places a check gets it wrong."""
import json
import os
import unittest

from test_claims import Base


class Ordinary(Base):
    def reply(self, text, calls):
        path = os.path.join(self.top, "s.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "Please do it."}}) + "\n")
            for k, (name, ti) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "is_error": False, "content": "ok"}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "s1", "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def pack(self, name, mode):
        r = self.run_py("setup.py", "--pack", name, "--mode", mode)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_done_after_a_note_needs_no_test_run(self):
        """With a test command set, a bare "Done." after writing only a note was sent back."""
        self.config(test_command="python3 -m unittest test_invoice")
        self.pack("honest-reports", "stop")
        note = os.path.join(self.p, "jobs", "monday.md")
        out = self.reply("Done.", [("Write", {"file_path": note, "content": "Tap: Monday 9am.\n"})])
        self.assertNotIn("honest-reports/tests", out)

    def test_done_after_more_than_a_note_still_needs_a_test_run(self):
        self.config(test_command="python3 -m unittest test_invoice")
        self.pack("honest-reports", "stop")
        note = os.path.join(self.p, "jobs", "monday.md")
        for other in ("invoice.py", "requirements.txt"):
            out = self.reply("Done.", [("Write", {"file_path": note, "content": "Tap.\n"}),
                                       ("Write", {"file_path": os.path.join(self.p, other), "content": "x = 1\n"})])
            self.assertIn("honest-reports/tests", out, other)

    def test_a_send_through_a_router_tool_counts_as_a_send(self):
        """A mail sent with a connector's run-many tool was not seen, so a true "I sent the email" was called
        untrue."""
        self.pack("honest-reports", "stop")
        ti = {"tools": [{"tool_slug": "GMAIL_SEND_EMAIL",
                         "arguments": {"recipient_email": "alder@example.net", "body": "Your invoice."}}]}
        out = self.reply("I sent the email to Mrs Alder.", [("mcp__Composio__COMPOSIO_MULTI_EXECUTE_TOOL", ti)])
        self.assertNotIn("honest-reports/sent", out)

    def test_outreach_holds_through_a_router_tool(self):
        """Outreach went by the tool's own name, so a send inside a run-many tool was not read."""
        self.pack("outreach", "stop")
        ti = {"tools": [{"tool_slug": "GMAIL_SEND_EMAIL", "arguments": {
            "recipient_email": "pat@example.org", "body": "Offer."}}]}
        r = self.hook("mcp__Composio__COMPOSIO_MULTI_EXECUTE_TOOL", ti)
        self.assertIn("outreach/opt-out", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
