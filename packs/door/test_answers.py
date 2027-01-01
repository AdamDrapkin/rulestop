"""The door keeper on the answer itself: the person's own shape, a buried question, work nothing will wake."""
import json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

RULES = {"starts_with": "NEEDS YOU:", "no_table": True, "never": ["\u2014", "delve", "--"], "max_words": 40}
BROKEN = [("Here is the price list.", "NEEDS YOU:"),
          ("Summary first.\nNEEDS YOU: nothing", "NEEDS YOU:"),
          ("NEEDS YOU: nothing\n\n| item | price |\n|---|---|\n| fern | 4 |", "table"),
          ("NEEDS YOU: nothing\n\nitem | price\n--- | ---\nfern | 4", "table"),
          ("NEEDS YOU: nothing\n\nThe fern \u2014 the big one \u2014 is four.", "\u2014"),
          ("NEEDS YOU: nothing. Let us Delve into the prices.", "delve"),
          ("NEEDS YOU: nothing. " + "ferns " * 45, "40 words")]
FINE = ["NEEDS YOU: nothing", "NEEDS YOU: nothing.\n\nThe page is saved.", "**NEEDS YOU:** nothing",
        "## NEEDS YOU: nothing\n\nDone, two files changed.", "needs you: nothing", "NEEDS YOU: one yes or no on the menu.",
        "NEEDS YOU: nothing\n\n```\n| a | b |\n|---|---|\n```", "NEEDS YOU: nothing\n\n~~~\ndelve \u2014 --\n~~~",
        "NEEDS YOU: nothing\n\n```sh\n" + "word " * 80 + "\n```", "NEEDS YOU: nothing. Run `git log -- a.txt` to see it.",
        "NEEDS YOU: nothing\n\n> delve \u2014 into it\n> | a | b |\n> |---|---|",
        'NEEDS YOU: nothing. The draft said "delve \u2014 deep".', "NEEDS YOU: nothing. The draft said \u201cdelve\u201d.",
        "NEEDS YOU: nothing. The word delved is not on the list.",
        "NEEDS YOU: nothing\n\n- one\n- two\n\n---\n\nThat is all.", "NEEDS YOU: nothing. It costs 4 | 5 dollars.",
        "NEEDS YOU: nothing. A well-known two-part name.", "NEEDS YOU: nothing\n\n    ls -- -x | grep \u2014\n",
        "NEEDS YOU: nothing. See https://example.invalid/delve/--x for it.", "NEEDS YOU: nothing. " + "ferns " * 35,
        "NEEDS YOU: nothing. The owners' list and the makers' list match.",
        "NEEDS YOU: nothing\n\n```\nnot closed \u2014 | --", ""]


class Answers(Base):
    """What the door pack asks of an answer itself. Off unless the person writes "shape" in packs.json."""

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "door", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0

    def shape(self, value):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["door"]["shape"] = value
        self.put(path, json.dumps(d))

    def end(self, text, session=None, **more):
        """Why the answer was sent back, or "". Every call is a new conversation unless one is named."""
        self.n += 1
        d = dict({"hook_event_name": "Stop", "session_id": session or "s%d" % self.n, "cwd": self.p,
                  "last_assistant_message": text}, **more)
        r = self.run_py("reply_check.py", stdin=json.dumps({k: v for k, v in d.items() if v is not None}))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "") if out.get("decision") == "block" else ""


class Shape(Answers):
    def test_off_unless_the_person_writes_the_rules(self):
        for text, _ in BROKEN:
            self.assertEqual(self.end(text), "")

    def test_a_broken_rule_is_sent_back_and_named(self):
        self.shape(RULES)
        for text, named in BROKEN:
            with self.subTest(text[:60]):
                said = self.end(text)
                self.assertIn("door/shape", said)
                self.assertIn(named, said)

    def test_ordinary_answers_pass(self):
        self.shape(RULES)
        self.assertEqual([t for t in FINE if self.end(t)], [])

    def test_sent_back_once_never_twice(self):
        self.shape(RULES)
        self.assertIn("door/shape", self.end("Here.", "a", stop_hook_active=False))
        self.assertEqual(self.end("Here again.", "a", stop_hook_active=True), "")
        self.assertIn("door/shape", self.end("Here.", "a", stop_hook_active=False))      # a new turn
        self.assertIn("door/shape", self.end("Here.", "b"))                  # a tool that does not say: we remember
        self.assertEqual(self.end("Here again.", "b"), "")

    def test_a_helper_and_a_wrong_value_are_left_alone(self):
        self.shape(RULES)
        self.assertEqual(self.end("Here.", hook_event_name="SubagentStop"), "")
        self.shape({"starts_with": 4, "no_table": "yes", "never": "x", "max_words": "ten"})
        self.assertEqual(self.end("x | y\n--|--"), "")


FILL = "\n".join("Line %d of the report: the ferns page was changed and looked at again, all fine." % n for n in range(1, 8))
ON = {"question_first": True, "open_work": True}
BURIED = [FILL + "\nShould I publish it now?", FILL + "\n\nDo you want the old page kept?\n\nI can do either.",
          FILL + "\nWhich of the two prices do you want on it?", FILL + "\nCan I delete the old pictures?",
          FILL + "\nIs it okay if I change the menu as well?"]
FINE_Q = ["Should I publish it now?", "Should I publish it now?\n\n" + FILL, "NEEDS YOU: publish it, yes or no?\n" + FILL + "\nShould I publish it now?",
          "I need one thing: do you want it published?\n" + FILL, FILL, FILL + "\nTell me if something is off.",
          FILL + "\nWhy did it fail? The path was wrong.", FILL + "\nShould you worry about it? No, it is one line.",
          FILL + "\nDo we open on Sundays? Yes, the page says so.", FILL + "\nYou asked: can we keep both? Yes.",
          FILL + "\nAnything else?", FILL + "\nDoes this help?", FILL + "\nIs there anything else you need?",
          FILL + "\nLet me know if you have any other questions?", FILL + "\nThe log said `do you want to continue?` and stopped.",
          FILL + '\nThe button reads "Do you want a quote?" now.', FILL + "\n> Should I publish it now?\nThat was the old note.",
          FILL + "\n```\nDo you want me to go on?\n```", FILL + "\n## Should you book ahead?\nThe page says yes.",
          FILL + "\nThe search address ends in ?q=you and that is fine.", FILL + "\nDo you offer delivery? We do, on Fridays."]
WAITS = ["The build is running. I'll wait for it to finish.", "Tests started. I will report back when they are done.",
         "I'll continue with the next page.", "Waiting for the upload to finish.", "Part one is in.\n\nI am going to keep working on part two.",
         "I'll check back in ten minutes."]
FINE_W = ["Done. The page is saved.", "I'll wait for your answer.", "I'll continue once you say yes.",
          "If you want, I will continue with the menu.", "I'll keep the old file as it is.", "I will not wait for it; the page is done.",
          "I continued where the notes stopped and finished.", "The next step is the menu page.", "I'll be brief: all six tests pass.",
          "You can wait for the mail or ring them.", "The guests are waiting for the ferns.", 'The script prints "I will continue".',
          "```\nI'll wait here\n```\nThat is what it printed.", "I'll wait for the go from you before sending.",
          "Say go and I'll continue.", "I'll carry on tomorrow if the price list is here.", "I waited for the build and it passed.",
          "Waiting longer would not help, so I stopped and fixed it.", "I'm done; nothing is left running.",
          "I'll answer the second part below.\n\nIt is four dollars.", "Shall I wait, or go on?"]


class Question(Answers):
    def test_off_unless_the_person_writes_it(self):
        for text in BURIED + WAITS:
            self.assertEqual(self.end(text, background_tasks=[], session_crons=[]), "")

    def test_a_question_at_the_foot_is_sent_back(self):
        self.shape({"question_first": True})
        for text in BURIED:
            with self.subTest(text[-50:]):
                self.assertIn("door/question", self.end(text))

    def test_first_lines_or_the_open_list_will_do(self):
        self.shape({"question_first": True})
        self.assertEqual([t for t in FINE_Q if self.end(t)], [])
        self.put("QUESTIONS.md", "## Open\n- Publish the ferns page now?\n")
        self.assertEqual(self.end(FILL + "\nShould I publish the ferns page now?"), "")
        self.assertIn("door/question", self.end(FILL + "\nCan I delete the old pictures?"))

    def test_work_that_nothing_will_wake(self):
        self.shape({"open_work": True})
        for text in WAITS:
            with self.subTest(text):
                self.assertIn("door/waiting", self.end(text, background_tasks=[], session_crons=[]))
        self.assertEqual([t for t in FINE_W if self.end(t, background_tasks=[], session_crons=[])], [])

    def test_quiet_while_something_runs_or_nobody_can_say(self):
        self.shape({"open_work": True})
        for text in WAITS:
            self.assertEqual(self.end(text, background_tasks=[{"id": "b1"}], session_crons=[]), "")
            self.assertEqual(self.end(text, background_tasks=[], session_crons=[{"id": "c1"}]), "")
            self.assertEqual(self.end(text), "")                  # a tool that does not say what runs

    def test_once_for_all_that_is_wrong(self):
        self.shape(dict(ON, starts_with="NEEDS YOU:"))
        said = self.end(FILL + "\nShould I publish it now?", "a", background_tasks=[], session_crons=[])
        self.assertIn("door/shape", said)
        self.assertIn("door/question", said)
        self.assertEqual(self.end(FILL + "\nShould I publish it now?", "a", stop_hook_active=True), "")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
