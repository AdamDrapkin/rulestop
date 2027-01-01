"""Helpers and tickets that nobody counted until 2026-12-23. Records and commands are made up and only handed to the check."""
import json, os, re, unittest

from test_claims import Base, ROOT


def launch(name, ident, text="Async agent launched successfully. agentId: %s", order="x"):
    return [{"message": {"content": [{"type": "tool_use", "id": "u" + ident, "name": "Agent",
                                      "input": {"name": name, "prompt": order}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "u" + ident,
                                                      "content": text % ident}]}}]


def ended(ident, kind="user"):
    note = "<task-notification>\n<task-id>%s</task-id>\n<status>completed</status>\n</task-notification>" % ident
    if kind == "queue-operation":
        return [{"type": "queue-operation", "operation": "enqueue", "content": note}]
    return [{"type": "user", "message": {"content": note}}]


def resumed(ident):
    return [{"message": {"content": [{"type": "tool_use", "id": "r" + ident, "name": "SendMessage",
                                      "input": {"to": ident, "message": "go on"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "r" + ident,
                                                      "content": '{"success":true,"resumedAgentId":"%s"}' % ident}]}}]


class Helpers(Base):
    pack = "money"

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", self.pack, "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def transcript(self, *rows):
        path = os.path.join(self.top, "s.jsonl")
        with open(path, "w") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        return path

    def call(self, tool, ti, rows=()):
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti,
             "transcript_path": self.transcript(*rows)}))


STARTS = [("Workflow", {"script": "x"}), ("spawn_agent", {"message": "x"}), ("followup_task", {"target": "a", "message": "x"}),
          ("resume_agent", {"id": "a"}), ("send_input", {"target": "a", "message": "x"}),
          ("spawn_subagent", {"prompt": "x"}), ("invoke_agent", {"prompt": "x"}), ("task", {"prompt": "x"}),
          ("sessions_spawn", {"task": "x"})]
LINES = ["codex exec 'do it'", "codex e 'do it'", "codex review --uncommitted", "gemini -p hi", "gemini -yp hi",
         "claude --model m -p hi", "claude --print hi", "grok -p hi", "grok --single hi", "copilot -p hi",
         "cd a && npx @openai/codex exec hi"]
NOT_STARTS = ["codex --version", "codex login status", "gemini --help", "grok --version", "claude mcp list",
              "copilot -h", "grep -r 'codex exec' docs", "echo gemini -p"]
QUIET = [("wait_agent", {}), ("close_agent", {}), ("TaskList", {}), ("TaskStop", {"task_id": "a"}),
         ("send_message", {"target": "a", "message": "x"}), ("SendMessage", {"to": "main", "message": "done"}),
         ("SendMessage", {"to": "local_1234abcd-1", "message": "x"}),
         ("SendMessage", {"to": "x", "recipient_kind": "session", "message": "x"})]


class Money(Helpers):
    def test_started_in_newer_ways(self):
        for tool, ti in STARTS:
            with self.subTest(tool):
                self.assertRefused(self.call(tool, ti), "money/no-budget")
        for line in LINES:
            with self.subTest(line):
                self.assertRefused(self.call("Bash", {"command": line}), "money/no-budget")

    def test_no_helper_is_started(self):
        for tool, ti in QUIET:
            with self.subTest(tool):
                self.assertAllowed(self.call(tool, ti))
        for line in NOT_STARTS:
            with self.subTest(line):
                self.assertAllowed(self.call("Bash", {"command": line}))

    def test_another_session_of_the_person_is_no_start(self):
        ti = {"to": "somebody", "message": "go"}
        self.assertAllowed(self.call("SendMessage", ti))
        self.assertAllowed(self.call("SendMessage", ti, launch("ann", "a1b2c3") + ended("a1b2c3")))
        r = self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "SendMessage", "tool_input": ti}))
        self.assertRefused(r, "money/no-budget")

    def test_a_running_helper_is_answered(self):
        rows = launch("ann", "a1b2c3") + launch("bob", "d4e5f6")
        for to in ("ann", "a1b2c3"):
            self.assertAllowed(self.call("SendMessage", {"to": to, "message": "yes"}, rows))
        for kind in ("user", "queue-operation"):
            done = rows + ended("a1b2c3", kind)
            self.assertRefused(self.call("SendMessage", {"to": "ann", "message": "more"}, done), "money/no-budget")
            self.assertAllowed(self.call("SendMessage", {"to": "bob", "message": "yes"}, done))
        self.assertAllowed(self.call("SendMessage", {"to": "ann", "message": "x"}, rows + ended("a1b2c3") + resumed("a1b2c3")))
        sync = launch("cy", "0a0a0a", "All done. agentId: %s")
        self.assertRefused(self.call("SendMessage", {"to": "cy", "message": "more"}, sync), "money/no-budget")

    def test_a_line_for_helpers_covers_them_and_uses_are_counted(self):
        self.put(".rulestop/budget.json", json.dumps([{"for": "h", "covers": "agent", "max_uses": 2, "until": "2099-01-01"}]))
        for tool, ti in [("Workflow", {"script": "x"}), ("Bash", {"command": "codex exec hi"})]:
            self.assertAllowed(self.call(tool, ti))
        rows = launch("ann", "a1b2c3") + ended("a1b2c3") + resumed("a1b2c3")
        self.assertRefused(self.call("Agent", {"prompt": "x"}, rows), "money/past-limit")


class Tickets(Helpers):
    pack = "tickets"
    SHEET = ("# A sign\n\nStatus: claimed\nOwner: ann\nLimit: one hour\n\n## Goal\n\nA sign.\n\n## Files\n\nsign.md\n\n"
             "## Done looks like\n\nIt reads right.\n\n## May not\n\nChange prices.\n\n## Thought through\n\nPrinted beats painted.\n")

    def setUp(self):
        super().setUp()
        os.mkdir(os.path.join(self.p, "tickets"))
        self.put("tickets/01-sign.md", self.SHEET)

    def test_no_ticket(self):
        done = launch("ann", "a1b2c3") + ended("a1b2c3")
        for tool, ti in [("Workflow", {"script": "build the sign"}), ("SendMessage", {"to": "ann", "message": "Build the sign."}),
                         ("sessions_spawn", {"task": "Build the sign."}), ("followup_task", {"target": "a", "message": "Build it."})]:
            with self.subTest(tool):
                self.assertRefused(self.call(tool, ti, done), "names no ticket")
        for line in ("codex exec 'Build the sign.'", "claude -p 'Build the sign.' --model m", "gemini -p 'Build the sign.'",
                     "copilot -p 'Build the sign.'"):
            with self.subTest(line):
                self.assertRefused(self.call("Bash", {"command": line}), "names no ticket")

    def test_an_ended_helper_keeps_the_ticket_its_start_named(self):
        def rows(order):
            return launch("ann", "a1b2c3", order=order) + ended("a1b2c3")
        ti = {"to": "ann", "message": "Repair the two points."}
        named = rows("Build the sign. Ticket: tickets/01-sign.md")
        self.assertAllowed(self.call("SendMessage", ti, named))
        self.assertAllowed(self.call("SendMessage", dict(ti, to="a1b2c3"), named))
        self.assertRefused(self.call("SendMessage", ti, rows("Build the sign.")), "names no ticket")
        self.assertAllowed(self.call("SendMessage", dict(ti, to="another"), named))
        self.put("tickets/01-sign.md", self.SHEET.replace("claimed", "open"))
        self.assertRefused(self.call("SendMessage", ti, named), "not claimed")

    def test_with_a_ticket_or_only_reading(self):
        running = launch("ann", "a1b2c3")
        for tool, ti in [("Workflow", {"script": "build the sign, ticket 1"}), ("SendMessage", {"to": "ann", "message": "Yes."}),
                         ("followup_task", {"target": "a", "message": "Do tickets/01-sign.md"})]:
            with self.subTest(tool):
                self.assertAllowed(self.call(tool, ti, running))
        for line in ("codex exec 'Build tickets/01-sign.md'", "claude -p 'List the files that mention the logo.'",
                     "codex exec 'Where is the footer?'", "codex --version"):
            with self.subTest(line):
                self.assertAllowed(self.call("Bash", {"command": line}))


class Matchers(unittest.TestCase):
    def test_the_hooks_watch_every_helper_tool(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
            for tool in ("Task", "Agent", "Workflow", "SendMessage"):
                self.assertTrue(any(re.fullmatch(g.get("matcher") or ".*", tool) for g in hooks[event]), (event, tool))



class Closing(Helpers):
    pack = "tickets"
    T = "tickets/01-sign.md"
    BODY = "# A sign\n\nStatus: claimed\nOwner: ann\n\n## Goal\n\nThe shop is closed on Sunday; say so.\n\n## Proof\n\n"

    def setUp(self):
        super().setUp()
        os.mkdir(os.path.join(self.p, "tickets"))
        self.put(self.T, self.BODY)

    def full(self, value):
        return self.BODY.replace("Status: claimed", "Status: " + value)

    def test_written_as_finished(self):
        for value in ("closed", "[done]", '"done"', "(done)", "'finished'", "Closed."):
            with self.subTest(value):
                self.assertRefused(self.call("Write", {"file_path": os.path.join(self.p, self.T), "content": self.full(value)}),
                                   "nothing under Proof")

    def test_by_command(self):
        for cmd in ("sed -i 's/claimed/resolved/' tickets/*.md", "sed -i '' 's/claimed/done/' tickets/*.md",
                    "cd tickets && sed -i 's/claimed/done/' 01-sign.md", "sed -i 's/claimed/closed/' tickets/01-sign.md",
                    "cd tickets && echo 'Status: closed' >> 01-sign.md", "perl -pi -e 's/claimed/closed/' tickets/0?-*.md"):
            with self.subTest(cmd):
                self.assertRefused(self.call("Bash", {"command": cmd}), "nothing under Proof")

    def test_by_a_connected_write(self):
        path = os.path.join(self.p, self.T)
        for tool, ti in [("mcp__files__write_file", {"path": path, "content": self.full("closed")}),
                         ("mcp__files__edit_file", {"path": self.T, "edits": [{"oldText": "claimed", "newText": "done"}]}),
                         ("mcp__files__str_replace", {"file_path": path, "old_str": "claimed", "new_str": "finished"})]:
            with self.subTest(tool):
                self.assertRefused(self.call(tool, ti), "nothing under Proof")

    def test_it_stays_open_or_has_proof(self):
        path = os.path.join(self.p, self.T)
        for tool, ti in [("Write", {"file_path": path, "content": self.full("open")}),
                         ("Write", {"file_path": path, "content": self.BODY.replace("say so", "say it closed early")}),
                         ("Write", {"file_path": path, "content": self.full("closed") + "Looked at it: it reads right.\n"}),
                         ("Bash", {"command": "sed -i 's/Sunday/Monday/' tickets/*.md"}),
                         ("Bash", {"command": "cd tickets && echo 'The shop closed early.' >> 01-sign.md"}),
                         ("Bash", {"command": "grep -l 'Status: closed' tickets/*.md"}),
                         ("mcp__files__write_file", {"path": path, "content": self.full("open")}),
                         ("mcp__files__read_file", {"path": path, "content": self.full("closed")}),
                         ("mcp__mail__send_message", {"to": "a", "text": "The ticket is closed."})]:
            with self.subTest(str(ti)[:60]):
                self.assertAllowed(self.call(tool, ti))


if __name__ == "__main__":
    unittest.main()
