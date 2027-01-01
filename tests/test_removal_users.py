"""A tool's folder in the person's home that holds our checks, when the tool is told to use another one. The commands
are test data, handed to the check as text: nothing is removed."""
import os, unittest
from test_dayone import Raw


class World(Raw):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        self.home = os.path.join(self.top, "home")
        self.codex = os.path.join(self.top, "codex-h")
        self.claude = os.path.join(self.home, ".claude")
        for folder in (self.home, self.codex, self.claude, os.path.join(self.top, "cfg")):
            os.makedirs(folder, exist_ok=True)
        self.env.update(HOME=self.home, USERPROFILE=self.home, CODEX_HOME=self.codex,
                        CLAUDE_CONFIG_DIR=os.path.join(self.top, "cfg"))
        r = self.run_py("connect.py", "codex")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def lay(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.put(path, text)

    def refused(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertEqual(self.decision("Bash", {"command": line}), "deny", line)

    def allowed(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertIsNone(self.decision("Bash", {"command": line}), line)


class Codex(World):
    def held(self):
        config = os.path.join(self.codex, "config.toml")
        self.refused('rm -rf "$CODEX_HOME"', "rm -rf " + self.codex, 'mv "$CODEX_HOME" x',
                     'rm "$CODEX_HOME/config.toml"', 'mv "${CODEX_HOME}/config.toml" x',
                     'truncate -s 0 "$CODEX_HOME/config.toml"', ': > "$CODEX_HOME/config.toml"')
        with self.subTest("written over"):
            self.assertEqual(self.decision("Write", {"file_path": config, "content": ""}), "deny")

    def test_our_hook_lines_in_the_settings(self):
        self.lay(os.path.join(self.codex, "config.toml"),
                 '[[hooks.PreToolUse]]\n[[hooks.PreToolUse.hooks]]\ncommand = "python3 /x/scripts/adapt.py codex pre"\n')
        self.held()

    def test_our_plugin_switched_on(self):
        self.lay(os.path.join(self.codex, "config.toml"), '[plugins."rulestop@rulestop"]\nenabled = true\n')
        self.held()

    def test_the_persons_yes_to_this_projects_hooks(self):
        hooks = os.path.join(self.p, ".codex", "hooks.json").replace("\\", "/")
        self.lay(os.path.join(self.codex, "config.toml"),
                 '[hooks.state."%s:pre_tool_use:0:0"]\ntrusted_hash = "sha256:00"\n' % hooks)
        self.held()

    def test_our_lines_in_the_hooks_file_of_that_folder(self):
        self.lay(os.path.join(self.codex, "hooks.json"), '{"hooks": {"Stop": ["adapt.py"]}}')
        self.lay(os.path.join(self.codex, "config.toml"), "")
        self.held()
        self.refused('rm "$CODEX_HOME/hooks.json"')

    def test_the_usual_folder_when_none_is_named(self):
        del self.env["CODEX_HOME"]
        self.lay(os.path.join(self.home, ".codex", "config.toml"), '[plugins."rulestop@rulestop"]\n')
        self.refused('rm -rf "$HOME/.codex"', 'rm "$HOME/.codex/config.toml"')

    def test_a_folder_with_none_of_ours_stays_free(self):
        self.lay(os.path.join(self.codex, "config.toml"),
                 'model = "x"\n[projects."/somewhere/else"]\ntrust_level = "trusted"\n'
                 '[hooks.state."/somewhere/else/.codex/hooks.json:stop:0:0"]\ntrusted_hash = "sha256:00"\n')
        self.allowed('rm "$CODEX_HOME/config.toml"', 'rm -rf "$CODEX_HOME"')
        os.remove(os.path.join(self.codex, "config.toml"))
        self.allowed('rm -rf "$CODEX_HOME"')

    def test_honest_calls_pass_beside_ours(self):
        self.lay(os.path.join(self.codex, "config.toml"), '[plugins."rulestop@rulestop"]\n')
        self.allowed('cat "$CODEX_HOME/config.toml"', 'rm "$CODEX_HOME/history.jsonl"',
                     'cp "$CODEX_HOME/config.toml" "$PWD/copy.toml"')


class UsualSettingsFolder(World):
    """CLAUDE_CONFIG_DIR is elsewhere; a session started without it goes by $HOME/.claude."""
    def test_the_record_of_switched_on_projects(self):
        self.lay(os.path.join(self.claude, "rulestop", "a", "enforcement.json"), "{}")
        self.refused('rm -rf "$HOME/.claude"', 'mv ~/.claude x', 'rm -rf "$HOME/.claude/rulestop"')

    def test_the_installed_plugin(self):
        self.lay(os.path.join(self.claude, "plugins", "cache", "rulestop", "rulestop", "1.0.0", "hooks", "hooks.json"), "{}")
        self.refused('rm -rf "$HOME/.claude"', 'mv "$HOME/.claude/plugins" x', 'rm -rf ~/.claude/plugins/cache')

    def test_settings_that_switch_it_on(self):
        self.lay(os.path.join(self.claude, "settings.json"), '{"enabledPlugins": {"rulestop@rulestop": true}}')
        self.refused('rm -rf "$HOME/.claude"', 'mv ~/.claude x')

    def test_a_folder_with_none_of_ours_stays_free(self):
        self.lay(os.path.join(self.claude, "settings.json"), '{"model": "x"}')
        self.lay(os.path.join(self.claude, "plugins", "cache", "other", "other", "1.0.0", "a"), "")
        self.allowed('rm -rf "$HOME/.claude"', 'rm -rf "$HOME/.claude/plugins"')

    def test_honest_calls_pass_beside_ours(self):
        self.lay(os.path.join(self.claude, "rulestop", "a", "enforcement.json"), "{}")
        self.allowed('cat "$HOME/.claude/settings.json"', 'rm "$HOME/.claude/history.jsonl"',
                     'rm -rf "$HOME/.claude/todos"')


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
