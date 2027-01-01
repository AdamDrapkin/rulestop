"""Sorting word for word: the agent says where each line belongs, the program moves that very line, shows it
first, and undo puts every byte back. The shop is made up."""
import json, os, unittest

from test_claims import ROOT
from test_organize_jobs import Jobs, KEY

SHOP = [
    "# Fern Street Candles",                                                        # 1
    "",
    "A small online shop that sells candles.",                                      # 3
    "",
    "- 2026-11-02: we decided to use Stripe, because the old card form broke.",     # 5
    "- Done: product page, cart. Still to do: shipping rates.",                     # 6
    "- Next session: finish the shipping rates page.",                              # 7
    "- Always keep replies short.",                                                 # 8
    "- Always write long detailed answers.",                                        # 9
    "- Blue ones, probably, ask Sam.",                                              # 10
    "- Never change a price without asking.",                                       # 11
    "",
    "```",
    "npm run build",                                                                # 14
    "```",
    "",
    "| item | price |",                                                             # 17
    "- Packing list",                                                               # 18
    "  - a box",
]
MOVES = [{"at": "CLAUDE.md:5", "to": "decisions"},
         {"at": "CLAUDE.md:6", "parts": [["Done: product page, cart.", "done"], ["Still to do: shipping rates.", "next"]]},
         {"at": "CLAUDE.md:7", "to": "next"},
         {"at": "CLAUDE.md:10", "to": "unsure"},
         {"at": "CLAUDE.md:11", "to": "rules"}]


class Shop(Jobs):
    def shop(self, newline="\n", extra=None):
        self.folder(dict({"CLAUDE.md": newline.join(SHOP) + newline},
                         **dict({"src/page%d.html" % n: "<p></p>\n" for n in range(25)}, **(extra or {}))))   # not small

    def nothing(self, **at):
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        jobs["1"] = {"answer": "yours", "at": ["CLAUDE.md:3"]}
        jobs.update({k[1:]: v for k, v in at.items()})
        return jobs

    def apply_plan(self, out, *extra):
        r = self.org("apply", "--yes", self.code(out), *extra)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def text(self, rel):
        return self.raw(rel).decode()


class Sorting(Shop):
    def test_each_line_lands_in_its_file_unchanged_and_undo_restores_every_byte(self):
        self.shop("\r\n")
        before = self.snapshot()
        out = self.ask(self.nothing(), move=MOVES)
        for words in ("2026-11-02: we decided to use Stripe", "DECISIONS.md", "Still to do: shipping rates."):
            self.assertIn(words, out)
        self.assertEqual(self.snapshot(), before)
        self.apply_plan(out)
        claude = self.text("CLAUDE.md")
        for n in (5, 6, 7, 11):
            self.assertNotIn(SHOP[n - 1], claude)
        self.assertIn(SHOP[9], claude)                      # unsure: stays
        self.assertIn(SHOP[13], claude)
        self.assertIn(SHOP[4], self.text("DECISIONS.md"))
        self.assertIn("- Done: product page, cart.", self.text("PROGRESS.md"))
        self.assertNotIn("Still to do", self.text("PROGRESS.md"))
        for words in ("- Still to do: shipping rates.", SHOP[6]):
            self.assertIn(words, self.text("NEXT.md"))
        self.assertIn("| Never change a price without asking. |", self.text("RULES.md"))
        self.assertIn("Where does this belong?", self.text("QUESTIONS.md"))
        self.assertIn("Blue ones, probably, ask Sam.", self.text("QUESTIONS.md"))
        self.assertIn("@RULES.md", claude)
        self.assertEqual(self.org("undo").returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_their_own_file_takes_the_line(self):
        self.shop(extra={"docs/why.md": "Cash too, because members asked.\n", "docs/today.txt": "Next: emails.\n"})
        before = self.snapshot()
        out = self.ask(self.nothing(j4={"answer": "yours", "at": ["docs/why.md:1"]},
                                    j2={"answer": "part", "at": ["docs/today.txt:1"], "kept": True}), move=[MOVES[0], MOVES[2]])
        self.apply_plan(out)
        self.assertEqual(self.text("docs/why.md"), "Cash too, because members asked.\n" + SHOP[4] + "\n")
        self.assertEqual(self.text("docs/today.txt"), "Next: emails.\n" + SHOP[6] + "\n")
        self.assertFalse(self.exists("DECISIONS.md"))
        self.org("undo")
        self.assertEqual(self.snapshot(), before)

    def test_a_file_not_kept_for_next_steps_does_not_take_the_line(self):
        self.shop(extra={"docs/today.txt": "Next: emails.\n"})
        self.apply_plan(self.ask(self.nothing(j2={"answer": "part", "at": ["docs/today.txt:1"]}), move=[MOVES[2]]))
        self.assertEqual(self.text("docs/today.txt"), "Next: emails.\n")
        self.assertIn(SHOP[6], self.text("NEXT.md"))

    def test_what_may_not_be_moved_is_refused(self):
        self.shop(extra={"notes.md": "key = %s\n" % KEY})
        before = self.snapshot()
        move = lambda at, **more: dict({"at": at, "to": "next"}, **more)
        half = lambda a, b: [{"at": "CLAUDE.md:6", "parts": [[a, "done"], [b, "next"]]}]
        for bad in ([move("CLAUDE.md:99")], [move("CLAUDE.md:2")], [move("gone.md:1")], [move("CLAUDE.md:7")] * 2,
                    [move("CLAUDE.md:14")],                  # inside a code block
                    [move("notes.md:1")], [move("CLAUDE.md:7", to="the bin")],
                    half("Done: product page.", "Still to do: shipping rates."), half("Done: product page, cart.", "rates."),
                    half("", "Done: product page, cart. Still to do: shipping rates.")):
            out = self.ask(self.nothing(), move=bad)
            self.assertIn("Nothing was changed", out, bad)
            self.assertNotIn("apply --yes", out)
        self.assertEqual(self.snapshot(), before)


class Clashes(Shop):
    PAIR = [["CLAUDE.md:8", "CLAUDE.md:9"]]

    def test_the_pair_is_shown_both_stay_and_the_person_is_asked(self):
        self.shop()
        before = self.snapshot()
        out = self.ask(self.nothing(), move=MOVES, clashes=self.PAIR)
        for words in ("Which holds?", "Always keep replies short.", "Always write long detailed answers."):
            self.assertIn(words, out)
        self.apply_plan(out)
        claude, asked = self.text("CLAUDE.md"), self.text("QUESTIONS.md")
        for n in (8, 9):
            self.assertIn(SHOP[n - 1], claude)
            self.assertNotIn(SHOP[n - 1], self.text("RULES.md"))
        self.assertIn("Which holds?", asked)
        kept = claude.split("\n")                         # the numbers are those after sorting
        self.assertIn("CLAUDE.md:%d" % (kept.index(SHOP[8]) + 1), asked)
        self.org("undo")
        self.assertEqual(self.snapshot(), before)

    def test_a_clash_alone_is_asked_and_nothing_is_written(self):
        self.shop()
        before = self.snapshot()
        jobs = {str(n): {"answer": "yours", "at": ["CLAUDE.md:3"]} for n in range(1, 11)}
        out = self.ask(jobs, clashes=self.PAIR)
        self.assertIn("Which holds?", out)
        self.assertNotIn("You need nothing", out)
        self.assertNotIn("apply --yes", out)
        self.assertEqual(self.snapshot(), before)

    def test_a_missing_line_or_a_moved_one_is_refused(self):
        self.shop()
        before = self.snapshot()
        for more in ({"clashes": [["CLAUDE.md:8", "CLAUDE.md:99"]]}, {"clashes": [["CLAUDE.md:8", "CLAUDE.md:8"]]},
                     {"clashes": [["CLAUDE.md:8"]]},
                     {"clashes": self.PAIR, "move": [{"at": "CLAUDE.md:8", "to": "rules"}]}):
            self.assertIn("Nothing was changed", self.ask(self.nothing(), **more), more)
        self.assertEqual(self.snapshot(), before)


class Routine(Shop):
    def routine(self, rel="CLAUDE.md"):
        text = self.text(rel)
        self.assertEqual(text.count("## Where things are (organize)"), 1)
        return text.split("## Where things are (organize)")[1]

    def test_it_says_what_to_read_write_and_do_before_stopping_and_names_their_files(self):
        self.shop(extra={"docs/why.md": "Cash too, because members asked.\n"})
        out = self.ask(self.nothing(j4={"answer": "yours", "at": ["docs/why.md:1"]}))
        self.apply_plan(out)
        body = self.routine()
        for words in ("When a choice is made", "`docs/why.md`", "a `## Done` heading", "a `## Open` heading",
                      "Before stopping", "a `## The next step` heading"):
            self.assertIn(words, body)
        self.assertNotIn("DECISIONS.md", body)
        for name in ("NEXT.md", "PROGRESS.md", "QUESTIONS.md", "RULES.md"):
            self.assertFalse(self.exists(name), name)        # no file with nothing in it
            self.add(name, "something\n")
        self.assertLessEqual(len([l for l in body.split("\n") if l.startswith("- ")]), 10)
        before = self.snapshot()
        again = self.ask(self.nothing(j4={"answer": "yours", "at": ["docs/why.md:1"]},
                                      **{"j%d" % n: {"answer": "yours", "at": ["%s:1" % f]} for n, f in
                                         ((2, "NEXT.md"), (3, "PROGRESS.md"), (5, "RULES.md"), (6, "QUESTIONS.md"))}))
        self.assertNotIn("apply --yes", again)
        self.assertEqual(self.snapshot(), before)

    def test_a_second_run_with_a_job_still_missing_does_not_add_it_twice(self):
        self.shop()
        self.apply_plan(self.ask(self.nothing()))
        before = self.snapshot()
        self.assertNotIn("apply --yes", self.ask(self.nothing()))
        self.assertEqual(self.snapshot(), before)

    def test_a_project_with_agents_md_gets_it_there(self):
        self.folder({"AGENTS.md": "We mend bikes.\n"})
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        before = self.snapshot()
        self.apply_plan(self.ask(jobs))
        self.assertFalse(self.exists("CLAUDE.md"))
        self.assertIn("Before stopping", self.routine("AGENTS.md"))
        self.org("undo")
        self.assertEqual(self.snapshot(), before)

    def test_with_both_files_and_no_import_both_get_it(self):
        self.folder({"AGENTS.md": "We mend bikes.\n", "CLAUDE.md": "We mend bikes too.\n"})
        self.apply_plan(self.ask({str(n): {"answer": "nothing"} for n in range(1, 11)}))
        for rel in ("AGENTS.md", "CLAUDE.md"):
            self.assertIn("Before stopping", self.routine(rel))


class Reminders(Shop):
    FILES = {"docs/today.md": "Next: the refund email.\n", "docs/for-me.md": "Open on Mondays?\n",
             "docs/log.md": "Booking form done.\n"}

    def theirs(self):
        self.folder(dict({"CLAUDE.md": "We mend bikes.\n"}, **self.FILES))
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        for n, f in ((2, "today"), (6, "for-me"), (3, "log")):
            jobs[str(n)] = {"answer": "yours", "at": ["docs/%s.md:1" % f]}
        return self.ask(jobs)

    def session(self, event, sid):
        return self.org(event, stdin=json.dumps({"session_id": sid})).stdout

    def test_the_one_question_says_what_the_reminders_do(self):
        out = self.theirs()
        for words in ("Shall I make these changes?", "each session start shows the next step", "open questions",
                      "warned", "yes, without reminders"):
            self.assertIn(words, out)

    def test_yes_switches_them_on_with_their_file_names(self):
        self.apply_plan(self.theirs(), "--keep-in-order")
        out = self.session("start", "a")
        for words in ("the refund email", "Open on Mondays?", "docs/today.md", "docs/for-me.md"):
            self.assertIn(words, out)
        self.add("shop.py", "print(1)\n")
        self.assertIn("docs/log.md", self.session("stop", "a"))
        self.session("start", "b")
        self.add("shop.py", "print(2)\n")
        self.add("docs/log.md", "Booking form done.\nFixed the bell.\n")
        self.assertEqual(self.session("stop", "b"), "")

    def test_without_reminders_stays_quiet(self):
        self.apply_plan(self.theirs())
        self.assertEqual(self.session("start", "a"), "")


class Offer(Shop):
    ASK = "Shall I look at how your files are set up?"

    def test_setup_asks_once_and_not_again_after_a_no(self):
        self.folder({"CLAUDE.md": "We mend bikes.\n"})
        self.assertIn(self.ASK, self.run_py("setup.py").stdout)
        self.assertEqual(self.org("offer", "no").returncode, 0)
        self.assertNotIn(self.ASK, self.run_py("setup.py").stdout)
        self.assertIn("do not ask", self.org("offer").stdout)

    def test_the_skills_say_it_and_the_links_come_after(self):
        for name, words in (("setup-rules", (self.ASK, "offer no")),
                            ("organize", ("kind of work", "RECOMMENDED.md", "Never install"))):
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
                body = " ".join(f.read().split())
            for w in words:
                self.assertIn(w, body)


if __name__ == "__main__":
    unittest.main()
