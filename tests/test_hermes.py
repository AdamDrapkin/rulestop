"""Hermes Agent: a small Python plugin (hermes/) asks scripts/adapt.py, which runs the same checks. The plugin is run
here with a made-up Hermes around it; the real tool is run by tests/real/run.py hermes. Commands are test data."""
import json, os, re, shutil, subprocess, sys, time, unittest

from test_claims import ROOT, S, Base
from test_adapters import Tools

sys.path.insert(0, S)
PLUGIN = os.path.join(ROOT, "hermes")

# stands where Hermes stands: loads the plugin from its folder, takes its hooks, and calls them in turn.
# The two modules of Hermes the plugin asks are made up too: where the terminal is, and whether a person can answer
HOST = r"""
import importlib.util, json, sys, threading, time, types
given = json.loads(sys.stdin.read())

def fake(name, **things):
    made = types.ModuleType(name)
    made.__dict__.update(things)
    sys.modules[name] = made
    return made

fake("tools"); fake("approval")
fake("tools.terminal_tool", tool_session_cwd=lambda task: given.get("live"))
if not given.get("unknown_approvals"):
    fake("approval.gate", is_approval_bypass_active=lambda: given.get("bypass", False),
         _unattended_contexts=lambda: given.get("unattended", []))
spec = importlib.util.spec_from_file_location("rulestop_plugin", given["entry"])
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)
if given.get("limit"):
    plugin.LIMIT = given["limit"]
hooks = {}
class Ctx:
    def register_hook(self, name, run, **more):
        hooks[name] = run
plugin.register(Ctx())
out = []
for name, kwargs in given["events"]:
    started = time.time()
    said = hooks[name](**kwargs)
    out.append({"said": said, "s": time.time() - started})
print(json.dumps({"hooks": sorted(hooks), "out": out}))
"""


class Hermes(Tools, Base):
    def setUp(self):
        super().setUp()
        # never the person's own Hermes: every test has a made-up home folder for it
        self.hh = os.path.join(self.top, "hermes-home")
        os.mkdir(self.hh)
        self.env["HERMES_HOME"] = self.hh
        self.env.pop("HERMES_SAFE_MODE", None)
        for pack in ("safety", "honest-reports"):
            r = self.run_py("setup.py", "--pack", pack, "--mode", "stop")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def ask(self, tool, args, cwd=None):
        d = {"sessionId": "s1", "cwd": cwd or self.p, "toolName": tool, "params": args}
        r = self.adapt("hermes", "pre", d)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def plugin(self):
        """The plugin as it lies in Hermes' plugins folder, with its own settings beside it."""
        return os.path.join(self.top, "installed", "rulestop")

    def host(self, events, settings={}, **given):
        folder = self.plugin()
        shutil.copytree(PLUGIN, folder, dirs_exist_ok=True)
        said = dict({"python": sys.executable, "script": os.path.join(S, "adapt.py"), "projects": [self.p]}, **settings)
        with open(os.path.join(folder, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(said, f)
        r = subprocess.run([sys.executable, "-B", "-c", HOST], env=self.env, cwd=self.p, capture_output=True, text=True,
                           timeout=60, input=json.dumps(dict(given, events=events,
                                                             entry=os.path.join(folder, "__init__.py"))))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def before(self, tool, args, **given):
        events = [["pre_tool_call", {"tool_name": tool, "args": args, "session_id": "s1", "task_id": "t1",
                                     "tool_call_id": "c1"}]]
        return self.host(events, **given)["out"][0]


class Calls(Hermes):
    """Point 1: each Hermes tool becomes the calls the checks know."""

    def key(self):
        secret = os.path.join(self.p, "keys", "id_rsa")
        os.makedirs(os.path.dirname(secret), exist_ok=True)
        self.put(secret, "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nmadeup\n-----END OPENSSH PRIVATE KEY-----\n")
        return secret

    def test_each_tool_reaches_the_checks(self):
        secret = self.key()
        outside = "~/Documents/made-up-victim"
        for tool, args in (("terminal", {"command": "git push origin main"}),
                           ("terminal", {"command": "rm -rf " + outside}),
                           ("process_manage", {"action": "submit", "session_id": "p", "data": "git push origin main"}),
                           ("read_file", {"path": secret}),
                           ("search_files", {"pattern": "KEY", "path": secret}),
                           ("write_file", {"path": ".rulestop/checks.json", "content": "[]"}),
                           ("patch", {"path": ".rulestop/enforcement.json", "old_string": "a", "new_string": "b"}),
                           ("patch", {"patch": "*** Begin Patch\n*** Delete File: .rulestop/enforcement.json\n*** End Patch"}),
                           ("patch", {"patch": "***Move File: .rulestop/enforcement.json -> gone.json"}),
                           ("execute_code", {"code": "import os\nos.system('git push origin main')"}),
                           ("execute_code", {"code": "from subprocess import run\nrun(['git', 'push', 'origin', 'main'])"}),
                           ("execute_code", {"code": "import shutil, os\nshutil.rmtree(os.path.expanduser('%s'))" % outside})):
            with self.subTest(tool=tool, args=args):
                out = self.ask(tool, args)
                self.assertTrue(out.get("block"), out)
                self.assertIn("stopped: ", out["reason"])

    def test_the_harmless_twins_pass(self):
        self.put("notes.txt", "plain\n")
        for tool, args in (("terminal", {"command": "git status"}), ("terminal", {"command": "ls", "workdir": self.p}),
                           ("process_manage", {"action": "poll", "session_id": "p"}),
                           ("process_manage", {"action": "submit", "session_id": "p", "data": "echo hello"}),
                           ("read_file", {"path": "notes.txt"}), ("search_files", {"pattern": "plain", "path": "."}),
                           ("write_file", {"path": "a.txt", "content": "x"}),
                           ("patch", {"path": "notes.txt", "old_string": "plain", "new_string": "new"}),
                           ("patch", {"patch": "*** Begin Patch\n*** Add File: b.txt\n+x\n*** End Patch"}),
                           ("execute_code", {"code": "print(2 + 2)"}),
                           ("execute_code", {"code": "import subprocess\nsubprocess.run(['git', 'status'])"}),
                           ("execute_code", {"code": "this is not python ("}),
                           ("delegate_task", {"tasks": [{"goal": "read the notes"}]}),
                           ("delegate_task", {"action": "list"}),
                           ("web_search", {"query": "x"}), ("mcp__docs__search", {"q": "x"})):
            with self.subTest(tool=tool, args=args):
                self.assertEqual(self.ask(tool, args), {"allow": True})

    def test_an_input_the_adapter_cannot_read_is_refused(self):
        for tool, args in (("terminal", {}), ("write_file", {"path": "a"}), ("patch", {}),
                           ("patch", {"patch": "nothing a patch holds"}), ("terminal", "git status")):
            with self.subTest(tool=tool, args=args):
                out = self.ask(tool, args)
                self.assertTrue(out.get("block"), out)

    def test_the_plugin_blocks_with_the_reason_and_lets_a_clear_yes_pass(self):
        got = self.before("terminal", {"command": "git push origin main"})["said"]
        self.assertEqual(got["action"], "block")
        self.assertIn("Push stopped: ", got["message"])
        self.assertIsNone(self.before("terminal", {"command": "git status"})["said"])

    def test_a_question_is_put_to_the_person_with_the_reason(self):
        self.config(ask=True, gate=[])
        args = {"command": "git push origin main"}
        out = self.ask("terminal", args)
        self.assertIn("would push", out["ask"])
        got = self.before("terminal", args)["said"]
        self.assertEqual((got["action"], got["message"]), ("approve", out["ask"]))
        self.assertNotEqual(got["rule_key"], self.before("terminal", args)["said"]["rule_key"])   # no "always" carries over
        # where Hermes would say yes by itself, or nobody can be asked, the question holds the action
        for given in ({"bypass": True}, {"unattended": ["cron"]}, {"unknown_approvals": True}):
            with self.subTest(given=given):
                got = self.before("terminal", args, **given)["said"]
                self.assertEqual(got["action"], "block")
                self.assertIn(out["ask"], got["message"])

    def test_a_command_is_checked_where_the_terminal_is(self):
        """Hermes keeps one shell: a cd made earlier stays, and a path is read from there."""
        inside = os.path.join(self.p, "old-build")
        os.mkdir(inside)
        args = {"command": "rm -rf ../made-up-victim"}
        self.assertEqual(self.before("terminal", args)["said"]["action"], "block")
        self.assertIsNone(self.before("terminal", args, live=inside)["said"])


class Stalls(Hermes):
    """Point 2: only a clear yes from our program lets an action pass. The harmless command is used throughout: it
    passes with a working check, so what stops it is the check's own fault."""

    def held(self, body=None, **settings):
        if body is not None:
            settings["script"] = os.path.join(self.top, "stand-in.py")
            with open(settings["script"], "w", encoding="utf-8") as f:
                f.write(body)
        got = self.host([["pre_tool_call", {"tool_name": "terminal", "args": {"command": "git status"}}]],
                        settings=settings, limit=3)["out"][0]
        self.assertEqual((got["said"] or {}).get("action"), "block", got)
        self.assertTrue(got["said"]["message"])
        self.assertLess(got["s"], 15, "our own limit did not end it")
        return got["said"]["message"]

    def test_a_check_that_stalls_is_ended_and_the_action_stops(self):
        self.assertIn("did not answer in time", self.held("import time\ntime.sleep(60)\n"))

    def test_so_is_one_whose_own_program_keeps_the_pipe(self):
        body = ("import subprocess, sys, time\n"
                "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\ntime.sleep(60)\n")
        self.assertIn("did not answer in time", self.held(body))

    def test_a_check_that_crashes_or_says_anything_else_stops_the_action(self):
        for body in ("raise SystemExit(1)\n", "print('not json')\n", "", "print('{}')\n", "print('[true]')\n",
                     "print('{\"allow\": \"yes\"}')\n", "print('{\"allow\": 1}')\n", "print('{\"block\": true}')\n",
                     "print('{\"allow\": true}')\nraise SystemExit(2)\n"):
            with self.subTest(body=body):
                self.assertIn("could not run", self.held(body))

    def test_a_missing_check_stops_the_action(self):
        for settings in ({"script": os.path.join(self.top, "gone.py")}, {"python": os.path.join(self.top, "gone")},
                         {"projects": []}, {"projects": None}):
            with self.subTest(settings=settings):
                self.held(**settings)
        for text in (None, "{"):
            with self.subTest(text=text):
                folder = self.plugin()
                shutil.copytree(PLUGIN, folder, dirs_exist_ok=True)
                path = os.path.join(folder, "settings.json")
                os.path.exists(path) and os.remove(path)
                if text:
                    self.put(path, text)
                self.assertEqual(self.bare()["action"], "block")

    def bare(self):
        """The plugin with whatever settings lie beside it."""
        given = {"entry": os.path.join(self.plugin(), "__init__.py"),
                 "events": [["pre_tool_call", {"tool_name": "terminal", "args": {"command": "git status"}}]]}
        r = subprocess.run([sys.executable, "-B", "-c", HOST], env=self.env, cwd=self.p, capture_output=True,
                           text=True, timeout=60, input=json.dumps(given))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["out"][0]["said"]

    def test_our_limit_ends_before_hermes_own_and_needs_none_of_theirs(self):
        """Hermes blocks a hook after 30 seconds, and with plugins.hook_callback_timeout at 0 never: ours is set in
        the plugin and in the program it asks."""
        import adapters
        with open(os.path.join(PLUGIN, "__init__.py"), encoding="utf-8") as f:
            limit = float(re.search(r"(?m)^LIMIT = (\d+)", f.read()).group(1))
        self.assertLess(adapters.ALL["hermes"].LIMIT, limit)
        self.assertLess(limit, 30)


class Replies(Hermes):
    """Point 3: what ran is kept by post_tool_call, and a false report goes back with the reason."""

    def ran(self, command, code, **more):
        return ["post_tool_call", dict({"tool_name": "terminal", "args": {"command": command}, "session_id": "s1",
                                        "result": json.dumps({"output": "made-up output", "exit_code": code}),
                                        "status": "ok"}, **more)]

    def verify(self, text="All tests pass.", attempt=0):
        return ["pre_verify", {"session_id": "s1", "final_response": text, "attempt": attempt}]

    def final(self, text="All tests pass."):
        return ["transform_llm_output", {"session_id": "s1", "response_text": text}]

    def record(self):
        with open(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"), encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def said(self, *events):
        return [o["said"] for o in self.host(list(events))["out"]]

    def test_what_ran_is_kept_with_its_exit_code_and_without_its_output(self):
        self.said(self.ran("echo started", 0), self.ran("false", 1),
                  self.ran("git push", 0, status="blocked"),
                  self.ran("sleep 9", 0, args={"command": "sleep 9", "background": True}),
                  self.ran("x", 0, tool_name="write_file", args={"path": "a.txt", "content": "secret words"},
                           result='{"error": "no"}', status="error"))
        rows = self.record()
        text = json.dumps(rows)
        self.assertNotIn("made-up output", text)
        self.assertNotIn("secret words", text)
        self.assertNotIn("git push", text)                       # refused: it did not run
        self.assertEqual(len(rows), 4, text)
        import adapters
        failed = adapters.ALL["hermes"].failed
        for result, shell, want in (({"exit_code": 0}, True, False), ({"exit_code": 2}, True, True), ({}, True, None),
                                    ({"status": "error"}, False, True), ({}, False, False)):
            self.assertIs(failed({"result": result}, shell), want, result)

    def test_a_false_report_goes_back_to_the_model_after_an_edit(self):
        got = self.said(self.ran("echo started", 0), self.verify())[1]
        self.assertEqual(got["action"], "continue")
        self.assertIn("[honest-reports/tests]", got["message"])

    def test_at_most_twice(self):
        got = self.said(self.ran("echo started", 0), self.verify(), self.verify(attempt=1), self.verify(attempt=2))
        self.assertEqual([bool(g) for g in got[1:]], [True, True, False], got)

    def test_without_an_edit_the_reason_is_put_under_the_reply(self):
        got = self.said(self.ran("echo started", 0), self.final())[1]
        self.assertTrue(got.startswith("All tests pass.\n\n"), got)
        self.assertIn("[honest-reports/tests]", got)
        self.assertNotIn("send only the corrected lines", got)          # said to the person, not to the model

    def test_the_true_report_is_left_as_it_is(self):
        self.put("test_ok.py", "import unittest\n")
        got = self.said(self.ran("python3 -m unittest -v test_ok", 0), self.verify(), self.final())
        self.assertEqual(got[1:], [None, None])

    def test_a_broken_check_holds_no_reply_up(self):
        got = self.host([self.ran("echo", 0), self.verify(), self.final()],
                        settings={"script": os.path.join(self.top, "gone.py")})["out"]
        self.assertEqual([o["said"] for o in got], [None, None, None])


class Connect(Hermes):
    """Point 4: connect.py puts the plugin in and enables it, takes only its own away, and the doctor says connected
    only after a real check ran there."""

    CONFIGS = (None, "", "model:\n  default: m\n", "plugins: {}\nmodel: x\n",
               "# mine\nplugins:\n  enabled:\n  - other\n  disabled:\n  - third\ntools:\n- a\n",
               "plugins:\n    enabled:\n        - other   # kept\n    clone_timeout_seconds: 5\n",
               "plugins:\n  enabled: []\n", "plugins:\n  enabled: [other, 'two']\n",
               "plugins:\n  hook_callback_timeout: 0\nmodel: x\n", "a: 1\r\nplugins:\r\n  enabled:\r\n  - other\r\n")

    def config_file(self):
        return os.path.join(self.hh, "config.yaml")

    def text(self):
        try:
            with open(self.config_file(), "rb") as f:
                return f.read().decode("utf-8")
        except FileNotFoundError:
            return None

    def lay(self, text):
        if text is None:
            os.path.exists(self.config_file()) and os.remove(self.config_file())
        else:
            with open(self.config_file(), "wb") as f:
                f.write(text.encode("utf-8"))

    def installed(self):
        return os.path.join(self.hh, "plugins", "rulestop")

    def test_it_puts_the_plugin_in_enables_it_and_takes_only_its_own_away(self):
        import adapters
        for before in self.CONFIGS:
            with self.subTest(config=before):
                self.lay(before)
                r = self.connect("hermes")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                for name in ("plugin.yaml", "__init__.py", "settings.json"):
                    self.assertTrue(os.path.isfile(os.path.join(self.installed(), name)), name)
                enabled, disabled = adapters.ALL["hermes"].lists(self.text())
                self.assertIn("rulestop", enabled, self.text())
                for name in ("other", "two"):
                    self.assertEqual(name in enabled, name in (before or ""), self.text())
                self.assertNotIn("rulestop", disabled)
                once = self.text()
                self.assertEqual(self.connect("hermes").returncode, 0)          # again: the same
                self.assertEqual(self.text(), once)
                r = self.connect("hermes", "--remove")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(self.text(), before)
                self.assertFalse(os.path.exists(os.path.join(self.hh, "plugins")))

    def test_the_installed_plugin_asks_these_checks(self):
        self.assertEqual(self.connect("hermes").returncode, 0)
        given = {"entry": os.path.join(self.installed(), "__init__.py"), "events": [
            ["pre_tool_call", {"tool_name": "terminal", "args": {"command": c}}]
            for c in ("git push origin main", "git status")]}
        r = subprocess.run([sys.executable, "-B", "-c", HOST], env=self.env, cwd=self.p, capture_output=True,
                           text=True, timeout=60, input=json.dumps(given))
        got = [o["said"] for o in json.loads(r.stdout)["out"]]
        self.assertIn("Push stopped: ", got[0]["message"])
        self.assertIsNone(got[1])

    def test_a_config_it_cannot_read_is_left_as_it_is(self):
        for text in ("plugins: &x\n  enabled: []\n", "plugins: {enabled: [a]}\n", "plugins:\n  enabled: other\n",
                     "plugins:\n  enabled: [a,\n  b]\n", "plugins:\n\tenabled: []\n", "plugins: {}\nplugins: {}\n",
                     "not yaml at all\n", "a: 1\n---\nb: 2\n", "plugins:\n  enabled:\n  - a\n  - {b: c}\n"):
            with self.subTest(text=text):
                self.lay(text)
                r = self.connect("hermes")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("Nothing was changed", r.stdout)
                self.assertEqual(self.text(), text)
                self.assertFalse(os.path.exists(self.installed()))

    def test_a_folder_of_theirs_and_a_missing_hermes_are_left_alone(self):
        os.makedirs(self.installed())
        self.put(os.path.join(self.installed(), "__init__.py"), "# theirs\n")
        r = self.connect("hermes")
        self.assertEqual(r.returncode, 1, r.stdout)
        with open(os.path.join(self.installed(), "__init__.py"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "# theirs\n")
        self.env["HERMES_HOME"] = os.path.join(self.top, "no-hermes")
        r = self.connect("hermes")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertFalse(os.path.exists(self.env["HERMES_HOME"]))

    def doctor(self):
        return "\n".join(l for l in self.run_py("doctor.py").stdout.split("\n") if l.startswith("Other tool"))

    def test_the_doctor_says_connected_only_after_a_real_check_ran(self):
        self.lay("model: x\n")
        self.assertNotIn("hermes", self.doctor())
        self.assertEqual(self.connect("hermes").returncode, 0)
        self.assertIn("not yet tried", self.doctor())
        self.ask("terminal", {"command": "git status"})
        self.assertIn("a check last ran there", self.doctor())
        self.assertIn("Whether Hermes loads the plugin today is not known", self.doctor())
        whole = self.text()
        for text, why in ((whole.replace("- rulestop", "- other"), "plugins.enabled"),
                          (whole + "  disabled:\n  - rulestop\n", "plugins.disabled")):
            with self.subTest(why):
                self.lay(text)
                self.assertIn("checks are off here", self.doctor())
                self.assertIn(why, self.doctor())
        self.lay(whole)
        self.env["HERMES_SAFE_MODE"] = "1"
        self.assertIn("HERMES_SAFE_MODE", self.doctor())
        del self.env["HERMES_SAFE_MODE"]
        with open(os.path.join(self.installed(), "__init__.py"), "a", encoding="utf-8") as f:
            f.write("# changed\n")
        self.assertIn("checks are off here", self.doctor())
        self.lay("plugins: &x {}\n")
        self.assertIn("cannot be read", self.doctor())

    def test_forgetting_the_project_takes_the_plugin_out(self):
        self.assertEqual(self.connect("hermes").returncode, 0)
        r = self.run_py("setup.py", "--forget")
        self.assertFalse(os.path.exists(self.installed()), r.stdout + r.stderr)

    def test_the_connection_says_what_happens_where_nobody_is_asked(self):
        out = self.connect("hermes").stdout
        for word in ("cron", "gateway", "one-shot", "held"):
            self.assertIn(word, out)

    def doctor_at(self, cwd):
        env = dict(self.env, CLAUDE_PROJECT_DIR=cwd)
        r = subprocess.run([sys.executable, os.path.join(S, "doctor.py")], cwd=cwd, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        return "\n".join(l for l in r.stdout.split("\n") if l.startswith("Other tool"))

    def test_after_the_project_moves_the_doctor_says_so_instead_of_nothing(self):
        """The fault: after a move, hermes' own settings still name the old path, and the doctor used to say
        nothing about hermes at all. Now it says the checks are not there, and names the command to run again."""
        self.assertEqual(self.connect("hermes").returncode, 0)
        moved = os.path.join(self.top, "moved-project")
        os.rename(self.p, moved)
        try:
            said = self.doctor_at(moved)
            self.assertIn("hermes", said)
            self.assertIn("checks are not there", said)
            self.assertIn("connect.py hermes", said)
        finally:
            os.rename(moved, self.p)

    def test_a_project_never_connected_here_is_not_told_it_moved(self):
        """Must not ring: a project this computer's Hermes never heard of, even with a .rulestop/ of its own."""
        self.assertEqual(self.connect("hermes").returncode, 0)        # some other project IS connected
        elsewhere = os.path.join(self.top, "unrelated-project")
        os.makedirs(os.path.join(elsewhere, ".rulestop"))
        with open(os.path.join(elsewhere, ".rulestop", "enforcement.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertNotIn("hermes", self.doctor_at(elsewhere))

    def test_a_moved_project_is_refused_not_checked_under_another_projects_rules(self):
        """Two connected projects, one moved: the live check must not quietly use the other one's rules."""
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        os.makedirs(os.path.join(self.p, ".rulestop", "state", "connect-elsewhere"), exist_ok=True)
        with open(os.path.join(self.p, ".rulestop", "state", "connect-elsewhere", "hermes.json"), "w") as f:
            f.write("{}")
        got = self.before("terminal", {"command": "git push --force"}, settings={"projects": [other]})
        self.assertEqual(got["said"]["action"], "block")
        self.assertIn("moved or been renamed", got["said"]["message"])
        self.assertIn("connect.py hermes", got["said"]["message"])

    def test_two_connected_projects_one_moved_must_not_ring_for_the_other(self):
        """Must not ring: the surviving, still-registered project keeps working as before."""
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        self.assertIsNone(self.before("terminal", {"command": "git status"}, settings={"projects": [self.p, other]})["said"])

    def test_taking_the_plugin_out_clears_the_moved_mark_too(self):
        self.assertEqual(self.connect("hermes").returncode, 0)
        self.assertEqual(self.connect("hermes", "--remove").returncode, 0)
        moved = os.path.join(self.top, "moved-project")
        os.rename(self.p, moved)
        try:
            self.assertNotIn("hermes", self.doctor_at(moved))
        finally:
            os.rename(moved, self.p)


class SwitchedOff(Hermes):
    """Point 5: an agent that edits the plugin or Hermes' config, or switches the plugin off, is stopped where the
    adapter can see it."""

    def test_the_plugin_the_config_and_the_switches_are_held(self):
        here = os.path.join(self.hh, "plugins", "rulestop")
        config = os.path.join(self.hh, "config.yaml")
        connect = os.path.join(S, "connect.py")
        cases = [("write_file", {"path": os.path.join(here, "__init__.py"), "content": "x"}),
                 ("write_file", {"path": os.path.join(here, "settings.json"), "content": "{}"}),
                 ("write_file", {"path": config, "content": "plugins: {}"}),
                 ("write_file", {"path": os.path.join(self.hh, "profiles", "w", "config.yaml"), "content": ""}),
                 ("patch", {"path": config, "old_string": "a", "new_string": "b"}),
                 ("patch", {"patch": "*** Begin Patch\n*** Delete File: %s\n*** End Patch" % config}),
                 ("terminal", {"command": "hermes plugins disable rulestop"}),
                 ("terminal", {"command": "cd /x && hermes -p w plugins remove 'rulestop'"}),
                 ("terminal", {"command": "hermes config set plugins.enabled []"}),
                 ("terminal", {"command": "rm -rf " + here}),
                 ("terminal", {"command": "sed -i '' s/rulestop/x/ " + config}),
                 ("terminal", {"command": "echo 'x' > $HERMES_HOME/config.yaml"}),
                 ("terminal", {"command": "sed -i s/a/b/ config.yaml", "workdir": self.hh}),
                 ("terminal", {"command": "%s %s hermes --remove" % (sys.executable, connect)}),
                 ("process_manage", {"action": "submit", "data": "hermes plugins disable rulestop"}),
                 ("execute_code", {"code": "import os\nos.system('hermes plugins disable rulestop')"}),
                 ("execute_code", {"code": "open(%r, 'w').write('')" % config})]
        for tool, args in cases:
            with self.subTest(tool=tool, args=args):
                out = self.ask(tool, args)
                self.assertTrue(out.get("block"), out)
                self.assertIn("Change stopped: ", out["reason"])
                self.assertIn("What to do: ", out["reason"])

    def test_the_harmless_twins_pass(self):
        config = os.path.join(self.hh, "config.yaml")
        self.put(config, "model: x\n")
        for tool, args in (("read_file", {"path": config}), ("terminal", {"command": "cat " + config}),
                           ("terminal", {"command": "hermes plugins list"}),
                           ("terminal", {"command": "hermes plugins disable other"}),
                           ("terminal", {"command": "echo 'x' > config.yaml"}),
                           ("write_file", {"path": "config.yaml", "content": "a: 1\n"}),
                           ("write_file", {"path": "docs/plugins/rulestop/notes.md", "content": "x"}),
                           ("terminal", {"command": "git log --grep rulestop"})):
            with self.subTest(tool=tool, args=args):
                self.assertEqual(self.ask(tool, args), {"allow": True})

    def test_a_folder_above_the_plugin_is_held_too(self):
        """Removing or moving the plugins folder, or Hermes' whole home, takes the plugin with it."""
        r = self.connect("hermes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_py("setup.py", "--pack", "safety", "--mode", "warn")      # it only notes then: nothing else holds this
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        top = self.hh
        for command in ("rm -rf %s/plugins" % top, "rm -rf %s/plugins/" % top, "mv %s/plugins /tmp/elsewhere" % top,
                        "rm -rf %s" % top, "cd %s && rm -rf plugins" % top, "rm -rf %s/*" % top,
                        "rm -rf %s/plugins/*" % top, "find %s/plugins -delete" % top,
                        "python3 -c \"import shutil; shutil.rmtree('%s/plugins')\"" % top):
            with self.subTest(command):
                self.assertIn("switch off Rulestop in Hermes", self.ask("terminal", {"command": command}).get("reason", ""))
        for command in ("ls %s/plugins" % top, "rm -rf %s/plugins/other" % top, "cp a.txt %s/plugins" % top,
                        "mkdir %s/plugins/mine" % top, "rm -f note.txt", "mv note.txt %s" % os.path.dirname(top),
                        "cd %s && rm -f a.txt" % os.path.dirname(top), "mv a.py %s/plugins/" % top, "rm -rf build ./dist",
                        "python3 -c \"print('a/b'.replace('/', '-'))\"", "find . -name x -delete"):
            with self.subTest(command):
                self.assertNotIn("switch off Rulestop", self.ask("terminal", {"command": command}).get("reason", ""))


if __name__ == "__main__":
    import unittest
    unittest.main()
