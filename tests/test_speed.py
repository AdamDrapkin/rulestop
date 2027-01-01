"""How long a check takes: what an ordinary command does not need is not started or loaded, and a command too long to
read inside the hook's time is the person's to answer at once. Nothing is checked less."""
import json, os, shutil, subprocess, sys, time, unittest

from test_claims import BASH, ROOT, S, Base

ORDINARY = {"command": "ls"}


class HookLine(Base):
    def line(self, name="hooks.json", event="PreToolUse"):
        with open(os.path.join(ROOT, "hooks", name), encoding="utf-8") as f:
            return json.load(f)["hooks"][event][0]["hooks"][0]["command"]

    def stubs(self, **bodies):
        folder = os.path.join(self.top, "bin")
        os.makedirs(folder, exist_ok=True)
        for name, body in bodies.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n%s\n" % body)
            os.chmod(os.path.join(folder, name), 0o755)
        return folder

    def ask(self, folder, command):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "permission_mode": "default", "tool_input": {"command": command}}
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT, PATH=folder + os.pathsep + self.env["PATH"])
        return subprocess.run([BASH, "-c", self.line()], cwd=self.p, env=env, input=json.dumps(d),
                              capture_output=True, text=True, timeout=30)

    @unittest.skipUnless(hasattr(os, "fork"), "no copy is made there")
    def test_a_check_that_hangs_is_given_up_in_time_whatever_it_closed(self):
        folder = os.path.join(self.top, "scripts")
        os.makedirs(folder)
        shutil.copy(os.path.join(ROOT, "scripts", "backstop.py"), folder)
        shutil.copy(os.path.join(ROOT, "scripts", "own_code.py"), folder)
        with open(os.path.join(folder, "guard.py"), "w", encoding="utf-8") as f:
            f.write("import os, time\nos.closerange(3, 30)\ntime.sleep(8)\n# rulestop: whole\n")
        began = time.time()
        r = subprocess.run([sys.executable, "-B", "-c", "import backstop, subprocess\ntry: backstop.check(b'', [], 1)\n"
                            "except subprocess.TimeoutExpired: print('given up')"], cwd=folder, env=self.env,
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout, "given up\n", r.stderr)
        self.assertLess(time.time() - began, 5)

    @unittest.skipIf(os.name == "nt", "the stand-in is a shell script")
    def test_an_ordinary_command_starts_python_once_from_the_line(self):
        count = os.path.join(self.top, "starts")
        folder = self.stubs(python3='echo x >> "%s"\nexec "%s" "$@"' % (count, sys.executable))
        r = self.ask(folder, "ls")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        with open(count) as f:
            self.assertEqual(f.read(), "x\n")

    @unittest.skipIf(os.name == "nt", "the stand-in is a shell script")
    def test_where_python3_cannot_start_python_still_checks(self):
        folder = self.stubs(python3="exit 49", python='exec "%s" "$@"' % sys.executable)
        self.assertIn("Push stopped", self.ask(folder, "git push origin main").stdout)
        r = self.ask(folder, "ls")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    @unittest.skipIf(os.name == "nt", "the stand-in is a shell script")
    def test_where_neither_starts_or_the_check_dies_the_action_is_stopped(self):
        r = self.ask(self.stubs(python3="exit 49", python="exit 49"), "git push origin main")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Python cannot start", r.stderr)
        dies = 'case "$*" in *backstop*) exit 1;; esac\nexec "%s" "$@"' % sys.executable
        self.assertEqual(self.ask(self.stubs(python3=dies, python=dies), "ls").returncode, 2)


class OneInterpreter(Base):
    @unittest.skipIf(os.name == "nt", "Windows has no fork: the check is a second program there")
    def test_the_check_is_not_a_second_python(self):
        copy = os.path.join(self.top, "plugin-copy", "scripts")
        os.makedirs(copy)
        shutil.copy(os.path.join(S, "backstop.py"), copy)
        shutil.copy(os.path.join(S, "own_code.py"), copy)
        with open(os.path.join(copy, "guard.py"), "w") as f:
            f.write("import os, subprocess, sys\nsys.stdout.write(subprocess.check_output("
                    "['ps', '-o', 'command=', '-p', str(os.getpid())]).decode() + sys.stdin.read())\n# rulestop: whole\n")
        r = subprocess.run([sys.executable, "-B", os.path.join(copy, "backstop.py")], input="given", env=self.env,
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("backstop.py", r.stdout)
        self.assertTrue(r.stdout.endswith("given"), r.stdout)


class Loads(Base):
    def test_an_ordinary_command_loads_no_archive_reader(self):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash", "tool_input": ORDINARY}
        r = subprocess.run([sys.executable, "-B", "-X", "importtime", os.path.join(S, "guard.py")], cwd=self.p,
                           env=self.env, input=json.dumps(d), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("tarfile", "zipfile", "datetime"):
            self.assertNotRegex(r.stderr, r"\| +%s\n" % name)

    def test_an_archive_over_the_rules_is_still_refused(self):
        self.sh("mkdir -p in && echo x > in/RULES.md && tar -cf a.tar -C in RULES.md")
        self.assertEqual(self.bash("tar -xf a.tar").returncode, 2)
        self.assertEqual(self.bash("tar -xf a.tar -C in").returncode, 0)

    def bash(self, command):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": command}}
        return self.run_py("guard.py", stdin=json.dumps(d))


class TooLong(Base):
    """2 MB of command took 9 seconds and was let through."""

    def ask(self, command, mode="default"):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "permission_mode": mode, "tool_use_id": "u1", "tool_input": {"command": command}}
        began = time.monotonic()
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "backstop.py")], cwd=self.p, env=self.env,
                           input=json.dumps(d), capture_output=True, text=True, timeout=40)
        took = time.monotonic() - began
        self.assertEqual(r.returncode, 0, r.stderr)
        self.printed = r.stdout
        answer = json.loads(r.stdout).get("hookSpecificOutput", {}) if r.stdout.strip() else {}
        return answer.get("permissionDecision"), answer.get("permissionDecisionReason", ""), took

    def test_two_megabytes_are_asked_about_within_two_seconds(self):
        said, why, took = self.ask("ls;" * 700000)
        self.assertEqual(said, "ask")
        self.assertIn("too long", why)
        self.assertLess(took, 2)

    def test_where_no_person_sees_the_question_it_is_refused(self):
        self.assertEqual(self.ask("ls;" * 700000, "bypassPermissions")[0], "deny")

    def test_what_cannot_be_undone_is_refused_however_long(self):
        for end in ("git push origin main", "rm -rf build", "echo '{}' > .claude/settings.json", "cat ~/.ssh/id_rsa"):
            said, _, took = self.ask("echo aaaa\n" * 200000 + end)
            self.assertEqual(said, "deny", end)
            self.assertLess(took, 2, end)

    def test_a_long_command_of_ordinary_size_is_read(self):
        self.assertIsNone(self.ask("echo hello\n" * 1000)[0])
        self.assertIsNone(self.ask("cat <<'E' > notes.txt\n" + "a line of text\n" * 1000 + "E\n")[0])

    def test_with_nearly_empty_settings_it_is_let_go_unread_and_said(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{}")
        said, _, took = self.ask("echo " + "word " * 400000)
        self.assertIsNone(said)
        self.assertLess(took, 2)
        self.assertIn("nothing in it was checked", self.printed)

    def test_a_project_on_watch_is_not_asked(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            json.dump({"kill": True}, f)
        self.assertIsNone(self.ask("ls;" * 20000)[0])


if __name__ == "__main__":
    unittest.main()
