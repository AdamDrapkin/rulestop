"""The Outreach pack. Nothing is sent: the send calls are only handed to the check. Addresses are examples."""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT, Base

SEND = "mcp__mail__send_message"
END = "\nReply STOP to opt out."


class Outreach(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "outreach")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def send(self, to="a@example.com", body="Hello, a short note." + END, tool=SEND, **more):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool,
                                                      "tool_input": dict({"to": to, "body": body}, **more)}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def named(self, check, *messages):
        for m in messages:
            self.assertIn("outreach/" + check, m)

    def test_others_pass(self):
        for to in ("a@example.com", "nono@example.com", "x@notblocked.example", ["b@example.com", "c@example.com"], "+15550100001"):
            self.assertEqual(self.send(to, "Note for %s.%s" % (to, END)), "", to)

    def test_no_opt_out(self):
        self.named("opt-out", *[self.send("p%d@example.com" % k, body) for k, body in enumerate(
            ["Hello.", "Can we talk this week?", "Our offer is below.", "Stop by any time.", "We help shops like yours."])])

    def test_opt_out_or_reply_passes(self):
        for k, body in enumerate(["Unsubscribe here.", "Reply STOP to opt out.", "Tell me to stop. I will not write again.",
                                  "If you would rather not hear from me, just say so.", "You can opt-out at any time."]):
            self.assertEqual(self.send("q%d@example.com" % k, body), "", body)
        self.assertEqual(self.send("r@example.com", "Thanks, see you then.", tool="mcp__mail__reply"), "")

    def test_a_channel_needs_no_opt_out(self):
        self.assertEqual(self.send("#team", "Build is green.", tool="mcp__chat__send_message"), "")

    def test_placeholders(self):
        self.named("placeholder", *[self.send("s%d@example.com" % k, body + END) for k, body in enumerate(
            ["Hi {{first_name}},", "Hi [First Name],", "I saw [company] is hiring.", "Hi {name},", "About [insert detail here].", "Dear <first_name>,"])])

    def test_brackets_that_are_fine(self):
        for k, body in enumerate(["See note [1].", "[x] done", "The set {a, b} is fine.", "Use <b>bold</b>.", "[Meeting] moved to 3."]):
            self.assertEqual(self.send("t%d@example.com" % k, body + END), "", body)

    def test_the_same_message_twice(self):
        for k in range(5):
            to, body = "u%d@example.com" % k, "Number %d.%s" % (k, END)
            self.assertEqual(self.send(to, body), "")
            self.named("twice", self.send(to, body))
        self.assertEqual(self.send("u0@example.com", "A different note." + END), "")
        self.assertEqual(self.send("v@example.com", "Number 0." + END), "")

    def test_over_the_days_limit(self):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["outreach"]["per_day"] = 5
        self.put(path, json.dumps(d))
        for k in range(5):
            self.assertEqual(self.send("w%d@example.com" % k, "Note %d.%s" % (k, END)), "")
        for k in range(5, 10):
            self.named("day-limit", self.send("w%d@example.com" % k, "Note %d.%s" % (k, END)))

    def test_drafts_and_reads_are_not_sends(self):
        for tool in ("mcp__mail__create_draft", "mcp__mail__update_draft", "mcp__mail__get_message", "mcp__mail__list_messages",
                     "mcp__mail__search"):
            self.assertEqual(self.send("no@example.com", "Hi {{name}}", tool=tool), "", tool)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "outreach-log.tsv")))

    def test_stop_mode_does_not_log_what_it_stopped(self):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        self.assertRefused(self.hook(SEND, {"to": "no@example.com", "body": "x"}), "outreach/opt-out")
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "outreach-log.tsv")))

    def sent_log(self):
        path = os.path.join(self.p, ".rulestop", "outreach-log.tsv")
        return self.get(path) if os.path.exists(path) else ""

    def test_the_log_holds_who_and_when_and_never_the_words(self):
        self.send("Sam <a@example.com>", "Plum tree is back on Friday." + END)
        self.assertRegex(self.sent_log(), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\ta@example\.com\t[0-9a-f]{16}\n$")
        self.assertNotIn("outreach-log.tsv", self.sh("git add -A -n").stdout)
        log = os.path.join(self.p, ".rulestop", "outreach-log.tsv")
        self.assertRefused(self.hook("Write", {"file_path": log, "content": ""}))
        self.assertRefused(self.bash("rm .rulestop/outreach-log.tsv"))

    def test_a_message_another_check_stopped_is_not_logged_as_sent(self):
        self.run_py("setup.py")
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        ti = {"to": "a@example.com", "body": "The report is attached, please read it." + END}
        self.assertRefused(self.hook(SEND, ti), "carries no attachment")
        self.assertEqual(self.sent_log(), "")
        r = self.hook(SEND, dict(ti, attachments=["report.pdf"]))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.sent_log().count("a@example.com"), 1)

    def test_a_send_another_plugin_changed_is_logged_too(self):
        event = {"session_id": "s1", "cwd": self.p, "tool_name": SEND, "tool_use_id": "c1"}
        for name, to in (("PreToolUse", "a@example.com"), ("PostToolUse", "b@example.com")):
            self.run_py("guard.py", stdin=json.dumps(dict(event, hook_event_name=name,
                                                          tool_input={"to": to, "body": "Hello." + END})))
        self.assertIn("\ta@example.com\t", self.sent_log())
        self.assertIn("\tb@example.com\t", self.sent_log())

    def test_the_same_mail_twice_in_one_command_is_seen(self):
        one = "echo 'Hello. Reply STOP to opt out.' | mail -s Note a@example.com"
        self.assertIn("outreach/twice", self.bash(one + " && " + one).stdout)

    # A plain letter to a supplier the person already deals with was asked for a way to opt out.
    LETTER = "Hello, please send 40 boxes of hinges by Friday, as usual."

    def known(self):
        self.put(".rulestop/known-contacts.txt", "# people I already deal with\norders@supplier.example\n@mill.example\n")

    def test_a_known_contact_needs_no_opt_out(self):
        self.known()
        for k, to in enumerate(("orders@supplier.example", "Sam <ORDERS@supplier.example>", "ann@mill.example",
                                ["orders@supplier.example", "bo@mill.example"])):
            self.assertEqual(self.send(to, "%s %d" % (self.LETTER, k)), "", to)

    def test_one_stranger_and_the_opt_out_check_holds(self):
        self.known()
        self.named("opt-out", self.send(["orders@supplier.example", "new@example.com"], self.LETTER),
                   self.send("orders@supplier.example", self.LETTER + " 2", cc="new@example.com"),
                   self.send("orders@supplier.example", self.LETTER + " 3", recipient_list=["new@example.com"]),
                   self.send("new@mill.example.com", self.LETTER))

    def test_the_note_says_to_ask_whether_this_is_a_known_contact(self):
        got = self.send("orders@supplier.example", self.LETTER)
        self.assertIn("Ask the person", got)
        self.assertIn("known-contacts.txt", got)

    def test_the_agent_may_not_write_the_known_contacts(self):
        path = os.path.join(self.p, ".rulestop", "known-contacts.txt")
        self.assertRefused(self.hook("Write", {"file_path": path, "content": "x@example.com\n"}))
        self.assertRefused(self.bash("echo x@example.com >> .rulestop/known-contacts.txt"))

    def test_git_ignores_the_known_contacts(self):
        self.known()
        self.assertNotIn("known-contacts.txt", self.sh("git add -A -n").stdout)

    def test_a_script_that_changes_or_makes_the_list_is_said(self):
        def around(use, does):
            event = {"session_id": "s1", "cwd": self.p, "tool_name": "Bash", "tool_use_id": use,
                     "tool_input": {"command": "python3 tool.py"}}
            self.run_py("guard.py", stdin=json.dumps(dict(event, hook_event_name="PreToolUse")))
            self.sh(does)
            return self.run_py("guard.py", stdin=json.dumps(dict(event, hook_event_name="PostToolUse"))).stdout

        self.assertIn("known-contacts.txt", around("m1", "echo x@example.com > .rulestop/known-contacts.txt"))
        self.assertIn("known-contacts.txt", around("m2", "echo y@example.com >> .rulestop/known-contacts.txt"))


class SecondPass(Outreach):
    """With "second_pass" on, a message goes only after a pass on exactly that recipient and those words."""

    def on(self):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["outreach"]["second_pass"] = True
        self.put(path, json.dumps(d))

    def try_send(self, to="a@example.com", body="Hello." + END, tool=SEND):
        return self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool,
                                                         "tool_input": {"to": to, "body": body}}))

    def passed(self, mark):
        script = os.path.join(ROOT, "packs", "outreach", "passed.py")
        r = subprocess.run([sys.executable, script, mark], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def mark(self, r):
        self.assertRefused(r, "outreach/second-pass")
        return re.search(r'passed\.py[\'"]? (\w+)', r.stderr).group(1)

    def test_off_at_the_start(self):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        self.assertAllowed(self.try_send())

    def test_a_pass_is_for_exactly_that_text(self):
        self.on()
        mark = self.mark(self.try_send())
        shown = self.passed(mark)
        self.assertIn("a@example.com", shown)
        self.assertIn("Hello.", shown)
        self.assertRefused(self.try_send(body="Hello!" + END), "second-pass")
        self.assertRefused(self.try_send(to="b@example.com"), "second-pass")
        self.assertAllowed(self.try_send())

    def test_the_command_is_allowed_and_an_unknown_mark_is_refused_by_it(self):
        self.on()
        mark = self.mark(self.try_send())
        script = os.path.join(ROOT, "packs", "outreach", "passed.py")
        self.assertAllowed(self.bash('python3 "%s" %s' % (script, mark)))
        r = subprocess.run([sys.executable, script, "0000"], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)

    def test_no_words_in_the_call_is_refused(self):
        self.on()
        self.assertRefused(self.run_py("guard.py", stdin=json.dumps(
            {"session_id": "s", "cwd": self.p, "tool_name": "mcp__mail__send_draft", "tool_input": {"draft_id": "7"}})),
            "second-pass")

    def test_reads_and_drafts_pass(self):
        self.on()
        for tool in ("mcp__mail__create_draft", "mcp__mail__update_draft", "mcp__mail__get_message", "mcp__mail__list_messages",
                     "mcp__mail__search", "mcp__mail__get_thread", "mcp__mail__list_drafts", "mcp__mail__label_message",
                     "mcp__crm__get_contact", "mcp__crm__search"):
            self.assertEqual(self.send("a@example.com", "Hi", tool=tool), "", tool)
        for cmd in ("ls", "git status", "cat notes.txt", "grep -rn mail .", "which sendmail", "man mail", "echo mail",
                    "git log --oneline", "curl https://example.com", "python3 -V"):
            self.assertAllowed(self.bash(cmd))


class UnknownShapes(Outreach):
    """A name, a flag or a way of writing that the pack does not know must not count as nothing."""

    def mode(self, **settings):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["outreach"].update(settings)
        self.put(path, json.dumps(d))

    def call(self, ti, tool=SEND):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool, "tool_input": ti}))
        return r.stdout + r.stderr

    def test_mail_programs_that_read_the_headers(self):
        self.put("m.eml", "To: no@example.com\nSubject: hi\n\nx")
        self.put("f.eml", "To: ok@example.com,\n no@example.com\nSubject: hi\n\nx")
        self.mode()
        for cmd in ("sendmail -ti < m.eml", "msmtp --read-recipients < m.eml", "sendmail -oi -t < f.eml"):
            self.assertRefused(self.bash(cmd), "outreach/opt-out")

    def test_words_under_any_name_are_read(self):
        for k, ti in enumerate(({"content": [{"value": "Hi {{first_name}}, buy now."}]},
                                {"body": {"data": "Hi {{first_name}}, buy now."}},
                                {"note": "Hi {{first_name}}, buy now."})):
            self.named("placeholder", self.call(dict(ti, to="v%d@example.com" % k)))

    def test_a_pass_is_for_the_whole_call(self):
        self.mode(second_pass=True)
        ti = {"participants": ["a@example.com"], "subject": "Price" + END, "parts": [{"value": "100"}]}
        mark = re.search(r"passed\.py[^ ]* ([0-9a-f]{16})", self.call(ti)).group(1)
        script = os.path.join(ROOT, "packs", "outreach", "passed.py")
        shown = self.run_py(script, mark).stdout
        self.assertIn('"100"', shown)
        self.assertIn("second-pass", self.call(dict(ti, parts=[{"value": "999"}])))
        self.assertIn("second-pass", self.call(dict(ti, participants=["b@example.com"])))
        self.assertNotIn("second-pass", self.call(ti))

    def test_an_address_under_any_name_is_a_recipient(self):
        for ti in ({"participants": ["no@example.com"]}, {"to_list": ["+15550100000"]}):
            self.named("opt-out", self.call(dict(ti, body="Hi.")))
        self.mode(per_day=2)
        out = [self.call({"participants": ["d%d@example.com" % k], "body": "Note %d.%s" % (k, END)}) for k in range(3)]
        self.named("day-limit", out[2])

    def test_everyday_words_are_no_way_out(self):
        for k, body in enumerate(("I wanted to stop by your shop.", "We help shops to stop losing money.")):
            self.named("opt-out", self.send("e%d@example.com" % k, body))
        for k, body in enumerate(("Reply 'STOP'.", "Text STOP.", "Tell me to stop.")):
            self.assertEqual(self.send("f%d@example.com" % k, body), "", body)

    def test_twice_to_one_mailbox_or_phone(self):
        for k, (one, two) in enumerate((("sam@example.com", "sam+news@example.com"), ("+15550123456", "5550123456"))):
            self.assertEqual(self.send(one, "Same %d.%s" % (k, END)), "")
            self.named("twice", self.send(two, "Same %d.%s" % (k, END)))

    def test_a_copy_to_yourself_is_no_second_send(self):
        self.mode(own_addresses=["me@example.com"])
        for to in ("h1@example.com", "h2@example.com"):
            self.assertEqual(self.call({"to": to, "copy_me": "me@example.com", "body": "Same." + END}), "", to)

    def test_a_side_field_is_no_way_out(self):
        self.named("opt-out", self.send("i@example.com", "Hello there.", internal_note="list: unsubscribe handled elsewhere"))

    def test_dry_run_is_for_its_own_command(self):
        self.put("send.py", 'import smtplib\nsmtplib.SMTP("mail.example.com").sendmail('
                 '"me@example.com", "no@example.com", "Hi. Now.")\n')
        self.mode()
        self.assertRefused(self.bash("python3 send.py --dry-run && python3 send.py"), "outreach/opt-out")
        self.assertAllowed(self.bash("python3 send.py --dry-run"))

    def test_no_reply_is_not_a_reply_and_a_raw_mail_is_read(self):
        self.named("opt-out", self.send("g@example.com", "Hello.", tool="mcp__x__send_noreply_email"))
        import base64
        raw = base64.urlsafe_b64encode(b"To: no@example.com\r\nSubject: a\r\n\r\nb").decode()
        self.named("opt-out", self.call({"raw": raw}))

    def test_stop_by_is_no_way_out(self):
        for k, body in enumerate(("Want me to stop by on Tuesday?", "Would you like me to stop by your shop?",
                                  "Want me to stop in Friday?", "Would you like me to stop over?")):
            self.named("opt-out", self.send("s%d@example.com" % k, body))
        for k, body in enumerate(("Tell me to stop.",)):
            self.assertEqual(self.send("y%d@example.com" % k, body), "", body)

    def test_an_address_in_a_support_field_is_no_recipient(self):
        for to in ("m1@example.com", "m2@example.com"):
            self.assertEqual(self.send(to, support_contact="help@example.org", return_path="b@example.org"), "", to)

    def test_ten_ordinary_messages_go(self):
        for k, to in enumerate(("a@example.com", "nono@example.com", "+15550100009", "15550100009@c.us",
                                15550100008, "Ann <ann@example.com>", "#team", "bo+x@example.com",
                                "c@notblocked.example", "sam@example.net")):
            self.assertEqual(self.send(to, "Ordinary %d.%s" % (k, END), order_id=55501000 + k), "", to)

class ShellMail(Outreach):
    """A mail sent from the shell gets the checks a connected mail tool gets."""

    def refused(self, cmd, check):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        self.assertRefused(self.bash(cmd), "outreach/" + check)

    def test_each_mail_program(self):
        for k, cmd in enumerate((
                "echo 'Our offer is below.' | mail -s Offer p@example.com",
                "mail -s Offer q@example.com <<EOF\nOur offer is below.\nEOF",
                "printf 'To: r@example.com\\n\\nOur offer is below.' | sendmail -t",
                "echo 'Our offer is below.' | mutt -s Offer s@example.com",
                "echo 'Our offer is below.' | msmtp t@example.com",
                "curl smtp://mail.example.com --mail-rcpt u@example.com -T note.txt")):
            self.put("note.txt", "Our offer is below.\n")
            self.refused(cmd, "opt-out")

    def test_a_script_that_mails(self):
        self.put("send.py", 'import subprocess\nsubprocess.run(["mail", "-s", "Hi {{name}}", "v@example.com"])\n')
        self.refused("python3 send.py", "placeholder")

    def test_placeholder_twice_and_second_pass(self):
        self.refused("echo 'Dear [First Name]. Reply STOP to opt out.' | mail -s Hi w@example.com", "placeholder")
        cmd = "echo 'Note. Reply STOP to opt out.' | mail -s Hi x@example.com"
        self.assertAllowed(self.bash(cmd))
        self.assertRefused(self.bash(cmd), "outreach/twice")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["outreach"]["second_pass"] = True
        self.put(path, json.dumps(d))
        self.assertRefused(self.bash("echo 'Other. Reply STOP to opt out.' | mail -s Hi y@example.com"), "second-pass")

    def test_a_mail_to_yourself_passes(self):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["outreach"].update(own_addresses=["me@example.com"], second_pass=True)
        self.put(path, json.dumps(d))
        self.assertAllowed(self.bash("echo 'Backup done {{x}}' | mail -s Done me@example.com"))
        self.assertRefused(self.bash("echo 'Hi' | mail -s Done me@example.com z@example.com"), "outreach/")

    def test_ordinary_shell_lines_pass(self):
        self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        lines = ["ls", "git status", "git log --author=a@example.com", "grep -rn sam@example.com .", "echo a@example.com",
                 "cat .gitconfig", "which mail", "man sendmail", "curl https://example.com/a", "mail", "mail -H",
                 "curl -u a@example.com https://example.com", "git config user.email a@example.com", "mutt -v",
                 "sendmail -bp", "msmtp --version", "curl -d email=a@example.com https://example.com/signup",
                 "echo 'call mail-server' > n.txt", "printf '%s\\n' b@example.com >> list.txt", "python3 -V",
                 "ssh user@host.example.com ls", "scp f user@host.example.com:/tmp/"]
        stopped = [c for c in lines if self.bash(c).returncode]
        self.assertEqual(stopped, [])
# rulestop: whole
