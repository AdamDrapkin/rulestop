"""The ready-made roles: agent files copied into a project, never over a file that is there."""
import glob, os

from test_claims import Base, ROOT

NAMES = ["auditor", "builder", "checker", "lead", "money-keeper", "researcher", "writer"]


class Roles(Base):
    def agent(self, name):
        return os.path.join(self.p, ".claude", "agents", name + ".md")

    def test_the_files(self):
        self.assertEqual(sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "roles", "*.md"))), NAMES)
        for n in NAMES:
            with open(os.path.join(ROOT, "roles", n + ".md"), encoding="utf-8") as f:
                body = f.read()
            self.assertTrue(body.startswith("---\nname: %s\ndescription: " % n), n)
            self.assertIn("## May\n", body)
            self.assertIn("## May not\n", body)
            self.assertLessEqual(len(body.split("\n")), 40, n)

    def test_chosen_roles_are_copied(self):
        r = self.run_py("setup.py", "--role", "lead", "--role", "checker")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.agent("lead")))), ["checker.md", "lead.md"])

    def test_nothing_is_overwritten(self):
        os.makedirs(os.path.dirname(self.agent("lead")))
        self.put(self.agent("lead"), "mine")
        r = self.run_py("setup.py", "--role", "all")
        self.assertEqual(self.get(self.agent("lead")), "mine")
        self.assertIn("kept", r.stdout)
        self.assertEqual(len(os.listdir(os.path.dirname(self.agent("lead")))), len(NAMES))

    def test_unknown_role_copies_nothing(self):
        r = self.run_py("setup.py", "--role", "lead", "--role", "boss")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(self.agent("lead")))

    def test_list(self):
        r = self.run_py("setup.py", "--roles")
        for n in NAMES:
            self.assertIn(n, r.stdout)


if __name__ == "__main__":
    import unittest
    unittest.main()
