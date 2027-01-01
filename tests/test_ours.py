"""Our own skills: each says when to use it, stays short, and carries nothing of the place it was written."""
import os, re, unittest

from test_claims import ROOT

OURS = {
    "think-and-plan": ("two questions", "Turned down", "prove it wrong", "## Thought through", "tickets/", "wayfinder", "to-tickets"),
    "page-copy": ("source", "{{missing}}", "page-copy-review"),
    "page-copy-review": ("PASS", "FIX FIRST", "FAIL", "Not checked"),
    "page-walk-review": ("frame", "Not checked"),
    "launch-checklist": ("- [ ]", "noindex", "yes"),
    "slips": ("tickets/slips.md", "no check:"),
}
# shapes that belong to one project and never to a general method: rule numbers, prices, home folders, email addresses
PRIVATE = r"\b[A-Z]-\d{3}\b|\$\d|/Users/\w|/home/\w|[\w.]+@[\w-]+\.\w"


class Ours(unittest.TestCase):
    def test_each(self):
        for name, words in OURS.items():
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
                body = f.read()
            self.assertTrue(body.startswith("---\nname: %s\ndescription: " % name), name)
            self.assertRegex(body.split("\n")[2], r"\bUse (when|after|before)\b", name)
            self.assertLess(len(body.split("\n")), 500, name)
            for word in words:
                self.assertIn(word, body, name)
            self.assertIsNone(re.search(PRIVATE, body), name + " " + str(re.search(PRIVATE, body)))


if __name__ == "__main__":
    unittest.main()
