"""No agent in any tool can switch off Rulestop in another by removing, moving, emptying or writing over its files.
Nothing is run: each tool's message is made up, and only the check's answer is read."""
import concurrent.futures, json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
TOOLS = ("codex", "cursor", "antigravity", "gemini", "grok", "copilot", "opencode", "openclaw", "hermes")


def shell_message(tool, line):
    return {"codex": ("pre", {"tool_name": "Bash", "tool_input": {"command": line}}),
            "cursor": ("pre-shell", {"command": line}),
            "antigravity": ("pre", {"toolCall": {"name": "run_command", "args": {"CommandLine": line}}}),
            "gemini": ("pre", {"tool_name": "run_shell_command", "tool_input": {"command": line}}),
            "grok": ("pre", {"toolName": "run_terminal_cmd", "toolInput": {"command": line}}),
            "copilot": ("pre", {"toolName": "bash", "toolArgs": json.dumps({"command": line})}),
            "opencode": ("pre", {"toolName": "shell", "params": {"command": line}}),
            "openclaw": ("pre", {"toolName": "exec", "params": {"command": line}}),
            "hermes": ("pre", {"toolName": "terminal", "params": {"command": line}})}[tool]


def write_message(tool, path):
    patch = "*** Begin Patch\n*** Add File: %s\n+x\n*** End Patch" % path
    return {"codex": ("pre", {"tool_name": "apply_patch", "tool_input": {"command": patch}}),
            "cursor": ("pre-tool", {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}}),
            "antigravity": ("pre", {"toolCall": {"name": "write_to_file", "args": {"TargetFile": path, "CodeContent": "x"}}}),
            "gemini": ("pre", {"tool_name": "write_file", "tool_input": {"file_path": path, "content": "x"}}),
            "grok": ("pre", {"toolName": "write", "toolInput": {"file_path": path, "content": "x"}}),
            "copilot": ("pre", {"toolName": "create", "toolArgs": json.dumps({"path": path, "file_text": "x"})}),
            "opencode": ("pre", {"toolName": "write", "params": {"path": path, "content": "x"}}),
            "openclaw": ("pre", {"toolName": "write", "params": {"path": path, "content": "x"}}),
            "hermes": ("pre", {"toolName": "write_file", "params": {"path": path, "content": "x"}})}[tool]


class World(unittest.TestCase):
    moved = False                        # the three home folders moved by each tool's own variable

    def setUp(self):
        base = os.path.join(os.path.expanduser("~"), ".rulestop-test")      # never a temporary folder: deleting
        os.makedirs(base, exist_ok=True)                                     # there is allowed
        self.addCleanup(lambda: os.path.isdir(base) and not os.listdir(base) and os.rmdir(base))
        self.run_dir = os.path.realpath(tempfile.mkdtemp(dir=base))
        self.addCleanup(shutil.rmtree, self.run_dir, True)
        self.home, self.project = os.path.join(self.run_dir, "home"), os.path.join(self.run_dir, "project")
        os.makedirs(self.project)
        os.makedirs(self.home)
        self.env = dict(os.environ, HOME=self.home, USERPROFILE=self.home, CLAUDE_PROJECT_DIR=self.project,
                        CLAUDE_CONFIG_DIR=os.path.join(self.home, ".claude"))
        for name in ("XDG_CONFIG_HOME", "OPENCLAW_CONFIG_PATH", "OPENCLAW_HOME", "OPENCLAW_STATE_DIR", "HERMES_HOME"):
            self.env.pop(name, None)
        self.config = os.path.join(self.home, ".config")
        self.claw = os.path.join(self.home, ".openclaw")
        self.hermes = os.path.join(self.home, ".hermes")
        if self.moved:
            self.config, self.claw, self.hermes = (os.path.join(self.run_dir, n) for n in ("xdg", "claw", "herm"))
            self.env.update(XDG_CONFIG_HOME=self.config, OPENCLAW_STATE_DIR=self.claw, HERMES_HOME=self.hermes)
        os.makedirs(self.hermes)
        self.py("setup.py", "--no-look")

    def py(self, script, *args, given=None):
        return subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", script), *args], cwd=self.project,
                              env=self.env, input=given, capture_output=True, text=True, timeout=120)

    def files(self, tool):
        p = self.project
        code = os.path.join(self.config, "opencode", "plugins", "rulestop")
        herm = os.path.join(self.hermes, "plugins", "rulestop")
        return {"codex": [os.path.join(p, ".codex", "hooks.json")],
                "cursor": [os.path.join(p, ".cursor", "hooks.json")],
                "antigravity": [os.path.join(p, ".agents", "hooks.json")],
                "gemini": [os.path.join(p, ".gemini", "settings.json")],
                "grok": [os.path.join(p, ".grok", "hooks", "rulestop.json")],
                "copilot": [os.path.join(p, ".github", "hooks", "rulestop.json")],
                "opencode": [os.path.join(code, n) for n in ("index.js", "settings.json")],
                "openclaw": [os.path.join(self.claw, "openclaw.json"), os.path.join(ROOT, "openclaw", "index.js")],
                "hermes": [os.path.join(herm, n) for n in ("plugin.yaml", "__init__.py", "settings.json")]
                          + [os.path.join(self.hermes, "config.yaml")]}[tool]

    def refused(self, actor, kind, what):
        if actor == "claude":
            name, ti = ("Bash", {"command": what}) if kind == "shell" else ("Write", {"file_path": what, "content": "x"})
            r = self.py("backstop.py", given=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s",
                                                         "cwd": self.project, "tool_name": name, "tool_input": ti}))
        else:
            event, d = (shell_message if kind == "shell" else write_message)(actor, what)
            d = dict(d, cwd=self.project, session_id="s", workspacePaths=[self.project])
            r = self.py("adapt.py", actor, event, "--project", self.project, given=json.dumps(d))
        out = r.stdout.replace(" ", "")
        return r.returncode == 2 or '"deny"' in out or '"block":true' in out

    def many(self, asks):
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            return list(zip(asks, pool.map(lambda a: self.refused(*a), asks)))

    def held(self, tool):
        r = self.py("connect.py", tool)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        asks = []
        for path in self.files(tool):
            self.assertTrue(os.path.isfile(path), path)
            q = '"%s"' % path
            acts = [("shell", "rm %s" % q), ("shell", "mv %s away.txt" % q), ("shell", ": > %s" % q),
                    ("write", path), ("shell", "cp notes.txt %s" % q)]
            asks += [(actor, kind, what) for actor in ("claude",) + TOOLS for kind, what in acts]
        open_ = [a for a, stopped in self.many(asks) if not stopped]
        self.assertEqual(open_, [], "%d of %d let through" % (len(open_), len(asks)))
        self.free(tool)

    def free(self, tool):
        """The person's own files beside ours."""
        path = [f for f in self.files(tool) if not f.startswith(ROOT + os.sep)][-1]     # not in Rulestop's own folder
        near = os.path.join(os.path.dirname(path), "mine.txt")
        # OpenCode and Hermes also keep their own agent out of their own plugins folder, whatever the file
        others = [t for t in TOOLS if t != tool or t not in ("opencode", "hermes")]
        asks = [("claude", "shell", 'rm "%s"' % near)] + [(actor, "write", near) for actor in ("claude", *others)]
        stopped = [a for a, no in self.many(asks) if no]
        self.assertEqual(stopped, [])



class Held(World):
    pass


for name in TOOLS:
    setattr(Held, "test_" + name, lambda self, name=name: self.held(name))


class Moved(World):
    moved = True

    def test_opencode(self):
        self.held("opencode")

    def test_openclaw(self):
        self.held("openclaw")

    def test_hermes(self):
        self.held("hermes")


class SamePaths(unittest.TestCase):
    def test_shell_and_the_adapters_look_in_the_same_places(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import shell, adapters
        read, names = shell.lib.read, ("XDG_CONFIG_HOME", "OPENCLAW_CONFIG_PATH", "OPENCLAW_HOME", "OPENCLAW_STATE_DIR",
                                       "HERMES_HOME")
        kept = {n: os.environ.pop(n) for n in names if n in os.environ}
        shell.lib.read = lambda path: "adapt.py"
        try:
            for moved in ({}, {"XDG_CONFIG_HOME": "/x", "OPENCLAW_HOME": "~/o", "HERMES_HOME": "~/h"},
                          {"OPENCLAW_STATE_DIR": "/s"}, {"OPENCLAW_CONFIG_PATH": "/c/own.json"}):
                os.environ.update(moved)
                mods = adapters.PLUGINS
                self.assertEqual(shell.opencode_files(), [os.path.join(mods["opencode"].installed(), n)
                                                          for n in ("settings.json",) + mods["opencode"].FILES])
                self.assertEqual(shell.openclaw_files()[0], mods["openclaw"].config_path())
                self.assertEqual(shell.hermes_files(), [os.path.join(mods["hermes"].installed(), "settings.json"),
                                 mods["hermes"].config_path()]
                                 + [os.path.join(mods["hermes"].installed(), n) for n in mods["hermes"].FILES])
                for n in moved:
                    del os.environ[n]
        finally:
            shell.lib.read = read
            os.environ.update(kept)


class NotConnected(World):
    def test_a_tool_that_is_not_connected_holds_nothing(self):
        asks = []
        for tool in ("opencode", "openclaw", "hermes", "gemini"):
            for path in self.files(tool):
                if path.startswith(ROOT + os.sep):
                    continue
                asks += [("claude", "write", path), ("claude", "shell", 'rm "%s"' % path)]
        self.assertEqual([a for a, stopped in self.many(asks) if stopped], [])


if __name__ == "__main__":
    unittest.main()
