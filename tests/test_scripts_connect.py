"""connect.py says what it did, and changes nothing where there is nothing to do."""
import os, unittest

from test_claims import Base


class Connect(Base):
    setup_rules = False

    def test_remove_with_nothing_connected_says_so(self):
        for tool in ("codex", "gemini", "antigravity"):
            r = self.run_py("connect.py", tool, "--remove")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("removed ", r.stdout)
            self.assertNotIn("took Rulestop out", r.stdout)
            self.assertIn("was not changed", r.stdout)

    def test_remove_leaves_a_file_without_our_hooks_as_it_was(self):
        text = '{"hooks":{"stop":[{"command":"true"}]}}'
        os.mkdir(os.path.join(self.p, ".cursor"))
        self.put(os.path.join(self.p, ".cursor", "hooks.json"), text)
        r = self.run_py("connect.py", "cursor", "--remove")
        with open(os.path.join(self.p, ".cursor", "hooks.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), text)
        self.assertIn("was not changed", r.stdout)

    def test_git_outside_a_repository_sets_nothing_up(self):
        other = os.path.join(self.top, "plain")
        os.mkdir(other)
        r = self.run_py("connect.py", "git", "--project", other)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(os.listdir(other), [], r.stdout)

    def test_a_wrong_tool_is_named(self):
        r = self.run_py("connect.py", "codx")
        self.assertEqual(r.returncode, 1)
        self.assertIn("'codx' is not a tool", r.stdout)

    def test_project_without_a_folder(self):
        r = self.run_py("connect.py", "codex", "--project")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--project needs a folder", r.stdout)

    def test_project_folder_that_is_not_there(self):
        r = self.run_py("connect.py", "codex", "--project", os.path.join(self.top, "nope"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("there is no folder", r.stdout)


if __name__ == "__main__":
    unittest.main()
