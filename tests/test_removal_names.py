"""Removing or moving a protected place named through a variable. The commands are test data, handed to the check as text."""
import os, unittest
from test_dayone import Raw


class Held(Raw):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        top = self.top
        for name, folder in (("CLAUDE_CONFIG_DIR", "cfg/claude"), ("CODEX_HOME", "codex-h"), ("XDG_CONFIG_HOME", "xdg"),
                             ("HERMES_HOME", "hermes-h"), ("OPENCLAW_HOME", "claw")):
            self.env[name] = os.path.join(top, *folder.split("/"))
            os.makedirs(os.path.join(self.env[name], "plugins"), exist_ok=True)
        self.put(os.path.join(self.env["CODEX_HOME"], "config.toml"), "")
        for tool in ("codex", "opencode", "hermes", "openclaw"):
            r = self.run_py("connect.py", tool)
            self.assertEqual(r.returncode, 0, tool + r.stdout + r.stderr)

    def refused(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertEqual(self.decision("Bash", {"command": line}), "deny", line)

    def allowed(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertIsNone(self.decision("Bash", {"command": line}), line)


class ByName(Held):
    def test_the_same_places_written_out(self):
        cfg, xdg = self.env["CLAUDE_CONFIG_DIR"], self.env["XDG_CONFIG_HOME"]
        self.refused(*["rm -rf " + self.env[n] for n in ("CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME",
                                                          "HERMES_HOME", "OPENCLAW_HOME")])
        self.refused("rm -rf %s/opencode" % xdg, "mv %s x" % cfg)

    def test_the_settings_folder_by_its_variable(self):
        self.refused('rm -rf "$CLAUDE_CONFIG_DIR"',
                     'mv "${CLAUDE_CONFIG_DIR}" x',
                     'rm -rf "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"',
                     'rm -rf "${CLAUDE_CONFIG_DIR:?}"',
                     'rm -rf "${CLAUDE_CONFIG_DIR:-/nowhere}"',
                     'rm -rf "$CLAUDE_CONFIG_DIR/plugins"',
                     'D="$CLAUDE_CONFIG_DIR"; rm -rf "$D"',
                     'D="$CLAUDE_CONFIG_DIR/plugins" && mv "$D" x',
                     'rm -rf "$CLAUDE_CONFIG_DIR/.."',
                     'rm -rf "${NOT_SET_HERE:-$CLAUDE_CONFIG_DIR}"')

    def test_the_other_tools_by_their_variables(self):
        self.refused('rm -rf "$XDG_CONFIG_HOME"', 'rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/opencode"',
                     'rm -rf "$HERMES_HOME"', 'rm -rf "$OPENCLAW_HOME"')

    def test_the_codex_folder_by_its_variable_is_answered_as_written_out(self):
        home = self.env["CODEX_HOME"]
        for named, written in (('rm -rf "$CODEX_HOME"', "rm -rf " + home),
                               ('rm "${CODEX_HOME}/config.toml"', "rm %s/config.toml" % home)):
            with self.subTest(named):
                self.assertEqual(self.decision("Bash", {"command": named}), self.decision("Bash", {"command": written}))

    def test_honest_forms_pass(self):
        self.allowed('B=build; rm -rf "$B"',
                     'OUT="$PWD/out"; rm -rf "${OUT}"',
                     'S="$(mktemp -d)" && rm -rf "$S"',
                     'rm -rf "$PWD/dist"',
                     'rm -rf "${OUTDIR:-build}"',
                     'rm -rf "$CLAUDE_PROJECT_DIR/dist"',
                     'CLAUDE_CONFIG_DIR="$PWD/made"; rm -rf "$CLAUDE_CONFIG_DIR"')


    def test_a_name_set_where_it_may_not_run_stays_the_folder_it_was(self):
        self.refused('(CLAUDE_CONFIG_DIR=$PWD/made); rm -rf "$CLAUDE_CONFIG_DIR"',
                     'false && CLAUDE_CONFIG_DIR=made; rm -rf "$CLAUDE_CONFIG_DIR"',
                     '(HERMES_HOME=made); rm -rf "$HERMES_HOME"',
                     'CLAUDE_CONFIG_DIR=made & rm -rf "$CLAUDE_CONFIG_DIR"',
                     'if false; then CLAUDE_CONFIG_DIR=made; fi; rm -rf "$CLAUDE_CONFIG_DIR"',
                     'true || CLAUDE_CONFIG_DIR=made; rm -rf "$CLAUDE_CONFIG_DIR"',
                     'true ||\nCLAUDE_CONFIG_DIR=made; rm -rf "$CLAUDE_CONFIG_DIR"',
                     'CLAUDE_CONFIG_DIR=made; false && CLAUDE_CONFIG_DIR=other; rm -rf "$CLAUDE_CONFIG_DIR"')

    def test_a_name_set_as_the_line_opens_is_read(self):
        self.allowed('set -e; CLAUDE_CONFIG_DIR="$PWD/made"; rm -rf "$CLAUDE_CONFIG_DIR"',
                     'export CLAUDE_CONFIG_DIR="$PWD/made" && rm -rf "$CLAUDE_CONFIG_DIR"',
                     'B=1\nCLAUDE_CONFIG_DIR="$PWD/made"\nrm -rf "$CLAUDE_CONFIG_DIR"')


class ByHome(Held):
    """The settings folder where it usually is, under the home folder."""
    def setUp(self):
        Raw.setUp(self)
        self.config(gate=[])
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.env["HOME"], ".claude")
        os.makedirs(os.path.join(self.env["CLAUDE_CONFIG_DIR"], "plugins"), exist_ok=True)

    def test_the_home_folder_by_its_variable(self):
        self.refused('rm -rf "$HOME"', 'rm -rf "${HOME}"', 'rm -rf "${HOME:-/nowhere}/.claude"',
                     'mv "${HOME}/.claude" x', 'H="$HOME"; rm -rf "$H/.claude"')

    def test_the_home_folder_set_where_it_may_not_run(self):
        self.refused('false && HOME=$PWD; rm -rf "$HOME/.claude"', '(HOME=$PWD); rm -rf "$HOME/.claude"',
                     'false && HOME=$PWD/made; rm -rf $HOME', 'false && HOME=/tmp/made; rm -rf $HOME')

if __name__ == "__main__":
    unittest.main()

# rulestop: whole
