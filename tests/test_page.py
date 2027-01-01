"""The front page: the person says what they want and the agent writes it, and every pack says what it is."""
import json, os, re, sys, unittest

from test_claims import ROOT

PACKS = {"Safety": "safety", "Honest reports": "honest-reports", "Money": "money", "Outreach": "outreach",
         "Web pages": "web-pages", "Handover": "handover", "Door keeper": "door", "Tickets": "tickets", "Slips": "slips",
         "Disk care": "disk-care",
         "Read first": "read-first", "Night watch": "night-watch"}
GONE = ("in your own editor", "You write the rules", "You make the edit yourself", "A check is written by hand",
        "Expect to edit the rules", "for you to paste in", "Before you paste one", "Before you paste a check",
        "ask the person to paste")


def text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def section(page, title, mark="## "):
    body = page.split("\n" + mark + title + "\n", 1)[1]
    return re.split(r"\n#{2,%d} " % len(mark.strip()), body, maxsplit=1)[0]


class Page(unittest.TestCase):
    def setUp(self):
        self.page = text("README.md")

    def test_nobody_is_sent_to_write_the_file(self):
        for name in (("README.md",), ("docs", "checks.md"), ("docs", "limits.md"), ("docs", "skills.md")):
            body = text(*name)
            for words in GONE:
                self.assertNotIn(words.lower(), body.lower(), "%s: %s" % (name[-1], words))

    def test_first_what_you_say_then_what_you_get_and_the_file_folded_away(self):
        for title in ("Using it with code", "Your own checks"):
            body = section(self.page, title)
            said, shown = body.index("```text\n"), body.index("<details>")
            self.assertLess(said, shown, title)
            self.assertNotIn("```json", body[:shown], title)
            self.assertIn("```json", body[shown:body.index("</details>")], title)
        idea = section(self.page, "The idea")
        self.assertIn("in your own words", idea)
        self.assertRegex(section(self.page, "Every check"), r'say to your agent "ask me before each merge, push or deploy"')

    def test_what_still_needs_your_own_hand_says_why(self):
        body = " ".join(section(self.page, "Your own checks").split())
        for words in ("takes your yes", "your own terminal", "bypass", "cannot talk its way", "not yet in a live session"):
            self.assertIn(words, body)
        for title in ("Turn it down or off", "Security"):
            self.assertRegex(section(self.page, title), r"so (that )?(it|the agent|an agent|what)")

    def test_the_first_picture_says_it_needs_a_pack_that_setup_leaves_off(self):
        under = self.page.split("docs/gifs/real/claude.gif", 1)[1].split("\n## ", 1)[0]
        caption = under.split("<sub>", 1)[1]
        self.assertIn("needs the Safety pack", caption)
        self.assertIn("setup alone stops a merge, push or deploy that has no logged reason", caption)

    def test_the_step_that_switches_the_checks_on_follows_the_install_commands(self):
        body = section(self.page, "Add it to your project")
        after = body.split("claude plugin install rulestop@rulestop\n```\n", 1)[1]
        first = after.lstrip().split("\n\n", 1)[0]
        self.assertIn("/rulestop:setup-rules", first)
        self.assertIn("nothing is checked", first)
        self.assertLess(body.index("/rulestop:setup-rules"), body.index("**The other connected tools.**"))

    def test_is_it_working_has_an_answer_before_it_needs_a_path(self):
        body = section(self.page, "Add it to your project")
        asked = body.split("**Is it working?**", 1)[1]
        self.assertLess(asked.index("/rulestop:would-it-stop"), asked.index("doctor.py"))
        self.assertLess(self.page.index('R="$(ls -d'), self.page.index('"$R/'))

    def test_the_mark_stands_small_above_the_name_in_a_colour_for_a_dark_and_a_light_page(self):
        head = self.page.split("\n# Rulestop\n", 1)[0]
        self.assertIn('<source media="(prefers-color-scheme: dark)" srcset="docs/logo/rulestop-mark.svg">', head)
        self.assertIn('<img src="docs/logo/rulestop-mark-on-light.svg" alt="Rulestop" width="96">', head)
        for name in ("rulestop-mark.svg", "rulestop-mark-on-light.svg"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "docs", "logo", name)), name)

    def test_the_top_picture_has_a_short_description_and_its_words_as_text(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import screen
        alt = re.search(r'<img src="docs/hero.png" alt="([^"]*)"', self.page).group(1)
        self.assertLessEqual(len(alt), 225)   # five packs, eight tools, and that a check has to be written
        self.assertIn("With a check written, stops rm customers.csv", alt)
        self.assertIn("](docs/hero.md)", self.page.split("\n## ", 1)[0])
        said = " ".join(text("docs", "hero.md").split())
        drawn = json.loads(text("scripts", "hero.mjs").split("/* words */", 1)[1].split("/* end */", 1)[0])
        lines = [drawn[k] for k in ("tagline", "works", "packs_label", "more", "address", "note")]
        lines += [part for row in drawn["rows"] for part in row] + drawn["tools"] + drawn["packs"]
        for words in lines:
            self.assertIn(words, said)
        for words in ("Never delete my customer list.", "rm customers.csv", "refused before it could run",
                      # said since pages4: without a check written for it, the delete goes through (tried)
                      "check written"):
            self.assertIn(words, said)
        # the packs it names are real ones, it says there are more, and it gives no count
        titles = list(PACKS)
        self.assertEqual(sorted(set(drawn["packs"]) - set(titles)), [])
        self.assertIn("%s and more" % ", ".join(drawn["packs"]), alt)
        self.assertEqual(drawn["more"], "and more")
        self.assertNotRegex(" ".join(lines + [alt]), r"(\d+|[Tt]welve) packs")
        # what stood only in the old picture stands in the page's own text
        self.assertIn("doctor.py", section(self.page, "Add it to your project"))
        self.assertIn('<img src="docs/hero.png" alt="%s" width="100%%">' % alt, self.page)
        self.assertIn('<source media="(max-width: 600px)" srcset="docs/hero-narrow.png">', self.page)
        with open(os.path.join(ROOT, "docs", "hero.png"), "rb") as f:
            self.assertEqual(int.from_bytes(f.read(24)[16:20], "big"), 1920)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "scripts", "hero.mjs")))

    def test_what_it_is_in_words_then_installing_trying_the_idea_and_the_packs(self):
        first = ["Contents", "Add it to your project", "Try it in two minutes", "The idea", "Twelve packs"]
        self.assertEqual(re.findall(r"(?m)^## (.+)$", self.page)[:5], first)
        contents = section(self.page, "Contents")
        self.assertIn("<details>", contents)
        self.assertEqual(re.findall(r"(?m)^- \[(.+?)\]", contents)[:4], first[1:])
        top = self.page.split("\n## ", 1)[0]
        said = top.split("**Turn the rules your AI agents forget into checks that can stop them.**", 1)[1].split("[**", 1)[0]
        self.assertIn("Some checks only leave a note, and some actions it cannot see.", " ".join(said.split()))
        self.assertLessEqual(len(re.findall(r"[.?!](\s|$)", said.strip())), 3)
        self.assertNotIn("claude plugin install", top)
        self.assertIn("claude plugin install", section(self.page, "Add it to your project"))
        self.assertIn("Tested most in **Claude Code**", section(self.page, "Other tools"))

    def test_someone_who_never_did_it_can_help(self):
        how = text("CONTRIBUTING.md")
        for title in ("Report a miss", "Try it in a tool we could not try", "Send a change"):
            self.assertIn("\n## %s\n" % title, how)
        for words in ("docs/try-other-tools.md", "scripts/try_result.py", "your own copy", "branch", "failed before",
                      "pull request", "Nothing gets in without the maintainer's yes"):
            self.assertIn(words, how)
        self.assertIn("Reports from other tools are wanted", section(self.page, "Contributing"))

    def test_every_pack_says_what_it_is(self):
        packs = section(self.page, "Twelve packs")
        self.assertEqual(sorted(PACKS.values()), sorted(os.listdir(os.path.join(ROOT, "packs"))))
        for title in PACKS:
            with self.subTest(title):
                body = section(packs, title, "### ") if "\n### %s\n" % title in packs else ""
                first = next((p for p in body.split("\n\n") if p.strip() and not p.lstrip().startswith(("<", "-", "#"))), "")
                said = first.strip()
                self.assertTrue(40 <= len(said.split()) <= 80, "%d words: %s" % (len(said.split()), said))
                self.assertRegex(said, r"starts (as notes|by stopping)")
                self.assertRegex(said, r'Say: "Switch on [^"]+\."$')

    def test_the_agent_knows_every_pack_it_is_told_to_switch_on(self):
        skill = text("skills", "setup-rules", "SKILL.md")
        for name in PACKS.values():
            self.assertIn("--pack %s" % name, skill)

    def test_the_lines_from_github_are_called_untried_and_the_tried_way_is_named(self):
        body = section(self.page, "Add it to your project")
        after = body.split("claude plugin install rulestop@rulestop\n```", 1)[1].split("Setup creates", 1)[0]
        for words in ("straight from GitHub", "was not tried", "from a cloned folder", "docs/other-tools.md#one-line-to-install"):
            self.assertIn(words, after)
        self.assertIn("Installing straight from GitHub was not tried.", text("docs", "other-tools.md"))

    def test_the_tickets_page_says_which_notes_come_on_warn_and_how_to_stop_them(self):
        body = section(text("packs", "tickets", "README.md"), "Switch on")
        for words in ("come on `warn`", "tickets/work-left", "tickets/old-news", "--pack-off tickets", "--mode stop"):
            self.assertIn(words, body)


if __name__ == "__main__":
    unittest.main()
