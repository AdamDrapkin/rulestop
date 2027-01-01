"""Tickets-mend3: the three MEDIUMs of CHECK-NIGHT-TICKETS2.md part A (tickets 275, 278).
F1: a connected tool's call is judged by the file it names, not the tool's name.
F2: a ticket only spoken of (later, past, out of scope) is not taken as given.
F3: an empty "Blocked by:" does not read a number from the next, unrelated field."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tickets import Tickets, Start


class OnlySpokenOf(Tickets):
    """F2: a ready ticket given, an unready one only mentioned, must not be refused."""

    def test_still_refused_when_the_unready_one_is_actually_given(self):
        self.ticket(status="claimed", owner="ann", proof="")
        self.ticket("03-later.md", status="open", owner="")
        for order in ("Your tickets:\n- tickets/01-sign.md\n- tickets/03-later.md",
                      "Ticket 1 and then ticket 3 are yours."):
            with self.subTest(order):
                self.assertRefused(self.helper(order), "not claimed")


class BlockedByField(Tickets):
    """F3: an empty "Blocked by:" must not read a number out of the next, unrelated field."""

    def body(self, extra):
        full = self.text(status="claimed", owner="ann", blocked="none")
        return full.replace("Blocked by: none\n", "Blocked by: \n%s\n" % extra)

    def test_five_fields_no_longer_misread_as_a_blocker(self):
        self.ticket("02-other.md", status="open", owner="")
        for extra, name in [
            ("Estimate: 2 hours", "estimate"), ("Points: 2", "points"), ("Size: S (2 days)", "size"),
            ("Created by: team 2", "created-by"), ("Sprint: 2", "sprint"),
        ]:
            with self.subTest(name):
                self.put("tickets/01-sign.md", self.body(extra))
                self.assertAllowed(self.helper(Start.ORDER))

    def test_still_read_as_a_blocker(self):
        self.ticket("02-other.md", status="open", owner="")
        for extra, name in [
            ("Ticket: 2", "ticket-label"), ("Needs: ticket 2", "needs-label"), ("See: ticket 2", "see-label"),
        ]:
            with self.subTest(name):
                self.put("tickets/01-sign.md", self.body(extra))
                self.assertRefused(self.helper(Start.ORDER), "blocked by ticket 2")
# rulestop: whole
