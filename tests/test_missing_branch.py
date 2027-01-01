"""A merge of a branch that does not exist is told so, and not that the main branch is ahead of it."""
import unittest

from test_claims import Base


class MissingBranch(Base):
    def setUp(self):
        super().setUp()
        self.config(test_command="true")
        self.sh("git add RULES.md .rulestop && git commit -qm rules")

    def test_it_says_git_does_not_know_it(self):
        for cmd in ("git merge nosuchbranch", "git merge --no-ff nosuchbranch"):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertRefused(r, "git does not know nosuchbranch")
                self.assertNotIn("has commits", r.stderr)

    def test_a_branch_that_is_behind_is_still_told_so(self):
        self.sh("git branch old && git commit -q --allow-empty -m two")
        self.assertRefused(self.bash("git merge old"), "main has commits that old does not")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
