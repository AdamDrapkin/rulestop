"""setup.py does what its help says: no order is half read, and it says what it did."""
import os, unittest

from test_claims import Base, rmtree


class Person(Base):
    """As a person runs it in their own terminal: not an agent's call."""

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)


class Empty(Person):
    setup_rules = False

    def setUp(self):
        super().setUp()

    def refused(self, *args):
        r = self.run_py("setup.py", *args)
        self.assertNotEqual(r.returncode, 0, "%s: %s" % (args, r.stdout))
        self.assertIn("Nothing was", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop")), args)
        return r.stdout

    def test_an_option_that_only_goes_with_another_sets_nothing_up(self):
        self.assertIn("--pack", self.refused("--mode", "warn"))
        self.assertIn("--archive-first", self.refused("--archive-to", "old"))
        self.assertIn("--try-check", self.refused("--try-text", "hello"))

    def test_test_command_with_no_command_sets_nothing_up(self):
        self.refused("--test-command")
        self.refused("--test-command", "--ask")

    def test_accept_settings_where_nothing_is_set_up(self):
        r = self.run_py("setup.py", "--accept-settings")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("Accepted", r.stdout)

    def test_git_hooks_outside_git_is_not_a_success(self):
        self.p = os.path.join(self.top, "plain")
        os.mkdir(self.p)
        self.env = dict(self.env, CLAUDE_PROJECT_DIR=self.p, GIT_CEILING_DIRECTORIES=self.top)
        r = self.run_py("setup.py", "--git-hooks")
        self.assertIn("no git hooks installed", r.stdout)
        self.assertNotEqual(r.returncode, 0)

    def test_it_says_when_there_is_nothing_to_remove(self):
        for flag in ("--remove-roles", "--remove-git-hooks"):
            r = self.run_py("setup.py", flag)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("nothing was changed", r.stdout.lower(), flag)

    def test_a_missing_value_is_asked_for_in_plain_words(self):
        for flag in ("--pack", "--pack-off", "--role"):
            self.assertIn("%s needs a name" % flag, self.run_py("setup.py", flag).stdout)
        said = self.run_py("setup.py", "--try-check").stdout
        self.assertIn("--try-check needs", said)
        self.assertNotIn("Expecting value", said)


class Elsewhere(Person):
    """Removing it in one project must not leave the trial folder on without a word."""

    def trial(self):
        trial = os.path.join(self.top, "home", "rulestop")
        os.makedirs(trial)
        first = dict(self.env)
        self.env = dict(first, CLAUDE_PROJECT_DIR=trial)
        r = self.run_py("setup.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.env = first
        return trial

    def test_forget_names_the_other_folders_still_switched_on(self):
        trial = self.trial()
        said = self.run_py("setup.py", "--forget").stdout
        self.assertIn("Still switched on", said)
        self.assertIn(trial, said)
        self.assertIn("--forget", said.split("Still switched on")[1])

    def test_forget_is_quiet_about_others_when_there_are_none(self):
        self.assertNotIn("Still switched on", self.run_py("setup.py", "--forget").stdout)

    def test_a_forgotten_or_deleted_folder_is_not_named(self):
        trial = self.trial()
        rmtree(trial)
        self.assertNotIn("Still switched on", self.run_py("setup.py", "--forget").stdout)


class Broken(Person):
    def test_broken_settings_are_not_accepted_or_approved(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write('{"gate": [')
        for flag in ("--accept-settings", "--approve-command"):
            r = self.run_py("setup.py", flag)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("enforcement.json", r.stdout)


if __name__ == "__main__":
    unittest.main()
