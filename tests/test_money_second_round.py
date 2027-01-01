"""The second round approved with a job: seen before the yes, not lost at the limit; a job that is not there; and the
money keeper's reason on the next line. All figures are invented."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packs", "money"))
from test_usage import Records  # noqa: E402
import test_jobs as jobs  # noqa: E402


class Rounds(Records):
    spend, act, end = jobs.Jobs.spend, jobs.Jobs.act, jobs.Jobs.end

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0

    def ask(self, *more):
        code, said = self.budget("ask", "--for", "new menu page", "--tokens", "1000", "--until", jobs.LATER, *more)
        self.assertEqual(code, 0, said)

    def approve(self, job="J-1"):
        code, said = self.budget("approve", job)
        self.assertEqual(code, 0, said)
        return said

    def test_approve_says_what_one_yes_covers(self):
        self.ask("--fixes", "400")
        said = self.approve()
        self.assertIn("1,000 tokens", said)
        self.assertIn("400 tokens more for one second round", said)

    def test_approve_without_a_round_speaks_of_none(self):
        self.ask()
        said = self.approve()
        self.assertIn("1,000 tokens", said)
        self.assertNotIn("second round", said)

    def test_the_table_shows_the_round_while_it_can_still_be_used(self):
        shown = "1,000 tokens (+400 tokens second round)"
        self.ask("--fixes", "400")
        self.assertIn(shown, self.budget()[1])                             # waiting: before the yes
        self.approve()
        self.assertIn(shown, self.budget()[1])
        self.assertEqual(self.budget("fixes", "J-1")[0], 0)
        said = self.budget()[1]
        self.assertIn("| 1,400 tokens |", said)
        self.assertNotIn("second round)", said)

    def test_at_the_limit_the_unused_round_is_named_not_closing(self):
        self.ask("--fixes", "400")
        self.approve()
        self.spend(1100)
        r = self.act()
        self.assertRefused(r, "fixes J-1")
        self.assertNotIn("new job line", r.stderr)
        held = self.end()["reason"]
        self.assertIn("fixes J-1", held)
        self.assertNotIn("close J-1", held)
        self.assertEqual(self.end(), {})
        self.assertEqual(self.budget("fixes", "J-1")[0], 0)
        self.assertAllowed(self.act())
        for n in range(20):                                                # under the new limit nothing is held
            self.assertEqual(self.end("Line %d of an ordinary answer." % n), {})
        self.spend(400)
        self.assertNotIn("fixes J-1", self.act().stderr)
        self.assertIn("close J-1", self.end()["reason"])                   # the second limit is said too

    def test_at_the_limit_with_no_round_it_is_closed(self):
        self.ask()
        self.approve()
        self.spend(1100)
        self.assertNotIn("fixes J-1", self.act().stderr)
        self.assertIn("close J-1", self.end()["reason"])

    def test_history_of_a_job_that_is_not_there(self):
        self.ask()
        self.approve()
        code, said = self.budget("history", "J-99")
        self.assertNotEqual(code, 0, said)
        self.assertIn("There is no job J-99.", said)
        self.assertNotIn("new menu page", said)
        for args in (("J-1",), (), ("--all",), ("--kind", "job")):
            code, said = self.budget("history", *args)
            self.assertEqual(code, 0, said)
            self.assertIn("new menu page", said)

    def refused(self, text):
        self.assertEqual(self.run_py("setup.py", "--role", "money-keeper").returncode, 0)
        self.ask()
        self.end(text, event="SubagentStop", agent_type="money-keeper")
        return self.jobs()[0]["refused"][-1]["why"]

    def test_a_reason_on_the_next_line(self):
        self.assertEqual(self.refused("Read it.\nREFUSE J-1\nNo end of the work is named.\n"),
                         "No end of the work is named.")

    def test_a_reason_under_a_bold_refusal_after_a_blank_line(self):
        self.assertEqual(self.refused("**REFUSE J-1**\n\nAsked nowhere.\n"), "Asked nowhere.")

    def test_a_reason_on_the_same_line_stays(self):
        self.assertEqual(self.refused("REFUSE J-1: asked nowhere.\nI read the last ten.\n"), "asked nowhere.")

    def test_another_decision_is_no_reason(self):
        self.assertEqual(self.refused("REFUSE J-1\nREFUSE J-2\nAsked nowhere.\n"), "no reason given")


if __name__ == "__main__":
    unittest.main()
