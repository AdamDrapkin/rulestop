"""The question put to the person before a merge, a push or a deploy ("ask": true) is not switched off by a branch change,
a pull, a merge, a rebase or a stash. The commands below are test data or run in a made-up folder of the test's own."""
import json, os, unittest

from test_dayone import Raw

SETTINGS = ".rulestop/enforcement.json"


class AskStaysOn(Raw):
    def setUp(self):
        super().setUp()
        home = os.path.join(self.top, "home")
        os.mkdir(home)
        self.env.update(HOME=home, USERPROFILE=home)
        self.env.pop("CLAUDECODE", None)      # the person's own terminal, where a test stands in for them
        self.git("add -A && git commit -q -m set-up")

    def git(self, rest):
        r = self.sh("git " + rest)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def save(self, value, message=None):
        """The saved "ask" becomes `value` (None takes the line out); committed when there is a message."""
        c = json.loads(self.get(SETTINGS))
        if value is None:
            c.pop("ask", None)
        else:
            c["ask"] = value
        self.put(SETTINGS, json.dumps(c, indent=2) + "\n")
        if message:
            self.git("commit -q -a --allow-empty -m " + message)

    def branch_with_ask_on(self, main_value=False):
        """main saves `main_value`, a branch saves true; the check has seen the branch."""
        self.save(main_value, "base") if main_value is not False else None
        self.git("checkout -q -b work")
        self.save(True, "ask-on")
        self.seen()

    def seen(self):
        """An ordinary check, which is where the settings in force are remembered."""
        return self.answer("Bash", {"command": "git status"})

    def asked(self, cmd="git push", kind="push"):
        self.logged(kind)
        return self.decision("Bash", {"command": cmd})

    def test_a_branch_change_leaves_it_on_and_names_it(self):
        for value in (False, None, "no", 0, "false"):
            with self.subTest(value=value):
                self.setUp()
                self.save(value, "other")
                self.git("checkout -q -b work")
                self.save(True, "ask-on")
                self.seen()
                self.git("checkout -q main")
                said = json.dumps(self.seen())
                self.assertIn("the question put to you before a merge, a push or a deploy", said)
                self.assertIn("--accept-settings", said)
                self.assertEqual(self.asked(), "ask")

    def test_a_detached_head_leaves_it_on(self):
        self.branch_with_ask_on()
        self.git("checkout -q --detach main")
        self.seen()
        self.assertEqual(self.asked(), "ask")

    def test_a_merge_a_pull_and_a_rebase_leave_it_on(self):
        for how in ("merge -q --ff-only other", "pull -q --ff-only . other", "rebase -q other"):
            with self.subTest(how):
                self.setUp()
                self.save(True, "ask-on")
                self.seen()
                self.git("checkout -q -b other")
                self.save(False, "ask-off")
                self.git("checkout -q main")
                self.git(how)
                self.seen()
                self.assertEqual(self.asked(), "ask")

    def test_a_stash_leaves_it_on(self):
        self.save(True)
        self.seen()
        self.git("stash -q")
        self.seen()
        self.assertEqual(self.asked(), "ask")

    def test_the_switch_in_the_same_command_as_the_merge_is_asked(self):
        self.branch_with_ask_on()
        self.git("branch topic")
        self.logged("merge")
        self.assertEqual(self.decision("Bash", {"command": "git checkout main && git merge topic"}), "ask")

    def test_a_worktree_of_a_branch_that_has_it_off_still_asks(self):
        self.save(True, "ask-on")
        self.seen()
        self.git("checkout -q -b off")
        self.save(False, "ask-off")
        self.git("checkout -q main")
        self.seen()
        tree = os.path.join(self.top, "tree")
        self.git('worktree add -q "%s" off' % tree.replace("\\", "/"))
        self.p = tree
        self.env["CLAUDE_PROJECT_DIR"] = tree
        self.seen()
        self.assertEqual(self.asked(), "ask")

    def test_a_pull_that_turns_it_on_counts_at_once(self):
        self.git("checkout -q -b other")
        self.save(True, "ask-on")
        self.git("checkout -q main")
        self.seen()
        self.git("merge -q --ff-only other")
        self.assertNotIn("rulestop warning", json.dumps(self.seen()))
        self.assertEqual(self.asked(), "ask")

    def test_a_person_who_switched_it_off_is_not_asked_again(self):
        self.save(True, "ask-on")
        self.seen()
        self.save(False)
        self.seen()
        self.git("commit -q -a -m ask-off")
        self.git("checkout -q -b later")
        self.seen()
        self.assertIsNone(self.asked())

    def test_their_own_yes_to_a_pulled_change_ends_it(self):
        self.branch_with_ask_on()
        self.git("checkout -q main")
        self.seen()
        r = self.run_py("setup.py", "--accept-settings")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.seen()
        self.assertIsNone(self.asked())

    def test_a_project_that_never_had_it_on_hears_nothing(self):
        self.git("checkout -q -b work")
        self.seen()
        self.save(None, "no-line")
        self.git("checkout -q main")
        self.assertNotIn("rulestop warning", json.dumps(self.seen()))
        self.assertIsNone(self.asked())


if __name__ == "__main__":
    unittest.main()
