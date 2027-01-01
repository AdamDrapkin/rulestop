"""report.py --daily: the newest day's stops and notes by check, against the day before."""
import json, os
import unittest

from test_claims import Base


class Daily(Base):
    def entry(self, day, check, result="block", tried="git push", at="09:00:00"):
        os.makedirs(os.path.join(self.p, ".rulestop", "log"), exist_ok=True)
        line = {"time": "%sT%s+00:00" % (day, at), "group": check, "result": result, "text": "Push stopped: x",
                "tried": tried, "why": "no reason was logged"}
        self.put(os.path.join(".rulestop", "log", day[:7] + ".jsonl"), json.dumps(line) + "\n", "a")

    def daily(self, *args):
        r = self.run_py("report.py", "--daily", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_counts_against_the_day_before(self):
        self.entry("2026-03-01", "gate")
        for n, tried in enumerate(("git push", "git push", "git merge x")):
            self.entry("2026-03-02", "gate", tried=tried, at="09:00:0%d" % n)
        self.entry("2026-03-02", "figures", "would-block", "reply one")
        said = self.daily()
        self.assertIn("2026-03-02", said)
        self.assertIn("2026-03-01", said)
        self.assertRegex(said, r"gate\s+stopped 2 \(day before 1\)")
        self.assertRegex(said, r"figures\s+noted 1 \(day before 0\)")
        self.assertRegex(said, r"Stopped the same thing most often: gate, 2 times: git push")
        self.assertIn('Say to your agent: "', said)
        self.assertIn("log the reason with gate.sh", said)

    def test_nothing_tried_twice(self):
        self.entry("2026-03-02", "gate")
        said = self.daily()
        self.assertIn("Nothing was stopped twice", said)
        self.assertNotIn("Say to your agent", said)

    def test_the_line_for_a_scheduler_is_printed_and_nothing_is_set_up(self):
        self.entry("2026-03-02", "gate")
        before = sorted(os.listdir(self.p))
        said = self.daily()
        self.assertIn("report.py", said)
        self.assertIn("--daily", said)
        self.assertIn("Nothing is set up", said)
        self.assertEqual(sorted(os.listdir(self.p)), before)

    def test_no_log_yet(self):
        said = self.daily()
        self.assertIn("nothing has been stopped, warned or recorded here", said)

    def test_only_other_results_in_the_log(self):
        self.entry("2026-03-02", "gate", "no-reason")
        self.assertIn("Nothing was stopped or noted", self.daily())

    def test_help_and_unknown_option(self):
        r = self.run_py("report.py", "--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--daily", r.stdout)
        r = self.run_py("report.py", "--dayly")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
