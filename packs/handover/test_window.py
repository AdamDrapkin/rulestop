"""How full the window is, from made-up session records."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_handover import Handover


class Window(Handover):
    def record(self, *sizes, side=None):
        path = os.path.join(self.top, "s.jsonl")
        rows = [{"type": "assistant", "message": {"usage": {"input_tokens": 1000, "cache_read_input_tokens": n - 1500,
                 "cache_creation_input_tokens": 400, "output_tokens": 100}}} for n in sizes]
        if side:
            rows.append({"type": "assistant", "isSidechain": True, "message": {"usage": {"input_tokens": side}}})
        with open(path, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows) + '{"usage": half\n')
        return path

    def answer(self, session="s"):
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": session, "cwd": self.p,
                        "transcript_path": os.path.join(self.top, "s.jsonl"), "last_assistant_message": "Here it is."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_said_once_past_the_number(self):
        self.settings(window_tokens=50000)
        self.record(20000, 49000)
        self.assertEqual(self.answer(), "")
        self.record(20000, 61000, side=90000)
        said = self.answer()
        self.assertIn("handover/window", said)
        self.assertIn("61,000", said)
        self.assertIn("new session", said)
        self.record(70000)
        self.assertEqual(self.answer(), "")

    def test_the_start_value_and_off(self):
        self.record(149000)
        self.assertEqual(self.answer(), "")
        self.record(151000)
        self.assertIn("handover/window", self.answer())
        self.settings(window_tokens=0)
        self.assertEqual(self.answer("other"), "")

    def test_the_last_answer_counts_not_a_helpers(self):
        self.settings(window_tokens=50000)
        self.record(90000, 10000, side=90000)
        self.assertEqual(self.answer(), "")

    test_commits = None


if __name__ == "__main__":
    import unittest
    unittest.main()
# rulestop: whole
