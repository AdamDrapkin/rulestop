"""git branch -D passes when git itself shows every change of the branch is in main already."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class Squash(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("git branch -M main && printf 'a\\nb\\nc\\nd\\ne\\nf\\ng\\n' > l.txt && git add -A && git commit -qm two")
        self.branch("done", "echo x > x.txt", "echo y > y.txt")
        self.sh("git merge -q --squash done >/dev/null && git commit -qm squashed")
        self.branch("moved", "sed -i.bak s/a/A/ l.txt && rm l.txt.bak")
        self.sh("git merge -q --squash moved >/dev/null && git commit -qm squashed2"
                " && sed -i.bak s/g/G/ l.txt && rm l.txt.bak && git commit -qam later")
        self.branch("picked", "echo p > p.txt")
        self.sh("git cherry-pick picked >/dev/null")

    def branch(self, name, *steps):
        self.sh("git switch -qc %s && " % name + " && ".join(s + " && git add -A && git commit -qm w" for s in steps)
                + " && git switch -q main")

    def test_a_branch_whose_changes_are_all_in_main_passes(self):
        for cmd in ("git branch -D done", "git branch -D moved", "git branch -D picked", "git branch -D done moved picked",
                    "git branch -df done", "git branch --delete --force done", "git -C . branch -D done",
                    "git branch -d done", "git branch -D done && git status"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_anything_else_is_stopped(self):
        self.branch("open", "echo o > o.txt")
        self.branch("half", "echo h > h.txt", "echo i > i.txt")
        self.sh("git checkout half -- h.txt && git commit -qm h")
        self.branch("undone", "echo u > u.txt")
        self.sh("git merge -q --squash undone >/dev/null && git commit -qm u && git rm -q u.txt && git commit -qm revert")
        self.branch("clash", "sed -i.bak s/c/C/ l.txt && rm l.txt.bak")
        self.sh("sed -i.bak s/c/Z/ l.txt && rm l.txt.bak && git commit -qam z")
        self.branch("back", "echo t > t.txt", "git rm -q t.txt")
        for name in ("open", "half", "undone", "clash", "back", "done open"):
            with self.subTest(name):
                self.assertRefused(self.bash("git branch -D " + name), "safety/wipe-work")

    def test_a_merge_driver_of_the_projects_own_is_not_trusted(self):
        self.sh("git config merge.mine.driver true && echo '*.txt merge=mine' > .gitattributes")
        self.branch("open", "echo o > x.txt")
        self.assertRefused(self.bash("git branch -D open"), "safety/wipe-work")

    def test_ordinary_lines_pass(self):
        for cmd in ("git branch", "git branch -a", "git branch new1", "git branch -m done old", "git switch -c n2",
                    "git checkout done", "git log main..done", "git diff main done", "git merge-tree --write-tree main done",
                    "git cherry main done", "git branch --merged", "git branch -v", "git status"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
