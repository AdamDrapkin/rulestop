"""Ways round the checks found on 2026-12-23. Commands are test data handed to the check."""
import json, os, shutil, subprocess, sys, unittest

from test_claims import Base, ROOT, S


class Safe(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class DollarQuotes(Safe):
    def test_the_string_does_not_hide_the_rest_of_the_line(self):
        for cmd in (r"rm -rf ~/Documents $'x\'y'", r"rm -rf ~/Documents; echo $'a\'b'",
                    r"git commit -qm $'don\'t lose it' && git reset --hard", r"printf $'it\'s\n'; git checkout -- .",
                    r"echo $'a\'b'; cat id_ed25519", r"bash -c $'echo a\nrm -rf ~/Documents'"):
            self.sh("echo x > a.txt && git add a.txt && printf '%s\\n' '-----BEGIN OPENSSH PRIVATE KEY-----' made-up > id_ed25519")
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))

    def test_a_line_that_cannot_be_read_with_such_a_word_is_refused(self):
        for cmd in ('rm -rf ~/Documents "', 'git reset --hard "', "npm publish '"):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "cannot be read")

    def test_ordinary_lines_pass(self):
        for cmd in (r"echo $'a\'b'; ls", r"printf $'it\'s\n'", "echo \"it costs $'\"; ls", "echo 'unfinished"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))


class Subfolder(Safe):
    def setUp(self):
        super().setUp()
        for name in ("sub", os.path.join("..", "beside"), os.path.join("inner", "deep")):
            os.makedirs(os.path.join(self.p, name), exist_ok=True)
        self.rule(self.p, "outer.txt")

    def rule(self, project, name):
        with open(os.path.join(project, name), "w") as f:
            f.write("kept\n")
        with open(os.path.join(project, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "keep", "files": name, "never": "delete", "reason": "r.", "fix": "f.", "mode": "block"}], f)

    def at(self, folder, tool, ti, script="guard.py"):
        env, was = dict(self.env, CLAUDE_PROJECT_DIR=folder), self.env
        self.env = env
        try:
            return self.run_py(script, "--event", "pre", stdin=json.dumps(
                {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": folder, "tool_name": tool, "tool_input": ti}))
        finally:
            self.env = was

    def said(self, folder, cmd, script="guard.py"):
        return self.at(folder, "Bash", {"command": cmd}, script)

    def test_a_session_in_a_subfolder_has_the_checks(self):
        sub = os.path.join(self.p, "sub")
        for script in ("guard.py", "backstop.py"):
            for cmd in ("git push --force origin main", "rm -rf ~/Documents", "rm ../outer.txt"):
                with self.subTest(cmd, script=script):
                    r = self.said(sub, cmd, script)
                    self.assertNotEqual((r.returncode, r.stdout), (0, ""), "passed")
        r = self.said(sub, "ls; rm -rf ../build")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_a_path_is_judged_by_its_own_project(self):
        beside = os.path.join(self.top, "beside")
        packs = os.path.join(self.p, ".rulestop", "packs.json")
        self.assertRefused(self.at(beside, "Write", {"file_path": packs, "content": "{}"}))
        self.assertRefused(self.said(beside, "git -C %s push --force" % self.p), "force")
        self.assertRefused(self.said(beside, "cd %s && git push --force" % self.p), "force")
        for cmd in ("git -C %s status" % self.p, "cat %s/outer.txt; rm -rf build" % self.p, "git push --force"):
            with self.subTest(cmd):
                self.assertAllowed(self.said(beside, cmd))

    def test_a_project_inside_another_keeps_its_own(self):
        inner = os.path.join(self.p, "inner")
        self.env, was = dict(self.env, CLAUDE_PROJECT_DIR=inner), self.env
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.env = was
        self.rule(inner, "inner.txt")
        deep = os.path.join(inner, "deep")
        self.assertRefused(self.said(deep, "rm ../inner.txt"), "keep")
        self.assertAllowed(self.said(deep, "rm -rf ~/Documents"))                 # Safety is on outside only
        self.assertRefused(self.said(self.p, "rm inner/inner.txt"), "keep")
        self.assertAllowed(self.said(self.p, "rm -rf inner/deep"))


class Connected(Safe):
    def setUp(self):
        super().setUp()
        for name, text in (("contracts/a.txt", "terms\n"), ("signed/s.txt", "signed\n")):
            os.makedirs(os.path.join(self.p, os.path.dirname(name)), exist_ok=True)
            with open(os.path.join(self.p, name), "w") as f:
                f.write(text)
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "keep", "files": "contracts/", "never": "delete", "reason": "r.", "fix": "f.", "mode": "block"},
                       {"name": "signed", "files": "signed/", "never": "edit", "reason": "r.", "fix": "f.", "mode": "block"}], f)

    def test_a_tool_not_known_to_read_may_not_name_a_guarded_path(self):
        packs = os.path.join(self.p, ".rulestop", "packs.json")
        for tool in ("mcp__filesystem__update_file", "mcp__fs__save_file", "mcp__fs__put_file", "mcp__fs__copy_file",
                     "mcp__fs__upload_file", "mcp__fs__flush_file"):
            with self.subTest(tool):
                self.assertRefused(self.hook(tool, {"path": packs, "content": "{}"}), "rule checks")
        for tool, ti in (("mcp__fs__read_file", {"path": packs}), ("mcp__fs__get_file_info", {"path": packs}),
                         ("mcp__fs__save_file", {"path": "notes.txt", "content": "hello"}),
                         ("mcp__slack__send_message", {"channel": "C1", "text": "I read RULES.md today"})):
            with self.subTest(tool, ti=ti):
                self.assertAllowed(self.hook(tool, ti))

    def test_never_delete_and_never_edit_hold_for_these_tools(self):
        for tool, ti in (("mcp__filesystem__write_file", {"path": "contracts/a.txt", "content": ""}),
                         ("mcp__fs__save_file", {"path": "contracts/a.txt", "content": ""}),
                         ("mcp__fs__save_file", {"path": "signed/s.txt", "content": "new"}),
                         ("mcp__fs__put_file", {"path": "signed/s.txt", "content": "new"}),
                         ("mcp__drive__upload_file", {"path": "signed/s.txt"})):
            with self.subTest(tool, ti=ti):
                self.assertRefused(self.hook(tool, ti))
        for tool, ti in (("mcp__fs__save_file", {"path": "contracts/new.txt", "content": ""}),
                         ("mcp__fs__save_file", {"path": "contracts/a.txt", "content": "terms and more"}),
                         ("mcp__fs__copy_file", {"source": "signed/s.txt", "destination": "copy.txt"}),
                         ("mcp__fs__read_file", {"path": "signed/s.txt"})):
            with self.subTest(tool, ti=ti):
                self.assertAllowed(self.hook(tool, ti))


class ConnectedCommand(Safe):
    def test_a_command_in_a_connected_call_is_read_as_a_shell_line(self):
        for tool, ti in (("mcp__iterm__write_to_terminal", {"command": "rm -rf ~/Documents"}),
                         ("mcp__shell__send_command", {"command": "git push --force"}),
                         ("mcp__ide__create_terminal", {"command": "rm -rf .rulestop"}),
                         ("mcp__db__update_process", {"input": "rm -rf ~/Documents\n"}),
                         ("mcp__terminal__run_in_terminal", {"command": "git push --force"})):
            with self.subTest(tool):
                self.assertRefused(self.hook(tool, ti))

    def test_an_ordinary_call_passes(self):
        self.assertNotEqual(self.hook("mcp__terminal__run_in_terminal", {"command": "ls"}).returncode, 2)
        self.assertAllowed(self.hook("mcp__shell__send_command", {"command": "ls"}))
        self.assertAllowed(self.hook("mcp__db__update_note", {"input": "Explain what rm -rf ~/Documents does."}))


if __name__ == "__main__":
    unittest.main()
