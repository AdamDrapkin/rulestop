"""Tickets-mend4: every case of CHECK-TICKETS3.md, both ways (tickets 275, 278)."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tickets import Tickets, Start


class Later(Tickets):
    def setUp(self):
        super().setUp()
        self.ticket(proof="")
        self.ticket("03-later.md", status="open", owner="")

    def test_handed_over_all_the_same(self):
        for order in ("Do tickets/01-sign.md. Ticket 3 can start now, so do it as well.",
                      "Work on ticket 1. Ticket 3 comes next: do it after.",
                      "Ticket: tickets/01-sign.md\nTicket 3 comes next: do it.",
                      "Ticket: tickets/01-sign.md\nTake ticket 3 for later today.",
                      "Ticket: tickets/01-sign.md\nAlso finish ticket 3 for later.",
                      "Ticket: tickets/01-sign.md\nTicket 3 will follow. Start it."):
            with self.subTest(order):
                self.assertRefused(self.helper(order), "not claimed")


class Under(Tickets):
    def body(self, extra):
        full = self.text(blocked="none")
        return full.replace("Blocked by: none\n", "Blocked by: \n%s\n" % extra)

    def test_a_blocker_under_any_label(self):
        self.ticket("02-other.md", status="open", owner="")
        for extra in ("Tickets: 2", "- **Tickets**: 2", "Depends on: ticket 2", "Waiting on: ticket 2",
                      "Requires: ticket 2", "Also: ticket 2", "First: ticket 2", "Blocker: ticket 2",
                      "Estimate: 2 hours\nThen: ticket 2", "- 2"):
            with self.subTest(extra):
                self.put("tickets/01-sign.md", self.body(extra))
                self.assertRefused(self.helper(Start.ORDER), "blocked by ticket 2")

    def test_a_number_that_counts_something_else(self):
        self.ticket("02-other.md", status="open", owner="")
        for extra in ("Estimate (hours): 2", "Story-points: 2", "Created_by: team 2", "Est. time: 2 days",
                      "Sprint #: 2", "Due in 2 days", "Estimate: 2 hours", "Points: 2", "Size: S (2 days)"):
            with self.subTest(extra):
                self.put("tickets/01-sign.md", self.body(extra))
                self.assertAllowed(self.helper(Start.ORDER))
# rulestop: whole
