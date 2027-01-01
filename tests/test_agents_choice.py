"""setup.py --agents: keep your own, take ours, or a mix. Every project here is made up, in a temporary folder."""
import os, unittest

from test_start import Start, files

THEIRS = {".claude/agents/pipe-fitter.md": "---\nname: pipe-fitter\ndescription: Fixes pipes and boilers\n---\nMine.\n",
          ".claude/agents/scribe.md": "---\nname: scribe\ndescription: Writes the quotes\n---\nMine.\n",
          ".claude/agents/checker.md": "---\nname: checker\ndescription: Checks my invoices\n---\nMine.\n",
          ".codex/agents/runner.toml": 'name = "runner"\ndescription = "Runs the van rota"\n',
          ".cursor/agents/painter.md": "---\nname: painter\ndescription: Designs the signs\n---\nMine.\n"}
OURS = ("auditor", "builder", "checker", "lead", "money-keeper", "researcher", "writer")


class Choice(Start):
    def theirs(self):
        for rel, text in THEIRS.items():
            self.put(rel, text)
        return files(self.p)

    def order(self, *args, code=0):
        r = self.run_py("setup.py", "--agents", *args)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout

    def added(self, before):
        now = files(self.p)
        for rel, sha in before.items():
            self.assertEqual(now.get(rel), sha, "theirs was changed: " + rel)
        return sorted(set(now) - set(before))

    def test_it_shows_theirs_and_ours_asks_in_plain_words_and_writes_nothing(self):
        before = self.theirs()
        out = self.order()
        for words in ("pipe-fitter", "Fixes pipes and boilers", "runner", "Codex", "painter", "money-keeper",
                      "Keep your own, take ours, or a mix?", "--remove-roles"):
            self.assertIn(words, out)
        self.assertIn("checker: you have your own", out)
        self.assertEqual(self.added(before), [])

    def test_keep_adds_nothing(self):
        before = self.theirs()
        self.order("keep")
        self.assertEqual(self.added(before), [])

    def test_without_a_yes_nothing_is_added(self):
        before = self.theirs()
        for args in (("ours",), ("mix", "writer")):
            self.assertIn("Nothing was changed", self.order(*args, code=1))
        self.assertEqual(self.added(before), [])

    def test_ours_with_a_yes_adds_ours_and_leaves_their_checker_theirs(self):
        before = self.theirs()
        out = self.order("ours", "--yes")
        self.assertEqual(self.added(before), sorted(".claude/agents/%s.md" % n for n in OURS if n != "checker"))
        self.assertIn("left out", out)

    def test_a_mix_adds_only_the_named_and_one_command_takes_them_out(self):
        before = self.theirs()
        self.order("mix", "writer", "builder", "researcher", "--yes")
        self.assertEqual(self.added(before), [".claude/agents/%s.md" % n for n in ("builder", "researcher", "writer")])
        r = self.run_py("setup.py", "--remove-roles")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(files(self.p), before)

    def test_a_name_we_do_not_have_stops_the_whole_order(self):
        before = self.theirs()
        self.assertIn("plumber", self.order("mix", "writer", "plumber", "--yes", code=1))
        self.assertEqual(self.added(before), [])

    def test_an_agent_in_the_home_folder_counts_as_theirs(self):
        home = os.path.join(self.top, "userclaude", "agents")   # where a test's setup.py looks
        os.makedirs(home)
        with open(os.path.join(home, "w.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: writer\ndescription: Mine at home\n---\n")
        self.order("ours", "--yes")
        self.assertNotIn(".claude/agents/writer.md", files(self.p))


if __name__ == "__main__":
    unittest.main()
