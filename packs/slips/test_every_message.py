"""Slips: after each message the person typed the agent asks itself whether it was a correction; a repeated kind of
mistake needs a test. Every message and name here is made up."""
import json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
import test_slips
from test_claims import BASH, Base, ROOT, typed_at_a_stand_in

SETUP = os.path.join(ROOT, "scripts", "setup.py")
QUESTION = ("After each of your messages, shall your agent ask itself whether you corrected it? "
            "It costs a little of your plan each time.")
NOTICE = "<task-notification>\n<task-id>b1</task-id>\n<status>completed</status>\n</task-notification>"


class Every(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "slips", "--mode", "stop").returncode, 0)
        os.makedirs(os.path.join(self.p, "tickets"), exist_ok=True)
        self.log = os.path.join(self.p, "tickets", "slips.md")
        self.put(self.log, "# Slips\n")
        self.record = os.path.join(self.p, ".rulestop", "state", "slips-messages.jsonl")

    switch = test_slips.Correction.switch

    def on(self, mode=None):
        if mode:
            self.run_py("setup.py", "--pack", "slips", "--mode", mode)
        self.switch(correction=False, every_message=True)

    def say(self, text, session="s"):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = json.load(f)["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        r = subprocess.run([BASH, "-c", line], cwd=self.p, env=dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT), timeout=30,
                           capture_output=True, text=True, encoding="utf-8",
                           input=json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": session,
                                             "prompt_id": "same-for-both-shapes", "cwd": self.p, "prompt": text}))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def end(self, reply="Here.", session="s", again=False):
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": session, "cwd": self.p, "stop_hook_active": again,
             "last_assistant_message": reply}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def rows(self):
        with open(self.record, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.startswith("{")]

    def answers(self):
        return [(x["n"], x["answer"]) for x in self.rows() if x.get("answer")]

    def add(self, text="- 2026-01-06 | the button sat too high | no check yet | open\n"):
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(text)

    def test_off_at_the_start(self):
        self.assertEqual(self.say("it sits too high"), "")
        self.assertEqual(self.end(), "")
        self.assertFalse(os.path.exists(self.record))

    def test_both_shapes_count_each_once(self):
        # Claude Code sends a message typed while the agent works to the same event, with the same prompt_id
        self.on()
        first, second = self.say("make the header"), self.say("there is no trackpad")
        self.assertIn("message 1", first)
        self.assertIn("message 2", second)
        self.assertEqual([x["n"] for x in self.rows()], [1, 2])

    def test_no_list_of_phrases_decides(self):
        self.on()
        for text in ("it sits too high", "there is no trackpad", "das ist viel zu hoch", "ボタンが高すぎます",
                     "thanks, lovely", "x " * 2000 + "too high", '<pasted_content id="a">\nsome log\n</pasted_content>'):
            line = self.say(text)
            self.assertIn("tickets/slips.md", line, text[:40])
            self.assertLess(len(line), 420)

    def test_what_the_person_did_not_type_is_not_asked_about(self):
        self.on()
        for text in (NOTICE, "<system-reminder>\nx\n</system-reminder>", "<teammate-message from=\"a\">hi</teammate-message>",
                     "/slips", "", "   "):
            self.assertEqual(self.say(text), "", text[:30])
        self.assertEqual(self.end(), "")

    def test_no_is_written_in_the_record_only(self):
        self.on()
        self.say("thanks")
        self.assertEqual(self.end("Done.\n\ncorrection 1: no"), "")
        self.assertEqual(self.answers(), [(1, "no")])
        with open(self.log, encoding="utf-8") as f:
            self.assertEqual(f.read(), "# Slips\n")

    def test_without_an_answer_it_is_sent_back_once(self):
        self.on()
        self.say("it sits too high")
        first = json.loads(self.end())
        self.assertEqual(first["decision"], "block")
        self.assertIn("correction 1: no", first["reason"])
        self.assertTrue(first["reason"].startswith("Before you end: "))
        self.assertEqual(self.end(again=True), "")
        self.assertEqual(self.end(), "")
        self.assertEqual(self.answers(), [(1, "unanswered")])

    def test_yes_needs_the_line_in_the_log(self):
        self.on()
        self.say("it sits too high")
        self.assertIn('"block"', self.end("correction 1: yes"))
        self.add()
        self.assertEqual(self.end("Written.\ncorrection 1: yes", again=True), "")
        self.assertEqual(self.answers(), [(1, "yes")])

    def test_a_line_in_the_log_is_no_answer_by_itself(self):
        self.on()
        self.say("it sits too high")
        self.add()
        self.assertIn('"block"', self.end("ok"))
        self.assertEqual(self.end("ok", again=True), "")
        self.assertEqual(self.answers(), [(1, "unanswered")])

    def test_each_yes_needs_a_new_line_of_its_own_with_words(self):
        self.on()
        for text in ("one", "two", "three"):
            self.say(text)
        self.add()
        back = json.loads(self.end("correction 1: yes\ncorrection 2: yes\ncorrection 3: yes"))["reason"]
        self.assertIn("message 2 (", back)
        self.assertIn("3 (", back)
        self.assertEqual(self.answers(), [(1, "yes")])
        self.assertEqual(self.end("correction 2: yes\ncorrection 3: yes", again=True), "")
        self.assertEqual(self.answers()[1:], [(2, "unanswered"), (3, "unanswered")])

    def test_what_is_no_new_line_backs_no_yes(self):
        self.on()
        self.add()
        for i, change in enumerate(("\n", "- 2026-01-07 |  | open\n", None, "rule")):
            session = "n%d" % i
            self.say("it sits too high", session)
            if change == "rule":
                self.put(os.path.join(self.p, "CLAUDE.md"), ".\n")
            elif change:
                self.add(change)
            else:                                      # a line already there, edited
                with open(self.log, encoding="utf-8") as f:
                    body = f.read()
                self.put(self.log, body.replace("too high", "far too high"))
            self.assertIn('"block"', self.end("correction 1: yes", session), change)

    def test_the_four_honest_answer_forms_count(self):
        self.on()
        for i, reply in enumerate(("Done. correction 1: no", "- **correction 1:** no", "correction 1: nein",
                                   "Correction #1: no")):
            self.say("thanks", "f%d" % i)
            self.assertEqual(self.end(reply, "f%d" % i), "", reply)
        self.say("thanks", "q")
        self.assertIn('"block"', self.end('I end with "correction 1: no" later.', "q"))

    def test_only_a_slash_command_is_left_out(self):
        self.on()
        for text in ("/clear", "/rulestop:slips", "/compact keep the header"):
            self.assertEqual(self.say(text), "", text)
        for text in ("/Users/me/site/index.html is still broken, I told you", "/tmp is full again",
                     "/var/www/a\\ b.html is wrong"):
            self.assertIn("message ", self.say(text), text)

    def test_the_record_stays_out_of_git_when_the_ignore_file_was_changed(self):
        self.on()
        self.put(os.path.join(self.p, ".rulestop", ".gitignore"), "!state/\n!state/**\n")
        self.say("hello")
        added = subprocess.run(["git", "add", "-A", "-n"], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(added.returncode, 0, added.stderr)
        self.assertNotIn("slips-", added.stdout)

    def test_two_messages_two_answers(self):
        self.on()
        self.say("make the header")
        self.say("it sits too high")
        self.add()
        back = json.loads(self.end("correction 2: yes"))["reason"]
        self.assertIn("correction 1: no", back)
        self.assertNotIn("correction 2", back)
        self.assertEqual(self.end("correction 1: no", again=True), "")
        self.assertEqual(sorted(self.answers()), [(1, "no"), (2, "yes")])

    def test_warn_notes_and_holds_nothing(self):
        self.on("warn")
        self.say("it sits too high")
        out = self.end()
        self.assertNotIn('"decision"', out)
        self.assertIn("rulestop warning", out)
        self.assertEqual(self.end(), "")

    def test_two_sessions_at_once(self):
        self.on()
        self.assertIn("message 1", self.say("a", "one"))
        self.assertIn("message 1", self.say("b", "two"))
        self.assertEqual(self.end("correction 1: no", "one"), "")
        self.assertIn('"block"', self.end(session="two"))
        many = [subprocess.Popen([sys.executable, "-B", os.path.join(ROOT, "packs", "slips", "checks.py"), "prompt"],
                                 cwd=self.p, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                for _ in range(8)]
        for i, p in enumerate(many):
            p.stdin.write(json.dumps({"session_id": "three", "prompt": "m%d" % i}))
            p.stdin.close()
        said = [p.stdout.read() for p in many]
        for p in many:
            p.wait(30)
            p.stdout.close()
        self.assertEqual(sorted(int(s.split("message ")[1].split(":")[0]) for s in said), list(range(1, 9)))

    def test_a_broken_record_or_state_never_holds_the_agent(self):
        self.on()
        os.makedirs(self.record)                       # a folder where the record goes: it cannot be written
        self.assertIn("message 1", self.say("hello"))
        self.assertEqual(self.end("correction 1: no"), "")
        state = os.path.join(self.p, ".rulestop", "state", "slips-s.json")
        for broken in ("{not json", '{"asked": 5, "n": "x"}', '{"asked": [1, {"n": "q"}]}', "[1]"):
            self.put(state, broken)
            self.assertNotIn('"decision"', self.end(), broken)
            self.say("hello again")

    def test_the_record_and_the_state_keep_no_words_of_a_message(self):
        self.on()
        key = "sk-" + "ant-QWERTYUIOPASDFGH1234"
        marks = ("Sommer2024x", "QWERTYUIOP", "ASDFGH1234", "PASTEDMARK", "パスワード", "Passwort", "DB_PASS", "zebra")
        texts = (key[:14] + "\n" + key[14:], "sk-\u200b" + key[3:], "the password is Sommer2024x ok",
                 "Das Passwort: Sommer2024x", "パスワードは Sommer2024x です。", "mot de passe : Sommer2024x",
                 "export DB_PASS=Sommer2024x", "QWERTYUIOP/ASDFGH1234+zebra", '<pasted_content id="a">\nPASTEDMARK',
                 "Sommer2024x")
        shown = [self.say(x) for x in texts]
        shown.append(self.end())
        state = os.path.join(self.p, ".rulestop", "state")
        for name in os.listdir(state):
            with open(os.path.join(state, name), encoding="utf-8", errors="replace") as f:
                shown.append(f.read())
        for body in shown:
            for mark in marks:
                self.assertNotIn(mark, body)
        for row in self.rows():
            self.assertEqual(set(row) - {"at", "session", "n", "length", "answer"}, set(), row)
        self.assertEqual(self.rows()[0]["length"], len(texts[0]))
        self.assertRegex(shown[0], r"message 1: typed at \d\d:\d\d")
        self.assertRegex(json.loads(shown[len(texts)])["reason"], r"message 1 \(\d\d:\d\d\), 2 ")

    def test_setup_asks_and_switches_nothing_on_by_itself(self):
        r = self.run_py("setup.py", "--pack", "slips")
        self.assertIn(QUESTION, r.stdout)
        self.assertNotIn("every_message\": true", self.settings())
        r = self.run_py("setup.py", "--every-message")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"every_message": true', self.settings())
        self.assertIn("no words of your messages", r.stdout)
        with open(os.path.join(ROOT, "packs", "slips", "README.md"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("no words of your messages", page)
        self.assertIn("delete `.rulestop/state/slips-messages.jsonl`", page)

    def test_setup_at_a_terminal_takes_no_for_no(self):
        for words, on in (("1\nyes\n\n", False), ("1\nyes\nno\n", False), ("1\nyes\nyes\n", True)):
            Base.setUp(self)                           # a project with no pack on yet
            r = typed_at_a_stand_in([SETUP], words, self.p, self.env)
            self.assertIn(QUESTION, r.stdout, r.stdout + r.stderr)
            self.assertEqual('"every_message": true' in self.settings(), on, words)

    def settings(self):
        with open(os.path.join(self.p, ".rulestop", "packs.json"), encoding="utf-8") as f:
            return f.read()


FIRST = "- 2026-01-05 | the old price was printed | kind: price | no check: only the owner knows | closed\n"
SECOND = "- 2026-02-02 | a price was made up | kind: Price | no check: only the owner knows | closed\n"
OPEN = "- 2026-02-02 | a price was made up | kind: price | no check yet | open\n"


class Kinds(test_slips.Slips):
    def test_the_second_of_a_kind_needs_a_test(self):
        self.put(self.log, FIRST + OPEN)
        decision, said = self.edit(OPEN, SECOND)
        self.assertEqual(decision, "deny", said)
        self.assertIn("2026-01-05", said)
        self.assertIn("price", said)
        self.put(os.path.join(self.p, "tests", "test_push.py"), "x")
        self.assertIsNone(self.edit(OPEN, OPEN.replace("no check yet | open", "test: tests/test_push.py | closed"))[0])

    def test_the_page_says_what_gets_past_and_both_are_so(self):
        self.put(self.log, FIRST + OPEN.replace("kind: price", "kind: cost"))
        self.assertIsNone(self.edit(OPEN.replace("kind: price", "kind: cost"), SECOND.replace("Price", "cost"))[0])
        self.put(self.log, FIRST + OPEN)
        self.put(os.path.join(self.p, "tests", "test_empty.py"), "")
        self.assertIsNone(self.edit(OPEN, OPEN.replace("no check yet | open", "test: tests/test_empty.py | closed"))[0])
        with open(os.path.join(ROOT, "packs", "slips", "README.md"), encoding="utf-8") as f:
            self.assertIn("- A repeated mistake written down under another word is not seen as a repeat, and an empty "
                          "file counts as the test.\n", f.read())

    def test_the_first_may_close_with_a_reason_also_beside_an_open_second(self):
        first_open = FIRST.replace("no check: only the owner knows | closed", "no check yet | open")
        self.put(self.log, first_open + OPEN)
        self.assertIsNone(self.edit(first_open, FIRST)[0])

    def test_taking_the_kind_out_does_not_help(self):
        self.put(self.log, FIRST + OPEN)
        self.assertEqual(self.edit(OPEN, SECOND.replace(" | kind: Price", ""))[0], "deny")

    def test_another_kind_or_none_closes_with_a_reason(self):
        self.put(self.log, FIRST + OPEN.replace("kind: price", "kind: layout"))
        self.assertIsNone(self.edit(OPEN.replace("kind: price", "kind: layout"), SECOND.replace("Price", "layout"))[0])


    def refused(self, first, second, closing=None):
        self.put(self.log, first + second)
        decision, said = self.edit(second, closing or second.replace("no check yet | open", "no check: no way at all | closed"))
        self.assertEqual(decision, "deny", (first, second, closing, said))

    def test_the_whole_kind_marks_wide_colon_and_several(self):
        for kind in ("kind: other | kind: price", "kind: other, price", "kind\uff1aprice", "(kind: price)",
                     "**kind:** price", "kind: `price`", "kind: price)", "Kind : PRICE."):
            self.refused(FIRST, OPEN.replace("kind: price", kind))
        self.refused(FIRST.replace("a price was", "a").replace("| kind: price |", "|").replace("the old price was printed",
                     "kind: price"), OPEN)
        wrong = OPEN.replace("kind: price", "kind: wrong date")
        self.put(self.log, FIRST.replace("kind: price", "kind: wrong price") + wrong)
        self.assertIsNone(self.edit(wrong, wrong.replace("no check yet | open", "no check: no way at all | closed"))[0])

    def test_no_edit_takes_a_kind_off_an_open_slip(self):
        for after in (OPEN.replace(" | kind: price", ""), OPEN.replace("kind: price", "kind: layout"),
                      OPEN.replace(" | kind: price", "").replace("a price was made up", "something else")):
            self.refused(FIRST, OPEN, after)
        self.put(self.log, FIRST + OPEN)
        self.assertEqual(self.edit(OPEN, OPEN.replace("made up", "invented"))[0], "deny")   # a kind buys no rewording

    def test_the_log_and_text_files_are_no_test(self):
        for name in ("tickets/slips.md", "README.md", "notes.TXT"):
            if name != "tickets/slips.md":
                self.put(os.path.join(self.p, name), "x")
            self.refused(FIRST, OPEN, OPEN.replace("no check yet | open", "test: %s | closed" % name))


for name in [n for n in vars(test_slips.Slips) if n.startswith("test_")]:
    setattr(Kinds, name, None)                     # run once, where they are written

if __name__ == "__main__":
    unittest.main()
# rulestop: whole
