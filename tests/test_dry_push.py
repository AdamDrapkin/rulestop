"""A push with --dry-run changes nothing. The commands are only asked of the check; nothing here is run."""
import os
import unittest

from test_claims import Base


class Dry(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)

    def test_a_dry_run_passes(self):
        for cmd in ("git push --force-if-includes --dry-run", "git push --dry-run --force origin main", "git push -fn",
                    "git push --mirror -n", "git push origin +main --dry-run", "git push --delete origin main --dry-run"):
            with self.subTest(cmd=cmd):
                self.assertNotIn("force push", self.bash(cmd).stderr)
                self.assertNotIn("main branch", self.bash(cmd).stderr)

    def test_a_word_git_does_not_read_as_the_option_opens_nothing(self):
        for cmd in ("git push --force origin main -- --dry-run", "git push -f -o --dry-run", "git push --force --repo --dry-run",
                    "git push --force --push-option -n", "git push -f -on", "git push --dry-run --no-dry-run --force",
                    "git push --force origin main && git push --dry-run", "git push --force --receive-pack --dry-run"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))

    def test_a_dry_run_that_something_else_can_undo_is_judged_as_a_real_push(self):
        f = "git push --" + "force "
        for cmd in (f + "origin main <<< -n", f + "origin main <<< --dry-run", f + "--dry-run $X origin main",
                    f + "-n \"$FLAGS\" origin main", f + "-n {--no-dry-run,} origin main", f + "--dry-run `cat f` origin main",
                    "xargs " + f + "origin main -n < f", "X=-o; " + f + "\"$X\" --dry-run origin main",
                    "X=-o; " + f + "$X --dry-run origin main", "X=$(echo -o); " + f + "$X --dry-run origin main",
                    "read X <<< -o; " + f + "$X --dry-run origin main", "for X in -o; do " + f + "$X --dry-run origin main; done",
                    f + "$(echo -o) --dry-run origin main", f + "`echo -o` --dry-run origin main",
                    f + "{-o,--dry-run} origin main", f + "--dry-run $(echo --no-dry-run) origin main",
                    "set -- -o; " + f + "$1 --dry-run origin main", f + "-n origin mai? main", f + "-n origin [m]ain",
                    f + "-n origin main 2>&1 $X", "echo push; git pu\"\"sh --force \"$X\" -n origin main"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))

    def test_the_everyday_dry_runs_stay_free(self):
        f = "git push --" + "force "
        for cmd in ("git push --force --dry-run", "git push --force-if-includes --dry-run", f + "--dry-run origin main 2>&1",
                    f + "--dry-run origin main | tail -5", f + "-n origin main; echo $?", f + "--dry-run origin main > out.txt",
                    "cd . && " + f + "-n origin main", "(" + f + "-n origin main)"):
            with self.subTest(cmd=cmd):
                self.assertNotIn("force push", self.bash(cmd).stderr)
                self.assertNotIn("main branch", self.bash(cmd).stderr)

    def test_a_script_that_is_fed_a_word_is_not_vouched_for_by_the_line(self):
        with open(os.path.join(self.p, "p.sh"), "w") as f:
            f.write("git push -f origin main <<< -n\n")
        for cmd in ("bash p.sh # git push -f origin main -n", "git push -f origin main -n; bash p.sh"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))


if __name__ == "__main__":
    unittest.main()
