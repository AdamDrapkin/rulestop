"""A new project asks its agent to write tickets unasked, so the office's board tells the truth; it can be turned off."""
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


class TicketRule(unittest.TestCase):
    def setUp(self):
        self.project, home = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.env = dict(os.environ, HOME=home, USERPROFILE=home, CLAUDE_PROJECT_DIR=self.project)
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        self.rule = os.path.join(self.project, ".claude", "rules", "rulestop-tickets.md")

    def setup_py(self, *flags):
        subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "setup.py")] + list(flags), cwd=self.project,
                       env=self.env, stdin=subprocess.DEVNULL, capture_output=True, check=True)

    def test_a_new_project_is_given_the_rule(self):
        self.setup_py()
        with open(self.rule, encoding="utf-8") as f:
            text = f.read()
        for word in ("tickets/", "Status: claimed", "resolved", "stuck", "Waiting for: person", "deletes this file"):
            self.assertIn(word, text)

    def test_deleted_it_stays_deleted_and_an_older_project_gets_none(self):
        self.setup_py()
        os.remove(self.rule)
        self.setup_py()
        self.assertFalse(os.path.exists(self.rule))

    def test_the_rule_file_does_not_count_as_work_left_uncommitted(self):
        subprocess.run(["git", "init", "-q", self.project], check=True)
        self.setup_py()
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import merge
        self.assertNotIn(".claude", merge.changes(self.project))
        with open(os.path.join(self.project, ".claude", "settings.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertIn(".claude", merge.changes(self.project))

    def test_another_tool_gets_none(self):
        self.setup_py("--no-look")
        self.assertFalse(os.path.exists(self.rule))

    def test_the_persons_own_file_is_left(self):
        os.makedirs(os.path.dirname(self.rule))
        with open(self.rule, "w", encoding="utf-8") as f:
            f.write("mine\n")
        self.setup_py()
        with open(self.rule, encoding="utf-8") as f:
            self.assertEqual(f.read(), "mine\n")


if __name__ == "__main__":
    unittest.main()
