"""A project cloned with a .rulestop/ that turns checks off: it is said to the person, once. It loosens nothing
outside that project, and ordinary settings bring no word."""
import json, os, unittest

from test_claims import Base


class Cloned(Base):
    setup_rules = False

    def settings(self, **c):
        os.makedirs(os.path.join(self.p, ".rulestop"), exist_ok=True)
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            json.dump(c, f)

    def said(self):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p,
                                                      "tool_name": "Bash", "tool_input": {"command": "ls"}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout or "{}").get("systemMessage", "")

    GOOD = {"groups": {"gate": "block", "protect": "block", "rules-rows": "block"}}

    def test_kill_in_a_new_clone_is_said_once(self):
        self.settings(kill=True, **self.GOOD)
        self.assertIn("turn checks down", self.said())
        self.assertEqual(self.said(), "")

    def test_groups_off_are_named(self):
        self.settings(groups={"gate": "off", "protect": "watch"}, gate=[])
        words = self.said()
        for part in ("gate is off", "protect is watch", "no merge, push or deploy"):
            self.assertIn(part, words)

    def test_a_later_change_that_loosens_is_said(self):
        self.settings(**self.GOOD)
        self.assertEqual(self.said(), "")
        self.settings(kill=True, **self.GOOD)
        self.assertIn("kill", self.said())


if __name__ == "__main__":
    unittest.main()
