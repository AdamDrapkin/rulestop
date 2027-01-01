"""Tickets-short (tickets 275, 278): fewer readings. An order that names an unready ticket is refused however it
speaks of it, every numbered line under an empty "Blocked by:" blocks, and connected tools are not read."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tickets import Tickets

ON = "Leave its number out of the order, or finish what the ticket waits for"


class Short(Tickets):
    def order(self, words):
        return self.helper("Build the sign. Ticket: tickets/01-sign.md\n" + words)

    def test_an_unready_ticket_named_is_refused_however_it_is_spoken_of(self):
        self.ticket()
        self.ticket("03-lamp.md", status="open", owner="")
        for words in ("Ticket 3 is next. Please build it.", "Ticket 3 is part of this job; build it too.",
                      "Ticket 3 is ready now, so build it.", "Ticket 3 will be done by this helper.",
                      "Ticket 3 is the second half of the work. Work on it.", "Ticket 3 is small. Knock it out too.",
                      "Ticket 3 follows. Make it happen.", "Ticket 3 is also in scope.", "Ticket 3 comes next, build it.",
                      "Ticket 3 is also yours to build.", "Ticket 3 is next in line, do them in order.",
                      "Ticket 3 will follow.", "See ticket 3.", "Do not touch ticket 3."):
            with self.subTest(words):
                self.assertRefused(self.order(words), ON)
        self.assertAllowed(self.order("The lamp comes later."))

    def test_every_numbered_line_under_an_empty_blocked_by_blocks(self):
        self.ticket("02-team-page.md", status="open", owner="")
        for line in ("- 2 (the team page)", "- 2, the points screen", "2 - the size picker", "- 2 (a few days left)",
                     "- 2: opening hours", "- 02 sprint board", "Why: the login\n- 2"):
            with self.subTest(line):
                self.ticket(blocked="\n" + line)
                self.assertRefused(self.order(""), "blocked by ticket 2")
        for line in ("Estimate: 2 hours", "Estimate (hours): 2", "Story-points: 2"):
            with self.subTest(line):
                self.ticket(blocked="\n" + line)
                self.assertAllowed(self.order(""))

    def test_a_connected_tool_is_not_read(self):
        self.ticket()
        p = self.p + "/tickets/01-sign.md"
        for tool in ("mcp__files__delete_file", "mcp__files__move_file", "mcp__x__delete_subtask", "mcp__x__remove_watcher"):
            with self.subTest(tool):
                self.assertAllowed(self.hook(tool, {"path": p, "destination": self.p + "/old.md"}))
        self.assertRefused(self.bash("rm tickets/01-sign.md"), "out of the tickets")
# rulestop: whole
