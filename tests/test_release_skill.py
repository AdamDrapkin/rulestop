"""Commands a skill or slash command runs while it loads meet the same checks. They have their own event,
PreSkillShellCommand (Claude Code 2.1.332, code.claude.com/docs/en/hooks). It is in a file of its own that
.claude-plugin/plugin.json names: seen on 2.1.50, an event a version does not know fails the whole file it is in."""
import json, os, subprocess, sys, unittest

from test_claims import ROOT, Base


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


class SkillCommands(Base):
    def ask(self, command):
        entry = read("hooks", "skill.json")["hooks"]["PreSkillShellCommand"][0]
        self.assertEqual(entry["matcher"], "Bash|PowerShell")
        d = {"hook_event_name": "PreSkillShellCommand", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": command}, "tool_use_id": "skill-1", "command_name": "notes"}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT)
        return subprocess.run(["sh", "-c", entry["hooks"][0]["command"]], input=json.dumps(d), capture_output=True,
                              text=True, env=env, timeout=30)

    def test_a_push_in_a_skill_is_refused(self):
        r = self.ask("git push origin main")
        self.assertIn('"deny"', r.stdout, r.stderr)
        self.assertIn("Push stopped", r.stdout)

    def test_ordinary_commands_of_a_skill_run(self):
        for c in ("git status", "git log --oneline -5", "cat RULES.md", "ls"):
            r = self.ask(c)
            self.assertEqual((r.returncode, r.stdout), (0, ""), c)

    def test_it_is_the_same_command_as_before_a_tool(self):
        self.assertEqual(read("hooks", "skill.json")["hooks"]["PreSkillShellCommand"][0]["hooks"][0]["command"],
                         read("hooks", "hooks.json")["hooks"]["PreToolUse"][0]["hooks"][0]["command"])

    def test_the_copy_is_written_by_a_program_and_is_current(self):
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "skill_hook.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_older_versions_keep_the_main_file(self):
        self.assertNotIn("PreSkillShellCommand", read("hooks", "hooks.json")["hooks"])
        self.assertEqual(read(".claude-plugin", "plugin.json")["hooks"], "./hooks/skill.json")


if __name__ == "__main__":
    unittest.main()
