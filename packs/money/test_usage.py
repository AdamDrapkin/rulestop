"""What was used, read from made-up session records, and the job lines. All figures and prices are invented."""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


def message(mid, model="claude-sonnet-x", inp=0, write=0, read=0, out=0, day="2030-03-01", one_hour=0):
    return {"type": "assistant", "timestamp": day + "T12:00:00Z", "uuid": mid,
            "message": {"id": mid, "model": model, "content": [], "usage": {
                "input_tokens": inp, "cache_creation_input_tokens": write, "cache_read_input_tokens": read,
                "output_tokens": out, "cache_creation": {"ephemeral_1h_input_tokens": one_hour}}}}


class Records(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.env.pop("CLAUDECODE", None)
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "claude")
        self.folder = os.path.join(self.top, "claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", self.p))

    def session(self, name, *rows, helper=None, kind="checker", junk=""):
        path = os.path.join(self.folder, name + ".jsonl")
        if helper:
            path = os.path.join(self.folder, name, "subagents", "agent-%s.jsonl" % helper)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows) + junk)
        if helper:
            with open(path[:-6] + ".meta.json", "w") as f:
                json.dump({"agentType": kind}, f)
        return path

    def budget(self, *args):
        r = self.run_py("budget.py", *args)
        return r.returncode, r.stdout + r.stderr

    def jobs(self):
        with open(os.path.join(self.p, ".rulestop", "budget.json")) as f:
            return json.load(f)


class Used(Records):
    def test_by_session_helper_model_and_day_each_message_once(self):
        first = message("a", inp=100, out=5)
        self.session("sess-one", first, message("a", inp=100, out=10), message("b", write=1000, day="2030-03-02"))
        self.session("sess-two", first, junk='{"type": "assistant", "message": {"usage"\n')     # copied, and half written
        self.session("sess-one", message("c", model="claude-haiku-x", read=7), helper="abc")
        code, said = self.budget("used")
        self.assertEqual(code, 0, said)
        self.assertIn("3 messages, 1,117 tokens.", said)
        for row in ("sess-one | 100 | 1,000 | 7 | 10 | 1,117", "checker abc | 0 | 0 | 7 | 0 | 7",
                    "claude-haiku-x | 0 | 0 | 7 | 0 | 7", "2030-03-02 | 0 | 1,000 | 0 | 0 | 1,000"):
            self.assertIn(row, said)
        self.assertNotIn("$", said)
        self.assertIn("No dollars", said)

    def test_the_price_form_and_dollars_only_with_the_persons_prices(self):
        self.session("s", message("a", inp=1000000, write=2000000, one_hour=1000000, read=1000000, out=1000000))
        code, said = self.budget("prices")
        with open(os.path.join(self.p, ".rulestop", "prices.json")) as f:
            form = json.load(f)
        self.assertIn("platform.claude.com", form["look_up"])
        self.assertEqual(set(form["per_million_tokens"]["sonnet"].values()), {None})
        self.assertNotIn("$", self.budget("used")[1])
        form["per_million_tokens"]["sonnet"] = {"input": 1, "output": 2, "cache_write_5m": 3, "cache_write_1h": 4, "cache_read": 5}
        self.put(os.path.join(self.p, ".rulestop", "prices.json"), json.dumps(form))
        said = self.budget("used")[1]
        self.assertIn("$15.00", said)
        self.assertIn("not a bill", said)

    def test_broken_prices_and_no_records(self):
        self.assertIn("No usage found", self.budget("used")[1])
        self.put(os.path.join(self.p, ".rulestop", "prices.json"), "{half")
        self.session("s", message("a", out=1))
        self.assertIn("cannot be read", self.budget("used")[1])
# rulestop: whole
