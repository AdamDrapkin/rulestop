"""Set-up must not make a messy folder worse. A made-up sign painter's folder."""
import os, re, unittest

from test_organize_jobs import Jobs

MESSY = {"CLAUDE.md": "# Shop\nWe paint hand painted shop signs for the shops round Market Street.\n"
                      "Always ask me before you change a price.\n",
         "RULES-old.md": "Never send a quote before I read it.\n",
         "journal/dec.md": "1 Dec 2026: cold, cleaned brushes.\n8 Dec 2026: decided, no more gold leaf outdoors.\n"
                           "12 Dec 2026: what wants doing now is drawing up the Oduya lettering.\n",
         "notes/2 dec.md": "2 Dec 2026\n\nThe next job now is to go and measure the Oduya front.\n",
         "notes/todo.txt": "buy brushes\nnext: finish the shop sign quote\nvan test is in March\n",
         "notes/done.txt": "20 Oct 2026: black enamel ordered.\n9 Nov 2026: shop quote sent.\n",
         "notes/oduya.md": "4 Dec 2026\n\nHe asked for a double border at the same price; he is waiting to hear.\n"}
JOBS = {"1": {"answer": "yours", "at": ["CLAUDE.md:2"]},
        "2": {"answer": "clash", "at": ["notes/todo.txt:2", "notes/2 dec.md:3"]},
        "3": {"answer": "part", "at": ["notes/done.txt:1"], "add": ["Write finished work in notes/done.txt."]},
        "4": {"answer": "part", "at": ["journal/dec.md:2"]},
        "5": {"answer": "yours", "at": ["CLAUDE.md:3"]},
        "6": {"answer": "nothing"},
        "7": {"answer": "part", "at": ["RULES-old.md:1"]},
        "8": {"answer": "nothing"}, "9": {"answer": "nothing"}, "10": {"answer": "nothing"}}
NEXT = ["notes/todo.txt:2", "notes/2 dec.md:3"]


def jobs(**changed):
    out = dict(JOBS)
    out.update({k[1:]: v for k, v in changed.items()})
    return out


class Messy(Jobs):
    def plan(self, jobs_=None, **more):
        self.folder(MESSY)
        return self.ask(jobs_ or jobs(), **more)

    def apply(self, out):
        return self.org("apply", "--yes", self.code(out), "--keep-in-order").stdout

    def block(self):
        return self.raw("CLAUDE.md").decode().split("## Where things are (organize)")[1]


class NoEmptyPlace(Messy):
    def test_no_empty_heading_or_file_is_written_or_read_first(self):
        self.apply(self.plan(clashes=[NEXT + NEXT[1:]]))
        text = self.raw("CLAUDE.md").decode()
        self.assertNotRegex(text, r"(?m)^## (Open|Done|Decisions|The next step)\s*(\Z|^## )")
        self.assertNotRegex(self.block(), r"Read first:[^\n]*## Open")
        for name in ("NEXT.md", "QUESTIONS.md", "PROGRESS.md", "DECISIONS.md", "RULES.md"):
            self.assertFalse(self.exists(name), name)

    def test_a_found_question_is_pointed_at(self):
        self.apply(self.plan(jobs(j6={"answer": "part", "at": ["notes/oduya.md:3"]})))
        self.assertRegex(self.block(), r"Read first:.*`notes/oduya\.md` \(what waits for the person\)")

    def test_an_open_clash_is_asked_under_the_heading_it_reads(self):
        self.apply(self.plan(clashes=[NEXT]))
        self.assertIn("Which holds?", self.raw("QUESTIONS.md").decode())
        self.assertRegex(self.block(), r"Read first:.*`QUESTIONS\.md` \(questions noted so far")

    def test_an_answered_next_step_is_read_from_the_file_that_holds_it(self):
        self.apply(self.plan(clashes=[NEXT + NEXT[1:]]))
        self.assertRegex(self.block(), r"Read first:.*`notes/2 dec\.md` \(the next step\)")

    def test_an_empty_folder_says_nothing_waits(self):
        self.apply(self.ask(about={"what": "A choir", "never": "Send a mail", "cost": "nothing"}))
        self.assertIn("## Open\n\nNothing waits for you yet.", self.raw("CLAUDE.md").decode())


class Reachable(Messy):
    def test_the_journal_is_named_to_read_even_when_no_job_points_at_it(self):
        self.apply(self.plan(jobs(j4={"answer": "nothing"})))
        self.assertRegex(self.block(), r"newest lines of [^\n]*`journal/dec\.md`")

    def test_a_question_held_in_a_note_is_read_there_and_new_ones_go_under_a_heading(self):
        self.apply(self.plan(jobs(j6={"answer": "part", "at": ["notes/oduya.md:3"]})))
        self.assertNotIn("goes in `notes/oduya.md`", self.block())

    def test_questions_noted_while_setting_up_do_not_read_as_all_of_them(self):
        self.apply(self.plan(clashes=[NEXT]))
        self.assertIn("`QUESTIONS.md` (questions noted so far; your notes may hold more)", self.block())


class Nothing(Messy):
    def test_with_no_place_for_questions_the_notes_are_to_be_looked_through(self):
        self.apply(self.plan(clashes=[NEXT + NEXT[1:]]))
        self.assertRegex(self.block(), r"before you say nothing waits, look through [^\n]*`notes/`")

    def test_a_project_with_a_place_for_questions_is_not_told_that(self):
        self.apply(self.plan(jobs(j6={"answer": "part", "at": ["notes/oduya.md:3"]})))
        self.assertNotIn("before you say nothing waits", self.block())
        self.assertRegex(self.block(), r"other notes are in [^\n]*`notes/`")


class Never(Messy):
    def test_a_never_line_in_another_file_is_named_in_the_routine_and_listed(self):
        out = self.plan(rules=["RULES-old.md:1"])
        self.assertRegex(out, r'RULES-old\.md:1 "Never send a quote[^\n]*\n? *[^\n]*routine')
        self.apply(out)
        self.assertRegex(self.block(), r"(?i)before you act, rules of theirs[^\n]*`RULES-old\.md`")

    def test_a_never_line_that_moves_says_where_it_went(self):
        out = self.plan(move=[{"at": "RULES-old.md:1", "to": "rules"}])
        self.assertRegex(out, r'RULES-old\.md:1 "Never send a quote[^\n]*moves to CLAUDE\.md')


class Journal(Messy):
    def test_a_dated_line_stays_in_its_journal(self):
        out = self.plan(jobs(j4={"answer": "nothing"}), move=[{"at": "journal/dec.md:2", "to": "decisions"}])
        self.assertIn("journal/dec.md:2 stays", out)
        if "apply --yes" in out:
            self.apply(out)
        self.assertIn("8 Dec 2026", self.raw("journal/dec.md").decode())

    def test_a_dated_line_that_loses_a_clash_stays_and_the_answer_is_kept(self):
        out = self.plan(jobs(j5={"answer": "clash", "at": ["CLAUDE.md:3", "journal/dec.md:2"]}),
                        clashes=[["CLAUDE.md:3", "journal/dec.md:2", "CLAUDE.md:3"]])
        self.apply(out)
        self.assertIn("8 Dec 2026", self.raw("journal/dec.md").decode())
        self.assertIn("No longer holds", self.raw("CLAUDE.md").decode())


class AfterApply(Messy):
    def test_the_message_names_only_files_that_are_there(self):
        got = self.apply(self.plan())
        self.assertIn("Reminders on", got)
        for name in ("NEXT.md", "QUESTIONS.md", "HANDOFF.md"):
            self.assertNotIn(name, got)


class NothingTwice(Messy):
    def test_the_add_line_that_says_what_the_routine_says_is_left_out(self):
        out = self.plan()
        self.assertIn("is not added", out)
        self.apply(out)
        self.assertNotIn("Write finished work", self.block())
        self.assertIn("add a line to `notes/done.txt`", self.block())


class Clash(Messy):
    def test_the_newest_dated_line_on_the_same_thing_is_a_choice(self):
        out = self.plan(clashes=[NEXT])
        self.assertRegex(out, r"Newer than both: journal/dec\.md:3 ")

    def test_it_can_be_the_one_that_holds(self):
        out = self.plan(clashes=[NEXT + ["journal/dec.md:3"]])
        self.assertNotIn("Which holds", out)
        self.apply(out)
        self.assertRegex(self.block(), r"Read first:.*`journal/dec\.md` \(the next step")
        self.assertNotIn("shop sign quote\n", self.raw("notes/todo.txt").decode())
        self.assertIn("measure the Oduya", self.raw("notes/2 dec.md").decode())

    def test_an_answered_clash_is_not_asked_again(self):
        out = self.plan(clashes=[NEXT + NEXT[1:]])
        self.assertNotIn("which one holds?", out)
        self.assertNotIn("Which holds", out)

    def test_after_an_apply_it_is_not_asked_again(self):
        self.apply(self.plan(clashes=[NEXT + NEXT[1:]]))
        moved = [r for r in ("notes/todo.txt", "journal/dec.md", "QUESTIONS.md", "CLAUDE.md") if self.exists(r)
                 and "shop sign quote (replaced by" in self.raw(r).decode()]
        self.assertEqual(len(moved), 1, moved)
        n = next(i for i, x in enumerate(self.raw(moved[0]).decode().split("\n"), 1) if "shop sign quote" in x)
        pair = ["%s:%d" % (moved[0], n), "notes/2 dec.md:3"]
        out = self.ask(jobs(j2={"answer": "clash", "at": pair}), clashes=[pair])
        self.assertIn("not asked again", out)
        self.assertNotIn("Which holds?", out)


    def test_another_third_line_is_refused(self):
        self.assertIn("Nothing was changed", self.plan(clashes=[NEXT + ["notes/done.txt:1"]]))


class NamesWithoutExtension(Messy):
    def refused(self, line):
        out = self.plan(jobs(j10={"answer": "part", "at": ["notes/done.txt:1"], "add": [line]}))
        return "is not in the project" in out

    def test_missing_files_and_folders_are_refused(self):
        for line in ("Write the plan in docs/plan.", "Put orders in the orders folder.", "Run it from the Makefile."):
            self.assertTrue(self.refused(line), line)

    def test_what_is_there_and_ordinary_slashes_pass(self):
        for line in ("Keep the notes folder tidy.", "Say yes/no and/or ask before 24/7 work.",
                     "Read notes/2 dec.md first.", "Keep the same folder names."):
            self.assertFalse(self.refused(line), line)


if __name__ == "__main__":
    unittest.main()
