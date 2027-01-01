"""Compare by job: the program lists facts, the agent's answers are taken in and checked, and only what is
missing is planned. The folders are made up: an empty one, a messy one, a good one with other file names than
ours, and one with no gap."""
import json, os, re, unittest

import test_organize
from test_claims import Base, ROOT

KEY = "sk-ant-" + "a1B2c3D4" * 5
GOOD = {"GUIDE.md": "# Kiln\n\nA booking page for a pottery studio, for its two teachers.\nNever charge a card without a yes.\n",
        "CLAUDE.md": "Read GUIDE.md first.\nAsk before anything costs money.\n",
        "docs/today.md": "Next: the refund email.\n", "docs/log.md": "Booking form done.\n",
        "docs/why.md": "We take cash too, because members asked.\n", "docs/for-me.md": "Open on Mondays?\n"}
JOBS_AT = {1: "GUIDE.md:3", 2: "docs/today.md:1", 3: "docs/log.md:1", 4: "docs/why.md:1", 5: "GUIDE.md:4",
           6: "docs/for-me.md:1", 7: "GUIDE.md:4", 8: "GUIDE.md:4", 9: "CLAUDE.md:2", 10: "docs/log.md:1"}


def answers(**changed):
    jobs = {str(n): {"answer": "yours", "at": [at]} for n, at in JOBS_AT.items()}
    jobs.update({k[1:]: v for k, v in changed.items()})
    return jobs


class Jobs(Base):
    setup_rules = False

    def setUp(self):
        super().setUp()
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")

    org, add, raw, snapshot, exists = (getattr(test_organize.Organize, n) for n in ("org", "add", "raw", "snapshot", "exists"))

    def folder(self, files=None):
        for rel, text in (GOOD if files is None else files).items():
            self.add(rel, text)

    def ask(self, jobs=None, **more):
        path = os.path.join(self.top, "answers.json")
        with open(path, "w") as f:
            json.dump(dict({"jobs": jobs, "scores": [0] * 5} if jobs is not None else {}, **more), f)
        return self.org("plan", "--answers", path).stdout

    def code(self, out):
        return re.search(r"apply --yes (\w{8})", out).group(1)


class RangeAtAJob(Jobs):
    def test_lines_that_exist_are_taken_as_the_place(self):
        self.folder()
        out = self.ask(answers(j1={"answer": "yours", "at": ["GUIDE.md:1-3"]}))
        self.assertIn("GUIDE.md:1", out)
        self.assertNotIn("is not a file and line", out)
        self.assertIn("yours does all ten jobs", out)

    def test_a_range_that_is_not_there_says_what_to_write(self):
        self.folder()
        for at in ("GUIDE.md:3-9", "GUIDE.md:4-3", "GUIDE.md:2-2"):
            out = self.ask(answers(j1={"answer": "yours", "at": [at]}))
            self.assertIn("GUIDE.md:", out)
            self.assertIn("as GUIDE.md:", out, at)
            self.assertFalse(self.exists(".organize"), at)

    def test_a_clash_still_names_single_lines_and_says_so(self):
        self.folder()
        out = self.ask(answers(), clashes=[["GUIDE.md:1-3", "docs/log.md:1"]])
        self.assertIn("as GUIDE.md:1", out)


class CompareByJob(Jobs):
    def test_look_lists_facts_and_no_count_of_unchecked_rules(self):
        self.folder()
        self.add("notes/env.txt", "one\ntoken = %s\n" % KEY)
        self.add(".claude/settings.json", json.dumps({"hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR"/tools/guard.py'}]}],
            "Stop": [{"hooks": [{"type": "command", "command": "bash tools/gone.sh"}]}]}}))
        self.add("tools/guard.py", "print('x')\n")
        self.add("rules/enforcement.json", json.dumps({"groups": {"verifier": "off", "gate": "block"}}))
        out = self.org("look").stdout
        self.assertNotIn("NOTHING CHECKS", out)
        self.assertNotRegex(out, r"rule lines have no")
        self.assertRegex(out, r"docs/today\.md: 1 lines, changed \d{4}-\d\d-\d\d")
        self.assertRegex(out, r"PreToolUse Bash .*tools/guard\.py: there")
        self.assertRegex(out, r"Stop .*tools/gone\.sh: MISSING")
        self.assertRegex(out, r"rules/enforcement\.json: groups\.verifier is off")
        self.assertRegex(out, r"notes/env\.txt:2: .*key")
        self.assertIn("SHAPED LIKE A KEY: 1", out)
        self.assertNotIn(KEY, out)

    def test_an_answer_naming_a_missing_file_or_line_is_refused(self):
        self.folder()
        before = self.snapshot()
        for at in ("docs/nothing.md:1", "docs/today.md:9", "docs/today.md", "../answers.json:1", "docs/today.md:0"):
            out = self.ask(answers(j2={"answer": "yours", "at": [at]}))
            self.assertIn("Nothing was changed", out, at)
            self.assertNotIn("apply --yes", out)
        for bad in ({"answer": "yours", "at": []}, {"answer": "perhaps", "at": ["GUIDE.md:1"]},
                    {"answer": "clash", "at": ["docs/today.md:1"]}, {"answer": "part", "at": ["docs/today.md:1"], "add": ["@secret.md"]},
                    {"answer": "nothing", "at": ["docs/today.md:1"]}):
            self.assertIn("Nothing was changed", self.ask(answers(j2=bad)), bad)
        short = answers()
        del short["4"]
        self.assertIn("Nothing was changed", self.ask(short))
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.exists(".organize"))

    def test_no_gap_needs_nothing_and_writes_nothing(self):
        self.folder()
        before = self.snapshot()
        out = self.ask(answers(j2={"answer": "better", "at": ["docs/today.md:1"]}))
        self.assertIn("You need nothing from us", out)
        self.assertIn("docs/today.md:1", out)
        self.assertNotIn("apply --yes", out)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.exists(".organize"))

    def test_places_that_disagree_are_asked_and_no_file_is_added(self):
        self.folder()
        self.add("docs/plan.md", "Next: the gallery page.\n")
        before = self.snapshot()
        out = self.ask(answers(j2={"answer": "clash", "at": ["docs/today.md:1", "docs/plan.md:1"]}))
        self.assertIn("yours does this in several places that disagree: which one holds?", out)
        self.assertIn("docs/plan.md:1", out)
        self.assertNotIn("You need nothing", out)
        self.assertNotIn("apply --yes", out)
        self.assertEqual(self.snapshot(), before)

    def test_a_good_folder_gets_only_what_is_missing_and_keeps_its_names(self):
        self.folder()
        before = self.snapshot()
        out = self.ask(answers(j6={"answer": "nothing"},
                               j10={"answer": "part", "at": ["docs/log.md:1"], "add": ["Keep docs/log.md under 200 lines."]}))
        self.assertEqual(sorted(json.loads(self.raw(".organize/drafts.json"))), ["CLAUDE.md"])
        self.org("apply", "--yes", self.code(out))
        for rel in GOOD:
            if rel != "CLAUDE.md":
                self.assertEqual(self.raw(rel), before[rel.replace("/", os.sep)], rel)
        for name in ("NEXT.md", "DECISIONS.md", "PROGRESS.md", "HANDOFF.md", "RULES.md"):
            self.assertFalse(self.exists(name), name)
        claude = self.raw("CLAUDE.md").decode()
        self.assertTrue(claude.startswith(GOOD["CLAUDE.md"]))
        self.assertIn("Keep docs/log.md under 200 lines.", claude)
        self.assertIn("a `## Open` heading in this file (add it with the first one)", claude)
        self.assertEqual(self.org("undo").returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_a_messy_folder_gets_files_for_what_nothing_does(self):
        self.folder({"CLAUDE.md": "We mend bikes.\nDo the flyer next.\nNever promise a date.\n"})
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        jobs["1"] = {"answer": "yours", "at": ["CLAUDE.md:1"]}
        jobs["5"] = {"answer": "yours", "at": ["CLAUDE.md:3"]}
        jobs["2"] = {"answer": "part", "at": ["CLAUDE.md:2"], "add": ["Keep the one next step on one line."]}
        out = self.ask(jobs)
        self.assertEqual(sorted(json.loads(self.raw(".organize/drafts.json"))), ["CLAUDE.md"])
        for pack in ("--pack safety", "--pack honest-reports", "--pack money"):
            self.assertIn(pack, out)
        self.org("apply", "--yes", self.code(out))
        self.assertTrue(self.raw("CLAUDE.md").decode().startswith("We mend bikes.\nDo the flyer next.\n"))

    def test_an_empty_folder_is_asked_three_things_first(self):
        for out in (self.org("look").stdout, self.ask({})):
            for words in ("What is this, and who is it for?", "What may never be done without asking you?", "What may it cost?"):
                self.assertIn(words, out)
        self.assertEqual(self.snapshot(), {})
        self.assertIn("What may it cost?", self.ask(about={"what": "A choir's website", "never": "Send a mail"}))
        out = self.ask(about={"what": "A choir's website, for its members.", "never": "Send a mail", "cost": "10 dollars a month"})
        self.org("apply", "--yes", self.code(out))
        self.assertIn("A choir's website, for its members.", self.raw("CLAUDE.md").decode())
        rules = self.raw("RULES.md").decode()
        self.assertIn("Send a mail", rules)
        self.assertIn("10 dollars a month", rules)
        for name in ("NEXT.md", "DECISIONS.md", "QUESTIONS.md"):
            self.assertFalse(self.exists(name), name)     # nothing to put in them yet

    def test_the_skill_says_the_jobs_the_answers_and_the_five_questions(self):
        with open(os.path.join(ROOT, "skills", "organize", "SKILL.md"), encoding="utf-8") as f:
            body = " ".join(f.read().split())
        for words in ("plan --answers", "which one holds?", "What is this project?", "What is next?", "What may never happen?",
                      "What was decided last, and why?", "What waits for the person?", "ORG undo", "You need nothing from us"):
            self.assertIn(words, body)


if __name__ == "__main__":
    unittest.main()
