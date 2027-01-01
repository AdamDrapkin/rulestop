"""Safe behaviour of the helper scripts. Each test asserts one.
Every file and folder here is made up, in a temporary folder."""
import json, os, shutil, subprocess, sys, tempfile, unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


class Project(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.project = os.path.join(self.top, "project")
        os.makedirs(os.path.join(self.project, ".rulestop"))
        self.put(".rulestop/enforcement.json", '{"groups": {}, "default": "block"}')
        self.put("RULES.md", "| id | rule | who | source | said | backing | check |\n|---|---|---|---|---|---|---|\n")
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.project, RULESTOP_MEMORY=os.path.join(self.top, "memory"),
                        PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("CLAUDECODE", None)      # the person's own terminal, where a test stands in for them

    def put(self, name, text):
        with open(os.path.join(self.project, name), "w", encoding="utf-8") as f:
            f.write(text)

    def run_script(self, script, *args, stdin=""):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, script)] + list(args), cwd=self.project,
                              env=self.env, input=stdin, capture_output=True, text=True, timeout=60)


class OwnCheckTrial(Project):
    def test_trying_a_new_check_leaves_the_named_file_as_it_was(self):
        precious = os.path.join(self.top, "precious.txt")
        with open(precious, "w", encoding="utf-8") as f:
            f.write("IMPORTANT ORIGINAL\n")
        entry = {"name": "keep-notes", "never": "delete", "mode": "block", "files": precious,
                 "reason": "keep it", "fix": "leave it"}
        self.run_script("setup.py", "--add-check", json.dumps(entry), "--add-rule", "never delete it")
        with open(precious, encoding="utf-8") as f:
            self.assertEqual(f.read(), "IMPORTANT ORIGINAL\n")


class OwnCheckTrialPaths(Project):
    """"files" may be a full path inside the project; one that leads outside is refused. Nothing outside is written."""

    def add(self, files):
        entry = {"name": "keep-notes", "never": "delete", "mode": "block", "files": files, "reason": "keep it",
                 "fix": "leave it"}
        return self.run_script("setup.py", "--add-check", json.dumps(entry))

    def outside(self):
        os.makedirs(os.path.join(self.top, "elsewhere"), exist_ok=True)
        path = os.path.join(self.top, "elsewhere", "precious.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("IMPORTANT ORIGINAL\n")
        return path

    def untouched(self, path):
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "IMPORTANT ORIGINAL\n")
        self.assertEqual(os.listdir(os.path.dirname(path)), ["precious.txt"])

    def test_ordinary_names_are_taken_and_the_real_files_stay(self):
        os.makedirs(os.path.join(self.project, "docs", "sub"))
        self.put("notes.txt", "mine\n")
        self.put("docs/a.md", "mine\n")
        full = os.path.join(self.project, "notes.txt")
        for files in ("notes.txt", "./notes.txt", "docs/", "docs", "docs/*.md", "docs/sub/../a.md", "later.txt",
                      full, os.path.join(self.project, "docs"), os.path.join(self.project, "docs") + "/",
                      os.path.join(self.project, "docs", "*.md")):
            with self.subTest(files=files):
                if os.path.exists(os.path.join(self.project, ".rulestop", "checks.json")):
                    os.remove(os.path.join(self.project, ".rulestop", "checks.json"))
                said = self.add(files)
                self.assertEqual(said.returncode, 0, said.stdout + said.stderr)
                self.assertIn("Written: check keep-notes", said.stdout)
        for name in ("notes.txt", "docs/a.md"):
            with open(os.path.join(self.project, name), encoding="utf-8") as f:
                self.assertEqual(f.read(), "mine\n")
        self.assertEqual(sorted(os.listdir(os.path.join(self.project, "docs"))), ["a.md", "sub"])

    def test_a_path_that_leads_outside_is_refused_and_nothing_is_written_there(self):
        precious = self.outside()
        os.symlink(precious, os.path.join(self.project, "link.txt"))
        os.symlink(os.path.dirname(precious), os.path.join(self.project, "linked"))
        for files in ("../elsewhere/precious.txt", "docs/../../elsewhere/precious.txt", "link.txt",
                      "linked/precious.txt", "linked/", "linked/*.txt", ".."):
            with self.subTest(files=files):
                said = self.add(files)
                self.assertEqual(said.returncode, 1, said.stdout + said.stderr)
                self.assertIn("outside the project", said.stdout)
                self.untouched(precious)

    def test_a_slash_in_front_is_read_inside_the_project_and_nothing_outside_is_touched(self):
        precious = self.outside()
        said = self.add(precious)                     # by the one reading: this name under the project's top folder
        self.assertEqual(said.returncode, 0, said.stdout + said.stderr)
        self.assertIn("look at the spelling", said.stdout)
        self.untouched(precious)


class Prove(Project):
    def test_the_test_command_of_prove_is_checked_like_any_shell_line(self):
        line = 'python3 "%s" a.py --test "git push origin main"' % os.path.join(SCRIPTS, "prove.py")
        said = self.run_script("guard.py", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": line},
             "cwd": self.project, "session_id": "s1"}))
        self.assertIn('"deny"', said.stdout)


class ProveCommandForms(Project):
    def said(self, line):
        return self.run_script("guard.py", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": line},
             "cwd": self.project, "session_id": "s1"})).stdout

    def test_every_way_of_writing_it_is_read(self):
        prove = os.path.join(SCRIPTS, "prove.py")
        push = '"git push origin main"'
        for line in ('python3 %s a.py --test=%s' % (prove, push), 'python %s a.py --test %s' % (prove, push),
                     'py -3 %s a.py --test %s' % (prove, push), 'python3.12 %s --test %s a.py' % (prove, push),
                     'uv run %s a.py --test %s' % (prove, push), 'uv run python %s a.py --test=%s' % (prove, push),
                     'cd . && python3 -X utf8 %s a.py --minutes 1 --test %s' % (prove, push),
                     'python3 %s a.py --test true --test %s' % (prove, push),
                     'python3 -m prove a.py --test %s' % push,
                     'python3 -mprove a.py --test %s' % push, 'python3 -Bmprove a.py --test=%s' % push,
                     'python3 prov?.py a.py --test %s' % push, 'python3 %s a.py --test %s' % (prove[:-4] + "*.py", push),
                     'python3 pro[v]e.py a.py --test %s' % push, 'python3 prov{e,}.py a.py --test %s' % push):
            with self.subTest(line=line):
                self.assertIn('"deny"', self.said(line))

    def test_ordinary_lines_are_let_through(self):
        prove = os.path.join(SCRIPTS, "prove.py")
        for line in ('python3 %s a.py --test "python3 -m pytest -q"' % prove,
                     'python3 %s a.py --test="python3 -m unittest"' % prove,
                     'py -3 %s a.py --test "npm test" --minutes 2' % prove,
                     'python3 %s a.py --test "cd tests && python3 -m pytest"' % prove,
                     'python3 %s --seen' % prove, 'python3 %s --seen --test "git push origin main"' % prove,
                     'echo "prove.py --test \'git push origin main\'"', 'cat %s' % prove,
                     'grep -n -- --test %s' % prove, 'python3 myprove.py --test "git push origin main"',
                     'python3 other.py --test="git push origin main"', 'python3 %s --help' % prove):
            with self.subTest(line=line):
                self.assertNotIn('"deny"', self.said(line))

    def test_prove_takes_no_shortened_option_that_the_checks_would_not_know(self):
        said = self.run_script("prove.py", "a.py", "--tes", "true")
        self.assertEqual(said.returncode, 2)
        self.assertIn("unrecognized arguments", said.stderr)


class HandoverName(Project):
    def test_a_handover_file_setting_cannot_leave_the_project(self):
        self.put(".rulestop/packs.json", '{"handover": {"on": true, "handover_file": "../outside.md"}}')
        self.run_script("handover.py", "new")
        self.assertFalse(os.path.exists(os.path.join(self.top, "outside.md")))


class HandoverSetting(Project):
    def setting(self, value, pack="handover", key="handover_file"):
        self.put(".rulestop/packs.json", json.dumps({pack: {"on": True, key: value}}))

    def outside(self):
        os.makedirs(os.path.join(self.top, "elsewhere"), exist_ok=True)
        path = os.path.join(self.top, "elsewhere", "other.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("<!-- rulestop handover -->\n## Next step\nSECRET OF ANOTHER PROJECT\n")
        return path

    def test_a_setting_that_leads_outside_falls_back_and_says_so(self):
        other = self.outside()
        with open(other, encoding="utf-8") as f:
            before = f.read()
        os.symlink(other, os.path.join(self.project, "link.md"))
        os.symlink(os.path.dirname(other), os.path.join(self.project, "linked"))
        for value in ("../elsewhere/other.md", other, "link.md", "linked/other.md", "docs/../../elsewhere/other.md",
                      "../elsewhere/new.md", "linked/new.md", "..", "."):
            with self.subTest(value=value):
                self.setting(value)
                said = self.run_script("handover.py", "new")
                self.assertIn("leads outside this project", said.stdout, said.stderr)
                self.assertIn("HANDOVER.md", said.stdout)
                for command in (("check",), ("list",)):
                    self.assertNotIn("SECRET", self.run_script("handover.py", *command).stdout)
        with open(other, encoding="utf-8") as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(os.listdir(os.path.dirname(other)), ["other.md"])

    def test_at_session_start_the_other_handover_is_not_read(self):
        self.outside()
        self.put(".rulestop/packs.json", json.dumps(
            {"handover": {"on": True, "give_at_start": True, "handover_file": "../elsewhere/other.md"}}))
        said = self.run_script("handover.py", "start", stdin='{"source": "startup"}').stdout
        self.assertNotIn("SECRET", said)
        self.assertIn("leads outside this project", json.loads(said)["systemMessage"])

    def test_ordinary_settings_are_used_as_written(self):
        os.makedirs(os.path.join(self.project, "notes"))
        os.makedirs(os.path.join(self.project, "docs"))
        os.symlink("notes", os.path.join(self.project, "same"))
        for value, made in (("HANDOVER.md", "HANDOVER.md"), ("HANDOFF.md", "HANDOFF.md"), ("notes/h.md", "notes/h.md"),
                            ("./a.md", "a.md"), ("docs/../b.md", "b.md"), ("..c.md", "..c.md"),
                            (os.path.join(self.project, "d.md"), "d.md"), ("my handover.md", "my handover.md"),
                            ("same/e.md", "notes/e.md"), ("", "HANDOVER.md"), ("  notes/f.md  ", "notes/f.md")):
            with self.subTest(value=value):
                if os.path.exists(os.path.join(self.project, made)):
                    os.remove(os.path.join(self.project, made))
                self.setting(value)
                said = self.run_script("handover.py", "new")
                self.assertNotIn("outside", said.stdout)
                self.assertTrue(os.path.isfile(os.path.join(self.project, made)), said.stdout + said.stderr)

    def test_the_questions_file_of_door_cannot_leave_the_project(self):
        code = ("import sys; sys.path[:0] = [%r, %r]; import checks\n"
                "for v in sys.argv[1:]: print(checks.questions_file({'questions_file': v}))"
                % (SCRIPTS, os.path.join(os.path.dirname(SCRIPTS), "packs", "door")))
        other = self.outside()
        os.symlink(other, os.path.join(self.project, "q.md"))
        out = ["../elsewhere/other.md", other, "q.md"]
        ok = ["QUESTIONS.md", "notes/ask.md", "./ask.md", os.path.join(self.project, "ask.md")]
        said = subprocess.run([sys.executable, "-c", code] + out + ok, env=self.env, capture_output=True, text=True,
                              timeout=60, cwd=self.project)
        self.assertEqual(said.stdout.split("\n")[:-1], ["QUESTIONS.md"] * 3 + ok, said.stderr)


if __name__ == "__main__":
    unittest.main()
