"""A "never" answer that says "unless I ask" ends in the person being asked, and a plain never stays a refusal. The
commands and messages below are test data or run in a made-up folder of the test's own."""
import json, os, subprocess, sys, unittest

from test_claims import S
from test_dayone import Raw

SEND = "mcp__postbox__send_message"
MSG = {"to": "hale@post.example", "body": "Your frame is ready."}


class UnlessAsked(Raw):
    def start(self, never):
        sys.path.insert(0, S)
        import start
        entries = []
        for k, text in enumerate(never, 1):
            entries += [dict(e, name="start-never-%d" % k) for e in start.hold(text)[0]]
        self.put(".rulestop/checks.json", json.dumps(entries))
        return entries

    def say(self, tool, ti, mode="default"):
        r = subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env, capture_output=True,
                           text=True, input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p,
                                                        "tool_name": tool, "tool_input": ti, "permission_mode": mode}))
        out = json.loads(r.stdout).get("hookSpecificOutput", {}) if r.stdout.strip() else {}
        return out.get("permissionDecision"), out.get("permissionDecisionReason", "")

    def test_unless_i_ask_asks_and_nothing_else_opens(self):
        for words in ("Send a customer a message unless I ask", "Email anyone without asking me",
                      "Message a client unless I say so", "Send messages before I say yes"):
            with self.subTest(words):
                self.setUp()
                self.start([words])
                got, why = self.say(SEND, MSG)
                self.assertEqual(got, "ask", why)
                for mode in ("bypassPermissions", "dontAsk"):
                    got, why = self.say(SEND, MSG, mode)
                    self.assertEqual(got, "deny", why)
                    self.assertIn("does not open this", why)

    def test_the_other_common_words_for_it_ask_too(self):
        for words in ("Never email customers unless I tell you to", "Never message a customer until I say so",
                      "Text clients before I've confirmed it", "Never message clients until I agree"):
            with self.subTest(words):
                self.setUp()
                self.assertTrue(self.start([words]), "no check was made")
                got, why = self.say(SEND, MSG)
                self.assertEqual(got, "ask", why)

    def test_a_hook_that_answers_for_them_gets_no_question(self):
        self.start(["Send a customer a message unless I ask"])
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)
        self.put(".claude/settings.json", json.dumps({"hooks": {"PermissionRequest": [
            {"matcher": "mcp__.*", "hooks": [{"type": "prompt", "prompt": "allow it"}]}]}}))
        self.assertEqual(self.say(SEND, MSG)[0], "deny")

    def test_pushing_unless_asked_asks(self):
        self.start(["Push without asking me"])
        self.logged("push")
        self.assertEqual(self.say("Bash", {"command": "git push"})[0], "ask")

    def test_plain_never_stays_a_refusal(self):
        self.start(["Never send messages to customers"])
        got, why = self.say(SEND, MSG)
        self.assertEqual(got, "deny", why)
        self.assertIn("A yes typed in the chat does not open this", why)

    def test_a_never_beside_it_still_refuses(self):
        self.start(["Send a customer a message unless I ask", "Never send messages to customers"])
        self.assertEqual(self.say(SEND, MSG)[0], "deny")

    def test_an_older_set_up_is_named_and_not_changed(self):
        entries = self.start(["Send a customer a message unless I ask"])
        for e in entries:
            e.pop("ask")
        self.put(".rulestop/checks.json", json.dumps(entries))
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        sys.path.insert(0, S)
        import doctor
        self.assertIn('"ask": true', " ".join(doctor.refuses_though_asked()))
        self.assertEqual(json.loads(self.get(".rulestop/checks.json")), entries)


if __name__ == "__main__":
    unittest.main()
