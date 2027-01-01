"""The adapters read the hook's own answer; a switch that can fail never carries a merge or a push; the one
ordinary switch-and-merge line; a try that changes nothing. The commands below are test data handed to the
check as text, and the repositories are throwaway folders made by each test."""
import json, os, shutil, subprocess, sys, unittest

from test_adapters import Tools, recorded
from test_claims import BASH, Base, S
from test_round3 import Merging

TOOL_EVENTS = {"codex": ("pre", "codex-bash"), "cursor": ("pre-shell", "cursor-shell"), "antigravity": ("pre", "antigravity-command"),
               "gemini": ("pre", "gemini-shell")}


class AdaptersReadTheAnswer(Tools, Base):
    def test_a_deny_answer_refuses(self):
        for tool in TOOL_EVENTS:
            with self.subTest(tool):
                self.assertIn("Push stopped", self.command(tool, "git push origin main") or "")

    def test_an_ask_answer_refuses_and_says_why_in_codex(self):
        self.config(ask=True, gate=[])                 # the tools that can ask: tests/test_connect3.py
        self.assertIn("cannot ask", self.command("codex", "git push origin main") or "")
        self.assertIsNone(self.command("codex", "git status"))

    def guard_that_says(self, tool, body, command=None):
        """The adapter beside a stand-in check that gives this answer."""
        copy = os.path.join(self.top, "scripts")
        if not os.path.isdir(copy):
            shutil.copytree(S, copy)
        self.put(os.path.join(copy, "guard.py"), body + "\n# rulestop: whole\n")      # a whole guard ends with its mark
        event, name = TOOL_EVENTS[tool]
        d = recorded(name)
        d.update(cwd=self.p, workspace_roots=[self.p], workspacePaths=[self.p])
        if command:                                      # the recorded input with this command in it
            args = (d.get("toolCall") or {}).get("args") or d.get("tool_input") or d
            key = "CommandLine" if "CommandLine" in args else "command"
            args[key] = command
            args.pop("Cwd", None)
        r = subprocess.run([sys.executable, os.path.join(copy, "adapt.py"), tool, event, "--project", self.p], cwd=self.p,
                           env=self.env, input=json.dumps(d), capture_output=True, text=True)
        return self.answer(r, tool)

    def test_anything_unreadable_refuses(self):
        for tool in TOOL_EVENTS:
            for body in ("print('not json')", "print('[]')", "print('{}')", "print('{\"other\": 1}')",
                         "print('{\"hookSpecificOutput\": \"x\"}')",
                         "print('{\"hookSpecificOutput\": {\"permissionDecision\": \"maybe\"}}')",
                         "print('{\"hookSpecificOutput\": {\"permissionDecision\": \"deny\"}}')"):
                with self.subTest(tool=tool, body=body):
                    self.assertIn("stopped", self.guard_that_says(tool, body) or "")

    def test_a_check_that_crashes_refuses_what_cannot_be_taken_back(self):
        """A merge, a push, a deploy and a change to the rule files are refused; ordinary work goes on."""
        crash = "import sys; sys.exit(1)"
        for tool, (event, name) in TOOL_EVENTS.items():
            for command in ("git push origin main", "git merge feature", "vercel deploy --prod", "rm -rf .rulestop",
                            "npm test"):
                with self.subTest(tool=tool, command=command):
                    said = self.guard_that_says(tool, crash, command)
                    if command == "npm test":
                        self.assertIsNone(said)
                    else:
                        self.assertIn("stopped", said or "")

    def test_silence_and_a_warning_pass(self):
        for tool in TOOL_EVENTS:
            for body in ("", "print('{\"systemMessage\": \"a note\"}')",
                         "print('{\"hookSpecificOutput\": {\"hookEventName\": \"PreToolUse\", \"additionalContext\": \"x\"}}')"):
                with self.subTest(tool=tool, body=body):
                    self.assertIsNone(self.guard_that_says(tool, body))


class Lines(Merging):
    def tested(self):
        g = self.gate(branch="feature")
        self.assertEqual(g.returncode, 0, g.stdout + g.stderr)
        self.sh("git switch -q main")
        return g

    def logged(self, kind):
        subprocess.run([BASH, os.path.join(S, "gate.sh"), kind, "the work is ready"], cwd=self.p, env=self.env, capture_output=True)


class ASwitchThatCanFail(Lines):
    SEPARATORS = (";", "||", "|", "&", "\n")

    def check(self, later, kind):
        for sep in self.SEPARATORS:
            for switch in ("git switch nowhere", "git checkout nowhere", "git switch -c main"):
                with self.subTest(sep=sep, switch=switch):
                    self.logged(kind)
                    self.assertRefused(self.bash("%s %s %s" % (switch, sep, later)), "changes branch")

    def test_no_merge_follows(self):
        self.config(test_command="")
        self.check("git merge feature", "merge")

    def test_no_push_follows(self):
        self.check("git push origin main", "push")

    def test_further_back_wrapped_or_inside_a_shell(self):
        self.config(test_command="")
        for cmd in ["git switch nowhere && echo ok ; git merge feature", "git switch nowhere && git merge feature ; git push",
                    "bash -c 'git switch nowhere; git merge feature'", "git switch nowhere ; bash -c 'git merge feature'",
                    "(git switch nowhere) ; git merge feature"]:
            with self.subTest(cmd):
                self.logged("merge")
                self.logged("push")
                self.assertRefused(self.bash(cmd), "changes branch")

    def test_joined_by_and_or_restoring_a_file_is_not_this(self):
        self.config(test_command="")
        for cmd in ["git switch -q other && git merge feature", "git checkout -- ok ; git merge feature",
                    "git checkout ok ; git merge feature"]:
            with self.subTest(cmd):
                self.logged("merge")
                self.assertNotIn("changes branch", self.bash(cmd).stderr)


class TheOrdinaryLine(Lines):
    LINE = "git switch main && git merge feature"

    def test_it_passes_once_after_the_tests(self):
        for cmd in [self.LINE, "git checkout main && git merge --no-ff -m 'add a' feature",
                    "git switch -q main&&git merge --ff-only feature"]:
            with self.subTest(cmd):
                self.tested()
                self.assertAllowed(self.bash(cmd))
                self.assertRefused(self.bash(cmd))

    def test_the_tests_step_says_the_line(self):
        self.assertIn(self.LINE, self.tested().stdout)

    def test_the_first_refusal_says_the_line_and_the_push_step(self):
        r = self.bash(self.LINE + " && git push")
        self.assertRefused(r, self.LINE)
        self.assertIn('gate.%s" push' % ("py" if os.name == "nt" else "sh"), r.stderr)

    def test_without_a_tested_reason_it_is_refused(self):
        self.assertRefused(self.bash(self.LINE), self.LINE)
        self.logged("merge")                      # on main no tests run and nothing is logged
        self.assertRefused(self.bash(self.LINE))

    def test_a_newer_commit_with_the_same_files_is_not_the_tested_one(self):
        self.tested()
        self.sh("git switch -q feature && git commit -q --allow-empty -m again && git switch -q main")
        self.assertRefused(self.bash(self.LINE))

    def test_main_must_be_inside_the_branch(self):
        self.tested()
        self.sh("echo two > b && git add b && git commit -qm two")
        self.assertRefused(self.bash(self.LINE), "merge main into it")

    def test_a_newer_main_from_the_remote_counts(self):
        self.tested()
        self.sh("git commit -q --allow-empty -m far && git update-ref refs/remotes/origin/main HEAD && git reset -q --keep HEAD~1")
        self.assertRefused(self.bash(self.LINE))

    def test_a_tag_of_the_same_name_is_not_trusted(self):
        self.tested()
        self.sh("git tag feature main")
        self.assertRefused(self.bash(self.LINE))

    def test_every_other_form_stays_refused(self):
        self.tested()
        for cmd in ["git switch main ; git merge feature", "git switch main || git merge feature",
                    "git switch main\ngit merge feature", "git switch main && git merge feature && git push",
                    "git switch main && git merge feature ; ls", "git switch main && echo x > a && git merge feature",
                    "cd . && git switch main && git merge feature", "git switch main && git merge feature 2>&1",
                    "git switch main && git merge HEAD", "git switch main && git merge -X theirs feature",
                    "git switch main && git merge -m \"$(date)\" feature", "git switch -f main && git merge feature",
                    "git checkout main feature && git merge feature", "git switch main && git merge feature | tee log",
                    "git switch main & git merge feature", "git switch main && git -C .. merge feature",
                    "git switch main && git merge feature other"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))


class ATryThatChangesNothing(Lines):
    def test_it_does_not_use_up_the_reason(self):
        self.tested()
        self.sh("git switch -q feature")
        self.assertAllowed(self.bash("git merge --ff-only feature"))
        self.assertAllowed(self.bash("git merge main"))
        self.sh("git switch -q main")
        self.assertAllowed(self.bash("git merge feature"))
        self.assertRefused(self.bash("git merge feature"))

    def test_it_still_wants_a_reason(self):
        self.sh("git switch -q feature")
        self.assertRefused(self.bash("git merge main"), "Merge stopped")

    def test_more_in_the_line_uses_it(self):
        self.config(test_command="")
        self.sh("git switch -q feature")
        self.logged("merge")
        self.assertAllowed(self.bash("git merge main && ls"))
        self.assertRefused(self.bash("git merge main"))


if __name__ == "__main__":
    unittest.main()
