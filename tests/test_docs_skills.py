"""docs/skills.md against the skills folder, the role files and what the organiser prints."""
import os, re, unittest

from test_claims import Base, ROOT

with open(os.path.join(ROOT, "docs", "skills.md"), encoding="utf-8") as f:
    PAGE = f.read()
FLAT = " ".join(PAGE.split())


class Skills(Base):
    def test_every_skill_that_is_ours_is_named(self):
        missing = []
        for name in sorted(os.listdir(os.path.join(ROOT, "skills"))):
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
                if "Pocock" in f.read():
                    continue                    # his are counted on the page, not listed
            if not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(name), PAGE):
                missing.append(name)
        self.assertEqual(missing, [])

    def organize(self):
        self.put(os.path.join(self.p, "CLAUDE.md"), "# Shop\nA made-up stall.\nNever send mail unasked.\n")
        look = self.run_py("organize.py", "look").stdout
        path = re.search(r"\S+\.json", self.run_py("organize.py", "answers").stdout).group(0)
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        self.put(path, '{"jobs": %s, "scores": [1, 0, 0, 0, 0]}' % str(jobs).replace("'", '"'))
        return look, self.run_py("organize.py", "plan", "--answers", path).stdout

    def test_a_plain_yes_switches_the_reminders_on_and_the_page_says_so(self):
        plan = self.organize()[1]
        self.assertIn("Yes switches them on", plan)
        self.assertIn('"yes, without reminders"', plan)
        self.assertIn('"yes, without reminders"', PAGE)

    def test_the_page_does_not_say_a_list_the_organiser_does_not_make(self):
        look, plan = self.organize()
        self.assertNotRegex(look + plan, r"(?i)nothing checks")
        self.assertNotIn("nothing checks", FLAT)

    def test_the_command_that_puts_files_back_is_named(self):
        self.assertIn('python3 "$R/scripts/organize.py" undo', PAGE)

    def test_the_role_commands_do_what_the_page_says(self):
        self.assertIn("`lead.md`", PAGE.replace("`--role lead`", "`lead.md`"))
        for name in sorted(os.listdir(os.path.join(ROOT, "roles"))):
            self.assertIn(name[:-3].replace("-", " "), FLAT)
        self.assertEqual(self.run_py("setup.py", "--role", "lead").returncode, 0)
        path = os.path.join(self.p, ".claude", "agents", "lead.md")
        self.put(path, "mine\n")
        self.run_py("setup.py", "--role", "all")
        self.assertEqual(self.get(path), "mine\n")

    def test_new_words_are_explained_where_they_first_stand(self):
        first = PAGE.split("## The skills")[0]
        self.assertIn("A skill is", first)
        for words in ("a pack is a set", "A hook is"):
            self.assertIn(words, FLAT)


if __name__ == "__main__":
    unittest.main()
