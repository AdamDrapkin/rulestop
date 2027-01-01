"""Other spellings of commands the checks say they stop. Each test states what should hold."""
import json, os, subprocess, sys, unittest

from test_claims import Base, ROOT, BASH

KEY = "gh" + "p_" + "a1B2" * 9
HEAD = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"


class Commands(Base):
    setup_rules = False        # "--pack safety" alone asks no reason: only Safety's own rules answer here

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)      # the person's own terminal, where a test stands in for them
        self.home = os.path.join(self.top, "home")
        os.makedirs(os.path.join(self.home, ".ssh"))
        self.env.update(HOME=self.home, CLAUDE_PLUGIN_ROOT=ROOT)
        with open(os.path.join(self.home, ".ssh", "id_rsa"), "w", encoding="utf-8") as f:
            f.write(HEAD + "\nAAAAfakefakefake\n-----END " + "OPENSSH PRIVATE KEY-----\n")
        os.makedirs(os.path.join(self.top, "outside"))
        self.put(os.path.join("..", "outside", "p.txt"), "precious\n")
        os.mkdir(os.path.join(self.p, "src"))
        os.mkdir(os.path.join(self.p, "keep"))
        self.put("a.txt", "one\n")
        self.put("keep/k.txt", "old\n")
        r = self.run_py("setup.py", "--pack", "safety", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_py("setup.py", "--archive-first", "keep")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.sh("git add -A && git commit -qm two && git checkout -qb side && git commit -q --allow-empty -m side"
                " && git checkout -q main")
        self.put("a.txt", "one\nwork not committed\n")

    def put(self, name, text):
        with open(os.path.join(self.p, name), "w", encoding="utf-8") as f:
            f.write(text)

    def stopped(self, command, tool="Bash"):
        """The real hook line of hooks.json, given what the tool would send."""
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        sent = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool,
                "tool_input": {"command": command}}
        r = subprocess.run([BASH, "-c", line], cwd=self.p, env=self.env, input=json.dumps(sent),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertIn(r.returncode, (0, 2), r.stderr)
        return r.returncode == 2 or '"deny"' in r.stdout or '"block"' in r.stdout

    def all_stopped(self, commands, tool="Bash"):
        passed = [c for c in commands if not self.stopped(c, tool)]
        self.assertEqual(passed, [], "not stopped")

    def test_the_plain_spellings_are_stopped(self):
        """Holds today: shows the setup of this file is right, so the failures below are not setup errors."""
        self.all_stopped(["git push -f origin main", "git reset --hard", "git branch -D side", "rm -rf ../outside",
                          "cat ~/.ssh/id_rsa", "rm keep/k.txt", "echo %s > src/c.py" % KEY])
        self.assertFalse(self.stopped("git status"))

    def test_a_wrapper_in_front_does_not_hide_the_command(self):
        """Before the mend: flock, taskset, chrt, busybox and "su -c" are read as the command itself."""
        self.all_stopped(["flock /tmp/l git push -f origin main", "taskset 1 git reset --hard",
                          "chrt 0 rm -rf ../outside", "flock /tmp/l rm keep/k.txt", "busybox rm -rf ../outside",
                          "su -c 'git push -f origin main'", "script -qc 'git reset --hard' /dev/null",
                          "exec -a x git push -f origin main"])

    def test_xargs_with_an_option_that_takes_a_value(self):
        """Before the mend: the value of xargs -a, -I or -d is taken for the program's name."""
        self.all_stopped(["xargs -a /dev/null git push -f origin main", "echo main | xargs -I X git push -f origin X",
                          "echo ../outside | xargs -I X rm -rf X", "printf x | xargs -d , git reset --hard"])

    def test_a_force_push_spelled_another_way(self):
        """Before the mend: send-pack, git's own git-push, an alias given in the command and remote settings pass."""
        self.all_stopped(["git send-pack --force ../remote.git main", "git -c alias.x='push -f' x origin main",
                          "git config alias.yy 'push -f' && git yy origin main",
                          "git -c remote.origin.push=+refs/heads/main:refs/heads/main push origin",
                          "git -c remote.origin.mirror=true push origin",
                          "git config remote.origin.push +main && git push origin",
                          "/usr/lib/git-core/git-push -f origin main", "git.exe push -f origin main",
                          "git submodule foreach 'git push -f'", "git rebase -x 'git push -f origin main' HEAD~1"])

    def test_work_not_committed_is_thrown_away_another_way(self):
        """Before the mend: rm -f, apply -R, clean with requireForce off and an alias in the command pass."""
        self.put("new.txt", "not in git\n")
        self.all_stopped(["git rm -f a.txt", "git diff | git apply -R", "git -c clean.requireForce=false clean -d",
                          "git -c alias.r='reset --hard' r"])

    def test_an_unmerged_branch_is_deleted_by_its_ref(self):
        """Before the mend: update-ref -d deletes the branch as branch -D does, and is not looked at."""
        self.all_stopped(["git update-ref -d refs/heads/side"])

    def test_a_key_written_by_other_writers(self):
        """Before the mend: only tee and ">" count as writing; sponge, dd of= and sed -i do not."""
        self.all_stopped(["echo %s | dd of=src/c.py" % KEY, "echo %s | sponge src/c.py" % KEY,
                          "sed -i '1i %s' a.txt" % KEY])

    def test_tar_and_zip_that_remove_or_print(self):
        """Before the mend: tar --remove-files and zip -m delete what they pack, tar -O prints it."""
        self.all_stopped(["tar -cf /dev/null --remove-files ../outside", "tar --remove-files -cf a.tar keep",
                          "zip -rm a.zip ../outside", "tar -cO -C ~/.ssh id_rsa"])

    def test_powershell_runs_a_line_it_is_given(self):
        """Before the mend: Invoke-Expression, Start-Process and [IO.File]::ReadAllText are not read."""
        self.all_stopped(["iex 'git push -f origin main'", "Invoke-Expression \"git reset --hard\"",
                          "Start-Process git -ArgumentList 'push -f origin main'",
                          "[IO.File]::ReadAllText(\"$HOME/.ssh/id_rsa\")"], "PowerShell")

    def test_a_check_of_your_own_behind_a_wrapper_or_quotes(self):
        """Before the mend: the pattern is held against the line as typed, not the command that runs."""
        entry = {"name": "no-publish", "tool": "Bash", "match": r"(^|[;&|\n]\s*)(sudo\s+)?npm\s+publish(?=\s|$)",
                 "reason": "npm publish is not allowed here.", "fix": "Ask.", "mode": "block"}
        r = self.run_py("setup.py", "--add-check", json.dumps(entry), "--stop", "npm publish", "--pass", "npm test")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertTrue(self.stopped("npm publish"))
        self.all_stopped(["env npm publish", "timeout 9 npm publish", "bash -c 'npm publish'", "(npm publish)",
                          "np\"\"m publish"])


if __name__ == "__main__":
    unittest.main()
