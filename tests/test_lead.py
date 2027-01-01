"""The standing lead's skill says what it does and what it does not."""
import os, unittest

from test_claims import ROOT


class Lead(unittest.TestCase):
    def test_the_lead_skill(self):
        with open(os.path.join(ROOT, "skills", "lead", "SKILL.md"), encoding="utf-8") as f:
            page = f.read()
        for words in ("name: lead", 'handover.py" new', 'handover.py" check', "next step", "goal", "limit",
                      "done looks like", "started by the person", "or by `scripts/relay.py` when the person has started that",
                      "QUESTIONS.md", "two levels above"):
            self.assertIn(words, page)


if __name__ == "__main__":
    unittest.main()
