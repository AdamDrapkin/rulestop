"""Which agents start heavy, read from records. Every agent, project and record here is made up."""
import json, os, re, sys, unittest
from unittest import mock

from test_claims import S, Base

sys.path.insert(0, S)
import light  # noqa: E402


class Light(Base):
    setup_rules = False

    def setUp(self):
        super().setUp()
        self.env.update(CLAUDE_CONFIG_DIR=os.path.join(self.top, "claude"), CODEX_HOME=os.path.join(self.top, "codex"))
        patched = mock.patch.dict(os.environ, self.env)
        patched.start()
        self.addCleanup(patched.stop)
        self.folder = os.path.join(self.top, "claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", self.p))
        self.n = 0

    def write(self, path, body):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)

    def agent(self, name, tools=None, extra=""):
        head = "name: %s\ndescription: Does %s\n" % (name, name) + ("tools: %s\n" % tools if tools else "")
        self.write(os.path.join(self.p, ".claude", "agents", name + ".md"), "---\n%s---\nWords.\n%s" % (head, extra))

    def run_of(self, kind, tools=(), first=1000, session="s1", day=2026):
        self.n += 1
        path = os.path.join(self.folder, session, "subagents", "agent-h%d.jsonl" % self.n)

        def said(mid, second, size, content):
            return {"type": "assistant", "timestamp": "%d-01-01T00:00:%02dZ" % (day, second),
                    "message": {"id": mid, "model": "m", "content": content,
                                "usage": {"input_tokens": 1, "cache_creation_input_tokens": size - 3,
                                          "cache_read_input_tokens": 2, "output_tokens": 5}}}
        lines = [{"type": "user", "message": {"content": "Do the thing"}},
                 said("a%d" % self.n, 1, first, [{"type": "tool_use", "name": t} for t in tools]),
                 said("b%d" % self.n, 2, first + 500, [])]
        self.write(path, 'broken "usage" "tool_use" {\n[1]\n' + "".join(json.dumps(o) + "\n" for o in lines))
        if kind is not None:
            self.write(path[:-6] + ".meta.json", json.dumps({"agentType": kind, "description": "a job"}))

    def said(self):
        return "\n".join(light.report(light.read_runs()))


class Reading(Light):
    def test_a_run_holds_the_first_call_and_the_tools(self):
        self.run_of("maker", ["Grep", "Read"], first=4000)
        self.write(os.path.join(self.folder, "s1", "subagents", "agent-empty.jsonl"), "{nonsense\n")
        (run,) = light.read_runs()
        self.assertEqual((run["kind"], run["session"], run["helper"], run["first"], run["used"], run["order"], run["description"]),
                         ("maker", "s1", "h1", 4000, {"Grep", "Read"}, "Do the thing", "a job"))
        self.assertEqual(run["time"].second, 1)

    def test_the_agent_file_is_found_by_the_name_in_its_head(self):
        self.agent("maker", "Read")
        self.assertEqual(light.agent_file("maker")[1]["tools"], ["Read"])
        self.assertIsNone(light.agent_file("cook"))


class Proposals(Light):
    def runs(self, kind, sets):
        for tools in sets:
            self.run_of(kind, tools)
        return light.read_runs()

    def test_every_tool_becomes_what_was_used_and_read(self):
        self.agent("maker")
        got = light.proposal("maker", self.runs("maker", [["Grep"]] * 4 + [["Bash"]]))
        self.assertEqual(got, {"tools": ["Bash", "Grep", "Read"], "rare": ["Bash"], "runs": 5})

    def test_a_list_is_never_widened(self):
        self.agent("maker", "Bash(git *), Edit, mcp__shop, Task")
        got = light.proposal("maker", self.runs("maker", [["Bash", "Write", "mcp__shop__buy", "Agent"]] * 5))
        self.assertEqual(got["tools"], ["Bash(git *)", "mcp__shop", "Task"])

    def test_no_proposal(self):
        self.agent("maker", "Read, Grep")
        self.agent("none", "Edit")
        self.assertIsNone(light.proposal("maker", self.runs("maker", [["Grep"]] * 4)))
        self.run_of("maker", ["Grep"])
        self.assertIsNone(light.proposal("maker", [r for r in light.read_runs()]))    # not shorter
        self.assertIsNone(light.proposal("cook", self.runs("cook", [[]] * 5)))        # no file
        # an empty list would mean every tool
        self.assertIsNone(light.proposal("none", self.runs("none", [[]] * 5)[-5:]))


class Report(Light):
    def test_no_records(self):
        self.assertEqual(len(light.report(light.read_runs())), 1)

    def test_kinds_heaviest_first_with_what_to_do(self):
        self.agent("maker")
        for i in range(5):
            self.run_of("maker", ["Grep"] + ["Edit"] * (i == 0), first=12000 + i)
        self.run_of("cook", ["Read"], first=90000)
        self.run_of(None, first=10)
        said = self.said()
        self.assertLess(said.index("cook"), said.index("maker"))
        self.assertLess(said.index("maker"), said.index("not named"))
        for words in ("12,002", "every tool (its file names none)", "not known here", "plugin", "too few to say",
                      "Grep in 5", "Edit in 1", "Edit, Grep, Read", "may be missing", "Nothing was changed.",
                      "light.py apply maker", "that prints the line that puts it back"):
            self.assertIn(words, said)
        self.assertNotIn("apply cook", said)

    def test_a_file_from_the_table_is_changed_in_the_table(self):
        self.agent("maker", extra="<!-- Written by Rulestop's team.py from TEAM.md. x Seal: 0123456789abcdef -->\n")
        for _ in range(5):
            self.run_of("maker", ["Grep"])
        said = self.said()
        self.assertIn("TEAM.md", said)
        self.assertNotIn("light.py apply", said)


class Unused(Light):
    def block(self, name):
        return self.said().split("\n%s: " % name)[1].split("\n\n")[0]

    def test_the_tools_never_used_are_named(self):
        self.agent("maker", "Read, Grep, Bash(git *), Edit")
        self.run_of("maker", ["Grep"])
        self.assertIn("\n  never used: Read, Bash(git *), Edit", self.block("maker"))

    def test_all_used_or_no_list(self):
        self.agent("maker", "Grep")
        self.agent("cook")
        self.run_of("maker", ["Grep"])
        self.run_of("cook", ["Grep"])
        self.assertIn("\n  never used: none", self.block("maker"))
        self.assertIn("\n  never used: cannot be named", self.block("cook"))

    def test_an_agent_with_a_file_and_no_run_is_listed(self):
        self.agent("idle", "Read, Edit")
        for runs in (0, 1):                # with no record at all, and beside another agent's runs
            if runs:
                self.run_of("maker", ["Grep"])
            block = self.block("idle")
            for words in ("no run", "may use: Read, Edit", "never used: Read, Edit"):
                self.assertIn(words, block)
        self.assertNotIn("apply idle", self.said())


class Whole(Light):
    def test_before_and_after_with_made_up_records(self):
        self.agent("maker")
        path = os.path.join(self.p, ".claude", "agents", "maker.md")
        with open(path, "rb") as f:
            old = f.read()
        for _ in range(5):
            self.run_of("maker", ["Grep"], first=30000)

        def light_py(*args):
            r = self.run_py("light.py", *args)
            self.assertNotIn("Traceback", r.stderr)
            return r.returncode, r.stdout + r.stderr
        self.assertIn("30,000", light_py()[1])
        self.assertEqual(light_py("apply", "maker")[0], 1)          # no yes, no change
        with open(path, "rb") as f:
            self.assertEqual(f.read(), old)
        self.assertEqual(light_py("apply", "maker", "--yes")[0], 0)
        with open(path, encoding="utf-8") as f:
            self.assertIn("tools: Grep, Read\n", f.read())
        for _ in range(5):
            self.run_of("maker", ["Grep"], first=12000, session="s2", day=2999)
        said = light_py()[1]
        self.assertIn("before 30,000 tokens, since then 12,000 (median of 5 runs)", said)
        self.assertEqual(light_py("undo", "maker", "--yes")[0], 0)
        with open(path, "rb") as f:
            self.assertEqual(f.read(), old)


class Codex(Light):
    def test_none(self):
        said = "\n".join(light.codex_report())
        self.assertIn("No Codex records", said)
        self.assertIn("OpenCode", said)

    def test_what_is_there(self):
        for n, size in enumerate((3000, 5000)):
            lines = [{"type": "session_meta", "payload": {"id": "c%d" % n, "cwd": self.p}},
                     {"type": "response_item", "payload": {"type": "function_call", "name": "shell"}},
                     {"type": "response_item", "payload": {"type": "custom_tool_call", "name": "apply_patch"}},
                     {"type": "token_usage_record", "timestamp": "2026-01-01T00:00:01Z",
                      "payload": {"response_id": "r%d" % n, "usage": {"input_tokens": size}}}]
            self.write(os.path.join(self.top, "codex", "sessions", "rollout-%d.jsonl" % n),
                       "".join(json.dumps(o) + "\n" for o in lines) + '{"function_call" broken\n')
        said = "\n".join(light.codex_report())
        for words in ("2 sessions", "4,000", "apply_patch, shell", "not recorded", "nothing is proposed"):
            self.assertIn(words, said)


if __name__ == "__main__":
    unittest.main()
