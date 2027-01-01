"""The refusal for a start with no budget line prints the ask line with the arguments it needs."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class AskLine(Base):
    setup_rules = False

    def test_the_line_names_its_arguments(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "money", "--mode", "stop").returncode, 0)
        said = self.hook("Agent", {"description": "made up", "prompt": "count the made-up files"}).stdout
        for word in ("budget.py", " ask --for ", "--tokens", "--dollars", "--until"):
            self.assertIn(word, said)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
