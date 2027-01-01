"""The person's typed messages, kept word for word only when they switched it on in their own terminal."""
import json, os, subprocess, sys, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base, ROOT, BASH, S, typed_at_a_stand_in

SCRIPT = os.path.join(S, "words_kept.py")
KEY = "AKIA" + "ABCDEFGHIJKLMNOP"                # made up, put together so that no file holds it whole
ORDINARY = [
    "change the price of the fern to 4.50", "the password reset page is broken, look at it", "add a token limit to the form",
    "what is the name of the api key setting?", "revert 9f2c1a7b3d4e5f60718293a4b5c6d7e8f9012345 please",
    "ok do it", "no, the other one", "/clear", "read docs/limits.md and tell me what is missing",
    "where do we keep the secret mix?", "keep the old menu\nand add a new one under it", "my email is maker@example.invalid",
    "call us at 555 0100", "is the key in the till?", "open https://example.invalid/orders?page=2", "yes", "Ärger: ça va? \u2014 好",
    "run the tests, then tell me the count", "src/components/price-list/PriceListItem.tsx has the bug", "password: ask me first",
    "    indented line stays as it is", "set max_words to 200"]


class Words(Base):
    def person(self, *args, typed="yes\n"):
        return typed_at_a_stand_in([SCRIPT] + list(args), typed, self.p, self.env)

    def agent(self, *args):
        return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=self.p, env=dict(self.env, CLAUDECODE="1"),
                              input="yes\n", capture_output=True, text=True, encoding="utf-8")

    def type(self, prompt, **more):
        d = dict({"hook_event_name": "UserPromptSubmit", "session_id": "s", "cwd": self.p, "prompt": prompt}, **more)
        r = self.run_py("words_kept.py", "hook", stdin=json.dumps(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def kept(self):
        path = os.path.join(self.p, ".rulestop", "words", "typed.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def on(self, *args):
        r = self.person("on", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_off_until_the_person_switches_it_on(self):
        self.type("hello")
        self.assertEqual(self.kept(), [])
        self.assertNotEqual(self.person("on", typed="no\n").returncode, 0)
        self.type("hello")
        self.assertEqual(self.kept(), [])

    def test_the_agent_cannot_switch_it_on_off_show_or_empty(self):
        self.assertNotEqual(self.agent("on").returncode, 0)
        self.type("hello")
        self.assertEqual(self.kept(), [])
        self.on()
        self.type("hello")
        for word in ("off", "empty", "show"):
            r = self.agent(word)
            self.assertNotEqual(r.returncode, 0, word)
            self.assertNotIn("hello", r.stdout)
        self.type("still on")
        self.assertEqual(len(self.kept()), 2)

    def test_a_folder_that_came_with_a_clone_keeps_nothing(self):
        os.makedirs(os.path.join(self.p, ".rulestop", "words"))
        self.type("hello")
        self.assertEqual(self.kept(), [])

    def test_ordinary_messages_are_kept_word_for_word_with_their_time(self):
        self.on()
        said = [self.type(m) for m in ORDINARY]
        self.assertEqual([k["text"] for k in self.kept()], ORDINARY)
        self.assertEqual([s for s in said if s], [])
        self.assertRegex(self.kept()[0]["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d")
        shown = self.person("show").stdout
        for m in ORDINARY:
            self.assertIn(m, shown)

    def test_a_line_that_looks_like_a_secret_is_left_out_and_that_is_said(self):
        self.on()
        secrets = ["password: hunter2x9", "the key is " + KEY, "API_KEY=abc123def456", "my password is Tr0ub4dor&3",
                   "token " + "a1B2" * 10, "-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----"]
        for s in secrets:
            out = self.type("log in for me\n" + s + "\nthen check the page")
            self.assertIn("not kept", json.loads(out)["systemMessage"], s)
            text = self.kept()[-1]["text"]
            self.assertIn("log in for me", text)
            self.assertIn("then check the page", text)
            self.assertIn("left out", text)
            for part in ("hunter2x9", KEY, "abc123def456", "Tr0ub4dor", "a1B2a1B2", "MIIabc"):
                self.assertNotIn(part, text, s)

    def test_one_ordinary_line_that_is_left_out_all_the_same(self):
        """A known wrong leave-out: "secret ... is <one word>" reads the same as a password said in words."""
        self.on()
        out = self.type("the secret of good soil is time")
        self.assertIn("not kept", out)

    def test_notes_the_app_sends_itself_are_not_typed(self):
        self.on()
        self.type("<task-notification>\n<task-id>1</task-id>\n</task-notification>")
        self.type("from a helper", agent_id="a1")
        self.assertEqual(self.kept(), [])

    def test_the_days_and_size_limits(self):
        self.on("--days", "2", "--kb", "1")
        self.type("old")
        path = os.path.join(self.p, ".rulestop", "words", "typed.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"time": "2001-01-01T10:00:00+00:00", "text": "very old"}) + "\n")
        for n in range(12):
            self.type("message number %d " % n + "x" * 100)
        texts = [k["text"] for k in self.kept()]
        self.assertNotIn("very old", texts)
        self.assertLessEqual(os.path.getsize(path), 1024)
        self.assertIn("message number 11 ", texts[-1])
        self.type("y" * 5000)
        self.assertLessEqual(os.path.getsize(path), 1024)
        self.assertIn("cut", self.kept()[-1]["text"])

    def test_git_does_not_take_it_and_empty_empties_it(self):
        self.on()
        self.type("hello")
        r = self.sh("git add -A && git status --porcelain --untracked-files=all && git ls-files")
        self.assertNotIn("typed.jsonl", r.stdout)
        self.assertEqual(self.person("empty").returncode, 0)
        self.assertEqual(self.kept(), [])
        self.assertEqual(self.person("off").returncode, 0)
        self.type("after")
        self.assertEqual(self.kept(), [])

    def test_the_hook_line(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            entries = json.load(f)["hooks"]["UserPromptSubmit"]
        line = [h["command"] for e in entries for h in e["hooks"] if "words_kept" in h["command"]][0]
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT)
        run = lambda: subprocess.run([BASH, "-c", line], cwd=self.p, env=env, capture_output=True, text=True,
                                     input=json.dumps({"prompt": "through the hook", "session_id": "s", "cwd": self.p}))
        self.assertEqual((run().returncode, self.kept()), (0, []))
        self.on()
        self.assertEqual(run().returncode, 0)
        self.assertEqual([k["text"] for k in self.kept()], ["through the hook"])


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
