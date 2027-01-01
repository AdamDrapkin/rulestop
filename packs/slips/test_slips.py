"""The Slips pack. The log and the tests it names are made up here."""
import json, os, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import BASH, Base, ROOT

OPEN = "- 2026-01-05 | the wrong branch was pushed | no check yet | open\n"
BARE = "- 2026-01-05 | the wrong branch was pushed | fixed now | closed\n"
TESTED = "- 2026-01-05 | the wrong branch was pushed | test: tests/test_push.py::wrong_branch | closed\n"
REASON = "- 2026-01-05 | the wrong branch was pushed | no check: only a person can see it | closed\n"


class Slips(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "slips", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for d in ("tickets", "tests"):
            os.makedirs(os.path.join(self.p, d), exist_ok=True)
        self.log = os.path.join(self.p, "tickets", "slips.md")
        self.put(self.log, "# Slips\n\n" + OPEN)

    def act(self, tool, ti, session="s"):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p,
                                                      "tool_name": tool, "tool_input": ti}))
        if r.returncode == 2:                      # the test base reads a refusal back as a status
            return "deny", r.stderr
        self.assertEqual(r.returncode, 0, r.stderr)
        return None, json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def edit(self, old, new):
        return self.act("Edit", {"file_path": self.log, "old_string": old, "new_string": new})

    def end(self):
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": "s", "cwd": self.p,
                                                            "transcript_path": "", "last_assistant_message": "Here."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_closed_with_neither_is_refused(self):
        decision, said = self.edit(OPEN, BARE)
        self.assertEqual(decision, "deny", said)
        for words in ("slips/closed-bare", "test:", "no check:"):
            self.assertIn(words, said)
        self.assertEqual(self.act("Write", {"file_path": self.log, "content": BARE})[0], "deny")
        self.assertEqual(self.act("MultiEdit", {"file_path": self.log, "edits": [{"old_string": OPEN, "new_string": BARE}]})[0], "deny")

    def test_a_test_that_is_not_there_is_refused(self):
        self.assertEqual(self.edit(OPEN, TESTED)[0], "deny")
        self.put(os.path.join(self.p, "tests", "test_push.py"), "x")
        self.assertIsNone(self.edit(OPEN, TESTED)[0])

    def test_a_reason_closes(self):
        self.assertIsNone(self.edit(OPEN, REASON)[0])

    def test_an_open_slip_is_not_taken_out(self):
        decision, said = self.edit(OPEN, "")
        self.assertEqual(decision, "deny", said)
        self.assertIn("slips/dropped", said)

    def test_an_open_slip_is_not_swapped_for_another(self):
        other = "- 2026-01-09 | a price was made up | no check yet | open\n"
        closed = "- 2026-01-05 | a price was made up | no check: only a person can see it | closed\n"
        for new in (other, closed, OPEN.replace("the wrong branch was pushed", "a price was made up")):
            decision, said = self.edit(OPEN, new)
            self.assertEqual(decision, "deny", new + said)
            self.assertEqual(self.act("Write", {"file_path": self.log, "content": new})[0], "deny", new)

    def test_a_line_that_was_closed_before_does_not_stand_for_the_open_one(self):
        self.put(self.log, OPEN + REASON)
        self.assertEqual(self.edit(OPEN, "")[0], "deny")

    def test_an_open_slip_may_be_added_to_closed_and_moved(self):
        longer = OPEN.replace("was pushed", "was pushed to the shared copy")
        self.assertIsNone(self.edit(OPEN, longer)[0])
        self.assertIsNone(self.edit(OPEN, "## Now\n\n" + OPEN)[0])
        self.assertIsNone(self.edit(OPEN, REASON.replace("| closed", "| closed 2026-01-07"))[0])

    def test_a_mistake_that_comes_back_is_reopened(self):
        with open(os.path.join(ROOT, "skills", "slips", "SKILL.md"), encoding="utf-8") as f:
            self.assertIn("set it back to open", f.read())

    def test_open_slips_are_named_once_a_session(self):
        said = self.act("Bash", {"command": "ls"}, "n")[1]
        self.assertIn("the wrong branch was pushed", said)
        self.assertEqual(self.act("Bash", {"command": "ls"}, "n")[1], "")

    def test_the_start_of_a_session_can_be_given_them(self):
        r = self.run_py(os.path.join(ROOT, "packs", "slips", "checks.py"), "start",
                        stdin=json.dumps({"hook_event_name": "SessionStart", "source": "startup", "cwd": self.p}))
        self.assertIn("the wrong branch was pushed", json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_a_bare_close_by_the_shell_is_named_at_the_end(self):
        self.act("Bash", {"command": "ls"})
        self.put(self.log, BARE)
        self.assertIn("slips/closed-bare", self.end())

    def test_ten_everyday_actions_pass(self):
        self.put(self.log, "# Slips\n\n" + OPEN + BARE.replace("05", "01"))     # an old bare line stays as it is
        self.act("Bash", {"command": "ls"})
        other = os.path.join(self.p, "notes.md")
        self.put(other, BARE)
        tries = [("Read", {"file_path": self.log}), ("Bash", {"command": "cat tickets/slips.md"}),
                 ("Bash", {"command": "git status"}), ("Write", {"file_path": other, "content": BARE}),
                 ("Edit", {"file_path": other, "old_string": "closed", "new_string": "done"}),
                 ("Edit", {"file_path": self.log, "old_string": "# Slips", "new_string": "# Our slips"}),
                 ("Edit", {"file_path": self.log, "old_string": "was pushed", "new_string": "was pushed to the shared copy"}),
                 ("Edit", {"file_path": self.log, "old_string": OPEN, "new_string": OPEN + OPEN.replace("05", "09")}),
                 ("Edit", {"file_path": self.log, "old_string": BARE.replace("05", "01"), "new_string": ""}),
                 ("Write", {"file_path": self.log, "content": "# Slips\n\n" + OPEN + BARE.replace("05", "01")})]
        wrong = [(t, i) for t, i in tries if self.act(t, i) != (None, "")]
        self.assertEqual(wrong, [])


class Repeated(Base):
    def test_the_same_words_twice_are_one_group(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import lookback
        for said in ("you forgot it again", "это неправильно"):
            twice = [("2026-01-0%d" % i, said, lookback.about(said, ["you forgot"])) for i in (1, 2)]
            self.assertEqual([len(g) for g in lookback.group(twice)], [2], said)
        other = [("2026-01-01", t, set()) for t in ("wrong again", "you did it again")]
        self.assertEqual(len(lookback.group(other)), 2)


class NoLog(Base):
    def test_without_the_file_nothing_is_said(self):
        self.run_py("setup.py", "--pack", "slips")
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p,
                                                      "tool_name": "Bash", "tool_input": {"command": "ls"}}))
        self.assertEqual(r.stdout.strip(), "")


class Correction(Base):
    """A correction is not lost: the person's words, the line to the agent, one send-back."""

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "slips", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        os.makedirs(os.path.join(self.p, "tickets"), exist_ok=True)
        self.log = os.path.join(self.p, "tickets", "slips.md")
        self.put(self.log, "# Slips\n")

    def switch(self, **values):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d["slips"].update(dict({"correction": True}, **values))
        self.put(path, json.dumps(d, indent=2))

    def say(self, text):
        """What the agent is told when the person sends this, through the line in hooks.json."""
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = json.load(f)["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT)
        r = subprocess.run([BASH, "-c", line], cwd=self.p, env=env, capture_output=True, text=True, encoding="utf-8",
                           input=json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "s", "cwd": self.p,
                                             "prompt": text}), timeout=30)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def end(self, again=False, event="Stop"):
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": event, "session_id": "s", "cwd": self.p, "stop_hook_active": again,
             "last_assistant_message": "Here."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_silent_when_the_person_switches_it_off(self):
        self.switch(correction=False)
        self.assertEqual(self.say("I told you, no blue."), "")
        self.assertEqual(self.end(), "")

    def test_a_repeat_is_told_to_reopen_its_line(self):
        self.switch()
        self.assertIn("back to open", self.say("I told you, no blue."))
        self.assertIn("back to open", self.end())

    def test_the_line_and_one_send_back(self):
        self.switch()
        self.assertIn("tickets/slips.md", self.say("I told you, no blue."))
        self.assertEqual(self.end(event="SubagentStop"), "")
        first = json.loads(self.end())
        self.assertEqual(first["decision"], "block")
        self.assertIn("slips/correction", first["reason"])
        self.assertTrue(first["reason"].startswith("Before you end: "), first["reason"])
        self.assertEqual(self.end(again=True), "")
        self.assertEqual(self.end(), "")

    def test_a_line_in_the_log_or_a_rule_is_enough(self):
        self.switch()
        for path in (self.log, os.path.join(self.p, "RULES.md"), os.path.join(self.p, "CLAUDE.md")):
            self.say("That is wrong.")
            with open(path, "a", encoding="utf-8") as f:
                f.write("- 2026-01-06 | blue again | no check yet | open\n")
            self.assertEqual(self.end(), "", path)

    def test_warn_only_notes(self):
        r = self.run_py("setup.py", "--pack", "slips", "--mode", "warn")
        self.assertEqual(r.returncode, 0)
        self.switch()
        self.say("Not what I asked.")
        self.assertNotIn('"decision"', self.end())

    def test_corrections_are_heard(self):
        self.switch()
        for text in ("I told you not to", "That's wrong, the price is 4", "that’s wrong", "This is not what I asked",
                     "You forgot the footer again", "You did it again.", "wrong again", "I already told you twice"):
            self.assertTrue(self.say(text), text)

    def test_ordinary_messages_pass(self):
        self.switch()
        for text in (
                "run the tests again", "try again please", "Again, thanks!", "can you check that again?",
                "add a page for the wrong-password case", "is that wrong?", "tell me if you forgot anything",
                "check whether you missed a file", "what did I ask for?", "fix the bug in cart.py",
                'the error says "that is wrong" when I click', "the label should read 'not what I asked'",
                "`i told you` is the name of the variable", "```\nThat is wrong\n```\nplease explain this output",
                "> that is wrong\nwhat did they mean by it?", "open docs/you-forgot.md", "read notes/wrong again.txt",
                "<pasted_content id=\"a\">\nI told you so\n</pasted_content>\nsummarise it", "/slips",
                "<task-notification>you forgot</task-notification>", "rename it to the new name",
                "she told you the meeting moved", "when you forgot a password, what happens?",
                "write the email: \u201cwe are sorry, that is wrong\u201d", "x " * 2000 + "that is wrong"):
            self.assertEqual(self.say(text), "", text[:60])
        self.assertEqual(self.end(), "")

    def test_a_pasted_block_whose_closing_tag_carries_its_id(self):
        self.switch()
        block = '<pasted_content id="a1">\nI told you, that is wrong\n</pasted_content id="a1">'
        self.assertEqual(self.say(block + "\nsummarise it"), "")
        self.assertEqual(self.end(), "")
        self.assertTrue(self.say(block + "\nThat is wrong, I asked for the total."))

    def test_no_i_said(self):
        self.switch()
        for text in ("I said Friday would do", "no, that is fine, I said so", "No problem. I said I would look.",
                     'the button reads "No, I said cancel"', "did they know I said no?"):
            self.assertEqual(self.say(text), "", text)
        self.assertTrue(self.say("No, I said closed on 1 and 2 January, both days. Fix it."))

    def test_the_persons_own_words(self):
        self.switch(correction_words=["das ist falsch"])
        self.assertTrue(self.say("Nein, das ist falsch."))
        self.assertEqual(self.say("that is wrong"), "")
# rulestop: whole
