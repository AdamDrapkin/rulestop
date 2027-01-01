"""The merge refusal names steps; each one, run word for word, passes.
The commands are text handed to the check, then run in throwaway folders."""
import os, re, unittest

from test_round3 import Merging

# the reason script as each system's refusal names it
GATE = r'python "[^"]+gate\.py"' if os.name == "nt" else r'bash "[^"]+gate\.sh"'
STEP = re.compile(r'git switch -c [^\s,]+ [^\s,]+|git switch [^\s,&]+(?=, then)|git merge --no-edit [^\s,]+'
                  r'|' + GATE + r' merge "<what and why>"|git switch [^\s,]+ && git merge [^\s,]+')


class NamedSteps(Merging):
    def remote_branch(self):
        self.sh("git update-ref refs/remotes/backup/main feature && git branch -q -D feature")

    def main_moves(self):
        self.sh("git switch -q main && echo two > b && git add b && git commit -qm two")

    def follow(self, refused):
        self.assertRefused(refused, "Merge stopped")
        todo = refused.stderr.split("What to do: ")[1].split(" Write the reason")[0]
        steps = [s.rstrip(".") for s in STEP.findall(todo)]
        self.assertTrue(steps and "&&" in steps[-1], todo)
        for step in steps:
            step = step.replace("<what and why>", "bring it in, made up")
            self.assertAllowed(self.bash(step))
            r = self.sh(step)
            self.assertEqual(r.returncode, 0, step + "\n" + r.stdout + r.stderr)
        self.assertEqual(self.sh("git merge-base --is-ancestor HEAD main && test -f a").returncode, 0, todo)
        return todo

    def test_a_branch_from_another_computer(self):
        self.remote_branch()
        self.follow(self.merge("git switch main && git merge backup/main"))

    def test_main_has_commits_the_branch_lacks(self):
        self.remote_branch()
        self.main_moves()
        self.assertIn("git merge --no-edit main", self.follow(self.merge("git switch main && git merge backup/main")))

    def test_a_local_branch_that_lacks_main(self):
        self.main_moves()
        self.follow(self.merge("git switch main && git merge feature"))

    def test_the_tests_have_not_passed(self):
        self.remote_branch()
        r = self.merge("git merge backup/main")
        self.assertIn("tests have not passed", r.stderr)
        self.follow(r)

    def test_a_taken_name_is_not_used(self):
        self.remote_branch()
        self.sh("git branch -q backup-main main")
        self.assertIn("git switch -c backup-main-2 backup/main", self.follow(self.merge("git merge backup/main")))

    def test_a_name_that_is_not_plain_is_not_put_in_a_command(self):
        self.sh("git update-ref 'refs/remotes/backup/a;id' feature")
        r = self.merge("git merge 'backup/a;id'")
        self.assertRefused(r, "Merge stopped")
        self.assertNotIn("git switch -c", r.stderr)


if __name__ == "__main__":
    unittest.main()
