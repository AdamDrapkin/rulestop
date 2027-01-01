"""The count read from Codex's records. The records are made up; their field names are those of Codex 0.179.0's
own files (rollout-*.jsonl). All figures are invented."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_usage import Records, message

DAY = "2030-03-01"


def use(inp, cached, out):
    return {"input_tokens": inp, "cached_input_tokens": cached, "cache_write_input_tokens": 0,
            "output_tokens": out, "reasoning_output_tokens": 0, "total_tokens": inp + out}


def line(kind, payload, at="12:00:00"):
    return {"timestamp": "%sT%sZ" % (DAY, at), "type": kind, "payload": payload}


def count(total, last, at="12:00:00", window=1000):
    return line("event_msg", {"type": "token_count", "info": {
        "total_token_usage": total, "last_token_usage": last, "model_context_window": window}}, at)


class Codex(Records):
    def setUp(self):
        super().setUp()
        self.env["CODEX_HOME"] = os.path.join(self.top, "codex")

    def rollout(self, name, cwd, *rows, source="cli"):
        path = os.path.join(self.top, "codex", "sessions", "2030", "03", "01", "rollout-%s.jsonl" % name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        head = [line("session_meta", {"id": name, "cwd": cwd, "source": source}), line("turn_context", {"model": "gpt-x"})]
        with open(path, "a") as f:
            f.write("".join(json.dumps(r) + "\n" for r in head + list(rows)))
        return path

    def two(self):
        one, both = use(1000, 600, 50), use(2500, 1800, 80)
        return [count(one, one), count(one, one, "12:00:01"), count(both, use(1500, 1200, 30), "12:00:02")]

    def test_counted_beside_claude_code_marked_by_tool_each_once(self):
        self.session("sess-one", message("a", inp=100, out=10))
        self.rollout("aaaa1111", self.p, *self.two())
        self.rollout("bbbb2222", self.p, *self.two())                      # a copy of the same history
        self.rollout("cccc3333", self.top, count(use(9, 0, 9), use(9, 0, 9)))   # another folder
        code, said = self.budget("used")
        self.assertEqual(code, 0, said)
        self.assertIn("3 messages, 2,690 tokens.", said)
        self.assertIn("Codex | 700 | 0 | 1,800 | 80 | 2,580", said)
        self.assertIn("Claude Code | 100 | 0 | 0 | 10 | 110", said)
        self.assertIn("Not counted here: Cursor's old command line, Antigravity, the gemini command, Grok Build, Copilot CLI", said)

    def test_a_job_holds_in_codex_with_no_claude_records(self):
        self.budget("ask", "--for", "a menu", "--tokens", "2000", "--until", "2099-01-01")
        self.budget("approve", "J-1")
        later = [count(use(3000, 0, 5), use(3000, 0, 5), "12:00:00")]
        path = self.rollout("dddd4444", os.path.join(self.p, "sub"), *later)
        with open(path) as f:
            body = f.read().replace("2030-03-01", "2098-03-01")
        with open(path, "w") as f:
            f.write(body)
        code, said = self.budget()
        self.assertIn("J-1 | a menu | 3,005 tokens | 2,000 tokens | 150%", said)
# rulestop: whole
