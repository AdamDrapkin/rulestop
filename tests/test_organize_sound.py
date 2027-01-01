"""Set-up that knows when to leave a project alone: a full score, no doubled line, an answered clash."""
import json, os, unittest

from test_organize_jobs import GOOD, Jobs, answers

FULL, LOW = [1, 1, 1, 1, 1], [1, 0.5, 1, 0, 1]


class FullScore(Jobs):
    def gaps(self):
        return answers(j6={"answer": "nothing"}, j9={"answer": "nothing"},
                       j10={"answer": "part", "at": ["docs/log.md:1"], "add": ["Keep docs/log.md under 200 lines."]})

    def test_missing_or_odd_scores_are_refused_and_say_what_to_write(self):
        self.folder()
        before = self.snapshot()
        for scores in (None, [1, 1, 1, 1], [1, 1, 1, 1, 2], [1, 1, 1, 1, "1"], [True] * 5, "11111"):
            more = {} if scores is None else {"scores": scores}
            path = os.path.join(self.top, "answers.json")
            with open(path, "w") as f:
                json.dump(dict(more, jobs=self.gaps()), f)
            out = self.org("plan", "--answers", path).stdout
            self.assertIn("Nothing was changed", out, scores)
            self.assertIn('"scores": [', out)
        self.assertEqual(self.snapshot(), before)

    def test_five_of_five_writes_and_drafts_nothing(self):
        self.folder()
        before = self.snapshot()
        out = self.ask(self.gaps(), scores=FULL)
        self.assertIn("You need nothing from us", out)
        self.assertNotIn("Shall I", out)
        self.assertNotIn("apply --yes", out)
        later = [l for l in out.split("\n") if "--pack" in l]
        self.assertEqual(len(later), 1, out)
        self.assertIn("money", later[0])
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.exists(".organize"))

    def test_below_five_or_with_a_clash_it_still_plans(self):
        self.folder()
        self.assertIn("apply --yes", self.ask(self.gaps(), scores=LOW))
        out = self.ask(self.gaps(), scores=FULL, clashes=[["GUIDE.md:4", "CLAUDE.md:2"]])
        self.assertNotIn("You need nothing", out)


NAMING = {"CLAUDE.md": "# Bench\nRead TODAY.md first. Decisions: docs/why.md. Open questions: docs/ask-me.md.\n"
                       "Done work: docs/log.md. Rules: docs/house-rules.md.\n",
          "TODAY.md": "Next: add the slots.\n", "docs/why.md": "One file, because it opens anywhere.\n",
          "docs/ask-me.md": "Saturdays in January?\n", "docs/log.md": "Moved the start time.\n",
          "docs/house-rules.md": "- Never delete a booking; mark it cancelled.\n- Keep docs/log.md under 100 lines, with no phone number in it.\n"}
AT = {1: "CLAUDE.md:1", 2: "TODAY.md:1", 3: "docs/log.md:1", 4: "docs/why.md:1", 5: "docs/house-rules.md:1",
      6: "docs/ask-me.md:1", 7: "docs/house-rules.md:1", 8: "docs/house-rules.md:1", 9: "docs/house-rules.md:1", 10: "docs/log.md:1"}


def theirs(**changed):
    jobs = {str(n): {"answer": "yours", "at": [at]} for n, at in AT.items()}
    jobs.update({k[1:]: v for k, v in changed.items()})
    return jobs


def part(job, *add):
    return {"answer": "part", "at": [AT[job]], "add": list(add)}


class SayNothingTwice(Jobs):
    def claude(self):
        with open(os.path.join(self.p, "CLAUDE.md"), encoding="utf-8") as f:
            return f.read()

    def apply_(self, out):
        self.org("apply", "--yes", self.code(out))
        return self.claude()

    def test_a_routine_line_for_a_file_they_already_name_is_left_out(self):
        self.folder(NAMING)
        got = self.apply_(self.ask(theirs(j8=part(8, "Say done only after the check passes."))))
        ours = got.split("(organize)")[1]
        for name in ("TODAY.md", "docs/why.md", "docs/ask-me.md", "docs/log.md", "docs/house-rules.md"):
            self.assertNotIn(name, ours)
        self.assertIn("Say done only after the check passes.", ours)

    def test_when_only_the_undo_line_would_be_left_nothing_is_written(self):
        self.folder(NAMING)
        before = self.snapshot()
        out = self.ask(theirs(j5={"answer": "nothing"}))
        self.assertNotIn("apply --yes", out)
        self.assertEqual(self.snapshot(), before)

    def test_an_add_line_naming_what_is_not_there_is_refused(self):
        self.folder(NAMING)
        before = self.snapshot()
        for line, missing in (("Add a line to LOG-BOOK.md.", "LOG-BOOK.md"), ("Move it under ## Done in docs/log.md.", "## Done"),
                              ('Put it under the "Finished" heading.', "Finished"), ("Run `python3 check.py` first.", "check.py")):
            out = self.ask(theirs(j8=part(8, line)))
            self.assertIn("Nothing was changed", out, line)
            self.assertIn(missing, out)
        self.assertEqual(self.snapshot(), before)
        for line in ("Keep log.md short, see https://example.com/a.md.", "We use Node.js, e.g. for the site."):
            self.assertIn("apply --yes", self.ask(theirs(j8=part(8, line))), line)

    def test_an_add_line_already_in_their_files_is_left_out_and_said(self):
        self.folder(NAMING)
        out = self.ask(theirs(j8=part(8, "Say done only after the check passes."),
                              j7=part(7, "Never delete a booking; mark it cancelled."),
                              j10=part(10, "Keep docs/log.md under 100 lines with no phone number in it.",
                                       "Say done only after the check passes.")))
        self.assertIn("docs/house-rules.md:1 already says it", out)
        self.assertIn("docs/house-rules.md:2 already says it", out)
        got = self.apply_(out)
        self.assertNotIn("Never delete a booking", got)
        self.assertNotIn("under 100 lines", got)
        self.assertEqual(got.count("after the check passes"), 1)

    def test_a_small_project_names_no_missing_file_and_writes_no_empty_heading(self):
        self.folder({"CLAUDE.md": "We mend bikes.\n"})
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        got = self.apply_(self.ask(jobs))
        for name in ("NEXT.md", "QUESTIONS.md", "HANDOFF.md"):
            self.assertNotIn(name, got)
        for head in ("## The next step", "## Open", "## Decisions", "## Done"):
            self.assertIn("`%s`" % head, got)           # named as where the first one goes
            self.assertNotIn("\n%s\n" % head, got)      # and not written with nothing in it

    def test_a_file_that_does_two_jobs_is_named_once_in_the_read_first_line(self):
        self.folder({"CLAUDE.md": "We mend bikes.\n", "todo.txt": "next: flyer\nwaiting: a date\n"})
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        jobs.update({"2": {"answer": "yours", "at": ["todo.txt:1"]}, "6": {"answer": "yours", "at": ["todo.txt:2"]}})
        got = self.apply_(self.ask(jobs))
        first = [l for l in got.split("\n") if l.startswith("- Read first")][0]
        self.assertEqual(first.count("todo.txt"), 1, first)
        self.assertIn("the next step, what waits for the person", first)

    def test_a_plan_without_answers_makes_the_heading_it_names(self):
        self.folder({"CLAUDE.md": "We mend bikes.\n"})
        got = self.apply_(self.org("plan").stdout)
        self.assertIn("\n## Done\n", got)


class AnsweredClash(Jobs):
    TWO = ["CLAUDE.md:2", "CLAUDE.md:3"]

    def go(self, crlf=False, extra=(), pair=None):
        text = "# Shop\n- Always ask before you change a price.\n- Prices may be changed freely in spring.\nWe paint signs.\n"
        files = {"CLAUDE.md": text.replace("\n", "\r\n") if crlf else text}
        files.update(extra)
        for rel, body in files.items():
            self.add(rel, body)
        jobs = {str(n): {"answer": "yours", "at": ["CLAUDE.md:4"]} for n in range(1, 11)}
        return self.ask(jobs, scores=LOW, clashes=[pair or self.TWO + ["CLAUDE.md:2"]])

    def test_the_line_that_holds_stays_and_the_other_goes_to_decisions(self):
        for crlf in (False, True):
            out = self.go(crlf)
            before = self.snapshot()
            self.assertIn("replaced by", out)
            self.assertNotIn("Which holds?", out)
            self.org("apply", "--yes", self.code(out))
            got = self.raw("CLAUDE.md").decode()
            rules, kept = got.split("## Decisions", 1)
            self.assertIn("Always ask before you change a price.", rules)
            self.assertNotIn("changed freely", rules)
            self.assertIn('Prices may be changed freely in spring. (replaced by: "Always ask before you change a price.")', kept)
            self.assertNotIn("Which holds", got)
            self.assertFalse(self.exists("QUESTIONS.md"))
            if crlf:
                self.assertEqual(got.count("\n"), got.count("\r\n"))
            self.org("undo")
            self.assertEqual(self.snapshot(), before)

    def test_it_goes_to_their_decisions_file(self):
        self.add("docs/why.md", "Cash too, because members asked.\n")
        self.add("CLAUDE.md", "- Ask first.\n- Never ask.\n")
        jobs = {str(n): {"answer": "yours", "at": ["docs/why.md:1"]} for n in range(1, 11)}
        out = self.ask(jobs, scores=LOW, clashes=[["CLAUDE.md:1", "CLAUDE.md:2", "CLAUDE.md:1"]])
        self.org("apply", "--yes", self.code(out))
        self.assertIn('Never ask. (replaced by: "Ask first.")', self.raw("docs/why.md").decode())
        self.assertNotIn("Never ask", self.raw("CLAUDE.md").decode().split("(organize)")[0])

    def test_a_holds_that_is_neither_line_or_a_line_that_both_wins_and_loses_is_refused(self):
        out = self.go(pair=self.TWO + ["CLAUDE.md:4"])
        self.assertIn("Nothing was changed", out)
        jobs = {str(n): {"answer": "yours", "at": ["CLAUDE.md:4"]} for n in range(1, 11)}
        out = self.ask(jobs, scores=LOW, clashes=[self.TWO + ["CLAUDE.md:2"], ["CLAUDE.md:3", "CLAUDE.md:4", "CLAUDE.md:3"]])
        self.assertIn("Nothing was changed", out)

    def test_without_an_answer_it_is_asked_as_before(self):
        out = self.go(pair=self.TWO)
        self.assertIn("Which holds?", out)


if __name__ == "__main__":
    unittest.main()
