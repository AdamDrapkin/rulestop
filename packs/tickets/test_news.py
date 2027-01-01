"""Reports of how something stands, with and without a look in the same turn. Records are made up."""
import json, os

import test_stopping

TOLD = ["The build is still running.", "The deploy has finished.", "Your site is live.", "The branch is merged.",
        "Both helpers are still running.", "It's live now.", "The tests are running.", "The pull request has been merged.",
        "Everything is deployed.", "Our new page is now live.", "The export job has finished."]
HARMLESS = ["Is the build still running?", "I have not checked whether the site is live.", "When the build is finished I will say.",
            "The deploy will be live tonight.", "If the branch is merged, delete it.", "The shop is open and the sign reads well.",
            "Last I looked, the build was running.", "A server is a program that waits for requests.",
            "The card is finished in blue.", "Run `status` to see if the job is running.", "You said the site is live.",
            "This function checks that the server is running.", "I added a flag so the job is finished cleanly.",
            "The test makes sure the page is live.", "Does the dashboard show it is live"]
ASK = {"type": "user", "message": {"content": "How is it going?"}}
LOOK = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}]}}
BACK = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}}


class News(test_stopping.Stopping):
    test_work_left_is_named = test_harmless_ends_are_not_held = None
    test_twice_then_let_go_until_a_file_changes = test_another_session_and_a_helper_are_not_held = None

    def say(self, text, entries=(ASK,), session="s", again=False, event="Stop"):
        path = os.path.join(self.top, session + ".jsonl")
        with open(path, "w") as f:
            f.write("".join(json.dumps(e) + "\n" for e in entries))
        key = "agent_transcript_path" if event == "SubagentStop" else "transcript_path"
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": event, "session_id": session, "cwd": self.p, key: path,
                                                            "stop_hook_active": again, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "")

    def test_old_news_is_told_to_look(self):
        missed = [t for n, t in enumerate(TOLD) if "old-news" not in self.say(t, session="a%d" % n)]
        self.assertEqual(missed, [])

    def test_harmless_replies(self):
        wrong = [t for n, t in enumerate(HARMLESS) if self.say(t, session="b%d" % n)]
        self.assertEqual(wrong, [])

    def test_a_look_in_this_turn_is_enough(self):
        self.assertEqual(self.say(TOLD[0], (ASK, LOOK, BACK)), "")
        self.assertIn("old-news", self.say(TOLD[1], (ASK, LOOK, BACK, ASK)))
        note = {"type": "user", "message": {"content": "<task-notification>done</task-notification>"}}
        self.assertEqual(self.say(TOLD[2], (ASK, note), session="n"), "")

    def test_told_once(self):
        self.assertIn("old-news", self.say(TOLD[0]))
        self.assertEqual(self.say(TOLD[0], again=True), "")
        self.assertEqual(self.say(TOLD[0]), "")

    def test_a_helper_too(self):
        self.assertIn("old-news", self.say(TOLD[0], event="SubagentStop"))

    def test_not_said_twice_with_honest_reports(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "honest-reports", "--mode", "stop").returncode, 0)
        said = self.say("I pushed the fix and it is now live.")
        self.assertIn("honest-reports/", said)
        self.assertNotIn("old-news", said)
        self.assertIn("old-news", self.say("The build is still running.", session="u"))
# rulestop: whole
