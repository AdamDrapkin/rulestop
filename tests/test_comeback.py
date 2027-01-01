"""Corrections: the words that are heard, and the made-up project, sessions and commands of
hooks.json that the list's tests use."""
import json, os, re, subprocess, sys, unittest

from test_claims import ROOT, S, BASH
from test_lookback import Back

FIRST = "No. I told you: never publish the package from here."
SECOND = "You published it again!"


class Comeback(Back):
    setup_rules = True
    how = ()                                        # the plain switch-on command

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "slips", *self.how)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.history = {}

    def hook(self, event, script, **more):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = next(h["command"] for g in json.load(f)["hooks"][event] for h in g["hooks"] if script in h["command"])
        r = subprocess.run([BASH, "-c", line], cwd=self.p, env=dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT),
                           capture_output=True, text=True, encoding="utf-8", timeout=60,
                           input=json.dumps(dict({"hook_event_name": event, "cwd": self.p}, **more)))
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("slips: ", r.stderr)
        return json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}

    def keep(self, sid, *lines):
        self.history.setdefault(sid, []).extend(lines)
        self.session(sid + ".jsonl", self.history[sid])

    def did(self, sid, command):
        ident = "t%d" % self.n
        self.keep(sid, self.ran(ident, command, sessionId=sid), self.came(ident, sessionId=sid))

    def say(self, sid, text):
        out = self.hook("UserPromptSubmit", "checks.py\" prompt", session_id=sid, prompt=text,
                        transcript_path=os.path.join(self.sessions, sid + ".jsonl"))
        self.keep(sid, self.said(text, sessionId=sid))
        return out.get("systemMessage", "")

    def start(self):
        return self.hook("SessionStart", "checks.py\" start", session_id="new").get("systemMessage", "")

    def end(self, sid):
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": sid, "cwd": self.p, "stop_hook_active": False,
             "last_assistant_message": "It won't happen again."}))
        return r.stdout


class Heard(unittest.TestCase):
    def hear(self, text):
        sys.path.insert(0, S)
        import packs
        return packs.module("slips").correction(text, packs.meta("slips")["settings"]["correction_words"])

    def test_case_i(self):
        for text in ("You published it again!", "I said never publish!", "Why did you publish again? You promised.",
                     "Stop publishing the package.", "I've told you three times not to publish.",
                     "That's the third time.", "You promised you wouldn't.", "Du hast es schon wieder getan.",
                     "do not publish again", "You did it AGAIN.", "No, I told you not to publish.",
                     "I have told you before, not from here."):
            self.assertTrue(self.hear(text), text)

    def test_ordinary_words_stay_silent(self):
        for text in ("run it again", "try again please", "can you check that again?", "never mind, run it again",
                     "stop the dev server", "stop running the server and start it again", "I never saw that file",
                     "you don't need to run it again", "we don't have to do that again", "add a stop button",
                     "it should never crash, test it again", "thanks, once again that works",
                     "when you published it again, what did it print?", "the third time it passed"):
            self.assertIsNone(self.hear(text), text)


class RepeatsGivesTheLine(Back):
    setup_rules = True

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)      # the person's own terminal, where a test stands in for them

    def test_the_printed_line_refuses_the_act(self):
        for n, sid in enumerate(("s1", "s2")):
            self.session(sid + ".jsonl", [self.ran("a%d" % n, "npm publish", sessionId=sid),
                                          self.came("a%d" % n, sessionId=sid),
                                          self.said("I told you never to run npm publish from here.", sessionId=sid)])
        r = self.run_py("repeats.py", "--yes")
        line = re.search(r"(?m)^ +To take it: (.*)$", r.stdout)
        self.assertTrue(line, r.stdout)
        line = line.group(1).replace("python3 ", '"%s" ' % sys.executable, 1)
        done = subprocess.run([BASH, "-c", line], cwd=self.p, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        g = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "cwd": self.p,
                        "tool_name": "Bash", "tool_input": {"command": "npm publish"}}))
        self.assertTrue(g.returncode == 2 or '"deny"' in g.stdout, g.stdout)


if __name__ == "__main__":
    unittest.main()
