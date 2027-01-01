""""log": "checks" in enforcement.json: the log keeps which check acted and when, and no command, name or address."""
import glob, json, os, unittest

from test_claims import Base

COMMAND = "git push https://example.invalid/pat.made-up side"


class QuietLog(Base):
    def settings(self, **more):
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path) as f:
            c = json.load(f)
        c.update(more)
        with open(path, "w") as f:
            json.dump(c, f)

    def push(self):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": COMMAND}}
        return self.run_py("guard.py", stdin=json.dumps(d))

    def written(self):
        return "".join(open(f).read() for f in glob.glob(os.path.join(self.p, ".rulestop", "log", "*.jsonl")))

    def test_only_the_check_and_the_time(self):
        self.settings(log="checks")
        self.assertEqual(self.push().returncode, 2)
        said = self.written()
        for word in ("made-up", "example.invalid", "side"):
            self.assertNotIn(word, said)
        entry = json.loads(said.split("\n")[0])
        self.assertEqual(sorted(entry), ["group", "result", "time"])
        self.assertEqual((entry["group"], entry["result"]), ("gate", "block"))
        r = self.run_py("report.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("gate", r.stdout)

    def test_it_holds_when_another_setting_is_mistyped(self):
        self.settings(log="checks", ask="yes")
        self.assertEqual(self.push().returncode, 2)
        self.assertNotIn("made-up", self.written())

    def test_without_the_setting_the_log_is_as_before(self):
        self.assertEqual(self.push().returncode, 2)
        self.assertIn("made-up", self.written())
        self.settings(log="full")
        self.assertEqual(self.push().returncode, 2)
        self.assertNotIn("is not a setting", self.push().stdout)

    def test_a_wrong_value_is_said(self):
        self.settings(log="none")
        self.assertIn('\\"log\\" must be', self.push().stdout)


if __name__ == "__main__":
    unittest.main()
