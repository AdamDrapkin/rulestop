"""next_session.py prints the line that starts the next session, only from a handover that is whole."""
import os, unittest

from test_claims import Base

PARTS = ("Asked", "Done and how it was checked", "Not done", "Waiting on the person", "Next step", "Files")
TOOLS = ("claude -p ", "codex exec ", "gemini -p ", "grok -p ", "copilot -p ", "agy -p ")


class Next(Base):
    def handover(self, rel="HANDOVER.md", **other):
        body = "<!-- rulestop handover -->\n# Handover\n\n"
        for part in PARTS:
            text = other.get(part.split()[0].lower(), "Nothing.")
            if text is not None:
                body += "## %s\n%s\n\n" % (part, text)
        self.put(rel, body)

    def commit(self):
        self.sh("git add -A && git commit -qm work")

    def ask(self, *args):
        r = self.run_py("next_session.py", *args)
        return r.returncode, r.stdout + r.stderr

    def test_a_whole_handover_gives_one_line_for_each_tool_that_names_one(self):
        self.handover()
        self.commit()
        code, out = self.ask()
        self.assertEqual(code, 0, out)
        for tool in TOOLS:
            line = [x for x in out.split("\n") if x.strip().startswith(tool)]
            self.assertEqual(len(line), 1, (tool, out))
            self.assertIn("HANDOVER.md", line[0])
        for words in ("Nothing was started", "none was tried"):
            self.assertIn(words, out)
        self.assertNotIn("cursor-agent", out)

    def test_twenty_whole_handovers_of_ordinary_work_pass(self):
        ordinary = [{"next": "Ask them which colour."}, {"next": "Run the tests."}, {"done": "`ls` showed the files."},
                    {"waiting": "Which day to send it?"}, {"not": "The page was not looked at on a phone."},
                    {"files": "`RULES.md`"}, {"files": "None."}, {"next": "Write notes.md from the call."},
                    {"asked": "\"Make the header blue.\""}, {"next": "Commit, then push when they say so."}]
        ordinary += [{"done": "Step %d was done." % n} for n in range(10)]
        self.put("RULES.md", "rules\n")
        false = []
        for case in ordinary:
            self.handover(**case)
            self.commit()
            code, out = self.ask()
            if code or "claude -p " not in out:
                false.append((case, out))
        self.assertEqual((len(ordinary), false), (20, []))

    def test_a_missing_or_empty_part_gives_no_line(self):
        for case in ({"next": None}, {"files": ""}, {"asked": None}):
            self.handover(**case)
            self.commit()
            code, out = self.ask()
            self.assertEqual(code, 1, out)
            self.assertNotIn(" -p ", out)
            self.assertIn({"next": "Next step", "files": "Files", "asked": "Asked"}[list(case)[0]], out)

    def test_an_uncommitted_file_it_does_not_name_gives_no_line(self):
        self.handover()
        self.commit()
        self.put("draft.py", "x\n")
        code, out = self.ask()
        self.assertEqual(code, 1, out)
        self.assertIn("draft.py", out)
        self.assertNotIn(" -p ", out)
        self.handover(files="`draft.py`, not committed.")
        self.assertEqual(self.ask()[0], 0)

    def test_no_file_a_closed_one_and_a_named_one(self):
        code, out = self.ask()
        self.assertEqual(code, 1, out)
        self.assertIn("HANDOVER.md", out)
        os.makedirs(os.path.join(self.p, "handovers"))
        self.handover("handovers/shop-signs.md")
        self.commit()
        code, out = self.ask("shop-signs")
        self.assertEqual(code, 0, out)
        self.assertIn('claude -p "Read handovers/shop-signs.md', out)
        self.assertEqual(self.run_py("handover.py", "close", "shop-signs").returncode, 0)
        self.commit()
        self.assertEqual(self.ask("shop-signs")[0], 1)
        self.assertEqual(self.ask("../x")[0], 2)

    def test_help_prints_and_reads_nothing(self):
        code, out = self.ask("--help")
        self.assertEqual(code, 0)
        self.assertIn("next_session.py", out)


if __name__ == "__main__":
    unittest.main()
