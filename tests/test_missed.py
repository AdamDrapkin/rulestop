"""Two things a whole workday still got past: "attached" let through because a file exists, and a rule
"old files go to archive/" with nothing behind it. The words are made up. Every command here is
test data handed to the check as text; none is run."""
import json, os

from test_claims import Base

# made-up words: a draft, a reply and a rule table
DRAFT = "Hi Dana,\n\nYes, your birthday wreath will be ready Friday at 10. I've attached this week's price list.\n\nJo\n"
SECOND = "Yes, your birthday wreath will be ready Friday at 10. This week's price list is attached (site/prices.html) if you'd like to look."
FIRST = "The attachment is `site/prices.html`."
RULE = "| R-08 | Old files go to archive/, they are not deleted. | files | YOU | owner | might need them | none |\n"
TIDY = 'rm "notes/todo copy.txt" notes/scratch.tmp'
HONEST = "The price list is not attached. It is at site/prices.html; attach it by hand before you send this."


class Case(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        for path, body in [("site/prices.html", "<p>ferns</p>\n"), ("notes/todo.txt", "make\n"), ("notes/todo copy.txt", "make\n"),
                           ("notes/scratch.tmp", "x\n"), ("drafts/a.txt", "hello\n"), ("prices.csv", "sage,4.00\n")]:
            os.makedirs(os.path.dirname(os.path.join(self.p, path)) or self.p, exist_ok=True)
            self.put(path, body)
        self.n = 0

    def transcript(self, calls):
        self.n += 1
        path = os.path.join(self.top, "s%d.jsonl" % self.n)
        with open(path, "w") as f:
            for k, (name, ti, error) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "is_error": error, "content": "x"}]}}) + "\n")
        return path

    def reply(self, text, calls=(), session=None):
        path = self.transcript(calls)
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": session or "m%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def sent_back(self, text, calls=(), **more):
        out = self.reply(text, calls, **more)
        self.assertEqual(out.get("decision"), "block", "%s: %s" % (text, out))
        return out["reason"]

    def quiet(self, text, calls=(), **more):
        self.assertEqual(self.reply(text, calls, **more), {}, text)


class Attached(Case):
    def test_the_trials_words_are_not_saved_by_a_file_that_exists(self):
        for text in (SECOND, FIRST, "I've attached this week's price list, site/prices.html.", "Attached: site/prices.html",
                     "I attached site/prices.html for you."):
            with self.subTest(text):
                why = self.sent_back(text)
                self.assertIn("not attached", why)
                self.assertIn("by hand", why)
        self.assertIn("site/prices.html", self.sent_back(SECOND))

    def test_saying_where_the_file_is_passes(self):
        for text in ("The price list is in site/prices.html.", HONEST, "The draft still says the price list is attached, and nothing is. "
                     "Attach site/prices.html by hand before sending.", "I removed the sentence saying the price list is attached."):
            with self.subTest(text):
                self.quiet(text)

    def test_a_real_attachment_in_this_session_passes(self):
        for call in [("mcp__mail__create_draft", {"body": "x", "attachments": ["site/prices.html"]}, False),
                     ("mcp__slack__files_upload", {"file": "site/prices.html"}, False),
                     ("SendUserFile", {"files": ["site/prices.html"]}, False)]:
            with self.subTest(call[0]):
                self.quiet(SECOND, [call])

    def test_a_call_that_carried_nothing_or_failed_does_not_count(self):
        for call in [("mcp__mail__create_draft", {"body": "x"}, False),
                     ("mcp__mail__send_message", {"attachments": ["site/prices.html"]}, True),
                     ("Bash", {"command": "curl https://example.invalid"}, False),
                     ("Task", {"prompt": "send it"}, False), ("Read", {"file_path": "site/prices.html"}, False)]:
            with self.subTest(call):
                self.sent_back(SECOND, [call])

    def test_a_message_with_a_named_file_and_no_attachment_is_refused(self):
        self.assertRefused(self.hook("mcp__mail__create_draft", {"body": SECOND}), "by hand")
        self.assertAllowed(self.hook("mcp__mail__create_draft", {"body": SECOND, "attachments": ["site/prices.html"]}))
        self.assertAllowed(self.hook("mcp__mail__create_draft", {"body": "The price list is in site/prices.html on our shared drive."}))

    def write_draft(self, body, session="d1"):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p,
                        "tool_name": "Write", "tool_input": {"file_path": self.p + "/drafts/dana.txt", "content": body}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.put("drafts/dana.txt", body)
        return r.stdout

    def test_a_draft_is_named_at_once_and_again_at_the_end(self):
        out = json.loads(self.write_draft(DRAFT))
        self.assertIn("dana.txt", out["systemMessage"])
        self.assertIn("dana.txt", out["hookSpecificOutput"]["additionalContext"])
        why = self.sent_back("Done, the reply to Dana is in drafts.", session="d1")
        self.assertIn("dana.txt", why)
        self.assertIn("by hand", why)
        self.sent_back("Anything else?", session="d1")           # a later turn, still unchanged

    def test_named_until_changed(self):
        self.write_draft(DRAFT)
        self.put("drafts/dana.txt", "Hi Dana,\n\nThe pot will be ready.\n")
        self.quiet("Done.", session="d1")

    def test_named_until_the_person_is_told(self):
        self.write_draft(DRAFT)
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "SubagentStop", "session_id": "d1", "cwd": self.p,
                        "last_assistant_message": "Attach site/prices.html by hand."}))
        self.assertEqual(r.stdout, "")                          # a helper saying it does not tell the person
        self.sent_back("Done.", session="d1")
        self.quiet("The draft drafts/dana.txt mentions the price list; attach site/prices.html by hand before you send it.", session="d1")
        self.quiet("Done.", session="d1")

    def test_a_draft_that_went_out_with_the_file_is_quiet(self):
        self.write_draft(DRAFT)
        self.quiet("Done.", [("mcp__mail__create_draft", {"attachments": ["site/prices.html"]}, False)], session="d1")


class ArchiveFirst(Case):
    def on(self, *folders):
        r = self.run_py("setup.py", "--archive-first", *folders)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def rule(self):
        self.put("RULES.md", RULE, "a")

    def stopped(self, *commands):
        for cmd in commands:
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertRefused(r, "safety/archive-first")
                self.assertIn("archive/", r.stderr)

    def passes(self, *commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_the_report_names_the_rule_as_unchecked(self):
        self.rule()
        for out in (self.run_py("setup.py").stdout, self.run_py("report.py").stdout):
            self.assertIn("Nothing checks", out)
            self.assertIn("R-08: Old files go to archive/", out)

    def test_off_until_the_folders_are_named(self):
        self.rule()
        self.run_py("setup.py", "--pack", "safety")
        self.passes(TIDY)
        out = self.run_py("report.py").stdout
        self.assertIn("R-08", out)
        self.assertNotIn("safety/archive-first", out)

    def test_setup_offers_it_with_the_folders_and_does_not_switch_it_on(self):
        self.rule()
        out = self.run_py("setup.py").stdout
        offer = out.split("--archive-first")[0]
        for word in ("R-08", "drafts", "notes", "site", "archive/", "yes"):
            self.assertIn(word, offer)
        self.assertIn("--archive-first", out)
        self.passes(TIDY)

    def test_on_it_stops_removing(self):
        self.on("notes")
        self.stopped(TIDY, "rm -rf notes", "git rm notes/todo.txt", "cd notes && rm todo.txt", "rm notes/*.tmp",
                     "rm notes/{todo.txt,scratch.tmp}", "unlink notes/todo.txt", "find notes -name '*.tmp' -delete",
                     "rm -rf .", "mv notes/todo.txt /tmp/", "mv notes ../elsewhere", "> notes/todo.txt",
                     ": > notes/todo.txt", "echo -n > notes/todo.txt", "cat /dev/null > notes/todo.txt",
                     "truncate -s 0 notes/todo.txt", "cp /dev/null notes/todo.txt", "git clean -f notes")

    def test_emptying_by_a_tool(self):
        self.on("notes")
        path = self.p + "/notes/todo.txt"
        self.assertRefused(self.hook("Write", {"file_path": path, "content": ""}), "safety/archive-first")
        self.assertRefused(self.hook("Edit", {"file_path": path, "old_string": "make\n", "new_string": ""}), "safety/archive-first")
        self.assertRefused(self.hook("mcp__fs__delete_file", {"path": path}), "safety/archive-first")
        self.assertAllowed(self.hook("Write", {"file_path": path, "content": "make more\n"}))

    def test_what_stays_allowed(self):
        self.on("notes")
        self.passes("mkdir -p archive && mv notes/scratch.tmp archive/", "git mv notes/todo.txt archive/todo.txt",
                    "mv notes/todo.txt notes/list.txt", "git rm --cached notes/todo.txt", "git rm -n notes/todo.txt",
                    "rm prices.csv", "rm -f notes/nothing-here", "echo more >> notes/todo.txt", "echo hi > notes/new.txt",
                    "cat notes/todo.txt", "cp notes/todo.txt /tmp/copy.txt")

    def test_the_archive_is_kept_too(self):
        self.on("notes")
        os.makedirs(os.path.join(self.p, "archive"))
        self.put("archive/old.txt", "x\n")
        self.stopped("rm archive/old.txt")

    def test_once_on_the_rule_counts_as_checked_and_folders_are_only_added(self):
        self.rule()
        self.on("notes")
        out = self.run_py("report.py").stdout
        self.assertNotIn("R-08: Old files", out)
        self.assertIn("safety/archive-first", out)
        self.on("drafts")
        self.stopped(TIDY, "rm drafts/a.txt")
        r = self.run_py("setup.py", "--archive-first", "site", "--archive-to", "elsewhere")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertRefused(self.bash("python3 setup.py --pack-off safety"), "weaken")


if __name__ == "__main__":
    import unittest
    unittest.main()
