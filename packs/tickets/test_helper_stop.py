"""A helper that ends its turn. Held when the ticket its order named is still claimed and it changed something;
a finished job, a short answer and a look are never held. Records are made up."""
import json, os, unittest

from test_tickets import Tickets

ORDER = "Build the sign. Ticket: tickets/01-sign.md"
EDIT = ("Edit", {"file_path": "cards/sign.md", "old_string": "a", "new_string": "b"})
RUN = ("Bash", {"command": "python3 make_cards.py"})
LOOK = ("Bash", {"command": "cat cards/sign.md"})
TEST = ("Bash", {"command": "python3 -m unittest"})
NOTE = ("Write", {"file_path": "tickets/01-verdict.md", "content": "PASS\nBy: checker\n"})
READ = ("Read", {"file_path": "cards/sign.md"})
LONG = " The first card is laid out and the colours are picked, and the sizes are in the notes." * 4

# (what the helper did, its answer, its kind, the ticket)
HELD = [((EDIT,), "Done.", "general-purpose", {}), ((RUN,), "The cards are made.", "general-purpose", {}),
        ((EDIT,), "The first card is done, the second comes later.", "builder", {}),
        ((LOOK,), "Next I'll paint the second card." + LONG, "general-purpose", {}),
        ((EDIT, TEST), "Tests pass and the sign is written.", "general-purpose", {})]

# 24 ordinary endings, none of which may be held
ORDINARY = [
    ((EDIT,), "Done. The ticket is resolved with its proof.", "builder", {"status": "resolved", "proof": "Looked."}),
    ((RUN,), "All finished.", "builder", {"status": "done", "proof": "Ran it."}),
    ((EDIT,), "Done.", "builder", {"status": "resolved", "proof": "Read the card."}),
    ((), "Done.", "general-purpose", {}), ((), "Yes.", "general-purpose", {}), ((), "No.", "general-purpose", {}),
    ((), "3 prices.", "general-purpose", {}), ((), "It is 85 by 55 mm.", "general-purpose", {}),
    ((LOOK,), "The file holds three prices.", "general-purpose", {}), ((READ,), "Nothing is missing.", "general-purpose", {}),
    ((TEST,), "4 of 4 passed.", "general-purpose", {}), ((), "Found it in cards/sign.md.", "Explore", {}),
    ((EDIT,), "PASS.", "checker", {}), ((RUN,), "I ran it twice; it holds.", "checker", {}),
    ((EDIT,), "Reviewed, two notes.", "code-reviewer", {}), ((NOTE,), "PASS, written in the verdict.", "general-purpose", {}),
    ((EDIT,), "Which colour do you want?", "general-purpose", {}),
    ((EDIT,), "I am waiting for your yes before printing.", "general-purpose", {}),
    ((EDIT,), "Should I print it now?", "general-purpose", {}),
    ((EDIT,), "The price is needed from you.", "general-purpose", {"waiting": "person"}),
    ((EDIT,), "Saved.", "general-purpose", {"status": "open"}),
    ((EDIT,), "Saved.", "general-purpose", {"status": "resolved", "proof": "x"}),
    ((("Edit", {"file_path": "tickets/01-sign.md", "old_string": "a", "new_string": "b"}),), "Noted in the ticket.",
     "general-purpose", {}),
    ((), "A claimed ticket is one someone is working on." + LONG, "general-purpose", {}),
]

# orders that give ticket 1, which is resolved, and only mention, forbid or lend for reading ticket 2, which is not
ONLY_NAMED = [
    ORDER + ". Do not touch tickets/02-price.md, another helper has it.",
    "Your ticket is tickets/01-sign.md; read tickets/02-price.md for the colours.",
    "Work on ticket 1. Ticket 2 (tickets/02-price.md) belongs to another helper.",
]
# the ways an order gives ticket 2 as the helper's own, beside one it only reads
GIVEN = [
    "Ticket: tickets/02-price.md", "Build the prices. Ticket:\ntickets/02-price.md", "Your ticket is tickets/02-price.md.",
    "Work on ticket 2.", "tickets/02-price.md: print the prices.", "Claim and finish tickets/02-price.md.",
    "Read tickets/01-sign.md first, then build tickets/02-price.md.", "Tickets: tickets/01-sign.md and tickets/02-price.md",
    "## Ticket\ntickets/02-price.md\nPrint them.", "You own ticket 2.",
    "You are the builder. Please resolve ticket #2; do not touch ticket 1.",
]


class HelperEnds(Tickets):
    def record(self, name, order, calls):
        path = os.path.join(self.top, name + ".jsonl")
        rows = [{"type": "user", "message": {"content": order}}]
        for n, (tool, ti) in enumerate(calls):
            ti = dict(ti)
            if "file_path" in ti:
                ti["file_path"] = os.path.join(self.p, ti["file_path"])
            rows += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t%d" % n, "name": tool,
                                                                    "input": ti}]}},
                     {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t%d" % n,
                                                               "content": "ok"}]}}]
        with open(path, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
        return path

    def ends(self, agent, calls, text, kind="general-purpose", order=ORDER, again=False):
        r = self.run_py("reply_check.py", stdin=json.dumps({
            "hook_event_name": "SubagentStop", "session_id": "s", "agent_id": agent, "agent_type": kind, "cwd": self.p,
            "stop_hook_active": again, "agent_transcript_path": self.record(agent, order, calls),
            "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "") if out.get("decision") == "block" else ""

    def test_a_helper_with_work_left_is_held(self):
        missed = []
        for n, (calls, text, kind, state) in enumerate(HELD):
            self.ticket(**state)
            said = self.ends("h%d" % n, calls, text, kind)
            if "work-left" not in said:
                missed.append(text[:40])
            else:
                self.assertIn("01-sign", said)
        self.assertEqual(missed, [])

    def test_ordinary_ends_are_never_held(self):
        self.assertGreaterEqual(len(ORDINARY), 20)
        wrong = []
        for n, (calls, text, kind, state) in enumerate(ORDINARY):
            self.ticket(**state)
            said = self.ends("o%d" % n, calls, text, kind)
            if said:
                wrong.append((text[:40], said[:80]))
        self.assertEqual(wrong, [])

    def test_a_ticket_only_named_holds_nobody(self):
        self.ticket(status="resolved", proof="Looked.")
        self.ticket("02-price.md")
        wrong = [o for n, o in enumerate(ONLY_NAMED) if self.ends("m%d" % n, (EDIT,), "Done.", order=o)]
        self.assertEqual(wrong, [])

    def test_the_ticket_given_is_held_in_each_wording(self):
        self.ticket(status="resolved", proof="Looked.")
        self.ticket("02-price.md")
        missed = []
        for n, order in enumerate(GIVEN):
            said = self.ends("g%d" % n, (EDIT,), "Done.", order=order)
            if "02-price" not in said or "01-sign" in said:
                missed.append(order)
        self.assertEqual(missed, [])

    def test_twice_then_let_go(self):
        self.ticket()
        self.assertIn("work-left", self.ends("a", (EDIT,), "Done."))
        self.assertIn("work-left", self.ends("a", (EDIT,), "Done.", again=True))
        self.assertEqual(self.ends("a", (EDIT,), "Done.", again=True), "")

    def test_an_order_that_names_no_ticket_holds_nobody(self):
        self.ticket()
        self.assertEqual(self.ends("a", (EDIT,), "Done.", order="Tidy the cards."), "")

    def test_a_verdict_awaited_with_proof_written(self):
        self.put(os.path.join(".rulestop", "packs.json"), json.dumps(
            {"tickets": {"on": True, "mode": "stop", "verdict_before_merge": True}}))
        self.ticket(proof="Read the card aloud.")
        self.assertEqual(self.ends("a", (EDIT,), "Proof written; it waits for a verdict."), "")

    def test_old_news_and_an_untrue_report_from_a_helper(self):
        self.ticket(status="resolved", proof="x")
        self.assertIn("old-news", self.ends("a", (), "The site is live."))
        self.assertEqual(self.ends("b", (LOOK,), "The site is live."), "")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
