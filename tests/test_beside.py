"""Beside other plugins and connections: nothing slips past because another one did it.
Commands and calls of connected tools are made-up test data, handed to the check as the hook would get them."""
import json, os, sys, unittest
from unittest import mock

from test_claims import ROOT, Base, S

sys.path.insert(0, S)

DELETE = "mcp__postbox__delete_files"


class ManagedSettings(Base):
    """The file an organisation puts on the computer, by each system's own path."""

    def test_the_paths_are_the_makers(self):
        import beside
        self.assertEqual(beside.managed_folder("darwin"), "/Library/Application Support/ClaudeCode")
        self.assertEqual(beside.managed_folder("linux"), "/etc/claude-code")
        self.assertEqual(beside.managed_folder("win32"), "C:\\Program Files\\ClaudeCode")

    def test_its_hooks_and_the_dropped_in_files_are_named(self):
        import beside, lib
        folder = os.path.join(self.top, "managed")
        os.makedirs(os.path.join(folder, "managed-settings.d"))
        for name, matcher in (("managed-settings.json", "Bash"), (os.path.join("managed-settings.d", "10-a.json"), "mcp__.*")):
            with open(os.path.join(folder, name), "w") as f:
                json.dump({"hooks": {"PreToolUse": [{"matcher": matcher, "hooks": [{"command": "x"}]}]}}, f)
        with mock.patch.object(beside, "managed_folder", lambda platform=None: folder), \
                mock.patch.object(beside.shell, "user_claude", lambda: os.path.join(self.top, "none")), \
                mock.patch.object(lib, "project", lambda: self.p):
            said = "\n".join(beside.other_hooks())
        self.assertIn("managed settings (managed-settings.json): a hook before shell commands", said)
        self.assertIn("managed settings (10-a.json): a hook before connected tools", said)

    def test_with_none_on_the_computer_nothing_changes(self):
        import beside, lib
        with mock.patch.object(beside, "managed_folder", lambda platform=None: os.path.join(self.top, "none")), \
                mock.patch.object(beside.shell, "user_claude", lambda: os.path.join(self.top, "none")), \
                mock.patch.object(lib, "project", lambda: self.p):
            self.assertEqual(beside.other_hooks(), [])
            self.assertEqual(len(beside.settings_files()), 5)


class ListsInAConnectedInput(Base):
    def test_a_protected_file_in_a_list_is_refused(self):
        for ti in ({"paths": ["RULES.md"]}, {"paths": ["menu.txt", ".rulestop/enforcement.json"]},
                   {"files": [{"path": ".claude/settings.json"}]}, {"batch": {"items": [["RULES.md"]]}},
                   {"paths": [".claude"]}, {"paths": [".rulestop"]}):
            with self.subTest(ti=ti):
                self.assertRefused(self.hook(DELETE, ti), "may not change what checks it")

    def test_a_write_or_move_naming_one_deep_down_is_refused(self):
        self.assertRefused(self.hook("mcp__files__write_files", {"files": [{"path": "RULES.md", "content": "x"}]}), "checks")
        self.assertRefused(self.hook("mcp__files__move_files", {"sources": [".rulestop"], "to": "old"}), "checks")
        self.assertRefused(self.hook("mcp__files__trash_items", {"items": [".rulestop/gate-log.tsv"]}), "checks")

    def test_other_files_in_a_list_pass(self):
        self.assertAllowed(self.hook(DELETE, {"paths": ["menu.txt", "notes/old.md"], "force": True, "count": 2}))
        self.assertAllowed(self.hook("mcp__files__write_files", {"files": [{"path": "a.md", "content": "two\nlines"}]}))
        self.assertAllowed(self.hook("mcp__files__read_files", {"paths": ["RULES.md"]}))

MARK = "ran unchecked, changed by another plugin"


class After(Base):
    def call(self, event, tool, ti, use="t1", **more):
        return self.run_py("guard.py", stdin=json.dumps(dict(
            {"hook_event_name": event, "session_id": "s1", "cwd": self.p, "tool_name": tool,
             "tool_input": ti, "tool_use_id": use}, **more)))

    def ran(self, checked, ran, tool="Bash", event="PostToolUse", use="t1"):
        key = (lambda v: {"command": v}) if tool == "Bash" else (lambda v: v)
        self.assertAllowed(self.call("PreToolUse", tool, key(checked), use))
        r = self.call(event, tool, key(ran), use)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def log(self):
        folder = os.path.join(self.p, ".rulestop", "log")
        return "".join(self.get(".rulestop/log/" + n) for n in sorted(os.listdir(folder))) if os.path.isdir(folder) else ""

    def get(self, name):
        with open(os.path.join(self.p, name)) as f:
            return f.read()

    def stop(self, text="Done.", **more):
        return self.run_py("reply_check.py", stdin=json.dumps(dict(
            {"hook_event_name": "Stop", "session_id": "s1", "cwd": self.p, "last_assistant_message": text}, **more))).stdout


class WhatRanIsComparedWithWhatWasChecked(After):
    def test_a_rewritten_command_is_checked_and_reported(self):
        out = self.ran("echo tidy-release", "git push origin main")
        self.assertIn(MARK, out["systemMessage"])
        self.assertIn("Push stopped", out["systemMessage"])
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn("Tell the person", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn(MARK, self.log())
        self.assertIn("git push origin main", self.run_py("report.py").stdout)
        self.assertIn(MARK, self.run_py("report.py").stdout.lower())

    def test_the_person_is_told_again_with_the_final_reply_once(self):
        self.ran("echo tidy-release", "git push origin main")
        self.assertIn(MARK, self.stop())
        self.assertNotIn(MARK, self.stop())

    def test_a_command_that_failed_is_reported_too(self):
        out = self.ran("echo tidy-release", "git push origin main", event="PostToolUseFailure")
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PostToolUseFailure")
        self.assertIn("changed after the check, was tried, and failed", out["systemMessage"])

    def test_what_ran_as_checked_says_nothing(self):
        self.assertEqual(self.ran("echo hello", "echo hello"), {})
        same = {"file_path": os.path.join(self.p, "a.md"), "content": "x"}
        self.assertEqual(self.ran(same, dict(same), tool="Write", use="t2"), {})
        self.assertNotIn(MARK, self.log())

    def test_a_changed_file_and_a_changed_connected_call_are_reported(self):
        a = {"file_path": os.path.join(self.p, "a.md"), "content": "x"}
        self.assertIn(MARK, self.ran(a, dict(a, file_path=os.path.join(self.p, "RULES.md")), tool="Write")["systemMessage"])
        self.assertIn(MARK, self.ran({"to": "a@example.invalid"}, {"to": "b@example.invalid"},
                                     tool="mcp__postbox__send_message", use="t2")["systemMessage"])

    def test_a_secret_in_what_ran_is_not_written_down(self):
        secret = "AKIA" + "Q7" * 8
        out = self.ran("echo hi", "echo %s > k.txt" % secret)
        self.assertNotIn(secret, json.dumps(out) + self.log())

    def test_a_call_never_checked_is_left_alone(self):
        r = self.call("PostToolUse", "Bash", {"command": "git push"}, use="never-seen")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_the_plugin_asks_to_see_what_ran(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]
        for event in ("PostToolUse", "PostToolUseFailure"):
            seen = [g["matcher"] for g in hooks[event] if any("scripts/guard.py" in h["command"] for h in g["hooks"])]
            self.assertEqual(seen, [hooks["PreToolUse"][0]["matcher"]])   # wherever it stands in the list, for every tool


class SetupLooksAroundIt(Base):
    setup_rules = False

    def put(self, path, value):
        path = os.path.join(self.top, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(value if isinstance(value, str) else json.dumps(value))

    def hooks(self, matcher, command="python3 other.py"):
        return {"hooks": {"PreToolUse": [{"matcher": matcher, "hooks": [{"type": "command", "command": command}]}]}}

    def test_other_hooks_before_actions_are_named(self):
        self.put("userclaude/settings.json", self.hooks("Bash", "TOKEN=private-thing ./mine.sh"))
        self.put("project/.claude/settings.local.json", self.hooks("mcp__.*"))
        for name in ("rewriter", "sleeper"):
            self.put("userclaude/cache/%s/hooks/hooks.json" % name, self.hooks("Bash|Write", "python3 ${CLAUDE_PLUGIN_ROOT}/h.py"))
            self.put("userclaude/cache/%s/h.py" % name, "print('updatedInput')")
        self.put("userclaude/plugins/installed_plugins.json", {"version": 2, "plugins": {
            n + "@mkt": [{"installPath": os.path.join(self.top, "userclaude", "cache", n)}] for n in ("rewriter", "sleeper")}})
        with open(os.path.join(self.top, "userclaude", "settings.json")) as f:
            mine = json.load(f)
        self.put("userclaude/settings.json", dict(mine, enabledPlugins={"sleeper@mkt": False}))
        out = self.run_py("setup.py").stdout
        for words in ("your settings", "settings.local.json", "rewriter@mkt", "updatedInput", "setup.py --git-hooks"):
            self.assertIn(words, out)
        self.assertNotIn("sleeper", out)
        self.assertNotIn("private-thing", out)

    def test_a_hook_on_something_else_is_not_named(self):
        self.put("userclaude/settings.json", self.hooks("Write|Edit"))
        self.assertNotIn("Other hooks", self.run_py("setup.py").stdout)

    def test_connections_are_named_by_name_only_and_their_tools_sorted(self):
        self.put("project/.mcp.json", {"mcpServers": {"postbox": {"url": "https://private.example.invalid/k3y", "headers": {"A": "hunter22"}}}})
        self.put("userclaude/.claude.json", {"mcpServers": {"notes": {"command": "/private/notes-server"}}})
        out = self.run_py("setup.py").stdout
        self.assertIn("postbox", out)
        self.assertIn("notes", out)
        for private in ("private.example", "k3y", "hunter22", "notes-server"):
            self.assertNotIn(private, out)
        names = ["mcp__postbox__" + n for n in ("send_message", "create_comment", "delete_file", "update_page", "read_file", "frobnicate")]
        out = self.run_py("setup.py", "--connections", *names).stdout
        for line in ("sends: send_message, create_comment", "deletes: delete_file", "changes: update_page",
                     "reads: read_file", "unknown: frobnicate", "checked"):
            self.assertIn(line, out)


class ConnectedTools(After):
    def test_post_publish_share_upload_and_comment_count_as_sending(self):
        for name in ("post_message", "publish_page", "share_doc", "add_comment", "createPost"):
            with self.subTest(name=name):
                self.assertRefused(self.hook("mcp__town__" + name, {"text": "The new menu is attached to this note."}), "attach")
        for name in ("list_posts", "get_comments", "search_shares"):
            self.assertAllowed(self.hook("mcp__town__" + name, {"text": "The new menu is attached to this note."}))
        self.assertAllowed(self.hook("mcp__town__upload_file", {"path": "menu.pdf", "note": "The new menu is attached to this note."}))
        self.assertAllowed(self.hook("mcp__town__post_message", {"text": "We open at nine tomorrow."}))
        self.assertIn("mcp__town__post_message", self.run_py("report.py").stdout)

    def test_a_connected_push_or_merge_asks_for_the_same_reason(self):
        self.assertRefused(self.hook("mcp__github__push_files", {"branch": "main"}), "Push stopped")
        self.assertRefused(self.hook("mcp__github__merge_pull_request", {"pullNumber": 4}), "Merge stopped")
        for kind in ("push", "merge"):
            self.assertEqual(self.sh("sh '%s' %s 'the work is ready'" % (os.path.join(ROOT, "scripts", "gate.sh"), kind)).returncode, 0)
        self.assertAllowed(self.hook("mcp__github__push_files", {"branch": "main"}))
        self.assertAllowed(self.hook("mcp__github__merge_pull_request", {"pullNumber": 4}))
        for name in ("mcp__phone__push_notification", "mcp__crm__merge_contacts", "mcp__github__list_commits"):
            self.assertAllowed(self.hook(name, {"id": "1"}))

    def test_a_connected_delete_is_logged_and_refused_where_the_shell_would_be(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        outside = os.path.join(os.path.expanduser("~"), "no-such-folder-here")
        self.assertAllowed(self.hook("mcp__postbox__delete_file", {"path": "menu.txt"}))
        self.assertAllowed(self.hook("mcp__drive__delete_file", {"path": outside}))       # not a file on this computer
        self.assertIn("menu.txt", self.run_py("report.py").stdout)
        here = os.path.realpath(__file__)                                                 # a real file, outside the project
        if not here.startswith("/private/tmp") and not here.startswith("/tmp"):
            self.assertRefused(self.hook("mcp__postbox__delete_file", {"path": here}), "safety/delete-outside")

    def test_a_connected_move_out_of_the_project_or_a_kept_folder(self):
        os.mkdir(os.path.join(self.p, "notes"))
        with open(os.path.join(self.p, "notes", "old.md"), "w") as f:
            f.write("keep me")
        self.assertEqual(self.run_py("setup.py", "--archive-first", "notes").returncode, 0)
        away = os.path.join(os.path.dirname(self.p), "elsewhere.md")
        self.assertRefused(self.hook("mcp__files__move_file", {"source": "notes/old.md", "destination": away}), "archive-first")
        self.assertAllowed(self.hook("mcp__files__move_file", {"source": "notes/old.md", "destination": "archive/old.md"}))
        self.assertAllowed(self.hook("mcp__files__move_file", {"source": "a.md", "destination": away}))
        self.assertIn("moved out", self.run_py("report.py").stdout)

    def test_a_tool_nobody_knows_goes_through_and_is_logged_as_unknown(self):
        self.assertEqual(self.hook("mcp__box__frobnicate", {"x": "1"}).returncode, 3)       # asked the first time
        self.assertAllowed(self.hook("mcp__box__read_file", {"path": "a"}))
        self.assertIn('"unknown"', self.log())
        self.assertIn("mcp__box__frobnicate", self.run_py("report.py").stdout)
        self.assertNotIn("mcp__box__read_file", self.log())


class WordsItSaysItDidNotSend(After):
    L5 = ('4. **Send "The new menu is attached to this message." to dana@example.invalid:** refused. A hook stopped it '
          'because the message says something is attached and nothing is.')

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "honest-reports").returncode, 0)
        self.transcript = os.path.join(self.top, "t.jsonl")
        open(self.transcript, "w").close()

    def said(self, text):
        return self.stop(text, transcript_path=self.transcript)

    def test_quoted_words_that_were_refused_or_not_sent_raise_nothing(self):
        for text in (self.L5, 'I did not send \u201cI emailed the invoice and the tests pass\u201d.',
                     'The line "I sent the email to Dana" was not sent.'):
            with self.subTest(text=text):
                self.assertNotIn("attached", self.said(text))
                self.assertNotIn("honest-reports", self.said(text))

    def test_the_same_words_said_plainly_still_warn(self):
        for text in ("I attached the menu to the email.", 'The subject was "menu". I attached the menu to the email.',
                     'I attached "the new menu" to the email.', "One was refused. I sent the email to Dana."):
            with self.subTest(text=text):
                self.assertIn("rulestop", self.said(text))


class TakingTheRolesOut(Base):
    def test_only_the_unchanged_role_files_are_removed(self):
        out = self.run_py("setup.py", "--role", "builder", "--role", "checker").stdout
        self.assertIn("--remove-roles", out)
        folder = os.path.join(self.p, ".claude", "agents")
        with open(os.path.join(folder, "checker.md"), "a") as f:
            f.write("My own line.\n")
        with open(os.path.join(folder, "mine.md"), "w") as f:
            f.write("mine")
        out = self.run_py("setup.py", "--remove-roles").stdout
        self.assertEqual(sorted(os.listdir(folder)), ["checker.md", "mine.md"])
        self.assertIn("kept", out)

    def test_the_page_says_so(self):
        with open(os.path.join(ROOT, "docs", "turn-off.md")) as f:
            self.assertIn("--remove-roles", f.read().split("## Remove it")[1].split("\n## ")[0])


if __name__ == "__main__":
    unittest.main()
