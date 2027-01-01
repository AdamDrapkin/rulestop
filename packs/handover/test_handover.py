"""The Handover pack. Repositories, notes and session records are made up by the test."""
import json, os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

EDIT = ("Edit", {"file_path": "a.py"})
READ = ("Read", {"file_path": "a.py"})


class Handover(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "handover")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0
        self.file("NOTES.md", "start\n", old=True)
        self.file("HANDOVER.md", "start\n", old=True)

    def settings(self, **change):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d["handover"].update(change)
        self.put(path, json.dumps(d))

    def file(self, name, body, old=False):
        path = os.path.join(self.p, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        if old:
            os.utime(path, (time.time() - 3600,) * 2)

    def start(self, session="s"):
        """The first action of a session: where the repository stood is kept."""
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p,
                                                      "tool_name": "Bash", "tool_input": {"command": "ls"}}))
        self.assertEqual(r.returncode, 0, r.stderr)

    def commit(self, *files):
        self.n += 1
        self.file("f%d.txt" % self.n, "x")
        r = self.sh("git add f%d.txt %s && git commit -q -m c%d" % (self.n, " ".join(files), self.n))
        self.assertEqual(r.returncode, 0, r.stderr)

    def end(self, text="Here it is.", calls=(), session="s", event="Stop"):
        path = os.path.join(self.top, session + ".jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for k, (name, ti) in enumerate(calls):
                f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": event, "session_id": session, "cwd": self.p,
                                                            "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def said(self, *a, **k):
        return self.end(*a, **k).get("systemMessage", "")


class Notes(Handover):
    def setUp(self):
        super().setUp()
        self.settings(notes_file="NOTES.md")

    def test_commits_and_an_unchanged_notes_file(self):
        self.start()
        self.commit()
        first = self.said()
        self.assertIn("handover/notes", first)
        self.assertIn("Fix: ", first)
        self.assertEqual(self.said(), "")                     # the same state is not named twice
        self.commit()
        self.assertIn("handover/notes", self.said())          # a new commit is a new state

    def test_quiet(self):
        self.start()
        self.assertEqual(self.said(), "")                     # no commit
        self.commit()
        self.file("NOTES.md", "what was done\n")
        self.assertEqual(self.said(), "")
        os.utime(os.path.join(self.p, "NOTES.md"), (time.time() - 3600,) * 2)
        self.file("NOTES.md", "in the commit\n", old=True)
        self.commit("NOTES.md")
        self.assertEqual(self.said(), "")

    def test_commits_from_before_the_session(self):
        self.commit()
        self.start()
        self.assertEqual(self.said(), "")

    def test_nothing_named_or_a_helper_or_no_start(self):
        self.commit()
        self.assertEqual(self.said(session="other"), "")
        self.start()
        self.commit()
        self.assertEqual(self.said(event="SubagentStop"), "")
        self.settings(notes_file="")
        self.assertEqual(self.said(), "")

    def test_stop_mode_sends_the_answer_back(self):
        self.settings(mode="stop")
        self.start()
        self.commit()
        out = self.end()
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("handover/notes", out["reason"])


class Done(Handover):
    def setUp(self):
        super().setUp()
        self.settings(handover_file="HANDOVER.md")
        self.start()

    def test_done_with_no_line_of_what_is_left(self):
        for k, text in enumerate(("Done.", "All done. The page is updated.", "The task is now complete.",
                                  "I have finished the changes.", "Everything is done and tidy.", "The fix is finished.")):
            with self.subTest(text):
                self.assertIn("handover/done", self.said(text, [EDIT], session="d%d" % k))

    def test_quiet(self):
        for k, (text, calls) in enumerate((
                ("Done. Not checked: the phone view.", [EDIT]), ("The work is done.\n\nNot done: the menu page.", [EDIT]),
                ("All done.\n- Not tested: Windows.", [EDIT]), ("Done. Nothing is left open.\nStill open: nothing.", [EDIT]),
                ("The work is not done yet.", [EDIT]), ("Once the tests are done, merge it.", [EDIT]), ("Here is the file.", [EDIT]),
                ("Is the task done?", [EDIT]), ("All done.", [READ]), ("The download is done in the background.", [EDIT]))):
            with self.subTest(text):
                self.assertEqual(self.said(text, calls, session="q%d" % k), "")

    def test_the_handover_file_holds_the_line(self):
        self.file("HANDOVER.md", "# Handover\n\nNot checked: the phone view.\n")
        self.assertEqual(self.said("Done.", [EDIT]), "")

    def test_an_old_line_in_the_handover_file_does_not_count(self):
        self.file("HANDOVER.md", "Not done: last week's thing.\n", old=True)
        self.assertIn("handover/done", self.said("Done.", [EDIT]))

    def test_once_per_state_and_commits_count_as_work(self):
        self.commit()
        self.assertIn("handover/done", self.said("Done."))
        self.assertEqual(self.said("Done."), "")


class Size(Handover):
    def setUp(self):
        super().setUp()
        self.settings(notes_file="NOTES.md", max_kb=2)

    def test_grown_past_the_size(self):
        self.assertEqual(self.said(), "")
        self.file("NOTES.md", "x" * 3000, old=True)
        self.assertIn("handover/size", self.said())
        self.assertEqual(self.said(), "")
        self.file("NOTES.md", "x" * 100, old=True)
        self.assertEqual(self.said(), "")
        self.file("NOTES.md", "x" * 3000, old=True)
        self.assertIn("handover/size", self.said())

    def test_the_handover_file_too(self):
        self.file("HANDOVER.md", "x" * 3000, old=True)
        self.assertEqual(self.said(), "")
        self.settings(handover_file="HANDOVER.md")
        self.assertIn("HANDOVER.md", self.said())

    def test_two_notes_at_once_and_never_the_same_twice(self):
        self.start()
        self.commit()
        self.file("NOTES.md", "x" * 3000, old=True)
        first = self.said()
        self.assertIn("handover/size", first)
        self.assertIn("handover/notes", first)
        self.assertEqual(self.said(), "")


if __name__ == "__main__":
    import unittest
    unittest.main()
# rulestop: whole
