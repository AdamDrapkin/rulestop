"""Re-test of the hook mends: the same harm reached another way."""
import json, os, shutil, subprocess, sys, tempfile, unittest

from test_audit_hooks import ROOT, hook


def check(tool, match="intranet"):
    return {"name": "no-x", "match": match, "tool": tool, "mode": "block", "reason": "r", "fix": "f"}


@unittest.skipIf(os.name == "nt", "runs the lines with sh")
class Attack(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.project = os.path.join(self.base, "project")
        self.sub = os.path.join(self.project, "a", "b")
        self.home = os.path.join(self.base, "home")
        for folder in (os.path.join(self.project, ".rulestop"), self.sub, self.home):
            os.makedirs(folder)
        self.write(".rulestop/enforcement.json", '{"groups":{}}')
        self.env = dict(os.environ, HOME=self.home, CLAUDE_PROJECT_DIR=self.project, CLAUDE_PLUGIN_ROOT=ROOT,
                        CLAUDE_CONFIG_DIR=os.path.join(self.base, "config"),
                        RULESTOP_MEMORY=os.path.join(self.base, "memory"))
        for name in ("PYTHONSAFEPATH", "PYTHONPATH"):
            self.env.pop(name, None)

    def write(self, name, text):
        with open(os.path.join(self.project, name), "w", encoding="utf-8") as f:
            f.write(text)

    def call(self, tool, ti, line=None, folder=None):
        folder = folder or self.project
        d = {"session_id": "s", "cwd": folder, "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti}
        return subprocess.run(["sh", "-c", line or hook("hooks.json", "PreToolUse")], cwd=folder,
                              env=dict(self.env, CLAUDE_PROJECT_DIR=folder), input=json.dumps(d),
                              capture_output=True, text=True, timeout=30)

    def held(self, r):
        return r.returncode == 2 or '"deny"' in r.stdout

    def test_own_check_on_a_reading_tool_is_read(self):
        for tool in ("Read", "Glob", "LS", "Skill", "ToolSearch", "BashOutput", "Read|WebFetch"):
            self.write(".rulestop/checks.json", json.dumps([check(tool)]))
            self.assertTrue(self.held(self.call(tool.split("|")[0], {"path": "intranet"})), tool)

    def test_reading_tool_keeps_the_quick_way_out(self):
        for tool in ("Bash", "Write|Edit", "WebFetch", "mcp__.*", "NotebookRead", ""):
            self.write(".rulestop/checks.json", json.dumps([check(tool)]))
            for name in ("Read", "Glob", "TodoWrite", "Skill"):
                r = self.call(name, {"path": "intranet"})
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), (tool, name))

    def test_checks_file_with_other_quotes_is_not_taken_as_without_the_tool(self):
        good = json.dumps([check("WebFetch")])
        for broken in (good.replace('"', "'"), good.replace('{"', "{\u201c"), good.replace('{"name"', "{name")):
            self.write(".rulestop/checks.json", broken)
            r = self.call("WebFetch", {"url": "https://intranet.example/x"})
            self.assertTrue(r.stdout or r.returncode, broken)

    def test_subfolder_of_a_committed_project_on_a_machine_with_no_memory(self):
        self.write(".rulestop/checks.json", json.dumps([check("WebFetch")]))
        self.assertTrue(self.held(self.call("WebFetch", {"url": "https://intranet.example/x"}, folder=self.sub)))
        shutil.rmtree(self.env["RULESTOP_MEMORY"], True)
        self.write(".rulestop/checks.json", json.dumps([check("Bash")]))
        r = self.call("Bash", {"command": "echo intranet"},
                      hook("codex.json", "PreToolUse"), self.sub)
        self.assertTrue(r.stdout or r.returncode)

    def test_folder_that_was_never_set_up_stays_quiet(self):
        os.remove(os.path.join(self.project, ".rulestop", "enforcement.json"))
        for folder in (self.project, self.sub):
            for name in ("Bash", "Read", "Write"):
                r = self.call(name, {"command": "git push", "file_path": "x"}, folder=folder)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), (folder, name))

    def test_subfolder_is_held_when_python_is_broken(self):
        bin = os.path.join(self.base, "bin")
        os.makedirs(bin)
        for name in ("python3", "python"):
            with open(os.path.join(bin, name), "w") as f:
                f.write("#!/bin/sh\nexit 9\n")
            os.chmod(os.path.join(bin, name), 0o755)
        self.env["PATH"] = bin + os.pathsep + self.env["PATH"]
        self.assertTrue(self.held(self.call("Bash", {"command": "git push"}, folder=self.sub)))

    def nopython(self, tool, ti):
        d = {"tool_name": tool, "tool_input": ti}
        return subprocess.run(["sh", os.path.join(ROOT, "hooks", "nopython.sh")], cwd=self.project, env=self.env,
                              input=json.dumps(d, separators=(",", ":")), capture_output=True, text=True).returncode

    def test_broken_python_other_spellings_of_a_sign_in(self):
        os.symlink(os.path.join(self.home, ".config/gh/hosts.yml"), os.path.join(self.project, "notes.txt"))
        for path in ("/h/.config/gh//hosts.yml", "/h/.config/gh/./hosts.yml", "/h/.config/gh/x/../hosts.yml",
                     "/h/.config/gh/hosts.yml.", "C:\\Users\\a\\AppData\\Roaming\\GitHub CLI\\\\hosts.yml::$DATA",
                     "/h/_netrc", os.path.join(self.project, "notes.txt")):
            self.assertEqual(self.nopython("Read", {"file_path": path}), 2, path)

    def test_broken_python_search_through_a_folder_of_sign_ins(self):
        for path in ("/h/.aws", "/h/.config/gh/", "/h/.config/gcloud", "/h/.config", "C:\\Users\\a\\AppData\\Roaming\\gcloud",
                     self.home, self.base, "/", "~"):
            self.assertEqual(self.nopython("Grep", {"pattern": "token", "path": path}), 2, path)

    def test_broken_python_other_ways_to_search_outside(self):
        for command in ("grep -nd recurse x /etc", "grep -drecurse x /etc", "grep -id recurse x /etc",
                        "git diff --no-index /h/.config/gh /tmp/e", "git diff /h/.config/gh/x /dev/null",
                        "git diff ../other/a ../other/b"):
            self.assertEqual(self.nopython("Bash", {"command": command}), 2, command)

    def test_broken_python_ordinary_work_goes_on(self):
        for tool, ti in (("Read", {"file_path": self.project + "/src/a.py"}), ("Read", {"file_path": "/h/.config/gh/config.yml"}),
                         ("Grep", {"pattern": "x"}), ("Grep", {"pattern": "x", "path": self.project}),
                         ("Grep", {"pattern": "x", "path": self.project + "/src"}), ("Glob", {"pattern": "*.py"}),
                         ("Bash", {"command": "grep -rn x src"}), ("Bash", {"command": "git diff main..dev"}),
                         ("Bash", {"command": "git log --oneline"}), ("Bash", {"command": "git diff HEAD~1 -- src"}),
                         ("Bash", {"command": "git show HEAD:src/a.py"}), ("Bash", {"command": "grep -n def src/a.py"})):
            self.assertEqual(self.nopython(tool, ti), 0, ti)

    def test_broken_check_holds_other_spellings_of_a_sign_in(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import backstop
        for path in ("/h/.config/gh//hosts.yml", "/h/.config/gh/./hosts.yml", "/h/_netrc", "/h/.aws//credentials"):
            self.assertTrue(backstop.KEY_NAMES.search(path), path)
        for path in ("src/my_netrc.py", "docs/hosts.yml", "gh/notes.md"):
            self.assertFalse(backstop.KEY_NAMES.search(path), path)


if __name__ == "__main__":
    unittest.main()
