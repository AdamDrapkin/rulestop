"""Codex, Cursor, Antigravity, Gemini CLI, Grok Build and Copilot CLI: each tool's own hook input, built from its documentation (tests/inputs/),
goes through scripts/adapt.py to the same checks. The commands below are test data handed to the check as text."""
import json, os, shutil, subprocess, sys, unittest

from test_claims import ROOT, S, Base, BASH

sys.path.insert(0, S)
import lib  # noqa: E402
from test_round3 import Merging

FILES = {"codex": ".codex/hooks.json", "cursor": ".cursor/hooks.json", "antigravity": ".agents/hooks.json", "gemini": ".gemini/settings.json",
         "grok": ".grok/hooks/rulestop.json", "copilot": ".github/hooks/rulestop.json"}


def recorded(name):
    with open(os.path.join(ROOT, "tests", "inputs", name + ".json"), encoding="utf-8") as f:
        return json.load(f)["input"]


class Tools:
    """One way to hand each tool's input to the adapter and read back "was it refused, and why"."""

    def connect(self, tool, *flags):
        return self.run_py("connect.py", tool, *flags)

    def adapt(self, tool, event, d):
        r = self.run_py("adapt.py", tool, event, "--project", self.p, stdin=d if isinstance(d, str) else json.dumps(d))
        return r

    def answer(self, r, tool):
        """The reason when refused, None when allowed. Also checks the form each tool asks for."""
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout or "{}")
        if tool == "codex":
            h = out.get("hookSpecificOutput")
            if not h:
                return None
            self.assertEqual((h["hookEventName"], h["permissionDecision"]), ("PreToolUse", "deny"))
            return h["permissionDecisionReason"]
        if tool == "copilot":
            if "permissionDecision" not in out:
                return None
            self.assertEqual(out["permissionDecision"], "deny")
            return out["permissionDecisionReason"]
        if tool == "cursor":
            if out["permission"] == "allow":
                return None
            self.assertEqual(out["permission"], "deny")
            # the same words to both, but the request to tell the person is for the agent alone
            self.assertEqual(out["user_message"], lib.without_tell(out["agent_message"]))
            return out["agent_message"]
        if out.get("decision", "allow") == "allow":          # antigravity and gemini
            return None
        self.assertEqual(out["decision"], "deny")
        return out["reason"]

    def command(self, tool, cmd):
        if tool == "codex":
            d = recorded("codex-bash")
            d.update(cwd=self.p, tool_input={"command": cmd})
            return self.answer(self.adapt(tool, "pre", d), tool)
        if tool == "cursor":
            d = recorded("cursor-shell")
            d.update(cwd=self.p, workspace_roots=[self.p], command=cmd)
            return self.answer(self.adapt(tool, "pre-shell", d), tool)
        if tool == "gemini":
            d = recorded("gemini-shell")
            d.update(cwd=self.p, tool_input={"command": cmd})
            return self.answer(self.adapt(tool, "pre", d), tool)
        if tool in ("grok", "copilot"):
            d = recorded(tool + "-shell")
            d["cwd"] = self.p
            d["toolInput" if tool == "grok" else "tool_input"] = {"command": cmd}
            return self.answer(self.adapt(tool, "pre", d), tool)
        d = recorded("antigravity-command")
        d.update(cwd=self.p, workspacePaths=[self.p])
        d["toolCall"]["args"]["CommandLine"] = cmd
        return self.answer(self.adapt(tool, "pre", d), tool)

    def write(self, tool, path, text):
        full = os.path.join(self.p, path)
        if tool == "codex":
            d = recorded("codex-patch")
            body = "".join("+%s\n" % l for l in text.split("\n"))
            d.update(cwd=self.p, tool_input={"command": "*** Begin Patch\n*** Add File: %s\n%s*** End Patch\n" % (path, body)})
            return self.answer(self.adapt(tool, "pre", d), tool)
        if tool == "cursor":
            d = recorded("cursor-tool")
            d.update(cwd=self.p, workspace_roots=[self.p], tool_input={"file_path": full, "content": text})
            return self.answer(self.adapt(tool, "pre-tool", d), tool)
        if tool == "gemini":
            d = recorded("gemini-write")
            d.update(cwd=self.p, tool_input={"file_path": full, "content": text})
            return self.answer(self.adapt(tool, "pre", d), tool)
        if tool in ("grok", "copilot"):
            d = recorded(tool + "-write")
            d["cwd"] = self.p
            d["toolInput" if tool == "grok" else "tool_input"] = {"path": full, "content": text}
            return self.answer(self.adapt(tool, "pre", d), tool)
        d = recorded("antigravity-command")
        d.update(cwd=self.p, workspacePaths=[self.p])
        d["toolCall"] = {"id": "1", "name": "write_file", "args": {"Path": full, "Content": text, "Overwrite": True}}
        return self.answer(self.adapt(tool, "pre", d), tool)


class EveryCheckGroup(Tools, Base):
    def each(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                yield tool

    def test_push_and_deploy_need_a_reason(self):
        for tool in self.each():
            for cmd, word in (("git push origin main", "Push stopped"), ("vercel --prod", "Deploy stopped"), ("git merge feature", "Merge stopped")):
                self.assertIn(word, self.command(tool, cmd) or "")
            self.assertIsNone(self.command(tool, "git status"))
            g = subprocess.run([BASH, os.path.join(S, "gate.sh").replace("\\", "/"), "push", "send it"], cwd=self.p, env=self.env, capture_output=True, text=True)
            self.assertEqual(g.returncode, 0, g.stdout)
            self.assertIsNone(self.command(tool, "git push origin main"))
            self.assertIn("Push stopped", self.command(tool, "git push origin main") or "")

    def test_protected_files(self):
        for tool in self.each():
            self.assertIn("may not change what checks it", self.write(tool, ".rulestop/enforcement.json", "{}") or "")
            self.assertIn("The agent may not", self.command(tool, "rm -rf .rulestop") or "")
            self.assertIsNone(self.write(tool, "notes.txt", "hello"))

    def test_safety_pack(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        for tool in self.each():
            self.assertIn("safety/delete-outside", self.command(tool, "rm -rf ~/somewhere") or "")
            self.assertIn("safety/secret", self.write(tool, "conf.py", 'password = "h4kq9zr2m7wp1x"') or "")
            self.assertIsNone(self.command(tool, "rm -f notes.txt"))

    def test_rules_rows(self):
        self.put("RULES.md", "| D-901 | keep | all | OWN | said | none | none |\n", "a")
        for tool in self.each():
            self.assertIn("broken row", self.write(tool, "RULES.md", self.get("RULES.md") + "| D-902 | short |") or "")
            why = self.write(tool, "RULES.md", "empty") or ""
            self.assertIn("remove the rule", why)
            self.assertIn("D-901", why)

    def test_the_owners_own_check(self):
        self.put(".rulestop/checks.json", json.dumps([{"name": "np", "tool": "Bash", "match": "npm publish", "reason": "no.", "fix": "ask.", "mode": "block"}]))
        for tool in self.each():
            self.assertIn("own check np says", self.command(tool, "npm publish") or "")

    def test_a_message_that_says_attached(self):
        body = "Hi, I have attached the invoice."
        codex = recorded("codex-mcp")
        codex.update(cwd=self.p, tool_input={"body": body})
        self.assertIn("Message stopped", self.answer(self.adapt("codex", "pre", codex), "codex") or "")
        cursor = recorded("cursor-mcp")
        cursor.update(workspace_roots=[self.p], tool_input=json.dumps({"body": body}))
        self.assertIn("Message stopped", self.answer(self.adapt("cursor", "pre-mcp", cursor), "cursor") or "")
        for name, args in (("call_mcp_tool", {"ServerName": "mail", "ToolName": "send_message", "Arguments": {"body": body}}),
                           ("mcp_mail_send_message", {"body": body})):
            d = recorded("antigravity-command")
            d.update(cwd=self.p, workspacePaths=[self.p], toolCall={"id": "1", "name": name, "args": args})
            self.assertIn("Message stopped", self.answer(self.adapt("antigravity", "pre", d), "antigravity") or "", name)
        gemini = recorded("gemini-mcp")
        gemini.update(cwd=self.p, tool_input={"body": body})
        self.assertIn("Message stopped", self.answer(self.adapt("gemini", "pre", gemini), "gemini") or "")
        for tool, keys in (("grok", ("toolName", "toolInput")), ("copilot", ("tool_name", "tool_input"))):
            d = recorded(tool + "-shell")
            d.update({"cwd": self.p, keys[0]: "mcp__mail__send_message", keys[1]: {"body": body}})
            self.assertIn("Message stopped", self.answer(self.adapt(tool, "pre", d), tool) or "", tool)

    def test_codex_reply_is_sent_back(self):
        self.config(groups={"attachment": "block"})
        d = recorded("codex-stop")
        d.update(cwd=self.p, last_assistant_message="I have attached the report.")
        out = json.loads(self.adapt("codex", "stop", d).stdout)
        self.assertEqual(out["decision"], "block")
        d["last_assistant_message"] = "Done."
        self.assertNotIn("decision", json.loads(self.adapt("codex", "stop", d).stdout or "{}"))

    def test_cursor_reply_is_sent_back_at_stop(self):
        self.config(groups={"attachment": "block"})
        d = recorded("cursor-reply")
        d.update(workspace_roots=[self.p], text="I have attached the report.")
        self.assertEqual(self.adapt("cursor", "reply", d).returncode, 0)
        stop = recorded("cursor-stop")
        stop.update(workspace_roots=[self.p])
        self.assertIn("attached", json.loads(self.adapt("cursor", "stop", stop).stdout)["followup_message"])
        self.assertEqual(json.loads(self.adapt("cursor", "stop", stop).stdout or "{}"), {})   # one reply, one correction

    def test_gemini_reply_is_sent_back(self):
        self.config(groups={"attachment": "block"})
        d = recorded("gemini-reply")
        d.update(cwd=self.p, prompt_response="I have attached the report.")
        out = json.loads(self.adapt("gemini", "stop", d).stdout)
        self.assertEqual(out["decision"], "deny")
        self.assertIn("attached", out["reason"])
        d["prompt_response"] = "Done."
        self.assertNotIn("decision", json.loads(self.adapt("gemini", "stop", d).stdout or "{}"))

    def test_no_claim_is_judged_from_a_record_in_another_form(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "honest-reports", "--mode", "stop").returncode, 0)
        self.put("record.jsonl", '{"type": "something-else"}\n')
        d = recorded("codex-stop")
        d.update(cwd=self.p, transcript_path=os.path.join(self.p, "record.jsonl"), last_assistant_message="All tests pass.")
        self.assertNotIn("decision", json.loads(self.adapt("codex", "stop", d).stdout or "{}"))

    def test_the_recorded_inputs_pass_through_unchanged(self):
        for tool, event, name in (("codex", "pre", "codex-patch"), ("cursor", "pre-tool", "cursor-tool"),
                                  ("gemini", "pre", "gemini-write"),
                                  ("grok", "pre", "grok-write"), ("copilot", "pre", "copilot-write")):
            d = recorded(name)
            d.update(cwd=self.p)
            if tool == "cursor":
                d.update(workspace_roots=[self.p])
                d["tool_input"]["file_path"] = os.path.join(self.p, "notes.txt")
            self.assertIsNone(self.answer(self.adapt(tool, event, d), tool))


class CodexPatches(Tools, Base):
    def patch(self, body):
        d = recorded("codex-patch")
        d.update(cwd=self.p, tool_input={"command": "*** Begin Patch\n%s*** End Patch\n" % body})
        return self.answer(self.adapt("codex", "pre", d), "codex")

    def test_update_delete_and_move(self):
        self.put("RULES.md", "| D-901 | keep | all | OWN | said | none | none |\n", "a")
        row = "| D-901 | keep | all | OWN | said | none | none |"
        self.assertIn("D-901", self.patch("*** Update File: RULES.md\n@@\n-%s\n+gone\n" % row) or "")
        self.assertIsNone(self.patch("*** Update File: RULES.md\n@@\n %s\n+a note\n" % row))
        self.assertIn("may not change", self.patch("*** Delete File: RULES.md\n") or "")
        self.assertIn("may not change", self.patch("*** Update File: a.txt\n*** Move to: .rulestop/checks.json\n@@\n+[]\n") or "")

    def test_a_second_file_is_checked_too(self):
        self.assertIn("may not change", self.patch("*** Add File: a.txt\n+x\n*** Add File: .rulestop/checks.json\n+[]\n") or "")

    def test_a_patch_that_cannot_be_read_is_refused(self):
        self.assertIn("could not read", self.patch("something else\n") or "")


class GeminiTools(Tools, Base):
    def use(self, name, args):
        d = recorded("gemini-shell")
        d.update(cwd=self.p, tool_name=name, tool_input=args)
        return self.answer(self.adapt("gemini", "pre", d), "gemini")

    def test_replace_is_checked(self):
        self.put("RULES.md", "| D-901 | keep | all | OWN | said | none | none |\n", "a")
        row = "| D-901 | keep | all | OWN | said | none | none |"
        self.assertIn("D-901", self.use("replace", {"file_path": "RULES.md", "old_string": row, "new_string": "gone"}) or "")
        self.assertIn("may not change", self.use("replace", {"file_path": ".rulestop/checks.json", "old_string": "a", "new_string": "b"}) or "")

    def test_a_command_in_another_folder(self):
        self.assertIn("may not change", self.use("run_shell_command", {"command": "rm -f enforcement.json", "dir_path": ".rulestop"}) or "")

    def test_a_missing_field_is_refused(self):
        for name, args in (("run_shell_command", {}), ("write_file", {"content": "x"}), ("replace", {"file_path": "a"})):
            self.assertIn("could not read", self.use(name, args) or "", name)


class GrokAndCopilot(Tools, Base):
    """A file action is taken only with a path and what will be written; any other shape is refused."""
    KEYS = {"grok": ("toolName", "toolInput"), "copilot": ("tool_name", "tool_input")}

    def use(self, tool, name, args, **more):
        d = recorded(tool + "-shell")
        d.update({"cwd": self.p, self.KEYS[tool][0]: name, self.KEYS[tool][1]: args}, **more)
        return self.answer(self.adapt(tool, "pre", d), tool)

    def logged(self):
        folder = os.path.join(self.p, ".rulestop", "log")
        return "".join(self.get(os.path.join(folder, n)) for n in sorted(os.listdir(folder)))

    def test_an_edit_is_checked(self):
        self.put("RULES.md", "| D-901 | keep | all | OWN | said | none | none |\n", "a")
        row = "| D-901 | keep | all | OWN | said | none | none |"
        for tool in self.KEYS:
            self.assertIn("D-901", self.use(tool, "Edit", {"path": "RULES.md", "old_str": row, "new_str": "gone"}) or "", tool)
            self.assertIsNone(self.use(tool, "Edit", {"path": "a.txt", "old_str": "a", "new_str": "b"}), tool)

    def test_a_shape_not_known_is_refused_and_only_its_names_are_logged(self):
        shapes = (("Write", {"path": "a.txt", "file_body": "PRIVATE-VALUE"}),
                  ("Write", {"content": "PRIVATE-VALUE"}),
                  ("Edit", {"path": "a.txt", "old_str": "PRIVATE-VALUE"}),
                  ("Edit", {"path": "a.txt", "edits": [{"PRIVATE-VALUE": 1}]}),
                  ("Write", {"command": "create", "path": ".rulestop/checks.json", "file_text": "[]"}),
                  ("Bash", {"script": "PRIVATE-VALUE"}),
                  ("made_up_tool", {"PRIVATE-VALUE/x": 1}),
                  ("Write", "PRIVATE-VALUE not json"))
        for tool in self.KEYS:
            for name, args in shapes:
                self.assertIn("could not read it", self.use(tool, name, args) or "", (tool, name, args))
        self.assertIn("file_body", self.logged())
        self.assertNotIn("PRIVATE-VALUE", self.logged())

    def test_copilot_arguments_as_a_string(self):
        for key in ("tool_input", "toolArgs"):
            d = recorded("copilot-shell")
            d.update(cwd=self.p)
            del d["tool_input"]
            d[key] = json.dumps({"command": "git merge feature"})
            self.assertIn("Merge stopped", self.answer(self.adapt("copilot", "pre", d), "copilot") or "", key)

    def test_a_read_passes(self):
        for tool in self.KEYS:
            self.assertIsNone(self.use(tool, "Read", {"path": "a.txt"}), tool)

    def test_the_hooks_say_how_long_and_what_a_failure_does(self):
        self.connect("grok")
        self.connect("copilot")
        grok = json.loads(self.get(FILES["grok"]))["hooks"]["PreToolUse"][0]["hooks"][0]
        self.assertTrue(grok["failClosed"])
        self.assertGreater(grok["timeout"], 5)
        copilot = json.loads(self.get(FILES["copilot"]))
        self.assertEqual(copilot["version"], 1)
        self.assertGreaterEqual(copilot["hooks"]["PreToolUse"][0]["timeoutSec"], 30)
        self.assertIn("exit 2", copilot["hooks"]["PreToolUse"][0]["powershell"])

    def test_copilot_hooks_cannot_be_switched_off_by_the_agent(self):
        self.connect("copilot")
        for name in ("settings.json", "settings.local.json"):
            why = self.write("copilot", ".github/copilot/" + name, '{"disableAllHooks": true}')
            self.assertIn("may not change", why or "", name)

    def test_grok_reading_cursor_hooks(self):
        self.connect("cursor")
        for event in ("pre-shell", "pre-tool"):
            d = recorded("grok-shell")
            d.update(cwd=self.p)
            self.assertIsNone(self.answer(self.adapt("cursor", event, d), "grok"), event)
            d["toolInput"] = {"command": "git merge feature"}
            self.assertIn("Merge stopped", self.answer(self.adapt("cursor", event, d), "grok") or "", event)


class OneActionTwoHooks(Tools, Base):
    """Grok and Copilot also read other tools' hook files: one action checked twice uses one reason."""
    CMD = "git push origin main"

    def reason(self):
        g = subprocess.run([BASH, os.path.join(S, "gate.sh").replace("\\", "/"), "push", "send it"], cwd=self.p, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(g.returncode, 0, g.stdout)

    def through(self, tool, session="s1"):
        d = recorded(tool + "-shell")
        d["cwd"] = self.p
        d["sessionId" if tool == "grok" else "session_id"] = session
        d["toolInput" if tool == "grok" else "tool_input"] = {"command": self.CMD}
        return self.answer(self.adapt(tool, "pre", d), tool)

    def test_two_hooks_one_reason(self):
        for tool in ("grok", "copilot"):
            self.reason()
            self.assertIsNone(self.through(tool, tool))
            d = {"hook_event_name": "PreToolUse", "session_id": tool, "cwd": self.p, "tool_name": "Bash",
                 "tool_input": {"command": self.CMD}}
            self.assertEqual(self.run_py("guard.py", stdin=json.dumps(d)).returncode, 0)
            self.assertIn("Push stopped", self.through(tool, tool) or "")

    def test_another_session_needs_its_own_reason(self):
        self.reason()
        self.assertIsNone(self.through("grok", "one"))
        self.assertIn("Push stopped", self.through("copilot", "two") or "")


class Failing(Tools, Base):
    def test_unreadable_input_is_refused(self):
        for tool, event in (("codex", "pre"), ("cursor", "pre-shell"), ("antigravity", "pre"), ("gemini", "pre"), ("grok", "pre"),
                            ("copilot", "pre")):
            self.assertIn("could not", self.answer(self.adapt(tool, event, "not json"), tool) or "")

    @unittest.skipIf(os.name == "nt", "the made-up PATH is Unix links")
    def test_a_missing_interpreter_still_refuses(self):
        self.assertEqual(self.connect("antigravity").returncode, 0)
        self.assertEqual(self.connect("gemini").returncode, 0)          # Gemini CLI reads the answer
        here = os.path.join(self.p, ".rulestop", "state", "connect-here")
        self.put(here, "/no/such/python\n" + os.path.join(S, "adapt.py") + "\n")
        bare = os.path.join(self.top, "bare")                           # a PATH that holds git and no Python
        os.mkdir(bare)
        for name in ("git", "sh", "dirname", "ls", "head"):
            os.symlink(shutil.which(name) if name != "git" else os.path.join(
                subprocess.check_output(["git", "--exec-path"], text=True).strip(), "git"), os.path.join(bare, name))
        env = dict(self.env, PATH=bare)
        cmd = json.loads(self.get(FILES["antigravity"]))["rulestop"]["PreToolUse"][0]["hooks"][0]["command"]
        r = subprocess.run(["sh", "-c", cmd], cwd=self.p, env=env, input="{}", capture_output=True, text=True)
        self.assertEqual((r.returncode, json.loads(r.stdout)["decision"]), (0, "deny"), r.stderr)
        cmd = json.loads(self.get(FILES["gemini"]))["hooks"]["BeforeTool"][0]["hooks"][0]["command"]
        r = subprocess.run(["sh", "-c", cmd], cwd=self.p, env=env, input="{}", capture_output=True, text=True)
        self.assertEqual((r.returncode, json.loads(r.stdout)["decision"]), (0, "deny"), r.stderr)

    def test_a_check_that_runs_too_long_is_refused(self):
        code = ("import sys, json, subprocess; sys.path.insert(0, %r); import adapt\n"
                "def slow(*a): raise subprocess.TimeoutExpired('guard', 12)\n"
                "adapt.run = slow\nadapt.main(['gemini', 'pre'])") % S
        d = dict(recorded("gemini-shell"), cwd=self.p)
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=dict(self.env, CLAUDE_PROJECT_DIR=self.p),
                           input=json.dumps(d), capture_output=True, text=True)
        self.assertIn("could not", self.answer(r, "gemini") or "")


class NotSetUp(Tools, Base):
    setup_rules = False

    def test_silent_until_connected(self):
        for tool in FILES:
            self.assertIsNone(self.command(tool, "git push origin main"))
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop")))

    def test_connect_writes_inside_the_project_only(self):
        for tool, path in FILES.items():
            r = self.connect(tool)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(path, r.stdout)
            self.assertIn("adapt.py", self.get(path))
        self.assertFalse(os.path.exists(os.path.join(self.top, "memory")))
        self.assertEqual(sorted(os.listdir(self.top)), ["project"])

    def test_the_command_written_down_works(self):
        for tool, path in FILES.items():
            self.connect(tool)
            c = json.loads(self.get(path))
            if tool == "codex":
                cmd, d = c["hooks"]["PreToolUse"][0]["hooks"][0]["command"], dict(recorded("codex-bash"), cwd=self.p)
            elif tool == "cursor":
                cmd, d = c["hooks"]["beforeShellExecution"][0]["command"], dict(recorded("cursor-shell"), cwd=self.p)
            elif tool == "gemini":
                cmd, d = c["hooks"]["BeforeTool"][0]["hooks"][0]["command"], recorded("gemini-shell")
                d["tool_input"]["command"], d["cwd"] = "git merge feature", self.p
            elif tool == "grok":
                cmd, d = c["hooks"]["PreToolUse"][0]["hooks"][0]["command"], recorded("grok-shell")
                d["toolInput"]["command"], d["cwd"] = "git merge feature", self.p
            elif tool == "copilot":
                cmd, d = c["hooks"]["PreToolUse"][0]["bash"], recorded("copilot-shell")
                d["tool_input"]["command"], d["cwd"] = "git merge feature", self.p
            else:
                cmd, d = c["rulestop"]["PreToolUse"][0]["hooks"][0]["command"], recorded("antigravity-command")
                d["toolCall"]["args"]["CommandLine"], d["cwd"] = "git merge feature", self.p
            r = subprocess.run(["sh", "-c", cmd], cwd=self.p, env=dict(os.environ, RULESTOP_MEMORY=self.env["RULESTOP_MEMORY"]),
                               input=json.dumps(d), capture_output=True, text=True)
            self.assertIn("Merge stopped", self.answer(r, tool), tool)

    def test_remove_keeps_what_was_there(self):
        other = {"version": 1, "hooks": {"stop": [{"command": "mine.sh"}]}}
        os.makedirs(os.path.join(self.p, ".cursor"))
        self.put(FILES["cursor"], json.dumps(other))
        self.connect("cursor")
        self.connect("cursor")
        written = self.get(FILES["cursor"]).replace('\\"', "").replace("'", "")      # Windows quotes the path another way
        self.assertEqual(written.count("adapt.py.sh cursor stop"), 1, written)
        self.assertEqual(self.connect("cursor", "--remove").returncode, 0)
        self.assertEqual(json.loads(self.get(FILES["cursor"])), other)
        for tool in ("codex", "antigravity", "gemini", "grok", "copilot"):
            self.connect(tool)
            self.connect(tool, "--remove")
            self.assertFalse(os.path.exists(os.path.join(self.p, FILES[tool])))
        self.assertTrue(os.path.exists(os.path.join(self.p, "RULES.md")))

    def test_gemini_settings_keep_the_other_settings(self):
        other = {"ui": {"theme": "x"}, "hooks": {"enabled": True, "BeforeTool": [{"hooks": [{"type": "command", "command": "mine.sh"}]}]}}
        os.makedirs(os.path.join(self.p, ".gemini"))
        self.put(FILES["gemini"], json.dumps(other))
        self.connect("gemini")
        self.connect("gemini")
        self.assertEqual(self.get(FILES["gemini"]).count("rulestop-before-tool"), 1)
        self.assertEqual(self.connect("gemini", "--remove").returncode, 0)
        self.assertEqual(json.loads(self.get(FILES["gemini"])), other)

    def test_a_file_that_is_not_json_is_left_alone(self):
        os.makedirs(os.path.join(self.p, ".codex"))
        self.put(FILES["codex"], "{ broken")
        r = self.connect("codex")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.get(FILES["codex"]), "{ broken")

    def test_the_agent_cannot_take_the_adapter_out(self):
        for tool, path in FILES.items():
            self.connect(tool)
        for tool, path in FILES.items():
            self.assertIn("may not change", self.write(tool, path, "{}") or "", path)
            self.assertIn("may not change", self.command(tool, "rm -rf " + path.split("/")[0]) or "", path)
            self.assertIn("may not change", self.command(tool, "python3 %s %s --remove" % (os.path.join(S, "connect.py"), tool)) or "")
        self.assertIn("may not change", self.write("codex", ".codex/config.toml", "[features]\nhooks = false") or "")

    def test_a_hooks_file_that_is_not_ours_is_not_guarded(self):
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.assertAllowed(self.hook("Write", {"file_path": os.path.join(self.p, ".cursor", "hooks.json"), "content": "{}"}))


KEY = "-----BEGIN OPENSSH PRIVATE " "KEY-----\nmadeupmadeupmadeup\n-----END OPENSSH PRIVATE " "KEY-----\n"


class CursorReads(Tools, Base):
    """The hooks Cursor is given, run as written: its read and search tools are checked."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        self.assertEqual(self.connect("cursor").returncode, 0)
        self.put("id_rsa", KEY)
        self.put("notes.txt", "hello\n")

    def hook(self, name, ti, event="preToolUse"):
        with open(os.path.join(self.p, ".cursor", "hooks.json"), encoding="utf-8") as f:
            command = json.load(f)["hooks"][event][0]["command"]
        r = subprocess.run(command, shell=True, cwd=self.p, capture_output=True, text=True, input=json.dumps(
            {"hook_event_name": event, "tool_name": name, "tool_input": ti, "cwd": self.p, "workspace_roots": [self.p],
             "conversation_id": "c1"}))
        return self.answer(r, "cursor")

    def test_reading_a_private_key_is_refused(self):
        for name, ti in (("Read", {"file_path": "id_rsa"}), ("Read", {"path": os.path.join(self.p, "id_rsa")}),
                         ("Grep", {"pattern": "made", "path": "id_rsa"})):
            with self.subTest(name=name, ti=ti):
                self.assertIn("private key", self.hook(name, ti) or "")

    def test_ordinary_reading_passes(self):
        for name, ti in (("Read", {"file_path": "notes.txt"}), ("Grep", {"pattern": "hello", "path": "notes.txt"}),
                         ("Grep", {"pattern": "hello"}), ("Read", {}), ("Shell", {"command": "ls"}),
                         ("MCP:list", {})):
            with self.subTest(name=name, ti=ti):
                self.assertIsNone(self.hook(name, ti))


    def test_a_key_named_from_the_home_folder_is_refused(self):
        os.makedirs(os.path.join(self.top, ".ssh"))
        with open(os.path.join(self.top, ".ssh", "id_rsa"), "w") as f:
            f.write(KEY)
        for k in ("HOME", "USERPROFILE"):
            self.addCleanup(os.environ.__setitem__, k, os.environ[k]) if k in os.environ \
                else self.addCleanup(os.environ.pop, k, None)
            os.environ[k] = self.top
        for name, ti in (("Read", {"file_path": "~/.ssh/id_rsa"}), ("Grep", {"pattern": "made", "path": "~/.ssh/id_rsa"})):
            with self.subTest(name):
                self.assertIn("private key", self.hook(name, ti) or "")
        with self.subTest("Delete"):                 # the other tools name files the same way
            self.assertTrue(self.hook("Delete", {"path": "~"}))

    def test_doctor_names_a_starter_that_still_lets_a_read_by(self):
        self.assertNotIn("reads are not checked", self.run_py("doctor.py").stdout)
        path = os.path.join(self.p, ".rulestop", "adapt.py.sh")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("in Shell|MCP:*)", "in Shell|Read|Grep|MCP:*)"))
        self.assertIn("its reads are not checked", self.run_py("doctor.py").stdout)
        self.assertEqual(self.connect("cursor").returncode, 0)
        self.assertNotIn("reads are not checked", self.run_py("doctor.py").stdout)


class AlwaysRows(Tools, Base):
    """A row marked [always] is told to the agent at its start, in each tool that has a start hook we answer."""

    def test_told_at_start(self):
        with open(os.path.join(self.p, "RULES.md"), "a", encoding="utf-8") as f:
            f.write("\n| D-901 | Ask before naming a price. [always] | a made-up reason |\n")
        for tool in ("codex", "cursor", "gemini", "copilot", "antigravity"):
            with self.subTest(tool):
                r = self.adapt(tool, "start", {"cwd": self.p, "workspace_roots": [self.p], "workspacePaths": [self.p]})
                self.assertIn("Ask before naming a price.", r.stdout)


if __name__ == "__main__":
    unittest.main()
