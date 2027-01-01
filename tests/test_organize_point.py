"""The routine points and does not close the search. Made-up folders of a small choir and an allotment."""
import json, os, re, subprocess, sys, unittest

from test_claims import S
from test_organize_jobs import Jobs

PLOT = {"CLAUDE.md": "# Plot\nWe keep the allotment rota for the Larch Road growers.\n",
        "minutes/spring.md": "Skipped the seed stall, the organisers never answer.\nBought more twine.\n",
        "minutes/safety.md": "Since the fall, a second person is in the shed whenever the strimmer runs.\n",
        "letters/from-ana.md": "Ana asks whether the gate can stay open on Sundays.\n",
        "members/bo.md": "Bo wants to know if a second water butt is allowed.\n"}


def plot(**changed):
    jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
    jobs["1"] = {"answer": "yours", "at": ["CLAUDE.md:2"]}
    jobs.update({k[1:]: v for k, v in changed.items()})
    return jobs


class Point(Jobs):
    def run_plan(self, files=None, jobs=None, **more):
        self.folder(files or PLOT)
        out = self.ask(jobs or plot(), **more)
        self.assertIn("apply --yes", out)
        self.org("apply", "--yes", self.code(out))
        return out

    def block(self):
        return self.raw("CLAUDE.md").decode().split("## Where things are (organize)")[1]


class JudgedRules(Point):
    def test_a_line_nobody_judged_is_listed_and_not_written_into_the_routine(self):
        out = self.run_plan()
        self.assertIn("minutes/spring.md:1", out)
        self.assertNotRegex(self.block(), r"before you act[^\n]*spring")

    def test_a_judged_rule_with_no_never_in_it_is_named(self):
        self.run_plan(rules=["minutes/safety.md:1"])
        self.assertRegex(self.block(), r"Read before you act[^\n]*`minutes/safety\.md`")
        self.assertNotIn("spring.md", self.block())

    def test_a_rule_that_is_not_there_is_refused(self):
        self.folder(PLOT)
        for bad in (["minutes/safety.md:9"], "minutes/safety.md:1"):
            self.assertIn("Nothing was changed", self.ask(plot(), rules=bad), bad)

    def test_look_lists_the_candidates(self):
        self.folder(PLOT)
        out = self.org("look").stdout
        self.assertRegex(out, r"SAY NEVER[^\n]*\n\s+minutes/spring\.md:1")


class NotTheLastWord(Point):
    def test_a_job_found_in_one_note_folder_says_others_may_stand_elsewhere_and_names_them(self):
        self.run_plan(jobs=plot(j6={"answer": "yours", "at": ["letters/from-ana.md:1"]}))
        more = [x for x in self.block().split("\n") if "may stand elsewhere" in x]
        self.assertEqual(len(more), 1, self.block())
        for folder in ("`letters/`", "`members/`", "`minutes/`"):
            self.assertIn(folder, more[0])

    def test_more_than_one_waiting_question_is_named(self):
        self.run_plan(jobs=plot(j6={"answer": "yours", "at": ["letters/from-ana.md:1", "members/bo.md:1"]}))
        first = [x for x in self.block().split("\n") if x.startswith("- Read first")][0]
        self.assertRegex(first, r"`letters/from-ana\.md`, `members/bo\.md` \(what waits for the person\)")

    def test_one_note_folder_needs_no_such_line(self):
        self.run_plan({"CLAUDE.md": "# Plot\nA rota.\n", "letters/from-ana.md": "Ana asks about the gate.\n"},
                      plot(j6={"answer": "yours", "at": ["letters/from-ana.md:1"]}))
        self.assertNotIn("may stand elsewhere", self.block())

    def test_the_skill_says_to_look_through_the_notes_within_a_limit_and_to_say_so(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        flat = " ".join(text.split())
        self.assertIn("every note file for waiting questions and rules", flat)
        self.assertIn("at most 60 files", flat)
        self.assertIn("say that you stopped at the limit", flat)


class Both(Point):
    FILES = dict(PLOT, **{"minutes/year.md": "No more bonfires after the autumn.\n",
                          "letters/draft.md": "We stop them because the neighbours' washing smelled of smoke.\n"})

    def test_a_reason_kept_in_another_file_is_named_with_the_decision(self):
        self.run_plan(self.FILES, plot(j4={"answer": "yours", "at": ["minutes/year.md:1", "letters/draft.md:1"]}))
        self.assertRegex(self.block(),
                         r"decided and why[^\n]*`minutes/year\.md`, `letters/draft\.md`")

    def test_a_decision_and_its_reason_in_one_file_get_no_extra_line(self):
        self.run_plan(self.FILES, plot(j4={"answer": "yours", "at": ["minutes/year.md:1"]}))
        self.assertNotIn("decided and why", self.block())

    def test_the_skill_asks_for_the_file_of_the_reason(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        self.assertIn("the file that holds the reason", " ".join(text.split()))


class AnswersFile(Point):
    def names(self):
        cmd = [sys.executable, os.path.join(S, "organize.py"), "answers"]
        runs = [subprocess.Popen(cmd, cwd=self.p, env=self.env, stdout=subprocess.PIPE, text=True) for _ in range(2)]
        paths = []
        for run in runs:
            out = run.communicate()[0]
            self.assertEqual(run.returncode, 0, out)
            paths.append(out.strip().split("\n")[-1])
        return paths

    def write_answers(self, path, scores=(0, 0, 0, 0, 0)):
        with open(path, "w") as f:
            json.dump({"jobs": plot(), "scores": list(scores)}, f)

    def left(self):
        own = os.path.join(self.p, ".organize")
        return [n for n in (os.listdir(own) if os.path.isdir(own) else []) if n.startswith("answers")]

    def test_two_runs_at_once_get_two_names_inside_the_project(self):
        self.folder(PLOT)
        paths = self.names()
        self.assertNotEqual(paths[0], paths[1])
        for path in paths:
            self.assertEqual(os.path.dirname(path), os.path.join(os.path.realpath(self.p), ".organize"), path)
            self.assertFalse(os.path.lexists(path), path)     # the writer makes it: nothing has to be read first
            self.write_answers(path)                          # and the folder is already there
        self.assertNotIn(".organize/", self.org("look").stdout)

    def denied(self, first):
        """Run "answers" where writing .organize/.gitignore is turned away, as Windows does when two runs swap it in at
        the same moment. first: what the other run did just before."""
        code = ("import sys; sys.path.insert(0, %r); import organize\n"
                "def write(path, body, mode=None):\n    %s\n    raise PermissionError(13, 'Access is denied')\n"
                "organize.write = write\nsys.exit(organize.main(['answers']))" % (S, first))
        return subprocess.run([sys.executable, "-c", code], cwd=self.p, env=self.env, capture_output=True, text=True)

    def test_the_other_run_wrote_the_same_small_file_first(self):
        self.folder(PLOT)
        r = self.denied("open(path, 'wb').write(body)")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("answers-", r.stdout)

    def test_a_folder_that_cannot_be_written_is_still_said(self):
        self.folder(PLOT)
        r = self.denied("pass")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("cannot be written", r.stdout + r.stderr)

    def test_a_link_or_a_file_where_the_folder_should_be_is_refused(self):
        self.folder(PLOT)
        own = os.path.join(self.p, ".organize")
        with open(own, "w") as f:
            f.write("theirs")
        self.assertIn("Nothing was changed: .organize is a file", self.org("answers").stdout)
        os.remove(own)
        away = os.path.join(self.top, "away")
        os.mkdir(away)
        os.symlink(away, own)
        self.assertIn("Nothing was changed: .organize is a link", self.org("answers").stdout)
        self.assertEqual(os.listdir(away), [])

    def test_a_finished_plan_apply_and_undo_leave_none(self):
        self.folder(PLOT)
        used, unused = self.names()
        self.write_answers(used)
        out = self.org("plan", "--answers", used).stdout
        self.assertIn("apply --yes", out)
        self.assertFalse(os.path.exists(used))
        self.write_answers(unused)
        self.org("apply", "--yes", self.code(out))
        self.assertEqual(self.left(), [])
        self.write_answers(self.names()[0])
        self.assertIn("Everything is as it was", self.org("undo").stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".organize")))

    def test_a_refused_plan_keeps_the_file_and_one_that_needs_nothing_leaves_no_folder(self):
        self.folder(PLOT)
        path = self.names()[0]
        with open(path, "w") as f:
            f.write("{")
        self.org("plan", "--answers", path)
        self.assertTrue(os.path.exists(path))
        self.write_answers(path, (1, 1, 1, 1, 1))
        self.assertIn("You need nothing from us", self.org("plan", "--answers", path).stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".organize")))

    def test_the_skill_takes_the_name_from_the_program(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        self.assertIn("`ORG answers`", text)
        self.assertNotIn("outside the project; never reuse", " ".join(text.split()))
        self.assertIn(".organize/", text)


class KeptForIt(Point):
    FILES = {"CLAUDE.md": "# Plot\nA rota.\n", "letters/from-ana.md": "Hello.\nAna asks about the gate.\n",
             "letters/from-bo.md": "Hello.\nWe stopped the raffle, it lost money.\n",
             "notes/van.txt": "The hire of the hall is not paid.\n",
             "walks/turns.md": "3 May 2026: one walk.\n9 Jun 2026: two walks.\n"}

    def jobs(self, **more):
        return plot(j4=dict({"answer": "part", "at": ["letters/from-bo.md:2"]}, **more),
                    j6={"answer": "part", "at": ["letters/from-ana.md:2"],
                        "add": ["Questions for Ana are in letters/from-ana.md."]},
                    j9={"answer": "part", "at": ["notes/van.txt:1"],
                        "add": ["Write any spending limit in notes/van.txt."]})

    def test_one_line_found_is_said_where_it_stands_and_is_not_the_place(self):
        out = self.run_plan(self.FILES, self.jobs())
        self.assertRegex(self.block(), r"decision stands at `letters/from-bo\.md:2`")
        self.assertRegex(self.block(), r"add it with its date and the reason to a `## Decisions` heading")
        self.assertRegex(self.block(), r"goes in a `## Open` heading")
        self.assertNotIn("van.txt.", self.block())
        self.assertNotIn("Questions for Ana", self.block())
        self.assertRegex(out, r"job 9 is not added[^\n]*notes/van\.txt")
        self.assertRegex(out, r"job 6 is not added[^\n]*letters/from-ana\.md")

    def test_a_file_judged_to_be_kept_for_it_is_named_as_the_place(self):
        jobs = self.jobs(kept=True)
        jobs["6"] = {"answer": "part", "at": ["letters/from-ana.md:2"], "kept": True}
        self.run_plan(self.FILES, jobs)
        self.assertRegex(self.block(), r"goes in `letters/from-ana\.md`")
        self.assertRegex(self.block(), r"reason to `letters/from-bo\.md`")

    def test_a_dated_list_nobody_judged_is_not_where_things_stand(self):
        self.run_plan(self.FILES, self.jobs())
        self.assertNotRegex(self.block(), r"stand now[^\n]*turns")

    def test_the_skill_asks_for_the_one_word(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        self.assertIn('"kept": true', text)


class QuestionNotInANote(Point):
    FILES = {"CLAUDE.md": "# Shop\nA made-up small business.\n", "notes/mail.txt": "Sam: the compost comes Friday.\n",
             "notes/jobs.md": "Ring the maker.\n"}

    def moved(self, **six):
        jobs = plot(j6=dict({"answer": "part", "at": ["notes/mail.txt:1"]}, **six))
        self.run_plan(self.FILES, jobs, move=[{"at": "notes/jobs.md:1", "to": "unsure"}])
        return self.raw("notes/mail.txt").decode()

    def test_a_note_not_kept_for_questions_gets_no_new_line(self):
        self.assertEqual(self.moved(), self.FILES["notes/mail.txt"])
        self.assertIn("Where does this belong?", self.raw("QUESTIONS.md").decode())
        self.assertIn("`QUESTIONS.md`", self.block())

    def test_a_file_kept_for_questions_still_gets_it(self):
        self.assertIn("Where does this belong?", self.moved(kept=True))

    def test_a_moved_line_does_not_go_into_the_note_either(self):
        jobs = plot(j6={"answer": "part", "at": ["notes/mail.txt:1"]})
        self.run_plan(self.FILES, jobs, move=[{"at": "notes/jobs.md:1", "to": "questions"}])
        self.assertEqual(self.raw("notes/mail.txt").decode(), self.FILES["notes/mail.txt"])


class LeftOutFile(Jobs):
    FILES = {"CLAUDE.md": "# Plot\nA rota.\nShall the gate stay open?\n", "minutes/a.md": "Ana asks about the gate.\n"}
    MOVE = [{"at": "CLAUDE.md:3", "to": "questions"}]

    def plan(self, line, scores=(1, 1, 0.5, 1, 0), **more):
        self.folder(self.FILES)
        jobs = plot(j8={"answer": "part", "at": ["CLAUDE.md:2"], "add": [line, "Say done only after you checked."]})
        return self.ask(jobs, scores=list(scores), move=self.MOVE, **more)

    def test_a_line_naming_a_file_the_left_out_moves_would_have_made_is_left_out_and_said(self):
        out = self.plan("Write what waits in QUESTIONS.md.")
        self.assertIn("apply --yes", out)
        self.assertRegex(out, r"job 8 is not added[^\n]*QUESTIONS\.md")
        self.org("apply", "--yes", self.code(out))
        text = self.raw("CLAUDE.md").decode()
        self.assertNotIn("Write what waits in", text)
        self.assertIn("Say done only after you checked.", text)

    def test_a_name_that_is_simply_wrong_is_still_refused(self):
        out = self.plan("Write what waits in NOWHERE.md.")
        self.assertIn("Nothing was changed", out)
        self.assertIn("NOWHERE.md", out)

    def test_with_the_moves_in_the_line_stands(self):
        out = self.plan("Write what waits in QUESTIONS.md.", sort=True)
        self.assertNotIn("job 8 is not added", out)


class RefusedWrite(Jobs):
    def test_the_skill_says_to_say_it_and_stop(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        flat = " ".join(text.split())
        self.assertIn("When a write is refused, tell the person in one sentence and stop there", flat)
        self.assertIn("never write it another way", flat)


class QuotedOnce(Point):
    SHUT = "the gate stays shut on Sundays"
    FILES = {"CLAUDE.md": "# Plot\nA rota.\nThe gate stays open on Sundays.\n",
             "journal/log.md": "1 Mar 2026: bought twine.\n8 Mar 2026: the gate stays shut on Sundays.\n",
             "minutes/choices.md": "We buy seed in bulk, because it is cheaper.\n"}

    def everywhere(self, words_):
        found = 0
        for folder, dirs, files in os.walk(self.p):
            dirs[:] = [d for d in dirs if d not in (".git", ".organize")]
            for name in files:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    found += f.read().count(words_)
        return found

    def jobs(self):
        return plot(j4={"answer": "yours", "at": ["journal/log.md:2"]})

    def test_a_dated_line_that_loses_is_pointed_to_and_not_quoted_again(self):
        pair = ["CLAUDE.md:3", "journal/log.md:2", "CLAUDE.md:3"]
        self.run_plan(self.FILES, self.jobs(), clashes=[pair])
        self.assertEqual(self.everywhere(self.SHUT), 1)
        self.assertRegex(self.raw("CLAUDE.md").decode(), r"No longer holds, from journal/log\.md:2")
        n = self.raw("CLAUDE.md").decode().split("\n").index("The gate stays open on Sundays.") + 1
        pair = ["CLAUDE.md:%d" % n, "journal/log.md:2"]
        self.assertIn("not asked again", self.ask(self.jobs(), clashes=[pair]))

    def test_a_dated_line_that_holds_is_pointed_to_and_not_quoted_again(self):
        self.run_plan(self.FILES, self.jobs(), clashes=[["CLAUDE.md:3", "journal/log.md:2", "journal/log.md:2"]])
        self.assertEqual(self.everywhere(self.SHUT), 1)
        self.assertRegex(self.raw("journal/log.md").decode() + self.raw("CLAUDE.md").decode(),
                         r"replaced by: the line at journal/log\.md:2")

    def test_an_open_question_points_at_a_dated_line_and_does_not_copy_it(self):
        self.run_plan(self.FILES, self.jobs(), clashes=[["CLAUDE.md:3", "journal/log.md:2"]])
        self.assertEqual(self.everywhere(self.SHUT), 1)

    def test_their_decisions_file_is_not_emptied_into_their_diary(self):
        self.folder(self.FILES)
        before = self.raw("minutes/choices.md")
        out = self.ask(self.jobs(), move=[{"at": "minutes/choices.md:1", "to": "decisions"}])
        self.assertIn("minutes/choices.md:1 stays", out)
        if "apply --yes" in out:
            self.org("apply", "--yes", self.code(out))
        self.assertEqual(self.raw("minutes/choices.md"), before)
        self.assertNotIn(b"seed in bulk", self.raw("journal/log.md"))


class MostlyAnswered(Jobs):
    FILES = {"CLAUDE.md": "# Plot\nA rota.\nSeed order is done.\n", "minutes/a.md": "Ana asks about the gate.\n"}
    MOVE = [{"at": "CLAUDE.md:3", "to": "done"}]

    def plan(self, scores, **more):
        self.folder(self.FILES)
        jobs = plot(j6={"answer": "yours", "at": ["minutes/a.md:1"]},
                    j8={"answer": "part", "at": ["CLAUDE.md:2"], "add": ["Say done only after you checked."]})
        return self.ask(jobs, scores=scores, move=self.MOVE, **more)

    def test_it_is_said_first_and_only_the_gaps_are_offered(self):
        out = self.plan([1, 1, 0.5, 1, 0])
        self.assertLess(out.index("already answer most of the five questions (3.5 of 5)"), out.index("THE TEN JOBS"))
        self.assertIn("sorting such a project did not clearly help", out)
        self.assertNotIn("THE MOVES", out)
        self.assertIn("apply --yes", out)                    # the gap is still offered

    def test_sorting_they_ask_for_is_still_done(self):
        self.assertIn("THE MOVES", self.plan([1, 1, 0.5, 1, 0], sort=True))

    def test_a_weak_project_is_sorted_as_before(self):
        out = self.plan([1, 0.5, 0, 1, 0])
        self.assertIn("THE MOVES", out)
        self.assertNotIn("already answer most", out)

    def test_the_skill_says_to_say_it_first(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        flat = " ".join(text.split())
        self.assertIn("did not clearly help", flat)
        self.assertIn("say so first", flat)


class OwnSum(Jobs):
    FILES, MOVE, plan = MostlyAnswered.FILES, MostlyAnswered.MOVE, MostlyAnswered.plan

    def test_the_program_says_the_sum_of_the_five_first_whatever_it_is(self):
        for scores, total in (([1, 0.5, 0, 1, 0], "2.5"), ([1, 1, 0.5, 1, 0], "3.5")):
            out = self.plan(scores)
            self.assertIn("Score of the five questions: %s of 5" % total, out)
            self.assertLess(out.index("Score of the five questions"), out.index("THE TEN JOBS"))

    def test_the_skill_says_to_say_that_number_and_no_other(self):
        text = open(os.path.join(os.path.dirname(S), "skills", "organize", "SKILL.md"), encoding="utf-8").read()
        flat = " ".join(text.split())
        self.assertIn("say the number the program prints, never a sum of your own", flat)
        self.assertNotIn("Write the score down in your reply", flat)


if __name__ == "__main__":
    unittest.main()


class SayDont(Point):
    RULES = ["Don't change a signed order.", "- Do not mail the list to anyone.", "- Don’t touch the ledger."]
    CHAT = ["I don't know who has the key.", "Don't worry about the rain.", "Do not worry, it was found."]

    def test_look_lists_rules_worded_dont_and_do_not_and_not_chat(self):
        self.folder({"minutes/orders.md": "\n".join(self.RULES + self.CHAT) + "\n"})
        out = self.org("look").stdout.split("SAY NEVER")[1]
        for n in (1, 2, 3):
            self.assertIn("minutes/orders.md:%d " % n, out)
        for n in (4, 5, 6):
            self.assertNotIn("minutes/orders.md:%d " % n, out)
