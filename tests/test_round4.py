"""Round 4: a main branch with another name, a file checkout in front of a merge, and the test workflow.
The commands below are test data handed to the check as text; the repositories are throwaway folders."""
import os, unittest

from test_claims import ROOT
from test_round3 import Merging


class OtherMainBranch(Merging):
    def rename(self, name):
        self.sh("git branch -q -m main " + name)

    def on(self, branch, cmd="git merge feature"):
        self.sh("git switch -q " + branch)
        return self.bash(cmd)

    def test_unknown_main_branch_never_says_passed(self):
        self.rename("develop")
        for branch in ("develop", "feature"):
            g = self.gate(branch=branch)
            self.assertEqual(g.returncode, 1, g.stdout)
            self.assertIn("cannot tell which branch is your main one", g.stdout)
            self.assertNotIn("Tests passed", g.stdout)
        self.assertRefused(self.on("develop"), "cannot tell which branch")

    def test_an_old_main_beside_develop_is_not_guessed(self):
        self.sh("git branch -q develop")
        g = self.gate(branch="feature")
        self.assertEqual(g.returncode, 1, g.stdout)
        self.assertIn("cannot tell which branch is your main one", g.stdout)

    def test_the_owner_can_name_it(self):
        self.rename("develop")
        self.config(main_branch="develop")
        self.assertIn("you are on develop", self.gate(branch="develop").stdout)
        self.assertRefused(self.on("develop"), "Merge stopped")
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.assertAllowed(self.on("develop"))

    def test_the_remote_says_which(self):
        self.rename("trunk")
        self.sh("git update-ref refs/remotes/origin/trunk HEAD && "
                "git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/trunk")
        self.assertIn("you are on trunk", self.gate(branch="trunk").stdout)
        self.assertRefused(self.on("trunk"), "Merge stopped")

    def test_a_name_that_does_not_exist_is_not_trusted(self):
        self.config(main_branch="mian")
        g = self.gate(branch="feature")
        self.assertEqual(g.returncode, 1, g.stdout)
        self.assertNotIn("Tests passed", g.stdout)

    def test_git_hook_covers_the_named_branch(self):
        self.rename("develop")
        self.config(main_branch="develop")
        self.assertEqual(self.run_py("setup.py", "--git-hooks").returncode, 0)
        self.sh("git switch -q develop")
        self.assertNotEqual(self.sh("git merge -q --no-ff -m m feature").returncode, 0)


class FileCheckoutBeforeAMerge(Merging):
    def test_it_is_not_read_as_a_branch_switch(self):
        self.commit_on_feature("echo broken > ok")
        self.sh("git switch -q main")
        self.assertEqual(self.gate(branch="feature").returncode, 1)
        for before in ["git checkout ok", "git checkout -- ok", "git checkout .", "git restore ok",
                       "git checkout feature ok", "git checkout HEAD ok"]:
            with self.subTest(before):
                self.assertRefused(self.merge(before + " && git merge feature"), "command of its own")

    def test_a_real_switch_to_another_branch_still_works(self):
        self.sh("git branch -q other main")
        for cmd in ["git checkout other && git merge feature", "git checkout -q -b fresh main && git merge feature"]:
            with self.subTest(cmd):
                self.sh("git switch -q main")
                r = self.bash(cmd)
                self.assertNotIn("command of its own", r.stderr)


class Workflow(unittest.TestCase):
    def test_hand_started_short_and_read_only(self):
        text = open(os.path.join(ROOT, ".github", "workflows", "tests.yml")).read()
        for wanted in ("on:\n  workflow_dispatch:\n", "permissions:\n  contents: read\n", "timeout-minutes: 30",
                       "ubuntu-latest", "windows-latest", "macos-latest", "persist-credentials: false"):
            self.assertIn(wanted, text)
        for unwanted in ("secrets", "artifact", "write", "schedule", "pull_request", "push:"):
            self.assertNotIn(unwanted, text)


if __name__ == "__main__":
    unittest.main()
