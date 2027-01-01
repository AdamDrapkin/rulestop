"""Ten made-up histories, each a way a helper could lose a tool it needs. Every record here is made up."""
import json, os, unittest

from test_light import Light, light


class Histories(Light):
    def history(self, kind, tools=(), path=None, meta=True, sized=True, spaced=False, failed=False):
        """One run. path: its record below the records folder; sized: whether the record says any token usage."""
        self.n += 1
        full = os.path.join(self.folder, path or os.path.join("s1", "subagents", "agent-h%d.jsonl" % self.n))
        said = {"id": "m%d" % self.n, "model": "m", "content": [
            {"type": "tool_use", "id": "t%d_%d" % (self.n, i), "name": t} for i, t in enumerate(tools)]}
        if sized:
            said["usage"] = {"input_tokens": 1000, "output_tokens": 5}
        lines = [{"type": "user", "message": {"content": "Do the thing"}},
                 {"type": "assistant", "timestamp": "2026-01-01T00:00:01Z", "message": said}]
        if failed:
            lines.append({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "t%d_0" % self.n, "is_error": True, "content": "denied"}]}})
        gaps = (" ,  ", " :  ") if spaced else (",", ":")
        self.write(full, "".join(json.dumps(o, separators=gaps) + "\n" for o in lines))
        if meta:
            self.write(full[:-6] + ".meta.json", json.dumps({"agentType": kind, "description": "a job"}))

    def file(self, tools_lines):
        """The agent file of maker, with these lines in its head for its tools."""
        self.write(os.path.join(self.p, ".claude", "agents", "maker.md"),
                   "---\nname: maker\ndescription: Does potting\n%s---\nWords.\n" % tools_lines)

    def usual(self, n=5, tools=("Read", "Grep")):
        for _ in range(n):
            self.history("maker", tools)

    def offered(self):
        got = light.proposal("maker", light.read_runs())
        self.assertIsNotNone(got, "no shorter list")
        return got

    def applied(self):
        """The tools of the file after apply."""
        r = self.run_py("light.py", "apply", "maker", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return light.agent_file("maker")[1]["tools"]

    def kept(self, *needed):
        got = self.offered()
        for tool in needed:
            self.assertIn(tool, got["tools"])
        after = self.applied()
        for tool in needed:
            self.assertIn(tool, after)

    def test_01_a_tool_used_in_one_run_of_thirty(self):
        for listed in ("tools: Read, Grep, Edit, WebFetch\n", ""):
            with self.subTest(listed=listed):
                self.file(listed)
                if not self.n:
                    self.usual(29, ("Read",))
                    self.history("maker", ["Read", "WebFetch"])
                got = self.offered()
                self.assertEqual(got["runs"], 30)
                self.assertIn("WebFetch", got["tools"])
                self.assertIn("WebFetch", got["rare"])
                said = self.said().splitlines()
                self.assertTrue(any("A shorter list:" in l and "WebFetch" in l for l in said), said)
                self.assertTrue(any("Used in only one run:" in l and "WebFetch" in l for l in said), said)
                self.assertIn("WebFetch", self.applied())

    def test_02_a_star_in_the_list_means_every_tool(self):
        self.usual(4)
        self.history("maker", ["Read", "WebFetch"])
        for listed in ('tools: "*"\n', 'tools: "*, Read"\n', "tools: [Read, '*']\n", "tools:\n  - Read\n  - '*'\n"):
            with self.subTest(listed=listed):
                self.file(listed)
                for tool in ("Grep", "WebFetch", "Read"):
                    self.assertIn(tool, self.offered()["tools"])
        self.file("tools: [Read, '*']\n")
        self.kept("Grep", "WebFetch")

    def test_03_patterns_and_the_two_names_of_the_task_tool(self):
        self.file("tools: Read, Edit, Bash(git:*), Task\n")
        self.usual(4, ("Read",))
        self.history("maker", ["Bash", "Agent"])
        self.kept("Bash(git:*)", "Task")

    def test_04_ways_to_name_an_mcp_server(self):
        self.usual(4, ("Read",))
        self.history("maker", ["mcp__shop__get_item", "mcp__bank__pay", "mcp__mail__send"])
        for entry, needed in (("mcp__shop", "mcp__shop"), ("mcp__bank__*", "mcp__bank__*"),
                              ("mcp__mail__se*", "mcp__mail__se*"), ("mcp__*", "mcp__*")):
            with self.subTest(entry=entry):
                self.file("tools: Read, Edit, %s\n" % entry)
                self.assertIn(needed, self.offered()["tools"])
        self.file("tools: Read, Edit, mcp__shop__get_*, mcp__bank__*, mcp__mail\n")
        self.kept("mcp__shop__get_*", "mcp__bank__*", "mcp__mail")

    def test_05_a_run_split_over_record_files(self):
        self.file("tools: Read, Edit, WebFetch\n")
        self.usual(4, ("Read",))
        first = os.path.join("s1", "subagents", "agent-split.jsonl")
        later = os.path.join("s1", "subagents", "workflows", "w1", "agent-split.jsonl")
        self.history("maker", ["Read"], path=first, meta=False)
        self.history("maker", ["WebFetch"], path=later)          # what kind it was is said beside this one only
        self.assertEqual(len(light.read_runs()), 5)
        self.kept("WebFetch")

    def test_06_a_run_with_no_token_usage_that_calls_a_tool(self):
        self.file("tools: Read, Edit, WebFetch\n")
        self.usual(5, ("Read",))
        self.history("maker", ["WebFetch"], sized=False)
        self.assertIn("WebFetch", self.offered()["rare"])
        self.assertIn("first call, the middle value: 1,000", self.said())       # an unknown size is not a small one
        self.kept("WebFetch")
        r = self.run_py("light.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_06b_no_run_says_its_size(self):
        self.file("tools: Read, Edit, WebFetch\n")
        for _ in range(5):
            self.history("maker", ["WebFetch"], sized=False)
        self.assertIn("not recorded", self.said())
        self.kept("WebFetch")
        r = self.run_py("light.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("before not recorded", r.stdout)

    def test_07_a_call_that_failed(self):
        self.file("tools: Read, Edit, WebFetch\n")
        self.usual(4, ("Read",))
        self.history("maker", ["WebFetch"], failed=True)
        self.kept("WebFetch")

    def test_08_records_written_with_spaces(self):
        self.file("tools: Read, Edit, WebFetch\n")
        self.usual(4, ("Read",))
        self.history("maker", ["WebFetch"], spaced=True)
        self.kept("WebFetch")

    def test_09_a_yaml_list_with_notes_after_its_entries(self):
        self.usual(4, ("Read",))
        self.history("maker", ["Grep", "Bash"])
        self.file("tools:\n  - Read\n  - Edit\n  - Grep # to search\n  - Bash(git:*)  # history, blame\n")
        self.assertIn("Grep", self.offered()["tools"])
        self.file("tools:\n  - Read\n  - Edit\n  - \"Grep\" # to search (often)\n  - Bash(git:*)  # history, blame\n")
        self.kept("Grep", "Bash(git:*)")
        self.file("tools: Read, Edit, Bash, Grep # to search\n")
        self.assertIn("Grep", self.offered()["tools"])

    def test_10_a_run_in_a_worktree(self):
        self.file("tools: Read, Edit, WebFetch\n")
        self.usual(5, ("Read",))
        self.folder += "--claude-worktrees-side"
        self.history("maker", ["WebFetch"])
        self.kept("WebFetch")


if __name__ == "__main__":
    unittest.main()
