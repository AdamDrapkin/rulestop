"""The second reader: a message goes only when another helper noted that it read exactly this one. Nothing is sent: the
calls are only handed to the check. Addresses are examples."""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT, Base

SEND = "mcp__mail__send_message"
END = "\nReply STOP to opt out."
PASSED = os.path.join(ROOT, "packs", "outreach", "passed.py")


class SecondReader(Base):
    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        self.set(second_reader=True)

    def set(self, **values):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["outreach"].update(values)
        self.put(path, json.dumps(d))

    def act(self, tool, ti, who=None, session="s1", door=None):
        event = {"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p, "tool_name": tool, "tool_input": ti}
        if who:
            event.update(agent_id=who, agent_type="general-purpose")
        was = self.env
        self.env = dict(was, RULESTOP_DOOR=door) if door else was
        try:
            return self.run_py("guard.py", stdin=json.dumps(event))
        finally:
            self.env = was

    def send(self, who=None, to="a@example.com", body="Hello." + END, tool=SEND, session="s1", door=None, **more):
        return self.act(tool, dict({"to": to, "body": body}, **more), who, session, door)

    def mark(self, r):
        self.assertRefused(r, "outreach/second-reader")
        return re.search(r'passed\.py[\'"]? --show (\w+)', r.stderr).group(1)

    def line(self, *words):
        return 'python3 "%s" %s' % (PASSED, " ".join(words))

    def run_it(self, *words):
        return subprocess.run([sys.executable, PASSED] + list(words), cwd=self.p, env=self.env, capture_output=True, text=True)

    def reads(self, mark, who="reader", session="s1"):
        """The helper has it shown, and passes it: each is asked for, then run."""
        for words in (("--show", mark), (mark,)):
            self.assertAllowed(self.act("Bash", {"command": self.line(*words)}, who, session))
            r = self.run_it(*words)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_off_at_the_start(self):
        self.set(second_reader=False)
        self.assertAllowed(self.send())

    def test_a_note_by_another_helper_lets_exactly_that_message_go(self):
        mark = self.mark(self.send())
        shown = self.reads(mark)
        self.assertIn("a@example.com", shown)
        self.assertIn("Hello.", shown)
        for changed in (dict(body="Hello!" + END), dict(body="hello." + END), dict(to="b@example.com"),
                        dict(to=["a@example.com", "b@example.com"]), dict(cc="b@example.com"), dict(subject="Hi"),
                        dict(user_id="U7"), dict(attachments=["other.pdf"])):
            with self.subTest(changed):
                self.assertRefused(self.send(**changed), "second-reader")
        self.assertAllowed(self.send())

    def test_the_whole_call_is_shown_to_the_one_who_reads_it(self):
        shown = self.reads(self.mark(self.send(cc="boss@example.com", attachments=["menu.pdf"])))
        for part in ("boss@example.com", "menu.pdf"):
            self.assertIn(part, shown)

    def test_the_main_agent_of_another_session_counts_as_another(self):
        self.reads(self.mark(self.send()), who=None, session="s2")
        self.assertAllowed(self.send())

    def test_it_stands_in_for_the_second_pass_when_both_are_on(self):
        self.set(second_pass=True)
        r = self.send()
        self.assertNotIn("second-pass", r.stderr)
        self.reads(self.mark(r))
        self.assertAllowed(self.send())

    def test_the_main_agent_can_read_what_a_helper_sends(self):
        mark = self.mark(self.send("writer"))
        self.reads(mark, who=None)
        self.assertAllowed(self.send("writer"))

    def test_the_sender_cannot_be_its_own_reader(self):
        for who in (None, "writer"):
            mark = self.mark(self.send(who, body="From %s.%s" % (who, END)))
            self.assertAllowed(self.act("Bash", {"command": self.line("--show", mark)}, who))
            self.run_it("--show", mark)
            self.assertRefused(self.act("Bash", {"command": self.line(mark)}, who), "second-reader")
            self.run_it(mark)                             # and when it runs all the same, that is no reader's note
            self.assertRefused(self.send(who, body="From %s.%s" % (who, END)), "second-reader")

    def test_the_reader_who_then_sends_it_itself_is_refused(self):
        self.reads(self.mark(self.send()), "reader")
        r = self.send("reader")
        self.assertRefused(r, "the only note for it is by the helper that sends it")
        self.assertAllowed(self.send())

    def test_it_has_to_be_shown_before_it_is_passed(self):
        mark = self.mark(self.send())
        self.assertRefused(self.act("Bash", {"command": self.line(mark)}, "reader"), "has not had the message shown")
        both = self.line("--show", mark) + " && " + self.line(mark)
        self.assertRefused(self.act("Bash", {"command": both}, "reader"), "has not had the message shown")
        self.assertRefused(self.act("Bash", {"command": self.line(mark)}, "reader"), "has not had the message shown")
        self.assertRefused(self.send(), "second-reader")

    def test_a_note_nobody_was_seen_writing_does_not_count(self):
        mark = self.mark(self.send())
        self.run_it("--show", mark)
        self.assertEqual(self.run_it(mark).returncode, 0)            # the command itself, run directly
        self.assertRefused(self.send(), "second-reader")

    def test_the_agent_may_not_write_the_notes_itself(self):
        path = os.path.join(self.p, ".rulestop", "state", "outreach-readers.json")
        self.assertRefused(self.act("Write", {"file_path": path, "content": "{}"}))
        self.assertRefused(self.act("Bash", {"command": "echo '{}' > .rulestop/state/outreach-readers.json"}, "reader"))

    def test_asking_for_the_note_is_not_the_note(self):
        mark = self.mark(self.send())
        self.assertAllowed(self.act("Bash", {"command": self.line("--show", mark)}, "reader"))
        self.run_it("--show", mark)
        self.assertAllowed(self.act("Bash", {"command": self.line(mark)}, "reader"))        # allowed, never run
        self.assertRefused(self.send(), "second-reader")

    def test_where_the_tool_does_not_say_who_acts_the_check_says_so(self):
        for door in ("alone", "grok", "copilot"):
            with self.subTest(door):
                self.assertRefused(self.send(door=door), "does not say which helper acts")
        self.assertRefused(self.send(session=""), "does not say which helper acts")

    def test_the_real_way_in_of_another_tool_says_so_too(self):
        event = {"session_id": "s1", "cwd": self.p, "hook_event_name": "PreToolUse", "tool_name": SEND,
                 "tool_input": {"to": "a@example.com", "body": "Hello." + END}}
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "adapt.py"), "codex", "pre", "--project", self.p],
                           input=json.dumps(event), cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertIn("does not say which helper acts", r.stdout)

    def test_a_message_with_another_fault_is_not_put_to_a_reader(self):
        r = self.send(body="Hi {{name}}" + END)
        self.assertRefused(r, "outreach/placeholder")
        self.assertNotIn("second-reader", r.stderr)

    def test_no_words_in_the_call(self):
        self.assertRefused(self.act("mcp__mail__send_draft", {"draft_id": "7"}), "second-reader")

    def test_on_warn_it_is_a_note(self):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "warn")
        r = self.send()
        self.assertAllowed(r)
        self.assertIn("outreach/second-reader", r.stdout)

    def mail(self, cmd, who=None):
        return self.act("Bash", {"command": cmd}, who)

    def test_a_mail_from_the_shell(self):
        self.put("note.txt", "Our note. Reply STOP to opt out.\n")
        for cmd in ("echo 'A price of $x. Reply STOP to opt out.' | mail -s Hi a@example.com", "mail -s Hi b@example.com < note.txt",
                    "cat note.txt | mail -s Hi c@example.com", "mail -s Hi d@example.com <<EOF\nHi. Reply STOP to opt out.\nEOF",
                    "swaks --to e@example.com --server mail.example.com --body 'Hi. Reply STOP to opt out.'"):
            with self.subTest(cmd):
                mark = self.mark(self.mail(cmd))
                self.reads(mark)
                self.assertRefused(self.mail(cmd.replace("example.com", "example.org")), "second-reader")
                self.assertAllowed(self.mail(cmd))

    def test_a_changed_file_makes_the_note_void(self):
        cmd = "mail -s Hi a@example.com < note.txt"
        self.put("note.txt", "Our note. Reply STOP to opt out.\n")
        self.reads(self.mark(self.mail(cmd)))
        self.put("note.txt", "Our nota. Reply STOP to opt out.\n")
        self.assertRefused(self.mail(cmd), "second-reader")

    def test_words_the_command_does_not_show_are_not_passed(self):
        self.put("note.txt", "Our note.\n")
        self.put("send.sh", "echo 'x' | mail -s 'Reply STOP' a@example.com\n")
        for cmd in ('echo "$B" | mail -s "Reply STOP" a@example.com', "python3 gen.py | mail -s 'Reply STOP' a@example.com",
                    "mail -s 'Reply STOP' a@example.com < gone.txt", "(cat note.txt; cat gone.txt) | mail -s 'Reply STOP' a@example.com",
                    "echo it\\'s $B isn\\'t | mail -s 'Reply STOP' a@example.com", "echo \"it's $B isn't\" | mail -s 'Reply STOP' a@example.com",
                    "mail -s 'Reply STOP' a@example.com <<EOF\nit's $B isn't\nEOF", "bash send.sh",
                    "swaks --to a@example.com --header 'Subject: x' --body note.txt --h 'reply stop'",
                    "echo \"$(date)\" | mail -s 'Reply STOP' a@example.com"):
            with self.subTest(cmd):
                r = self.mail(cmd)
                self.assertRefused(r, "outreach/")
                self.assertNotIn("--show", r.stderr)

    # ordinary actions with the second reader on: none may be stopped
    ORDINARY = [("Bash", {"command": c}) for c in (
        "ls", "git status", "git log --author=a@example.com", "grep -rn passed.py .", "cat notes.txt", "which mail", "man sendmail",
        "echo a@example.com", "curl https://example.com", "python3 -V", "python3 passed.py 0123456789abcdef", "mail -H",
        "git config user.email a@example.com", "echo 'Backup done' | mail -s Done me@example.com", "ssh u@host.example.com ls")] + [
        ("mcp__mail__" + t, {"to": "a@example.com", "body": "Hi", "query": "x"}) for t in (
            "create_draft", "update_draft", "get_message", "list_messages", "search", "get_thread", "list_drafts", "label_message")] + [
        ("mcp__mail__send_message", {"to": "me@example.com", "body": "A note to myself"}),
        ("Read", {"file_path": "notes.txt"}), ("Write", {"file_path": "mail.md", "content": "The plan."}),
        ("mcp__crm__get_contact", {"email": "a@example.com"})]

    def test_ordinary_actions_pass(self):
        self.set(own_addresses=["me@example.com"])
        stopped = [(t, ti) for t, ti in self.ORDINARY for who in (None, "h1") if self.act(t, ti, who).returncode]
        self.assertGreaterEqual(len(self.ORDINARY), 20)
        self.assertEqual(stopped, [])
        self.assertAllowed(self.act("Bash", {"command": "ls"}, door="alone"))
# rulestop: whole
