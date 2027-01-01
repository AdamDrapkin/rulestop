"""Rules marked [always] in RULES.md are with each session and helper from its start."""
import json, unittest

from test_claims import Base

HEAD = "| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n"


def row(n, text, mark=""):
    return "| D-%d | %s %s | all | OWN | said | said | |\n" % (n, text, mark)


class Pins(Base):
    def rules(self, *rows):
        self.put(self.p + "/RULES.md", HEAD + "".join(rows))

    def start(self, **d):
        d = dict({"hook_event_name": "SessionStart", "source": "startup", "session_id": "s1", "cwd": self.p}, **d)
        r = self.run_py("pins.py", stdin=json.dumps(d))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        if not r.stdout:
            return ""
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], d["hook_event_name"])
        return out["additionalContext"]

    def helper(self, kind):
        return self.start(hook_event_name="SubagentStart", agent_id="a1", agent_type=kind)

    def test_off_with_no_mark(self):
        self.rules(*[row(n, "rule number %d, always be kind" % n) for n in range(1, 21)])
        self.assertEqual(self.start(), "")
        self.assertEqual(self.helper("checker"), "")

    def test_for_everyone_and_for_a_role(self):
        self.rules(row(1, "Ask before a send.", "[always]"), row(2, "Name the file.", "[always: checker, builder]"),
                   row(3, "Not marked."))
        lead = self.start()
        self.assertIn("D-1: Ask before a send.", lead)
        self.assertNotIn("D-2", lead)
        self.assertNotIn("D-3", lead)
        for kind in ("checker", "Builder", "rulestop:checker"):
            self.assertIn("D-2: Name the file.", self.helper(kind), kind)
        self.assertNotIn("D-2", self.helper("writer"))
        self.assertIn("D-1", self.helper("writer"))

    def test_again_after_a_summary_and_a_named_session(self):
        self.rules(row(2, "Name the file.", "[always: lead]"))
        self.env["RULESTOP_ROLE"] = "lead"
        self.assertIn("D-2", self.start(source="compact"))
        self.assertNotIn("D-2", self.helper("checker"))     # a helper does not take the session's name

    def test_too_long_says_what_is_left_out(self):
        self.rules(*[row(n, "word " * 90, "[always]") for n in (1, 2, 3)])
        text = self.start()
        self.assertIn("D-2: ", text)
        self.assertNotIn("D-3: ", text)
        self.assertIn("Left out, over 200 words: D-3", text)
        self.assertLess(len(text.split()), 260)

    def test_a_retired_rule_is_not_given(self):
        self.rules(row(1, "Old.", "[always]"))
        self.persons_yes("D-1", "withdrawn")
        self.run_py("rules.py", "set", "D-1", "withdrawn")
        self.assertEqual(self.start(), "")


if __name__ == "__main__":
    unittest.main()
