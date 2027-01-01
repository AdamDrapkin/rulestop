"""organize.py, run by hand: what it says about broken settings and words it does not know."""
import os, unittest

from test_claims import Base


class ByHand(Base):
    def test_look_says_a_broken_settings_file_of_claude_cannot_be_read(self):
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)
        self.put(os.path.join(self.p, ".claude", "settings.json"), '{"hooks": [1,')
        out = self.run_py("organize.py", "look").stdout
        self.assertIn(".claude/settings.json cannot be read", out.split("WHAT EACH HOOK RUNS")[1])

    def test_look_says_broken_rulestop_settings_cannot_be_read(self):
        self.put(os.path.join(self.p, ".rulestop", "enforcement.json"), "{broken")
        out = self.run_py("organize.py", "look").stdout
        self.assertIn(".rulestop/enforcement.json cannot be read", out)

    def test_look_raises_no_alarm_where_there_are_no_settings_at_all(self):
        import shutil
        bare = os.path.join(self.top, "bare")
        os.makedirs(bare)
        self.put(os.path.join(bare, "CLAUDE.md"), "# Shop\n")
        self.p = bare
        self.env = dict(self.env, CLAUDE_PROJECT_DIR=bare)
        out = self.run_py("organize.py", "look").stdout
        self.assertIn("WHAT EACH HOOK RUNS", out)
        self.assertNotIn("BROKEN SETTINGS", out)

    def test_a_wrong_word_is_named(self):
        r = self.run_py("organize.py", "lok")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("'lok'", r.stdout)

    def test_offer_no_says_so_when_it_cannot_remember(self):
        self.put(os.path.join(self.top, "not-a-folder"), "x")
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "not-a-folder")
        r = self.run_py("organize.py", "offer", "no")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("Nothing was changed", r.stdout)


if __name__ == "__main__":
    unittest.main()
