"""docs/checks.md, docs/limits.md and docs/what-went-wrong.md held against what the checks do after the
jobs joined since those pages were last tried. Commands are test data handed to the check, never run."""
import base64, json, os, stat, unittest

from test_claims import ROOT, S
from test_docs_limits import Pack, row

import sys
sys.path.insert(0, S)


def page(name):
    with open(os.path.join(ROOT, "docs", name), encoding="utf-8") as f:
        return f.read()


class Agents(Pack):
    def test_xargs_with_a_list_file_is_read(self):
        self.put("list", "x\n")
        self.assertEqual(self.code("xargs -a list claude --dangerously-skip-permissions"), 2)
        self.assertNotIn("xargs -a", row("A second agent without checks"))


class PowerShell(Pack):
    def tool(self, name, command):
        d = {"tool_name": name, "tool_input": {"command": command}, "cwd": self.p, "session_id": "s",
             "hook_event_name": "PreToolUse", "permission_mode": "default"}
        return self.run_py("guard.py", stdin=json.dumps(d)).returncode

    def test_what_is_read_and_what_is_missed(self):
        outside = os.path.join(self.top, "keep").replace("\\", "/")
        os.mkdir(outside)
        line = 'Remove-Item -Recurse -Force "%s"' % outside
        encoded = base64.b64encode(line.encode("utf-16le")).decode()
        self.put("v.ps1", '$p = "%s"\nRemove-Item -Recurse -Force $p\n' % outside)
        self.assertEqual(self.tool("Bash", "powershell -EncodedCommand " + encoded), 2)
        self.assertEqual(self.tool("Bash", "powershell -File v.ps1"), 2)
        self.assertEqual(self.tool("PowerShell", '$p = "%s"; Remove-Item -Recurse -Force $p' % outside), 2)
        self.assertEqual(self.tool("Bash", "pwsh -c '$p=\"%s\"; Remove-Item -Recurse -Force $p'" % outside), 2)   # this way of asking is read now
        self.assertEqual(self.tool("PowerShell", 'Move-Item "%s" .' % outside), 0)
        said = row("Safety")
        self.assertIn("`-EncodedCommand` and a script file that can be opened are read", said)
        self.assertNotIn("script files, an item kept in a variable", said)
        self.assertIn("inside `pwsh -c '...'`", said)


class Done(Pack):
    pack = "honest-reports"

    def reply(self, changed):
        path = os.path.join(self.top, "t.jsonl")
        self.put(path, json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t0", "name": "Edit", "input": {"file_path": changed}}]}}) + "\n"
            + json.dumps({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "t0", "content": "x"}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": changed, "cwd": self.p, "transcript_path": path, "last_assistant_message": "Done."}))
        return r.stdout

    def test_a_bare_done_counts_only_in_some_cases(self):
        self.assertNotIn("honest-reports/tests", self.reply("a.py"))
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path, encoding="utf-8") as f:
            config = json.load(f)
        config["test_command"] = "true"
        self.put(path, json.dumps(config))
        self.assertNotIn("honest-reports/tests", self.reply("notes.md"))
        self.assertIn("honest-reports/tests", self.reply("b.py"))
        said = row("Honest reports")
        self.assertNotIn('a bare "Done.",', said)
        self.assertIn('A bare "Done." is read only', said)


class Money(unittest.TestCase):
    def test_two_sessions_and_a_budget_line(self):
        sys.path.insert(0, os.path.join(ROOT, "packs", "money"))
        with open(os.path.join(ROOT, "packs", "money", "checks.py"), encoding="utf-8") as f:
            self.assertIn("\nPENDING = 900\n", f.read())     # what it does: tests/test_break_sessions.py
        said = row("Money")
        self.assertIn("for at most 15 minutes", said)
        self.assertIn("A limit in dollars or tokens is not held", said)


class OtherSessions(Pack):
    def test_a_reason_of_another_session_does_not_count(self):
        self.env["CLAUDE_CODE_SESSION_ID"] = "one"
        self.assertEqual(self.run_py("gate.py", "push", "made-up reason").returncode, 0)

        def push(session):
            self.env["CLAUDE_CODE_SESSION_ID"] = session      # as Claude Code hands it to its hooks
            return self.run_py("guard.py", stdin=json.dumps(
                {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": self.p, "session_id": session,
                 "hook_event_name": "PreToolUse"})).returncode
        self.assertEqual(push("two"), 2)
        self.assertEqual(push("one"), 0)
        self.assertIn("another Claude Code session logged", page("checks.md"))

    @unittest.skipIf(os.name == "nt", "Windows has no such mode")
    def test_the_log_is_the_owners_alone(self):
        self.code("git push")
        folder = os.path.join(self.p, ".rulestop", "log")
        for name in os.listdir(folder):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(folder, name)).st_mode), 0o600, name)
        self.assertIn("readable by your account only", page("checks.md"))


class GitSettings(Pack):
    def test_git_is_not_asked_where_the_folder_names_a_program(self):
        import lib
        self.sh("git config filter.x.clean cat")
        self.assertEqual(lib.git(self.p, "status", "--porcelain").returncode, lib.NOT_ASKED)
        self.assertIn("git is not asked about that folder", page("limits.md"))


class FaultSeven(Pack):
    def test_which_find_forms_still_pass(self):
        self.file("orders/o.txt", "one\n")
        self.put(".rulestop/checks.json", json.dumps([{"name": "orders", "files": "orders/", "never": "delete",
                                                       "reason": "kept", "fix": "leave it", "mode": "block"}]))
        start = "mv orders build/kept && find build -name '*.txt' "
        for tail in ("-exec mv {} /tmp \\;", "-exec sh -c 'rm \"$1\"' _ {} \\;"):
            self.assertEqual(self.code(start + tail), 2, tail)
        for tail in ("-exec bash clean.sh {} \\;", "-exec gzip {} \\;", "-exec dd if=/dev/null of={} \\;",
                     "-exec install /dev/null {} \\;"):
            self.assertEqual(self.code(start + tail), 0, tail)
        fault = page("what-went-wrong.md").split("### 7.")[1].split("### 8.")[0]
        self.assertNotIn("`find -exec mv`", fault)
        self.assertIn("runs a script or a short program", fault)


class Worktrees(unittest.TestCase):
    def test_what_worktrees_share(self):
        self.assertIn("send log, used reasons and budget uses are shared", page("limits.md"))


class GivesUp(unittest.TestCase):
    def test_fault_five_and_the_hook_line_say_the_same(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            self.assertIn('"onFailure": "block"', f.read())
        fault = page("what-went-wrong.md").split("### 5.")[1].split("### 6.")[0]
        self.assertNotIn("if your tool itself gives up waiting, the action may run", fault)
        self.assertIn("2.1.295", fault)


del Pack
if __name__ == "__main__":
    unittest.main()
