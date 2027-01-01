"""What a third day of ordinary tasks was stopped at, each beside a harmful cousin that stays refused.
The commands below are test data: they are handed to the check as text."""
import json, os, re, time, unittest

from test_dayone import Raw

USED = (r"the reason logged at \d\d:\d\d was used by the last command this check let through, "
        r"whether or not that command then ran")
AGAIN = "if your tool itself turned the command down, change the command the way your tool says first"
FIRST = "write down why first"


class UsedReason(Raw):
    def why(self, ti, tool="Bash"):
        out = self.answer(tool, ti)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        return out["permissionDecisionReason"]

    def used(self, why):
        self.assertRegex(why, USED)
        self.assertIn(AGAIN, why.replace("If your", "if your"))
        self.assertNotIn(FIRST, why)

    def test_a_used_reason_is_named_and_lets_nothing_through(self):
        for kind, cmd in (("push", "git push"), ("deploy", "vercel deploy --prod")):
            with self.subTest(kind):
                self.assertEqual(self.logged(kind).returncode, 0)
                self.assertIsNone(self.decision("Bash", {"command": cmd}))
                for _ in range(2):                                 # still refused, however often it is asked
                    why = self.why({"command": cmd})
                    self.used(why)
                    self.assertIn('%s" %s' % ("gate.py" if os.name == "nt" else "gate.sh", kind), why)
                    self.assertIn("not the person's yes", why)

    def test_a_connected_push_says_it_too(self):
        ti = {"owner": "o", "repo": "r"}
        self.logged("push")
        self.assertIsNone(self.decision("mcp__github__push_files", ti))
        self.used(self.why(ti, "mcp__github__push_files"))

    def test_logged_again_it_passes_once(self):
        self.logged("push")
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        self.why({"command": "git push"})
        self.logged("push")
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        self.used(self.why({"command": "git push"}))

    def test_without_a_reason_of_that_kind_the_words_are_as_before(self):
        self.assertIn(FIRST, self.why({"command": "git push"}))
        self.logged("push")
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        self.assertIn(FIRST, self.why({"command": "vercel deploy --prod"}))     # a used push says nothing of a deploy

    def test_a_used_reason_stays_used_when_the_clock_jumped(self):
        self.logged("push")
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        state = ".rulestop/state/gate-used.json"
        was = json.loads(self.get(state))                        # as after a jump of the clock: the entry looks old
        self.put(state, json.dumps({k: time.time() - 7200 for k in was}))
        self.used(self.why({"command": "git push"}))

    def test_a_cut_list_of_used_reasons_is_not_read_as_empty(self):
        self.logged("push")
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        state = ".rulestop/state/gate-used.json"
        self.put(state, self.get(state) + "1.0}")                # the tail a write stopped half way would leave
        self.used(self.why({"command": "git push"}))
        self.logged("push")                                      # a new reason still counts, once
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        self.used(self.why({"command": "git push"}))

    def test_an_old_used_reason_is_not_named(self):
        self.logged("push")
        self.assertIsNone(self.decision("Bash", {"command": "git push"}))
        log = ".rulestop/gate-log.tsv"
        self.put(log, re.sub(r"(?m)^\d{4}", "2000", self.get(log)))
        self.assertIn(FIRST, self.why({"command": "git push"}))


class NewFiles(Raw):
    """A merge asked for while the folder holds files git does not know."""

    def setUp(self):
        super().setUp()
        self.config(test_command="true")
        self.sh("git add -A && git commit -qm rules && git switch -qc topic")
        self.put("kept.txt", "a\n")
        self.sh("git add kept.txt && git commit -qm kept")

    def merge(self):
        r = self.logged("merge")
        return r.returncode, r.stdout + r.stderr

    def test_only_new_files_are_told_what_to_do_and_still_refused(self):
        self.sh("mkdir server && echo x > server/made.txt")
        code, said = self.merge()
        self.assertEqual(code, 1, said)
        self.assertIn("new and not in git", said)
        for way in ("Commit them", ".gitignore", "a build or a deploy makes them", "move them out"):
            self.assertIn(way, said)
        self.assertIn("?? server/", said)
        self.assertIn("No reason was logged.", said)
        self.assertNotIn("Commit or remove them", said)

    def test_an_untracked_test_file_is_still_refused(self):
        self.put("test_new.py", "raise SystemExit(1)\n")
        code, said = self.merge()
        self.assertEqual(code, 1, said)
        self.assertNotIn("Running your tests", said)

    def test_a_changed_file_beside_a_new_one_keeps_the_old_words(self):
        self.put("kept.txt", "b\n")
        self.put("new.txt", "x\n")
        code, said = self.merge()
        self.assertEqual(code, 1, said)
        self.assertIn("there are changes that are not committed", said)
        self.assertNotIn("new and not in git", said)


if __name__ == "__main__":
    unittest.main()
