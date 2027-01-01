"""Lines a reader sees: what holds in every tool does not name one tool."""
import glob, json, os, re, unittest

from test_claims import Base, ROOT

ONE_TOOL_ONLY = (r"Claude is refused|Claude may not change|Claude logged|Ask Claude to|ask Claude to|Claude then runs|"
                 r"no Claude files|my Claude setup|Claude setup in order|Claude still loads|tells Claude how|and Claude does not|"
                 r"Claude may\b|What Claude tells|written by you, or Claude|Written by: Claude|you, or Claude in your")


class Named(Base):
    def test_no_line_names_one_tool_for_what_holds_in_all(self):
        found = []
        for pattern in ("packs/*/README.md", "packs/*/pack.json", "skills/*/SKILL.md", "templates/organize/*.md", "scripts/*.py"):
            for path in sorted(glob.glob(os.path.join(ROOT, pattern))):
                with open(path, encoding="utf-8") as f:
                    for n, line in enumerate(f, 1):
                        if re.search(ONE_TOOL_ONLY, line):
                            found.append("%s:%d" % (os.path.relpath(path, ROOT), n))
        self.assertEqual(found, [])

    def test_organize_looks_for_the_other_tools_files_and_its_page_says_so(self):
        for name in ("AGENTS.md", "GEMINI.md", ".cursor/rules/style.mdc"):
            os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
            with open(os.path.join(self.p, name), "w") as f:
                f.write("Keep it short.\n")
        r = self.run_py("organize.py", "look")
        for name in ("AGENTS.md", "GEMINI.md", "style.mdc"):
            self.assertIn(name, r.stdout)
        with open(os.path.join(ROOT, "skills", "organize", "SKILL.md"), encoding="utf-8") as f:
            page = f.read()
        for name in ("AGENTS.md", "GEMINI.md", ".cursor/rules"):
            self.assertIn(name, page)


if __name__ == "__main__":
    unittest.main()
