"""docs/install.md, try-other-tools.md and other-tools.md held to what the program does now."""
import json, os, unittest

from test_adapters import Tools
from test_claims import Base, ROOT


def page(name):
    with open(os.path.join(ROOT, "docs", name), encoding="utf-8") as f:
        return " ".join(f.read().split())


class Install(Base):
    setup_rules = False

    def test_the_questions_setup_prints_are_named_and_their_lines_allowed(self):
        r = self.run_py("setup.py", "--test-command", "npm test")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for flag in ("--git-hooks", "--ask", "--work"):
            self.assertIn(flag, r.stdout)
            self.assertAllowed(self.bash('python3 "/x/scripts/setup.py" %s' % (flag + " 1" if flag == "--work" else flag)))
        said = page("install.md").split("## 5. Tell the person")[1].split("## ")[0]
        for words in ("questions for the person", "git itself", "asked before a merge", "what the agents do here",
                      "only on their answer"):
            self.assertIn(words, said)


class TryNames(unittest.TestCase):
    def test_a_command_name_that_was_run_is_not_called_assumed(self):
        with open(os.path.join(ROOT, "tests", "real", "results.json"), encoding="utf-8") as f:
            ran = f.read()
        self.assertIn('"grok"', ran)
        self.assertIn('"copilot"', ran)
        self.assertNotIn("command name assumed", page("try-other-tools.md"))


class Copies(Tools, Base):
    def test_a_copied_plugin_is_renewed_by_connecting_again_and_the_page_says_so(self):
        config = os.path.join(self.top, "config")
        self.env = dict(self.env, XDG_CONFIG_HOME=config, HERMES_HOME=os.path.join(self.top, "hermes"))
        os.mkdir(self.env["HERMES_HOME"])
        for tool, copy, head in (("opencode", os.path.join(config, "opencode", "plugins", "rulestop", "index.js"), "OpenCode"),
                                 ("hermes", os.path.join(self.top, "hermes", "plugins", "rulestop", "__init__.py"),
                                  "Hermes Agent")):
            with self.subTest(tool):
                r = self.connect(tool)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                with open(copy, "rb") as f:
                    new = f.read()
                with open(copy, "wb") as f:
                    f.write(b"old\n")
                self.assertEqual(self.connect(tool).returncode, 0)
                with open(copy, "rb") as f:
                    self.assertEqual(f.read(), new)
                with open(os.path.join(ROOT, "docs", "other-tools.md"), encoding="utf-8") as f:
                    part = " ".join(f.read().split("\n## " + head + "\n")[1].split("\n## ")[0].split())
                self.assertIn("after you update the code you cloned, run the line again", part)


if __name__ == "__main__":
    unittest.main()
