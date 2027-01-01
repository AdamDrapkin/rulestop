"""A helper agent's use under the job its order names. Orders, records and figures are made up."""
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_usage import Records, message

LATER, DAY = "2099-01-01", "2090-01-01"
NO_JOB = (      # orders that name no job line and no ticket that is there
    "Find every price in the menu.", "Read notes.md and list the open questions.", "Fix the typo in README.md.",
    "Look at job applications in applicants/ and count them.", "Do a good job on the new page.",
    "Summarise the J-curve chapter.", "Check part J-1200 in the parts list.", "Which budget line is over?",
    "Write tests for lib.py.", "Rename J-9 to J-10 in the map legend.", "Search for the word ticket in docs/.",
    "How are ticket prices worked out?", "Look up ticket 99.", "Open 2026-01-02.md and sum it up.",
    "Read tickets/77-gone.md.", "Compare the two menus.", "List the files that mention AJ-1.", "Count the rows in orders.csv.",
    "Explain the script build-2.sh.", "Check the links on the page.", "Read issues/12.md.", "Draft the opening hours.")


class HelperJobs(Records):
    def setUp(self):
        super().setUp()
        for name in ("the menu page", "the price cards"):
            code, said = self.budget("ask", "--for", name, "--tokens", "1000", "--until", LATER)
            self.assertEqual(code, 0, said)
        self.budget("approve", "J-1")
        os.mkdir(os.path.join(self.p, "tickets"))
        self.put("tickets/12-cards.md", "# Cards\nStatus: claimed\nLimit: J-2\n\n## Goal\nCards.\n")
        self.put("tickets/13-hours.md", "# Hours\nStatus: claimed\n\n## Goal\nNot J-1, that is the menu.\n")
        self.n = 0

    def helper(self, order, out, parts=False, day=DAY):
        self.n += 1
        first = {"type": "user", "isSidechain": True, "timestamp": day + "T12:00:00Z", "message": {
            "role": "user", "content": [{"type": "text", "text": order}] if parts else order}}
        path = self.session("sess", first, message("h%d" % self.n, out=out, day=day), helper="h%d" % self.n)
        # a real record is never older than its last line, and a record older than a job's yes is not read for it
        at = datetime.datetime.fromisoformat(day + "T12:00:00+00:00").timestamp()
        os.utime(path, (at, at))

    def jobs_said(self):
        code, said = self.budget("used")
        self.assertEqual(code, 0, said)
        part = said.split("\njob | ", 1)[1].split("\n\n")[0]
        return {row.split(" | ")[0]: row.split(" | ")[5] for row in part.split("\n")[1:]}

    def test_under_the_line_or_ticket_the_order_names(self):
        self.session("sess", message("main", out=7, day=DAY))
        self.helper("Job J-1: write the menu page.", 10)
        self.helper("Label the seeds. Budget line: J-1", 20, parts=True)
        self.helper("Work on tickets/12-cards.md", 300)                    # its top lines name J-2
        self.helper("Take ticket 13 and finish it", 4000)                  # names no line at its top
        self.assertEqual(self.jobs_said(), {"(the main session)": "7", "J-1": "30", "J-2": "300", "ticket 13-hours": "4,000"})

    def test_no_job_is_said_and_not_shared_out(self):
        self.helper("Compare J-1 with J-2.", 5)                            # two: which one is not known
        self.helper("Do tickets/12-cards.md and tickets/13-hours.md", 6)
        self.session("sess", message("bare", out=9, day=DAY), helper="bare")          # a record with no order
        for order in NO_JOB:
            self.helper(order, 1)
        self.assertGreaterEqual(len(NO_JOB), 20)
        self.assertEqual(self.jobs_said(), {"no job": "%d" % (20 + len(NO_JOB))})
        self.assertIn("no job %d tokens" % (20 + len(NO_JOB)), self.budget()[1])

    def test_a_helper_of_another_approved_line_is_not_counted_twice(self):
        self.helper("J-2: the cards", 300)
        self.assertIn("J-1 | the menu page | 300 tokens", self.budget()[1])           # J-2 is not approved: nothing holds it
        self.budget("approve", "J-2")
        said = self.budget()[1]
        self.assertIn("J-1 | the menu page | 0 tokens", said)
        self.assertIn("J-2 | the price cards | 300 tokens", said)
        self.assertIn("Helper agents by the job their order names: J-2 300 tokens", said)

    def test_a_helper_with_no_job_still_uses_up_an_open_limit(self):
        self.helper("Compare the two menus.", 400)
        self.assertIn("J-1 | the menu page | 400 tokens", self.budget()[1])

    def test_use_after_a_line_was_closed_is_not_lost(self):
        self.budget("approve", "J-2")
        self.budget("close", "J-2")
        self.helper("J-2: the cards", 300)
        self.assertIn("J-1 | the menu page | 300 tokens", self.budget()[1])

    def test_naming_a_dead_job_frees_nothing(self):
        for spoil in ({"until": "2000-01-01"}, {"tokens": 10}, {"covers": "generate_image"}):
            with self.subTest(spoil):
                self.budget("approve", "J-2")
                book = self.jobs()
                book[1] = dict(book[1], tokens=1000, until=LATER, covers="", **{})
                book[1].update(spoil)
                self.put(".rulestop/budget.json", json.dumps(book))
                self.helper("J-2: the cards", 300)
                self.assertNotIn("J-1 | the menu page | 0 tokens", self.budget()[1])

    def test_a_used_up_job_takes_no_more(self):
        self.budget("approve", "J-2")
        self.session("sess", message("main", out=990, day=DAY))
        self.helper("J-2: the cards", 300)
        self.assertIn("J-1 | the menu page | 1,290 tokens", self.budget()[1])

    def test_broken_first_lines(self):
        for junk in ('{"type": "user", "message": {"content": 5}}\n', '{"type": "user"}\n', "{half\n", '[1]\n'):
            self.n += 1
            path = self.session("sess", helper="b%d" % self.n, junk=junk)
            with open(path, "a") as f:
                f.write(json.dumps(message("b%d" % self.n, out=1, day=DAY)) + "\n")
        self.assertEqual(self.jobs_said(), {"no job": "4"})
# rulestop: whole
