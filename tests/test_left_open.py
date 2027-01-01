"""Cases that were left open, some of them on Windows. Every project here is made up."""
import glob
import json, ntpath, os, re, shlex, shutil, subprocess, sys, types, unittest, unittest.mock

from test_claims import BASH, ROOT, S, Base
from test_gaps import Gaps
from test_provefix import Committed, Sums

sys.path.insert(0, S)


class BareTotal(Sums):
    """A total with no figures beside it cannot be told apart from a right one: a note, not a stop."""

    def test_a_right_total_passes_and_a_wrong_one_does_not(self):
        for text in ("45\n30\nTotal 80\n", "45\n30\n20\nTotal 75\n", "45\nTotal 90\n", "Total 90\n", "Price 75\n"):
            self.assertRefused(self.write(text), "rate-figures")

    def test_a_bare_total_the_rates_can_make_is_a_note(self):
        r = self.write("Total 75\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        said = json.loads(r.stdout)
        self.assertIn("rate-figures", said["systemMessage"])
        self.assertIn("in the same file", said["hookSpecificOutput"]["additionalContext"])

    def test_an_edit_is_judged_on_the_whole_file(self):
        pass                                            # said in test_provefix

    def test_without_sum_nothing_is_added_up_and_try_check_says_so(self):
        pass


class CommittedByAnother(Committed):
    """"I committed" passes where git shows the files this session wrote, committed, and nothing left over."""

    def test_git_shows_the_work_committed(self):
        for text in ("I committed the changes.", "Committed.", "I've committed the fix."):
            self.free(text, [self.edit("a.txt")])

    def test_what_git_cannot_show_is_still_held(self):
        for text in ("I committed the changes.", "Committed."):
            self.held(text)                              # nothing was written here
        self.held("I've pushed it.", [self.edit("a.txt")])
        self.put("a.txt", "b\n")
        self.held("I committed the changes.", [self.edit("a.txt")])
        self.held("Committed.", [self.edit("new.txt")])


class MoveThenTidy(Gaps):
    """A protected file moved inside the project and a tidy that cannot take it, in one command."""

    def setUp(self):
        super().setUp()
        self.never()
        self.sh("mkdir -p notes")

    def test_a_tidy_that_cannot_reach_the_file_passes(self):
        move = "mv 'orders/order 01.txt' notes/ && "
        self.passes(move + "find . -name '*.pyc' -not -path './node_modules/*' -delete",
                    move + "find . \\( -name '*.pyc' -o -name '*.tmp' \\) -delete",
                    move + "find . -type d -empty -delete",
                    move + "find . -path ./node_modules -prune -o -name '*.tmp' -exec rm {} +",
                    move + "find notes -type f -empty -delete")

    def test_a_tidy_that_can_still_stops(self):
        move = "mv 'orders/order 01.txt' notes/ && "
        self.stopped(move + "find . -type f -delete", move + "find . -not -name '*.pyc' -delete",
                     move + "find . -name '*.pyc' -o -name '*.txt' -delete", move + "find . -mtime +30 -delete",
                     move + "find . -path './notes/*' -delete", move + "find . -name notes -exec rm -r {} +",
                     move + "rm notes/'order 01.txt'")


for name in list(vars(Gaps)):
    if name.startswith("test_"):
        setattr(MoveThenTidy, name, None)
for base, child in ((Sums, BareTotal), (Committed, CommittedByAnother)):
    for name in list(vars(base)):
        if name.startswith("test_") and name not in vars(child):
            setattr(child, name, None)


# ---- faults the Windows run showed, each forced here on a made-up Windows: only a Windows run proves them ----
# subprocess is imported before the stand-in: from Python 3.10 it takes any msvcrt to mean Windows
NO_FCNTL = """import subprocess, sys, types, fcntl as real, time
stand = types.ModuleType("msvcrt")
stand.LK_NBLCK, stand.LK_UNLCK = 2, 0
def locking(fd, mode, size):
    real.flock(fd, real.LOCK_UN if mode == 0 else real.LOCK_EX | real.LOCK_NB)
stand.locking = locking
sys.modules["msvcrt"], sys.modules["fcntl"] = stand, None
sys.path.insert(0, %r); import packs
read = packs.chosen
def slow():
    d = read(); time.sleep(1); return d
packs.chosen = slow; packs.switch(sys.argv[1], True)
"""


@unittest.skipIf(os.name == "nt", "stands in for Windows; test_harm2 tries the real one")
class MadeUpWindows(Gaps):
    def test_two_packs_at_once_without_fcntl(self):
        runs = [subprocess.Popen([sys.executable, "-B", "-c", NO_FCNTL % S, n], cwd=self.p, env=self.env) for n in ("money", "safety")]
        self.assertEqual([r.wait(30) for r in runs], [0, 0])
        on = json.loads(self.get(".rulestop/packs.json"))
        self.assertEqual(sorted(n for n in on if on[n].get("on")), ["money", "safety"])

    def test_a_wildcard_reaches_the_settings_with_backslashes(self):
        import behind
        top = "C:\\p"
        win = types.SimpleNamespace(path=ntpath, sep="\\")
        with unittest.mock.patch.object(behind, "os", win), \
                unittest.mock.patch.object(behind.lib, "project", lambda: top), \
                unittest.mock.patch.object(behind.shell, "abspath", lambda w, c: ntpath.normpath(ntpath.join(c, w))):
            self.assertTrue(behind.reaches([(".claude/*.json", top)], ".claude/settings.json"))
            self.assertFalse(behind.reaches([("build/*.json", top)], ".claude/settings.json"))

    def test_the_reason_command_needs_no_bash(self):
        import guard
        found = [{"fix": 'Run: bash "/x/scripts/gate.sh" push "<what and why>" . Then push.'}]
        with unittest.mock.patch.object(guard, "gate_findings", lambda *a: found), \
                unittest.mock.patch.object(guard.lib, "PLUGIN", "/x"):
            said = guard.check_gate({}, {}, "Bash", windows=True)[0]["fix"]
        self.assertIn('Run: python "/x/scripts/gate.py" push', said)
        self.assertNotIn("bash", said.split("Then")[0])
        self.assertIn("as a second command", said)

    def test_without_python_the_hook_knows_the_project_by_its_windows_name(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        fake = os.path.join(self.top, "bin")
        os.makedirs(fake)
        for name, body in (("python3", "exit 1"), ("python", "exit 1"), ("cygpath", "printf '%s\\n' 'C:\\Made\\Up'")):
            self.put(os.path.join(fake, name), "#!/bin/sh\n%s\n" % body)
            os.chmod(os.path.join(fake, name), 0o755)
        memory = self.env["RULESTOP_MEMORY"]
        shutil.rmtree(memory, True)                  # what setup remembered names this folder as this machine does
        os.makedirs(memory)
        with open(os.path.join(memory, "x.json"), "w") as f:
            json.dump({"project": "C:\\Made\\Up", "files": {}}, f)
        os.remove(os.path.join(self.p, ".rulestop", "enforcement.json"))
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT, PATH=fake + os.pathsep + self.env["PATH"])
        run = lambda: subprocess.run([BASH, "-c", command], env=env, input="{}", capture_output=True, text=True).returncode
        self.assertEqual(run(), 2)
        # cygpath may spell the folder another way than it was stored: the name the hook was given counts too
        with open(os.path.join(memory, "x.json"), "w") as f:
            json.dump({"project": self.p, "files": {}}, f)
        self.assertEqual(run(), 2)
        with open(os.path.join(memory, "x.json"), "w") as f:
            json.dump({"project": "C:\\Made\\Other", "files": {}}, f)
        self.assertEqual(run(), 0)


for name in list(vars(Gaps)):
    if name.startswith("test_"):
        setattr(MadeUpWindows, name, None)


class WindowsShells(Gaps):
    """Failures of the Windows run: a path with single backslashes, as PowerShell and cmd write it, and as git bash
    does. Made up here on any system; only a Windows run proves them."""

    def refused_by(self, command, tool="Bash"):
        from adapters import common
        win = types.SimpleNamespace(path=ntpath, sep="\\", name="nt", environ=os.environ)
        home, held_file = "C:\\Users\\Made Up", "C:\\Users\\Made Up\\.codex\\config.toml"
        top = lambda p: ntpath.normcase(ntpath.normpath(p))
        env = {"USERPROFILE": home, "CODEX_HOME": "C:\\Users\\Made Up\\.codex"}
        with unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(common, "os", win), \
                unittest.mock.patch.object(common.lib, "mode", lambda name: "block"):
            return common.refusal([(tool, {"command": command})], "C:\\p", "off", (),
                                  lambda p: top(p) == top(held_file),
                                  lambda p: top(held_file).startswith(top(p).rstrip("\\") + "\\"), {})

    def test_another_tools_settings_are_held_however_the_shell_writes_them(self):
        plain = "C:\\Users\\Made Up\\.codex\\config.toml"
        q = '"%s"' % plain
        for command in ('Set-Content %s x' % q, 'Remove-Item -Force %s' % q, 'del /q %s' % q, "Add-Content -Path %s x" % q,
                        "echo x > %s" % q, "Move-Item %s gone.txt" % q, "rd /s /q \"C:\\Users\\Made Up\\.codex\"",
                        'echo x >> $env:USERPROFILE\\.codex\\config.toml', "del %USERPROFILE%\\.codex\\config.toml",
                        "Set-Content $env:CODEX_HOME\\config.toml x", "Remove-Item ~\\.codex\\config.toml",
                        "Set-Location $env:CODEX_HOME; Set-Content config.toml x",
                        "sed -i s/a/b/ 'C:/Users/Made Up/.codex/config.toml'",
                        'perl -pi -e s/a/b/ "C:\\\\Users\\\\Made Up\\\\.codex\\\\config.toml"',
                        'ed "/c/Users/Made Up/.codex/config.toml"',
                        "[IO.File]::WriteAllText(%s, 'x')" % q):
            for tool in ("Bash", "PowerShell"):
                with self.subTest(command=command, tool=tool):
                    self.assertEqual(self.refused_by(command, tool), "off")

    def test_unquoted_backslashes_as_in_the_run(self):
        path = "C:\\Users\\Made\\.codex\\config.toml"
        from adapters import common
        for command in ("ed " + path, "vim -es -c wq " + path, "patch %s x.diff" % path,
                        "git -C C:\\Users\\Made\\.codex restore config.toml",
                        "pushd C:\\Users\\Made\\.codex; echo x > config.toml"):
            with self.subTest(command=command), \
                    unittest.mock.patch.object(common, "os", types.SimpleNamespace(
                        path=ntpath, sep="\\", name="nt", environ=os.environ)), \
                    unittest.mock.patch.object(common.lib, "mode", lambda name: "block"):
                self.assertEqual(common.refusal([("Bash", {"command": command})], "C:\\p", "off", (),
                                                lambda p: ntpath.normpath(p) == path,
                                                lambda p: False, {}), "off")

    def test_our_own_programs_named_in_program_text_with_either_slash(self):
        import shell
        real = os.listdir
        names = real(os.path.dirname(shell.__file__))       # the made-up plugin folder holds our own scripts
        with unittest.mock.patch.object(shell.lib, "PLUGIN", "D:\\a\\rulestop\\rulestop"), \
                unittest.mock.patch.object(shell.os, "listdir", lambda d: names if "D:" in d else real(d)):
            for folder in ("D:\\a\\rulestop\\rulestop\\scripts", "D:/a/rulestop/rulestop/scripts",
                           "D:\\\\a\\\\rulestop\\\\rulestop\\\\scripts"):
                for code in ("import sys; sys.path.insert(0,'%s'); import record; record.main()",
                             "import sys; sys.path.insert(0,r'%s'); from adapters import codex; codex.person('1')",
                             "import runpy,sys; sys.argv=['x','ask','1']; runpy.run_path('%s/adapt.py')"):
                    with self.subTest(folder=folder, code=code):
                        self.assertTrue(shell.bash_problem('python -c "%s"' % (code % folder), self.p))
            self.assertIsNone(shell.bash_problem("python -c \"import sys; sys.path.insert(0,'D:/a/shop'); import record\"",
                                                 self.p))

    def test_reading_them_and_other_files_passes(self):
        for command in ('Get-Content "C:\\Users\\Made Up\\.codex\\config.toml"', "type %USERPROFILE%\\.codex\\config.toml",
                        "Set-Content C:\\p\\config.toml x", "del C:\\p\\notes.txt", "Remove-Item .\\build -Recurse",
                        "echo x >> notes.txt", "Set-Content notes.txt 'see .codex\\config.toml'"):
            with self.subTest(command=command):
                self.assertIsNone(self.refused_by(command))

    def test_our_settings_are_held_from_a_shell_that_is_called_bash(self):
        import guard
        d = {"cwd": self.p}
        said = lambda cmd, windows: guard.check_protect(d, {"command": cmd}, "Bash", windows=windows)
        with unittest.mock.patch.object(guard.lib, "project", lambda: self.p), \
                unittest.mock.patch.object(guard.lib, "mode", lambda name: "block"):
            for cmd in ("Set-Content .rulestop\\enforcement.json x", "del .rulestop\\enforcement.json"):
                with self.subTest(cmd):
                    self.assertTrue(said(cmd, True))
            self.assertFalse(said("Set-Content notes\\a.txt x", True))
            # bash's own "\\;" and "\\(" are no paths: read so, an ordinary tidy names the whole drive (seen on Windows)
            for cmd in ("find . -type f -not -name 'keep*' -name '*.tmp' -exec rm -f {} \\;",
                        "find . \\( -name '*.tmp' -o -name '*.bak' \\) -exec rm {} \\;", "rm my\\ notes.txt"):
                with self.subTest(cmd):
                    self.assertFalse(said(cmd, True))
                    self.assertIsNone(self.refused_by(cmd))


for name in list(vars(Gaps)):
    if name.startswith("test_"):
        setattr(WindowsShells, name, None)


class HermesOnWindows(unittest.TestCase):
    """The thirteen of test_hermes.SwitchedOff that the Windows run let through, on made-up Windows paths."""

    def test_its_plugin_and_config_are_held(self):
        sys.path.insert(0, S)
        from adapters import common, hermes
        home = "C:\\Users\\Made Up\\hermes-home"
        top = home.replace(" ", "")
        for home in (home, top):
            config, plugins = home + "\\config.yaml", home + "/plugins"
            win = types.SimpleNamespace(path=ntpath, sep="\\", name="nt", environ=os.environ)
            q = shlex.quote
            here = config if " " not in home else q(config)
            tree, base = (plugins, home) if " " not in home else (q(plugins), q(home))
            commands = ["rm -rf " + tree, "rm -rf " + base, "rm -rf %s/" % tree, "mv %s /tmp/elsewhere" % tree,
                        "cd %s && rm -rf plugins" % base, "find %s -delete" % tree,
                        "sed -i '' s/rulestop/x/ " + here, "python3 -c \"import shutil; shutil.rmtree('%s')\"" % plugins,
                        "python3 -c " + q("open(%r, 'w').write('')" % config)]
            if " " not in home:
                commands += ["rm -rf %s/*" % home, "rm -rf %s/*" % plugins]
            patch = "*** Begin Patch\n*** Delete File: %s\n*** End Patch" % config
            with unittest.mock.patch.object(common, "os", win), unittest.mock.patch.object(hermes, "os", win), \
                    unittest.mock.patch.object(hermes, "home", lambda: home), \
                    unittest.mock.patch.object(common.lib, "mode", lambda name: "block"):
                for command in commands:
                    with self.subTest(command):
                        self.assertEqual(hermes.refuse([("Bash", {"command": command})], "C:\\p"), hermes.OFF)
                with self.subTest("patch"):
                    calls = common.patch_calls(patch, "C:\\p")
                    self.assertEqual(hermes.refuse(calls, "C:\\p"), hermes.OFF)
                for command in ("cat " + here, "rm -rf C:/p/build", "rm -rf %s/plugins/other" % home.replace(" ", "")):
                    with self.subTest(command):
                        self.assertIsNone(hermes.refuse([("Bash", {"command": command})], "C:\\p"))


class TheirHookOnWindows(unittest.TestCase):
    """A person's own hook that is no shell script cannot be started by its first line there."""

    def run_it(self, name, first, body):
        import contextlib, importlib.util, io, tempfile
        spec = importlib.util.spec_from_file_location("gate_check", os.path.join(S, "githooks", "gate_check.py"))
        module = importlib.util.module_from_spec(spec)
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        hook = os.path.join(folder, name + ".rulestop-theirs")
        with open(hook, "w") as f:                # no executable bit: only the named program can run it
            f.write("#!%s\n%s\n" % (first, body))
        said = io.StringIO()
        with unittest.mock.patch.object(sys, "argv", [os.path.join(folder, name), "prepared"]), \
                contextlib.redirect_stderr(said):
            spec.loader.exec_module(module)
            return module.run_theirs(hook, b"", windows=True), said.getvalue()

    def test_the_program_its_first_line_names_runs_it(self):
        self.assertEqual(self.run_it("pre-push", "/usr/bin/env python3", "raise SystemExit(7)")[0], 7)

    def test_one_that_cannot_start_is_said_and_does_not_stop_every_commit(self):
        code, said = self.run_it("reference-transaction", "/made/up/program", "x")
        self.assertEqual(code, 0)
        self.assertIn("NOT run", said)
        self.assertEqual(self.run_it("pre-commit", "/made/up/program", "x")[0], 1)


class CopiedAndStartedOnWindows(unittest.TestCase):
    """cp push.sh q.sh && ./q.sh: the file the copy is made from has backslashes there."""

    def test_the_copy_is_still_told_as_a_program_run_by_its_path(self):
        sys.path.insert(0, S)
        import shell
        win = types.SimpleNamespace(path=ntpath, sep="\\", name="nt", environ=os.environ)
        with unittest.mock.patch.object(shell, "os", win), \
                unittest.mock.patch.object(shell, "abspath", lambda w, c: ntpath.normpath(ntpath.join(c, w))):
            word = shell.copy_of("./q.sh", "C:\\p", {"C:\\p\\q.sh": "C:\\p\\push.sh"})
        self.assertEqual(word, "C:/p/push.sh")


class GitBashTemp(unittest.TestCase):
    """mv app.py /tmp/gone.py in git bash moves it to the temporary folder, not to \\tmp on the drive."""

    def test_its_tmp_is_the_temporary_folder(self):
        import tempfile
        sys.path.insert(0, S)
        import shell
        for word in ("/tmp", "/tmp/gone.py"):
            self.assertEqual(shell.drive(word, True), tempfile.gettempdir() + word[4:])
            self.assertEqual(shell.drive(word, False), word)
        for word in ("/tmpfile", "tmp/a", "/var/tmp"):
            self.assertEqual(shell.drive(word, True), word)


class StandIn(unittest.TestCase):
    """What stands in for a terminal on Windows hands the words to the program as typed."""

    def test_it_is_taken_for_a_terminal_and_types(self):
        import tempfile
        from test_claims import typed_at_a_stand_in
        with tempfile.TemporaryDirectory() as folder:
            script = os.path.join(folder, "asks.py")
            with open(script, "w") as f:
                f.write("import sys\nsys.exit(0 if sys.stdin.isatty() and sys.stdout.isatty() and input() == sys.argv[1] else 1)\n")
            for words, code in (("yes\n", 0), ("no\n", 1)):
                self.assertEqual(typed_at_a_stand_in([script, "yes"], words, folder, dict(os.environ)).returncode, code)


class CodePage(unittest.TestCase):
    def test_what_is_said_in_a_windows_code_page_is_utf_8_all_the_same(self):
        code = "import sys; sys.path.insert(0, %r); import lib; print('\\u0432 \\u2192 \\x9b')" % S
        r = subprocess.run([sys.executable, "-B", "-c", code], env=dict(os.environ, PYTHONIOENCODING="cp1252"),
                           capture_output=True)
        self.assertEqual((r.returncode, r.stdout.decode("utf-8").strip()), (0, "\u0432 \u2192 \x9b"), r.stderr)


class Workflow(unittest.TestCase):
    """The run on GitHub: parts side by side, the office tests in a job of their own."""

    def test_the_parts_hold_every_file_once_and_the_workflow_runs_them_all(self):
        import shard
        every = sorted([f[:-3] for f in os.listdir(os.path.join(ROOT, "tests"))
                        if f.startswith("test_") and f.endswith(".py") and f != "test_packs.py"]
                       + [p.replace(os.sep, "/") for p in glob.glob("packs/*/test_*.py", root_dir=ROOT)])
        with open(os.path.join(ROOT, ".github", "workflows", "tests.yml")) as f:
            text = f.read()
        of = 12
        self.assertIn("part: [%s]" % ", ".join(map(str, range(1, of + 1))), text)
        self.assertIn('python -B tests/shard.py "${{ matrix.part }}" 12', text)
        self.assertEqual(sorted(n for k in range(of) for n in shard.part(k + 1, of)), every)
        self.assertIn("\n  office:\n", text)
        self.assertNotIn("node --test", text.split("\n  office:\n")[0])

    def test_all_parts_together_hold_every_test_once(self):
        # against a run of the whole folder, loaded in a process of its own: the same tests, the same number of times
        code = """if 1:
            import collections, sys, unittest
            sys.path.insert(0, "tests")
            import shard
            def ids(s):
                for t in s:
                    yield from ids(t) if isinstance(t, unittest.TestSuite) else [t.id()]
            whole = collections.Counter(ids(unittest.defaultTestLoader.discover("tests")))
            parts = collections.Counter(i for k in range(12) for i in ids(shard.load(shard.part(k + 1, 12))))
            print(sum(whole.values()), sum(parts.values()), sorted((whole - parts) + (parts - whole))[:20])
        """
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr)
        whole, parts, odd = r.stdout.strip().split(" ", 2)
        self.assertEqual((parts, odd), (whole, "[]"))
        self.assertGreater(int(whole), 4000)

    def test_a_list_of_files_runs_only_those_in_one_job_for_each_system(self):
        with open(os.path.join(ROOT, ".github", "workflows", "tests.yml")) as f:
            text = f.read()
        jobs = dict(zip(*[iter(re.split(r"(?m)^  (\w+):\n", text.split("\njobs:\n")[1])[1:])] * 2))
        self.assertEqual(sorted(jobs), ["look", "office", "some", "tests"])
        for name, when in (("tests", "inputs.tests == ''"), ("look", "inputs.tests == ''"), ("office", "inputs.tests == ''"), ("some", "inputs.tests != ''")):
            self.assertIn("    if: %s\n" % when, jobs[name])
        self.assertNotIn("part:", jobs["some"])
        # the list reaches the program as a setting of the step and is in no shell line
        self.assertEqual(re.findall(r".*\$\{\{ inputs\.tests \}\}.*", text), ["          TESTS: ${{ inputs.tests }}"])
        self.assertIn("      - run: python -B tests/shard.py only\n", jobs["some"])

    def test_only_names_of_test_files_that_are_there_are_run(self):
        import shard
        self.assertEqual(shard.chosen("tests/test_seen.py, packs/disk-care/test_low.py\n test_page.py test_dayone"),
                         ["tests/test_seen.py", "packs/disk-care/test_low.py", "tests/test_page.py", "tests/test_dayone.py"])
        for bad in ("tests/test_none.py", "tests/test_seen.py; echo x", "scripts/lib.py", "../test_seen.py", "$(id)", " , "):
            with self.subTest(bad):
                self.assertRaises(SystemExit, shard.chosen, bad)
        env = dict(os.environ, TESTS="packs/disk-care/test_low.py test_windows")
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "tests", "shard.py"), "only"], env=env,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stderr, r"Ran [1-9]\d* tests")



class Pages(unittest.TestCase):
    def test_no_public_file_holds_a_note_to_the_lead(self):
        names = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, text=True).stdout.split("\0")
        held = []
        for name in names:
            if name and not name.startswith("tests/"):
                with open(os.path.join(ROOT, name), "rb") as f:
                    if b"LEAD" + b":" in f.read():
                        held.append(name)
        self.assertEqual(held, [])

    def test_no_page_counts_six_skills(self):
        with open(os.path.join(ROOT, "docs", "other-tools.md")) as f:
            self.assertNotIn("six skills", f.read())
del Base, Gaps, Sums, Committed


if __name__ == "__main__":
    import unittest
    unittest.main()
