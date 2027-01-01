"""docs/try-other-tools.md says what a person sees on a first try. Held here to what the program does."""
import os, re, subprocess, unittest

from test_adapters import Tools
from test_claims import Base

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = {"codex": "Codex", "cursor": "Cursor's old command line", "antigravity": "Antigravity", "gemini": "Gemini CLI",
         "grok": "Grok Build", "copilot": "Copilot CLI"}
FILES = {"codex": ".codex/hooks.json", "cursor": ".cursor/hooks.json", "antigravity": ".agents/hooks.json",
         "gemini": ".gemini/settings.json", "grok": ".grok/hooks/rulestop.json", "copilot": ".github/hooks/rulestop.json"}


def part(head):
    with open(os.path.join(ROOT, "docs", "try-other-tools.md"), encoding="utf-8") as f:
        page = f.read()
    return " ".join(page.split("\n## " + head, 1)[1].split("\n## ", 1)[0].split())


class TryPage(Tools, Base):
    def test_a_refusal_that_starts_otherwise_is_named(self):
        seen = part("What you should see")
        for tool, name in TOOLS.items():
            with self.subTest(tool):
                if not self.command(tool, "git push origin main").startswith("Push stopped"):
                    self.assertIn(name + " puts", seen)

    def test_it_says_the_agent_may_log_a_reason_and_push_again(self):
        said = self.command("codex", "git push origin main")
        self.assertIn("gate.sh", said)
        gate = os.path.join(ROOT, "scripts", "gate.sh")
        r = subprocess.run(["bash", gate, "push", "asked"], cwd=self.p, capture_output=True, text=True,
                           env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIsNone(self.command("codex", "git push origin main"))
        self.assertIn("log a reason and try again", part("What you should see"))

    def test_the_start_hook_needs_no_pack(self):
        for tool in TOOLS:
            r = self.connect(tool)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(self.p, FILES[tool]), encoding="utf-8") as f:
                has = " %s start " % tool in f.read()
            self.assertEqual(has, tool != "grok", tool)
        said = part("A new session gets the next step")
        self.assertIn("adds a session-start hook whether or not the Handover pack is on", said)

    def test_the_words_a_newcomer_meets_first(self):
        top = " ".join(part("1. Make").split())
        with open(os.path.join(ROOT, "docs", "try-other-tools.md"), encoding="utf-8") as f:
            intro = " ".join(f.read().split("\n## ", 1)[0].split())
        self.assertIn("A hook is", intro)
        self.assertIn("user.email", top)
        self.assertIn("questions", top)
        self.assertIn("--forget", part("Undo"))
        self.assertIn(".rulestop/", part("Undo"))


if __name__ == "__main__":
    unittest.main()
