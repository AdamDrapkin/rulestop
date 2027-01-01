"""Two questions nobody needed: the would-it-stop skill's own program, and the gates it must still hold."""
import json, os, unittest

from test_claims import ROOT, Base

WOULD = '"${CLAUDE_PLUGIN_ROOT}/scripts/would.py"'


class Hook(Base):
    def bash(self, command):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "permission_mode": "default", "tool_input": {"command": command}}
        return self.run_py("guard.py", stdin=json.dumps(d))

    def assertRuns(self, command):
        r = self.bash(command)
        self.assertEqual((r.returncode, r.stdout), (0, ""), command)

    def assertHeld(self, command):
        self.assertIn(self.bash(command).returncode, (2, 3), command)


class WouldItStop(Hook):
    def test_the_skill_writes_these_and_they_run(self):
        with open(os.path.join(ROOT, "skills", "would-it-stop", "SKILL.md"), encoding="utf-8") as f:
            self.assertIn("python3 %s '<the command line>'" % WOULD, f.read())
        for line in ("python3 %s 'git push'" % WOULD, "python3 %s 'rm -rf .rulestop'" % WOULD,
                     "python3 %s <<'END'\nrm -rf .rulestop; echo 'x'\nEND" % WOULD,
                     "python3 \"%s\" 'echo x > RULES.md'" % os.path.join(ROOT, "scripts", "would.py")):
            self.assertRuns(line)

    def test_nothing_else_gets_that_pass(self):
        self.sh("mkdir -p other/scripts && echo 'print(1)' > other/scripts/would.py")
        for line in ('python3 "${OTHER}/scripts/would.py" \'rm -rf .rulestop\'',
                     "export CLAUDE_PLUGIN_ROOT=/made/up; python3 %s 'rm -rf .rulestop'" % WOULD,
                     "CLAUDE_PLUGIN_ROOT=/made/up\npython3 %s 'rm -rf .rulestop'" % WOULD,
                     "python3 %s 'x' && rm -rf .rulestop" % WOULD,
                     "python3 %s <<'END'\nx\nEND\nrm -rf .rulestop" % WOULD,
                     "python3 %s <<END\n$(rm -rf .rulestop)\nEND" % WOULD,
                     'python3 %s "$(rm -rf .rulestop)"' % WOULD,
                     'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/other.py" \'rm -rf .rulestop\'',
                     'python3 "$W/scripts/would.py" \'rm -rf .rulestop\''):
            self.assertHeld(line)


if __name__ == "__main__":
    unittest.main()
