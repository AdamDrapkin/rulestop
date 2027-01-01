"""The budget and handover skills name commands that are there."""
import os, re, unittest

from test_claims import ROOT


class Skills(unittest.TestCase):
    def test_each_names_its_script_and_commands(self):
        for name, script, words in (("budget", "budget.py", ("ask", "used", "close", "approve", "prices")),
                                    ("handover", "handover.py", ("new", "check")),
                                    ("tdd", "prove.py", ())):
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
                body = f.read()
            self.assertTrue(body.startswith("---\nname: %s\ndescription: " % name), name)
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/scripts/" + script, body)
            with open(os.path.join(ROOT, "scripts", script), encoding="utf-8") as f:
                source = f.read()
            for word in words:
                self.assertRegex(body, r"\b%s\b" % word)
                self.assertIn('"%s"' % word, source)

    def test_tdd_names_the_proof_that_a_test_can_fail(self):
        with open(os.path.join(ROOT, "skills", "tdd", "SKILL.md"), encoding="utf-8") as f:
            body = f.read()
        for word in ('prove.py" path/to/program.py --test "', 'prove.py" --seen'):
            self.assertIn(word, body)

    def test_add_check_sends_a_tests_before_merge_rule_to_the_command_setup_kept(self):
        """Setup had the test command, and asked later for "nothing goes into main while a test fails" the agent,
        which had loaded add-check, said it did not know the command."""
        with open(os.path.join(ROOT, "skills", "add-check", "SKILL.md"), encoding="utf-8") as f:
            body = " ".join(f.read().split())
        for words in ("goes into main while a test fails", ".rulestop/enforcement.json", '"test_command"', "`gate`",
                      "Never say you do not know the command"):
            self.assertIn(words, body)

    def test_organize_is_described_for_the_plain_ways_of_asking(self):
        with open(os.path.join(ROOT, "skills", "organize", "SKILL.md"), encoding="utf-8") as f:
            line = f.read().split("\n")[2]
        for words in ("which rules still count", "contradict each other", "set up for the agent", "grown too long"):
            self.assertIn(words, line)
        self.assertLessEqual(len(line) - len("description: "), 1024)


if __name__ == "__main__":
    import unittest
    unittest.main()
