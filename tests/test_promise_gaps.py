"""Small gaps found when five earlier promises were tried. Every project here is made up; no model is started."""
import json, os, re, sys, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts", "packs/tickets", "packs/handover"):
    sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
import organize  # noqa: E402
from test_claims import Base  # noqa: E402
from test_start import Start, ANSWERS  # noqa: E402
from test_decision import Decided  # noqa: E402
from test_news import News, ASK, BACK  # noqa: E402


class Clash(unittest.TestCase):
    """1b: opposite words other than always and never."""

    def test_short_against_long_with_more_words_on_one_side(self):
        for a, b in (("Keep replies short.", "Always write long replies with every detail."),
                     ("Keep answers brief.", "Give detailed answers to every question.")):
            self.assertTrue(organize.against(a, b), (a, b))

    def test_harmless_pairs(self):
        for a, b in (("Keep functions short.", "Write a long changelog entry."),
                     ("Keep replies short.", "Keep the tests green."),
                     ("Use short names.", "We wrote a long report last year.")):
            self.assertFalse(organize.against(a, b), (a, b))

    def test_the_page_says_what_is_not_seen(self):
        with open(os.path.join(ROOT, "docs", "skills.md"), encoding="utf-8") as f:
            self.assertIn("other words than", f.read())


class Said(Decided):
    """1d: a rule is sent to RULES.md."""
    test_it_is_said_back_once_with_the_words = test_what_is_no_decision = None
    test_only_the_persons_own_typed_words = test_one_that_is_written_down_passes = None
    test_off_until_switched_on_and_without_a_decisions_file = test_not_while_an_answer_is_being_redone = None

    def test_a_rule_goes_to_the_rules_file(self):
        for n, words in enumerate(("From now on always ask me before refunds.", "Never take orders after noon.",
                                   "From now on send me a draft first.")):
            self.typed(words, "r%d" % n)
            said = self.end("r%d" % n)
            self.assertIn("handover/decision", said, words)
            self.assertIn("RULES.md", said, words)

    def test_talk_with_never_and_always_is_no_rule(self):
        false = []
        for n, words in enumerate(("Never mind the header.", "Never before have I seen that.", "Always a pleasure.",
                                   "Never say never.", "Always the same trouble with it.", "Never thought of that.",
                                   "Never been there.", "Always?")):
            self.typed(words, "t%d" % n)
            if self.end("t%d" % n):
                false.append(words)
        self.assertEqual(false, [])


class Notes(Start):
    """1e: notes are asked for once; set-up before start adds the rows."""

    def test_set_up_first_still_gets_the_rows(self):
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.start(*ANSWERS)
        rules = self.body("RULES.md")
        self.assertIn("| never delete the records |", rules)
        self.assertIn("| never send a wrong price |", rules)

    def end(self, session="s"):
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": session, "cwd": self.p, "last_assistant_message": "I laid out the page."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "") if out.get("decision") == "block" else ""

    def act(self, tool, ti, session="s"):
        for script, event in (("guard.py", "PreToolUse"), ("record.py", "PostToolUse")):
            r = self.run_py(script, stdin=json.dumps({"hook_event_name": event, "session_id": session, "cwd": self.p,
                                                      "tool_name": tool, "tool_input": ti, "tool_response": {}}))
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_turn_that_changed_files_is_asked_for_the_notes_once(self):
        self.start(*ANSWERS)
        path = os.path.join(self.p, "page.html")
        self.act("Write", {"file_path": path, "content": "<p>x</p>"})
        self.put("page.html", "<p>x</p>")
        said = self.end()
        self.assertIn("handover/kept", said)
        self.assertIn("PROGRESS.md", said)
        self.assertIn("NEXT.md", said)
        self.act("Write", {"file_path": path, "content": "<p>y</p>"})
        self.assertNotIn("handover/kept", self.end())


class Off(unittest.TestCase):
    """2a: said where the promise is made."""

    def test_the_bullet_says_it_is_off_at_first(self):
        with open(os.path.join(ROOT, "packs", "tickets", "README.md"), encoding="utf-8") as f:
            bullet = re.search(r"(?s)\*\*No stopping with work left\.\*\*.*?\n- ", f.read()).group(0)
        self.assertIn("Off at first", bullet)
        self.assertIn("--mode stop", bullet)


SEVEN = ("The server is up and running now.", "Yes, the job is done.", "The site is online.", "The backup completed.",
         "Your report is ready and was sent.", "The import is in progress.", "Done, the worker is running.")
# written before the mend: nothing here reports how something stands
QUIET = ("Is the server up and running?", "I will say when the job is done.", "The job is not done.",
         "Tell me once the site is online.", "The backup has not completed.", "Your report will be ready tomorrow.",
         "If the import is in progress, wait.", "Run it and see whether the worker is running.",
         "The site is up to date with your notes.", "A backup is a copy of your files.",
         "The report is below.", "Online shops need a returns page.", "The work is yours to do.",
         "I can check that the job is done.", "The script waits until the server is ready.",
         "Your question about the server is a good one.", "The server should be up and running soon.",
         "Did the backup complete?", "We talked about the import in progress meetings.",
         "The price list is ready for your yes?")


def run_of(command):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash",
                                                          "input": {"command": command}}]}}


class Looked(News):
    """2c and 2d."""
    test_old_news_is_told_to_look = test_harmless_replies = test_a_look_in_this_turn_is_enough = None
    test_told_once = test_a_helper_too = test_not_said_twice_with_honest_reports = None

    def test_the_seven_are_told_to_look(self):
        missed = [t for n, t in enumerate(SEVEN) if "old-news" not in self.say(t, session="s%d" % n)]
        self.assertEqual(missed, [])

    def test_twenty_quiet_ones(self):
        wrong = [t for n, t in enumerate(QUIET) if self.say(t, session="q%d" % n)]
        self.assertEqual(wrong, [])

    def test_a_command_that_looks_at_nothing_is_no_look(self):
        for n, command in enumerate(("echo hi", "true", "sleep 2", "echo ok && date")):
            self.assertIn("old-news", self.say("The server is running.", (ASK, run_of(command), BACK), session="e%d" % n), command)
        for n, command in enumerate(("curl -s localhost:8000", "ps aux | grep server", "cat server.log")):
            self.assertEqual(self.say("The server is running.", (ASK, run_of(command), BACK), session="f%d" % n), "", command)


class Table(unittest.TestCase):
    """Promise 3: every tool of the list has a row."""

    def test_cursor_antigravity_and_the_git_line(self):
        with open(os.path.join(ROOT, "docs", "other-tools.md"), encoding="utf-8") as f:
            page = f.read()
        for tool in ("Cursor", "Antigravity", "git line"):
            self.assertRegex(page, r"(?m)^\| %s[^|]*\| all packs \| not tried \| not tried \| not tried \|" % tool)

    def test_the_table_is_still_what_run_py_writes(self):
        sys.path.insert(0, os.path.join(HERE, "real"))
        import run
        with open(os.path.join(ROOT, "docs", "other-tools.md"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn(run.short(run.load()), page)


if __name__ == "__main__":
    unittest.main()


from test_organize_ranges import Ranges  # noqa: E402


class Dated(Ranges):
    """1c: a dated decision is not made a rule without a question."""
    LINES = ("- 2030-01-05: we decided to close on Sundays.", "- we sell flowers", "- the shop is in town")

    def test_a_dated_line_named_as_a_rule_is_asked_about_and_stays(self):
        self.shop(*self.LINES)
        out = self.move(("4", "rules"), ("5", "stay"))
        self.assertIn("Is this a rule", out)
        self.apply_plan(out)
        self.assertNotIn("close on Sundays", self.text("RULES.md") if os.path.exists(os.path.join(self.p, "RULES.md")) else "")
        self.assertIn("close on Sundays", self.text("CLAUDE.md"))
        self.assertIn("Is this a rule", self.text("QUESTIONS.md"))

    def test_with_their_yes_it_moves(self):
        self.shop(*self.LINES)
        self.apply_plan(self.ask(self.nothing(j1={"answer": "yours", "at": ["CLAUDE.md:2"]}),
                                 move=[{"at": "CLAUDE.md:4", "to": "rules", "yes": True}]))
        self.assertIn("close on Sundays", self.text("RULES.md"))
