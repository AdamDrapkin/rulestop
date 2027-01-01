"""Several checks on one call give one answer: counted, numbered, each with who gave it. All made up."""
import json, os, sys, unittest

from test_claims import Base, ROOT

sys.path.insert(0, os.path.join(ROOT, "scripts"))


class TwoAnswers(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        self.run_py("setup.py", "--pack", "safety", "--mode", "stop")

    def said(self, command):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": self.p,
                        "tool_input": {"command": command}, "session_id": "s", "permission_mode": "default"}))
        got = json.loads(r.stdout)["hookSpecificOutput"]
        return got["permissionDecision"], got["permissionDecisionReason"]

    def test_two_refusals_are_counted_numbered_and_named(self):
        decision, why = self.said("rm -rf /")
        self.assertEqual(decision, "deny")
        lines = why.split("\n")
        self.assertEqual(lines[0], "2 checks refused this call.")
        self.assertIn("(Refused by the core, protect.)", lines[1])
        self.assertIn("(Refused by pack safety, check delete-outside.)", lines[2])
        self.assertEqual([l[:3] for l in lines[1:3]], ["1. ", "2. "])
        self.assertEqual(why.count("Then tell the person"), 1)

    def test_one_refusal_has_no_count_and_says_who(self):
        why = self.said("git push --force origin main && echo done")[1]
        self.assertIn("pack safety, check force-push", why)

    def test_one_refusal_and_a_note_are_one_answer(self):
        self.run_py("setup.py", "--pack", "safety", "--mode", "warn")
        why = self.said("git push --force origin main")[1]
        self.assertEqual(why.split("\n")[0], "1 check refused this call.")
        self.assertIn("\nNote: Push note: safety/force-push", why)

    def test_two_questions_are_numbered(self):
        self.put(".rulestop/checks.json", json.dumps([
            {"name": n, "match": w, "reason": "%s?" % w, "fix": "Ask.", "mode": "block", "ask": True}
            for n, w in (("a", "alpha"), ("b", "beta"))]))
        decision, why = self.said("echo alpha beta")
        self.assertEqual(decision, "ask")
        self.assertTrue(why.startswith("Rulestop asks you 2 things"), why)
        self.assertIn("\n2. ", why)
        self.assertIn("(Asked by your check b.)", why)

    def test_the_short_form_keeps_the_first_reason(self):
        from adapters import grok
        why = self.said("rm -rf /")[1]
        short = grok.answer(why)["reason"]
        self.assertLessEqual(len(short), grok.ROOM)
        self.assertTrue(short.startswith("2 refusals. First: What to do: "), short)
        self.assertIn("Change stopped", short)
        self.assertNotIn("2. ", short)


if __name__ == "__main__":
    unittest.main()
