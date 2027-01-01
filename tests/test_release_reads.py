"""Gemini CLI's reading tools meet the same checks on reading as Claude Code's Read, Grep and Glob. Field names are
those of its pages (docs/tools/file-system.md) and of its source for read_many_files (include)."""
import json, os, unittest

from test_claims import Base
from test_adapters import Tools, recorded


class GeminiReads(Tools, Base):
    def check(self, *tools):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "heron-read", "tool": "|".join(tools), "match": r"heron", "reason": "r.",
                        "fix": "f.", "mode": "block"}], f)

    def gemini(self, name, ti):
        d = recorded("gemini-shell")
        d.update(cwd=self.p, tool_name=name, tool_input=ti)
        return self.answer(self.adapt("gemini", "pre", d), "gemini")

    def test_each_reading_tool_meets_the_check(self):
        self.check("Read", "Grep", "Glob")
        for name, ti in (("read_file", {"file_path": "heron.txt"}),
                         ("read_many_files", {"include": ["notes.txt", "heron.txt"]}),
                         ("grep_search", {"pattern": "x", "dir_path": "heron"}),
                         ("grep_search", {"pattern": "x", "include_pattern": "heron*"}),
                         ("glob", {"pattern": "heron/*"}),
                         ("list_directory", {"dir_path": "heron"})):
            self.assertIn("heron-read", self.gemini(name, ti) or "", name)

    def test_ordinary_reading_passes(self):
        self.check("Read", "Grep", "Glob")
        for name, ti in (("read_file", {"file_path": "notes.txt"}), ("read_file", {"file_path": "RULES.md"}),
                         ("read_many_files", {"include": ["*.md"]}), ("grep_search", {"pattern": "x"}),
                         ("glob", {"pattern": "**/*.py"}), ("list_directory", {"dir_path": "."}),
                         ("read_file", {}), ("read_many_files", {})):
            self.assertIsNone(self.gemini(name, ti), (name, ti))


if __name__ == "__main__":
    unittest.main()
