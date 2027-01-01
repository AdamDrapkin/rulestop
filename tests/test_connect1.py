"""What connect.py writes into a file git keeps: it works for a colleague and after a move, and is the same everywhere."""
import json, os, re, shutil, subprocess, sys, unittest

from test_claims import ROOT, S, Base, BASH, rmtree
from test_adapters import FILES, Tools, recorded

PRE = {"codex": lambda c: c["hooks"]["PreToolUse"][0]["hooks"][0]["command"],
       "cursor": lambda c: c["hooks"]["beforeShellExecution"][0]["command"],
       "gemini": lambda c: c["hooks"]["BeforeTool"][0]["hooks"][0]["command"],
       "grok": lambda c: c["hooks"]["PreToolUse"][0]["hooks"][0]["command"],
       "copilot": lambda c: c["hooks"]["PreToolUse"][0]["bash"],
       "antigravity": lambda c: c["rulestop"]["PreToolUse"][0]["hooks"][0]["command"]}


def call(tool, folder, cmd):
    if tool == "codex":
        return dict(recorded("codex-bash"), cwd=folder, tool_input={"command": cmd})
    if tool == "cursor":
        return dict(recorded("cursor-shell"), cwd=folder, workspace_roots=[folder], command=cmd)
    if tool == "gemini":
        d = recorded("gemini-shell")
        d["tool_input"]["command"], d["cwd"] = cmd, folder
    elif tool == "grok":
        d = recorded("grok-shell")
        d["toolInput"]["command"], d["cwd"] = cmd, folder
    elif tool == "copilot":
        d = recorded("copilot-shell")
        d["tool_input"]["command"], d["cwd"] = cmd, folder
    else:
        d = recorded("antigravity-command")
        d["toolCall"]["args"].update(CommandLine=cmd, Cwd=folder)
    return d


class Started(Tools, Base):
    """The line as a tool would start it: from a folder of the project, with no path of ours in the environment."""

    def line(self, tool, folder):
        with open(os.path.join(folder, FILES[tool]), encoding="utf-8") as f:
            return PRE[tool](json.load(f))

    def started(self, tool, folder, cmd, cwd=None):
        env = dict(self.env, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"))
        del env["CLAUDE_PROJECT_DIR"]
        return subprocess.run([BASH, "-c", self.line(tool, folder)], cwd=cwd or folder, env=env,
                              input=json.dumps(call(tool, cwd or folder, cmd)), capture_output=True, text=True)

    def refused(self, tool, r):
        """The reason, from the answer or from the refusing exit status; None when it passed."""
        if r.returncode == 2:
            return r.stderr or "exit 2"
        return self.answer(r, tool)

    def connected(self):
        for tool in FILES:
            self.assertEqual(self.connect(tool).returncode, 0)
        r = self.sh("git add -A && git commit -q -m connect")
        self.assertEqual(r.returncode, 0, r.stderr)

    def clone(self):
        other = os.path.join(self.top, "second")
        r = self.sh('git clone -q . "%s"' % other.replace("\\", "/"))
        self.assertEqual(r.returncode, 0, r.stderr)
        return other


class Line(Started):
    def test_the_kept_files_name_no_path_of_one_computer(self):
        self.connected()
        kept = self.sh("git ls-files").stdout.split()
        self.assertIn(FILES["codex"], kept)
        for name in kept:
            text = self.get(name).replace("\\", "/")
            for mine in (self.top, ROOT, sys.executable):
                self.assertNotIn(mine.replace("\\", "/"), text, name)

    def test_a_clone_is_checked_once_the_person_connects_it_and_the_files_stay_the_same(self):
        self.connected()
        other = self.clone()
        for tool in FILES:      # nothing is known of this computer yet: an action is refused, and says what to do
            why = self.refused(tool, self.started(tool, other, "ls"))
            self.assertIn("connect.py", why or "", tool)
        env = dict(self.env, CLAUDE_PROJECT_DIR=other)
        for tool in FILES:
            r = subprocess.run([sys.executable, os.path.join(S, "connect.py"), tool, "--project", other], env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        changed = subprocess.run([BASH, "-c", "git status --porcelain"], cwd=other, capture_output=True, text=True).stdout
        self.assertEqual(changed, "")
        for tool in FILES:
            self.assertIsNone(self.refused(tool, self.started(tool, other, "ls")), tool)
            self.assertIn("Merge stopped", self.refused(tool, self.started(tool, other, "git merge feature")) or "", tool)

    def test_a_clone_checked_out_with_windows_line_ends_stays_the_same_too(self):
        # as Git for Windows sets it up
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.autocrlf", GIT_CONFIG_VALUE_0="true")
        self.connected()
        other = self.clone()
        for tool in FILES:
            r = subprocess.run([sys.executable, os.path.join(S, "connect.py"), tool, "--project", other],
                               env=dict(self.env, CLAUDE_PROJECT_DIR=other), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        changed = subprocess.run([BASH, "-c", "git status --porcelain"], cwd=other, env=self.env, capture_output=True,
                                 text=True).stdout
        self.assertEqual(changed, "")

    def test_a_colleague_with_rulestop_elsewhere_writes_the_same_bytes(self):
        self.connected()
        elsewhere = os.path.join(self.top, "their rulestop")
        for part in ("scripts", "packs", "templates"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(elsewhere, part))
        for tool in FILES:
            r = subprocess.run([sys.executable, os.path.join(elsewhere, "scripts", "connect.py"), tool], cwd=self.p,
                               env=self.env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.sh("git status --porcelain").stdout, "")

    def test_after_a_move_the_checks_watch_the_new_folder(self):
        self.connected()
        moved = os.path.join(self.top, "moved")
        os.rename(self.p, moved)
        self.p = moved
        self.env["CLAUDE_PROJECT_DIR"] = moved
        for tool in FILES:
            self.assertIn("stopped", self.refused(tool, self.started(tool, moved, "rm RULES.md")) or "", tool)
            self.assertIsNone(self.refused(tool, self.started(tool, moved, "ls")), tool)
        self.assertNotIn("project", os.listdir(self.top))

    def test_a_session_in_a_subfolder_is_checked(self):
        self.connected()
        sub = os.path.join(self.p, "src")
        os.mkdir(sub)
        for tool in FILES:
            why = self.refused(tool, self.started(tool, self.p, "git merge feature", cwd=sub))
            self.assertIn("Merge stopped", why or "", tool)

    def test_a_project_in_a_subfolder_of_a_repository(self):
        inner = os.path.join(self.p, "app one")
        os.mkdir(inner)
        r = subprocess.run([sys.executable, os.path.join(S, "connect.py"), "codex", "--project", inner],
                           env=dict(self.env, CLAUDE_PROJECT_DIR=inner), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Merge stopped", self.refused("codex", self.started("codex", inner, "git merge feature")) or "")

    def test_when_rulestop_is_gone_an_action_is_refused_and_a_reply_is_not_held(self):
        self.connected()
        os.remove(os.path.join(self.p, ".rulestop", "state", "connect-here"))
        for tool in FILES:
            self.assertIn("connect.py", self.refused(tool, self.started(tool, self.p, "ls")) or "", tool)
        with open(os.path.join(self.p, FILES["codex"]), encoding="utf-8") as f:
            stop = json.load(f)["hooks"]["Stop"][0]["hooks"][0]["command"]
        r = subprocess.run([BASH, "-c", stop], cwd=self.p, input="{}", capture_output=True, text=True,
                           env=dict(self.env, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude")))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_removing_the_last_tool_removes_what_it_needed(self):
        self.connected()
        for tool in FILES:
            self.assertEqual(self.connect(tool, "--remove").returncode, 0)
            left = os.path.exists(os.path.join(self.p, ".rulestop", "adapt.py.sh"))
            self.assertEqual(left, tool != list(FILES)[-1], tool)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "state", "connect-here")))


def outside_quotes(line):
    return re.sub(r'"[^"]*"', '""', line)


class Windows(Started):
    """The text of each tool's line as Windows would read it. Nothing here runs on Windows."""

    def windows_lines(self):
        self.connected()
        d = {tool: json.loads(self.get(path)) for tool, path in FILES.items()}
        codex = {e: d["codex"]["hooks"][e][0]["hooks"][0]["commandWindows"] for e in d["codex"]["hooks"]}
        copilot = {e: d["copilot"]["hooks"][e][0]["powershell"] for e in d["copilot"]["hooks"]}
        powershell = list(codex.values()) + list(copilot.values()) + [self.line(t, self.p) for t in ("cursor", "gemini", "grok")]
        self.copilot_lines = list(copilot.values())
        return powershell, self.line("antigravity", self.p)

    def test_no_line_starts_with_a_quote_or_uses_what_old_powershell_cannot_read(self):
        powershell, antigravity = self.windows_lines()
        for line in powershell + [antigravity]:
            bare = outside_quotes(line)
            self.assertRegex(line, r'^(try \{ )?git ', line)
            self.assertNotIn("||", bare, line)
            self.assertNotIn("&&", bare, line)
            self.assertNotIn("\n", line)
        for line in self.copilot_lines:                  # the others refuse by their answer: tests/test_connect3.py
            self.assertIn("exit $LASTEXITCODE", line)
        self.assertNotIn(";", outside_quotes(antigravity))       # cmd.exe does not end a command there
        self.assertNotIn("$", antigravity)
        self.assertNotIn("%", antigravity)

    def test_the_starter_keeps_unix_line_ends_in_a_windows_checkout(self):
        self.connected()
        out = self.sh("git check-attr eol -- .rulestop/adapt.py.sh").stdout
        self.assertTrue(out.strip().endswith("eol: lf"), out)
        for tool in FILES:
            self.connect(tool, "--remove")
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", ".gitattributes")))

    def test_without_the_starter_an_action_is_still_refused(self):
        self.connected()
        os.remove(os.path.join(self.p, ".rulestop", "adapt.py.sh"))
        for tool in FILES:
            self.assertIsNotNone(self.refused(tool, self.started(tool, self.p, "ls")), tool)

    def test_codex_is_refused_by_its_answer_not_by_the_exit_status(self):
        self.connected()
        os.remove(os.path.join(self.p, ".rulestop", "state", "connect-here"))
        r = self.started("codex", self.p, "ls")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("connect.py", self.answer(r, "codex") or "")


class Stalled(Tools, Base):
    """A check that stalls or cannot start stops the action, in Claude Code and in Codex: both take "onFailure"."""

    def hooks_in(self, *parts):
        with open(os.path.join(*parts), encoding="utf-8") as f:
            events = json.load(f)["hooks"]
        return {name: [h for group in entries for h in group["hooks"]] for name, entries in events.items()}

    def test_every_hook_before_an_action_blocks_on_failure(self):
        for name, event in (("hooks.json", "PreToolUse"), ("skill.json", "PreSkillShellCommand"), ("codex.json", "PreToolUse")):
            hooks = self.hooks_in(ROOT, "hooks", name)[event]
            self.assertTrue(hooks)
            for h in hooks:
                self.assertEqual(h.get("onFailure"), "block", (name, h["command"][:60]))
        self.connect("codex")
        for h in self.hooks_in(self.p, FILES["codex"])["PreToolUse"]:
            self.assertEqual(h.get("onFailure"), "block")

    def test_nothing_else_takes_the_word(self):
        """On Stop it has no effect (the maker's page), and after an action there is nothing left to stop."""
        for name in ("hooks.json", "codex.json"):
            for event, hooks in self.hooks_in(ROOT, "hooks", name).items():
                if not event.startswith("Pre"):
                    self.assertFalse([h for h in hooks if "onFailure" in h], (name, event))


class Copilot(Tools, Base):
    """Copilot CLI hands a connected tool over as server-tool: the server is found in its own list of servers."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.top, "copilot")
        os.makedirs(self.home)
        os.makedirs(os.path.join(self.p, ".github"))
        self.env["COPILOT_HOME"] = self.home
        with open(os.path.join(self.home, "mcp-config.json"), "w", encoding="utf-8") as f:
            json.dump({"mcpServers": {"tracker": {}, "My Notes": {}}}, f)
        self.put(os.path.join(self.p, ".mcp.json"), '{\n  // the team\'s own\n  "mcpServers": {"github": {"url": "https://a//b",},}\n}\n')
        self.put(os.path.join(self.p, ".github", "mcp.json"), '{"mcpServers": {"hub-two": {}}}')

    def used(self, name, args=None):
        d = recorded("copilot-shell")
        d.update(cwd=self.p, tool_name=name, tool_input=args or {"owner": "a", "repo": "b"})
        return self.answer(self.adapt("copilot", "pre", d), "copilot")

    def test_a_read_passes(self):
        for name in ("github-list_issues", "github-mcp-server-list_issues", "tracker-get_ticket", "My-Notes-search_notes",
                     "My Notes-search_notes", "hub-two-list_repos"):
            self.assertIsNone(self.used(name), name)

    def test_a_merge_asks_for_a_reason(self):
        for name in ("github-merge_pull_request", "github-mcp-server-merge_pull_request", "hub-two-merge_pull_request"):
            self.assertIn("Merge stopped", self.used(name) or "", name)
        self.assertEqual(self.sh('bash "%s" merge "merge it, the person asked"' % os.path.join(S, "gate.sh").replace("\\", "/")).returncode, 0)
        self.assertIsNone(self.used("github-merge_pull_request"))

    def test_a_server_that_is_in_no_list_is_still_refused(self):
        for name in ("mystery-read_file", "tracker", "tracker-"):
            self.assertIn("could not read", self.used(name) or "", name)


class Removal(Started):
    """Removing Rulestop takes the other tools' hooks away first: left behind, they would refuse every action."""

    def left(self):
        return [p for p in FILES.values() if os.path.exists(os.path.join(self.p, p)) and "adapt.py" in self.get(p)]

    def test_forget_takes_the_other_tools_hooks_out_and_keeps_theirs(self):
        other = {"version": 1, "hooks": {"stop": [{"command": "mine.sh"}]}}
        os.makedirs(os.path.join(self.p, ".cursor"))
        self.put(FILES["cursor"], json.dumps(other))
        self.connected()
        r = self.run_py("setup.py", "--forget")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.left(), [])
        self.assertIn(FILES["codex"], r.stdout)
        self.assertEqual(json.loads(self.get(FILES["cursor"])), other)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "adapt.py.sh")))

    def test_it_still_unsticks_a_project_whose_folder_of_settings_is_gone(self):
        self.connected()
        rmtree(os.path.join(self.p, ".rulestop"))
        r = self.run_py("setup.py", "--forget")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.left(), [])

    def test_a_file_that_cannot_be_read_is_named_and_the_rest_still_goes(self):
        self.connected()
        self.put(FILES["codex"], '{ "command": "sh .rulestop/adapt.py.sh", broken')
        r = self.run_py("setup.py", "--forget")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("still holds", r.stdout)
        self.assertEqual(self.left(), [FILES["codex"]])
        self.assertTrue(os.path.exists(os.path.join(self.p, ".rulestop", "adapt.py.sh")))

    def test_the_page_says_it_first(self):
        with open(os.path.join(ROOT, "docs", "turn-off.md"), encoding="utf-8") as f:
            part = f.read().split("## Remove it")[1].split("\n## ")[0]
        self.assertIn("connect.py", part)
        self.assertLess(part.index("connect.py"), part.index(".rulestop/"))


class Doctor(Started):
    """The doctor lists each connected tool, its file and when a check last ran there."""

    def doctor(self):
        r = self.run_py("doctor.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return {name: l for l in r.stdout.splitlines() for name, f in FILES.items() if f in l}, r.stdout

    def test_none_connected(self):
        lines, out = self.doctor()
        self.assertEqual(lines, {})
        self.assertIn("Other tools: none connected", out)

    def test_each_connected_tool_with_its_file_and_last_run(self):
        self.connect("codex")
        self.connect("gemini")
        lines, out = self.doctor()
        self.assertEqual(sorted(lines), ["codex", "gemini"])
        for l in lines.values():
            self.assertIn("not yet tried", l)
        self.assertIsNone(self.refused("gemini", self.started("gemini", self.p, "ls")))
        lines, out = self.doctor()
        self.assertRegex(lines["gemini"], r"last ran there on \d{4}-\d\d-\d\d \d\d:\d\d")
        self.assertIn("not yet tried", lines["codex"])

    def test_it_says_when_this_computer_is_not_connected_and_when_the_line_is_an_old_one(self):
        self.connect("gemini")
        os.remove(os.path.join(self.p, ".rulestop", "state", "connect-here"))
        self.assertIn("connect.py gemini", self.doctor()[0]["gemini"])
        os.makedirs(os.path.join(self.p, ".codex"))
        self.put(os.path.join(self.p, FILES["codex"]), json.dumps({"hooks": {"PreToolUse": [{"hooks": [
            {"type": "command", "command": "/usr/bin/python3 -B /x/rulestop/scripts/adapt.py codex pre --project /x || exit 2"}]}]}}))
        self.assertIn("older line", self.doctor()[0]["codex"])


if __name__ == "__main__":
    unittest.main()
