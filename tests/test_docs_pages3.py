"""Sentences of the pages that a try showed wrong: what the program does, and what the page says of it."""
import glob, os, shutil, subprocess, tempfile, time, unittest

from test_claims import Base, ROOT


def page(*name):
    with open(os.path.join(ROOT, *name), encoding="utf-8") as f:
        return f.read()


def line(text, start):
    return next(row for row in text.split("\n") if row.startswith(start))


class Setup(Base):
    setup_rules = False

    def said(self, *args):
        r = self.run_py("setup.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_setting_a_mode_does_not_print_the_list_of_packs(self):
        self.said()
        out = self.said("--pack", "money", "--mode", "stop")
        self.assertNotIn("[on, stops]", out)
        self.assertIn("ON: money, stops.", out)
        self.assertIn("[on, stops]", self.said("--packs"))
        row = line(page("README.md"), "In place of `money`")
        self.assertNotIn("prints every pack", row)
        self.assertIn("`ON: money, stops.`", row)

    def test_the_tickets_file_setup_writes_is_said_where_setup_is_described(self):
        self.said()
        self.assertTrue(os.path.isfile(os.path.join(self.p, ".claude", "rules", "rulestop-tickets.md")))
        for name in (("README.md",), ("docs", "install.md")):
            row = line(page(*name), "Setup creates `RULES.md`")
            self.assertIn(".claude/rules/rulestop-tickets.md", row, name)

    def test_the_question_that_has_no_line_is_given_one(self):
        out = self.said().split("\n")
        at = next(i for i, row in enumerate(out) if "Shall I look at how your files are set up" in row)
        self.assertNotIn("organize.py", "\n".join(out[at:at + 2]))
        self.assertIn('organize.py" look', page("docs", "install.md"))

    def test_safety_is_offered_also_on_none(self):
        self.said()
        self.assertIn("safety", self.said("--work", "none").lower())
        self.assertIn("offered whatever the answer, also on `none`", page("docs", "install.md"))


class LeftOver(unittest.TestCase):
    def test_the_removing_steps_name_the_empty_folders(self):
        left = page("docs", "turn-off.md").split("### What is left after these steps")[1].split("\n## ")[0]
        for word in ("`.claude/rules/`", "`.claude/agents/`", "`enabledPlugins`", "`extraKnownMarketplaces`"):
            self.assertIn(word, left)

    def test_the_office_skill_is_removed_only_where_it_was_added(self):
        self.assertIn("if you added it", line(page("office", "README.md"), "3. Remove the skill"))

    def test_the_lessons_page_does_not_say_the_office_is_not_shipped(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "office", "bin", "office.mjs")))
        self.assertNotIn("It is not part of this plugin", page("docs", "lessons.md"))
        self.assertIn("](../office/README.md)", page("docs", "lessons.md"))


@unittest.skipUnless(shutil.which("node"), "the office needs Node")
class Office(unittest.TestCase):
    def test_it_writes_a_record_outside_the_project_and_the_front_page_says_so(self):
        top = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, top, True)
        home, project = os.path.join(top, "home"), os.path.join(top, "project")
        os.makedirs(home), os.makedirs(project)
        env = dict(os.environ, HOME=home, USERPROFILE=home)
        env.pop("CLAUDE_CONFIG_DIR", None)
        env.pop("RULESTOP_MEMORY", None)
        run = subprocess.Popen([shutil.which("node"), os.path.join(ROOT, "office", "bin", "office.mjs"), project],
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(run.wait)
        self.addCleanup(run.kill)
        record = os.path.join(home, ".claude", "rulestop", "office", "*.json")
        for _ in range(100):
            if glob.glob(record):
                break
            time.sleep(0.1)
        self.assertTrue(glob.glob(record))
        front = page("README.md")
        self.assertNotIn("It writes only in `<project>/.office/`", front)
        self.assertIn("`~/.claude/rulestop/office/`", line(front, "It does not open your code or `.env` files."))


if __name__ == "__main__":
    unittest.main()
