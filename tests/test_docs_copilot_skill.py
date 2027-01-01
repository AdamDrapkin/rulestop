"""Two pages say what was tried in Copilot CLI. docs/other-tools.md says its own skill tool has not been tried again,
so README.md may not say that it was opened."""
import os, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class CopilotSkillTool(unittest.TestCase):
    def test_the_readme_says_no_more_than_the_page_of_other_tools(self):
        self.assertIn("the skill tool has not been tried again", read("docs", "other-tools.md"))
        row = next(line for line in read("README.md").split("\n") if line.startswith("| [Copilot CLI]("))
        self.assertNotIn("skill tool was opened", row)


if __name__ == "__main__":
    unittest.main()
