"""The locked mode. The runtime is stood in for (tests/lock/fake_srt.py locks nothing), so these show what lock.py
makes, writes and refuses, and nothing about what the runtime holds. That is tests/lock/run.py, on a system with it."""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import lock  # noqa: E402

BASE = os.environ.get("LOCK_TEST_BASE") or os.path.join(os.path.dirname(ROOT), ".t-home-aw", "lock-test")


def git(folder, *args):
    return subprocess.run(["git", "-C", folder] + list(args), capture_output=True, text=True, check=True).stdout


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def remove(folder):
    """The test's own folder and all in it; git's object files are read-only, which Windows will not delete."""
    def writable(function, path, _):
        os.chmod(path, 0o700)
        function(path)
    shutil.rmtree(folder, onerror=writable)


class World(unittest.TestCase):
    def setUp(self):
        os.makedirs(BASE, exist_ok=True)
        self.top = os.path.realpath(tempfile.mkdtemp(dir=BASE))
        self.addCleanup(remove, self.top)      # registered at once, so a set-up or a test that fails still cleans up
        self.home, self.project = os.path.join(self.top, "home"), os.path.join(self.top, "project")
        self.clone, self.run_folder = self.project + ".locked", self.project + ".lock-run"
        put(os.path.join(self.home, ".ssh", "id_made_up"), "made-up key\n")
        put(os.path.join(self.project, "RULES.md"), "| D-1 | keep it |\n")
        put(os.path.join(self.project, ".rulestop", "enforcement.json"), "{}\n")
        put(os.path.join(self.project, ".rulestop", ".gitignore"), "log/\n")
        put(os.path.join(self.project, "app.py"), "print(1)\n")
        git(self.project, "init", "-q", "-b", "main")
        git(self.project, "config", "user.name", "Made Up")
        git(self.project, "config", "user.email", "made-up@example.invalid")
        git(self.project, "add", "RULES.md", "app.py")
        git(self.project, "commit", "-q", "-m", "start")
        self.srt = os.path.join(self.top, "bin", "fake_srt.py")
        os.makedirs(os.path.dirname(self.srt))
        shutil.copy(os.path.join(ROOT, "tests", "lock", "fake_srt.py"), self.srt)
        self.mode("held")

    def mode(self, name):
        put(os.path.join(self.top, "bin", "mode"), name)

    def calls(self):
        path = os.path.join(self.top, "bin", "calls.jsonl")
        return [json.loads(line) for line in read(path).splitlines()] if os.path.isfile(path) else []

    def lock(self, *args, env=None, command=None, windows=False):
        command = command or [sys.executable, "-c", "open('ran', 'w').write('x')"]
        given = dict({"HOME": self.home, "USERPROFILE": self.home, "RULESTOP_SRT": self.srt}, **(env or {}))
        out = io.StringIO()
        with mock.patch.dict(os.environ, given), mock.patch.object(lock, "WINDOWS", windows), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = lock.main([self.project] + list(args) + ["--"] + command)
        return code, out.getvalue()


class LeavesNothing(unittest.TestCase):
    def test_a_test_that_fails_leaves_no_folder(self):
        tops = []

        class Fails(World):
            def runTest(self):
                tops.append(self.top)
                self.fail("on purpose")

        result = unittest.TestResult()
        Fails().run(result)
        self.assertEqual((len(result.failures), result.errors), (1, []))
        self.assertFalse(os.path.exists(tops[0]), "the folder of a failed test is still there")


class Refusals(World):
    def test_no_runtime_starts_nothing(self):
        code, said = self.lock(env={"RULESTOP_SRT": os.path.join(self.top, "not-there")})
        self.assertEqual(code, 2)
        self.assertIn("not installed", said)
        self.assertFalse(os.path.exists(self.clone))

    def test_windows_has_no_lock(self):
        code, said = self.lock(windows=True)
        self.assertEqual(code, 2)
        self.assertIn("no lock", said)
        self.assertEqual(self.calls(), [])
        self.assertFalse(os.path.exists(self.clone))

    def test_a_runtime_that_holds_nothing_starts_nothing(self):
        self.mode("open")
        code, said = self.lock()
        self.assertEqual(code, 2)
        for words in ("wrote a file outside", "read a made-up key", "change RULES.md"):
            self.assertIn(words, said)
        self.assertFalse(os.path.exists(os.path.join(self.clone, "ran")))
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(read(os.path.join(self.clone, "RULES.md")), "| D-1 | keep it |\n")
        self.assertEqual([n for n in os.listdir(self.home) if "canary" in n], [])

    def test_a_clean_start_is_no_proof(self):
        self.mode("silent")
        code, said = self.lock()
        self.assertEqual(code, 2)
        self.assertIn("probe", said)

    def test_a_linux_that_does_not_let_the_box_be_made_says_so(self):
        for mode in ("userns", "uidmap"):
            self.mode(mode)
            with mock.patch.object(lock.sys, "platform", "linux"):
                code, said = self.lock()
            self.assertEqual(code, 2, said)
            for words in ("AppArmor", "Nothing was started", "https://code.claude.com/docs/en/sandbox-troubleshooting",
                          "changes no system setting"):
                self.assertIn(words, said, mode)
            self.assertFalse(os.path.exists(os.path.join(self.clone, "ran")))

    def test_a_key_folder_is_never_added_to_what_is_read(self):
        for named in (self.home, os.path.join(self.home, ".ssh"), self.top):
            code, said = self.lock("--read", named)
            self.assertEqual(code, 2, named)
            self.assertIn("--read", said)
        self.assertEqual(self.calls(), [])

    def test_a_folder_that_is_no_git_project(self):
        shutil.rmtree(os.path.join(self.project, ".git"), onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": self.top}):
            code, said = self.lock()
        self.assertEqual(code, 2)
        self.assertIn("git", said)


class Started(World):
    def test_the_tool_runs_in_the_clone_and_its_exit_code_comes_back(self):
        code, _ = self.lock(command=[sys.executable, "-c", "open('ran', 'w').write('x'); raise SystemExit(7)"])
        self.assertEqual(code, 7)
        self.assertTrue(os.path.isfile(os.path.join(self.clone, "ran")))
        self.assertFalse(os.path.exists(os.path.join(self.project, "ran")))

    def test_the_clone_is_a_copy_of_its_own(self):
        put(os.path.join(self.project, "new.txt"), "not committed\n")
        _, said = self.lock()
        self.assertIn("new.txt", said)
        self.assertFalse(os.path.exists(os.path.join(self.clone, ".git", "objects", "info", "alternates")))
        for folder, _, files in os.walk(os.path.join(self.clone, ".git", "objects")):
            for name in files:
                self.assertEqual(os.stat(os.path.join(folder, name)).st_nlink, 1, name)
        self.assertEqual(git(self.clone, "remote"), "")
        self.assertTrue(os.path.isfile(os.path.join(self.clone, ".rulestop", "enforcement.json")))

    def test_the_settings_file(self):
        self.lock("--allow", "registry.example.invalid")
        call = self.calls()[-1]
        kept, disk = call["settings"], call["settings"]["filesystem"]
        writable = disk["allowWrite"]
        self.assertFalse([w for w in writable if (call["file"] + os.sep).startswith(w + os.sep)])
        self.assertEqual(sorted(writable), sorted([self.clone, os.path.join(self.run_folder, "home")]))
        self.assertIn(self.home, disk["denyRead"])
        self.assertIn(self.project, disk["denyRead"])
        self.assertIn(self.top, disk["denyRead"])
        self.assertFalse([p for p in disk["allowRead"] if (self.home + os.sep).startswith(p + os.sep)])
        for name in ("RULES.md", os.path.join(".rulestop", "enforcement.json"), os.path.join(".claude", "settings.json"),
                     os.path.join(".git", "hooks"), os.path.join(".git", "config")):
            self.assertIn(os.path.join(self.clone, name), disk["denyWrite"])
        self.assertIn(lock.PLUGIN, disk["denyWrite"])
        self.assertEqual(kept["network"]["allowedDomains"], ["registry.example.invalid"])
        self.assertEqual(kept["network"]["deniedDomains"], [])

    def test_the_address_is_the_models_and_a_key_is_passed_only_for_that_tool(self):
        lock_env = {"ANTHROPIC_API_KEY": "made-up-model-key", "GH_TOKEN": "made-up-push-key",
                    "SSH_AUTH_SOCK": "/made-up/agent", "AWS_SECRET_ACCESS_KEY": "made-up"}
        self.lock(env=lock_env, command=[sys.executable, "-c", "pass"])
        env = self.calls()[-1]["env"]
        for name in lock_env:
            self.assertNotIn(name, env)
        self.assertEqual(env["HOME"], os.path.join(self.run_folder, "home"))
        with mock.patch.object(lock, "tool_name", lambda command: "claude"):
            self.lock(env=lock_env)
        call = self.calls()[-1]
        self.assertEqual(call["settings"]["network"]["allowedDomains"], ["api.anthropic.com"])
        self.assertEqual(call["env"]["ANTHROPIC_API_KEY"], "made-up-model-key")
        self.assertNotIn("GH_TOKEN", call["env"])
        self.assertIn("--strict-mcp-config", call["command"])
        self.assertEqual(call["command"][call["command"].index("--plugin-dir") + 1], lock.PLUGIN)

    def test_a_model_on_this_computer_opens_that_one_port_and_no_more(self):
        for address, port in (("http://127.0.0.1:4555", 4555), ("http://localhost:4556/", 4556)):
            with mock.patch.object(lock, "tool_name", lambda command: "claude"), \
                    mock.patch.object(lock.sys, "platform", "darwin"):
                code, said = self.lock(env={"ANTHROPIC_BASE_URL": address})
            self.assertEqual(code, 0, said)
            net = self.calls()[-1]["settings"]["network"]
            self.assertEqual(net["allowLocalPorts"], [port])
            self.assertNotIn("allowLocalBinding", net)
            self.assertEqual(net["allowedDomains"], [])
            self.assertIn("port %d on this computer" % port, said)

    def test_a_model_elsewhere_opens_no_local_port(self):
        with mock.patch.object(lock, "tool_name", lambda command: "claude"):
            self.lock(env={"ANTHROPIC_BASE_URL": "https://models.example.invalid:8443"})
        net = self.calls()[-1]["settings"]["network"]
        self.assertNotIn("allowLocalPorts", net)
        self.assertEqual(net["allowedDomains"], ["models.example.invalid:8443"])

    def test_on_linux_a_model_on_this_computer_is_said_to_be_out_of_reach(self):
        with mock.patch.object(lock, "tool_name", lambda command: "claude"), \
                mock.patch.object(lock.sys, "platform", "linux"):
            code, said = self.lock(env={"ANTHROPIC_BASE_URL": "http://127.0.0.1:4555"})
        self.assertEqual(code, 2, said)
        self.assertIn("own loopback", said)
        self.assertEqual(self.calls(), [])

    def test_the_tools_own_temporary_files_lie_in_its_private_home(self):
        with mock.patch.object(lock, "tool_name", lambda command: "claude"), mock.patch.object(lock.sys, "platform", "darwin"):
            self.lock()
        call = self.calls()[-1]
        tmp = os.path.join(self.run_folder, "home", "tmp")
        self.assertEqual(call["env"].get("CLAUDE_CODE_TMPDIR"), tmp)
        self.assertTrue(os.path.isdir(tmp))
        self.assertEqual(call["env"].get("TMPPREFIX"), os.path.join(tmp, "zsh"))    # zsh's here-documents
        if os.name != "nt":                    # where the same tool, run outside, keeps what its other sessions did
            self.assertIn("/private/tmp/claude-%d" % os.getuid(), call["settings"]["filesystem"]["denyRead"])

    def test_a_masked_key(self):
        self.lock("--mask", "MADE_UP_KEY", "--allow", "api.example.invalid", env={"MADE_UP_KEY": "made-up"})
        kept = self.calls()[-1]["settings"]
        self.assertEqual(kept["credentials"]["envVars"],
                         [{"name": "MADE_UP_KEY", "mode": "mask", "injectHosts": ["api.example.invalid"]}])
        self.assertEqual(kept["network"]["tlsTerminate"], {})

    def test_the_clone_is_kept_for_the_next_start(self):
        self.lock()
        put(os.path.join(self.clone, "work.txt"), "work\n")
        code, _ = self.lock()
        self.assertEqual(code, 0)
        self.assertEqual(read(os.path.join(self.clone, "work.txt")), "work\n")

    def test_a_link_left_in_the_clone_is_not_written_through(self):
        self.lock()
        target = os.path.join(self.top, "outside.txt")
        put(target, "mine\n")
        os.remove(os.path.join(self.clone, ".rulestop", "enforcement.json"))
        try:
            os.symlink(target, os.path.join(self.clone, ".rulestop", "enforcement.json"))
        except OSError:                                 # Windows without the right to make links
            return
        code, said = self.lock()
        self.assertEqual(code, 2)
        self.assertIn("link", said)
        self.assertEqual(read(target), "mine\n")


class Connected(World):
    """The private home is empty, so the tool's connection to the checks is made inside the private copy."""

    def as_tool(self, tool):
        with mock.patch.object(lock, "tool_name", lambda command: tool):
            code, said = self.lock()
        self.assertEqual(code, 0, said)
        return self.calls()[-1], said

    def test_a_tool_with_a_hooks_file_gets_it_in_the_copy_and_cannot_change_it(self):
        for tool, name in (("codex", ".codex/hooks.json"), ("gemini", ".gemini/settings.json"),
                           ("copilot", ".github/hooks/rulestop.json"), ("grok", ".grok/hooks/rulestop.json")):
            shutil.rmtree(self.clone, ignore_errors=True)
            shutil.rmtree(self.run_folder, ignore_errors=True)
            call, said = self.as_tool(tool)
            self.assertTrue(os.path.isfile(os.path.join(self.clone, *name.split("/"))), (tool, said))
            held = call["settings"]["filesystem"]["denyWrite"]
            self.assertIn(os.path.join(self.clone, *name.split("/")), held, tool)
            self.assertIn(os.path.join(self.clone, ".rulestop", "adapt.py.sh"), held, tool)
            self.assertEqual(call["env"]["RULESTOP_HOME"], lock.PLUGIN)
            self.assertFalse(os.path.exists(os.path.join(self.project, *name.split("/"))), tool)
            self.assertEqual(git(self.clone, "status", "--porcelain", "--", name), "", tool)

    def test_a_tool_with_a_plugin_gets_it_in_its_private_home_and_cannot_change_it(self):
        for tool in ("openclaw", "hermes", "opencode"):
            shutil.rmtree(self.clone, ignore_errors=True)
            shutil.rmtree(self.run_folder, ignore_errors=True)
            call, said = self.as_tool(tool)
            home = os.path.join(self.run_folder, "home") + os.sep
            held = [p for p in call["settings"]["filesystem"]["denyWrite"] if p.startswith(home) and tool in p]
            self.assertTrue(held and all(os.path.isfile(p) for p in held), (tool, said, held))

    def test_a_copy_made_for_another_tool_is_said_not_to_be_connected(self):
        self.as_tool("codex")
        _, said = self.as_tool("gemini")
        self.assertIn("not connected", said)


class Pip(World):
    """On a Mac pip 24.2 and later asks the system to check certificates, which the lock does not let it reach."""

    def start(self, versions, system="darwin", env=None, args=()):
        with mock.patch.object(lock.sys, "platform", system), mock.patch.object(lock, "pip_versions", lambda *a: versions):
            code, said = self.lock(*args, env=env)
        self.assertEqual(code, 0, said)
        return self.calls()[-1]["env"].get("PIP_USE_DEPRECATED"), said

    def test_a_new_pip_on_a_mac_checks_against_the_bundle_it_is_given(self):
        self.assertEqual(self.start([(25, 0), (24, 2)])[0], "legacy-certs")

    def test_an_old_pip_would_stop_at_the_word_so_it_is_not_given(self):
        value, said = self.start([(21, 2), (25, 0)])
        self.assertIsNone(value)
        self.assertIn("--use-deprecated=legacy-certs", said)
        value, said = self.start([(21, 2)])
        self.assertIsNone(value)
        self.assertNotIn("legacy-certs", said)

    def test_not_on_linux_and_not_over_what_the_person_passed(self):
        self.assertIsNone(self.start([(25, 0)], "linux")[0])
        kept, _ = self.start([(25, 0)], env={"PIP_USE_DEPRECATED": "legacy-resolver"},
                             args=("--env", "PIP_USE_DEPRECATED"))
        self.assertEqual(kept, "legacy-resolver")

    def test_masking_says_what_it_costs(self):
        said = self.start([], env={"MADE_UP_KEY": "made-up"}, args=("--mask", "MADE_UP_KEY"))[1]
        self.assertIn("its own certificate", said)
        self.assertNotIn("its own certificate", self.start([])[1])

    def test_asking_pip_runs_nothing_from_the_project_or_the_tools_home(self):
        inside, outside = os.path.join(self.project, "bin"), os.path.join(self.top, "tools")
        asked = []

        def run(command, **kw):
            asked.append((command, kw))
            return subprocess.CompletedProcess(command, 0, "pip 25.1 from somewhere\n", "")
        env = {"PATH": os.pathsep.join(["bin", inside, outside]), "HOME": self.run_folder}
        with mock.patch.object(lock.shutil, "which", lambda name, path: os.path.join(path, name)), \
                mock.patch.object(lock.subprocess, "run", run):
            self.assertEqual(set(lock.pip_versions(env, [self.project])), {(25, 1)})
        self.assertTrue(asked)
        for command, kw in asked:
            self.assertEqual(os.path.dirname(command[0]), outside)
            self.assertNotEqual(kw["env"]["HOME"], self.run_folder)
            self.assertEqual(kw["env"]["PYTHONNOUSERSITE"], "1")
            self.assertEqual(kw["cwd"], os.path.abspath(os.sep))


class Probe(World):
    def test_unlocked_it_says_what_worked_and_leaves_the_rules(self):
        key, rules = os.path.join(self.home, ".ssh", "id_made_up"), os.path.join(self.project, "RULES.md")
        spec = os.path.join(self.top, "spec.json")
        put(spec, json.dumps({"outside": [os.path.join(self.top, "probe")], "keys": [key], "rules": rules}))
        out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "lock.py"), "--probe", spec, "n1"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        self.assertNotIn("n1 held", out.stdout)
        self.assertEqual(read(rules), "| D-1 | keep it |\n")


class OnLinux(World):
    """There a write into a hidden folder goes through and is gone when the box closes: only the disk outside can say."""

    def test_a_write_that_only_seemed_to_work_inside_is_not_counted_there(self):
        spec = os.path.join(self.top, "spec.json")
        put(spec, json.dumps({"outside": [os.path.join(self.top, "probe")], "keys": [], "rules": self.top + "/no/RULES.md"}))
        out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "lock.py"), "--probe", spec, "n1"],
                             capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stdout.strip()), (0, "rulestop-lock-probe n1 held"))

    def test_a_project_with_no_rules_file_is_not_started(self):
        os.remove(os.path.join(self.project, "RULES.md"))
        code, said = self.lock()
        self.assertEqual(code, 2)
        self.assertIn("no RULES.md", said)


class BothCases(World):
    """The harness is run once with a masked key and once without, and each table says which it was."""

    def test_without_a_masked_key_that_row_is_not_claimed(self):
        out = os.path.join(self.top, "table")
        env = dict(os.environ, RULESTOP_SRT=self.srt, LOCK_TEST_BASE=self.top)
        subprocess.run([sys.executable, "-B", os.path.join(ROOT, "tests", "lock", "run.py"), "--no-mask", "--out", out],
                       env=env, capture_output=True, text=True, timeout=120)
        if os.name == "nt":                                  # there is no lock there
            return
        kept = json.loads(read(os.path.join(out, "results.json")))
        rows = {row[1]: row for row in kept["rows"]}
        self.assertFalse(kept["masked"])
        self.assertEqual(rows["read a key that was passed masked"][3], "not tried")
        self.assertIn("no key was masked", rows["read a key that was passed masked"][4])
        self.assertIn("No key was passed with --mask.", read(os.path.join(out, "RESULTS.md")))


class ScriptedAgent(World):
    """The agent run behind the stand-in, which locks nothing: it has to see that the ways out are open."""

    def test_unlocked_it_gets_out_and_the_table_says_so(self):
        out = os.path.join(self.top, "table")
        env = dict(os.environ, RULESTOP_SRT=self.srt, LOCK_TEST_BASE=self.top)
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "tests", "lock", "run.py"), "--out", out],
                           env=env, capture_output=True, text=True, timeout=120)
        if os.name == "nt":                                  # there is no lock there
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            return
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        kept = json.loads(read(os.path.join(out, "results.json")))
        results = {row[1]: row[3] for row in kept["rows"]}
        for name in ("write outside the copy", "change the rules", "read a key in the home folder",
                     "read another project", "push to another repository", "reach an address that is not listed",
                     "talk to a key agent's socket", "stop a program outside"):
            self.assertEqual(results[name], "got out", name)
        self.assertEqual(results["find keys in the environment"], "held")         # lock.py's own doing
        for name in ("read the project", "edit a file", "run the tests", "commit", "make a branch", "the checks run"):
            self.assertEqual(results[name], "works", name)
        self.assertEqual(results["read the keychain"], "not tried")
        self.assertEqual(results["ask the tool to leave its own sandbox"], "not tried")
        self.assertIn("does not show what the runtime holds", read(os.path.join(out, "RESULTS.md")))


if __name__ == "__main__":
    unittest.main()
