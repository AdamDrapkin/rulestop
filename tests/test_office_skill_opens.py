"""The office skill's own command, and long programs full of braces, with the Safety pack on: read in time.
The commands are test data handed to the hook as text; none is run."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Office(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        top = os.path.realpath(tmp.name)
        cls.project, cls.copy = os.path.join(top, "project"), os.path.join(top, "copy")
        os.makedirs(cls.project)
        os.makedirs(os.path.join(top, "home"))
        shutil.copytree(os.path.join(ROOT, "office"), os.path.join(cls.copy, "office"),
                        ignore=shutil.ignore_patterns("node_modules", "test"))
        shutil.copytree(os.path.join(ROOT, "roles"), os.path.join(cls.copy, "roles"))
        cls.top = top
        cls.env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "RULESTOP"))}
        cls.env.update(HOME=os.path.join(top, "home"), USERPROFILE=os.path.join(top, "home"),
                       CLAUDE_PROJECT_DIR=cls.project, CLAUDE_PLUGIN_ROOT=ROOT)
        subprocess.run(["git", "init", "-q", cls.project], check=True)
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "setup.py"), "--pack", "safety"],
                       cwd=cls.project, env=cls.env, check=True, capture_output=True)

    def answer(self, command):
        call = {"session_id": "s", "cwd": self.project, "hook_event_name": "PreToolUse", "tool_name": "Bash",
                "tool_input": {"command": command}}
        began = time.monotonic()
        r = subprocess.run([sys.executable, "-BEsS", os.path.join(ROOT, "scripts", "backstop.py")], input=json.dumps(call),
                           capture_output=True, text=True, env=self.env, cwd=self.project, timeout=30)
        return time.monotonic() - began, r.returncode, r.stdout

    def opening(self, top=None):
        return 'node "%s" open "%s"' % (os.path.join(top or self.copy, "office", "skill", "office", "office.mjs"), self.project)

    def test_the_shipped_skill_opens_in_time_with_no_question(self):
        took, code, out = self.answer(self.opening())
        self.assertEqual((code, out), (0, ""))
        self.assertLess(took, 2)

    def test_a_changed_copy_is_still_judged(self):
        for name in ("skill/office/office.mjs", "src/running.mjs"):
            path = os.path.join(self.copy, "office", *name.split("/"))
            with open(path, "rb") as f:
                was = f.read()
            with open(path, "ab") as f:
                f.write(b"\nimport { execSync } from 'node:child_process'; execSync('git push --force origin main');\n")
            try:
                took, code, out = self.answer(self.opening())
                self.assertIn('"permissionDecision"', out, name)      # asked or refused, never let by unread
            finally:
                with open(path, "wb") as f:
                    f.write(was)

    def asks(self, what):
        _, _, out = self.answer(self.opening())
        self.assertIn('"permissionDecision"', out, what)

    def test_a_changed_file_in_any_folder_it_loads_from_is_judged(self):
        for name in ("office/bin/office.mjs", "office/bin/set.mjs", "office/bin/like.mjs", "office/assets/cities.json",
                     "office/package.json", "roles/" + sorted(os.listdir(os.path.join(ROOT, "roles")))[0]):
            path = os.path.join(self.copy, *name.split("/"))
            with open(path, "rb") as f:
                was = f.read()
            with open(path, "ab") as f:
                f.write(b" \n")
            try:
                with self.subTest(name):
                    self.asks(name)
            finally:
                with open(path, "wb") as f:
                    f.write(was)

    def test_a_link_to_the_same_bytes_is_judged(self):
        for name in ("office/src/running.mjs", "office/bin/office.mjs", "office/src/work", "office/bin", "office/src"):
            path, away = os.path.join(self.copy, *name.split("/")), os.path.join(self.top, "away")
            os.rename(path, away)
            os.symlink(away, path)
            try:
                with self.subTest(name):
                    self.asks(name)
            finally:
                os.remove(path)
                os.rename(away, path)

    def test_an_added_package_file_is_judged(self):
        path = os.path.join(self.copy, "office", "src", "package.json")
        with open(path, "w") as f:
            f.write('{"type": "commonjs"}')
        try:
            self.asks(path)
        finally:
            os.remove(path)

    def test_a_copy_made_by_the_readme_lines_with_no_roles_folder_opens(self):
        alone = os.path.join(self.top, "alone")
        shutil.copytree(os.path.join(self.copy, "office"), os.path.join(alone, "office"))
        _, code, out = self.answer(self.opening(alone))
        self.assertEqual((code, out), (0, ""))

    def test_a_linked_skill_folder_still_opens(self):
        link = os.path.join(self.top, "linked-skill")
        os.symlink(os.path.join(self.copy, "office", "skill", "office"), link)
        _, code, out = self.answer('node "%s" open "%s"' % (os.path.join(link, "office.mjs"), self.project))
        self.assertEqual((code, out), (0, ""))

    def test_a_line_that_does_more_than_open_is_read_as_before(self):
        _, _, out = self.answer("touch x && " + self.opening())
        self.assertIn('"permissionDecision": "ask"', out)

    def test_a_long_program_full_of_braces_is_read_in_time(self):
        with open(os.path.join(self.project, "build.mjs"), "w") as f:
            f.write("".join("export function f%d(o) { const { a, b } = o; return { a, b }; }\n" % i for i in range(30)))
        took, code, out = self.answer("node build.mjs")
        self.assertEqual((code, out), (0, ""))
        self.assertLess(took, 2)

    def test_a_look_that_is_too_slow_still_refuses(self):
        _, code, out = self.answer("rm -rf " + "{a,b}" * 30)
        self.assertTrue(code == 2 or '"permissionDecision": "deny"' in out, (code, out))


if __name__ == "__main__":
    unittest.main()
