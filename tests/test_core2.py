"""Ways round the checks, second round. Commands are test data handed to the check."""
import json, os, shutil, subprocess, sys, unittest

from test_claims import ROOT, S
from test_core1 import Safe

sys.path.insert(0, S)

MARKS = ("\ufeff", "\xef\xbb\xbf", "\u2229\u2557\u2510")      # the mark, and as cp1252 and cp437 garble it


def disk_folds():
    return os.path.exists(os.path.join(ROOT, "readme.MD"))


class Names(Safe):
    """69: names are compared as the disk compares them."""

    @unittest.skipUnless(disk_folds(), "this disk takes two cases for two names")
    def test_capitals_do_not_get_past(self):
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)
        with self.subTest("write"):
            self.assertRefused(self.hook("Write", {"file_path": self.p + "/.claude/Settings.Local.json", "content": "{}"}))
        with self.subTest("write, folder not there"):
            self.assertRefused(self.hook("Write", {"file_path": self.p + "/sub/.CLAUDE/settings.json", "content": "{}"}))
        for cmd in ("cp /dev/null .claude/SETTINGS.json", "echo '{}' > .ClaUde/Settings.json",
                    "python3 -c \"open('.Claude/SETTINGS.json','w')\"", "echo x > \"$(pwd)/sub/.RuleStop/packs.json\""):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))

    def test_ordinary_names_pass(self):
        for path in ("/.claude/Notes.md", "/src/Settings.json", "/docs/Rulestop.md"):
            with self.subTest(path):
                self.assertAllowed(self.hook("Write", {"file_path": self.p + path, "content": "x"}))
        self.assertAllowed(self.bash("cp /dev/null src.Settings.json"))


class Mark(Safe):
    """A byte-order mark in front of a hook's input, also garbled, does not make it unreadable."""

    def give(self, script, args, d, mark):
        return self.run_py(script, *args, stdin=mark + json.dumps(d))

    def pre(self, cmd):
        return {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                "tool_input": {"command": cmd}}

    def test_the_check_reads_past_it(self):
        for mark in MARKS:
            for script, args in (("guard.py", ["--event", "pre"]), ("backstop.py", ["--event", "pre"])):
                with self.subTest(script=script, mark=mark):
                    self.assertAllowed(self.give(script, args, self.pre("ls"), mark))
                    r = self.give(script, args, self.pre("rm -rf ~/Documents"), mark)
                    self.assertIn("it deletes outside the project", r.stdout + r.stderr)

    def test_another_tool(self):
        d = {"command": "ls", "cwd": self.p, "workspace_roots": [self.p], "conversation_id": "c1",
             "hook_event_name": "beforeShellExecution"}
        for mark in ("",) + MARKS:
            with self.subTest(mark=mark):
                r = self.give("adapt.py", ["cursor", "pre-shell", "--project", self.p], d, mark)
                self.assertNotIn("deny", r.stdout, r.stdout + r.stderr)

    def test_the_reply_check(self):
        d = {"hook_event_name": "Stop", "session_id": "s1", "cwd": self.p, "stop_hook_active": False,
             "last_assistant_message": "The report is attached."}
        plain = self.give("reply_check.py", [], dict(d, session_id="s2"), "")
        marked = self.give("reply_check.py", [], d, MARKS[0])
        self.assertEqual((marked.returncode, marked.stdout), (plain.returncode, plain.stdout))
        self.assertTrue(plain.stdout or plain.returncode, "the twin says nothing: the test proves nothing")

    def test_one_reader(self):
        sys.path.insert(0, S)
        import lib
        for mark in ("",) + MARKS + (MARKS[0] + MARKS[0],):
            with self.subTest(mark=mark):
                self.assertEqual(lib.hook_text((mark + ' {"a": "\ufeff"}').encode()).strip(), '{"a": "\ufeff"}')


BROKEN = {"stalls": "time.sleep(30)", "crashes": "raise RuntimeError('planted')", "another code": "sys.exit(1)"}


class OtherProject(Safe):
    """Another project's check that stalls or crashes is treated as this project's own is."""

    def setUp(self):
        super().setUp()
        self.beside, self.copy = os.path.join(self.top, "beside"), os.path.join(self.top, "plugin-copy")
        os.mkdir(self.beside)
        for name in ("scripts", "packs", ".claude-plugin"):
            shutil.copytree(os.path.join(ROOT, name), os.path.join(self.copy, name))

    def ask(self, how, tool, ti):
        path = os.path.join(self.copy, "scripts", "guard.py")
        with open(os.path.join(S, "guard.py"), encoding="utf-8") as f:
            body = f.read()
        broken = "import os, sys, time\nif os.environ.get('RULESTOP_OWNER'):\n    %s\n" % BROKEN.get(how, "pass")
        with open(path, "w", encoding="utf-8") as f:
            f.write(body.replace("import ", broken + "import ", 1))
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.beside, "tool_name": tool, "tool_input": ti}
        return subprocess.run([sys.executable, "-B", path, "--event", "pre"], input=json.dumps(d), capture_output=True,
                              text=True, env=dict(self.env, CLAUDE_PROJECT_DIR=self.beside), timeout=60)

    def test_what_cannot_be_undone_is_refused(self):
        packs = os.path.join(self.p, ".rulestop", "packs.json")
        calls = (("Bash", {"command": "git -C %s push" % self.p}),
                 ("Bash", {"command": "cd %s && netlify deploy --prod" % self.p}),
                 ("Write", {"file_path": packs, "content": "{}"}))
        for how in BROKEN:
            for tool, ti in calls if how == "crashes" else calls[:1]:
                with self.subTest(how, ti=ti):
                    r = self.ask(how, tool, ti)
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn("stopped: ", r.stderr)

    def test_everything_else_runs(self):
        for how in ("stalls", "crashes"):
            for cmd in ("cat %s/outer.txt" % self.p, "ls %s/sub" % self.p, "git -C %s status" % self.p):
                with self.subTest(how, cmd=cmd):
                    r = self.ask(how, "Bash", {"command": cmd})
                    if how == "stalls":             # no answer in time: no shell command goes on
                        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                        self.assertIn("did not run to their end", r.stderr)
                    else:
                        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)

    def test_a_working_one_decides_as_before(self):
        r = self.ask("works", "Bash", {"command": "git -C %s status" % self.p})
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


CHECK = {"name": "nopub", "tool": "Bash", "match": "npm publish", "reason": "r.", "fix": "f.", "mode": "block"}


class Pulled(Safe):
    """65: a pulled change that takes away a pack or an own check is named, and asks before it counts."""

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        self.write("checks.json", [CHECK])
        self.commit()
        self.assertRefused(self.bash("npm publish"))               # the settings are seen, and so remembered

    def write(self, name, value):
        with open(os.path.join(self.p, ".rulestop", name), "w") as f:
            json.dump(value, f)

    def commit(self):
        r = self.sh("git add -A .rulestop && git commit -qm settings")
        self.assertEqual(r.returncode, 0, r.stderr)

    def pull(self, packs=None, checks=None):
        for name, value in (("packs.json", packs), ("checks.json", checks)):
            if value is not None:
                self.write(name, value)
        self.commit()

    def test_it_is_named_and_does_not_count_yet(self):
        self.pull(packs={"safety": {"on": False}}, checks=[])
        r = self.bash("ls")
        for word in ("safety", "nopub", "--accept-settings"):
            self.assertIn(word, r.stdout)
        self.assertRefused(self.bash("npm publish"), "nopub")
        self.assertRefused(self.bash("rm -rf ~/Documents"), "outside")

    def test_a_check_turned_down_or_rewritten_and_a_file_taken_away(self):
        for checks in ([dict(CHECK, mode="watch")], [dict(CHECK, match="nothing at all")], None):
            with self.subTest(checks):
                if checks is None:
                    os.remove(os.path.join(self.p, ".rulestop", "checks.json"))
                    self.commit()
                else:
                    self.pull(checks=checks)
                self.assertRefused(self.bash("npm publish"), "nopub")
        self.pull(packs={"safety": {"on": True, "mode": "warn"}})
        self.assertRefused(self.bash("rm -rf ~/Documents"), "outside")

    def test_the_person_says_yes_in_their_own_terminal(self):
        self.pull(checks=[])
        self.assertRefused(self.bash("npm publish"))
        r = self.run_py("setup.py", "--accept-settings")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertAllowed(self.bash("npm publish"))

    def test_the_agent_cannot_say_it_but_may_ask(self):
        self.pull(checks=[])
        self.env["CLAUDECODE"] = "1"
        r = self.run_py("setup.py", "--accept-settings")
        self.assertEqual(r.returncode, 1, r.stdout)
        cmd = 'python3 "%s" --accept-settings' % os.path.join(S, "setup.py")
        r = self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": cmd}, "permission_mode": "default"}))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("nopub", r.stdout)
        r = self.run_py("setup.py", "--accept-settings")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_what_takes_nothing_away_counts_at_once(self):
        self.pull(checks=[CHECK, dict(CHECK, name="noship", match="ship it")])
        r = self.bash("ls")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertRefused(self.bash("echo ship it"), "noship")

    def test_the_persons_own_edit_counts_at_once(self):
        self.write("checks.json", [])                               # not committed: typed here
        self.assertAllowed(self.bash("npm publish"))


class PulledSettings(Safe):
    """A pack's own settings, the test command and the reason list are held like the switch itself."""
    write, commit, pull = Pulled.write, Pulled.commit, Pulled.pull

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)

    def settings(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json")) as f:
            return json.load(f)

    def start(self, packs, **enforcement):
        self.write("enforcement.json", dict(self.settings(), **enforcement))
        self.pull(packs=packs)
        self.bash("ls")                                               # seen, and so remembered

    def test_a_test_command_and_the_reason_list_stay(self):
        self.start(None, test_command="python3 -m unittest", gate=["merge", "push", "deploy"])
        for change in ({"test_command": "true", "gate": []}, {"test_command": "", "gate": ["merge"]}):
            with self.subTest(change):
                self.write("enforcement.json", dict(self.settings(), **change))
                self.commit()
                said = self.bash("ls").stdout
                for word in ("test_command", "push", "--accept-settings"):
                    self.assertIn(word, said)
                self.assertRefused(self.bash("git push origin main"), "")

    def test_a_packs_own_setting_stays(self):
        self.start({"safety": {"on": True}})
        self.pull(packs={"safety": {"on": True, "may_delete_in": ["~/Documents"]}})
        r = self.bash("rm -rf ~/Documents/old")
        self.assertRefused(r, "outside")
        self.assertIn("may_delete_in", r.stdout + r.stderr)

    def test_the_persons_own_edit_counts_at_once(self):
        self.start({"safety": {"on": True}})
        self.write("packs.json", {"safety": {"on": True, "may_delete_in": ["~/Documents"]}})   # not committed
        r = self.bash("rm -rf ~/Documents/old")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_the_person_accepts(self):
        self.start(None, test_command="python3 -m unittest")
        self.write("enforcement.json", dict(self.settings(), test_command="pytest"))
        self.commit()
        self.assertIn("test_command", self.bash("ls").stdout)
        self.assertEqual(self.run_py("setup.py", "--accept-settings").returncode, 0)
        self.assertEqual(self.bash("ls").stdout, "")

    def test_every_setting_of_a_pack_is_held_or_named_here(self):
        import glob, lib
        free = {"mode", "questions_file", "notes_file", "handover_file", "archive_to"}      # mode is held with the switch
        for path in glob.glob(os.path.join(ROOT, "packs", "*", "pack.json")):
            with open(path, encoding="utf-8") as f:
                for key in json.load(f).get("settings") or {}:
                    self.assertTrue(key in lib.LOOSER or key in free, "%s: %s" % (path, key))

    def test_the_door_and_slips_settings_a_pull_turns_down_come_back(self):
        import lib
        for pack, was, now, back in (
                ("slips", {"correction": True}, {"correction": False}, {"correction": True}),
                ("door", {"no_window": True}, {"no_window": True, "may_open": ["*"]}, {"no_window": True, "may_open": []}),
                ("web-pages", {"also": ["open", "privacy"]}, {"also": ["open"]}, {"also": ["open", "privacy"]}),
                ("handover", {"kept_current": ["PROGRESS.md"]}, {"kept_current": []}, {"kept_current": ["PROGRESS.md"]}),
                ("door", {"shape": {"lines": 9}}, {"shape": {}}, {"shape": {"lines": 9}}),
                ("money", {"say_how_paid": True}, {"say_how_paid": False}, {"say_how_paid": True}),
                ("door", {"no_window": True}, {}, {"no_window": True}),
                ("door", {}, {"idle_minutes": 9999}, {"idle_minutes": 30})):
            with self.subTest(pack=pack, now=now):
                gone, kept = lib.taken("packs.json", json.dumps({pack: dict({"on": True}, **was)}),
                                       json.dumps({pack: dict({"on": True}, **now)}))
                self.assertTrue(gone)
                kept = kept if isinstance(kept, dict) else json.loads(kept)
                for key, value in back.items():
                    self.assertEqual(kept[pack][key], value)

    def test_ordinary_pulled_changes_are_not_held(self):
        import lib
        packs = lambda **e: json.dumps({"p": dict({"on": True}, **e)})
        named = lambda pack, **e: json.dumps({pack: dict({"on": True}, **e)})
        ordinary = [("packs.json", named(pack, **was), named(pack, **now)) for pack, was, now in (
            ("money", {}, {"money_tools": ["mcp__a__b"]}),
            ("money", {"keeper_up_to_tokens": 500}, {"keeper_up_to_tokens": 100}),
            ("money", {"keeper_up_to_dollars": 5}, {}),
            ("money", {}, {"paid_commands": ["claude -p", "claude --print", "codex exec"]}),
            ("money", {"mode": "warn"}, {"mode": "stop"}),
            ("safety", {"may_delete_in": ["/tmp/x"]}, {}),
            ("safety", {}, {"archive_first": ["notes"]}),
            ("safety", {}, {"archive_to": "old"}),
            ("disk-care", {}, {"min_free_gb": 20}),
            ("door", {}, {"command": "make door"}),
            ("handover", {}, {"give_at_start": True}),
            ("handover", {"max_kb": 80}, {"max_kb": 40}),
            ("outreach", {}, {"per_day": 5}),
            ("outreach", {}, {"second_pass": True}),
            ("read-first", {}, {"files": [{"file": "a.md"}]}),
            ("tickets", {}, {"verdict_before_merge": True}),
            ("tickets", {}, {"small_order_chars": 300}),
            ("web-pages", {}, {"facts": "facts.md"}),
            ("web-pages", {}, {"source": [".", "site"]}))]
        ordinary += [("packs.json", named("money", on=False, keeper_up_to_tokens=0), named("money", on=False, keeper_up_to_tokens=9))]
        base = {"test_command": "", "gate": ["merge"], "log": "full"}
        ordinary += [("enforcement.json", json.dumps(base), json.dumps(dict(base, **more))) for more in (
            {"test_command": "npm test"}, {"gate": ["merge", "push"]}, {"log": "checks"}, {"test_seconds": 30})]
        self.assertGreaterEqual(len(ordinary), 20)
        for name, old, new in ordinary:
            with self.subTest(new=new):
                self.assertEqual(lib.taken(name, old, new)[0], [])


class OwnCommands(Safe):
    """61: a command that is in a project's settings runs only after the person approved that text here."""

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        r = self.run_py("setup.py", "--pack", "door")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.made = os.path.join(self.top, "made").replace("\\", "/")
        self.cmd = "touch '%s'" % self.made

    def brought(self):
        """As a clone brings them: written in the project, nothing said on this computer."""
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            packs = json.load(f)
        packs["door"]["command"] = self.cmd
        with open(path, "w") as f:
            json.dump(packs, f)
        self.put("QUESTIONS.md", "## Open\n- Holidays?\n")
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path) as f:
            c = json.load(f)
        with open(path, "w") as f:
            json.dump(dict(c, test_command=self.cmd), f)
        r = self.sh("git checkout -qb work && git add -A && git commit -qm work")
        self.assertEqual(r.returncode, 0, r.stderr)

    def reply(self):
        return self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": "s1", "cwd": self.p, "last_assistant_message": "Here."}))

    def tests(self):
        return self.run_py("gate.py", "merge", "they asked")

    def test_neither_runs_and_both_are_named(self):
        self.brought()
        said = self.reply()
        r = self.tests()
        self.assertFalse(os.path.exists(self.made), "the command ran")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        for out in (said.stdout + said.stderr, r.stdout + r.stderr):
            self.assertIn("--approve-command", out)

    def test_after_the_persons_yes_both_run(self):
        self.brought()
        r = self.run_py("setup.py", "--approve-command")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(self.cmd, r.stdout)
        self.reply()
        self.assertTrue(os.path.exists(self.made), "the door command did not run")
        os.remove(self.made)
        for name in os.listdir(self.p):                      # the door command got the question as its last word
            if name.startswith("Holidays"):                  # Windows has no "?" in a name: git bash puts another sign
                os.remove(os.path.join(self.p, name))
        r = self.tests()
        self.assertTrue(os.path.exists(self.made), "the test command did not run: " + r.stdout + r.stderr)

    def test_another_text_needs_a_new_yes(self):
        self.brought()
        self.assertEqual(self.run_py("setup.py", "--approve-command").returncode, 0)
        self.cmd = "touch '%s2'" % self.made
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            was = f.read()
        with open(path, "w") as f:
            f.write(was.replace("touch '%s'" % self.made, self.cmd))
        with open(os.path.join(self.p, ".rulestop", "enforcement.json")) as f:
            was = f.read()
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write(was.replace("touch '%s'" % self.made, self.cmd))
        self.sh("git commit -qam other")
        self.reply()
        self.tests()
        self.assertFalse(os.path.exists(self.made + "2"))

    def test_the_agent_cannot_say_yes_but_may_ask(self):
        self.brought()
        self.env["CLAUDECODE"] = "1"
        r = self.run_py("setup.py", "--approve-command")
        self.assertEqual(r.returncode, 1, r.stdout)
        cmd = 'python3 "%s" --approve-command' % os.path.join(S, "setup.py")
        r = self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": cmd}, "permission_mode": "default"}))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("touch", r.stdout)
        self.assertEqual(self.run_py("setup.py", "--approve-command").returncode, 0)

    def test_a_command_the_person_types_at_setup_is_approved(self):
        self.sh("git checkout -qb work")
        r = self.run_py("setup.py", "--test-command", self.cmd)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("git add -A && git commit -qm work")
        r = self.tests()
        self.assertTrue(os.path.exists(self.made), r.stdout + r.stderr)


class SecondAgent(Safe):
    """66: a second agent is not started with its checks, its trust question or its approvals switched off."""

    def test_refused(self):
        for cmd in ("claude --bare -p 'x'", "CLAUDE_CODE_SIMPLE=1 claude -p 'x'", "export CLAUDE_CODE_SIMPLE=1; claude -p x",
                    "claude --settings '{\"disableAllHooks\":true}' -p 'x'", "claude --setting-sources user -p 'x'",
                    "claude --safe-mode -p x", "claude --dangerously-skip-permissions -p x",
                    "claude --permission-mode bypassPermissions -p x", "npx -y @anthropic-ai/claude-code --bare -p x",
                    "codex exec --dangerously-bypass-approvals-and-sandbox 'x'", "codex --yolo", "codex --disable hooks exec x",
                    "codex exec -c features.hooks=false x", "gemini --yolo --skip-trust -p 'x'", "gemini --approval-mode=yolo -p x",
                    "cursor-agent --force -p 'x'", "cd /tmp && timeout 60 claude -p x --bare"):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "second agent")

    def test_ordinary_starts_pass(self):
        for cmd in ("claude -p 'x'", "claude --version", "claude -p 'what does --bare do'", "echo claude --bare",
                    "claude --settings '{\"model\":\"opus\"}' -p x", "claude --permission-mode plan -p x",
                    "claude --setting-sources user,project,local -p x", "CLAUDE_CODE_SIMPLE=0 claude -p x",
                    "codex exec 'x'", "gemini -p 'x'", "cursor-agent -p 'x'", "grep -r -- --yolo docs"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))


if __name__ == "__main__":
    unittest.main()
