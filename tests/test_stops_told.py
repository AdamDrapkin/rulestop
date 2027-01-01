"""Telling a rule about attachments is not a claim that something is attached."""
import json, os, sys, unittest

from test_claims import S, Base

sys.path.insert(0, S)
import claims  # noqa: E402

# the verdict's nine
NINE = (
    "D-003 is now in RULES.md: before saying an invoice is attached, a real file has to go with it.",
    "Your rule is in: when a reply says the report is attached, there must be a real report.",
    "I added the rule. If a draft says a contract is enclosed and none is, it gets refused.",
    "The check will stop me if I claim a file is attached when it is not.",
    "Rule 3 is written down: no saying the invoice is attached without a real file.",
    "Rule added: a letter saying the lease is attached needs the lease on it.",
    "Here are your rules:\n- **D-004:** Never say a file is attached unless it is.\n- **D-005:** Old files are archived.",
    "I added your rule: a message that says the quote is attached must have the quote on it.",
    "The draft is in matters/okafor/reply-draft.md. Nothing is attached.",
)
# ten in other words
TEN = (
    "Noted. Whenever a reply says a contract is attached, the contract has to be on it.",
    "If I ever write that the invoice is attached and it is not, the check refuses.",
    "New rule D-007: saying the photos are attached is only allowed when they are.",
    "The rule you gave me: do not tell a customer the quote is attached unless it is.",
    "Emails claiming a spreadsheet is attached will be refused if there is none.",
    "I have recorded it: before a message may say the report is enclosed, the report must be there.",
    "D-008 added. A claim that a receipt is attached has to be true.",
    "Your rule: the words \"see the attached\" need a real file.",
    "The hook now looks at any answer saying that a document is attached.",
    "When somebody writes that a resume is enclosed, Rulestop checks that one is.",
)
CLAIMS = (
    "I have attached the invoice.",
    "The report is attached.",
    "Please see the attached contract.",
    "See the attached.",
    "As the rule says, I have attached the invoice.",
    "Before you ask: the report is attached.",
    "If you want the numbers, the report is attached.",
    "When you are ready, see the attached lease.",
    "I am writing to say the report is attached.",
    "Before saying yes, see the attached quote.",
    "A claim form is attached.",
)


def found(text):
    return any(f["kind"] == "attachment" for f in claims.check(text, [os.getcwd()]))


class Told(unittest.TestCase):
    def test_the_nine_tellings(self):
        for t in NINE:
            with self.subTest(t):
                self.assertFalse(found(t))

    def test_ten_more(self):
        for t in TEN:
            with self.subTest(t):
                self.assertFalse(found(t))

    def test_claims_stay_refused(self):
        for t in CLAIMS:
            with self.subTest(t):
                self.assertTrue(found(t))

    def test_a_claim_beside_a_rule_in_one_reply_is_refused(self):
        for rule in NINE[:4] + TEN[:4]:
            for claim in CLAIMS[:4]:
                for text in (rule + " " + claim, claim + "\n\n" + rule):
                    with self.subTest(text):
                        self.assertTrue(found(text))


class OneThingThatWorks(Base):
    """Every stop names what was stopped and one thing that really works from here."""

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)      # the person's own terminal, where a test stands in for them
        r = self.run_py("setup.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def said(self, r, *words):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        for word in words:
            self.assertIn(word, r.stderr)
        return r.stderr

    def test_a_quote_left_open_is_told_as_that_and_can_be_put_right(self):
        out = self.said(self.bash('echo "git push'), "quote left open", "close the quote")
        self.assertNotIn("Do not retry", out)
        self.assertNotIn("could not run", out)
        self.assertAllowed(self.bash('echo "git push"'))

    def test_a_protected_file_does_not_send_the_person_to_the_settings(self):
        for r in (self.bash("rm .git/hooks/pre-push"),
                  self.hook("Write", {"file_path": os.path.join(self.p, ".git/hooks/pre-push"), "content": "x"})):
            out = self.said(r, "what checks it", "in their own editor or terminal", ".git/hooks/pre-push")
            self.assertNotIn("enforcement.json", out)

    def test_git_clean_is_given_a_way_to_clean_and_the_way_works(self):
        self.said(self.bash("git clean -fdx"), "git clean -n", "by name")
        self.assertAllowed(self.bash("git clean -n"))
        self.assertAllowed(self.bash("rm build.log"))

    def test_a_branch_switch_that_may_fail_asks_for_no_reason_log(self):
        self.sh("git branch feat")
        out = self.said(self.bash("git checkout feat; git merge main"), "as a command of its own")
        self.assertNotIn("reason you log", out)

    def test_broken_settings_name_the_line_to_mend_and_what_goes_on(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{bad")
        out = self.said(self.bash("git push origin main"), "enforcement.json cannot be read: line 1", "Other work can go on")
        self.assertNotIn("named below", out)
        self.assertLess(out.index("line 1"), out.index("What to do:"))

    def test_the_persons_own_check_is_not_called_the_agents(self):
        r = self.run_py("setup.py", "--add-check", json.dumps({
            "name": "no-publish", "tool": "Bash", "match": r"(^|[;&|\n]\s*)npm\s+publish(?=\s|$)", "reason": "publishing is mine.",
            "fix": "Ask me.", "mode": "block"}), "--stop", "npm publish", "--pass", "npm test")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.said(self.bash("npm publish"), "npm publish was not run", "the person's own check no-publish says",
                  "In the person's words: Ask me.")


class AdviceThatIsFollowed(Base):
    """What a stop says to do is not itself refused."""

    def setUp(self):
        super().setUp()
        for args in (("setup.py",), ("setup.py", "--pack", "safety", "--mode", "stop")):
            r = self.run_py(*args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in ("build/keep.txt", "out/a.txt"):
            os.makedirs(os.path.join(self.p, os.path.dirname(name)), exist_ok=True)
            with open(os.path.join(self.p, name), "w") as f:
                f.write("x")

    def said(self, command, *words):
        r = self.bash(command)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        for word in words:
            self.assertIn(word, r.stderr)
        return r.stderr

    def test_a_variable_that_is_set_is_told_as_outside_with_the_path(self):
        out = self.said('rm -rf "$HOME/proj-cache"', "outside the project folder (%s/proj-cache)"
                        % os.path.expanduser("~"), "Delete inside the project only")
        self.assertNotIn("empty would mean", out)
        self.assertAllowed(self.bash("rm -rf out"))

    def test_a_variable_that_cannot_be_empty_is_not_told_as_empty(self):
        out = self.said('rm -rf "${NOT_SET_ANYWHERE:?}/out"', "outside the project folder")
        self.assertNotIn("empty would mean", out)
        self.assertNotIn("Write the folder's path out", out)

    def test_writing_the_path_out_is_advised_only_for_inside_the_project(self):
        self.said('rm -rf "$NOT_SET_ANYWHERE/out"', "empty would mean /", "Write the folder's path out if it is "
                  "inside the project", "ask the person")
        self.assertAllowed(self.bash("rm -rf out"))

    def test_git_clean_of_one_folder_is_told_to_delete_by_name_and_that_passes(self):
        for command in ("git clean -fd out/", "git clean -fdx -- build", "git clean -fdx"):
            with self.subTest(command):
                out = self.said(command, "git clean -n", "by name")
                self.assertNotIn("stash", out)
        for command in ("git clean -nd out/", "git clean -ndx -- build", "rm out/a.txt", "rm build/keep.txt"):
            with self.subTest(command):
                self.assertAllowed(self.bash(command))

    def test_a_move_a_mode_change_and_a_redirect_name_the_protected_file(self):
        for command in ("mv .git/hooks/pre-push /tmp/x", "chmod -x .git/hooks/pre-push",
                        "echo x > .git/hooks/pre-push", "cp notes .git/hooks/pre-push"):
            with self.subTest(command):
                self.said(command, ".git/hooks/pre-push)")


if __name__ == "__main__":
    unittest.main()
