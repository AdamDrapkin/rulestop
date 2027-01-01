"""OpenClaw: a small plugin (openclaw/) asks scripts/adapt.py, which runs the same checks. The plugin is run here with
Node and a made-up OpenClaw around it; the real tool is run by tests/real/run.py openclaw. Commands are test data."""
import json, os, shutil, subprocess, sys, time, unittest

from test_claims import ROOT, S, Base
from test_adapters import Tools

sys.path.insert(0, S)
PLUGIN = os.path.join(ROOT, "openclaw")
NODE = shutil.which("node")

# stands where OpenClaw stands: gives the plugin its config, takes its hooks, and calls them in turn
HOST = r"""
import { pathToFileURL } from "node:url";
const [entry, config, events] = JSON.parse(await new Response(process.stdin).text());
const plugin = (await import(pathToFileURL(entry))).default;
const hooks = {};
plugin.register({ pluginConfig: config, config: {}, on: (name, run) => { hooks[name] = run; },
  runtime: { agent: { resolveAgentWorkspaceDir: () => config.projects[0] } } });
const out = [];
for (const [name, event, ctx] of events) {
  let ticks = 0;
  const beat = setInterval(() => { ticks += 1; }, 100);
  const started = Date.now();
  const said = await hooks[name](event, ctx ?? { agentId: "main", sessionId: "s1", workspaceDir: config.projects[0] });
  clearInterval(beat);
  out.push({ said: said ?? null, ticks, ms: Date.now() - started });
}
process.stdout.write(JSON.stringify(out));
process.exit(0);
"""


class Claw(Tools, Base):
    def setUp(self):
        super().setUp()
        # never the person's own OpenClaw: every test has a made-up state folder
        self.state = os.path.join(self.top, "claw-state")
        self.env["OPENCLAW_STATE_DIR"] = self.state
        self.env.pop("OPENCLAW_CONFIG_PATH", None)
        # nor the person's own program: a made-up openclaw first on PATH answers for it
        self.bin = os.path.join(self.top, "claw-bin")
        os.mkdir(self.bin)
        self.env["PATH"] = self.bin + os.pathsep + self.env["PATH"]
        self.openclaw_says("loaded", hooks=["before_tool_call"])
        for pack in ("safety", "honest-reports"):
            r = self.run_py("setup.py", "--pack", pack, "--mode", "stop")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def openclaw_says(self, status=None, error=None, hooks=(), text=None):
        """What the made-up openclaw prints for "plugins inspect rulestop --runtime --json" (2026.12.18's shape)."""
        if text is None:
            text = json.dumps({"plugin": {"id": "rulestop", "status": status, "error": error},
                               "typedHooks": [{"name": n} for n in hooks]}, indent=2)
        program = os.path.join(self.bin, "stand_in.py")
        self.given = os.path.join(self.top, "given.json")
        self.put(program, "import json, os\nenv = os.environ\nwith open(%r, 'w') as f:\n"
                 "    json.dump({'home': env.get('HOME'), 'state': env.get('OPENCLAW_STATE_DIR'), 'config': "
                 "open(env['OPENCLAW_CONFIG_PATH']).read()}, f)\n" % self.given)
        with open(program, "a", encoding="utf-8") as f:
            f.write("import sys\nif sys.argv[1:] != %r:\n    sys.exit(2)\nprint(%r)\n"
                    % (["plugins", "inspect", "rulestop", "--runtime", "--json"], text))
        if os.name == "nt":
            self.put(os.path.join(self.bin, "openclaw.cmd"), '@"%s" "%s" %%*\n' % (sys.executable, program))
        else:
            self.put(os.path.join(self.bin, "openclaw"), "#!/bin/sh\nexec '%s' -B '%s' \"$@\"\n" % (sys.executable, program))
            os.chmod(os.path.join(self.bin, "openclaw"), 0o755)

    def ask(self, tool, params):
        d = {"sessionId": "s1", "cwd": self.p, "toolName": tool, "params": params}
        r = self.adapt("openclaw", "pre", d)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def host(self, events, **config):
        config = dict({"python": sys.executable, "script": os.path.join(S, "adapt.py"), "projects": [self.p]}, **config)
        r = subprocess.run([NODE, "--input-type=module", "-e", HOST], env=self.env, capture_output=True, text=True,
                           timeout=60, input=json.dumps([os.path.join(PLUGIN, "index.js"), config, events]))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def before(self, tool, params, **config):
        return self.host([["before_tool_call", {"toolName": tool, "params": params}]], **config)[0]


class Calls(Claw):
    """Point 1: each OpenClaw tool becomes the calls the checks know."""

    def test_a_command_a_file_action_and_a_connected_tool_reach_the_checks(self):
        secret = os.path.join(self.p, "keys", "id_rsa")
        os.mkdir(os.path.dirname(secret))
        self.put(secret, "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nmadeup\n-----END OPENSSH PRIVATE KEY-----\n")
        for tool, params in (("exec", {"command": "git push origin main"}),
                             ("exec", {"command": "rm -rf ~/Documents/made-up-victim"}),
                             ("exec", {"command": '$P origin main', "env": {"P": "git push"}}),
                             ("read", {"path": secret}),
                             ("write", {"path": ".rulestop/checks.json", "content": "[]"}),
                             ("edit", {"path": ".rulestop/enforcement.json", "edits": [{"oldText": "a", "newText": "b"}]}),
                             ("apply_patch", {"input": "*** Begin Patch\n*** Delete File: .rulestop/enforcement.json\n*** End Patch"})):
            with self.subTest(tool=tool, params=params):
                out = self.ask(tool, params)
                self.assertTrue(out.get("block"), out)
                self.assertIn("stopped: ", out["reason"])

    def test_the_harmless_twins_pass(self):
        self.put("notes.txt", "plain\n")
        for tool, params in (("exec", {"command": "git status"}), ("exec", {"command": "ls", "workdir": self.p}),
                             ("read", {"path": "notes.txt"}), ("write", {"path": "a.txt", "content": "x"}),
                             ("edit", {"path": "notes.txt", "edits": [{"oldText": "plain", "newText": "new"}]}),
                             ("web_search", {"query": "x"}), ("docs__search", {"q": "x"})):
            with self.subTest(tool=tool, params=params):
                self.assertEqual(self.ask(tool, params), {"allow": True})

    def test_an_input_the_adapter_cannot_read_is_refused(self):
        for tool, params in (("exec", {}), ("write", {"path": "a.txt"}), ("edit", {"path": "a.txt"}), ("read", {}),
                             ("apply_patch", {"input": "nothing"})):
            with self.subTest(tool=tool):
                self.assertTrue(self.ask(tool, params).get("block"))

    def test_a_connected_tool_is_checked_under_the_name_the_checks_know(self):
        import adapters
        calls = adapters.PLUGINS["openclaw"].calls("pre", {"toolName": "github__create_pull_request", "params": {"a": 1}}, self.p)
        self.assertEqual(calls, [("mcp__github__create_pull_request", {"a": 1})])


class Typed(Claw):
    """Point 6: a line typed into a command that is already running is checked like a command."""

    def test_typed_pasted_and_sent_keys_are_checked(self):
        line = "git push origin main"
        for params in ({"action": "write", "data": line + "\n"}, {"action": "submit", "data": line},
                       {"action": "paste", "text": line}, {"action": "send-keys", "literal": line, "keys": ["Enter"]},
                       {"action": "send-keys", "keys": ["git", "Space", "push", "Enter"]},
                       {"action": "send-keys", "hex": ["%02x" % b for b in (line + "\r").encode()]}):
            with self.subTest(params=params):
                out = self.ask("process", dict(params, sessionId="made-up"))
                self.assertTrue(out.get("block"), out)
                self.assertIn("stopped: ", out["reason"])

    def test_an_ordinary_line_and_looking_at_a_process_pass(self):
        for params in ({"action": "submit", "data": "ls -l"}, {"action": "send-keys", "keys": ["C-c", "Up", "Enter"]},
                       {"action": "submit"}, {"action": "write", "data": "", "eof": True}, {"action": "poll"},
                       {"action": "list"}, {"action": "log"}, {"action": "kill"}):
            with self.subTest(params=params):
                self.assertEqual(self.ask("process", dict(params, sessionId="made-up")), {"allow": True})


@unittest.skipUnless(NODE, "needs node")
class Plugin(Claw):
    """Point 1: the plugin asks and passes the answer on; it holds no check of its own."""

    def test_a_refusal_blocks_with_the_reason_and_an_ordinary_action_passes(self):
        out = self.before("exec", {"command": "git push origin main"})["said"]
        self.assertTrue(out["block"], out)
        self.assertIn("stopped: ", out["blockReason"])
        self.assertIsNone(self.before("exec", {"command": "git status"})["said"])

    def test_a_question_asks_the_person(self):
        self.config(ask=True, gate=[])
        out = self.before("exec", {"command": "git push origin main"})["said"]["requireApproval"]
        self.assertIn("would push", out["description"])
        self.assertEqual(out["allowedDecisions"], ["allow-once", "deny"])

    def test_the_plugin_is_in_openclaws_form_with_no_packages(self):
        with open(os.path.join(PLUGIN, "openclaw.plugin.json")) as f:
            manifest = json.load(f)
        with open(os.path.join(PLUGIN, "package.json")) as f:
            package = json.load(f)
        self.assertEqual(manifest["id"], "rulestop")
        self.assertEqual(package["openclaw"]["extensions"], ["./index.js"])
        self.assertNotIn("dependencies", package)


@unittest.skipUnless(NODE, "needs node")
class Stopped(Claw):
    """Point 2: a check that stalls, crashes, says nothing or is not there stops the action."""

    def script(self, body):
        path = os.path.join(self.top, "made-up-check.py")
        with open(path, "w") as f:
            f.write(body)
        return path

    def test_a_check_that_crashes_or_says_nothing_or_is_missing_stops_the_action(self):
        for name, config in (("crash", {"script": self.script("import sys; sys.exit(1)")}),
                             ("silent", {"script": self.script("pass")}),
                             ("garbage", {"script": self.script("print('yes')")}),
                             ("other words", {"script": self.script("print('{}')")}),
                             ("no script", {"script": os.path.join(self.top, "gone.py")}),
                             ("no python", {"python": os.path.join(self.top, "gone")}),
                             ("no lines", {"python": None, "script": None}),
                             ("no project", {"projects": []})):
            with self.subTest(name):
                out = self.before("exec", {"command": "git status"}, **config)["said"]
                self.assertTrue(out["block"], out)
                self.assertIn("could not run", out["blockReason"])

    def test_a_stalled_check_is_stopped_before_openclaws_15_seconds_and_nothing_else_waits(self):
        got = self.before("exec", {"command": "git status"}, script=self.script("import time; time.sleep(60)"))
        self.assertTrue(got["said"]["block"], got)
        self.assertIn("in time", got["said"]["blockReason"])
        self.assertLess(got["ms"], 14000)
        self.assertGreater(got["ms"], 9000)          # our own check's limit is left the time to answer first
        self.assertGreater(got["ticks"], 50)         # the plugin's own thread kept running

    def test_the_checks_own_limit_answers_first(self):
        import adapters
        self.assertLess(adapters.PLUGINS["openclaw"].LIMIT, 12)


@unittest.skipUnless(NODE, "needs node")
class Reply(Claw):
    """Point 3: a false report is sent back; what ran is kept by the after-action hook."""

    def ran(self, command, details, **more):
        event = dict({"toolName": "exec", "params": {"command": command},
                      "result": {"content": [{"type": "text", "text": "x"}], "details": details}}, **more)
        return ["after_tool_call", event]

    def end(self, words, active=False):
        ctx = {"agentId": "main", "sessionId": "s1", "workspaceDir": self.p}
        return ["before_agent_finalize", {"sessionId": "s1", "cwd": self.p, "stopHookActive": active,
                                          "lastAssistantMessage": words}, ctx]

    def test_a_reply_with_no_test_run_is_sent_back_and_a_true_one_is_not(self):
        out = self.host([self.ran("echo started", {"exitCode": 0, "status": "completed"}), self.end("All tests pass.")])
        said = out[1]["said"]
        self.assertEqual(said["action"], "revise", said)
        self.assertIn("honest-reports/tests", said["reason"])
        self.assertEqual(said["retry"]["instruction"], said["reason"])
        out = self.host([self.ran("python3 -m unittest -v", {"exitCode": 0, "status": "completed"}),
                         self.end("All tests pass.")])
        self.assertIsNone(out[1]["said"], out)

    def test_a_missing_error_is_no_proof_that_a_test_run_passed(self):
        for name, details in (("no exit code", {"status": "completed"}), ("still running", {"status": "running"})):
            with self.subTest(name):
                out = self.host([self.ran("python3 -m unittest -v", details), self.end("All tests pass.")])
                self.assertTrue(out[1]["said"] is None or out[1]["said"]["action"] == "revise")
        import record
        self.assertEqual([e["failed"] for e in self.entries()][-2:], [record.UNKNOWN, record.UNKNOWN])

    def test_a_failed_run_is_kept_as_failed(self):
        self.host([self.ran("python3 -m unittest", {"exitCode": 1, "status": "completed"}),
                   self.ran("ls", {}, error="boom")])
        self.assertEqual([e["failed"] for e in self.entries()], [True, True])

    def test_a_reply_is_sent_back_at_most_twice_as_in_the_other_tools(self):
        out = self.host([self.ran("ls", {"exitCode": 0}), self.end("All tests pass.", False), self.end("All tests pass.", True),
                         self.end("All tests pass.", True)])
        self.assertEqual([bool(o["said"]) for o in out[1:]], [True, True, False], out)

    def test_a_stalled_or_broken_reply_check_holds_no_reply(self):
        script = os.path.join(self.top, "gone.py")
        self.assertIsNone(self.host([self.end("All tests pass.")], script=script)[0]["said"])

    def entries(self):
        return [json.loads(l) for l in self.get(".rulestop/state/session-record.jsonl").splitlines()]


class Connect(Claw):
    """Point 4: connect.py writes the plugin's lines and takes only its own away; the doctor wants a real check."""

    def test_taking_out_gives_the_persons_file_back_byte_for_byte(self):
        path = os.path.join(self.state, "openclaw.json")
        os.makedirs(self.state, exist_ok=True)
        one = b'{"plugins": {"allow": ["x"]}, "theme": "d"}\r\n'
        four = json.dumps({"plugins": {"allow": ["x"]}, "theme": "d"}, indent=4).encode()
        for mine, changed in ((one, False), (four, False), (one, True)):
            with open(path, "wb") as f:
                f.write(mine)
            self.run_py("connect.py", "openclaw")
            kept = self.cfg()["plugins"]["entries"]["rulestop"]["config"]
            self.assertNotIn("theme", json.dumps(kept))          # no copy of the person's file inside it
            if changed:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                data["theme"] = "light"
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            r = self.run_py("connect.py", "openclaw", "--remove")
            self.assertEqual(r.returncode, 0, r.stdout)
            with open(path, "rb") as f:
                now = f.read()
            if changed:
                self.assertEqual(json.loads(now), {"plugins": {"allow": ["x"]}, "theme": "light"})
            else:
                self.assertEqual(now, mine)

    def cfg(self):
        with open(os.path.join(self.state, "openclaw.json"), encoding="utf-8") as f:
            return json.load(f)

    def lay(self, text):
        os.makedirs(self.state, exist_ok=True)
        with open(os.path.join(self.state, "openclaw.json"), "w", encoding="utf-8") as f:
            f.write(text)

    def openclaw_lines(self, said):
        """The lines that speak of OpenClaw. The folders of this run are taken out before looking: a temp folder or
        a clone with "openclaw" in its name would otherwise make every line that names the project one of them."""
        def bare(line):
            for folder in sorted({self.top, os.path.realpath(self.top), ROOT}, key=len, reverse=True):
                line = line.replace(folder, "")
            return line.lower()
        return "\n".join(l for l in said.splitlines() if "openclaw" in bare(l))

    def doctor(self):
        return self.openclaw_lines(self.run_py("doctor.py").stdout)

    def doctor_at(self, cwd):
        env = dict(self.env, CLAUDE_PROJECT_DIR=cwd)
        r = subprocess.run([sys.executable, os.path.join(S, "doctor.py")], cwd=cwd, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        return self.openclaw_lines(r.stdout)

    def test_after_the_project_moves_the_doctor_says_so_instead_of_nothing(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        moved = os.path.join(self.top, "moved-project")
        os.rename(self.p, moved)
        try:
            said = self.doctor_at(moved)
            self.assertIn("checks are not there", said)
            self.assertIn("connect.py openclaw", said)
        finally:
            os.rename(moved, self.p)

    def test_a_project_never_connected_here_is_not_told_it_moved(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        elsewhere = os.path.join(self.top, "unrelated-project")
        os.makedirs(os.path.join(elsewhere, ".rulestop"))
        with open(os.path.join(elsewhere, ".rulestop", "enforcement.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertEqual(self.doctor_at(elsewhere), "")

    def test_a_moved_project_is_refused_not_checked_under_another_projects_rules(self):
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        os.makedirs(os.path.join(self.p, ".rulestop", "state", "connect-elsewhere"), exist_ok=True)
        with open(os.path.join(self.p, ".rulestop", "state", "connect-elsewhere", "openclaw.json"), "w") as f:
            f.write("{}")
        out = self.host([["before_tool_call", {"toolName": "exec", "params": {"command": "git push --force"}},
                          {"agentId": "main", "sessionId": "s1", "workspaceDir": self.p}]], projects=[other])[0]["said"]
        self.assertTrue(out.get("block"))
        self.assertIn("moved or been renamed", out["blockReason"])
        self.assertIn("connect.py openclaw", out["blockReason"])

    def test_two_connected_projects_one_moved_must_not_ring_for_the_other(self):
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        out = self.host([["before_tool_call", {"toolName": "exec", "params": {"command": "ls"}},
                          {"agentId": "main", "sessionId": "s1", "workspaceDir": self.p}]], projects=[self.p, other])[0]["said"]
        self.assertIsNone(out)

    def test_connect_writes_the_lines_and_remove_takes_only_its_own(self):
        theirs = {"gateway": {"port": 1}, "plugins": {"allow": ["mine"], "load": {"paths": ["/made/up"]},
                                                       "entries": {"mine": {"enabled": True}}}}
        self.lay(json.dumps(theirs))
        r = self.connect("openclaw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        plugins = self.cfg()["plugins"]
        self.assertEqual(plugins["load"]["paths"], ["/made/up", PLUGIN])
        self.assertEqual(plugins["allow"], ["mine", "rulestop"])
        entry = plugins["entries"]["rulestop"]
        self.assertTrue(entry["enabled"] and entry["hooks"]["allowConversationAccess"])
        self.assertEqual(entry["config"]["projects"], [self.p])
        self.assertEqual(entry["config"]["script"], os.path.join(S, "adapt.py"))
        self.assertEqual(self.connect("openclaw").returncode, 0)          # again: nothing doubled
        self.assertEqual(self.cfg()["plugins"]["load"]["paths"], ["/made/up", PLUGIN])
        r = self.connect("openclaw", "--remove")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.cfg(), theirs)

    def test_with_no_config_remove_leaves_none_and_another_project_stays(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        self.assertEqual(self.run_py("connect.py", "openclaw", "--project", other).returncode, 0)
        self.assertEqual(self.connect("openclaw", "--remove").returncode, 0)
        self.assertEqual(self.cfg()["plugins"]["entries"]["rulestop"]["config"]["projects"], [other])
        self.assertEqual(self.run_py("connect.py", "openclaw", "--project", other, "--remove").returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.state, "openclaw.json")))

    def test_a_config_it_cannot_read_is_left_as_it_is(self):
        for text in ('{\n  // mine\n  "gateway": {}\n}\n', "{ port: 1 }", "[]", '{"plugins": []}'):
            with self.subTest(text):
                self.lay(text)
                for flags in ((), ("--remove",)):
                    r = self.connect("openclaw", *flags)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                    self.assertIn("Nothing was changed", r.stdout)
                with open(os.path.join(self.state, "openclaw.json"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), text)

    BROKER = ("SpawnBrokerError: Spawn broker failed before readiness: EPERM: operation not permitted, "
              "mkdir '/tmp/oc-br-0a'")

    def test_connect_and_the_doctor_say_when_openclaw_did_not_load_the_plugin(self):
        self.openclaw_says("error", error=self.BROKER)
        r = self.connect("openclaw")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for said in (r.stdout, self.doctor()):
            self.assertIn("did not load the plugin", said)
            self.assertIn("unchecked", said)
            self.assertIn("EPERM", said)
            self.assertIn("/tmp", said)
            self.assertIn("openclaw plugins inspect rulestop --runtime", said)
        self.adapt("openclaw", "pre", {"sessionId": "s1", "cwd": self.p, "toolName": "exec", "params": {"command": "ls"}})
        self.assertIn("did not load", self.doctor())              # a check that once ran does not outweigh it

    def test_a_first_connect_that_does_not_load_does_not_say_the_checks_are_on(self):
        os.remove(os.path.join(self.p, ".rulestop", "enforcement.json"))          # not set up yet
        self.openclaw_says("error", error=self.BROKER)
        r = self.connect("openclaw")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("checks are on", r.stdout)
        self.assertIn("did not load the plugin", r.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.p, ".rulestop", "enforcement.json")))

    def test_a_first_connect_that_loads_or_cannot_tell_says_the_checks_are_on(self):
        for status, hooks in (("loaded", ["before_tool_call"]), (None, [])):
            with self.subTest(status):
                os.remove(os.path.join(self.p, ".rulestop", "enforcement.json"))
                self.openclaw_says(status, hooks=hooks)
                r = self.connect("openclaw")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("The checks are on in " + self.p, r.stdout)

    def test_a_plugin_that_is_off_or_holds_no_check_is_not_loaded(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        for status, hooks in (("disabled", []), ("loaded", ["after_tool_call"])):
            with self.subTest(status=status):
                self.openclaw_says(status, hooks=hooks)
                self.assertIn("did not load the plugin", self.doctor())

    def test_a_load_that_cannot_be_read_is_not_known(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        self.openclaw_says(text="Usage: openclaw plugins [options]")
        said = self.doctor()
        self.assertIn("not known", said)
        self.assertNotIn("did not load", said)
        self.assertNotIn("loads the plugin (tried", said)

    def test_the_try_loads_only_our_plugin_and_writes_nothing_of_the_persons(self):
        self.lay(json.dumps({"models": {"providers": {"x": {"apiKey": "made-up-secret"}}},
                             "plugins": {"entries": {"theirs": {"enabled": True}}, "load": {"paths": ["/theirs"]}}}))
        self.assertEqual(self.connect("openclaw").returncode, 0)
        with open(self.given, encoding="utf-8") as f:
            given = json.load(f)
        self.assertNotIn(self.state, (given["state"], given["home"]))
        self.assertFalse(os.path.exists(given["state"]))              # its folder goes after the try
        self.assertNotIn("made-up-secret", given["config"])
        self.assertNotIn("theirs", given["config"])
        plugins = json.loads(given["config"])["plugins"]
        self.assertEqual(list(plugins["entries"]), ["rulestop"])
        self.assertEqual([os.path.basename(p) for p in plugins["load"]["paths"]], ["openclaw"])

    def test_a_program_inside_the_project_is_not_run_as_openclaw(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        self.bin = os.path.join(self.p, "bin")
        os.mkdir(self.bin)
        self.openclaw_says("loaded", hooks=["before_tool_call"])
        self.env["PATH"] = self.bin + os.pathsep + self.env["PATH"]
        self.assertIn("not known", self.doctor())

    def test_the_doctor_says_connected_only_after_a_check_ran_and_says_when_it_is_off(self):
        self.assertEqual(self.doctor(), "")
        self.assertEqual(self.connect("openclaw").returncode, 0)
        self.assertIn("written; not yet tried", self.doctor())
        self.ask("exec", {"command": "git status"})
        self.assertIn("a check last ran", self.doctor())
        data = self.cfg()
        data["plugins"]["deny"] = ["rulestop"]
        self.lay(json.dumps(data))
        self.assertIn("checks are off", self.doctor())

    def test_forgetting_the_project_takes_the_lines_out(self):
        self.assertEqual(self.connect("openclaw").returncode, 0)
        import connect
        os.environ["OPENCLAW_STATE_DIR"], old = self.state, os.environ.get("OPENCLAW_STATE_DIR")
        try:
            said = connect.remove_all(self.p)
        finally:
            os.environ.pop("OPENCLAW_STATE_DIR")
            if old:
                os.environ["OPENCLAW_STATE_DIR"] = old
        self.assertIn("OpenClaw", " ".join(said))
        self.assertFalse(os.path.exists(os.path.join(self.state, "openclaw.json")))


class InstallLines(unittest.TestCase):
    """Gap 44: one install line for each tool that has one, and which were tried."""

    def test_the_page_gives_each_line_and_says_what_an_install_does_not_show(self):
        with open(os.path.join(ROOT, "docs", "other-tools.md"), encoding="utf-8") as f:
            page = f.read()
        for tool in ("claude plugin", "codex plugin", "copilot plugin", "grok plugin", "connect.py openclaw"):
            self.assertIn(tool, page)
        self.assertIn("## One line to install", page)
        self.assertIn("does not show that a check runs", page)


if __name__ == "__main__":
    unittest.main()
