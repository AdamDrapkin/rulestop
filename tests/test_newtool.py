"""A new or renamed tool is watched: an invented one that carries a command, a file to write or a message is judged
like the known one, and known harmless ones leave the hook line before Python starts."""
import json, os, subprocess, sys, unittest

from test_claims import BASH, ROOT, S, Base

sys.path.insert(0, S)
import backstop  # noqa: E402

HARMLESS = ("Glob", "Grep", "LS", "WebSearch", "WebFetch", "ToolSearch", "TodoWrite", "TaskList", "TaskGet", "Skill",
            "NotebookRead", "AskUserQuestion", "ListMcpResourcesTool")


def hooks():
    with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
        return json.load(f)["hooks"]


class Invented(Base):
    def test_a_command_is_judged_as_a_command(self):
        for tool, ti in (("RunIt", {"command": "git push origin main"}), ("Shell", {"cmd": "rm -rf .rulestop"}),
                         ("ShowIt", {"command": ["git", "push", "origin", "main"]})):
            with self.subTest(tool):
                self.assertRefused(self.hook(tool, ti))
        self.assertAllowed(self.hook("RunIt", {"command": "echo hi"}))

    def test_a_file_to_write_is_judged_as_a_write(self):
        rules = os.path.join(self.p, "RULES.md")
        for ti in ({"file_path": rules, "content": "x"}, {"path": os.path.join(self.p, ".rulestop", "enforcement.json"), "new_string": "x", "old_string": "y"},
                   {"filename": rules}):
            with self.subTest(ti):
                self.assertRefused(self.hook("PutFile", ti))
        self.assertAllowed(self.hook("PutFile", {"file_path": os.path.join(self.p, "a.md"), "content": "x"}))
        self.assertAllowed(self.hook("ReadFile", {"file_path": rules}))

    def test_a_message_is_judged_as_a_sending_tool(self):
        self.assertAllowed(self.hook("Ping", {"to": "a@example.invalid", "message": "hello there"}))
        self.assertIn("mcp__new__send_message", self.log())

    def test_the_fallback_knows_them_too(self):
        self.assertEqual(backstop.group_of({"tool_name": "RunIt", "tool_input": {"command": "git push"}}, self.p), "gate")
        self.assertEqual(backstop.group_of({"tool_name": "PutFile", "tool_input": {
            "path": os.path.join(self.p, "RULES.md"), "content": ""}}, self.p), "protect")
        self.assertEqual(backstop.group_of({"tool_name": "Ping", "tool_input": {"to": "a", "message": "b"}}, self.p), "protect")


class OtherWords(Base):
    """The same three things under other field names: a renamed tool seldom keeps its fields."""
    def names(self, tool, ti):
        return [n for n, _ in backstop.as_known(tool, ti)]

    def test_a_command_under_another_name(self):
        for ti in ({"script": "git push"}, {"commands": ["ls", "git push"]}, {"command_line": "git push"},
                   {"commandLine": "git push"}, {"args": {"command": "git push"}}, {"code": "git push"}):
            with self.subTest(ti):
                self.assertRefused(self.hook("RunShell", ti))
        self.assertEqual(self.names("ShowSnippet", {"code": "git push"}), [])

    def test_a_file_under_another_name(self):
        rules, settings = os.path.join(self.p, "RULES.md"), os.path.join(self.p, ".rulestop", "enforcement.json")
        patch = "*** Begin Patch\n*** Update File: %s\n@@\n-a\n+b\n*** End Patch" % rules
        for tool, ti in (("WriteFile", {"filePath": rules, "content": "x"}), ("WriteFile", {"absolute_path": rules, "content": "x"}),
                         ("Patch", {"file_path": settings, "old_str": "a", "new_str": "b"}),
                         ("Patch", {"filePath": settings, "oldString": "a", "newString": "b"}), ("Patch", {"path": rules, "diff": "-a\n+b"}),
                         ("ApplyPatch", {"patch": patch}), ("ApplyPatch", {"input": patch}),
                         ("ApplyDiff", {"diff": "--- a/RULES.md\n+++ b/RULES.md\n@@\n-a\n+b\n"}),
                         ("MoveFile", {"source": rules, "destination": "x.md"}), ("DeleteFiles", {"paths": ["a.md", rules]})):
            with self.subTest(tool=tool, ti=ti):
                self.assertRefused(self.hook(tool, ti))
        fine = os.path.join(self.p, "a.md")
        self.assertAllowed(self.hook("ApplyPatch", {"patch": patch.replace(rules, fine)}))
        self.assertAllowed(self.hook("MoveFile", {"source": fine, "destination": "x.md"}))

    def test_looking_is_not_writing(self):
        for tool, ti in (("search", {"path": "RULES.md", "text": "never"}), ("read_file", {"filePath": "RULES.md"}),
                         ("list_files", {"paths": ["RULES.md"]})):
            with self.subTest(tool):
                self.assertEqual(self.names(tool, ti), [])


class HookLine(Base):
    """The real lines of hooks.json, with a Python that only says it was started."""
    def setUp(self):
        super().setUp()
        self.mark = os.path.join(self.top, "started")
        bin_ = os.path.join(self.top, "bin")
        os.makedirs(bin_)
        for name in ("python3", "python"):
            with open(os.path.join(bin_, name), "w") as f:
                f.write('#!/bin/sh\necho x >> "%s"\n' % self.mark.replace("\\", "/"))
            os.chmod(os.path.join(bin_, name), 0o755)
        self.env.update(PATH=bin_ + os.pathsep + self.env["PATH"], CLAUDE_PLUGIN_ROOT=ROOT)

    def started(self, command, given):
        if os.path.exists(self.mark):
            os.remove(self.mark)
        r = subprocess.run([BASH, "-c", command], env=self.env, cwd=self.p, input=given, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return os.path.exists(self.mark)

    def guards(self):
        found = hooks()
        return [(e, found[e][0]["hooks"][0]["command"]) for e in ("PreToolUse", "PostToolUse", "PostToolUseFailure")]

    def test_every_tool_reaches_the_line(self):
        for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
            self.assertEqual(hooks()[event][0]["matcher"], ".*")

    def test_harmless_ones_leave_before_python(self):
        for event, command in self.guards():
            for tool in HARMLESS + ("Read",):
                for sep in ((",", ":"), (", ", ": ")):
                    with self.subTest((event, tool, sep)):
                        given = json.dumps({"session_id": "s", "tool_name": tool, "tool_input": {"a": "b"}}, separators=sep)
                        self.assertFalse(self.started(command, given))

    def test_every_other_one_starts_it(self):
        for event, command in self.guards():
            for given in ({"tool_name": "Frobnicate", "tool_input": {"command": "x"}},
                          {"tool_name": "Bash", "tool_input": {"command": "ls"}},
                          {"tool_name": "Frob", "tool_input": {"tool_name": "Glob", "tool_input": {}}},
                          {"tool_input": {"tool_name": "Glob"}, "tool_name": "Frob"},
                          {"tool_name": "GlobAndRun", "tool_input": {}},
                          {"tool_name": "mcp__x__Read", "tool_input": {}}):
                with self.subTest((event, given)):
                    self.assertTrue(self.started(command, json.dumps(given, separators=(",", ":"))))

    def test_read_keeps_its_own_group_and_condition(self):
        group = hooks()["PreToolUse"][1]
        self.assertEqual(group["matcher"], "Read")
        self.assertIn('packs.json" ] || [ -f "$CLAUDE_PROJECT_DIR/.git" ] || exit 0', group["hooks"][0]["command"])


class Cursor(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("connect.py", "cursor")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.p, ".cursor", "hooks.json"), encoding="utf-8") as f:
            self.entry = json.load(f)["hooks"]["preToolUse"][-1]

    def pre(self, tool, ti):
        d = {"conversation_id": "c1", "workspace_roots": [self.p], "cwd": self.p, "hook_event_name": "preToolUse",
             "tool_name": tool, "tool_input": ti}
        r = subprocess.run([BASH, "-c", self.entry["command"]], cwd=self.p, env=self.env, input=json.dumps(d),
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["permission"]

    def test_every_tool_is_watched(self):
        self.assertNotIn("matcher", self.entry)
        self.assertEqual(self.pre("RunIt", {"command": "git push origin main"}), "deny")
        self.assertEqual(self.pre("RunIt", {"command": "echo hi"}), "allow")

    def test_what_has_its_own_event_or_only_reads_leaves_early(self):
        for tool in ("Read", "Grep", "Shell", "MCP:thing"):
            with self.subTest(tool):
                self.assertEqual(self.pre(tool, {"command": "git push origin main"}), "allow")


if __name__ == "__main__":
    unittest.main()
