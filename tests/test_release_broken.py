"""When the check itself crashes or hangs: a merge, a push, a deploy and a change to the rule files are refused, and
nothing else. The message says what broke and how to get out. The check is run from a copy that is broken on purpose."""
import json, os, shutil, subprocess, sys, time, unittest, unittest.mock

from test_claims import ROOT, S, Base

BROKEN = {"does not load": "def (:\n", "crashes": "raise RuntimeError('planted')\n",
          "leaves with another code": "import sys; sys.exit(1)\n", "hangs": "import time; time.sleep(60)\n"}
REFUSED = (("Bash", {"command": "git push origin main"}), ("Bash", {"command": "git -C . merge feature"}),
           ("Bash", {"command": "netlify deploy --prod"}), ("Bash", {"command": "gh pr merge 3"}),
           ("Bash", {"command": "rm -rf .rulestop"}), ("Bash", {"command": "echo '{}' > .claude/settings.json"}),
           ("Write", {"file_path": ".rulestop/checks.json", "content": "[]"}),
           ("Edit", {"file_path": ".claude/settings.json", "old_string": "a", "new_string": "b"}),
           ("mcp__github__merge_pull_request", {"number": 3}))
ORDINARY = (("Bash", {"command": "ls"}), ("Bash", {"command": "git status"}), ("Bash", {"command": "cat RULES.md"}),
            ("Bash", {"command": "ls .rulestop 2>/dev/null"}), ("Bash", {"command": "npm test > out.txt"}),
            ("Write", {"file_path": "notes.txt", "content": "git push"}), ("Read", {"file_path": "RULES.md"}),
            ("mcp__github__get_pull_request", {"number": 3}))


class Broken(Base):
    def setUp(self):
        super().setUp()
        self.copy = os.path.join(os.path.dirname(self.p), "plugin-copy")
        shutil.copytree(S, os.path.join(self.copy, "scripts"), dirs_exist_ok=True)
        self.addCleanup(shutil.rmtree, self.copy, True)

    def ask(self, body, tool, ti, **more):
        with open(os.path.join(self.copy, "scripts", "guard.py"), "w") as f:
            f.write(body + "\n# rulestop: whole\n")      # a whole guard ends with its mark
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.p, RULESTOP_CHECK_SECONDS="2", **more)
        return subprocess.run([sys.executable, "-B", os.path.join(self.copy, "scripts", "backstop.py")],
                              input=json.dumps(d), capture_output=True, text=True, env=env, timeout=40)

    def test_what_cannot_be_undone_is_refused(self):
        for how, body in BROKEN.items():
            for tool, ti in REFUSED if how == "crashes" else REFUSED[:1]:
                r = self.ask(body, tool, ti)
                self.assertEqual(r.returncode, 2, (how, tool, ti, r.stdout, r.stderr))
                for words in ("check broke", "claude plugin disable rulestop@rulestop"):
                    self.assertIn(words, r.stderr)

    def test_everything_else_runs_and_is_said(self):
        for how, body in BROKEN.items():
            if how == "hangs":                      # no answer in time: no shell command goes on
                r = self.ask(body, *ORDINARY[0])
                self.assertEqual(r.returncode, 2, (r.stdout, r.stderr))
                self.assertIn("did not run to their end", r.stderr)
                continue
            for tool, ti in ORDINARY if how == "crashes" else ORDINARY[:1]:
                r = self.ask(body, tool, ti)
                self.assertEqual(r.returncode, 0, (how, tool, ti, r.stderr))
                self.assertIn("not checked", json.loads(r.stdout)["systemMessage"])

    def test_a_stalled_check_is_answered_inside_the_hooks_own_limit(self):
        """A hook that is cut off lets the action run, so the answer has to come before that."""
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            limit = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"]
        with open(os.path.join(self.copy, "scripts", "guard.py"), "w") as f:
            f.write('import subprocess, sys, time\nsubprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])\n'
                    'time.sleep(60)\n')                  # with a program of its own that stays on
        d = {"hook_event_name": "PreToolUse", "cwd": self.p, "tool_name": "Bash", "tool_input": {"command": "git push"}}
        env = {k: v for k, v in self.env.items() if k != "RULESTOP_CHECK_SECONDS"}
        began = time.monotonic()
        r = subprocess.run([sys.executable, "-B", os.path.join(self.copy, "scripts", "backstop.py")], input=json.dumps(d),
                           capture_output=True, text=True, env=env, timeout=40)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertLess(time.monotonic() - began, limit)

    def test_the_check_is_not_waited_for_on_a_pipe(self):
        """On Windows a program the check started keeps a pipe open, and the wait goes on after the check is stopped."""
        r = self.ask("import os, stat, sys\nsys.stderr.write(str([stat.S_ISFIFO(os.fstat(n).st_mode) for n in (0, 1, 2)]))\n"
                     "sys.exit(2)\n", *REFUSED[0])
        self.assertEqual((r.returncode, r.stderr), (2, "[False, False, False]"))

    def test_on_windows_the_whole_tree_is_stopped(self):
        """A stand-in for Windows: what taskkill itself does there can only be seen on Windows."""
        sys.path.insert(0, S)
        self.addCleanup(sys.path.remove, S)
        import backstop
        for fault in (None, OSError(), subprocess.TimeoutExpired("taskkill", 1)):
            p = unittest.mock.Mock(pid=4321)
            with unittest.mock.patch.object(backstop.subprocess, "run", side_effect=fault) as run:
                backstop.stop(p, windows=True)
            self.assertEqual(run.call_args.args[0], ["taskkill", "/T", "/F", "/PID", "4321"])
            self.assertLessEqual(run.call_args.kwargs["timeout"], 1)
            p.kill.assert_called_once_with()

    def test_a_group_the_person_turned_down_stays_down(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            json.dump({"kill": True}, f)
        self.assertEqual(self.ask(BROKEN["crashes"], *REFUSED[0]).returncode, 0)

    def test_a_project_never_set_up_is_left_alone(self):
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        r = self.ask(BROKEN["crashes"], *REFUSED[0], RULESTOP_MEMORY=os.path.join(self.copy, "none"))
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_a_working_check_is_passed_on_as_it_is(self):
        for body, code, out in (("print('{\"a\": 1}')", 0, '{"a": 1}\n'), ("", 0, ""),
                                ("import sys; sys.stderr.write('no'); sys.exit(2)", 2, "")):
            r = self.ask(body, *REFUSED[0])
            self.assertEqual((r.returncode, r.stdout), (code, out))

    def test_the_hooks_go_through_it(self):
        for name, event in (("hooks.json", "PreToolUse"), ("skill.json", "PreSkillShellCommand")):
            with open(os.path.join(ROOT, "hooks", name)) as f:
                command = json.load(f)["hooks"][event][0]["hooks"][0]["command"]
            self.assertIn("scripts/backstop.py", command)


if __name__ == "__main__":
    unittest.main()
