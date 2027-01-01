"""The Money pack with a missing or changed record: not known is never counted as nothing spent."""
import json, os, unittest

from test_claims import Base


class NotKnown(Base):
    def setUp(self):
        super().setUp()
        self.env["CLAUDE_CONFIG_DIR"] = self.env["CODEX_HOME"] = os.path.join(os.path.dirname(self.p), "no-records")
        self.run_py("setup.py", "--pack", "money", "--mode", "stop")

    def book(self, body):
        with open(os.path.join(self.p, ".rulestop", "budget.json"), "w") as f:
            f.write(body)

    def helper(self):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p,
                                                      "tool_name": "Task", "tool_input": {"prompt": "x"},
                                                      "transcript_path": os.path.join(self.p, "gone.jsonl")}))
        return r.stdout

    def test_no_book_a_broken_book_and_no_record_each_refuse(self):
        job = {"id": "J-1", "for": "x", "tokens": 100, "until": "2099-01-01", "approved_by": "you",
               "since": "2026-01-01T00:00:00+00:00"}
        by_hand = {"for": "x", "covers": "agent", "amount": 5, "until": "2099-01-01"}
        for body, words in ((None, "no budget line"), ("{not json", "cannot be read"),
                            (json.dumps([job]), "not known"), (json.dumps([by_hand]), "not known")):
            if body is not None:
                self.book(body)
            out = self.helper()
            self.assertIn('"deny"', out, body)
            self.assertIn(words, out, body)


if __name__ == "__main__":
    unittest.main()
