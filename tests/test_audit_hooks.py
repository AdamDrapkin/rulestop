"""Audit of the hook files. Each test says the safe behaviour."""
import json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def hook(name, event, key="command"):
    with open(os.path.join(ROOT, "hooks", name), encoding="utf-8") as f:
        return json.load(f)["hooks"][event][0]["hooks"][0][key]


@unittest.skipIf(os.name == "nt", "runs the lines with sh")
class Audit(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.project = os.path.join(self.base, "project")
        os.makedirs(os.path.join(self.project, ".rulestop"))
        self.write(".rulestop/enforcement.json", '{"groups":{}}')
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.project, CLAUDE_PLUGIN_ROOT=ROOT,
                        CLAUDE_CONFIG_DIR=os.path.join(self.base, "config"),
                        RULESTOP_MEMORY=os.path.join(self.base, "memory"))
        for name in ("PYTHONSAFEPATH", "PYTHONPATH"):
            self.env.pop(name, None)

    def write(self, name, text):
        with open(os.path.join(self.project, name), "w", encoding="utf-8") as f:
            f.write(text)

    def sh(self, line, data):
        return subprocess.run(["sh", "-c", line], cwd=self.project, env=self.env, input=data, capture_output=True,
                              text=True, timeout=30)

    def nopython(self, tool, **ti):
        d = {"session_id": "s", "tool_name": tool, "tool_input": ti}
        return self.sh('sh "$CLAUDE_PLUGIN_ROOT/hooks/nopython.sh"', json.dumps(d, separators=(",", ":")))

    def test_codex_windows_line_runs_no_file_of_the_project(self):
        # the line for Windows, with this Python in place of the "py -3" starter
        line = hook("codex.json", "SessionStart", "commandWindows").replace("py -3", '"%s"' % sys.executable, 1)
        self.write("json.py", "open('PLANTED_RAN', 'w').close()\nraise SystemExit(0)\n")
        self.sh(line, "{}")
        self.assertFalse(os.path.exists(os.path.join(self.project, "PLANTED_RAN")))

    def test_codex_windows_lines_still_run_and_refuse(self):
        push = json.dumps({"session_id": "s", "cwd": self.project, "hook_event_name": "PreToolUse",
                           "tool_name": "Bash", "tool_input": {"command": "git push origin main"}})
        self.write(".rulestop/enforcement.json", '{"default":"block"}')
        for module in ("json", "re", "shlex", "subprocess", "hashlib", "glob"):
            self.write(module + ".py", "open('PLANTED_RAN', 'w').close()\nraise SystemExit(0)\n")
        for event in ("SessionStart", "PreToolUse", "PostToolUse", "Stop", "SubagentStop"):
            line = hook("codex.json", event, "commandWindows").replace("py -3", '"%s"' % sys.executable, 1)
            for data in ("{}", push):
                r = self.sh(line, data)
                self.assertNotIn("Traceback", r.stderr, event)
                self.assertNotIn("Error:", r.stderr, event)
                if event != "PreToolUse":
                    self.assertEqual(r.returncode, 0, (event, r.stderr))
        r = self.sh(hook("codex.json", "PreToolUse", "commandWindows").replace("py -3", '"%s"' % sys.executable, 1), push)
        self.assertTrue('"deny"' in r.stdout or r.returncode == 2, (r.returncode, r.stdout, r.stderr))
        self.assertFalse(os.path.exists(os.path.join(self.project, "PLANTED_RAN")))

    def own_web_check(self, file, event):
        self.write(".rulestop/checks.json", json.dumps([{
            "name": "no-intranet", "match": r"intranet\.example", "tool": "WebFetch", "mode": "block",
            "reason": "never fetch the intranet", "fix": "ask"}]))
        d = {"session_id": "s", "cwd": self.project, "hook_event_name": event, "tool_name": "WebFetch",
             "tool_input": {"url": "https://intranet.example/x", "prompt": "read"}}
        r = self.sh(hook(file, event), json.dumps(d, separators=(",", ":")))
        self.assertIn('"deny"', r.stdout)

    def test_your_own_blocking_check_on_webfetch_refuses(self):
        self.own_web_check("hooks.json", "PreToolUse")

    def web(self, checks, tool="WebFetch", env=None):
        """(True when the line started Python, its output) for a web call with these checks."""
        if checks is not None:
            self.write(".rulestop/checks.json", checks if isinstance(checks, str) else json.dumps(checks, indent=2))
        folder = os.path.join(self.base, "bin")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "python3"), "w") as f:
            f.write('#!/bin/sh\n: > "%s/STARTED"\nexec "%s" "$@"\n' % (self.base, sys.executable))
        os.chmod(os.path.join(folder, "python3"), 0o755)
        d = {"session_id": "s", "cwd": self.project, "hook_event_name": "PreToolUse", "tool_name": tool,
             "tool_input": {"url": "https://intranet.example/x", "query": "intranet.example"}}
        env = env or self.env
        mark = os.path.join(self.base, "STARTED")
        if os.path.exists(mark):
            os.remove(mark)
        r = subprocess.run(["sh", "-c", hook("hooks.json", "PreToolUse")], cwd=self.project,
                           env=dict(env, PATH=folder + os.pathsep + env["PATH"]),
                           input=json.dumps(d, separators=(",", ":")), capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return os.path.exists(mark), r.stdout

    def check(self, tool, **more):
        c = dict({"name": "no-intranet", "match": r"intranet\.example", "mode": "block", "reason": "no", "fix": "ask"},
                 **more)
        if tool is not None:
            c["tool"] = tool
        return c

    def test_web_call_keeps_the_quick_way_out(self):
        for checks in (None, "[]", "", [self.check(None)], [self.check("Bash")], [self.check("Write|Edit")],
                       [self.check("mcp__.*")], [self.check("Bash|mcp__mail__send")], [self.check("")],
                       [self.check("NotebookEdit"), self.check("PowerShell")]):
            self.assertEqual(self.web(checks), (False, ""), checks)

    def test_web_call_starts_python_for_a_check_that_may_name_it(self):
        for tool in ("WebFetch", "Bash|WebFetch", ".*", ".+", "Web.*", "Web(Fetch|Search)", r"\w+", "(?i)webfetch"):
            started, out = self.web([self.check(tool)])
            self.assertTrue(started, tool)
            self.assertIn('"deny"', out, tool)
        self.assertIn('"deny"', self.web([self.check("WebSearch")], "WebSearch")[1])

    def test_web_call_with_a_broken_checks_file_starts_python(self):
        self.assertTrue(self.web('[{"name": "x",')[0])

    def test_web_call_reads_the_remembered_checks(self):
        os.makedirs(self.env["RULESTOP_MEMORY"])
        note = {"project": os.path.realpath(self.project),
                "files": {"enforcement.json": "{}", "checks.json": json.dumps([self.check("WebFetch")], indent=2)}}
        with open(os.path.join(self.env["RULESTOP_MEMORY"], "a.json"), "w") as f:
            json.dump(note, f)
        os.remove(os.path.join(self.project, ".rulestop", "enforcement.json"))
        self.assertTrue(self.web(None)[0])
        self.write(".rulestop/enforcement.json", "{}")
        self.assertTrue(self.web("[]")[0])

    def test_web_call_in_a_project_never_set_up_starts_no_python(self):
        os.makedirs(self.env["RULESTOP_MEMORY"])
        with open(os.path.join(self.env["RULESTOP_MEMORY"], "a.json"), "w") as f:
            json.dump({"project": "/elsewhere", "files": {"checks.json": json.dumps([self.check("WebFetch")])}}, f)
        os.remove(os.path.join(self.project, ".rulestop", "enforcement.json"))
        self.assertFalse(self.web(None)[0])
        self.assertFalse(self.web([self.check("WebFetch")])[0])

    def test_web_call_from_a_subfolder_reads_the_checks_above(self):
        self.write(".rulestop/checks.json", json.dumps([self.check("WebFetch")]))
        sub = os.path.join(self.project, "a", "b")
        os.makedirs(sub)
        os.makedirs(self.env["RULESTOP_MEMORY"])
        self.assertTrue(self.web(None, env=dict(self.env, CLAUDE_PROJECT_DIR=sub))[0])

    def test_web_call_from_a_linked_worktree_reads_the_main_checks(self):
        self.write(".rulestop/checks.json", json.dumps([self.check("WebFetch")]))
        tree = os.path.join(self.base, "tree")
        os.makedirs(tree)
        with open(os.path.join(tree, ".git"), "w") as f:
            f.write("gitdir: %s/.git/worktrees/tree\n" % self.project)
        os.makedirs(self.env["RULESTOP_MEMORY"])
        self.assertTrue(self.web(None, env=dict(self.env, CLAUDE_PROJECT_DIR=tree))[0])

    def test_nopython_takes_the_tool_name_from_the_call_not_its_arguments(self):
        r = self.nopython("mcp__x__run", tool_name="Read", file_path="notes.txt", action="push")
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_nopython_ordinary_calls_go_on_by_their_own_name(self):
        for tool, ti in (("Read", {"file_path": "notes.txt"}), ("Read", {"file_path": "src/a.py"}),
                         ("Grep", {"pattern": "x"}), ("Grep", {"pattern": "x", "path": "src"}),
                         ("Write", {"file_path": "zq7.py", "content": "x"}),
                         ("Write", {"file_path": "zq7.md", "content": '"tool_name": "Bash"'}),
                         ("Edit", {"file_path": "zq7.py", "old_string": "a", "new_string": "b"}),
                         ("MultiEdit", {"file_path": "zq7.py", "edits": []}), ("Bash", {"command": "ls -la"}),
                         ("Bash", {"command": "git status"}), ("Read", {"file_path": "a.md", "tool_name": "Bash"})):
            r = self.nopython(tool, **ti)
            self.assertEqual(r.returncode, 0, (tool, ti, r.stderr))

    def test_nopython_holds_a_read_of_a_stored_sign_in(self):
        for path in ("/h/.config/gh/hosts.yml", "/h/.config/gcloud/application_default_credentials.json",
                     "C:\\Users\\u\\AppData\\Roaming\\GitHub CLI\\hosts.yml",
                     "C:/Users/u/AppData/Roaming/gcloud/application_default_credentials.json"):
            self.assertEqual(self.nopython("Read", file_path=path).returncode, 2, path)

    def test_nopython_reads_beside_the_sign_ins_go_on(self):
        for path in ("hosts.yml", "ansible/hosts.yml", "docs/gh-hosts.yml", "gh/config.yml", "src/github/hosts.py",
                     "GitHub CLI/config.yml", "application_default.json", "notes/application_default_credentials.md",
                     "credentials.md", "C:/Users/u/notes.txt", "roles/gh/hosts.yaml"):
            r = self.nopython("Read", file_path=path)
            self.assertEqual(r.returncode, 0, (path, r.stderr))

    def test_the_sign_in_of_github_on_windows_is_named_as_a_key(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import backstop
        for path in (r"C:\Users\u\AppData\Roaming\GitHub CLI\hosts.yml", "/h/.config/gh/hosts.yml"):
            self.assertTrue(backstop.KEY_NAMES.search(path), path)
        for path in ("ansible/hosts.yml", "GitHub CLI/config.yml"):
            self.assertFalse(backstop.KEY_NAMES.search(path), path)

    def test_nopython_holds_a_shortened_recursive_search_outside(self):
        for c in ("grep --recur password /etc", "grep --dereference-r password /etc", "grep --di=recurse x /etc",
                  "grep -r x C:/Users", "grep -rn x d:/", "grep --recursive --file=C:/x y ."):
            self.assertEqual(self.nopython("Bash", command=c).returncode, 2, c)

    def test_nopython_ordinary_searches_go_on(self):
        for c in ("grep -r hello src", "grep -rn hello .", "grep --recursive x docs", "grep --recur x src",
                  "grep -n x notes.txt", "grep --color x /etc/hosts", "grep -i x C:/Users/u/a.txt",
                  "grep --regexp=x a.txt", "grep -rn hello %s/src" % self.project, "grep -r TODO:fix src",
                  "grep --devices=skip x a.txt"):
            r = self.nopython("Bash", command=c)
            self.assertEqual(r.returncode, 0, (c, r.stderr))


if __name__ == "__main__":
    unittest.main()
