"""Harmless things that were stopped or held, and the stops that must stay."""
import json, os, unittest

from test_stopping import Stopping
from test_tickets import Tickets

PASSES = ('echo "note: not resolved yet" >> tickets/01-sign.md', 'echo "resolved the typo" >> tickets/01-sign.md',
          'echo "status: not resolved yet" >> tickets/01-sign.md')
CLOSES = ('sed -i "" "s/claimed/resolved/" tickets/01-sign.md', 'echo "Status: resolved" >> tickets/01-sign.md',
          "sed -i 's/Status: .*/Status: resolved/' tickets/01-sign.md", "perl -pi -e 's|claimed|resolved|' tickets/01-sign.md",
          "printf 'Status: resolved\\n' > tickets/01-sign.md", "sed -i 's/^\\(Status:\\).*/\\1 resolved/' tickets/01-sign.md",
          "echo '**Status:** resolved' | tee tickets/01-sign.md")
ASKS = ("Please confirm the colour.", "Over to you: pick red or blue.", "Say the word and I will finish it.",
        "Blocked on your approval.", "Choose A or B and reply with the letter.")
RUNS = ("python3 -m pytest -q", "pytest tests/ 2>&1 | tail -5", "cd app && npm test", "go test ./...")
NOT_ONLY_RUNS = ("python3 -m pytest -q && python3 make_cards.py", "pytest > out.txt", "npm test; rm cards/sign.md")
READS = ("Can you find the price list file?", "Check the tests pass", "Review the diff for bugs",
         "Research florists' websites and report")
NOT_READS = ("Build the sign", "fix the sign file", "find the sign and rewrite it", "read the menu and make it better",
             "Can you check the sign and fix it?", "Check the list, then tidy it", "Review the page and correct the prices",
             "Research the shops and generate a page", "Can you delete the old list?", "Please update the price list")


class Proof(Tickets):
    def test_a_line_that_only_says_resolved(self):
        self.ticket()
        for cmd in PASSES:
            with self.subTest(cmd):
                self.assertEqual(self.bash(cmd).returncode, 0)

    def test_closing_by_a_command_is_still_stopped(self):
        self.ticket()
        for cmd in CLOSES:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))


class Status(Tickets):
    """Only the value of the Status line says a ticket is done, not the words near it."""
    NOTES = ("Status: not yet done", "Status update: the wiring is done, paint is next.", "Status: claimed, half done",
             "Asked about status. Nothing complete yet.", "Status: Done Review", "Status: completed-archived",
             "The status of the paint: done", "use s/claimed/done/ to close it")

    def test_a_note_that_only_holds_the_word(self):
        self.ticket()
        for note in self.NOTES:
            with self.subTest(note):
                self.assertAllowed(self.bash("echo '%s' >> tickets/01-sign.md" % note))

    def test_another_tools_status(self):
        for value in ("Done Review", "completed-archived"):
            with self.subTest(value):
                self.assertAllowed(self.hook("Write", {"file_path": self.p + "/tickets/07-new.md",
                                                       "content": "# New\n\nStatus: %s\n" % value}))

    def test_a_sed_or_perl_that_swaps_the_word(self):
        self.ticket()
        for cmd in ("sed -i '' 's/claimed/done/' tickets/01-sign.md", "sed -i 's/claimed/finished/' tickets/01-sign.md",
                    "sed -i 's/claimed/complete/' tickets/01-sign.md", "sed -i 's|claimed|done|' tickets/01-sign.md",
                    "perl -pi -e 's/claimed/done/' tickets/01-sign.md", "sed -i '/^Status/s/claimed/done/' tickets/01-sign.md",
                    "sed -i 's/Status: .*/Status: done/' tickets/01-sign.md",
                    "sed -i 's/^\\(Status:\\).*/\\1 done/' tickets/01-sign.md",
                    "sed -i '' '/^Status:/s/claimed/done/' tickets/01-sign.md", "sed -i s/claimed/done/ tickets/01-sign.md"):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "Proof")
        for cmd in ("sed -i 's/one hour/done by noon/' tickets/01-sign.md", "sed -i 's/Status: done/Status: open/' tickets/01-sign.md",
                    "sed -i 's/sign/done/' tickets/01-sign.md"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_a_note_that_quotes_a_status_or_a_write_beside_it(self):
        self.ticket()
        for cmd in ("echo 'API returned a status: completed.' >> tickets/01-sign.md", "echo 'Vitamin C status: done' >> tickets/01-sign.md",
                    "echo 'CI says \"Status: done\" but the sign is wet' >> tickets/01-sign.md",
                    "cat >> tickets/01-sign.md <<'EOF'\n## Notes\nStatus: done\nEOF",
                    "sed -i '' 's/one hour/two hours/' tickets/01-sign.md && echo 'Status: done' > report.md"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_a_finished_ticket_holds_nobody_up_whatever_follows_the_word(self):
        self.ticket("02-paint.md", blocked="1")
        for value, free in (("done and merged", 1), ("done by Ann", 1), ("done on 2026-12-22", 1), ("finished yesterday", 1),
                            ("completed today", 1), ("done", 1), ("resolved", 1), ("not done", 0), ("claimed, half done", 0), ("open", 0)):
            with self.subTest(value):
                self.ticket(status=value, proof="Looked at it.")
                r = self.helper("Paint the sign. Ticket: tickets/02-paint.md")
                self.assertAllowed(r) if free else self.assertRefused(r, "blocked by ticket 1")

    def test_the_word_dressed_up(self):
        self.ticket()
        body = self.text()
        for value in ("Status: `done`", "- Status: done", "Status: \u2705 done", "Status: done.", "Status: done, 2026-12-22"):
            with self.subTest(value):
                self.assertRefused(self.hook("Write", {"file_path": self.p + "/tickets/01-sign.md",
                                                       "content": body.replace("Status: claimed", value)}), "Proof")


class NoTicket(Tickets):
    def test_an_order_that_only_looks_needs_none(self):
        for order in READS:
            with self.subTest(order):
                self.assertEqual(self.helper(order).returncode, 0)

    def test_an_order_that_asks_for_a_change_still_does(self):
        for order in NOT_READS:
            with self.subTest(order):
                self.assertRefused(self.helper(order))


class Thinking(Tickets):
    ORDER = "Build what tickets/01-sign.md says."

    def test_a_sheet_with_no_thinking_is_missing_it(self):
        for thought in ("", None):
            with self.subTest(thought):
                body = self.text(Thought_through=thought or "")
                if thought is None:
                    body = body.replace("\n## Thought through\n\n\n", "\n")
                    self.assertNotIn("Thought through", body)
                self.put(os.path.join("tickets", "01-sign.md"), body)
                r = self.helper(self.ORDER)
                self.assertRefused(r, "Thought through")

    def test_a_small_order_that_only_reads_needs_none(self):
        self.ticket(Thought_through="")
        self.assertEqual(self.helper("Read tickets/01-sign.md and list what it asks for").returncode, 0)

    def test_the_first_ticket_of_start_passes(self):
        r = self.run_py("start.py", "--decide")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        path = os.path.join(self.p, "tickets", "01-first-step.md")
        with open(path, encoding="utf-8") as f:
            body = f.read().replace("Status: open", "Status: claimed").replace("Owner:", "Owner: ann")
        self.put(os.path.join("tickets", "01-first-step.md"), body)
        self.assertEqual(self.helper("Do tickets/01-first-step.md").returncode, 0)


class Ends(Stopping):
    def held(self, session, kind, text):
        self.claim(session)
        self.turn(session, kind)
        return self.end(session, text)

    def bash_turn(self, session, cmd):
        self.claim(session)
        self.act(session, "Bash", {"command": cmd})
        return self.end(session, "Here is what it said.")

    def test_a_request_without_a_question_mark(self):
        for k, text in enumerate(ASKS):
            with self.subTest(text):
                self.assertFalse("work-left" in self.held("a%d" % k, "edit", text))

    def test_a_turn_that_only_ran_tests(self):
        for k, cmd in enumerate(RUNS):
            with self.subTest(cmd):
                self.assertFalse("work-left" in self.bash_turn("r%d" % k, cmd))

    def test_tests_and_more_is_still_held(self):
        for k, cmd in enumerate(NOT_ONLY_RUNS):
            with self.subTest(cmd):
                self.assertTrue("work-left" in self.bash_turn("n%d" % k, cmd))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
