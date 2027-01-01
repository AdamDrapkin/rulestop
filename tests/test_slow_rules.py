"""When the time has run out and a check did not run, only Read, Grep and Glob go on, by their exact
names, and the person is told which checks did not run."""
import json, os, shutil, subprocess, sys, unittest

from test_claims import ROOT, Base

TAIL = "a" * 40 + "!"                        # what the first rule backtracks on for longer than any tool waits
SLOW = {"name": "slow", "tool": ".*", "match": "(a+)+$", "reason": "r", "fix": "f", "mode": "block"}
MINE = {"name": "mine", "tool": "Bash", "match": r"tools\.py|chmod|npm run|kubectl|psql", "reason": "mine", "fix": "f",
        "mode": "block"}
FIVE = ("python3 tools.py", "chmod -R 000 src", "npm run deploy", "kubectl apply -f x.yaml", "psql -f drop.sql")


@unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "no alarm on Windows")
class SlowRuleFirst(Base):
    def setUp(self):
        super().setUp()
        self.rules([SLOW, MINE])
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            self.line = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def rules(self, rules):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w", encoding="utf-8") as f:
            json.dump(rules, f)

    def ask(self, command, tool="Bash", ti=None):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool,
             "tool_input": ti or {"command": command}, "permission_mode": "default"}
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT)
        return subprocess.run(["sh", "-c", self.line], cwd=self.p, env=env, input=json.dumps(d), capture_output=True,
                              text=True, timeout=40)

    def stopped(self, r):
        return r.returncode == 2 or '"deny"' in r.stdout

    def test_the_rule_behind_a_slow_one_is_not_lost(self):
        for command in FIVE:
            with self.subTest(command):
                r = self.ask(command + " " + TAIL)
                said = r.stdout + r.stderr
                self.assertTrue(self.stopped(r), (r.returncode, said))
                self.assertIn("did not run", said)
                self.assertIn("your own checks", said)

    def refused(self, tool, ti):
        r = self.ask("", tool, ti)
        said = r.stdout + r.stderr
        self.assertTrue(self.stopped(r), (r.returncode, said))
        self.assertIn("did not run to their end: your own checks", said)
        self.assertIn("run it again, or ask the person", said)

    def test_no_shell_command_goes_on(self):
        for command in ("echo %s >&0001_initial.py", "find src/d5 %s {-delete,-print}",
                        "find src/d6 -name 'f*' ${x:--delete} -o -name %s", "git log -1 ${x:---output=f7.py} -- . %s",
                        "find tools.py %s -f\\\nprintf drop.sql gone", "cat .en* %s", "date -s 2020-01-01 # %s",
                        "echo %s >/dev/null-x", "cat notes.md %s", "ls %s", "git status # %s"):
            with self.subTest(command):
                self.refused("Bash", {"command": command % TAIL})

    def test_no_connected_tool_and_no_other_name_goes_on(self):
        for tool in ("mcp__db__query", "mcp__db__read_query", "mcp__fs__Read", "mcp__db__get_row", "read_file",
                     "ReadAndRun", "LS", "Write"):
            with self.subTest(tool):
                self.write_rule_for(tool)
                self.refused(tool, {"sql": "drop table u " + TAIL, "file_path": "a.txt"})

    def write_rule_for(self, tool):
        self.rules([SLOW, dict(MINE, tool=".*")])

    def test_the_three_plain_reads_go_on_and_are_told(self):
        for tool in ("Read", "Grep", "Glob"):
            with self.subTest(tool):
                r = self.ask("", tool, {"file_path": "notes.md", "pattern": TAIL})
                self.assertFalse(self.stopped(r), r.stdout + r.stderr)
                self.assertIn("did not run", r.stdout)

    def test_a_key_file_is_not_a_plain_read(self):
        for tool, ti in (("Read", {"file_path": ".env", "note": TAIL}), ("Grep", {"pattern": TAIL, "path": "a/id_rsa"}),
                         ("Glob", {"pattern": "*.pem", "note": TAIL})):
            with self.subTest(tool):
                self.refused(tool, ti)

    def test_the_slow_check_is_named_the_second_time(self):
        first = self.ask("cat a " + TAIL).stdout
        second = self.ask("cat b " + TAIL).stdout
        self.assertNotIn("twice", first)
        self.assertIn("twice", second)
        self.assertIn('\\"slow\\"', second)
        self.assertIn("checks.json", second)

    def test_a_project_that_only_watches_is_told_and_not_stopped(self):
        self.rules([dict(SLOW, mode="watch"), dict(MINE, mode="watch")])
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        c["kill"] = True
        with open(path, "w", encoding="utf-8") as f:
            json.dump(c, f)
        r = self.ask("chmod -R 000 src " + TAIL)
        self.assertFalse(self.stopped(r), r.stdout + r.stderr)
        self.assertIn("did not run", r.stdout)



class AnotherProjectsCheck(Base):
    def test_one_that_does_not_answer_lets_only_a_plain_read_on(self):
        code = ("import subprocess, sys\nsys.path.insert(0, %r)\nimport backstop, guard\n"
                "def never(*a, **k): raise subprocess.TimeoutExpired('x', 1)\nbackstop.check = never\n"
                "for tool in ('Bash', 'Read'):\n"
                "    r = guard.theirs(b'{}', {'tool_name': tool, 'tool_input': {'command': 'ls'}}, [%r], [])\n"
                "    print(tool, r[0] if r else None)\n") % (os.path.join(ROOT, "scripts"), self.p)
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ["Bash", "2", "Read", "None"], r.stderr)


if __name__ == "__main__":
    unittest.main()
