"""The words an answer is sent back with fit what has to be done; and every test file runs when started plainly."""
import glob, json, os, re, sys, unittest

from test_claims import Base, ROOT


class SentBack(Base):
    def reason(self, settings, text):
        r = self.run_py("setup.py", "--pack", "door", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        path = os.path.join(".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["door"]["shape"] = settings
        self.put(path, json.dumps(d))
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": "s", "cwd": self.p, "last_assistant_message": text,
             "background_tasks": [], "session_crons": []}))
        return json.loads(r.stdout)["reason"]

    def test_a_shape_asks_for_the_whole_answer(self):
        said = self.reason({"starts_with": "NEEDS YOU:"}, "Here it is.")
        self.assertIn("send the whole answer again", said)
        self.assertNotIn("only the corrected lines", said)

    def test_work_left_is_not_words_to_correct(self):
        said = self.reason({"open_work": True}, "I will continue now.")
        self.assertTrue(said.startswith("Before you end: [door/waiting]"), said)


class Plainly(unittest.TestCase):
    def test_each_test_file_runs_its_tests(self):
        found = glob.glob(os.path.join(ROOT, "tests", "test_*.py"))
        found += glob.glob(os.path.join(ROOT, "packs", "door", "test_*.py"))
        found += glob.glob(os.path.join(ROOT, "packs", "handover", "test_*.py"))
        idle = []
        for path in found:
            with open(path, encoding="utf-8") as f:
                if not re.search(r"(?m)^\s+(?:unittest\.main|sys\.exit)\(", f.read()):
                    idle.append(os.path.relpath(path, ROOT))
        self.assertEqual(sorted(idle), [])


if __name__ == "__main__":
    unittest.main()
