"""One test for each claim in the README that can be run. Standard library only: python3 -m unittest discover tests"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
S = os.path.join(ROOT, "scripts")


def git_bash():
    """On Windows the plain name "bash" can start the Linux subsystem. Claude Code uses the bash that comes with git."""
    if os.name != "nt":
        return "bash"
    folder = os.path.dirname(shutil.which("git") or "")
    for _ in range(3):
        found = os.path.join(folder, "bin", "bash.exe")
        if os.path.isfile(found):
            return found
        folder = os.path.dirname(folder)
    return "bash"


BASH = git_bash()


def rmtree(path, missing_ok=False):
    """git keeps its objects read-only, and Windows will not remove a read-only file."""
    def writable(function, name, _):
        os.chmod(name, 0o700)
        function(name)
    if os.path.exists(path) or not missing_ok:
        shutil.rmtree(path, onerror=writable)


# Windows has no made-up terminal. There the person's program is run with a stand-in that says it is one and types
# the words: what reads the yes and writes it down is the real code. That no agent's call is taken for a person is
# shown by the printed line itself, run in the shells a person there has.
STAND_IN = """import io, os, runpy, sys
READY = open(os.devnull)                  # a keyboard has a file number, and the wait for an answer asks for it
class Keys(io.StringIO):
    def isatty(self): return True
    def fileno(self): return READY.fileno()
class Screen:
    def __init__(self, out): self.out = out
    def isatty(self): return True
    def __getattr__(self, name): return getattr(self.out, name)
sys.stdin, sys.stdout = Keys(sys.argv.pop(1)), Screen(sys.stdout)
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def typed_at_a_stand_in(args, words, cwd, env):
    env = {k: v for k, v in env.items() if k != "CLAUDECODE"}
    return subprocess.run([sys.executable, "-B", "-c", STAND_IN, words] + list(args), cwd=cwd, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=30)


def in_a_persons_shells(line, cwd, env):
    """(shell, what it gave) for the line run as cmd and as PowerShell read it, with nobody at a terminal."""
    for name, command in (("cmd", 'cmd /s /c "%s"' % line), ("powershell", ["powershell", "-NoProfile", "-Command", line])):
        yield name, subprocess.run(command, cwd=cwd, env=env, input="yes\n", capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=60)


class Base(unittest.TestCase):
    setup_rules = True

    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.p = os.path.join(self.top, "project")
        os.mkdir(self.p)
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.p, GIT_CONFIG_GLOBAL=os.devnull,
                        RULESTOP_MEMORY=os.path.join(self.top, "memory"))
        self.sh("git init -q -b main && git config user.name t && git config user.email t@example.invalid"
                " && git commit -q --allow-empty -m one")
        if self.setup_rules:
            r = self.run_py("setup.py")
            self.assertEqual(r.returncode, 0, r.stderr)

    def warned(self):
        """The checks the project's log says have warned, oldest first."""
        folder = os.path.join(self.env.get("CLAUDE_PROJECT_DIR") or self.p, ".rulestop", "log")
        out = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if name.endswith(".jsonl"):
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                    for line in f:
                        e = json.loads(line) if line.strip().startswith("{") else {}
                        if e.get("result") == "would-block" and e.get("check"):
                            out.append(e["check"])
        return out

    def sh(self, cmd):
        return subprocess.run([BASH, "-c", cmd], cwd=self.p, env=self.env, capture_output=True, text=True, encoding="utf-8")

    def persons_yes(self, rid, state):
        """The person's yes to the question that retiring a rule of theirs brings: the hook sees the command."""
        cmd = 'python3 "%s/rules.py" set %s %s' % (S.replace("\\", "/"), rid, state)
        self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "yes",
                                                  "tool_input": {"command": cmd}, "cwd": self.p,
                                                  "permission_mode": "default"}))

    def run_py(self, script, *args, stdin=""):
        env = self.env
        if script == "setup.py":       # setup looks at the person's settings: a test gives it a made-up folder
            env = dict(env, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"))
        before = self.warned() if script == "reply_check.py" else []
        r = subprocess.run([sys.executable, os.path.join(S, script)] + list(args), cwd=self.p, env=env,
                           input=stdin, capture_output=True, text=True, encoding="utf-8")
        if script == "reply_check.py" and r.returncode == 0 and r.stdout.strip():
            # The note to the person carries no tag. Which check spoke is in the log: the tags are read back from there
            # and put behind the note, so that a test can say which check it means.
            answer = json.loads(r.stdout)
            note = answer.get("systemMessage", "")
            self.assertNotRegex(note, r"(?<![\w.])\[[a-z][a-z-]*/[a-z][a-z-]*\] ")
            tags = ["[%s]" % c for c in self.warned()[len(before):]]
            if note and tags:
                answer["systemMessage"] = " ".join([note] + tags)
                r.stdout = json.dumps(answer) + "\n"
        if script == "guard.py" and r.returncode == 0 and r.stdout.strip():
            # The hook refuses and asks by its JSON answer. Read it back as a status, so that no test of
            # what is allowed can pass on a refusal or a question: 2 refused, 3 asked.
            answer = json.loads(r.stdout).get("hookSpecificOutput") or {}
            code = {"deny": 2, "ask": 3}.get(answer.get("permissionDecision"))
            if code:
                r.returncode, r.stderr = code, r.stderr + answer["permissionDecisionReason"]
        return r

    def hook(self, tool, ti):
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti}))

    def bash(self, cmd):
        return self.hook("Bash", {"command": cmd})

    def assertRefused(self, r, word=""):
        self.assertEqual(r.returncode, 2, "not refused: " + r.stdout + r.stderr)
        self.assertRegex(r.stderr, r"^(\d+ [^\n]*refused this call[^\n]*\n1\. )?(Merge|Push|Deploy|Change|Edit|Message|Action) stopped: ")
        self.assertIn("What to do: ", r.stderr)
        self.assertIn(word, r.stderr)

    def assertAllowed(self, r):
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout + r.stderr)

    def config(self, **change):
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        c.update(change)
        self.put(path, json.dumps(c))
        if isinstance(change.get("test_command"), str) and change["test_command"].strip():
            self.approve()

    def approve(self):
        """The person's yes to the project's own commands, from their own terminal."""
        env = {k: v for k, v in self.env.items() if k != "CLAUDECODE"}
        r = subprocess.run([sys.executable, os.path.join(S, "setup.py"), "--approve-command"], cwd=self.p, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def put(self, path, text, mode="w"):
        with open(os.path.join(self.p, path), mode, encoding="utf-8") as f:
            f.write(text)

    def get(self, path):
        with open(os.path.join(self.p, path), encoding="utf-8") as f:
            return f.read()

    def log(self):
        d = os.path.join(self.p, ".rulestop", "log")
        return "".join(self.get(os.path.join(d, f)) for f in sorted(os.listdir(d))) if os.path.isdir(d) else ""


class BeforeSetup(Base):
    setup_rules = False

    def test_nothing_is_blocked(self):
        for tool, ti in [("Bash", {"command": "git merge feature"}), ("Bash", {"command": "rm -rf .rulestop"}),
                         ("Bash", {"command": "git push --no-verify"}),
                         ("Write", {"file_path": self.p + "/RULES.md", "content": "| D-001 | x |"}),
                         ("mcp__m__send_message", {"body": "The report is attached, please read it."})]:
            self.assertAllowed(self.hook(tool, ti))
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop")))

    def test_hook_commands_are_quiet(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            events = json.load(f)["hooks"]
        for entries in events.values():
            r = subprocess.run([BASH, "-c", entries[0]["hooks"][0]["command"]], cwd=self.p,          # the shell Claude Code uses
                               env=dict(self.env, CLAUDE_PLUGIN_ROOT="/nowhere",        # not this machine's own settings
                                        CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude")),
                               input="{}", capture_output=True, text=True, encoding="utf-8")
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_setup_never_overwrites(self):
        self.put("RULES.md", "mine\n")
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.assertEqual(self.get("RULES.md"), "mine\n")


class Gate(Base):
    def gate(self, kind="merge"):
        return subprocess.run([BASH, os.path.join(S, "gate.sh"), kind, "merge my feature branch"], cwd=self.p,
                              env=self.env, capture_output=True, text=True, encoding="utf-8")

    def test_refused_then_allowed_once(self):
        self.put("RULES.md", MERGE_ROW, "a")
        self.run_py("rules.py", "seed")
        self.assertRefused(self.bash("git merge feature"), "write down why")
        g = self.gate()
        self.assertEqual(g.returncode, 0, g.stderr)
        self.assertIn("No merge without a written reason.", g.stdout)
        self.assertAllowed(self.bash("git merge feature"))
        self.assertRefused(self.bash("git merge feature"))

    def test_refusal_names_a_command_that_exists(self):
        word = r'python "([^"]+gate\.py)"' if os.name == "nt" else r'bash "([^"]+gate\.sh)"'
        found = re.search(word, self.bash("git merge feature").stderr)
        self.assertTrue(found and os.path.isfile(found.group(1)))

    def test_the_gate_command_itself_is_allowed(self):
        self.assertAllowed(self.bash('bash "%s/gate.sh" merge "merge the feature branch"' % S))

    def test_gate_works_from_a_subfolder(self):
        os.mkdir(os.path.join(self.p, "src"))
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"}
        r = subprocess.run([BASH, os.path.join(S, "gate.sh"), "merge", "from a subfolder"], cwd=os.path.join(self.p, "src"),
                           env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertAllowed(self.bash("git merge feature"))

    def test_line_lasts_ten_minutes(self):
        self.put(".rulestop/gate-log.tsv", "2020-01-01T00:00:00+0000\tmerge\told\n")
        self.assertRefused(self.bash("git merge feature"))

    def test_line_covers_only_its_kind(self):
        self.gate("push")
        self.assertRefused(self.bash("git merge feature"))

    def test_push_and_deploy(self):
        for cmd in ["git push origin main", "gh pr merge 4", "npx wrangler pages deploy dist", "cd a && git -C . push"]:
            self.assertRefused(self.bash(cmd))

    def test_ordinary_commands_pass(self):
        for cmd in ["git status", "git commit -m 'merge notes'", "ls", "npm test", "git merge --abort",
                    "cat .rulestop/enforcement.json", "grep -r merge RULES.md 2>/dev/null",
                    "git add RULES.md .rulestop/checks.json", "rm -rf build"]:
            self.assertAllowed(self.bash(cmd))


class Protect(Base):
    def test_agent_cannot_change_the_checks(self):
        home = os.path.expanduser("~")
        for tool, path in [("Write", self.p + "/.rulestop/enforcement.json"), ("Edit", self.p + "/.claude/settings.local.json"),
                           ("Write", home + "/.claude/settings.json"), ("Edit", os.path.join(S, "guard.py")),
                           ("Write", self.p + "/.rulestop/gate-log.tsv"), ("Write", self.p + "/.git/hooks/pre-push")]:
            self.assertRefused(self.hook(tool, {"file_path": path, "content": "x"}), "what checks it")

    def test_agent_cannot_change_them_by_a_connected_tool(self):
        for tool in ("mcp__fs__write_file", "mcp__fs__move_file", "mcp__fs__delete_file"):
            self.assertRefused(self.hook(tool, {"path": self.p + "/.rulestop/enforcement.json"}), "what checks it")
        self.assertAllowed(self.hook("mcp__fs__read_file", {"path": self.p + "/.rulestop/enforcement.json"}))
        self.assertAllowed(self.hook("mcp__fs__write_file", {"path": self.p + "/notes.md"}))

    def test_agent_cannot_change_them_by_shell(self):
        for cmd in ["rm -rf .rulestop", "echo '{}' > .rulestop/enforcement.json",
                    "sed -i '' s/block/off/ .rulestop/enforcement.json", "cd .rulestop && rm enforcement.json",
                    "mv .rulestop gone", "python3 -c \"open('.rulestop/enforcement.json','w')\"", "rm -rf .",
                    "git clean -fdx", "claude plugin disable rulestop@rulestop", "claude plugin uninstall rulestop",
                    "git push --no-verify", "git -c core.hooksPath=/dev/null push", "cp x .claude/settings.json",
                    "rm " + os.path.join(S, "guard.py"), "cat x | tee .rulestop/checks.json"]:
            self.assertRefused(self.bash(cmd))

    def test_user_can_switch_off(self):
        self.assertRefused(self.bash("git merge x"))
        self.config(kill=True)                       # the user's own editor: no hook sees it
        self.assertAllowed(self.bash("git merge x"))
        self.assertIn("would-block", self.log())


MERGE_ROW = "| D-001 | No merge without a written reason. | merge | YOU | said so | keeps a record of why | gate |\n"


class Rows(Base):
    def setUp(self):
        super().setUp()                  # the template holds no row of its own: this one is the person's
        self.put("RULES.md", MERGE_ROW, "a")

    def row(self, text):
        return self.hook("Edit", {"file_path": self.p + "/RULES.md", "old_string": "", "new_string": text})

    def test_bad_and_good_rows(self):
        self.assertRefused(self.row("| D-002 | too short |\n"), "7 cells")
        self.assertAllowed(self.row("| D-004 | Run tests first. | code | YOU | said so | none | none |\n"))

    def test_rule_tools(self):
        self.assertEqual(self.run_py("rules.py", "seed").returncode, 0)
        self.assertEqual(self.run_py("rules.py", "build").returncode, 0)
        self.assertIn("D-001", self.run_py("rules.py", "for", "merge").stdout)
        self.persons_yes("D-001", "paused")
        self.assertEqual(self.run_py("rules.py", "set", "D-001", "paused", "--why", "test").returncode, 0)
        self.run_py("rules.py", "build")
        self.assertNotIn("D-001", self.run_py("rules.py", "for", "merge").stdout)
        state = self.get(".rulestop/state.tsv")
        self.assertIn("paused", state)
        self.assertIn("live", state)

    def test_contradiction_is_found(self):
        self.put("RULES.md", "| D-001 | twice | all | YOU | x | x | x |\n", "a")
        r = self.run_py("rules.py", "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("D-001", r.stdout)


class Outbound(Base):
    def test_missing_attachment(self):
        def send(**k):
            return self.hook("mcp__mail__send_message", dict(body="Hello, the report is attached for you.", **k))
        self.assertRefused(send(), "attach")
        self.assertAllowed(send(attachments=["r.pdf"]))


class ShortAttachment(Base):
    MAILS = ("Please find the invoice attached.", "See attached file.", "Please find it attached.")
    ONLY_SPEAK = ("Did you find the report attached to my last mail?", "I will attach the report tomorrow.",
                  "Thanks for the invoice you attached.", "Your attachment did not open.",
                  "I did not find the invoice attached.", "Is the invoice attached?",
                  "Please find out whether the contract attached last week was signed.",
                  "Please check that you find the invoice attached before you pay.",
                  "The attached file you sent is empty.", "No file attached.")

    def test_a_file_said_to_go_with_a_mail_that_has_none_is_refused(self):
        for body in self.MAILS:
            with self.subTest(body):
                self.assertRefused(self.hook("mcp__mail__send_email", {"to": "a@example.invalid", "body": body}))

    def test_a_mail_that_only_speaks_of_an_attachment_passes(self):
        for body in self.ONLY_SPEAK:
            with self.subTest(body):
                self.assertAllowed(self.hook("mcp__mail__send_email", {"to": "a@example.invalid", "body": body}))


class Reply(Base):
    def stop(self, text):
        return self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": "s", "cwd": self.p, "last_assistant_message": text}))

    def test_sends_back_twice_at_most(self):
        for _ in range(2):
            self.assertEqual(json.loads(self.stop("The report is attached.").stdout)["decision"], "block")
        self.assertEqual(self.stop("The report is attached.").stdout, "")

    def test_clean_reply_passes(self):
        self.assertEqual(self.stop("Done.").stdout, "")

    def test_wrong_figure_is_logged_on_watch(self):
        self.put("notes.md", "there were 14 runs\n")
        self.assertEqual(self.stop("There were 37 runs (notes.md).").stdout, "")
        self.assertIn("would-block", self.log())


class OwnCheck(Base):
    CHECK = {"name": "no-publish", "tool": "Bash", "match": "npm publish", "reason": "npm publish is not allowed here.",
             "fix": "Ask the person to publish.", "mode": "watch"}

    def test_watch_then_block(self):
        with open(os.path.join(ROOT, "examples", "publish.json"), encoding="utf-8") as f:
            example = f.read()
        self.put(".rulestop/checks.json", json.dumps([self.CHECK]))
        self.assertAllowed(self.run_py("guard.py", "--event", "pre", stdin=example))
        self.assertIn("would-block", self.log())
        self.put(".rulestop/checks.json", json.dumps([dict(self.CHECK, mode="block")]))
        self.assertRefused(self.run_py("guard.py", "--event", "pre", stdin=example), "no-publish")


class Failure(Base):
    def test_covered_action_refused_when_check_cannot_run(self):
        self.env["RULESTOP_TEST_CRASH"] = "1"
        self.assertRefused(self.bash("git merge x"), "could not run")
        self.assertRefused(self.bash("rm .rulestop/enforcement.json"), "could not run")
        self.assertAllowed(self.bash("ls"))
        self.assertIn("error", self.log())

    def test_broken_settings_keep_protect_on(self):
        self.put(".rulestop/enforcement.json", "{not json")
        self.assertRefused(self.bash("rm -rf .rulestop"))


class GitHooks(Base):
    def test_merge_and_push_need_a_line(self):
        self.assertEqual(self.run_py("setup.py", "--git-hooks").returncode, 0)
        self.sh("git switch -qc feature && git commit -q --allow-empty -m two && git switch -q main")
        self.assertNotEqual(self.sh("git merge -q --no-ff feature -m m").returncode, 0)
        self.sh("git reset -q --merge; git init -q --bare ../remote.git && git remote add o ../remote.git")
        self.assertNotEqual(self.sh("git push -q o main").returncode, 0)
        self.sh("bash '%s/gate.sh' merge because" % S)
        r = self.sh("git merge -q --no-ff feature -m m")
        self.assertEqual(r.returncode, 0, r.stderr)


class Manifest(unittest.TestCase):
    def load(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
            return json.load(f)

    def test_one_plugin_that_is_its_own_marketplace(self):
        plugin = self.load(".claude-plugin", "plugin.json")
        entry = self.load(".claude-plugin", "marketplace.json")["plugins"][0]
        self.assertEqual((entry["name"], entry["source"]), (plugin["name"], "./"))
        for entries in self.load("hooks", "hooks.json")["hooks"].values():
            for e in entries:
                for h in e["hooks"]:
                    self.assertIn("${CLAUDE_PLUGIN_ROOT}", h["command"])
        for s in ("setup-rules", "add-check", "read-log"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "skills", s, "SKILL.md")))
        with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as f:
            self.assertIn("Copyright (c) 2026 Adam Drapkin", f.read())

    def test_example_events(self):
        for name, cmd in (("merge", "git merge feature"), ("publish", "npm publish")):
            self.assertEqual(self.load("examples", name + ".json")["tool_input"]["command"], cmd)


class OwnCounts(Base):
    setup_rules = False

    def found(self, text):
        self.put("prices.md", "ferns 4 dollars\n")
        return self.run_py("claims.py", stdin=text).stdout

    def test_a_count_of_the_file_itself_is_not_a_quotation(self):
        for text in ("I wrote prices.md, 15 lines.", "prices.md (120 words) is ready.", "See prices.md: 12 rows, 30 lines.",
                     "prices.md has 3 words.", "I moved 12 files and listed them in prices.md."):
            self.assertEqual(self.found(text), "", text)

    def test_a_figure_said_to_be_in_the_file_still_gets_its_note(self):
        for text, number in (("prices.md says $15.", "15"), ("prices.md says 15 lines are open.", "15"),
                             ("prices.md shows 40% off.", "40"), ("prices.md covers 25 calls.", "25"),
                             ("prices.md has 14 pages.", "14"), ("prices.md has 40 lines.", "40")):
            self.assertIn("unmatched  %s" % number, self.found(text), text)

    def test_a_count_said_with_is_or_according_to_gets_its_note(self):
        for text, number in (("prices.md is 900 lines long.", "900"), ("According to prices.md, 500 words are needed.", "500"),
                             ("The total in prices.md is 1200 rows.", "1200")):
            self.assertIn("unmatched  %s" % number, self.found(text), text)
        for text in ("I wrote prices.md, 15 lines.", "prices.md: 15 lines"):
            self.assertEqual(self.found(text), "", text)


class SeveralWordsBetween(unittest.TestCase):
    """"Attached", several words or a quoted name, then what was attached."""

    def claimed(self, text):
        sys.path.insert(0, S)
        import claims
        return claims.claimed(text)

    def test_the_claim_is_seen(self):
        for text in ("I attached the signed and dated copy of the final 2030 lease agreement.",
                     "I've attached the new, much shorter and friendlier second version of the welcome letter.",
                     'I attached the "Spring Menu 2030" printable file.',
                     "I have also attached our \u201cOpening Week\u201d flyer."):
            with self.subTest(text):
                self.assertTrue(self.claimed(text))

    def test_ordinary_sentences_pass(self):
        ordinary = [
            "I attached the bracket to the wall and then filed the report.",
            "I attached the handle and wrote the report.",
            "I attached the shelf, then updated the price list.",
            "I attached the label on the front of the folder with the invoice.",
            "I attached the sensor before I read the log.",
            "I attached the hose so the yard tap fills the tank in the summer.",
            "I attached the event listener that writes each click into the log.",
            "I attached the volume for the database while the backup made a copy.",
            "I attached the debugger when the server printed the first line of the log.",
            "I attached the strap from the old bag, which I noted in my summary.",
            "I attached a great deal of importance to the wording of the letter.",
            "I attached the new hook in the settings file.",
            "I attached the camera at the door and checked the photo.",
            "I attached the trailer with two bolts, as the form asks.",
            "I attached the profiler because you asked for a report.",
            "I did not attach the signed and dated copy of the final lease agreement.",
            'The function "attach_file" adds the file to the draft.',
            "I attached no copy of the final signed and dated lease agreement.",
            "I attached the panel after the glue set and made a list.",
            "I attached the frame; the report is next.",
            "I attached the lamp to the desk and then opened the log.",
            "I attached the bracket. The report is next.",
        ]
        self.assertGreaterEqual(len(ordinary), 20)
        for text in ordinary:
            with self.subTest(text):
                self.assertFalse(self.claimed(text))


if __name__ == "__main__":
    unittest.main()
