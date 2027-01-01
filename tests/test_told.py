"""What was stopped is said in the conversation: a refusal asks the agent to tell the person, once and in plain words."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S

sys.path.insert(0, S)
import lib  # noqa: E402
import adapters  # noqa: E402

PUSH = "git push origin main"
WHY = "Push stopped: no reason is logged. What to do: log one and try again."


class Told(Base):
    def setUp(self):
        home = None
        super().setUp()
        home = os.path.join(self.top, "home")
        os.mkdir(home)
        self.env["HOME"] = self.env["USERPROFILE"] = home

    def pre(self, command=PUSH, **more):
        d = dict({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                  "tool_input": {"command": command}}, **more)
        r = subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env,
                           input=json.dumps(d), capture_output=True, text=True, encoding="utf-8")
        return r, json.loads(r.stdout) if r.stdout.strip() else {}

    def test_a_refusal_asks_for_it_to_be_told_and_is_else_as_it_was(self):
        r, out = self.pre()
        said = out["hookSpecificOutput"]
        self.assertEqual((r.returncode, sorted(out), said["permissionDecision"]), (0, ["hookSpecificOutput"], "deny"))
        reason = said["permissionDecisionReason"]
        self.assertTrue(reason.startswith("Push stopped: "), reason)
        self.assertIn("What to do: ", reason)
        self.assertTrue(reason.endswith(lib.TELL), reason)
        self.assertEqual(reason.count(lib.TELL), 1)

    def test_a_helper_passes_it_on(self):
        reason = self.pre(agent_id="h1")[1]["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertTrue(reason.endswith(lib.TELL_HELPER), reason)
        self.assertNotIn(lib.TELL, reason)

    def test_a_helper_is_given_the_request_word_for_word_not_just_asked_to_pass_it_on(self):
        """A helper that only names a check or pastes the refusal, instead of telling the person in plain words,
        did not pass our request on (seen with a real model): the words it must send on are themselves in its
        instructions now, so it has something exact to carry rather than a request to word on its own."""
        reason = self.pre(agent_id="h1")[1]["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn('Tell the person in one or two plain sentences what was not done, why, and what happens '
                      'instead, without quoting this or naming the check.', reason)

    def test_an_allowed_call_says_nothing(self):
        r, out = self.pre("ls")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_a_command_too_long_to_read(self):
        reason = self.pre("git push origin main # " + "x" * 1000001)[1]["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertTrue(reason.endswith(lib.TELL), reason[-200:])

    def test_another_tool_is_told_the_same(self):
        d = {"session_id": "c1", "cwd": self.p, "hook_event_name": "PreToolUse", "tool_name": "Bash",
             "tool_input": {"command": PUSH}}
        r = subprocess.run([sys.executable, os.path.join(S, "adapt.py"), "codex", "pre", "--project", self.p],
                           cwd=self.p, env=self.env, input=json.dumps(d), capture_output=True, text=True, encoding="utf-8")
        reason = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertEqual(reason.count(lib.TELL), 1, r.stdout + r.stderr)


class Lowered(Told):
    """A check the person has on watch (warn) or off: no refusal, so nothing new is said."""
    setup_rules = False

    def test_watch_and_off_hear_nothing_new(self):
        os.makedirs(os.path.join(self.p, ".rulestop"))
        for mode in ("watch", "off"):
            with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w", encoding="utf-8") as f:
                json.dump({"groups": {"gate": mode}}, f)
            r, out = self.pre()
            self.assertNotIn("tell the person in your final reply", r.stdout + r.stderr, mode)
            self.assertNotEqual((out.get("hookSpecificOutput") or {}).get("permissionDecision"), "deny", mode)


for name in [n for n in vars(Told) if n.startswith("test_")]:
    setattr(Lowered, name, None)       # only its own test runs with the checks lowered


class Forms(unittest.TestCase):
    def test_the_note_is_added_once(self):
        once = lib.ask_to_tell(WHY)
        self.assertEqual(once, WHY + lib.TELL)
        self.assertEqual(lib.ask_to_tell(once), once)
        self.assertEqual(lib.ask_to_tell(lib.ask_to_tell(WHY, True)), WHY + lib.TELL_HELPER)

    def test_cursor_does_not_show_it_to_the_person(self):
        out = adapters.ALL["cursor"].answer(lib.ask_to_tell(WHY))
        self.assertEqual((out["user_message"], out["agent_message"]), (WHY, WHY + lib.TELL))

    def test_grok_has_no_room_for_it_and_keeps_what_to_do(self):
        short = adapters.ALL["grok"].answer(lib.ask_to_tell(WHY))["reason"]
        self.assertLessEqual(len(short), 256)
        self.assertEqual(short, adapters.ALL["grok"].answer(WHY)["reason"] + " Tell the person.")
        long = "Push stopped: " + "because " * 40 + ". What to do: " + "do this " * 25
        self.assertEqual(adapters.ALL["grok"].answer(lib.ask_to_tell(long))["reason"], adapters.ALL["grok"].answer(long)["reason"])


if __name__ == "__main__":
    unittest.main()
