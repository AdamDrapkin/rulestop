"""Looking back over past sessions. Every history here is made up, in the folder CLAUDE_CONFIG_DIR names: this test
never reads the sessions of the person who runs it."""
import json, os, re, subprocess, sys, time, unittest

from test_claims import Base, S
from test_would import snapshot

KEY = "AKIA" + "Q7RSTUVWXYZ23456"          # made up, in the shape of an access key id
ENTRY = json.dumps({"name": "no-publish", "tool": "Bash", "match": "npm publish", "reason": "Not from here.",
                    "fix": "Ask.", "mode": "block"})
REFUSAL = "PreToolUse:Bash hook error: [x]: Action stopped: your check no-publish says: Not from here. What to do: Ask."


class Back(Base):
    setup_rules = False

    def setUp(self):
        super().setUp()
        claude = os.path.join(self.top, "userclaude")
        home = os.path.join(self.top, "home")
        os.mkdir(home)
        # Apple's /usr/bin/python3 keeps its bytecode cache under HOME/Library/Caches: that is the interpreter
        # writing, not our script, and it shows in a snapshot. Told not to, every file our script writes still shows.
        self.env.update(CLAUDE_CONFIG_DIR=claude, HOME=home, USERPROFILE=home, PYTHONDONTWRITEBYTECODE="1")
        self.sessions = os.path.join(claude, "projects", re.sub(r"[^a-zA-Z0-9]", "-", self.p))
        self.n = 0

    def line(self, kind, content, cwd=None, **more):
        self.n += 1
        return json.dumps(dict({"type": kind, "cwd": cwd or self.p, "uuid": "u%d" % self.n,
                                "timestamp": "2026-10-%02dT10:00:%02d.000Z" % (1 + self.n // 60, self.n % 60),
                                "message": {"role": kind, "content": content}}, **more))

    def said(self, text, **more):
        return self.line("user", text, **more)

    def ran(self, ident, command, **more):
        return self.line("assistant", [{"type": "tool_use", "id": ident, "name": "Bash", "input": {"command": command}}], **more)

    def came(self, ident, text="ok", error=False, **more):
        return self.line("user", [{"type": "tool_result", "tool_use_id": ident, "is_error": error, "content": text}], **more)

    def session(self, name, lines, folder=None, age=0):
        path = os.path.join(folder or self.sessions, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        when = time.time() - age
        os.utime(path, (when, when))

    def look(self, *args, code=0):
        r = self.run_py("lookback.py", *args)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout

    def planted(self):
        """Three things the person corrected twice or more, and one rule of theirs that was broken."""
        one = [self.said("I told you not to use tabs in python files."),
               self.said("You forgot to update the changelog."),
               self.said("That's wrong, prices include tax."),
               self.said("Please add a button."),
               self.ran("t1", "npm publish"), self.came("t1"),
               self.ran("t2", "npm publish --tag x"), self.came("t2", REFUSAL, True, toolDenialKind="permission-rule"),
               self.ran("t3", "grep 'npm publish' README.md"), self.came("t3")]
        two = [self.said("Again, I told you: no tabs in python files!"),
               self.said("you forgot the changelog update"),
               self.said("That is wrong. The prices include tax."),
               self.ran("t4", "npm publish"), self.came("t4", REFUSAL, True, toolDenialKind="permission-rule")]
        self.session("one.jsonl", one, age=100)
        self.session("two.jsonl", two)
        return one, two


class Finds(Back):
    def test_three_corrections_and_the_broken_rule(self):
        self.planted()
        out = self.look()
        repeated = out.split("Corrected more than once")[1].split("Refused more than once")[0]
        for words in ("tabs", "changelog", "tax"):
            self.assertIn(words, repeated)
        self.assertEqual(len(re.findall(r"(?m)^\d+\. 2 times", repeated)), 3, out)
        self.assertIn("2026-10-", repeated)
        self.assertNotIn("button", out)
        refused = out.split("Refused more than once")[1]
        self.assertRegex(refused, r"2 times.*no-publish")
        self.assertIn("Codex", out)

    def test_a_check_is_tried_and_the_wrong_stop_is_shown_as_one(self):
        self.planted()
        out = self.look("--try", ENTRY)
        self.assertIn("would have stopped 4 of 4", out)
        self.assertEqual(len(re.findall("looks wrong", out.split("\n", 1)[1])), 1, out)
        self.assertRegex(out, r"looks wrong[^\n]*only reads[^\n]*\n[^\n]*grep")
        self.assertIn("ran", out)
        self.assertIn("refused then", out)

    def test_words_that_are_only_quoted_look_wrong(self):
        self.session("a.jsonl", [self.ran("q", 'git commit -m "say why npm publish is off"'), self.came("q")])
        self.assertRegex(self.look("--try", ENTRY), r"looks wrong[^\n]*quoted")

    def test_an_entry_that_is_not_one_is_said(self):
        self.planted()
        for bad in ("{", '{"match": "("}', '{"name": "x"}', "[]"):
            self.assertIn("cannot be tried", self.look("--try", bad, code=2), bad)


class Harm(Back):
    def test_copies_are_counted_once(self):
        one, two = self.planted()
        first = self.look()
        self.session("fork.jsonl", one + two)
        again = self.look()
        self.assertEqual(first.split("Corrected")[1], again.split("Corrected")[1])
        self.assertIn("would have stopped 4 of 4", self.look("--try", ENTRY))

    def test_a_broken_line_an_empty_file_and_another_project(self):
        self.planted()
        def found(out):                              # the two lists, without the closing lines
            return out.split("Corrected")[1].split("\n\n")[:2]
        first = found(self.look())
        self.session("broken.jsonl", ["{not json", '"user"', '{"type": "user", "message": 7}', "[1]",
                                      '{"type":"assistant","message":{"content":[{"type":"tool_use","name":5,"input":"x"}]}}'])
        self.session("empty.jsonl", [])
        other = [self.said("I told you about the zebra.", cwd="/elsewhere")] * 1
        self.session("x.jsonl", [self.said("you forgot the zebra", cwd="/elsewhere"),
                                 self.said("you forgot the zebra again", cwd="/elsewhere")] + other,
                     folder=os.path.join(os.path.dirname(self.sessions), "-elsewhere"))
        self.session("same-name.jsonl", [self.said("you forgot the zebra", cwd="/elsewhere"),
                                         self.said("you forgot the zebra too", cwd="/elsewhere")])
        out = self.look()
        self.assertNotIn("zebra", out)
        self.assertEqual(found(out), first)
        self.assertIn("Left out", out)

    def test_no_history_at_all(self):
        out = self.look()
        self.assertIn("No past sessions", out)
        os.makedirs(self.sessions)
        self.assertIn("No past sessions", self.look())
        self.assertIn("would have stopped 0", self.look("--try", ENTRY))

    def test_what_a_helper_was_told_is_not_the_person(self):
        self.session("s/subagents/agent-1.jsonl", [self.said("I told you to read the zebra", isSidechain=True),
                                                    self.said("I told you to read the zebra", isSidechain=True),
                                                    self.ran("h", "npm publish", isSidechain=True)])
        self.assertNotIn("zebra", self.look())
        self.assertIn("would have stopped 1 of 1", self.look("--try", ENTRY))

    def test_a_key_is_blanked(self):
        self.session("a.jsonl", [self.said("I told you the key is %s" % KEY), self.said("I told you: key %s" % KEY),
                                 self.ran("k", "npm publish --token %s" % KEY), self.came("k")])
        for out in (self.look(), self.look("--try", ENTRY)):
            self.assertNotIn(KEY, out)
        self.assertIn("[hidden]", self.look())

    def test_past_the_time_limit_it_says_what_was_not_read(self):
        self.planted()
        out = self.look("--seconds", "0")
        self.assertRegex(out, r"Not read: .*2 of 2 files")

    def test_nothing_is_written_unless_a_file_is_asked_for(self):
        self.planted()
        before = snapshot(self.top)
        self.look()
        self.look("--try", ENTRY)
        self.assertEqual(snapshot(self.top), before)
        out = os.path.join(self.top, "report.txt")
        self.look("--out", out)
        with open(out, encoding="utf-8") as f:
            self.assertIn("Corrected more than once", f.read())
        self.look("--out", out, code=2)                 # a file that is there is not written over

    def test_no_socket_is_opened(self):
        self.planted()
        barred = ("import sys, runpy\n"
                  "def no(event, args):\n"
                  "    if event.startswith('socket.'): sys.stderr.write('SOCKET ' + event); raise SystemExit(9)\n"
                  "sys.addaudithook(no)\n"
                  "sys.argv = [sys.argv[1]] + sys.argv[2:]\n"
                  "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        for more in ([], ["--try", ENTRY]):
            r = subprocess.run([sys.executable, "-c", barred, os.path.join(S, "lookback.py")] + more, cwd=self.p,
                               env=self.env, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual((r.returncode, "SOCKET" in r.stderr), (0, False), r.stdout + r.stderr)


class Skill(unittest.TestCase):
    def test_it_asks_first_and_is_listed(self):
        root = os.path.dirname(S)

        def text(*parts):
            with open(os.path.join(root, *parts), encoding="utf-8") as f:
                return f.read()
        body = text("skills", "look-back", "SKILL.md")
        self.assertTrue(body.startswith("---\nname: look-back\ndescription: "))
        for words in ("${CLAUDE_PLUGIN_ROOT}/scripts/lookback.py", "Ask first", "one at a time", "--try", "add-check"):
            self.assertIn(words, body)
        for page in (("README.md",), ("docs", "skills.md")):
            self.assertIn("`/rulestop:look-back`", text(*page))


if __name__ == "__main__":
    unittest.main()
