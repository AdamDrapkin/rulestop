"""A pull from this project's own folder is a merge, however the folder is written."""
import unittest

from test_round3 import Merging


class PullFromOwnFolder(Merging):
    def test_a_pull_from_this_folder_counts_as_a_merge(self):
        for cmd in ("git pull ./ feature", 'git pull "%s" feature' % self.p, "git pull %s/.git feature" % self.p,
                    "git pull --no-ff ./ feature"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.merge(cmd), "Merge stopped")
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.assertAllowed(self.merge("git pull ./ feature"))

    def test_ordinary_lines_pass(self):
        for cmd in ("git pull", "git pull origin feature", "git pull --rebase", "git pull -q", "git pull --ff-only",
                    "git pull upstream feature", "git pull ../elsewhere feature", "git pull /nowhere/else feature",
                    "git pull https://example.invalid/r.git feature", "git pull git@example.invalid:r.git",
                    "git fetch ./ feature", "git fetch .", "git log ./", "git status .", "git diff ./",
                    "git add ./", "git pull --help", "git pull --abort", "git pull origin", "git pull -v origin feature",
                    "ls ./", "git show feature:a", "git branch -a"):
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.merge(cmd))


del Merging
if __name__ == "__main__":
    unittest.main()
