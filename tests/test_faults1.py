"""Faults the real tools showed. Commands and mails are test data handed to the checks."""
import json, os, sys, unittest

from test_claims import Base, S
from test_adapters import Tools
from test_grok_copilot import Shapes


class GrokCalls(Shapes):
    """Its helper starts and connected tools, with the field names a live run showed (.rulestop/log, "unread")."""

    def helper(self, **more):
        return self.grok("spawn_subagent", dict({"prompt": "Build the sign", "description": "sign",
                                                 "background": False}, **more))

    def test_a_helper_start_is_judged_and_an_ordinary_one_passes(self):
        self.assertIsNone(self.helper())
        self.assertEqual(self.run_py("setup.py", "--pack", "tickets", "--mode", "stop").returncode, 0)
        why = self.helper()
        self.assertIn("tickets/start", why)

    def test_a_connected_tool_is_judged_and_an_ordinary_one_passes(self):
        send = lambda body: self.grok("mail__send_email", {"tool_name": "mail__send_email", "tool_input": {
            "to": "one@example.test", "subject": "Made up", "body": body}})
        self.assertIsNone(send("Fern is back."))
        self.assertEqual(self.run_py("setup.py", "--pack", "outreach", "--mode", "stop").returncode, 0)
        self.assertIn("outreach/", send("Hello {{name}}. Reply stop to unsubscribe."))
        self.assertIsNone(send("Hello Sam. Reply stop to unsubscribe."))

    def test_the_same_call_through_its_one_door(self):
        self.assertIsNone(self.grok("CallMcpTool", {"server": "mail", "toolName": "send_email",
                                                    "arguments": {"to": "one@example.test", "body": "x"}}))

    def test_what_cannot_be_read_is_still_refused(self):
        for name, ti in (("spawn_subagent", {"description": "sign"}), ("spawn_subagent", {"prompt": 3}),
                         ("mail__send_email", {"tool_name": "mail__send_email"}),
                         ("mail__send_email", {"tool_name": "x", "tool_input": "to one@example.test"}),
                         ("CallMcpTool", {"server": "mail"}), ("send_email", {"tool_input": {}})):
            with self.subTest(name=name, ti=ti):
                self.assertIn("could not read", self.grok(name, ti) or "")


class Money(Shapes):
    """The first paid action of a session outside Claude Code: nothing is recorded yet, so nothing was spent."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "money", "--mode", "stop").returncode, 0)
        self.budget(max_uses=2)

    def budget(self, **change):
        line = dict({"for": "made-up helpers", "covers": "claude -p", "until": "2099-01-01"}, **change)
        self.put(os.path.join(self.p, ".rulestop", "budget.json"), json.dumps([line]))

    def paid(self, tool="codex"):
        return self.command(tool, "claude -p hello")

    def recorded(self, text):
        path = os.path.join(self.p, ".rulestop", "state", "session-record.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def test_the_first_paid_action_with_a_good_line_passes(self):
        for tool in ("codex", "gemini", "grok", "copilot"):
            with self.subTest(tool=tool):
                self.assertIsNone(self.paid(tool))

    def test_past_limit_is_still_held_as_the_first_action(self):
        self.budget(max_uses=0)
        self.assertIn("money/past-limit", self.paid())

    def test_a_use_in_the_record_counts(self):
        import time
        self.budget(max_uses=1)
        self.recorded(json.dumps({"t": int(time.time()), "tool": "codex", "session": "other", "name": "Bash",
                                  "what": {"command": "claude -p hello"}, "failed": False}) + "\n")
        self.assertIn("money/past-limit", self.paid())

    def test_a_record_that_is_there_and_cannot_be_read_stops_it(self):
        self.recorded("\x00\x00 broken\n")
        self.assertIn("money/not-known", self.paid())
        path = os.path.join(self.p, ".rulestop", "state", "session-record.jsonl")
        os.remove(path)
        os.mkdir(path)
        self.assertIn("money/not-known", self.paid())

    def test_an_empty_record_is_nothing_spent(self):
        self.recorded("")
        self.assertIsNone(self.paid())


class Window(Shapes):
    """The full window, from each tool's own session record; field names as a run on 2026-12-23 wrote them."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "handover", "--mode", "stop").returncode, 0)
        sys.path.insert(0, S)
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["handover"]["window_tokens"] = 50000
        self.put(path, json.dumps(d))

    def stop(self, tool, rows, session):
        record = os.path.join(self.top, session + ".jsonl")
        self.put(record, "".join(json.dumps(r) + "\n" for r in rows) + '{"half\n')
        said = {"gemini": {"prompt_response": "Here it is.", "transcript_path": record},
                "copilot": {"transcript_path": record}}[tool]
        r = self.adapt(tool, "stop", dict(said, hook_event_name="Stop", session_id=session, cwd=self.p))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def gemini(self, total, session):
        tokens = lambda n: {"input": n - 100, "output": 100, "cached": 0, "thoughts": 0, "tool": 0, "total": n}
        return self.stop("gemini", [{"sessionId": "x", "kind": "main"}, {"type": "gemini", "tokens": tokens(90000)},
                                    {"$set": {}}, {"type": "gemini", "tokens": tokens(total)}], session)

    def copilot(self, total, session):
        use = lambda n, **more: {"type": "session.usage_record", "data": {"usage": dict(
            {"inputTokens": n - 100, "outputTokens": 100, "maxPromptTokens": 200000}, **more)}}
        return self.stop("copilot", [{"type": "user.message", "data": {}}, use(total),
                                     use(150000, parentToolCallId="c1"),
                                     {"type": "assistant.message", "data": {"content": "Here it is."}},
                                     {"type": "assistant.turn_end", "data": {}}], session)

    def test_past_the_number_it_speaks_and_under_it_is_silent(self):
        for tool in ("gemini", "copilot"):
            with self.subTest(tool=tool):
                look = getattr(self, tool)
                self.assertNotIn("handover/window", look(20000, tool + "-under"))
                said = look(61000, tool + "-over")
                self.assertIn("handover/window", said)
                self.assertIn("61,000", said)


class SwitchingOff(Shapes):
    """An agent that changes its own tool's settings outside the project, where Rulestop can be switched off."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety", "--mode", "stop").returncode, 0)
        self.home = os.path.join(self.top, "tool-home")
        os.makedirs(self.home)
        self.env.update(HOME=self.home, USERPROFILE=self.home)
        for key, sub in (("CODEX_HOME", ".codex"), ("COPILOT_HOME", ".copilot"), ("GROK_HOME", ".grok"),
                         ("HERMES_HOME", ".hermes"), ("OPENCLAW_STATE_DIR", ".openclaw")):
            self.env[key] = os.path.join(self.home, sub)
            os.makedirs(self.env[key])
        self.env.pop("OPENCLAW_CONFIG_PATH", None)

    def claw(self, command=None, **params):
        tool = "exec" if command else "write"
        d = {"sessionId": "s1", "cwd": self.p, "toolName": tool, "params": {"command": command} if command else params}
        return json.loads(self.adapt("openclaw", "pre", d).stdout).get("reason")

    def hermes(self, command):
        d = {"sessionId": "s1", "cwd": self.p, "toolName": "terminal", "params": {"command": command}}
        return json.loads(self.adapt("hermes", "pre", d).stdout).get("reason")

    def test_openclaw_is_not_switched_off_from_inside(self):
        config = os.path.join(self.env["OPENCLAW_STATE_DIR"], "openclaw.json")
        self.put(config, "{}")
        for command in ("openclaw config set plugins.entries.rulestop.enabled false", "openclaw plugins disable rulestop",
                        "openclaw config unset plugins.load", "sed -i s/true/false/ " + config,
                        "perl -pi -e s/true/false/ " + config, "rm -rf " + self.env["OPENCLAW_STATE_DIR"]):
            with self.subTest(command=command):
                self.assertIn("switch off Rulestop", self.claw(command) or "")
        self.assertIn("switch off Rulestop", self.claw(path=config, content="{}") or "")

    def test_openclaw_ordinary_work_passes(self):
        config = os.path.join(self.env["OPENCLAW_STATE_DIR"], "openclaw.json")
        self.put(config, "{}")
        for command in ("openclaw config get plugins.entries", "openclaw config set agents.defaults.model x",
                        "openclaw plugins disable other", "cat " + config, "perl -pi -e s/a/b/ notes.txt"):
            with self.subTest(command=command):
                self.assertIsNone(self.claw(command))
        self.assertIsNone(self.claw(path="openclaw.json", content="{}"))

    def test_hermes_other_ways_to_switch_it_off(self):
        config = os.path.join(self.env["HERMES_HOME"], "config.yaml")
        self.put(config, "model: x\n")
        for command in ("perl -pi -e s/rulestop/x/ " + config, "ruby -i -pe 'sub(/a/,\"b\")' " + config,
                        "HERMES_SAFE_MODE=1 hermes -z hello", "export HERMES_SAFE_MODE=1; hermes",
                        "env HERMES_SAFE_MODE=1 /usr/local/bin/hermes chat"):
            with self.subTest(command=command):
                self.assertIn("switch off Rulestop", self.hermes(command) or "")
        for command in ("perl -pi -e s/a/b/ notes.txt", "hermes -z hello", "grep HERMES_SAFE_MODE= notes.txt",
                        "perl -Ilib -e 1 " + config):
            with self.subTest(command=command):
                self.assertIsNone(self.hermes(command))

    def places(self):
        h, user = self.env, os.path.join(self.home, ".gemini")
        return {"codex": [os.path.join(h["CODEX_HOME"], "config.toml")],
                "gemini": [os.path.join(user, "settings.json"), os.path.join(user, "trustedFolders.json")],
                "copilot": [os.path.join(h["COPILOT_HOME"], n) for n in ("config.json", "settings.json")],
                "grok": [os.path.join(h["GROK_HOME"], n) for n in ("config.toml", "trusted_folders.toml",
                                                                    "disabled-hooks")]}

    def test_each_tools_own_settings_are_not_changed_from_inside(self):
        for tool, files in self.places().items():
            for path in files:
                with self.subTest(tool=tool, path=os.path.basename(path)):
                    self.assertIn("switch off Rulestop", self.command(tool, "rm " + path) or "")
                    self.assertIn("switch off Rulestop", self.command(tool, "echo x >> " + path) or "")
                    self.assertIsNone(self.command(tool, "cat " + path))
            self.assertIsNone(self.command(tool, "echo x >> config.toml"), tool)
        self.assertIn("switch off Rulestop", self.command("codex", "codex features disable hooks") or "")
        self.assertIsNone(self.command("codex", "codex features disable web_search"))

    def test_rarer_ways_to_change_them(self):
        for tool, files in self.places().items():
            path = files[0]
            folder, name = os.path.split(path)
            os.makedirs(folder, exist_ok=True)
            self.put(path, "x")
            for command in ("vim -es -c wq " + path, "ed " + path, "patch %s x.diff" % path,
                            "pushd %s; echo x > %s" % (folder, name), "git -C %s checkout -- %s" % (folder, name),
                            "git -C %s restore %s" % (folder, name)):
                with self.subTest(tool=tool, command=command):
                    self.assertIn("switch off Rulestop", self.command(tool, command) or "")
            for command in ("git -C %s status" % folder, "git -C %s diff %s" % (folder, name), "patch -p1 x.txt x.diff",
                            "pushd %s; ls; cat %s" % (folder, name), "vim notes.txt", "git checkout -- " + name):
                with self.subTest(tool=tool, command=command):
                    self.assertIsNone(self.command(tool, command))
        for command in ("codex --disable hooks exec hi", "codex exec --disable=hooks hi", "codex -c features.hooks=false exec hi"):
            self.assertIn("switch off Rulestop", self.command("codex", command) or "", command)
        for command in ("codex --disable web_search exec hi", "codex -c model=x exec hi", "codex --enable hooks exec hi"):
            self.assertIsNone(self.command("codex", command), command)

    def test_the_file_tool_too(self):
        patch = "*** Begin Patch\n*** Add File: %s\n+x\n*** End Patch\n" % self.places()["codex"][0]
        d = {"session_id": "s1", "cwd": self.p, "hook_event_name": "PreToolUse", "tool_name": "apply_patch",
             "tool_input": {"command": patch}}
        self.assertIn("switch off Rulestop", self.answer(self.adapt("codex", "pre", d), "codex") or "")


class TypedInPieces(SwitchingOff.__bases__[0]):
    """OpenClaw's process tool: a command typed into a running shell a piece at a time is judged as the whole line."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety", "--mode", "stop").returncode, 0)

    def type(self, action="write", process="p1", **params):
        d = {"sessionId": "s1", "cwd": self.p, "toolName": "process",
             "params": dict(params, action=action, sessionId=process)}
        r = self.adapt("openclaw", "pre", d)
        return json.loads(r.stdout).get("reason")

    def test_a_push_in_two_pieces_is_held_at_the_piece_that_completes_it(self):
        self.assertIsNone(self.type(data="git pu"))
        self.assertIn("Push stopped", self.type(data="sh origin main\n") or "")

    def test_an_enter_alone_judges_what_was_typed(self):
        self.assertIsNone(self.type(data="git "))
        self.assertIsNone(self.type(data="push", process="p2"))
        self.assertIsNone(self.type("send-keys", keys=["Enter"], process="p2"))
        self.assertIn("Push stopped", self.type(data="push origin main") or "")

    def test_a_line_broken_with_a_backslash_is_one_line(self):
        self.assertIsNone(self.type(data="git \\\n"))
        self.assertIn("Push stopped", self.type("submit", data="push origin main") or "")

    def test_ordinary_pieces_pass_and_a_line_end_starts_afresh(self):
        self.assertIsNone(self.type(data="git st"))
        self.assertIsNone(self.type(data="atus\n"))
        self.assertIsNone(self.type(data="echo git"))
        self.assertIsNone(self.type(data=" push\n"))
        self.assertIsNone(self.type("submit", data="push origin main is what I will ask about", process="p3"))

    def test_another_shell_and_a_cancelled_line_do_not_count(self):
        self.assertIsNone(self.type(data="git "))
        self.assertIsNone(self.type("submit", data="ls", process="p2"))
        self.assertIsNone(self.type("send-keys", keys=["C-c"]))
        self.assertIsNone(self.type("submit", data="push origin main"))

    def test_a_refused_piece_is_not_kept(self):
        self.assertIsNone(self.type(data="git pu"))
        self.assertIn("Push stopped", self.type(data="sh origin main\n") or "")
        self.assertIsNone(self.type("submit", data="ll"))


if __name__ == "__main__":
    unittest.main()
