"""A fault: setup.py --forget keeps this project's record of approved commands (approved/ in the memory folder)."""
import os, unittest

from test_claims import Base


class Forget(Base):
    def test_forget_leaves_nothing_of_the_project_behind(self):
        memory = os.path.join(self.top, "memory")
        self.env = dict(self.env, RULESTOP_MEMORY=memory)
        r = self.run_py("setup.py", "--test-command", "npm test")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.run_py("setup.py", "--forget").returncode, 0)
        left = [os.path.relpath(os.path.join(d, n), memory) for d, _, names in os.walk(memory) for n in names]
        self.assertEqual(left, [])

    def test_forget_keeps_another_projects_approvals(self):
        memory = os.path.join(self.top, "memory")
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        self.env = dict(self.env, RULESTOP_MEMORY=memory)
        self.assertEqual(self.run_py("setup.py", "--test-command", "npm test").returncode, 0)
        mine = os.listdir(os.path.join(memory, "approved"))
        self.p, first = other, self.p
        self.env = dict(self.env, CLAUDE_PROJECT_DIR=other)
        self.assertEqual(self.run_py("setup.py", "--test-command", "make test").returncode, 0)
        theirs = sorted(set(os.listdir(os.path.join(memory, "approved"))) - set(mine))
        self.p, self.env = first, dict(self.env, CLAUDE_PROJECT_DIR=first)
        self.assertEqual(self.run_py("setup.py", "--forget").returncode, 0)
        self.assertEqual(os.listdir(os.path.join(memory, "approved")), theirs)


if __name__ == "__main__":
    unittest.main()
