"""docs/what-went-wrong.md is history. Held: the tests it names are there, and what it says still holds."""
import json, os, re, unittest

from test_claims import Base

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "docs", "what-went-wrong.md"), encoding="utf-8") as f:
    PAGE = f.read()


class Page(unittest.TestCase):
    def test_every_test_it_names_is_there(self):
        named = re.findall(r"`((?:tests|packs)/[\w/.-]+\.py)`", PAGE)
        self.assertTrue(named)
        self.assertEqual([n for n in named if not os.path.isfile(os.path.join(ROOT, n))], [])

    def test_the_faults_are_numbered_to_thirty_eight(self):
        self.assertEqual([int(n) for n in re.findall(r"^### (\d+)\.", PAGE, re.M)], list(range(1, 39)))


    def test_its_own_words_are_explained_before_the_first_fault(self):
        intro = " ".join(PAGE.split("\n## ", 1)[0].split())
        self.assertIn("A hook is", intro)
        self.assertIn("The doctor (`scripts/doctor.py`)", intro)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "scripts", "doctor.py")))


class OldNews(Base):
    def say(self, session):
        path = os.path.join(self.top, session + ".jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"type": "user", "message": {"content": "How is it going?"}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps({
            "hook_event_name": "Stop", "session_id": session, "cwd": self.p, "transcript_path": path,
            "stop_hook_active": False, "last_assistant_message": "The build is still running."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_number_ten_says_when_it_is_more_than_a_note(self):
        entry = " ".join(PAGE.split("\n### 10.", 1)[1].split("\n## ", 1)[0].split())
        self.assertEqual(self.run_py("setup.py", "--pack", "tickets").returncode, 0)
        self.assertNotEqual(self.say("a").get("decision"), "block")       # as it starts: a note
        self.assertIn("only leaves a note", entry)
        self.assertEqual(self.run_py("setup.py", "--pack", "tickets", "--mode", "stop").returncode, 0)
        self.assertEqual(self.say("b").get("decision"), "block")
        self.assertIn("set to stop", entry)


if __name__ == "__main__":
    unittest.main()
