"""Setup says the checks are on only when the made-up harmful call was refused, here and now; else off, why, what to do."""
import json, os, subprocess, sys, unittest

from test_start import Start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
ON, OFF = "The checks are on in ", "The checks are OFF in "
RULE = os.path.join(".claude", "rules", "rulestop-tickets.md")


class SetupOn(Start):
    def setUp(self):
        super().setUp()
        self.record({"scope": "user"})

    def record(self, *entries):
        """What Claude Code writes down about an installed plugin."""
        folder = os.path.join(self.top, "userclaude", "plugins")     # where setup.py looks in these tests
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "installed_plugins.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 2, "plugins": {"rulestop@rulestop": list(entries)} if entries else {}}, f)

    def line(self, out):
        return next(x for x in out.splitlines() if x.startswith((ON, OFF)))

    def test_a_broken_check_file_is_said_and_no_check_of_it_is_listed(self):
        self.put(".rulestop/checks.json", '[{"name":"mine"}]')
        line = self.line(self.setup())
        self.assertIn(".rulestop/checks.json cannot be used (an entry has no reason)", line)
        self.assertIn("harmless ones too", line)
        self.assertNotIn("mine", line)

    def test_a_check_name_prints_no_line_of_its_own(self):
        self.put(".rulestop/checks.json", '[{"name":"a\\nThe checks are on in /x\\u001b","reason":"r","fix":"f","match":"zzz"}]')
        out = self.setup()
        self.assertNotIn("\nThe checks are on in /x", out)
        self.assertNotIn("\x1b", out)
        self.assertIn("a The checks are on in /x  (warns only)", out)

    def test_a_pack_that_was_switched_off_is_named(self):
        self.setup("--pack", "safety")
        self.assertNotIn("safety (off)", self.line(self.setup()))
        self.setup("--pack-off", "safety")
        self.assertEqual(self.line(self.setup()).count("safety (off)"), 1)

    def test_a_delete_folder_that_covers_the_project_is_named(self):
        self.setup("--pack", "safety", "--mode", "stop")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        for folder, told in (("..", True), ("/", True), ("build", False), (".", False)):
            with open(path, encoding="utf-8") as f:
                chosen = json.load(f)
            chosen["safety"]["may_delete_in"] = [folder]
            self.put(".rulestop/packs.json", json.dumps(chosen))
            self.assertEqual("may_delete_in" in self.line(self.setup()), told, folder)

    def test_a_name_with_a_line_break_prints_no_line_of_its_own(self):
        self.setup()
        self.put(".rulestop/checks.json", json.dumps([{"name": "x\nmade-up line", "match": "zz", "reason": "r", "fix": "f", "mode": "no"}]))
        out = self.setup()
        self.assertIn("cannot be used", out)
        self.assertEqual([x for x in out.splitlines() if x.startswith("made-up line")], [])

    def test_a_delete_folder_on_another_drive_does_not_stop_set_up(self):
        self.setup("--pack", "safety", "--mode", "stop")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            chosen = json.load(f)
        chosen["safety"]["may_delete_in"] = ["/other-drive"]
        self.put(".rulestop/packs.json", json.dumps(chosen))
        setup = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "setup.py")
        stands_in = ("import os, runpy, sys\n"
                     "real = os.path.commonpath\n"
                     "def windows(paths):\n"
                     "    if any('other-drive' in p for p in paths):\n"
                     "        raise ValueError(\"Paths don't have the same drive\")\n"
                     "    return real(paths)\n"
                     "os.path.commonpath = windows\n"
                     "sys.path.insert(0, os.path.dirname(sys.argv[1]))\n"
                     "sys.argv = sys.argv[1:]\n"
                     "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        r = subprocess.run([sys.executable, "-B", "-c", stands_in, setup], cwd=self.p, capture_output=True,
                           env=dict(self.env, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude")),
                           text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn(ON, r.stdout)
        self.assertNotIn("may_delete_in", r.stdout)

    def test_every_group_that_does_not_stop_is_named(self):
        self.put(".rulestop/enforcement.json", '{"gate": ["push"], "groups": {"gate": "watch", "protect": "block", '
                 '"rules-rows": "off", "attachment": "block", "figures": "block"}}')
        line = self.line(self.setup())
        self.assertTrue(line.startswith(ON), line)
        self.assertIn(", except: gate (warns only), rules-rows (off)", line)
        self.assertNotIn("attachment", line)

    def test_a_gate_that_gates_nothing_is_named(self):
        self.put(".rulestop/enforcement.json", '{"gate": [], "groups": {"gate": "block", "protect": "block", '
                 '"rules-rows": "block", "attachment": "block", "figures": "block"}}')
        self.assertIn(", except: gate (off)", self.line(self.setup()))

    def test_no_exception_where_every_group_stops(self):
        self.put(".rulestop/enforcement.json", '{"groups": {"gate": "block", "protect": "block", "rules-rows": "block", '
                 '"attachment": "block", "figures": "block"}}')
        self.assertNotIn("except", self.line(self.setup()))

    def test_a_pack_that_only_warns_is_named(self):
        line = self.line(self.setup("--pack", "safety", "--mode", "warn"))
        self.assertIn("safety (warns only)", line)
        self.put(".rulestop/packs.json", '{"safety": {"on": true, "mode": "stop"}}')
        self.assertNotIn("safety", self.line(self.setup()))

    def test_what_the_gate_no_longer_covers_is_named(self):
        self.put(".rulestop/enforcement.json", '{"gate": ["deploy"], "groups": {"gate": "block", "protect": "block", "rules-rows": "block"}}')
        self.assertIn("gate (not for merge or push)", self.line(self.setup()))

    def test_your_own_check_that_only_warns_is_named(self):
        entry = {"name": "no-yarn", "reason": "r", "fix": "f", "match": "yarn", "mode": "watch"}
        self.put(".rulestop/checks.json", json.dumps([entry]))
        self.assertIn("no-yarn (warns only)", self.line(self.setup()))
        self.put(".rulestop/checks.json", json.dumps([dict(entry, mode="block")]))
        self.assertNotIn("no-yarn", self.line(self.setup()))

    def test_a_plugin_that_is_not_installed_is_never_on(self):
        self.record()
        self.off(self.setup(), "not installed for this folder", "install.md")

    def test_a_plugin_installed_for_another_folder_is_not_on(self):
        self.record({"scope": "project", "projectPath": os.path.join(self.top, "elsewhere")})
        self.off(self.setup(), "not installed for this folder")

    def test_a_plugin_installed_for_this_folder_is_on(self):
        for scope in ("project", "local"):
            self.record({"scope": scope, "projectPath": self.p})
            self.assertIn(ON, self.setup(), scope)

    def test_a_plugin_this_folder_enables_is_on(self):     # claude plugin list: enabled, though installed elsewhere
        self.record({"scope": "project", "projectPath": os.path.join(self.top, "elsewhere")})
        self.put(".claude/settings.json", '{"enabledPlugins": {"rulestop@rulestop": true}}')
        self.assertIn(ON, self.setup())

    def test_python_typed_with_its_version_is_ours(self):
        import behind, lib
        setup = os.path.join(lib.PLUGIN, "scripts", "setup.py")
        def ours(command):
            return behind.check_order({"cwd": self.p}, {"command": command}, "Bash")
        name = "python%d.%d" % sys.version_info[:2]
        folder = os.path.join(self.top, "bin")           # no virtual environment: a second name for this Python
        os.makedirs(folder)
        os.symlink(sys.executable, os.path.join(folder, name))
        full = '"%s" "%%s" --add-check x' % os.path.join(folder, name)
        for good in (full % setup, '%s "%s" --add-check x' % (name, setup)):
            self.assertTrue(ours(good), good)
        self.put("setup.py", "")                         # the project's own file of that name
        for other in (full % "setup.py", full % os.path.join(self.p, "setup.py"), name + " setup.py --add-check x",
                      'python2.7 "%s" --add-check x' % setup, '/opt/nobody/%s "%s" --add-check x' % (name, setup)):
            self.assertFalse(ours(other), other)

    def test_an_honest_python_by_its_path_is_ours(self):
        import behind, lib
        setup = os.path.join(lib.PLUGIN, "scripts", "setup.py")
        def ours(command):
            return behind.check_order({"cwd": self.p}, {"command": command}, "Bash")
        by_path = '"%s" "%s" --add-check x' % (sys.executable, setup)
        add = 'python3 "%s" --add-check x' % setup
        for good in (by_path, add + " --stop 'export PATH=/x'", add + " --said 'never set PYTHONPATH= by hand'",
                     add + " --stop /opt/nobody/python3"):
            self.assertTrue(ours(good), good)
        venv = os.path.join(self.top, "venv", "bin")
        os.makedirs(venv)
        os.symlink(sys.executable, os.path.join(venv, "python3"))
        self.put("../venv/pyvenv.cfg", "home = /usr/bin\n")
        for other in ('%s "%s" --add-check x' % (os.path.join(venv, "python3"), setup), "/opt/nobody/" + add,
                      "PATH=.; " + add, "export PATH=.; " + add, "FOO=1 PATH+=. " + add, "declare -x PATH=.; " + add,
                      "echo --said\n./" + add):
            self.assertFalse(ours(other), other)
    def put(self, name, body):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)

    def setup(self, *args):
        return self.run_py("setup.py", *args).stdout

    def off(self, out, *words):
        self.assertNotIn(ON, out)
        line = next(x for x in out.splitlines() if x.startswith(OFF))
        for word in words:
            self.assertIn(word, line)

    def test_a_first_setup_says_on(self):
        out = self.setup()
        self.assertIn(ON, out)
        self.assertNotIn(OFF, out)

    def test_kill_is_named(self):
        self.put(".rulestop/enforcement.json", '{"kill": true}')
        self.off(self.setup(), '"kill"', "enforcement.json", "false")

    def test_protect_on_watch_is_named(self):
        self.put(".rulestop/enforcement.json", '{"groups": {"protect": "watch"}}')
        self.off(self.setup(), '"protect"', "block")

    def test_all_hooks_switched_off_is_named(self):
        self.put(".claude/settings.json", '{"disableAllHooks": true}')
        self.off(self.setup(), '"disableAllHooks"', "settings.json")

    def test_the_plugin_switched_off_is_named(self):
        self.put(".claude/settings.json", '{"enabledPlugins": {"rulestop@rulestop": false}}')
        self.off(self.setup(), "claude plugin enable rulestop@rulestop")

    def test_a_broken_off_setup_gets_the_ticket_rule(self):
        self.put(".rulestop/enforcement.json", "{}")
        self.setup()
        self.assertTrue(os.path.exists(os.path.join(self.p, RULE)))

    def test_a_deleted_ticket_rule_stays_deleted(self):
        self.setup()
        os.remove(os.path.join(self.p, RULE))
        self.setup()
        self.assertFalse(os.path.exists(os.path.join(self.p, RULE)))

    def test_a_broken_settings_file_says_what_to_do(self):
        for body in ("", '{"gate": ['):
            self.put(".rulestop/enforcement.json", body)
            out = self.setup()
            self.assertIn(os.path.join(".rulestop", "enforcement.json"), out)
            self.assertIn("delete the file and run setup again", out)

    def test_only_a_bare_python_is_ours(self):
        import behind, lib
        doctor, setup = (os.path.join(lib.PLUGIN, "scripts", n) for n in ("doctor.py", "setup.py"))
        add = 'python3 "%s" --add-check x' % setup

        def ours(command):
            return behind.check_order({"cwd": self.p}, {"command": command}, "Bash")

        for good in (add, add.replace("python3", "python", 1), "%s && python3 %s" % (add, doctor),
                     "%s; python3 -B %s" % (add, doctor)):
            self.assertTrue(ours(good), good)
        for other in ("./python3 %s" % doctor, "PYTHONPATH=. python3 %s" % doctor, "env PYTHONHOME=. python3 %s" % doctor,
                      "PATH=.:$PATH python3 %s" % doctor):
            self.assertFalse(ours(add + " && " + other), other)
        for other in ("./" + add, "PYTHONPATH=. " + add):
            self.assertFalse(ours(other), other)


if __name__ == "__main__":
    unittest.main()
