"""What was decided about money before, and a second round of fixes approved with the first. All figures are invented."""
import os, unittest

import json

import test_jobs
from test_usage import Records, message

LATER = test_jobs.LATER


class History(Records):
    approve, end = test_jobs.Jobs.approve, test_jobs.Jobs.end

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def job(self, what, kind=None, *more):
        argv = ["ask", "--for", what, "--tokens", "1000", "--until", LATER]
        code, said = self.budget(*(argv + (["--kind", kind] if kind else []) + list(more)))
        self.assertEqual(code, 0, said)
        return said

    def history(self, *argv):
        code, said = self.budget("history", *argv)
        self.assertEqual(code, 0, said)
        return said

    def test_the_last_ten_of_the_same_kind_and_all_of_them(self):
        for n in range(1, 13):
            self.job("page %02d" % n, "page")
            self.budget("approve", "J-%d" % n)
        self.job("a logo", "picture")
        self.budget("approve", "J-13")
        self.job("page 14", "page")
        said = self.history("J-14")
        self.assertIn("page 12", said)
        self.assertIn("page 03", said)
        self.assertNotIn("page 02", said)
        self.assertNotIn("a logo", said)
        self.assertIn("2 older", said)
        whole = self.history("J-14", "--all")
        self.assertIn("page 01", whole)
        self.assertIn("page 02", whole)
        self.assertNotIn("a logo", self.history("--kind", "page", "--all"))
        self.assertIn("a logo", self.history("--all"))

    def test_a_job_nobody_decided_is_not_a_decision(self):
        self.job("page one", "page")
        self.assertIn("No money decisions", self.history())

    def test_a_refusal_is_kept_with_its_reason(self):
        self.job("page one", "page")
        code, said = self.budget("refuse", "J-1", "--why", "asked nowhere")
        self.assertEqual(code, 0, said)
        said = self.history()
        self.assertIn("refused", said)
        self.assertIn("asked nowhere", said)
        self.assertIsNone(self.jobs()[0].get("approved_by"))

    def test_the_keepers_refusal_is_kept(self):
        self.assertEqual(self.run_py("setup.py", "--role", "money-keeper").returncode, 0)
        self.job("page one")
        self.end("Read it.\nREFUSE J-1 and the reason: no end of the work is named.\n", event="SubagentStop",
                 agent_type="money-keeper")
        self.assertIn("no end of the work is named", self.history())

    def test_a_second_round_is_approved_with_the_first_and_started_once(self):
        said = self.job("the order page", "page", "--fixes", "400")
        self.assertIn("400 tokens more", said)
        code, said = self.budget("fixes", "J-1")
        self.assertEqual(code, 1, said)                                    # not approved yet
        self.approve()
        self.assertEqual(self.jobs()[0]["tokens"], 1000)
        code, said = self.budget("fixes", "J-1")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.jobs()[0]["tokens"], 1400)
        self.assertEqual(self.budget("fixes", "J-1")[0], 1)
        self.assertEqual(self.jobs()[0]["tokens"], 1400)

    def test_fixes_written_in_after_the_yes_count_for_nothing(self):
        self.job("page one")
        self.approve()
        entries = self.jobs()
        entries[0]["fixes"] = 10 ** 9
        self.put(os.path.join(self.p, ".rulestop", "budget.json"), json.dumps(entries))
        self.assertEqual(self.budget("fixes", "J-1")[0], 1)
        self.assertEqual(self.jobs()[0]["tokens"], 1000)

    def test_the_keepers_maximum_counts_the_second_round_too(self):
        self.assertEqual(self.run_py("setup.py", "--role", "money-keeper").returncode, 0)
        self.job("page one", None, "--fixes", "900")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["money"]["keeper_up_to_tokens"] = 1500
        self.put(path, json.dumps(d))
        self.end("APPROVE J-1\n", event="SubagentStop", agent_type="money-keeper")
        self.assertIsNone(self.jobs()[0].get("approved_by"))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
