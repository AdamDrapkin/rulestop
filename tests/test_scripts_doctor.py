"""doctor.py answers --help, refuses a word it does not know, and names broken settings in its short answer."""
import os, re, subprocess, unittest

from test_claims import Base, ROOT


class Doctor(Base):
    def test_help(self):
        r = self.run_py("doctor.py", "--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("It changes nothing", r.stdout)
        self.assertNotIn("Version:", r.stdout)

    def test_a_wrong_word(self):
        r = self.run_py("doctor.py", "nonsense")
        self.assertEqual(r.returncode, 2)
        self.assertIn("'nonsense'", r.stdout)

    def test_connecting_with_broken_settings_says_so(self):
        self.put(os.path.join(self.p, ".rulestop", "enforcement.json"), "broken")
        r = self.run_py("connect.py", "codex")
        self.assertIn("Settings: .rulestop/enforcement.json cannot be read", r.stdout)


class TypedAsPrinted(Base):
    """Every command the doctor prints runs from the project folder, word for word."""

    def printed(self, text, script):
        found = re.findall(r'(python3 "[^"]*/"%s(?: [a-z]+)?)' % re.escape(script), text)
        self.assertTrue(found, "no command for %s in:\n%s" % (script, text))
        return found[0]

    def typed(self, command):
        return subprocess.run(command, shell=True, cwd=self.p, env=self.env, capture_output=True, text=True, timeout=60)

    def test_a_tool_this_computer_is_not_connected_for(self):
        self.run_py("connect.py", "codex")
        os.remove(os.path.join(self.p, ".rulestop", "state", "connect-here"))
        line = [x for x in self.run_py("doctor.py").stdout.splitlines() if x.startswith("Other tool: codex")][0]
        r = self.typed(self.printed(line, "connect.py"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("this computer is not connected", self.run_py("doctor.py").stdout)

    def test_a_git_hook_that_is_gone(self):
        self.run_py("connect.py", "git")
        hook = os.path.join(self.p, ".git", "hooks", "pre-push")
        os.remove(hook)
        line = [x for x in self.run_py("doctor.py").stdout.splitlines() if "tool with no adapter" in x][0]
        r = self.typed(self.printed(line, "connect.py"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(hook))

    def test_the_line_for_another_tool(self):
        out = self.run_py("setup.py").stdout
        r = self.typed(self.printed(out, "connect.py"))
        self.assertNotIn("No such file", r.stdout + r.stderr)

    def test_no_line_names_a_program_without_its_folder(self):
        with open(os.path.join(ROOT, "scripts", "doctor.py"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(re.findall(r'(?:Run: |run |with another tool, )(?:scripts/)?[a-z_]+\.py[^"]*', text), [])


if __name__ == "__main__":
    unittest.main()
