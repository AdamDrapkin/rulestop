"""A switch, checkout or reset that would change rows of RULES.md is asked about, never refused."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class RowsSwitch(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("echo x > a.txt && git add -A && git commit -qm two && git branch same && git switch -qc other")
        text = self.get(self.p + "/RULES.md").rstrip("\n")
        self.put("RULES.md", text + "\n| D-901 | one more | 2026-01-01 | OWN | x |\n| D-902 | and one | 2026-01-01 | OWN | x |\n")
        self.sh("git commit -qam rows && git switch -q - && echo y > a.txt && git commit -qam three && git branch hold")

    def test_asked_with_the_number_of_rows(self):
        for cmd in ("git switch other", "git checkout other", "git reset --hard other", "git checkout other -- RULES.md",
                    "git restore --source other RULES.md", "git checkout -B x other"):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)      # 3: asked, not refused
                self.assertIn("2 rows of RULES.md", r.stdout + r.stderr)

    def test_ordinary_lines_are_not_asked(self):
        for cmd in ("git switch same", "git checkout same", "git switch -c new1", "git checkout -b new2", "git status",
                    "git diff other", "git log other", "git show other:RULES.md", "git checkout -- a.txt",
                    "git restore --staged RULES.md", "git reset HEAD", "git reset --soft HEAD~1", "git reset --hard",
                    "git switch -c new3 same", "git checkout other -- a.txt", "git restore --source other a.txt",
                    "git branch new4 other", "git fetch", "git stash list", "cat RULES.md", "ls", "git checkout main"):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertNotIn("Rulestop asks you: this git command", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
