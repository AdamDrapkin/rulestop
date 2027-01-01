"""A printed line that removes something is for one project: run later, or elsewhere, it touches no other's."""
import os, re, shlex, shutil, subprocess, sys, unittest

from test_claims import BASH
from test_forget import Forget as Base

Forget = type("Forget", (Base,), {n: None for n in dir(Base) if n.startswith("test_")})


@unittest.skipIf(os.name == "nt", "the lines here are a POSIX shell's")
class Later(Forget):
    def at(self, folder):
        self.p, self.env["CLAUDE_PROJECT_DIR"] = folder, folder

    def newcomer(self, folder):
        """Another project, set up on its own, under that name."""
        os.makedirs(folder)
        self.at(folder)
        self.sh("git init -q && git commit -q --allow-empty -m base")
        self.assertEqual(self.run_py("setup.py", "--test-command", "npm test").returncode, 0)

    def forget(self):
        said = self.run_py("setup.py", "--forget").stdout
        line = re.search(r"(?m)^To delete it, run: (.+)$", said)
        return said, line and line.group(1)

    def texts(self):
        kept = os.path.join(self.env["RULESTOP_MEMORY"], "kept")
        return sorted(os.path.join(a, n) for a, _, names in os.walk(kept) for n in names)

    def run_line(self, line, folder):
        r = subprocess.run([BASH, "-c", line], cwd=folder, capture_output=True, text=True, env=self.env)
        return r.returncode, r.stdout + r.stderr

    def test_an_old_line_leaves_the_text_of_the_next_forget_of_the_same_folder(self):
        self.replaced_text()
        first = self.forget()[1]
        before = set(self.texts())
        self.assertEqual(self.run_py("setup.py", "--test-command", "npm test").returncode, 0)
        self.replaced_text()
        self.forget()
        new = set(self.texts()) - before
        self.run_line(first, self.p)
        self.assertEqual(new, set(self.texts()))

    def test_an_old_line_leaves_the_text_of_another_project_that_took_the_name(self):
        here = self.p
        self.replaced_text()
        first = self.forget()[1]
        before = set(self.texts())
        os.rename(here, here + "-old")
        self.newcomer(here)
        self.replaced_text()
        self.forget()
        new = set(self.texts()) - before
        self.run_line(first, here)
        self.assertTrue(new)
        self.assertEqual(new, set(self.texts()))

    def test_a_newcomers_line_leaves_the_text_of_the_project_that_moved_away(self):
        here = self.p
        self.replaced_text()
        os.rename(here, here + "-moved")
        self.newcomer(here)
        self.replaced_text()
        line = self.forget()[1]
        self.run_line(line, here)
        self.assertEqual(len(self.texts()), 1)

    def test_a_folder_whose_settings_are_deleted_first_still_gets_its_line(self):
        self.replaced_text()
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        line = self.forget()[1]
        self.assertEqual(self.run_line(line, self.p)[0], 0)
        self.assertEqual(self.texts(), [])

    def removal_lines(self):
        out = {}
        for tool in ("codex", "git"):
            said = self.run_py("connect.py", tool).stdout
            out[tool] = re.search(r"(?m)^To take it out: (python3 .+ --remove.*?)(?: \(.*)?$", said).group(1)
        return {k: v.replace("python3", shlex.quote(sys.executable), 1) for k, v in out.items()}

    def hooks(self, folder):
        return [n for n in (".codex/hooks.json", ".git/hooks/pre-commit") if os.path.exists(os.path.join(folder, n))]

    def test_a_removal_line_refuses_in_another_project(self):
        first = self.p
        lines = self.removal_lines()
        self.newcomer(first + "-other")
        other = self.p
        self.removal_lines()
        had = self.hooks(other)
        self.env.pop("CLAUDE_PROJECT_DIR")
        for line in lines.values():
            code, said = self.run_line(line, other)
            self.assertNotEqual(code, 0, said)
        self.assertEqual(self.hooks(other), had)
        for line in lines.values():
            self.assertEqual(self.run_line(line, first)[0], 0)
        self.assertEqual(self.hooks(first), [])

    def test_a_removal_line_refuses_a_newcomer_under_the_same_name(self):
        here = self.p
        lines = self.removal_lines()
        os.rename(here, here + "-old")
        self.newcomer(here)
        self.removal_lines()
        had = self.hooks(here)
        for line in lines.values():
            self.assertNotEqual(self.run_line(line, here)[0], 0)
        self.assertEqual(self.hooks(here), had)

    def test_the_other_commands_refuse_a_line_for_another_folder(self):
        for script, args in (("setup.py", ("--forget",)), ("setup.py", ("--remove-git-hooks", "--yes")),
                             ("setup.py", ("--remove-roles",)), ("light.py", ("undo", "x")), ("organize.py", ("undo",))):
            with self.subTest(script=script, args=args):
                r = self.run_py(script, *args, "--in", self.p + "-elsewhere")
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("this line is for", r.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.p, ".rulestop", "enforcement.json")))




@unittest.skipIf(os.name == "nt", "the page's lines are for a Unix shell")
class Page(unittest.TestCase):
    def test_the_pages_lines_delete_nothing_while_a_project_is_on(self):
        import tempfile
        root = os.path.join(os.path.dirname(__file__), "..")
        settings = '"${CLAUDE_CONFIG_DIR:-$HOME/.claude}"'          # as the pages' lines name the folder
        for page in ("README.md", os.path.join("docs", "turn-off.md")):
            for moved in (False, True):
                with self.subTest(page, moved=moved), tempfile.TemporaryDirectory() as home:
                    folder = os.path.join(home, "moved" if moved else ".claude")
                    memory = os.path.join(folder, "rulestop")
                    names = ("approved", "copies", "office")
                    for name in names:
                        os.makedirs(os.path.join(memory, name))
                    open(os.path.join(memory, "a.json"), "w").close()
                    with open(os.path.join(root, page), encoding="utf-8") as f:
                        lines = [l for l in f.read().split("\n")
                                 if re.search(r"rm -rf %s/rulestop/\w+$" % re.escape(settings), l)]
                    self.assertEqual(len(lines), 3)
                    env = dict(os.environ, HOME=home)
                    env.pop("CLAUDE_CONFIG_DIR", None)
                    if moved:
                        env["CLAUDE_CONFIG_DIR"] = folder
                    for line in lines:
                        subprocess.run([BASH, "-c", line], env=env, capture_output=True)
                    self.assertEqual(sorted(os.listdir(memory)), ["a.json"] + sorted(names))


if __name__ == "__main__":
    unittest.main()
