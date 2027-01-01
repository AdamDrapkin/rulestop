"""Ends of turns, made up: half should be held for work left, half are harmless and never held."""
import json, os

from test_tickets import Tickets

LONG = " The first card is laid out and the colours are picked, and the list of sizes is in the notes." * 4
# (what the turn did, the reply, the ticket's state)
HELD = [("edit", "The first card is done.", {}), ("edit", "Done.", {}), ("edit", "I laid out the first card." + LONG, {}),
        ("edit", "That part is written. The rest comes later.", {}), ("command", "The script ran and made the cards.", {}),
        ("command", "Here is where it stands.", {}), ("edit", "Next I'll paint the second card.", {}),
        ("none", "I'll now lay out the second card." + LONG, {}), ("none", "Still to do: the second card." + LONG, {}),
        ("edit", "I saved the file. The sizes are in it.", {"waiting": ""}), ("command", "Tests passed: 4 of 4.", {})]
HARMLESS = [("edit", "All done, the ticket is closed.", {"status": "resolved", "proof": "Looked at it."}),
            ("edit", "I left this one open for later.", {"status": "open"}),
            ("edit", "The card is laid out. Which colour do you want?", {}),
            ("edit", "Two sizes would fit. Tell me which one to use.", {}),
            ("edit", "I am waiting for your yes before printing.", {}),
            ("edit", "Should I print it now? The file is ready and saved.", {}),
            ("edit", "The printer's price is needed from you.", {"waiting": "person"}),
            ("none", "It is 85 by 55 mm.", {}), ("none", "Yes, I'll do that.", {}), ("read", "The file holds three prices.", {}),
            ("none", "A claimed ticket is one someone is working on." + LONG, {}),
            ("background", "The helper is working on it; its answer comes later.", {})]


class Stopping(Tickets):
    def claim(self, session, **k):
        self.put("tickets/01-sign.md", self.text(status="open"))
        self.act(session, "Edit", {"file_path": self.p + "/tickets/01-sign.md", "old_string": "Status: open", "new_string": "Status: claimed"})
        self.end(session, "Claimed it. Shall I start?")
        self.ticket(**k)

    def act(self, session, tool, ti):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p,
                                                      "tool_name": tool, "tool_input": ti}))
        self.assertEqual(r.returncode, 0, r.stderr)

    def turn(self, session, kind):
        if kind == "edit":
            self.act(session, "Write", {"file_path": self.p + "/cards/sign.md", "content": "x"})
        elif kind == "command":
            self.act(session, "Bash", {"command": "python3 make_cards.py"})
        elif kind == "read":
            self.act(session, "Bash", {"command": "cat cards/sign.md"})
        elif kind == "background":
            self.act(session, "Bash", {"command": "python3 make_cards.py", "run_in_background": True})

    def end(self, session, text, again=False, event="Stop"):
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": event, "session_id": session, "cwd": self.p,
                                                            "stop_hook_active": again, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "") if out.get("decision") == "block" else ""

    def count(self, cases):
        held = []
        for n, (kind, text, state) in enumerate(cases):
            session = "s%d" % n
            self.claim(session, **state)
            self.turn(session, kind)
            if "work-left" in self.end(session, text):
                held.append(text[:50])
        return held

    def test_work_left_is_named(self):
        held = self.count(HELD)
        self.assertEqual(len(held), len(HELD), held)

    def test_harmless_ends_are_not_held(self):
        self.assertEqual(self.count(HARMLESS), [])

    def test_twice_then_let_go_until_a_file_changes(self):
        self.claim("s")
        self.turn("s", "edit")
        first = self.end("s", "Done.")
        self.assertIn("Before you end: [tickets/work-left]", first)
        self.assertIn("01-sign", first)
        self.assertIn("work-left", self.end("s", "Done.", again=True))
        self.assertEqual(self.end("s", "Done.", again=True), "")
        self.turn("s", "edit")
        self.assertIn("work-left", self.end("s", "Done.", again=True) or self.end("s", "Done."))

    def test_another_session_and_a_helper_are_not_held(self):
        self.claim("s")
        self.turn("t", "edit")
        self.assertEqual(self.end("t", "Done."), "")
        self.turn("s", "edit")
        self.assertEqual(self.end("s", "Done.", event="SubagentStop"), "")
# rulestop: whole
