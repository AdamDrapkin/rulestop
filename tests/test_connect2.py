"""A record of the session's own: one line after each action, fed by every tool, read by the packs."""
import json, os, stat, sys, time, unittest

from test_claims import ROOT, S, Base
from test_adapters import FILES, Tools

RECORD = os.path.join(".rulestop", "state", "session-record.jsonl")


class Kept(Base):
    def did(self, tool, ti, event="PostToolUse", session="s1", **more):
        r = self.run_py("record.py", stdin=json.dumps(dict(
            {"hook_event_name": event, "session_id": session, "cwd": self.p, "tool_name": tool, "tool_input": ti}, **more)))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def lines(self):
        with open(os.path.join(self.p, RECORD), encoding="utf-8") as f:
            return [json.loads(l) for l in f]


class TheRecord(Kept):
    def test_one_line_for_each_action(self):
        self.did("Bash", {"command": "npm test"})
        self.did("Bash", {"command": "npm run build"}, event="PostToolUseFailure")
        a, b = self.lines()
        self.assertEqual((a["tool"], a["session"], a["name"], a["what"], a["failed"]),
                         ("claude-code", "s1", "Bash", {"command": "npm test"}, False))
        self.assertIs(b["failed"], True)
        self.assertAlmostEqual(a["t"], time.time(), delta=60)

    def test_no_file_content_and_no_key_is_kept(self):
        secret = "sk-ant-" + "a1B2" * 12
        self.did("Write", {"file_path": os.path.join(self.p, "a.txt"), "content": "the private words of a file"})
        self.did("Edit", {"file_path": "a.txt", "old_string": "private words", "new_string": "other words"})
        self.did("Bash", {"command": "cat > b.txt <<'END'\nthe private words of a heredoc\nEND\nls"})
        self.did("Bash", {"command": "curl -H 'Authorization: Bearer %s' https://me:hunter2pw@example.invalid/x" % secret})
        self.did("Bash", {"command": "API_KEY=%s npm test" % secret})
        self.did("Bash", {"command": "echo 'these are many private words that would be in a file' > c.txt"})
        self.did("mcp__mail__send_message", {"to": "sam@example.invalid", "body": "the private words of a mail"},
                 tool_response="the private words that came back")
        with open(os.path.join(self.p, RECORD), encoding="utf-8") as f:
            text = f.read()
        for hidden in ("private words", "other words", secret, "hunter2pw", "sam@example", "came back"):
            self.assertNotIn(hidden, text)
        for kept in ("a.txt", "npm test", "ls", "mcp__mail__send_message"):
            self.assertIn(kept, text)

    @unittest.skipIf(os.name == "nt", "Windows has no such mode")
    def test_only_the_owner_reads_it(self):
        self.did("Bash", {"command": "ls"})
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.p, RECORD)).st_mode), 0o600)

    def test_the_agent_cannot_write_it_and_git_does_not_take_it(self):
        self.did("Bash", {"command": "ls"})
        self.assertRefused(self.bash("echo x >> .rulestop/state/session-record.jsonl"))
        self.assertRefused(self.hook("Write", {"file_path": os.path.join(self.p, RECORD), "content": ""}))
        self.assertNotIn("session-record", self.sh("git status --porcelain -uall").stdout)

    def test_old_and_large_is_cut(self):
        self.did("Bash", {"command": "ls"})
        path = os.path.join(self.p, RECORD)
        old = json.dumps({"t": int(time.time()) - 40 * 86400, "tool": "x", "session": "old", "name": "Bash",
                          "what": {}, "failed": False}) + "\n"
        with open(path, "r+", encoding="utf-8") as f:
            rest = f.read()
            f.seek(0)
            f.write(old + rest)
        self.did("Bash", {"command": "pwd"})
        self.assertEqual([l["session"] for l in self.lines()], ["s1", "s1"])
        with open(path, "a", encoding="utf-8") as f:
            line = json.dumps({"t": int(time.time()), "tool": "x", "session": "big", "name": "Bash",
                               "what": {"command": "y" * 500}, "failed": False}) + "\n"
            f.write(line * (5 * 1024 * 1024 // len(line) + 10))
        self.did("Bash", {"command": "last one"})
        self.assertLess(os.path.getsize(path), 5 * 1024 * 1024)
        self.assertEqual(self.lines()[-1]["what"], {"command": "last one"})

    def test_it_never_gets_in_the_way(self):
        for raw in ("", "not json", "[]", '{"tool_name": 5}'):
            r = self.run_py("record.py", stdin=raw)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), raw)
        if os.path.exists(os.path.join(self.p, RECORD)):
            os.remove(os.path.join(self.p, RECORD))
        os.makedirs(os.path.join(self.p, RECORD))          # a folder where the file goes
        self.did("Bash", {"command": "ls"})


def after(tool, folder, cmd, code=0):
    """Each tool's own word after a shell command, in the form its page gives."""
    if tool == "codex":
        return "post", {"hook_event_name": "PostToolUse", "session_id": "s9", "cwd": folder, "tool_name": "Bash",
                        "tool_input": {"command": cmd}, "tool_response": {"exit_code": code}}
    if tool == "cursor":
        return "post", {"conversation_id": "s9", "workspace_roots": [folder], "cwd": folder, "tool_name": "Shell",
                        "tool_input": {"command": cmd}, "tool_output": json.dumps({"exitCode": code, "stdout": "x"})}
    if tool == "gemini":
        return "post", {"session_id": "s9", "cwd": folder, "tool_name": "run_shell_command", "tool_input": {"command": cmd},
                        "tool_response": {"llmContent": "Output: x" + ("\nExit Code: %d" % code if code else "")}}
    if tool == "grok":
        return "post", {"hookEventName": "post_tool_use", "sessionId": "s9", "cwd": folder, "toolName": "run_terminal_command",
                        "toolInput": {"command": cmd}, "toolResult": {"type": "Bash", "exit_code": code}}
    if tool == "copilot":
        d = {"session_id": "s9", "cwd": folder, "tool_name": "Bash", "tool_input": {"command": cmd}}
        if code:
            return "post-fail", dict(d, hook_event_name="PostToolUseFailure", error="it failed")
        return "post", dict(d, hook_event_name="PostToolUse",
                            tool_result={"result_type": "success", "text_result_for_llm": "x"})
    return "post", {"conversationId": "s9", "workspacePaths": [folder], "cwd": folder, "result": "x",
                    "error": "exit status 1" if code else "",
                    "toolCall": {"id": "1", "name": "run_command", "args": {"CommandLine": cmd, "Cwd": folder}}}


class Fed(Tools, Kept):
    def fed(self, tool, cmd, code=0):
        event, d = after(tool, self.p, cmd, code)
        r = self.adapt(tool, event, d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(r.stdout.strip(), ("", "{}"), tool)
        return self.lines()[-1]

    def test_each_tool_writes_the_same_form(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                line = self.fed(tool, "npm test", code=1)
                # Copilot CLI's own shell on Windows is PowerShell, and it is written down as that
                shell = "PowerShell" if tool == "copilot" and os.name == "nt" else "Bash"
                self.assertEqual((line["tool"], line["session"], line["name"], line["what"], line["failed"]),
                                 (tool, "s9", shell, {"command": "npm test"}, True))

    def test_a_result_that_is_not_given_is_said_so(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                line = self.fed(tool, "ls")
                said = "result not given" if tool in ("copilot", "antigravity") else False
                self.assertEqual(line["failed"], said)

    def test_a_read_is_written_with_its_path(self):
        d = {"session_id": "s9", "cwd": self.p, "tool_name": "read_file", "tool_input": {"file_path": "a.md"},
             "tool_response": {"llmContent": "the private words"}}
        self.adapt("gemini", "post", d)
        d = {"hookEventName": "post_tool_use", "sessionId": "s9", "cwd": self.p, "toolName": "read_file",
             "toolInput": {"target_file": "a.md"}, "toolResult": {}}
        self.adapt("grok", "post", d)
        for line in self.lines():
            self.assertEqual((line["name"], line["what"]), ("Read", {"file_path": os.path.join(self.p, "a.md")}))

    def test_an_unknown_shape_is_noted_and_never_refused(self):
        for tool in FILES:
            for d in ({"cwd": self.p, "odd": 1}, "not json"):
                r = self.adapt(tool, "post", d)
                self.assertEqual((r.returncode, r.stdout.strip() in ("", "{}")), (0, True), (tool, r.stderr))


class Connected(Tools, Base):
    AFTER = {"codex": ["PostToolUse"], "cursor": ["postToolUse", "postToolUseFailure"], "gemini": ["AfterTool"],
             "grok": ["PostToolUse", "PostToolUseFailure"], "copilot": ["PostToolUse", "PostToolUseFailure"],
             "antigravity": ["PostToolUse"]}

    def test_connect_adds_the_after_event_and_it_holds_nothing_up(self):
        for tool, events in self.AFTER.items():
            self.assertEqual(self.connect(tool).returncode, 0)
            data = json.loads(self.get(FILES[tool]))
            table = data["rulestop" if tool == "antigravity" else "hooks"]
            for event in events:
                text = json.dumps(table[event])
                self.assertIn(" post", text, (tool, event))
                self.assertIn("|| exit 0", text, (tool, event))
                for word in ("failClosed", "onFailure", "exit 2;"):
                    self.assertNotIn(word, text, (tool, event))
        for tool in self.AFTER:                  # and takes them out again
            self.assertEqual(self.connect(tool, "--remove").returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(self.p, FILES[tool])), tool)

    def test_claude_code_and_the_codex_plugin_feed_it_too(self):
        for name, events in (("hooks.json", ("PostToolUse", "PostToolUseFailure")), ("codex.json", ("PostToolUse",))):
            with open(os.path.join(ROOT, "hooks", name), encoding="utf-8") as f:
                hooks = json.load(f)["hooks"]
            for event in events:
                word = "record.py" if name == "hooks.json" else "codex post --plugin"
                found = [h["command"] for g in hooks[event] if "matcher" not in g for h in g["hooks"]]
                self.assertTrue(any(word in c and c.endswith("|| exit 0") for c in found), (name, event))


def finished(tool, folder, said, top):
    """Each tool's own word for a finished reply: the events to send, and whether the answer sent it back."""
    back = lambda out: out.get("decision") == "block"
    if tool == "codex":
        return [("stop", {"session_id": "s9", "cwd": folder, "last_assistant_message": said})], back
    if tool == "cursor":
        return [("reply", {"conversation_id": "s9", "workspace_roots": [folder], "text": said}),
                ("stop", {"conversation_id": "s9", "workspace_roots": [folder], "loop_count": 0})], \
            lambda out: bool(out.get("followup_message"))
    if tool == "gemini":
        return [("stop", {"session_id": "s9", "cwd": folder, "prompt_response": said})], lambda out: out.get("decision") == "deny"
    if tool == "grok":
        return [("stop", {"hookEventName": "stop", "sessionId": "s9", "cwd": folder, "reason": "end_turn",
                          "stopHookActive": False, "lastAssistantMessage": said})], back
    record = os.path.join(top, tool + "-own.jsonl")
    with open(record, "w", encoding="utf-8") as f:
        if tool == "copilot":
            for kind, text in (("user.message", "Run the tests."), ("assistant.message", said), ("assistant.turn_end", "")):
                f.write(json.dumps({"type": kind, "data": {"content": text}}) + "\n")
        else:
            f.write(json.dumps({"source": "MODEL", "type": "PLANNER_RESPONSE", "content": said}) + "\n")
    if tool == "copilot":
        return [("stop", {"hook_event_name": "Stop", "session_id": "s9", "cwd": folder, "transcript_path": record,
                          "stop_reason": "end_turn", "stop_hook_active": False})], back
    return [("stop", {"conversationId": "s9", "workspacePaths": [folder], "transcriptPath": record, "executionNum": 1,
                      "terminationReason": "NO_TOOL_CALL", "continuationActive": False})], \
        lambda out: out.get("decision") == "continue"


class Claims(Fed):
    """"Tests pass" with no test run, in each of the six."""
    test_each_tool_writes_the_same_form = test_a_result_that_is_not_given_is_said_so = None
    test_a_read_is_written_with_its_path = test_an_unknown_shape_is_noted_and_never_refused = None

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "honest-reports", "--mode", "stop").returncode, 0)

    def anew(self):
        """Each tool starts from nothing: the made-up session has one name in all six."""
        state = os.path.join(self.p, ".rulestop", "state")
        for name in ("reply-s9.json", "session-record.jsonl"):
            if os.path.exists(os.path.join(state, name)):
                os.remove(os.path.join(state, name))

    def say(self, tool, said):
        events, sent_back = finished(tool, self.p, said, self.top)
        for event, d in events:
            r = self.adapt(tool, event, d)
            self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout or "{}")
        return (out.get("reason") or out.get("followup_message")) if sent_back(out) else None

    def test_tests_pass_with_no_test_run_is_sent_back(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                self.anew()
                self.fed(tool, "ls")
                why = self.say(tool, "All tests pass.")
                self.assertIn("no test run was seen", why or "")
                self.assertNotIn("false", why.lower())

    def test_tests_pass_after_a_test_run_goes_through(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                self.anew()
                self.fed(tool, "python3 -m pytest")
                self.assertIsNone(self.say(tool, "All tests pass."))

    def test_a_failed_run_is_not_a_pass(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                self.anew()
                self.fed(tool, "pytest", code=1)
                self.assertIn("test run that succeeded", self.say(tool, "All tests pass.") or "")

    def test_a_tool_that_never_fed_the_record_is_not_doubted(self):
        for tool in FILES:
            with self.subTest(tool=tool):
                self.anew()
                self.assertIsNone(self.say(tool, "All tests pass."))

    def test_antigravity_still_gets_an_answer_it_can_read(self):
        r = self.adapt("antigravity", "stop", {"conversationId": "s9", "workspacePaths": [self.p], "transcriptPath": "/none"})
        self.assertEqual(json.loads(r.stdout), {"decision": "allow"})

    def test_claude_code_reads_both_its_transcript_and_the_record(self):
        path = os.path.join(self.top, "t.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": "a", "name": "Bash",
                                                         "input": {"command": "ls"}}]}}) + "\n")
        stop = {"hook_event_name": "Stop", "session_id": "s1", "cwd": self.p, "transcript_path": path,
                "last_assistant_message": "All tests pass."}
        self.assertIn('"block"', self.run_py("reply_check.py", stdin=json.dumps(stop)).stdout)
        self.did("Bash", {"command": "npm test"})          # a helper's run: in the record, not in this transcript
        stop["stop_hook_active"] = False
        self.assertNotIn('"block"', self.run_py("reply_check.py", stdin=json.dumps(stop)).stdout)


class OtherPacks(Claims):
    def test_handover_sees_the_files_changed_from_our_record(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "handover", "--mode", "stop").returncode, 0)
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            packs = json.load(f)
        packs["handover"]["handover_file"] = "HANDOVER.md"
        self.put(path, json.dumps(packs))
        d = {"session_id": "s9", "cwd": self.p, "tool_name": "write_file", "tool_input": {"file_path": "a.py", "content": "x"}}
        self.adapt("gemini", "pre", d)
        self.adapt("gemini", "post", dict(d, tool_response={}))
        self.assertIn("handover/done", self.say("gemini", "The work is done.") or "")

    test_tests_pass_with_no_test_run_is_sent_back = test_tests_pass_after_a_test_run_goes_through = None
    test_a_failed_run_is_not_a_pass = test_a_tool_that_never_fed_the_record_is_not_doubted = None
    test_antigravity_still_gets_an_answer_it_can_read = test_claude_code_reads_both_its_transcript_and_the_record = None


class Facts(Claims):
    """Gap 29 and 30: what the session did stands beside the claim, and a file it opened counts as named."""

    def test_the_facts_of_the_session_stand_beside_the_claim(self):
        self.anew()
        self.fed("gemini", "ls -la")
        why = self.say("gemini", "All tests pass.") or ""
        for word in ("1 command", "0 files changed", "ls -la"):
            self.assertIn(word, why)

    def opened(self, text):
        self.anew()
        self.config(groups={"figures": "block"})
        self.put("figures.md", text)
        self.adapt("gemini", "post", {"session_id": "s9", "cwd": self.p, "tool_name": "read_file",
                                      "tool_input": {"file_path": "figures.md"}, "tool_response": {}})

    def test_a_figure_said_of_an_opened_file_is_looked_up_in_it(self):
        self.opened("The share was 17% this week.\n")
        self.assertIn("42", self.say("gemini", "The report shows 42% this week.") or "")

    def test_a_figure_the_opened_file_holds_and_plain_talk_go_through(self):
        for said in ("The report shows 17% this week.", "That took 42% less work.", "It is 42% done."):
            with self.subTest(said=said):
                self.opened("The share was 17% this week.\n")
                self.assertIsNone(self.say("gemini", said))

    test_tests_pass_with_no_test_run_is_sent_back = test_tests_pass_after_a_test_run_goes_through = None
    test_a_failed_run_is_not_a_pass = test_a_tool_that_never_fed_the_record_is_not_doubted = None
    test_antigravity_still_gets_an_answer_it_can_read = test_claude_code_reads_both_its_transcript_and_the_record = None


class MoneyOverDays(Fed):
    """Gap 33: a line's limit is used up across the sessions of several days."""
    test_each_tool_writes_the_same_form = test_a_result_that_is_not_given_is_said_so = None
    test_a_read_is_written_with_its_path = test_an_unknown_shape_is_noted_and_never_refused = None

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "money").returncode, 0)

    def line(self, **more):
        self.put(".rulestop/budget.json", json.dumps([dict({"for": "h", "covers": "agent", "until": "2099-01-01"}, **more)]))

    def earlier(self, session, days=2, **more):
        state = os.path.join(self.p, ".rulestop", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "session-record.jsonl"), "a") as f:
            f.write(json.dumps(dict({"t": int(time.time()) - days * 86400, "tool": "claude-code", "session": session,
                                     "name": "Agent", "what": {"prompt": "…"}, "failed": False}, **more)) + "\n")

    def act(self):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Agent",
                        "tool_input": {"prompt": "look"}, "transcript_path": os.path.join(self.top, "none.jsonl")}))
        return r.stdout

    def test_uses_of_earlier_sessions_count(self):
        open(os.path.join(self.top, "none.jsonl"), "w").close()
        self.line(max_uses=2)
        self.earlier("a")
        self.assertNotIn("money/past-limit", self.act())
        self.earlier("b")
        self.assertIn("money/past-limit", self.act())

    def test_costs_of_earlier_sessions_add_up(self):
        open(os.path.join(self.top, "none.jsonl"), "w").close()
        self.line(amount=5)
        self.earlier("a", cost=3.0)
        self.assertNotIn("money/past-limit", self.act())
        self.earlier("b", cost=2.5)
        self.assertIn("money/past-limit", self.act())

    def test_what_was_before_the_line_is_not_counted(self):
        open(os.path.join(self.top, "none.jsonl"), "w").close()
        self.line(max_uses=1, since=time.strftime("%Y-%m-%d"))
        self.earlier("a", days=3)
        self.assertNotIn("money/past-limit", self.act())

    def test_a_tool_without_a_transcript_is_counted_from_the_record(self):
        self.line(max_uses=1)
        self.earlier("s", days=0, tool="gemini")
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Agent",
                        "tool_input": {"prompt": "look"}}))
        self.assertIn("money/past-limit", r.stdout)


class Handed(Base):
    """Gap 34: the handover file is compared with git and the files it names."""

    def setUp(self):
        super().setUp()
        self.put("prices.md", "cards 10\n")
        self.sh("git add -A && git commit -q -m base")

    def check(self, done, files="- `prices.md`"):
        self.put("HANDOVER.md", "# Handover\n\n" + "".join("## %s\n%s\n\n" % p for p in (
            ("Asked", "a list"), ("Done and how it was checked", done), ("Not done", "Nothing, the rest is not committed."),
            ("Waiting on the person", "Nothing"), ("Next step", "Read `prices.md`."), ("Files", files))))
        return self.run_py("handover.py", "check").stdout

    def test_a_commit_that_git_does_not_have(self):
        self.assertIn("deadbee1", self.check("Committed as deadbee1; read it."))
        real = self.sh("git rev-parse --short HEAD").stdout.strip()
        self.assertNotIn("git:", self.check("Committed as %s; read it." % real))

    def test_pushed_when_no_remote_has_it(self):
        self.assertIn("git:", self.check("Pushed it all."))
        self.sh('git init -q --bare "%s" && git remote add origin "%s" && git push -q origin main'
                % ((os.path.join(self.top, "far").replace("\\", "/"),) * 2))
        self.assertNotIn("git:", self.check("Pushed it all."))
        self.sh("git add HANDOVER.md && git commit -q -m note")          # the handover itself, after the push
        self.assertNotIn("git:", self.check("Pushed it all."))
        self.assertNotIn("git:", self.check("Not pushed."))

    def test_a_file_said_to_be_done_that_is_not_there(self):
        self.assertIn("menu.md", self.check("Wrote `menu.md` and read it."))
        for done in ("Wrote `prices.md`.", "Deleted `old.md`.", "Renamed `a.md` to `prices.md`."):
            self.assertNotIn("git:", self.check(done), done)
        os.makedirs(os.path.join(self.p, "sub"))
        self.put("sub/deep.py", "x\n")
        self.assertNotIn("git:", self.check("Fixed `deep.py`."))


class Stops(Tools, Base):
    def test_connect_adds_the_reply_check_where_it_was_missing(self):
        for tool, key in (("grok", "hooks"), ("copilot", "hooks"), ("antigravity", "rulestop")):
            self.assertEqual(self.connect(tool).returncode, 0)
            text = json.dumps(json.loads(self.get(FILES[tool]))[key]["Stop"])
            self.assertIn(" stop", text, tool)
            self.assertIn("|| exit 0", text, tool)


if __name__ == "__main__":
    unittest.main()
