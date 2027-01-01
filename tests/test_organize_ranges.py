"""The agent names the lines, the program moves exactly those. The folders are made up."""
import os, unittest

from test_organize_repairs import Repair


def body(*lines):
    return "\n".join(["# P", "A small shop site.", ""] + list(lines) + [""])


class Ranges(Repair):
    def shop(self, *lines, newline="\n"):
        files = {"pages/p%d.html" % n: "<p></p>\n" for n in range(25)}
        files["CLAUDE.md"] = body(*lines).replace("\n", newline)
        self.folder(files)
        return self.snapshot()

    def move(self, *moves):
        return self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:2"]}),
                        move=[{"at": "CLAUDE.md:%s" % at, "to": to} for at, to in moves])

    def lines(self):
        return self.text("CLAUDE.md").replace("\r\n", "\n").split("\n")

    def exactly(self, lines, at, newline="\n"):
        """Naming "at" takes those lines and no other; undo brings every byte back."""
        before = self.shop(*lines, newline=newline)
        first, _, last = str(at).partition("-")
        first, last = int(first), int(last or first)
        was = body(*lines).split("\n")
        self.apply_plan(self.move((at, "rules")))
        now = self.lines()
        self.assertEqual(now[:len(was) - 1 - (last - first + 1)], (was[:first - 1] + was[last:-1]))
        self.assertEqual(self.org("undo").returncode, 0)
        self.assertEqual(self.snapshot(), before)


SMALL = ["keep replies short", "never push without asking", "the shop is in town", "we sell flowers"]


class Named(Ranges):
    def test_one_line_of_unmarked_small_letters_moves_alone(self):
        for newline in ("\n", "\r\n"):
            self.exactly(SMALL, 5, newline)

    def test_a_named_range_moves_and_not_one_line_more(self):
        self.exactly(SMALL, "5-6")

    def test_a_line_under_an_item_stays_when_not_named(self):
        self.exactly(["- Money", "  - ask first", "Never refund."], 4)

    def test_two_ranges_side_by_side_are_two_rows(self):
        self.shop(*SMALL)
        self.apply_plan(self.move(("4-5", "rules"), ("6", "rules")))
        rules = self.text("RULES.md")
        self.assertIn("| keep replies short never push without asking |", rules)
        self.assertIn("| the shop is in town |", rules)

    def test_stay_and_unsure_take_a_range(self):
        self.shop(*SMALL)
        self.apply_plan(self.move(("4", "rules"), ("5-6", "unsure"), ("7", "stay")))
        self.assertIn('"never push without asking the shop is in town"', self.text("QUESTIONS.md"))
        self.assertIn(SMALL[2], self.lines())

    def test_parts_take_a_range(self):
        before = self.shop("done: cart and", "still to do shipping", "we sell flowers")
        out = self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:2"]}), move=[{"at": "CLAUDE.md:4-5", "parts": [["done: cart", "done"],
                                                                              ["and\nstill to do shipping", "next"]]}])
        self.apply_plan(out)
        self.assertIn("done: cart", self.text("PROGRESS.md"))
        self.assertIn("still to do shipping", self.text("NEXT.md"))
        self.assertNotIn("shipping", self.text("CLAUDE.md"))
        self.org("undo")
        self.assertEqual(self.snapshot(), before)

    def test_a_plan_with_no_answers_moves_no_line(self):
        self.shop("## Git", "", "- Never push unasked.", "- Never force.")
        was = self.text("CLAUDE.md")
        self.apply_plan(self.org("plan").stdout)
        self.assertTrue(self.text("CLAUDE.md").startswith(was))
        self.assertNotIn("Never push", self.text("RULES.md"))


class Ends(Ranges):
    def test_the_first_line_behind_a_byte_mark_and_the_last_with_no_line_end_move(self):
        self.folder({"CLAUDE.md": "\ufeffone first\r\ntwo\r\nlast without end"})
        before = self.snapshot()
        self.apply_plan(self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:2"]}),
                                 move=[{"at": "CLAUDE.md:1", "to": "rules"}, {"at": "CLAUDE.md:3", "to": "next"}]))
        self.assertTrue(self.raw("CLAUDE.md").startswith(b"\xef\xbb\xbftwo\r\n"))
        self.assertIn("| one first |", self.text("RULES.md"))
        self.assertIn("last without end", self.text("NEXT.md"))
        self.assertEqual(self.org("undo").returncode, 0)
        self.assertEqual(self.snapshot(), before)


class Impossible(Ranges):
    FENCE = ["Run this:", "```", "make ship", "```", "Then wait."]

    def refused(self, out):
        self.assertIn("Nothing was changed", out)
        self.assertNotIn("apply --yes", out)
        return out

    def test_outside_the_file_says_what_there_is(self):
        self.shop(*SMALL)
        for at in ("9", "6-9", "0-4"):
            self.assertIn("1 to 7", self.refused(self.move((at, "rules"))), at)
        self.assertIn("CLAUDE.md:4-5", self.refused(self.move(("5-4", "rules"))))
        self.apply_plan(self.move(("4-7", "rules")))

    def test_a_range_of_blank_lines_is_said_to_be_blank(self):
        self.shop(*SMALL)          # line 3 is blank, of 7
        for at in ("3-3", "3"):
            out = self.refused(self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:%s" % at]})))
            self.assertNotIn("is not lines of that file", out, at)
        out = self.refused(self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:3-3"]})))
        self.assertIn("those lines are blank", out)
        self.assertIn("name lines with words on them", out)

    def test_two_ranges_that_overlap_name_the_one_range_to_use(self):
        self.shop(*SMALL)
        for moves in ((("4-5", "rules"), ("5-6", "rules")), (("5", "stay"), ("4-6", "rules"))):
            self.assertIn("overlap", self.refused(self.move(*moves)))
        self.apply_plan(self.move(("4-6", "rules")))

    def test_part_of_a_fenced_block_names_the_whole_of_it(self):
        self.shop(*self.FENCE)
        for at, whole in (("6", "5-7"), ("4-5", "4-7"), ("7-8", "5-8")):
            self.assertIn("name CLAUDE.md:%s" % whole, self.refused(self.move((at, "rules"))), at)

    def test_the_whole_block_moves_to_a_file_of_lines(self):
        before = self.shop(*self.FENCE)
        self.apply_plan(self.move(("5-7", "next")))
        self.assertIn("```\nmake ship\n```", self.text("NEXT.md"))
        self.org("undo")
        self.assertEqual(self.snapshot(), before)

    def test_part_of_a_comment_is_refused_too(self):
        self.shop("<!-- old", "never push", "-->", "kept")
        self.assertIn("name CLAUDE.md:4-6", self.refused(self.move(("5", "rules"))))

    def test_a_heading_and_a_table_row_move_when_named(self):
        self.exactly(["## Money", "| a | b |", "@notes.md"], "4-6")

    def test_a_key_is_still_copied_nowhere(self):
        self.shop("one", "token = sk-ant-" + "a1B2c3D4" * 5, "two")
        out = self.refused(self.move(("4-6", "rules")))
        self.assertIn("line 5", out)
        self.assertNotIn("a1B2c3D4", out)

    def test_a_file_changed_since_the_plan_says_to_plan_again(self):
        self.shop(*SMALL)
        code = self.code(self.move(("5", "rules")))
        self.add("CLAUDE.md", self.text("CLAUDE.md").replace("in town", "by the sea"))
        r = self.org("apply", "--yes", code)
        self.assertEqual(r.returncode, 1)
        self.assertIn('run "plan" again', r.stdout)
        self.apply_plan(self.move(("5", "rules")))


class Preview(Ranges):
    def test_named_lines_and_both_neighbours_in_full_and_the_row(self):
        long = "never send the " + "very " * 40 + "long mail unless"
        self.shop("we sell flowers", long, "i have said yes", "the shop is in town")
        out = self.move(("5-6", "rules"))
        for words in ("CLAUDE.md:5-6 -> RULES.md", "stays  4: we sell flowers", "moves  5: " + long,
                      "moves  6: i have said yes", "stays  7: the shop is in town",
                      "| D-001 | %s i have said yes | all | yours | CLAUDE.md line 5 | not recorded | none yet |" % long):
            self.assertIn(words, out)
        self.assertIn(words, self.org("show").stdout)
        self.apply_plan(out)
        self.assertIn(words, self.text("RULES.md"))

    def test_the_persons_own_words_are_never_hidden(self):
        said = ["Secrets: never commit them.", "API key: ask me before rotating it.",
                "Password: do not ever store it in plain text.", "Never ship without basic accessibility checks.",
                "Use basic formatting unless", "told otherwise"]
        self.shop(*said)
        out = self.move(("4-7", "rules"))
        self.assertNotIn("[hidden]", out)
        for n, words in enumerate(said[:5], 4):
            self.assertIn("%s  %d: %s" % ("moves" if n < 8 else "stays", n, words), out)
        self.assertIn("| D-001 | %s |" % " ".join(said[:4]), out)
        self.apply_plan(out)
        self.assertIn(" ".join(said[:4]), self.text("RULES.md"))

    def test_a_real_key_beside_a_named_line_is_still_hidden(self):
        key = "AKIA" + "ABCDEFGH" * 2
        self.shop("the key is " + key, "keep replies short", "we sell flowers")
        out = self.move(("5", "rules"))
        self.assertNotIn(key, out)
        self.assertIn("stays  4: the key is [hidden]", out)

    def test_a_blank_line_does_not_hide_the_other_half(self):
        self.shop("1. Push to the live site when ready.", "", "", "   Only after I have said yes.", "Be kind.")
        out = self.move(("4", "rules"))
        self.assertIn("stays  2: A small shop site.\n    stays  3: (blank)\n    moves  4: 1. Push", out)
        self.assertIn("stays  5: (blank)\n    stays  6: (blank)\n    stays  7:    Only after I have said yes.", out)
        self.assertNotIn("Be kind.", out)
        self.shop("- Never do this:", "", "  delete a customer without asking.")
        out = self.move(("6", "rules"))
        self.assertIn("stays  4: - Never do this:\n    stays  5: (blank)\n    moves  6:", out)

    def test_the_ends_of_the_file_and_a_neighbour_that_moves_too(self):
        self.folder({"CLAUDE.md": "one\ntwo\n\n"})
        out = self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:1"]}),
                       move=[{"at": "CLAUDE.md:1", "to": "next"}, {"at": "CLAUDE.md:2", "to": "rules"}])
        for words in ("(the file starts here)", "moves too  2: two", "moves too  1: one", "stays  3: (blank)"):
            self.assertIn(words, out)

    def test_the_code_is_for_this_preview_only(self):
        self.shop(*SMALL)
        first = self.code(self.move(("5", "rules")))
        self.add("CLAUDE.md", self.text("CLAUDE.md").replace("in town", "by the sea"))
        second = self.code(self.move(("5", "rules")))
        self.assertNotEqual(first, second)
        r = self.org("apply", "--yes", first)
        self.assertEqual(r.returncode, 1)


class Question(Ranges):
    def test_a_plan_that_moves_lines_asks_the_question_the_skill_gives(self):
        self.shop(*SMALL)
        out = self.move(("5", "rules"))
        self.assertIn("Shall I make these changes?", out)
        self.assertIn("--keep-in-order", out)
        self.assertNotIn("Shall I move these entries?", out)


class Gone(Ranges):
    """Moving a log's oldest entries to an archive is not in this version."""
    LOG = "# Progress\n\n" + "".join("- step %d\n" % n for n in range(250))
    SAYS = "is not in this version"

    def long_log(self):
        self.folder({"CLAUDE.md": "We mend bikes.\n", "PROGRESS.md": self.LOG})
        return self.snapshot()

    def test_no_text_or_reminder_offers_it(self):
        from test_claims import ROOT
        self.long_log()
        self.org("keep", "on")
        said = [self.org("start", stdin='{"session_id": "a"}').stdout, self.org("--help").stdout,
                self.org("look").stdout]
        for folder in ("skills", "templates", "scripts", "commands", "packs", "hooks"):
            for at, _, names in os.walk(os.path.join(ROOT, folder)):
                for name in names:
                    if not name.endswith(".pyc"):
                        with open(os.path.join(at, name), encoding="utf-8", errors="replace") as f:
                            said.append(f.read())
        for text in said:
            for words in ("plan --archive", "plan_archive", "oldest entries", "move these entries"):
                self.assertNotIn(words, text)

    def test_the_command_says_so_in_one_line_and_does_nothing(self):
        before = self.long_log()
        for args in (("plan", "--archive", "PROGRESS.md"), ("plan", "--archive")):
            out = self.org(*args).stdout
            self.assertIn(self.SAYS, out)
            self.assertEqual(len(out.strip().split("\n")), 1, out)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.exists(".organize"))

    def old(self, script):
        """What an earlier version left behind, made with this program's own helpers."""
        import subprocess, sys
        from test_claims import ROOT
        head = ("import sys; sys.path.insert(0, %r); import organize as o; o.PLACE.append(%r)\n"
                % (os.path.join(ROOT, "scripts"), os.path.realpath(self.p)))
        subprocess.run([sys.executable, "-c", head + script], env=self.env, check=True)

    def test_an_archive_drafted_by_an_earlier_version_is_not_run(self):
        before = self.long_log()
        self.old("o.save('drafts.json', ['PROGRESS-archive.md'])\n"
                 "o.write(o.draft_path('PROGRESS-archive.md'), b'x\\n')\n"
                 "o.save('plan.json', {'before': {'PROGRESS-archive.md': None}, 'notes': [], 'archive': "
                 "'PROGRESS-archive.md'})\n"
                 "open(o.full('.organize/code'), 'w').write(o.code(o.load('plan.json')))\n")
        for args in (("show",), ("apply", "--yes", self.text(".organize/code"))):
            r = self.org(*args)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(self.SAYS, r.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_an_archive_applied_by_an_earlier_version_is_still_undone(self):
        before = self.long_log()
        self.old("was = o.data(o.full('PROGRESS.md')); now = b'# Progress\\n'; new = was[len(now):]\n"
                 "o.write(o.full(o.copy_place(1, 'PROGRESS.md')), was)\n"
                 "o.write(o.full('PROGRESS.md'), now); o.write(o.full('PROGRESS-archive.md'), new)\n"
                 "e = lambda a, b: {'existed': a is not None, 'before': o.sha(a), 'after': o.sha(b), 'mode': 420,\n"
                 "                  'new_folder': False}\n"
                 "o.record([{'n': 1, 'moved': True, 'switched_on': False,\n"
                 "           'files': {'PROGRESS.md': e(was, now), 'PROGRESS-archive.md': e(None, new)}}])\n")
        r = self.org("undo")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.snapshot(), before)


class Edited(Ranges):
    def test_a_draft_changed_by_hand_ends_the_preview(self):
        self.shop(*SMALL)
        code = self.code(self.move(("5", "rules")))
        self.add(".organize/draft/RULES.md", self.text(".organize/draft/RULES.md").replace("asking", "telling"))
        before = self.snapshot()
        shown = self.org("show")
        self.assertEqual(shown.returncode, 1, shown.stdout)
        self.assertIn('run "plan" again', shown.stdout)
        self.assertNotIn("apply --yes", shown.stdout)
        self.assertEqual(self.org("apply", "--yes", code).returncode, 1)
        self.assertEqual(self.snapshot(), before)


class Skill(unittest.TestCase):
    def test_it_says_to_name_the_whole_and_to_look_at_the_neighbours(self):
        from test_claims import ROOT
        with open(os.path.join(ROOT, "skills", "organize", "SKILL.md"), encoding="utf-8") as f:
            text = " ".join(f.read().split())
        for words in ("from its first to its last line", "the line before and the line after",
                      "Never show the person a cut sentence", "moves exactly the lines you name"):
            self.assertIn(words, text)
        for words in ("moved whole, whichever", "name every one of those lines"):
            self.assertNotIn(words, text)


# every case of the outside check: the whole of it, named, is one row
CASES = {
    "A": SMALL,
    "quote": ["> never send an email to a customer without showing it to me first, and never",
              "> charge a card without a yes from me"],
    "quote2": ["> Never refund anyone unless", "> I have said yes in writing."],
    "hardbreak": ["Never send an email without showing me, and never  ", "charge a card without a yes from me."],
    "backslash": ["Never send an email without showing me, and never\\", "charge a card without a yes from me."],
    "eg": ["Never use a paid tool, e.g.", "Stripe or Twilio, without a yes from me."],
    "german": ["Niemals bezahlte Werkzeuge nutzen, z.B.", "Stripe, ohne mich zu fragen."],
    "label": ["Never post anything in", "Slack: the client channel, without asking me first."],
    "hash": ["Never close issue", "#12 until I have said yes."],
    "at": ["Never send anything to", "@everyone without asking me."],
    "angle": ["Never show the", "<customer-id> to anyone outside."],
    "pipe": ["Never send the file", "| to anyone outside."],
    "dash": ["Never touch the billing page", "- not even to fix a typo - without asking."],
    "year": ["Never change the prices we set in", "2019. Ask me first."],
    "C1numbered": ["1. Never delete the database.", "", "   Not even in tests."],
    "C1dash": ["- Never delete the database.", "", "  Not even in tests."],
    "C1nested": ["- Money", "  - ask before buying", "  - ask before a trial", "", "  Ask in chat."],
    "C1three": ["- Never delete.", "", "  Not in tests.", "", "  Not at night.", "", "  Not ever."],
    "C2": ["Never send an email unless", "I have said yes"],
    "C2german": ["Sende niemals eine E-Mail an einen", "Kunden ohne meine Zustimmung"],
}


class Verdict(Ranges):
    def test_every_case_moves_as_one_row_in_full_and_undo_is_exact(self):
        for name, lines in CASES.items():
            with self.subTest(name):
                self.setUp()
                before = self.shop(*lines)
                self.apply_plan(self.move(("4-%d" % (3 + len(lines)), "rules")))
                rows = [x for x in self.text("RULES.md").split("\n") if x.startswith("| D-0")]
                self.assertEqual(len(rows), 1, rows)
                said = " ".join(x.strip() for x in lines if x.strip())
                said = said[2:] if said.startswith("- ") else said
                self.assertEqual(rows[0].split(" | ")[1], said.replace("|", "\\|"))
                for line in lines:
                    if line:
                        self.assertNotIn(line, self.lines())
                self.assertEqual(self.org("undo").returncode, 0)
                self.assertEqual(self.snapshot(), before)


class Renamed(Ranges):
    def test_the_message_says_what_does_this_and_how_to_get_undo_back(self):
        self.shop(*SMALL)
        self.apply_plan(self.move(("5", "rules")))
        was = self.p
        os.rename(was, was + "-new")
        self.p = self.env["CLAUDE_PROJECT_DIR"] = was + "-new"
        out = self.org("undo").stdout
        self.assertIn("Renaming or moving the folder does this", out)
        self.assertIn("back and undo works", out)
        os.rename(self.p, was)
        self.p = self.env["CLAUDE_PROJECT_DIR"] = was
        self.assertEqual(self.org("undo").returncode, 0)


if __name__ == "__main__":
    unittest.main()
