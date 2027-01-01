"""scripts/try_result.py says what a live try really showed, from the log alone. The inputs here are made up."""
import json, unittest

from test_adapters import Tools, recorded
from test_claims import Base


class TryResult(Tools, Base):
    def result(self, tool):
        r = self.run_py("try_result.py", tool, "--project", self.p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_nothing_is_seen_before_a_try(self):
        out = self.result("grok")
        for line in ("refuse: not seen", "allow: not seen", "file write: not seen"):
            self.assertIn(line, out)

    def test_each_of_the_three_is_seen_only_when_it_happened(self):
        self.assertIsNone(self.command("grok", "git status"))
        out = self.result("grok")
        self.assertIn("allow: seen", out)
        self.assertIn("refuse: not seen", out)
        self.assertIn("file write: not seen", out)
        self.assertIn("Push stopped", self.command("grok", "git push origin main"))
        self.assertIsNone(self.write("grok", "notes.txt", "hello"))
        out = self.result("grok")
        for line in ("refuse: seen", "allow: seen", "file write: seen, let through"):
            self.assertIn(line, out)
        self.assertIn("refuse: not seen", self.result("copilot"))

    def test_an_input_not_read_is_no_refusal_by_a_rule(self):
        d = recorded("copilot-write")
        d.update(cwd=self.p, tool_input={"file_body": "PRIVATE"})
        self.assertIn("could not read", self.answer(self.adapt("copilot", "pre", d), "copilot"))
        out = self.result("copilot")
        self.assertIn("refuse: not seen", out)
        self.assertIn("file write: not seen", out)
        self.assertIn("file_body", out)
        self.assertNotIn("PRIVATE", out)

    def test_another_tools_name_is_needed(self):
        self.assertEqual(self.run_py("try_result.py", "vim").returncode, 2)


if __name__ == "__main__":
    unittest.main()
