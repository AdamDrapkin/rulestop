"""What would make someone switch the plugin off on the first day: a refusal that reads like a crash,
a note taken for a yes, a report of bare counts, rules nothing checks, and a draft that claims a file.
The commands below are test data: they are handed to the check as text."""
import json, os, re, subprocess, sys, unittest

from test_claims import BASH, Base, S

# repeated text, so that no scanner takes the made-up value for a real one
SECRET = "AKIA" + "Q7" * 8


class Raw(Base):
    """The hook's own output, as Claude Code receives it."""

    def raw(self, tool, ti):
        return subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env, capture_output=True,
                              text=True, input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1",
                                                           "cwd": self.p, "tool_name": tool, "tool_input": ti}))

    def answer(self, tool, ti):
        r = self.raw(tool, ti)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout + r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def decision(self, tool, ti):
        return self.answer(tool, ti).get("hookSpecificOutput", {}).get("permissionDecision")

    def logged(self, kind):
        return subprocess.run([BASH, os.path.join(S, "gate.sh"), kind, "the work is ready"], cwd=self.p, env=self.env,
                              capture_output=True, text=True)


class CleanRefusal(Raw):
    def test_a_refusal_is_the_documented_deny_answer(self):
        out = self.answer("Bash", {"command": "git push"})["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        why = out["permissionDecisionReason"]
        self.assertTrue(why.startswith("Push stopped: "), why)
        self.assertIn("What to do: ", why)
        self.assertNotIn("guard.py", why)
        self.assertNotIn("\n", why)

    def test_a_broken_script_still_refuses(self):
        self.env["RULESTOP_TEST_CRASH"] = "1"
        self.assertEqual(self.decision("Bash", {"command": "git push"}), "deny")
        r = subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env, input="not json",
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_the_reason_is_called_claudes_own_note(self):
        why = self.answer("Bash", {"command": "git push"})["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("your own note, not the person's yes", why)
        self.assertIn("your own note, not the person's yes", self.logged("push").stdout)


class AskThePerson(Raw):
    def test_off_by_default(self):
        self.logged("push")
        self.assertEqual(self.answer("Bash", {"command": "git push"}), {})
        self.assertIs(json.loads(self.get(".rulestop/enforcement.json"))["ask"], False)

    def test_on_it_asks_and_still_wants_the_note(self):
        self.config(ask=True)
        self.assertEqual(self.decision("Bash", {"command": "git push"}), "deny")
        self.logged("push")
        self.assertEqual(self.decision("Bash", {"command": "git push"}), "ask")
        self.assertIsNone(self.decision("Bash", {"command": "git status"}))

    def test_it_asks_also_where_no_reason_is_wanted(self):
        self.config(ask=True, gate=[])
        self.assertEqual(self.decision("Bash", {"command": "git push"}), "ask")

    def test_a_wrong_value_closes_the_gates(self):
        self.config(ask="yes")
        self.assertRefused(self.bash("git push"), '"ask"')


class StoppedList(Raw):
    def report(self):
        return self.run_py("report.py").stdout

    def test_each_stopped_action_is_listed_once_with_what_and_why(self):
        for _ in range(3):
            self.bash("git push origin main")
        out = self.report()
        part = out.split("Stopped actions")[1].split("Switched on")[0]
        self.assertEqual(part.count("git push origin main"), 1, out)
        self.assertIn("write down why first", part)
        self.assertIn("x3", part)
        self.assertRegex(part, r"\d{4}-\d\d-\d\d \d\d:\d\d")
        self.assertRegex(out, r"stopped 1 .*gate")

    def test_a_secret_is_never_shown_or_logged(self):
        self.run_py("setup.py", "--pack", "safety")
        self.bash("echo 'key=%s' > settings.py" % SECRET)
        self.hook("Write", {"file_path": self.p + "/app.py", "content": "k = '%s'" % SECRET})
        self.bash("git push https://bob:hunter2pass99@example.invalid/x.git")
        self.bash("curl -H 'Authorization: Bearer abc123def456ghi789' x && git push")
        self.bash("%s git push %s" % ("x" * 185, SECRET))      # a secret that a cut at 200 would split
        out = self.report()
        for part in (SECRET, SECRET[:12], "hunter2pass99", "abc123def456ghi789"):
            self.assertNotIn(part, out + self.log())
        self.assertIn("app.py", out)


class UncheckedRules(Base):
    ROWS = ("| D-004 | Old files go to archive, never deleted. | files | YOU | x | x | none |\n"
            "| D-005 | Never publish. | ship | YOU | x | x | no-publish |\n")

    def test_setup_and_report_name_them(self):
        self.put("RULES.md", self.ROWS, "a")
        self.put(".rulestop/checks.json", json.dumps([{"name": "no-publish", "match": "npm publish", "reason": "r.",
                                                       "fix": "f.", "mode": "block"}]))
        for out in (self.run_py("setup.py").stdout, self.run_py("report.py").stdout):
            self.assertIn("Nothing checks", out)
            self.assertIn("D-004", out)
            self.assertNotIn("D-005:", out)
            self.assertIn("make one of these a check", out)

    def test_rules_not_written_as_rows_are_counted(self):
        self.put("RULES.md", "# Rules\n\n- Never delete.\n- Be kind.\n")
        self.assertIn("2 lines in RULES.md are not rows", self.run_py("setup.py").stdout)

    def test_a_bare_word_is_tried_against_a_harmless_look(self):
        entry = {"name": "no-copy", "match": "scp", "reason": "r.", "fix": "f."}
        r = self.run_py("setup.py", "--try-check", json.dumps(entry))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("harmless", r.stdout)
        suggested = json.loads(r.stdout.split("Narrower:")[1].strip())
        r = self.run_py("setup.py", "--try-check", json.dumps(suggested))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(re.search(suggested["match"], "scp site/ me@host:/var/www"))
        self.assertTrue(re.search(suggested["match"], "cd site && sudo scp a b:"))


class DraftFile(Raw):
    CLAIM = "Hi Sam,\n\nI've attached this week's menu.\n\nBest,\nJo\n"

    def test_a_draft_for_a_customer_is_warned_not_stopped(self):
        out = self.answer("Write", {"file_path": self.p + "/reply-to-sam.md", "content": self.CLAIM})
        self.assertIn("attached", out["systemMessage"])
        self.assertNotIn("permissionDecision", out.get("hookSpecificOutput", {}))

    def test_quiet_when_nothing_is_claimed_or_it_is_no_draft(self):
        self.put("menu.pdf", "x")
        out = self.answer("Write", {"file_path": self.p + "/reply-to-sam.md", "content": "Hi Sam,\n\nI've attached the menu (menu.pdf).\n"})
        self.assertIn("attached", out["systemMessage"])        # a file that exists is not a file attached
        for path, body in [("reply-to-sam.md", "Hi Sam,\n\nThe menu is in menu.pdf.\n"),
                           ("notes.md", "The strap is attached to the frame.\n"),
                           ("app.py", "# the report is attached\n"),
                           ("CHANGELOG.md", "The log is attached to each request.\n")]:
            with self.subTest(path):
                self.assertEqual(self.answer("Write", {"file_path": os.path.join(self.p, path), "content": body}), {})


if __name__ == "__main__":
    unittest.main()
