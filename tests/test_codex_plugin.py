"""The folder as a Codex plugin, after developers.openai.com/codex/hooks and /plugins/build (read 2026-12-22).
Not tried inside Codex: the inputs are made up and the manifest is only read by these tests."""
import glob, json, os, subprocess, sys, unittest

from test_claims import Base, BASH, ROOT


def load(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


class Plugin(Base):
    def stdin(self, command="git push origin main"):
        return json.dumps({"session_id": "s", "turn_id": "t", "hook_event_name": "PreToolUse", "cwd": self.p,
                           "tool_name": "Bash", "tool_input": {"command": command}})

    def plugin_hook(self, event, stdin):
        command = load("hooks", "codex.json")["hooks"][event][0]["hooks"][0]["command"]
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT, PLUGIN_ROOT=ROOT)
        env.pop("CLAUDE_PROJECT_DIR")                          # Codex does not set it
        return subprocess.run([BASH, "-c", command], cwd=self.p, env=env, input=stdin, capture_output=True, text=True)

    def checked(self):
        lines = []
        for path in glob.glob(os.path.join(self.p, ".rulestop", "log", "*.jsonl")):
            with open(path) as f:
                lines += [l for l in f if '"group": "adapter"' in l]
        return len(lines)

    def test_the_manifest_gives_codex_its_own_hooks_and_the_skills(self):
        m = load(".codex-plugin", "plugin.json")
        self.assertEqual((m["name"], m["hooks"], m["skills"]), ("rulestop", "./hooks/codex.json", "./skills/"))
        hooks = load("hooks", "codex.json")["hooks"]
        self.assertEqual(set(hooks), {"SessionStart", "PreToolUse", "PostToolUse", "Stop", "SubagentStop"})
        for entry in hooks.values():
            for h in entry[0]["hooks"]:
                self.assertIn("--plugin", h["command"])
                self.assertIn("--plugin", h["commandWindows"])

    def test_the_plugin_hook_refuses_as_the_project_hook_does(self):
        r = self.plugin_hook("PreToolUse", self.stdin())
        self.assertIn('"permissionDecision": "deny"', r.stdout, r.stderr)

    def test_both_ways_on_check_one_action_once(self):
        first = self.run_py("adapt.py", "codex", "pre", "--project", self.p, stdin=self.stdin())
        second = self.plugin_hook("PreToolUse", self.stdin())
        self.assertIn("deny", first.stdout)
        self.assertEqual(second.stdout, first.stdout, second.stderr)
        self.assertEqual(self.checked(), 1)
        self.plugin_hook("PreToolUse", self.stdin())            # the same command again is a new action
        self.assertEqual(self.checked(), 2)


if __name__ == "__main__":
    unittest.main()
