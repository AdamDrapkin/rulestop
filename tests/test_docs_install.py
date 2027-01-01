"""docs/install.md: a newcomer's words are explained, and what step 4 says setup does, it does."""
import json, os, re, unittest

from test_claims import Base, ROOT


def page():
    with open(os.path.join(ROOT, "docs", "install.md"), encoding="utf-8") as f:
        return f.read()


class Words(unittest.TestCase):
    def test_new_words_are_explained(self):
        for words in ("A plugin is", "A marketplace is", "A hook is", "A connection is"):
            self.assertIn(words, page())


class First(unittest.TestCase):
    def test_the_person_is_told_and_asked_before_the_first_command(self):
        text = " ".join(page().split())
        step = text.index("## 1. Tell the person first")
        self.assertLess(step, text.index("`python3 --version`"))
        self.assertLess(step, text.index("```"))
        said = text[step:text.index("## 2.")]
        for words in ("Before you run anything", "](../README.md)", "only leave a note", "written reason",
                      "the checks send nothing", "other tools", "does not catch", "ask once", "wait for the answer"):
            self.assertIn(words, said)


class Last(unittest.TestCase):
    def section(self, head):
        return " ".join(page().split("\n## " + head + "\n")[1].split("\n## ")[0].split())

    def test_all_packs_and_stop_is_done_and_what_they_still_need_is_named(self):
        said = self.section("5. Tell the person")
        for words in ("which packs they want", "--mode stop", "still need", "a list or a command"):
            self.assertIn(words, said)

    def test_stop_or_note_is_asked_with_stopping_recommended(self):
        said = self.section("5. Tell the person")
        for words in ("In the same question ask whether those packs shall stop the agent or only leave a note",
                      "stopping is recommended", "a note does not keep anything from happening",
                      "leave it to you", "every pack they chose on with `--mode stop`", "On \"note\"", "without it"):
            self.assertIn(words, said)

    def test_the_checks_that_still_only_note_are_named(self):
        said = self.section("5. Tell the person")
        for words in ("low disk space", "a spending limit that comes near", "one kind each in Web pages and Slips",
                      "Night watch has no checks at all"):
            self.assertIn(words, said)

    def test_nothing_is_stopped_until_the_checks_are_loaded_and_it_is_said_before_the_office(self):
        text = " ".join(page().split())
        said = ("**Nothing is stopped until the checks are loaded: type `/reload-plugins` in this session, or start Claude "
                "Code again in this folder.**")
        self.assertLess(text.index(said), text.index("## 6. Offer the office"))
        for words in ("The person types it; do not say that you did", "`/reload-plugins --force`", "`/hooks` lists them"):
            self.assertIn(words, self.section("5. Tell the person"))

    def test_the_office_is_offered_once_and_set_up_only_on_a_yes(self):
        said = self.section("6. Offer the office")
        for words in ("ask once", "Would you like to set up an office? It shows your agents as people in rooms, on this computer.",
                      "needs Node", "Only on a yes", "installed plugin", "](../office/README.md", "On a no"):
            self.assertIn(words.lower(), said.lower())
        self.assertLess(page().index("## 6. Offer the office"), page().index("## Switch a pack on"))

    def test_a_made_up_office_is_shown_only_when_asked_for(self):
        said = self.section("6. Offer the office")
        for words in ("no agents or only a few", "ask once: \"Want to see how your office could look?\"", "Only on a yes",
                      "from the same copy with `node bin/demo.mjs`, in the background", "its agents are made up",
                      "reads nothing of theirs", "the address it prints", "On a no, do nothing"):
            self.assertIn(words, said)
        self.assertLess(said.index("`node bin/office.mjs <project folder>`"), said.index("`node bin/demo.mjs`"))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "office", "bin", "demo.mjs")))


class Setup(Base):
    setup_rules = False

    def test_it_keeps_your_file_and_notes_the_folder(self):
        memory = os.path.join(self.top, "memory")
        self.env = dict(self.env, RULESTOP_MEMORY=memory)
        self.put("RULES.md", "mine\n")
        r = self.run_py("setup.py", "--test-command", "npm test")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.get("RULES.md"), "mine\n")
        self.assertEqual(json.loads(self.get(".rulestop/enforcement.json"))["test_command"], "npm test")
        self.assertTrue([n for n in os.listdir(memory) if n.endswith(".json")])

    def test_the_line_to_paste_is_the_same_on_both_pages_and_looks_before_it_installs(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            front = f.read()
        line = page().split("```text\n", 1)[1].split("\n```", 1)[0]
        self.assertIn("```text\n%s\n```" % line, front)
        order = [line.index(w) for w in ("without changing anything", "Python 3", "xcode-select -p", "if it fails, do not run them", "exact command",
                                         "sudo", "If I say no", "wait until", "docs/install.md")]
        self.assertEqual(order, sorted(order))
        self.assertLess(page().index("Rulestop looks at what"), page().index("## 2. "))


if __name__ == "__main__":
    unittest.main()
