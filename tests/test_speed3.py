"""A linked git worktree with no settings of its own goes by the main folder's. A folder that is no worktree of the
project does not."""
import json, os, shutil, subprocess, sys, unittest

from test_claims import BASH, ROOT, S, Base


class Worktree(Base):
    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.top, "wt")
        self.sh("git worktree add -q ../wt -b side && mkdir ../wt/sub && echo x > ../wt/sub/a.txt")
        self.assertFalse(os.path.exists(os.path.join(self.wt, ".rulestop")))

    def ask(self, folder, command=None, tool="Bash", ti=None, script="guard.py"):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": folder, "tool_name": tool,
             "permission_mode": "default", "tool_input": ti or {"command": command}}
        env = dict(self.env, CLAUDE_PROJECT_DIR=folder)
        r = subprocess.run([sys.executable, "-B", os.path.join(S, script)], cwd=folder, env=env, input=json.dumps(d),
                           capture_output=True, text=True, timeout=30)
        said = json.loads(r.stdout).get("hookSpecificOutput", {}) if r.stdout.strip() else {}
        return said.get("permissionDecision") or {0: "allow"}.get(r.returncode, "deny")

    def test_the_main_folders_settings_hold_there(self):
        for folder in (self.wt, os.path.join(self.wt, "sub")):
            self.assertEqual(self.ask(folder, "git push origin side"), "deny", folder)
        self.assertEqual(self.ask(self.wt, tool="Write", ti={"file_path": os.path.join(self.p, ".rulestop",
                                  "enforcement.json"), "content": "{}"}), "deny")

    def test_ordinary_work_there_runs_and_leaves_nothing_behind(self):
        for command in ("ls", "rm sub/a.txt", "git commit -qam work", "git push --help"):
            self.assertEqual(self.ask(self.wt, command), "allow", command)
        self.assertEqual(self.ask(self.wt, "git push origin side"), "deny")
        self.assertFalse(os.path.exists(os.path.join(self.wt, ".rulestop")))

    def test_a_reason_logged_there_counts_there(self):
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.wt)
        r = subprocess.run([BASH, os.path.join(S, "gate.sh"), "push", "from the worktree"], cwd=self.wt, env=env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.ask(self.wt, "git push origin side"), "allow")

    def test_the_agent_does_not_take_it_out_from_under_the_settings(self):
        for command in ("rm .git", "mv .git aside", "mkdir .rulestop && echo '{}' > .rulestop/enforcement.json"):
            self.assertEqual(self.ask(self.wt, command), "deny", command)

    def test_it_is_refused_there_too_when_the_check_is_broken(self):
        copy = os.path.join(self.top, "plugin-copy", "scripts")
        shutil.copytree(S, copy)
        with open(os.path.join(copy, "guard.py"), "w") as f:
            f.write("raise RuntimeError('planted')\n# rulestop: whole\n")
        self.assertEqual(self.ask(self.wt, "git push origin side", script=os.path.join(copy, "backstop.py")), "deny")

    def test_its_own_settings_win(self):
        os.mkdir(os.path.join(self.wt, ".rulestop"))
        with open(os.path.join(self.wt, ".rulestop", "enforcement.json"), "w") as f:
            json.dump({"kill": True}, f)
        self.assertEqual(self.ask(self.wt, "git push origin side"), "allow")

    def test_a_folder_that_is_no_worktree_of_it_is_left_alone(self):
        other = os.path.join(self.top, "other")
        self.sh("git init -q ../other")
        self.assertEqual(self.ask(other, "git push origin side"), "allow")
        forged = os.path.join(self.top, "forged")                   # names the worktree's git folder, which names wt
        os.mkdir(forged)
        shutil.copy(os.path.join(self.wt, ".git"), forged)
        self.assertEqual(self.ask(forged, "git push origin side"), "allow")

    def test_the_read_hook_reaches_it(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = json.load(f)["hooks"]["PreToolUse"][1]["hooks"][0]["command"]
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        with open(os.path.join(self.wt, "id_rsa"), "w") as f:
            f.write("-----BEGIN RSA %s-----\nbWFkZSB1cA==\n-----END RSA %s-----\n" % (("PRIVATE" + " KEY",) * 2))
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.wt, "tool_name": "Read",
             "tool_input": {"file_path": os.path.join(self.wt, "id_rsa")}}
        r = subprocess.run([BASH, "-c", line], cwd=self.wt, input=json.dumps(d), capture_output=True, text=True,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=self.wt, CLAUDE_PLUGIN_ROOT=ROOT))
        self.assertIn('"deny"', r.stdout, r.stderr)


if __name__ == "__main__":
    unittest.main()
