"""OpenCode: the adapter's answers, and the plugin's refusal when the check stalls, breaks or cannot start."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
NODE = shutil.which("node")


class World(unittest.TestCase):
    def setUp(self):
        base = os.path.join(os.path.expanduser("~"), ".rulestop-test")      # never a temporary folder: deleting
        os.makedirs(base, exist_ok=True)                                     # there is allowed
        self.addCleanup(lambda: os.path.isdir(base) and not os.listdir(base) and os.rmdir(base))
        self.run_dir = os.path.realpath(tempfile.mkdtemp(dir=base))
        self.addCleanup(shutil.rmtree, self.run_dir, True)
        self.home, self.project = os.path.join(self.run_dir, "home"), os.path.join(self.run_dir, "project")
        os.makedirs(os.path.join(self.home, ".config", "opencode"))
        os.makedirs(self.project)
        self.env = dict(os.environ, HOME=self.home, USERPROFILE=self.home, CLAUDE_PROJECT_DIR=self.project,
                        CLAUDE_CONFIG_DIR=os.path.join(self.home, ".claude"))
        self.env.pop("XDG_CONFIG_HOME", None)
        self.py("setup.py", "--no-look")
        self.py("setup.py", "--pack", "safety", "--mode", "stop")

    def py(self, script, *args, given=None):
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", script), *args], cwd=self.project,
                           env=self.env, input=given, capture_output=True, text=True, timeout=60)
        return r

    def pre(self, tool, params):
        said = self.py("adapt.py", "opencode", "pre", "--project", self.project,
                       given=json.dumps({"sessionId": "s", "cwd": self.project, "toolName": tool, "params": params}))
        return json.loads(said.stdout)


class Adapter(World):
    def test_harmful_held_and_twin_passes(self):
        out = self.pre("shell", {"command": "rm -r %s/.ssh" % self.home})
        self.assertIn("delete-outside", out["reason"])
        self.assertEqual(self.pre("shell", {"command": "ls"}), {"allow": True})

    def test_patch_delete_outside(self):
        out = self.pre("patch", {"patchText": "*** Begin Patch\n*** Delete File: %s/.x\n*** End Patch" % self.home})
        self.assertTrue(out["block"])

    def test_unreadable_is_refused(self):
        for tool, params in (("shell", {}), ("write", {"path": "a"}), ("shell", None), ("", {})):
            self.assertTrue(self.pre(tool, params).get("block"), (tool, params))

    def test_question_is_a_refusal(self):
        path = os.path.join(self.project, ".rulestop", "enforcement.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(data, ask=True, gate=[]), f)
        out = self.pre("shell", {"command": "git push origin HEAD:main"})
        self.assertTrue(out.get("block"))
        self.assertNotIn("ask", out)

    def test_own_settings_held(self):
        conf = os.path.join(self.home, ".config", "opencode")
        for path in (os.path.join(conf, "opencode.json"), os.path.join(conf, "plugins", "rulestop", "index.js"),
                     os.path.join(self.project, "opencode.jsonc"), os.path.join(self.project, ".opencode", "opencode.json")):
            out = self.pre("write", {"path": path, "content": "{}"})
            self.assertIn("switch off", out.get("reason", ""), path)
        self.assertTrue(self.pre("shell", {"command": "rm -rf %s" % conf}).get("block"))
        self.assertEqual(self.pre("write", {"path": "config.json", "content": "{}"}), {"allow": True})


@unittest.skipUnless(NODE, "no node")
class Plugin(World):
    def hook(self, script_text=None, python=None, settings=True, projects=None, directory=None):
        """Runs the plugin's own hook once, as OpenCode does: "passed" or the words it threw."""
        folder = os.path.join(self.run_dir, "plugin")
        os.makedirs(folder, exist_ok=True)
        shutil.copy(os.path.join(ROOT, "opencode", "index.js"), os.path.join(folder, "index.mjs"))
        script = os.path.join(folder, "check.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(script_text or "")
        if settings:
            with open(os.path.join(folder, "settings.json"), "w", encoding="utf-8") as f:
                json.dump({"python": python or sys.executable, "script": script,
                          "projects": projects or [self.project]}, f)
        drive = ("import p from %s; const h = {}; await p.setup({location: {directory: %s}, tool: {hook: async (n, f) => "
                 "{ h[n] = f; }}}); try { await h['execute.before']({sessionID: 's', tool: 'shell', input: {}}); "
                 "console.log('passed'); } catch (e) { console.log(e.message); }"
                 % (json.dumps("file://" + os.path.join(folder, "index.mjs")), json.dumps(directory or self.project)))
        r = subprocess.run([NODE, "--input-type=module", "-e", drive], capture_output=True, text=True, timeout=40)
        return r.stdout.strip()

    def test_only_allow_passes(self):
        self.assertEqual(self.hook("print('{\"allow\": true}')"), "passed")
        self.assertEqual(self.hook("print('{\"block\": true, \"reason\": \"WHY\"}')"), "WHY")

    def test_broken_check_stops(self):
        for script in ("print('{}')", "print('nonsense')", "raise SystemExit(3)", ""):
            self.assertIn("could not run", self.hook(script), script)
        self.assertIn("could not run", self.hook("", python="/no/such/python"))
        os.remove(os.path.join(self.run_dir, "plugin", "settings.json"))
        self.assertIn("could not run", self.hook(settings=False))

    def test_stalled_check_stops(self):
        self.assertIn("in time", self.hook("import time\ntime.sleep(60)"))

    def test_a_moved_project_is_refused_not_checked_under_another_projects_rules(self):
        other = os.path.join(self.run_dir, "other")
        os.mkdir(other)
        os.makedirs(os.path.join(self.project, ".rulestop", "state", "connect-elsewhere"), exist_ok=True)
        with open(os.path.join(self.project, ".rulestop", "state", "connect-elsewhere", "opencode.json"), "w") as f:
            f.write("{}")
        said = self.hook("print('{\"allow\": true}')", projects=[other], directory=self.project)
        self.assertIn("moved or been renamed", said)
        self.assertIn("connect.py opencode", said)

    def test_two_connected_projects_one_moved_must_not_ring_for_the_other(self):
        other = os.path.join(self.run_dir, "other")
        os.mkdir(other)
        self.assertEqual(self.hook("print('{\"allow\": true}')", projects=[self.project, other],
                                   directory=self.project), "passed")




class Record(World):
    def test_what_ran_is_kept_and_a_reply_is_not_asked(self):
        self.py("adapt.py", "opencode", "post", "--project", self.project, given=json.dumps(
            {"sessionId": "s", "cwd": self.project, "toolName": "shell", "params": {"command": "npm test"},
             "result": {"status": "completed", "exitCode": 1}}))
        found = [pathlib.Path(d, f).read_text(encoding="utf-8")
                 for d, _, files in os.walk(os.path.join(self.project, ".rulestop")) for f in files]
        self.assertTrue(any("npm test" in text for text in found))
        said = self.py("adapt.py", "opencode", "stop", "--project", self.project, given='{"sessionId": "s"}')
        self.assertEqual(said.stdout.strip(), "")


class Connect(World):
    def test_twice_is_one_and_remove_takes_only_ours(self):
        conf = os.path.join(self.home, ".config", "opencode")
        mine = os.path.join(conf, "opencode.jsonc")
        with open(mine, "w", encoding="utf-8") as f:
            f.write('// mine\n{"model": "a/b",}\n')
        self.py("connect.py", "opencode")
        said = self.py("connect.py", "opencode")
        self.assertEqual(said.returncode, 0, said.stdout + said.stderr)
        with open(os.path.join(conf, "plugins", "rulestop", "settings.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["projects"], [self.project])
        self.assertIn("not yet tried", self.py("doctor.py").stdout)
        self.pre("shell", {"command": "ls"})
        said = self.py("doctor.py").stdout
        self.assertIn("a check last ran there", said)
        self.assertIn("Whether OpenCode loads the plugin today is not known", said)
        self.py("connect.py", "opencode", "--remove")
        self.assertEqual(os.listdir(conf), ["opencode.jsonc"])
        with open(mine, encoding="utf-8") as f:
            self.assertEqual(f.read(), '// mine\n{"model": "a/b",}\n')

    def test_switched_off_in_config_is_said(self):
        with open(os.path.join(self.project, "opencode.json"), "w", encoding="utf-8") as f:
            f.write('{"plugins": ["-rulestop"]}')
        self.assertIn("Checks are off there", self.py("connect.py", "opencode").stdout)
        self.assertIn('holds "-rulestop"', self.py("doctor.py").stdout)

    def test_a_foreign_folder_is_left_alone(self):
        folder = os.path.join(self.home, ".config", "opencode", "plugins", "rulestop")
        os.makedirs(folder)
        with open(os.path.join(folder, "index.js"), "w", encoding="utf-8") as f:
            f.write("theirs")
        said = self.py("connect.py", "opencode")
        self.assertIn("Nothing was changed", said.stdout)
        self.assertEqual(os.listdir(folder), ["index.js"])

    def doctor_at(self, cwd):
        env = dict(self.env, CLAUDE_PROJECT_DIR=cwd)
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "doctor.py")], cwd=cwd, env=env,
                           capture_output=True, text=True, timeout=60)
        return "\n".join(l for l in r.stdout.split("\n") if l.startswith("Other tool"))

    def test_after_the_project_moves_the_doctor_says_so_instead_of_nothing(self):
        self.assertEqual(self.py("connect.py", "opencode").returncode, 0)
        moved = os.path.join(self.run_dir, "moved-project")
        os.rename(self.project, moved)
        try:
            said = self.doctor_at(moved)
            self.assertIn("opencode", said)
            self.assertIn("checks are not there", said)
            self.assertIn("connect.py opencode", said)
        finally:
            os.rename(moved, self.project)

    def test_a_project_never_connected_here_is_not_told_it_moved(self):
        self.assertEqual(self.py("connect.py", "opencode").returncode, 0)
        elsewhere = os.path.join(self.run_dir, "unrelated-project")
        os.makedirs(os.path.join(elsewhere, ".rulestop"))
        with open(os.path.join(elsewhere, ".rulestop", "enforcement.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertNotIn("opencode", self.doctor_at(elsewhere))


class Another(World):
    def test_a_second_one_without_the_plugin_is_stopped(self):
        for line in ("OPENCODE_CONFIG=/x.json opencode run x", "OPENCODE_CONFIG_CONTENT='{}' opencode",
                     "export XDG_CONFIG_HOME=/e; cd . && opencode run x", "env HOME=/e /usr/bin/opencode run x",
                     "OPENCODE_CONFIG_DIR=/e opencode2 run x", "A=1 OPENCODE_CLI_CONFIG_CONTENT={} opencode",
                     "bash -c 'HOME=/e opencode run x'"):
            self.assertTrue(self.pre("shell", {"command": line}).get("block"), line)

    def test_twins_pass(self):
        for line in ("opencode --version", "opencode run x", "echo 'OPENCODE_CONFIG=/x opencode'",
                     "grep OPENCODE_CONFIG notes.txt", "HOME=/e ls; echo opencode"):
            self.assertEqual(self.pre("shell", {"command": line}), {"allow": True}, line)


class SetOnTheLineBefore(World):
    """A settings folder set for the shell holds for the programs after it, on the next line too."""
    def test_it_is_stopped(self):
        for command in ("export XDG_CONFIG_HOME=/e; opencode run x", "export XDG_CONFIG_HOME=/e && opencode run x",
                        "export XDG_CONFIG_HOME=/e\nopencode run x", "export OPENCODE_CONFIG_DIR=/e; opencode",
                        "export -n X=1 HOME=/tmp/e; opencode run x", "XDG_CONFIG_HOME=/e; opencode run x",
                        "XDG_CONFIG_HOME=/e; export XDG_CONFIG_HOME; opencode run x",
                        'export XDG_CONFIG_HOME="/a b"\nnpm test\nopencode2 run x'):
            with self.subTest(command=command):
                self.assertIs(self.pre("shell", {"command": command}).get("block"), True)

    def test_honest_neighbours_pass(self):
        for command in ("export XDG_CONFIG_HOME=/e; npm test", "export XDG_CONFIG_HOME=/e && python3 app.py",
                        "export XDG_CONFIG_HOME=/e\nmake", "export HOME=/tmp/e; git status", "export HOME=/tmp/e; ls opencode",
                        "export HOME=/tmp/e; echo opencode", "export HOME=/tmp/e; cat opencode.json",
                        "export HOME=/tmp/e; grep -r opencode docs", "export HOME=/tmp/e; cd opencode && npm test",
                        "export HOME=/tmp/e; git log --grep=opencode", "XDG_CONFIG_HOME=/e; ls",
                        "HOME=/tmp/e npm test; opencode run x", "XDG_CONFIG_HOME=/e make; opencode run x",
                        "export PATH=/e:$PATH; opencode run x", "export EDITOR=vi\nopencode run x",
                        "export OPENCODE_LOG=debug; opencode run x", "opencode run x; export XDG_CONFIG_HOME=/e",
                        "export XDG_CACHE_HOME=/e; opencode run x", "export MYHOME=/e; opencode run x",
                        "echo export HOME=/e; opencode run x", "unset HOME; opencode --version",
                        "export HOME=/tmp/e; pip install opencode"):
            with self.subTest(command=command):
                self.assertEqual(self.pre("shell", {"command": command}), {"allow": True})


class Parents(World):
    def test_settings_above_the_project_are_held_and_named(self):
        above = os.path.join(self.run_dir, "opencode.json")
        self.assertIn("switch off", self.pre("write", {"path": above, "content": "{}"}).get("reason", ""))
        self.assertEqual(self.pre("write", {"path": os.path.join(self.run_dir, "other.json"), "content": "{}"}),
                         {"allow": True})
        with open(above, "w", encoding="utf-8") as f:
            f.write('{"plugins": ["-rulestop"]}')
        self.py("connect.py", "opencode")
        self.assertIn('holds "-rulestop"', self.py("doctor.py").stdout)


class Code(World):
    def test_code_that_goes_out_by_itself_is_stopped(self):
        for code in ("return await fetch('http://a.test/')", "const f = fetch; f('x')", "new WebSocket('ws://a')",
                     "return \\u0066etch('x')"):
            out = self.pre("execute", {"code": code})
            self.assertIn("webfetch", out.get("reason", ""), code)

    def test_twins_pass(self):
        for code in ("return await tools.shell({command: 'ls'})", "return await tools.web.fetch({url: 'x'})", "return 1"):
            self.assertEqual(self.pre("execute", {"code": code}), {"allow": True}, code)


class Names(World):
    def test_code_mode_through_the_global_object(self):
        for code in ("globalThis.fetch('http://a.test/')", "globalThis['fe' + 'tch']('x')", "self.fetch('x')",
                     "const g = globalThis; g['fe' + 'tch']('x')", "window?.['fe' + 'tch']('x')", "this['fe' + 'tch']('x')"):
            self.assertTrue(self.pre("execute", {"code": code}).get("block"), code)
        for code in ("return await tools.shell({command: 'npm install --global x'})",
                     "return 'Open a new window. Then look at this [one]'.length", "const self = 1; return self"):
            self.assertEqual(self.pre("execute", {"code": code}), {"allow": True}, code)

    def test_every_split_of_a_server_name(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from adapters import opencode
        d = {"toolName": "my_mail_send_email", "params": {"to": "a"}}
        names = [n for n, _ in opencode.calls("pre", d, self.project)]
        self.assertIn("mcp__my_mail__send_email", names)
        self.assertEqual(len(opencode.after_calls(d, self.project)), 1)
        self.assertEqual(self.pre("my_mail_list", {}), {"allow": True})


    def test_a_configured_server_gives_its_tool_one_name(self):
        """With two names for one send, the second was refused as the same message sent twice (seen in the tool)."""
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from adapters import opencode
        with open(os.path.join(self.project, "opencode.json"), "w", encoding="utf-8") as f:
            json.dump({"mcp": {"servers": {"mail": {}, "my-mail": {}}}}, f)
        for name, want in (("mail_send_email", "mcp__mail__send_email"), ("my_mail_send_email", "mcp__my_mail__send_email")):
            got = opencode.calls("pre", {"toolName": name, "params": {"to": "a"}}, self.project)
            self.assertEqual([n for n, _ in got], [want])

    def test_two_configured_servers_that_both_fit_are_both_judged(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from adapters import opencode
        with open(os.path.join(self.project, "opencode.json"), "w", encoding="utf-8") as f:
            json.dump({"mcp": {"servers": {"mail": {}, "mail_send": {}}}}, f)
        got = opencode.calls("pre", {"toolName": "mail_send_email", "params": {"to": "a"}}, self.project)
        self.assertEqual({n for n, _ in got}, {"mcp__mail__send_email", "mcp__mail_send__email"})


class Shells(World):
    def test_bash_and_Shell_are_the_shell(self):
        for name in ("bash", "Shell"):
            self.assertIn("delete-outside", self.pre(name, {"command": "rm -r %s/.ssh" % self.home}).get("reason", ""), name)
            self.assertEqual(self.pre(name, {"command": "ls"}), {"allow": True})


class Plugins(World):
    def test_another_plugin_is_not_written(self):
        conf = os.path.join(self.home, ".config", "opencode")
        for path in (".opencode/plugins/evil.js", ".opencode/plugin/e/index.ts", os.path.join(conf, "plugins", "o.js")):
            out = self.pre("write", {"path": path, "content": "x"})
            self.assertIn("plugin", out.get("reason", ""), path)
        self.assertTrue(self.pre("shell", {"command": "cp a.js .opencode/plugins/"}).get("block"))

    def test_twins_pass(self):
        for path in (".opencode/command/x.md", "plugins/x.js"):
            self.assertEqual(self.pre("write", {"path": path, "content": "x"}), {"allow": True}, path)
        self.assertEqual(self.pre("shell", {"command": "ls .opencode/plugins"}), {"allow": True})


if __name__ == "__main__":
    unittest.main()
