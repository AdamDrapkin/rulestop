"""One right connection for each of the six tools. The commands below are test data handed to the check as text."""
import io, json, os, re, shutil, subprocess, sys, time, unittest

from test_claims import ROOT, S, Base, BASH, in_a_persons_shells, typed_at_a_stand_in
from test_adapters import FILES, Tools, recorded

sys.path.insert(0, S)

# an ordinary command in each tool's own input form, and the event that carries it
EVENT = {"codex": ("pre", "codex-bash"), "cursor": ("pre-shell", "cursor-shell"), "antigravity": ("pre", "antigravity-command"),
         "gemini": ("pre", "gemini-shell"), "grok": ("pre", "grok-shell"), "copilot": ("pre", "copilot-shell")}


class OneFileEach(unittest.TestCase):
    def test_each_tool_has_its_own_file_with_its_events_names_answers_and_settings(self):
        import adapters, connect
        self.assertEqual(sorted(adapters.TOOLS), sorted(FILES))
        for tool, mod in adapters.TOOLS.items():
            with self.subTest(tool):
                self.assertEqual(os.path.basename(mod.__file__), tool + ".py")
                self.assertEqual(mod.FILE, FILES[tool])
                self.assertEqual(connect.FILES[tool], FILES[tool])
                for name in ("AFTER", "calls", "after_calls", "answer", "hooks", "reply", "start"):
                    self.assertTrue(hasattr(mod, name), name)


if __name__ == "__main__":
    unittest.main()


class Asked(Tools, Base):
    """With "ask" set, a tool whose hook can ask gets a question; Codex gets the line the person runs."""

    def said(self, tool, cmd, event=None, d=None):
        ev, name = EVENT[tool]
        d = d or recorded(name)
        if tool == "antigravity":
            d["toolCall"]["args"]["CommandLine"] = cmd
        elif tool == "cursor":
            d["command"] = cmd
        elif tool == "grok":
            d["toolInput"] = {"command": cmd}
        else:
            d["tool_input"] = {"command": cmd}
        d.update(cwd=self.p, workspace_roots=[self.p], workspacePaths=[self.p])
        r = self.adapt(tool, event or ev, d)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout or "{}")

    ASK = {"grok": lambda o: o["decision"] == "ask" and o["reason"],
           "gemini": lambda o: o["decision"] == "ask" and o["systemMessage"],
           "antigravity": lambda o: o["decision"] == "force_ask" and o["reason"],
           "copilot": lambda o: o["permissionDecision"] == "ask" and o["permissionDecisionReason"],
           "cursor": lambda o: o["permission"] == "ask" and o["user_message"]}

    def test_an_ask_stays_an_ask_where_the_hook_can_ask(self):
        self.config(ask=True, gate=[])
        for tool, form in self.ASK.items():
            with self.subTest(tool):
                out = self.said(tool, "git push origin main")
                self.assertIn("would push", form(out) or "", out)
                self.assertNotIn(self.said(tool, "git status").get("permission", "allow"), ("ask", "deny"))
                self.assertNotIn("ask", json.dumps(self.said(tool, "git status")))

    def test_a_cursor_connected_tool_is_asked_and_a_file_write_it_cannot_ask_about_is_refused(self):
        import adapters
        out = adapters.TOOLS["cursor"].ask("Rulestop asks you: x", "pre-mcp", [], self.p)
        self.assertEqual(out["permission"], "ask")
        out = adapters.TOOLS["cursor"].ask("Rulestop asks you: x", "pre-tool", [], self.p)
        self.assertEqual(out["permission"], "deny")
        self.assertIn("cannot ask", out["agent_message"])

    def test_a_refusal_wins_over_a_question(self):
        code = ("import sys; sys.path.insert(0, %r); import adapt\n"
                "class R:\n"
                "    returncode, stderr = 0, ''\n"
                "    def __init__(s, d): s.stdout = '{\"hookSpecificOutput\": {\"permissionDecision\": \"%%s\", \"permissionDecisionReason\": \"%%s\"}}' %% (d, d)\n"
                "said = iter(['ask', 'deny'])\n"
                "adapt.run = lambda *a, **k: R(next(said))\n"
                "adapt.adapters.gemini.calls = lambda *a: [('Read', {}), ('Read', {})]\n"
                "adapt.main(['gemini', 'pre'])") % S
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env,
                           input=json.dumps(dict(recorded("gemini-shell"), cwd=self.p)), capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)["decision"], "deny", r.stdout + r.stderr)

    def codex(self, cmd):
        return self.said("codex", cmd).get("hookSpecificOutput")

    def line(self):
        why = self.codex("git push origin main")["permissionDecisionReason"]
        self.assertIn("cannot ask", why)
        found = re.search(r'(?:python3?|py -3) "([^"]+adapt\.py)" ask (\w+) --project "([^"]+)"', why)
        self.assertTrue(found, why)
        return found.groups()

    def typed(self, script, number, project, words):
        """The line run by a person: on a terminal of its own, on Windows at the stand-in."""
        args = [script, "ask", number, "--project", project]
        if os.name == "nt":
            return typed_at_a_stand_in(args, words, self.p, self.env).returncode
        import pty
        here, there = pty.openpty()
        os.write(here, words.encode())
        r = subprocess.run([sys.executable, "-B"] + args, env=self.env, stdin=there, stdout=there, stderr=there, timeout=30)
        os.close(there)
        os.close(here)
        return r.returncode

    def test_codex_names_the_line_and_the_persons_yes_there_lets_it_pass_once(self):
        self.config(ask=True, gate=[])
        script, number, project = self.line()
        self.assertEqual(os.path.normcase(os.path.realpath(project)), os.path.normcase(self.p))
        for typed, passes in (("no", False), ("yes", True)):
            self.assertEqual(self.typed(script, number, project, typed + "\n") == 0, passes)
            self.assertEqual(self.codex("git push origin main") is None, passes)
        self.assertIsNotNone(self.codex("git push origin main"))     # one yes, one time

    def test_the_line_answers_nothing_without_a_terminal_and_the_agent_may_not_run_it(self):
        self.config(ask=True, gate=[])
        script, number, project = self.line()
        r = subprocess.run([sys.executable, "-B", script, "ask", number, "--project", project], env=self.env,
                           input="yes\n", capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        if os.name == "nt":
            line = 'py -3 "%s" ask %s --project "%s"' % (script, number, project)
            for shell, said in in_a_persons_shells(line, self.p, self.env):
                self.assertIn("your own terminal", said.stdout + said.stderr, shell)
        for cmd in ('python3 "%s" ask %s' % (script, number), "cd scripts && python3 adapt.py 'ask' " + number,
                    'script -q /dev/null python3 "%s" a""sk %s' % (script, number)):
            self.assertIn("only the person", self.codex(cmd)["permissionDecisionReason"], cmd)
        self.assertIsNone(self.codex("grep -n ask scripts/adapt.py"))
        self.assertIsNotNone(self.codex("git push origin main"))


class Stalled(Tools, Base):
    """Our own shorter limit answers before the tool's does: a stalled check stops the action."""

    def stall(self, tool, stdin_closes=True):
        event, name = EVENT[tool]
        code = ("import sys, time; sys.path.insert(0, %r); import adapt\n"
                "adapt.adapters.TOOLS[%r].LIMIT = 2\n"
                "adapt.run = lambda *a, **k: time.sleep(60)\n"
                "adapt.main([%r, %r])") % (S, tool, tool, event)
        d = recorded(name)
        d.update(cwd=self.p, workspace_roots=[self.p], workspacePaths=[self.p])
        started = time.time()
        p = subprocess.Popen([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p.stdin.write(json.dumps(d))
        p.stdin.flush()
        if stdin_closes:
            p.stdin.close()
        p.wait(timeout=30)
        out, err = p.stdout.read(), p.stderr.read()
        for pipe in (p.stdin, p.stdout, p.stderr):
            pipe.close()
        self.assertLess(time.time() - started, 20)
        return self.answer(subprocess.CompletedProcess([], p.returncode, out, err), tool)

    def test_a_stalled_check_is_refused_in_each_tools_form(self):
        for tool in FILES:
            with self.subTest(tool):
                self.assertIn("in time", self.stall(tool) or "")

    def test_an_input_that_never_ends_is_refused(self):
        self.assertIn("in time", self.stall("gemini", stdin_closes=False) or "")

    def test_our_limit_is_under_the_tools_and_a_failure_blocks_where_the_tool_has_the_setting(self):
        import adapters
        for tool, mod in adapters.TOOLS.items():
            with self.subTest(tool):
                self.assertEqual(self.connect(tool).returncode, 0)
                data = json.loads(self.get(FILES[tool]))
                table = data["rulestop" if tool == "antigravity" else "hooks"]
                before = [e for name, e in table.items() if name.lower().startswith(("pretool", "beforetool", "beforeshell", "beforemcp"))]
                entries = []
                for e in before:
                    for one in e:
                        entries += one.get("hooks", [one])
                self.assertTrue(entries)
                for h in entries:
                    seconds = h.get("timeoutSec", h.get("timeout"))
                    self.assertGreaterEqual(seconds / (1000 if tool == "gemini" else 1), mod.LIMIT + 5)
                    if tool in ("cursor", "grok"):
                        self.assertTrue(h["failClosed"])
                    if tool == "codex":
                        self.assertEqual(h["onFailure"], "block")


class Windows3(Tools, Base):
    """The lines as each tool's own shell on Windows would read them. Text only: nothing here runs on Windows."""
    SAFE = re.compile(r"[$%`]")

    def table(self, tool):
        self.assertEqual(self.connect(tool).returncode, 0)
        data = json.loads(self.get(FILES[tool]))
        return data["rulestop" if tool == "antigravity" else "hooks"]

    def entries(self, tool):
        for name, e in self.table(tool).items():
            for one in e if isinstance(e, list) else [e]:
                for h in one.get("hooks", [one]):
                    yield name, h

    def test_a_program_that_cannot_start_refuses_by_an_answer_with_exit_0_in_every_tool(self):
        """A line's exit status is changed by PowerShell and by Grok's rewriting of $NAMES, so it is not relied on."""
        before = ("pretooluse", "beforetool", "beforeshellexecution", "beforemcpexecution")
        for tool in FILES:
            for name, h in self.entries(tool):
                if name.lower() not in before:
                    continue
                with self.subTest((tool, name)):
                    line = h.get("command", h.get("bash"))
                    os.rename(os.path.join(self.p, ".rulestop", "adapt.py.sh"), os.path.join(self.p, "gone.sh"))
                    r = self.sh(line)
                    os.rename(os.path.join(self.p, "gone.sh"), os.path.join(self.p, ".rulestop", "adapt.py.sh"))
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertIn("could not run", self.answer(r, tool) or "")

    def test_the_line_has_nothing_powershell_or_cmd_would_rewrite(self):
        for tool in FILES:
            for name, h in self.entries(tool):
                for key in ("command", "commandWindows", "bash"):
                    line = h.get(key, "")
                    self.assertNotRegex(line.replace("; exit $LASTEXITCODE", ""), self.SAFE, (tool, name, key))
                    self.assertNotIn("$LASTEXITCODE", line, (tool, name, key))
        for name, h in self.entries("codex"):          # its shell is cmd.exe or PowerShell: one line both read
            self.assertNotRegex(h["commandWindows"], r"^try\b")

    def test_codex_plugin_windows_line_reads_no_name_the_shell_has_to_fill_in(self):
        with open(os.path.join(ROOT, "hooks", "codex.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT)
        env.pop("CLAUDE_PROJECT_DIR")
        for event, entry in hooks.items():
            line = entry[0]["hooks"][0]["commandWindows"]
            self.assertNotRegex(line, self.SAFE, event)
            self.assertNotIn("||", re.sub(r'"[^"]*"', '""', line), event)     # Windows PowerShell 5.1 has none
            self.assertRegex(line, r"^py -3 -I -BS -c \"", event)
        d = dict(recorded("codex-bash"), cwd=self.p, tool_input={"command": "git push origin main"})
        line = hooks["PreToolUse"][0]["hooks"][0]["commandWindows"].replace("py -3", '"%s"' % sys.executable.replace("\\", "/"), 1)
        r = subprocess.run([BASH, "-c", line], cwd=self.p, env=env, input=json.dumps(d), capture_output=True, text=True)
        self.assertIn('"permissionDecision": "deny"', r.stdout, r.stderr)

    def test_an_ordinary_action_passes_through_each_line(self):
        for tool in FILES:
            with self.subTest(tool):
                event, name = EVENT[tool]
                h = next(h for n, h in self.entries(tool) if n.lower() in ("pretooluse", "beforetool", "beforeshellexecution"))
                d = recorded(name)
                d.update(cwd=self.p, workspace_roots=[self.p], workspacePaths=[self.p])
                if tool == "gemini":
                    d["tool_input"]["command"] = "git status"
                if tool == "cursor":
                    d["command"] = "git status"
                if tool == "codex":
                    d["tool_input"] = {"command": "git status"}
                if tool == "antigravity":
                    d["toolCall"]["args"]["CommandLine"] = "git status"
                env = dict(self.env)
                del env["CLAUDE_PROJECT_DIR"]
                r = subprocess.run([BASH, "-c", h.get("command", h.get("bash"))], cwd=self.p, env=env,
                                   input=json.dumps(d), capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIsNone(self.answer(r, tool), r.stdout)


class Fits(Tools, Base):
    """Grok Build shows 256 characters of a reason: what was stopped, what to do and why are all in them."""

    def test_the_push_refusal_holds_all_three_and_its_command_runs_as_written(self):
        why = self.command("grok", "git push origin main")
        self.assertLessEqual(len(why), 256, why)
        self.assertRegex(why, r"^What to do: ")
        self.assertIn("Push stopped: write down why", why)
        line = re.search(r'((?:bash|python) .*gate\.(?:sh|py)"? push "<what and why>")', why).group(1)
        r = self.sh(line.replace("<what and why>", "send the fix"))
        self.assertIn("Reason logged", r.stdout, r.stderr)
        self.assertIsNone(self.command("grok", "git push origin main"))

    def test_other_refusals_and_a_question_fit_too(self):
        why = self.write("grok", ".rulestop/enforcement.json", "{}")
        self.assertLessEqual(len(why), 256, why)
        self.assertIn("Change stopped: ", why)
        self.assertRegex(why, r"^What to do: \w")
        import adapters
        asked = adapters.grok.ask("Rulestop asks you: this would push. " + "x " * 300, "pre", [], self.p)["reason"]
        self.assertLessEqual(len(asked), 256)
        self.assertIn("this would push", asked)

    @unittest.skipIf(os.name == "nt", "~ is for the Unix shells")
    def test_a_long_path_under_the_home_folder_is_written_short_and_still_whole(self):
        import adapters
        home = os.path.expanduser("~")
        path = home + "/.claude/plugins/cache/some-marketplace-name/rulestop/1.0.0-and-more/more/scripts/gate.sh"
        why = adapters.grok.fit('Push stopped: write down why first; a push needs a reason from the last ten minutes. '
                                'What to do: Run: bash "%s" push "<what and why>" . Read the rules it prints.' % path)
        self.assertLessEqual(len(why), 256, why)
        self.assertIn("bash ~" + path[len(home):], why)
        self.assertIn('push "<what and why>"', why)
        self.assertIn("Push stopped: ", why)


class Doctor3(Tools, Base):
    """A tool counts as connected only after a real check ran there; what switches the checks off is said."""

    def doctor(self, **env):
        keep = dict(self.env)
        self.env.update(HOME=os.path.join(self.top, "home"), USERPROFILE=os.path.join(self.top, "home"),
                        CLAUDE_CONFIG_DIR=os.path.join(self.top, "home", ".claude"), COPILOT_HOME=os.path.join(self.top, "home", ".copilot"))
        self.env.update(env)
        r = self.run_py("doctor.py")
        self.env = keep
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def line(self, tool, **env):
        return next(l for l in self.doctor(**env).splitlines() if l.startswith("Other tool: %s," % tool))

    def home(self, path, text):
        full = os.path.join(self.top, "home", path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        self.put(full, text)

    def use(self, tool):
        self.assertIsNone(self.command(tool, "git status"))

    def test_before_a_real_check_ran_and_after_the_lines_change_it_is_written_and_not_yet_tried(self):
        for tool in FILES:
            self.assertEqual(self.connect(tool).returncode, 0)
            said = self.line(tool)
            self.assertIn("written; not yet tried: open the tool once, ask it to run git status", said, tool)
            self.assertIn("do not count on a check there", said, tool)
            self.assertNotIn("checks are off", said, tool)          # just connected is not a failure
            self.assertNotIn("a check last ran", said, tool)        # and nothing has been seen
        for word, tool in (("/hooks", "codex"), ("trust", "cursor"), ("--skip-trust", "gemini"), ("/hooks-trust", "grok"),
                           ("trust", "copilot"), ("Restricted Mode", "antigravity")):
            self.assertIn(word, self.line(tool), tool)
        for tool in FILES:
            self.use(tool)
            self.assertIn("a check last ran there", self.line(tool), tool)
            self.assertNotIn("checks are off", self.line(tool), tool)
        data = json.loads(self.get(FILES["codex"]))
        data["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"] = 19          # changed lines must be approved again
        self.put(os.path.join(self.p, FILES["codex"]), json.dumps(data))
        self.assertIn("written; not yet tried", self.line("codex"))
        self.assertNotIn("a check last ran", self.line("codex"))

    def test_a_setting_that_turns_hooks_off_is_said_even_after_a_run(self):
        off = [("codex", ".codex/config.toml", "[features]\nhooks = false\n"),
               ("gemini", ".gemini/settings.json", None),
               ("copilot", ".copilot/config.json", '// kept by copilot\n{"trustedFolders": ["/somewhere/else"]}\n')]
        for tool, _, _ in off:
            self.assertEqual(self.connect(tool).returncode, 0)
            self.use(tool)
        self.home(off[0][1], off[0][2])
        data = json.loads(self.get(FILES["gemini"]))
        data["hooksConfig"] = {"enabled": False}
        self.home(".gemini/settings.json", json.dumps({"hooksConfig": {"enabled": False}}))
        self.home(off[2][1], off[2][2])
        for tool, _, _ in off:
            self.assertIn("checks are off here:", self.line(tool), tool)
        self.home(off[2][1], json.dumps({"trustedFolders": [self.top]}))
        self.assertNotIn("checks are off", self.line("copilot"))
        os.makedirs(os.path.join(self.p, ".github", "copilot"), exist_ok=True)
        self.put(os.path.join(self.p, ".github/copilot/settings.json"), '{"disableAllHooks": true}')
        self.assertIn("disableAllHooks", self.line("copilot"))

    def test_antigravity_switched_off_by_name(self):
        self.assertEqual(self.connect("antigravity").returncode, 0)
        data = json.loads(self.get(FILES["antigravity"]))
        data["rulestop"]["enabled"] = False
        self.put(os.path.join(self.p, FILES["antigravity"]), json.dumps(data))
        self.assertIn("checks are off here:", self.line("antigravity"))

    def test_claude_codes_switch_and_commands_waiting_for_a_yes_are_named(self):
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)
        self.put(os.path.join(self.p, ".claude", "settings.local.json"), '{"disableAllHooks": true}')
        data = json.loads(self.get(".rulestop/enforcement.json"))
        data["test_command"] = "make check-made-up"
        self.put(os.path.join(self.p, ".rulestop", "enforcement.json"), json.dumps(data))
        out = self.doctor()
        self.assertIn("checks are off here", out)
        self.assertIn("disableAllHooks", out)
        self.assertIn("make check-made-up", out)
        self.assertIn("--approve-command", out)


class Listed(Doctor3):
    """Gaps 44 and 45: plugins and managed settings are listed as far as they can be read, and the rest is named."""

    def test_plugins_and_managed_settings_that_can_be_read_are_listed(self):
        self.home(".claude/plugins/installed_plugins.json", json.dumps({"plugins": {"alpha@m": [], "beta@m": []}}))
        self.home(".claude/settings.json", json.dumps({"enabledPlugins": {"beta@m": False}}))
        managed = os.path.join(self.top, "managed")
        os.makedirs(os.path.join(managed, "managed-settings.d"))
        self.put(os.path.join(managed, "managed-settings.d", "10.json"), '{"allowManagedHooksOnly": true}')
        code = ("import sys; sys.path.insert(0, %r); import doctor; doctor.MANAGED = %r; doctor.main()" % (S, managed))
        env = dict(self.env, HOME=os.path.join(self.top, "home"), USERPROFILE=os.path.join(self.top, "home"),
                   CLAUDE_CONFIG_DIR=os.path.join(self.top, "home", ".claude"))
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        for words in ("alpha@m", "beta@m (off)", "allowManagedHooksOnly", "checks are off here", "one session only",
                      "claude.ai", "registry"):
            self.assertIn(words, r.stdout)

    def test_nothing_to_list_is_said_and_copilots_folder_is_read(self):
        out = self.doctor()
        self.assertIn("Plugins: none listed", out)
        self.assertIn("Managed settings: no file", out)
        self.assertEqual(self.connect("copilot").returncode, 0)
        os.makedirs(os.path.join(self.top, "home", ".copilot", "installed-plugins", "shop", "gamma"))
        self.assertIn("gamma", self.doctor())


for name in [n for n in dir(Doctor3) if n.startswith("test_")]:
    setattr(Listed, name, None)


class Page(unittest.TestCase):
    def test_the_page_on_other_tools_says_what_is_so_now(self):
        with open(os.path.join(ROOT, "docs", "other-tools.md"), encoding="utf-8") as f:
            page = f.read()
        for stale in ("does not check the finished reply", "has not been tried in it again", "not yet tried again in it",
                      "the permission question, and the Honest reports"):
            self.assertNotIn(stale, page)
        for said in ("force_ask", "checks are off here", "not run there"):
            self.assertIn(said, page)
