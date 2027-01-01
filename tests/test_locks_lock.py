"""From a written rule to a lock: tried first, noted first, and offered as a stop only on a record with real use."""
import json, time, unittest

from test_claims import Base
from test_repeats import Planted

ENTRY = {"name": "no-publish", "tool": "Bash", "match": r"(^|[;&|\n]\s*)npm\s+publish(?=\s|$)",
         "reason": "npm publish is not run here.", "fix": "Ask the person to publish.", "mode": "watch"}
TRY = ["--stop", "npm publish", "--pass", "npm test"]


class Lock(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py").returncode, 0)

    def locks(self, *args):
        r = self.run_py("locks.py", *args)
        return r.returncode, r.stdout + r.stderr

    def add(self, entry=ENTRY, rule="Never publish by hand"):
        r = self.run_py("setup.py", "--add-check", json.dumps(entry), "--add-rule", rule, *TRY)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def used(self, days, each, command="npm publish --dry-run", ago=10):
        """A record of real actions, and a check that has stood since before them."""
        self.put(".rulestop/state/session-record.jsonl", "".join(
            json.dumps({"t": int(time.time()) - d * 86400 - 60, "tool": "claude", "session": "s", "name": "Bash",
                        "what": {"command": command}, "failed": False}) + "\n" for d in range(days) for _ in range(each)), "a")
        held = json.loads(self.get(".rulestop/state/locks.json"))
        held["no-publish"]["since"] = int(time.time()) - ago * 86400
        self.put(".rulestop/state/locks.json", json.dumps(held))

    def test_a_proposal_is_tried_and_nothing_is_written(self):
        code, out = self.locks("try", json.dumps(ENTRY), *TRY)
        self.assertEqual(code, 0, out)
        self.assertIn("npm publish is not run here.", out)
        self.assertIn("Nothing was written", out)
        self.assertNotIn("no-publish", self.get(".rulestop/checks.json") if self.sh("ls .rulestop").stdout.count("checks.json") else "")
        code, out = self.locks("try", json.dumps(ENTRY), "--stop", "npm test", "--pass", "ls")
        self.assertEqual(code, 1, out)

    def test_a_rule_that_is_written_down_as_held_by_nothing_is_named_so(self):
        self.assertEqual(self.run_py("setup.py", "--add-rule", "Be kind to customers").returncode, 0)
        out = self.locks()[1]
        self.assertIn("Be kind to customers", out.split("\nNO CHECK HOLDS IT")[1])

    def test_hardly_any_use_is_not_clean(self):
        self.add()
        out = self.locks("ready")[1]
        self.assertIn("not enough use", out)
        self.assertNotIn("--change-check", out)
        self.used(1, 40)
        self.assertNotIn("--change-check", self.locks("ready")[1], "forty uses on one day")
        self.used(9, 5, command="ls")
        self.assertNotIn("--change-check", self.locks("ready")[1], "commands the check has nothing to say about")

    def test_only_reading_a_folder_is_no_use_of_its_check(self):
        self.put("prices.md", "ferns\n")
        entry = {"name": "no-publish", "files": "prices.md", "never": "delete", "reason": "The prices is kept.",
                 "fix": "Ask.", "mode": "watch"}
        self.assertEqual(self.run_py("setup.py", "--add-check", json.dumps(entry)).returncode, 0)
        self.used(9, 5, command="cat prices.md")
        self.assertIn("0 uses", self.locks("ready")[1])

    def test_a_clean_record_is_offered_and_nothing_is_switched(self):
        self.add()
        self.used(6, 4)
        self.bash("npm publish")                 # noted, not refused
        code, out = self.locks("ready")
        self.assertIn("24 uses on 6 days", out)
        self.assertIn("--change-check", out)
        self.assertIn('"mode": "block"', out)
        self.assertIn("npm publish", out.split("would have refused")[1])
        self.assertIn('"watch"', self.get(".rulestop/checks.json"), "never switched by itself")

    def test_one_false_alarm_and_it_waits_until_mended(self):
        self.add()
        self.used(6, 4)
        self.assertEqual(self.locks("wrong", "no-publish", "that was a dry run")[0], 0)
        out = self.locks("ready")[1]
        self.assertIn("that was a dry run", out)
        self.assertNotIn("MAY BE OFFERED", out)
        mended = dict(ENTRY, match=ENTRY["match"] + "(?!.*--dry-run)")
        self.put(".rulestop/checks.json", json.dumps([mended]))
        out = self.locks("ready")[1]
        self.assertIn("not enough use", out, "a mended check starts its record again")
        self.assertNotIn("dry run", out)

    def test_a_check_that_failed_to_run_is_not_clean(self):
        self.add()
        self.used(6, 4)
        self.sh("mkdir -p .rulestop/log")
        self.put(".rulestop/log/%s.jsonl" % time.strftime("%Y-%m-%d"), json.dumps(
            {"time": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()), "group": "no-publish",
             "result": "error", "text": "x"}) + "\n", "a")
        self.assertNotIn("--change-check", self.locks("ready")[1])

    def test_a_broken_checks_file_is_said_and_not_a_crash(self):
        self.put(".rulestop/checks.json", "{")
        code, out = self.locks("ready")
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", out)

    def test_past_sessions_are_read_only_on_a_yes(self):
        code, out = self.locks("--past")
        self.assertEqual(code, 2, out)
        self.assertIn("May I read", out)


if __name__ == "__main__":
    unittest.main()


class Past(Planted):
    def test_the_most_broken_rule_comes_first(self):
        self.history()
        self.rules("- Be kind.\n- Never use `rm -rf`.\n")
        r = self.run_py("locks.py", "--past", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        written = r.stdout.split("\nONLY WRITTEN\n")[1]
        self.assertLess(written.index("rm -rf"), written.index("Be kind"), r.stdout)
        self.assertIn("broken in past sessions: 1", written)
