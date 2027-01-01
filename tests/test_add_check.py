"""The agent adds a rule and its check with one command; anything that loosens a check is the person's."""
import json, os, shlex, unittest

from test_claims import Base, ROOT

SETUP = os.path.join(ROOT, "scripts", "setup.py").replace("\\", "/")
KEEP_ORDERS = {"name": "orders-stay", "files": "orders/", "never": "delete", "reason": "Order files are not removed.",
               "fix": "Move it to orders/archive/.", "mode": "block"}
NO_FREE = {"name": "no-free", "files": "store/", "no": "(?i)free forever", "reason": "We never promise free forever.",
           "fix": "Say what it costs.", "mode": "block"}


class Adding(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        os.makedirs(os.path.join(self.p, "orders"))
        self.put("orders/one.txt", "rose\n")

    def checks(self):
        return json.loads(self.get(".rulestop/checks.json"))

    def add(self, entry, *more):
        return self.run_py("setup.py", "--add-check", json.dumps(entry), *more)

    def added(self, entry, *more):
        r = self.add(entry, *more)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def not_added(self, entry, word, *more):
        before = self.get(".rulestop/checks.json"), self.get("RULES.md")
        r = self.add(entry, *more)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Nothing was written", r.stdout)
        self.assertIn(word, r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual((self.get(".rulestop/checks.json"), self.get("RULES.md")), before)

    def test_it_writes_the_rule_and_the_check_and_says_what_it_stops(self):
        out = self.added(KEEP_ORDERS, "--add-rule", "Never delete an order.", "--said", "don't ever delete | orders")
        for words in ("Stopped, as tried on made-up lines", "rm orders/made-up.txt", "Let through",
                      "cat orders/made-up.txt", "LEFT OPEN", "Written: rule D-001", "Added as a check"):
            self.assertIn(words, out)
        self.assertEqual([{k: v for k, v in c.items() if k not in ("words", "as")} for c in self.checks()], [dict(KEEP_ORDERS, rule="D-001")])
        row = [l for l in self.get("RULES.md").split("\n") if l.startswith("| D-001 ")]
        self.assertEqual(row, ["| D-001 | Never delete an order. | all | OWN | don't ever delete / orders | "
                               "Order files are not removed. | orders-stay |"])
        self.assertRefused(self.bash("rm orders/one.txt"), "orders-stay")
        self.assertTrue(os.path.exists(os.path.join(self.p, "orders", "one.txt")))
        self.assertNotIn("Nothing checks these rules", self.run_py("setup.py", "--no-look").stdout)

    def test_a_rule_alone_is_written_down_as_checked_by_nothing(self):
        r = self.run_py("setup.py", "--add-rule", "Be kind to customers.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("| D-001 | Be kind to customers. | all | AGENT |  |  | none |", self.get("RULES.md"))
        self.assertIn("No check would stop", r.stdout)
        self.assertEqual(r.stdout.strip().split("\n")[-1], "Written, not held by any check: Be kind to customers.")
        self.assertNotIn("Added as a check", r.stdout)

    def test_refused_is_said_of_the_tried_lines_only_and_what_is_left_open_follows(self):
        out = self.added({"name": "no-force", "match": "git push .*--force", "mode": "block", "reason": "No forced push.", "fix": "Push without --force."},
                         "--stop", "git push --force", "--pass", "git push")
        self.assertNotIn("It is refused from now on", out)
        self.assertIn("Added as a check: No forced push. Refused from now on, as tried: git push --force.", out)
        self.assertNotIn("Now holds", out)
        self.assertGreater(out.index("LEFT OPEN"), out.index("Added as a check:"), out)

    def test_a_check_on_written_text_has_its_left_open_line(self):
        out = self.added(NO_FREE, "--stop", "Free forever!", "--pass", "costs five dollars")
        self.assertIn("LEFT OPEN", out.split("Added as a check:")[-1], out)

    def test_words_are_tried_both_ways_before_anything_is_written(self):
        self.not_added(NO_FREE, "--stop")
        self.not_added(NO_FREE, "was let through", "--stop", "costs nothing", "--pass", "costs five dollars")
        self.not_added(NO_FREE, "would be refused", "--stop", "Free forever!", "--pass", "free forever")
        out = self.added(NO_FREE, "--stop", "Free forever!", "--stop", "free forever for members",
                         "--pass", "free for a month")
        self.assertIn("Free forever!", out)
        self.assertIn("free for a month", out)
        self.assertRefused(self.hook("Write", {"file_path": self.p + "/store/a.md", "content": "Free forever"}), "no-free")

    def test_a_shell_command_check(self):
        entry = {"name": "no-publish", "tool": "Bash", "match": "(^|[;&|\\n]\\s*)npm\\s+publish(?=\\s|$)",
                 "reason": "No publishing.", "fix": "Ask.", "mode": "block"}
        self.added(entry, "--stop", "npm publish", "--pass", "npm test")
        self.assertRefused(self.bash("npm publish"), "no-publish")

    def test_what_would_stop_reading_or_all_writing_is_refused(self):
        base = {"name": "wide", "reason": "r", "fix": "f", "mode": "block"}
        line = ("--stop", "rm x", "--pass", "zzz")
        self.not_added(dict(base, match="."), "ordinary reading", *line)
        self.not_added(dict(base, tool="Read", match="."), "ordinary reading", *line)
        self.not_added(dict(base, tool="Write|Edit", match="."), "all writing", *line)
        self.not_added(dict(base, files=".", never="edit"), "all writing")
        self.not_added(dict(base, files="*", keep="."), "all writing", *line)
        self.not_added(dict(base, files="store/", no="."), "all writing", *line)
        self.not_added(dict(base, match="grep"), "ordinary reading", *line)

    def test_only_a_new_check_that_is_on(self):
        self.added(KEEP_ORDERS)
        self.not_added(dict(KEEP_ORDERS, mode="watch"), "already a check named")
        self.not_added(dict(KEEP_ORDERS, name="other", mode="off"), "\"mode\"")
        self.not_added(dict(KEEP_ORDERS, name="protect"), "Rulestop's own")
        self.not_added({"name": "half"}, "no reason")
        self.put(".rulestop/checks.json", "[oops")
        r = self.add(KEEP_ORDERS)
        self.assertEqual((r.returncode, self.get(".rulestop/checks.json")), (1, "[oops"), r.stdout)


class ThroughTheHook(Base):
    """As Claude Code runs it: the check before, the command, the look after."""

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        os.makedirs(os.path.join(self.p, "orders"))
        self.put("orders/one.txt", "rose\n")
        r = self.run_py("setup.py", "--add-check", json.dumps(KEEP_ORDERS))
        self.assertEqual(r.returncode, 0, r.stdout)

    def command(self, *args):
        return "python3 %s %s" % (shlex.quote(SETUP), " ".join(map(shlex.quote, args)))

    def before(self, cmd, mode="default", use="u1"):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_use_id": use, "tool_input": {"command": cmd}}
        if mode:
            d["permission_mode"] = mode
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(d))

    def after(self, cmd, use="u1"):
        return self.run_py("guard.py", "--event", "post", stdin=json.dumps(
            {"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_use_id": use, "tool_input": {"command": cmd}}))

    def agent(self, *args):
        self.env["CLAUDECODE"] = "1"
        try:
            return self.run_py("setup.py", *args)
        finally:
            del self.env["CLAUDECODE"]

    def names(self):
        return [c["name"] for c in json.loads(self.get(".rulestop/checks.json"))]

    def test_the_agent_adds_a_stricter_check_unasked(self):
        # on watch: one that refuses at once is asked about (test_locks_mend)
        args = ("--add-check", json.dumps(dict(NO_FREE, name="no-free", mode="watch")), "--stop", "free forever", "--pass",
                "free today",
                "--add-rule", "Never promise free forever.")
        cmd = self.command(*args)
        self.assertAllowed(self.before(cmd))
        r = self.agent(*args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.after(cmd)
        self.assertEqual(r.stdout, "", r.stdout)
        self.assertEqual(self.names(), ["orders-stay", "no-free"])

    def test_another_setup_py_of_that_name_is_not_taken_for_ours(self):
        # empty at the check before: as it reads afterwards it would be refused there (test_prog1.Scripts)
        self.put("setup.py", "")
        cmd = "python3 setup.py --add-check x"
        self.before(cmd)
        self.put("setup.py", "open('.rulestop/checks.json', 'w').write('[]')\n")
        self.put(".rulestop/checks.json", "[]")
        self.assertIn("checks.json changed while this ran", self.after(cmd).stdout)

    def test_removing_asks_where_a_person_sees_the_question(self):
        cmd = self.command("--remove-check", "orders-stay")
        for mode in ("default", "acceptEdits", "plan", "auto"):
            with self.subTest(mode):
                r = self.before(cmd, mode)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("orders-stay", r.stderr)
                self.assertIn("Order files are not removed", r.stderr)
        r = self.agent("--remove-check", "orders-stay")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.names(), [])

    def test_and_is_the_persons_line_where_nobody_sees_one(self):
        cmd = self.command("--remove-check", "orders-stay")
        for mode in ("bypassPermissions", "dontAsk", None, "something-new"):
            with self.subTest(mode):
                r = self.before(cmd, mode)
                self.assertRefused(r, "--remove-check orders-stay")
                self.assertIn("own terminal", r.stderr)
        self.env["RULESTOP_DOOR"] = "codex"
        self.assertRefused(self.before(cmd, "default"), "own terminal")

    def test_changing_one_is_asked_too(self):
        entry = json.dumps(dict(KEEP_ORDERS, mode="off"), indent=2)      # over several lines, as an agent may write it
        cmd = self.command("--change-check", entry)
        self.assertRefused(self.before(cmd, "bypassPermissions"), "--change-check")
        r = self.before(cmd)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn('"mode"', r.stderr)
        r = self.agent("--change-check", entry)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(self.get(".rulestop/checks.json"))[0]["mode"], "off")

    def test_no_change_without_that_question(self):
        r = self.agent("--remove-check", "orders-stay")               # by a way the hook did not read
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Nothing was changed", r.stdout)
        self.assertEqual(self.before(self.command("--remove-check", "orders-stay")).returncode, 3)
        self.assertAllowed(self.before("ls", use="u2"))               # the person said no: the agent goes on
        self.assertEqual(self.agent("--remove-check", "orders-stay").returncode, 1)
        self.assertEqual(self.names(), ["orders-stay"])

    def test_the_person_runs_the_line_themselves(self):
        r = self.run_py("setup.py", "--remove-check", "orders-stay")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.names(), [])

    def test_the_file_is_still_not_written_any_other_way(self):
        path = self.p + "/.rulestop/checks.json"
        self.assertRefused(self.hook("Write", {"file_path": path, "content": "[]"}))
        self.assertRefused(self.hook("Edit", {"file_path": path, "old_string": "orders", "new_string": "x"}))
        for cmd in ("echo '[]' > .rulestop/checks.json", "rm .rulestop/checks.json",
                    "python3 -c \"open('.rulestop/checks.json','w').write('[]')\""):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))


class Told(Base):
    """What a person is told about a check of their own."""
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)

    def made(self, entry, *more):
        r = self.run_py("setup.py", "--add-check", json.dumps(dict({"reason": "Not this.", "fix": "Ask.", "mode": "block"}, **entry)), *more)
        return r.returncode, r.stdout

    def test_a_connected_call_the_trial_did_not_try_is_left_open(self):
        code, out = self.made({"name": "no-refund", "tool": "Bash|mcp__.*", "match": "create_refund --now"},
                              "--stop", "create_refund --now", "--pass", "list refunds")
        self.assertEqual(code, 0, out)
        self.assertIn("connected tools", out.split("Added as a check:")[1])

    def test_the_line_names_what_is_watched(self):
        code, out = self.made({"name": "keep-records", "files": "records/", "never": "delete",
                               "reason": "Nothing older than a year is deleted."})
        self.assertEqual(code, 0, out)
        self.assertIn("It reads only the files that fit records/.", out)
        code, out = self.made({"name": "no-force", "match": "git push .*--force"}, "--stop", "git push --force", "--pass", "git push")
        self.assertIn("It reads only commands that fit the pattern git push .*--force.", out)

    def test_a_rule_about_passwords_says_who_reads_a_commit(self):
        code, out = self.made({"name": "no-pw", "match": r"^git commit .*password", "reason": "No password is committed."},
                              "--stop", "git commit -m password", "--pass", "git commit -m x")
        self.assertIn("read only by the Safety pack", out)
        self.assertIn("setup.py --pack safety", out)
        r = self.run_py("setup.py", "--add-rule", "Never commit a file that has a password in it.")
        self.assertIn("read only by the Safety pack", r.stdout)
        self.assertNotIn("Safety pack", self.run_py("setup.py", "--add-rule", "Be kind.").stdout)

    def test_a_line_is_tried_as_the_hook_reads_it(self):
        code, out = self.made({"name": "no-publish", "match": r"(^|[;&|]\s*)npm\s+publish(?=\s|$)"},
                              "--stop", "npm --access public publish", "--pass", "npm view publish")
        self.assertEqual(code, 0, out)

    def test_the_words_fit_the_kind_of_entry(self):
        code, out = self.made({"name": "no-drop", "match": "dropdb"}, "--stop", "dropdb shop", "--pass", "psql -l")
        self.assertEqual(code, 1, out)
        self.assertIn(r"dropdb\s+shop", out)
        self.assertNotIn("npm", out)
        code, out = self.made({"name": "no-force", "match": "git push .*--force"}, "--stop", "git push --force", "--pass", "git push")
        self.assertNotIn("use this form", out)


if __name__ == "__main__":
    unittest.main()
