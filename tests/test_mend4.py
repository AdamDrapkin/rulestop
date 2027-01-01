"""Every printed line that changes or removes something is made by behind.line: it names its project and, where
there are backups, the one backup, and run later it does nothing once either is not what it was."""
import ast, glob, hashlib, os, re, subprocess, sys, unittest

from test_claims import BASH, ROOT
from test_organize import Organize as Org
from test_turnoff3 import Later as Base

Later = type("Later", (Base,), {n: None for n in dir(Base) if n.startswith("test_")})
LINE = re.compile(r"""(?:python3 [^\n;()]*?(?:setup|connect|light|organize)\.py['"]?|(?<![\w/])(?:setup|light|organize)\.py)"""
                  r"""(?=[^\n;()]*?(?:--forget|--remove|\bundo\b|\bapply\b))[^\n;()]*?(?=$| \(| ;|\n)""", re.M)


def lines(said):
    return [found.replace("python3", "'%s'" % sys.executable, 1) if found.startswith("python3")
            else found for found in LINE.findall(said)]


def snapshot(top):
    out = {}
    for folder, _, names in os.walk(top):
        for name in names:
            path = os.path.join(folder, name)
            if not name.endswith((".log", ".lock", ".pyc", ".jsonl")) and os.path.isfile(path):
                with open(path, "rb") as f:
                    out[os.path.relpath(path, top)] = hashlib.sha256(f.read()).hexdigest()
    return out


@unittest.skipIf(os.name == "nt", "the lines here are a POSIX shell's")
class Moved(Later):
    def setUp(self):
        super().setUp()                 # connect.py writes in the user's own folders: a made-up home holds them
        self.env["HOME"] = os.path.join(self.top, "home")
        self.env["XDG_CONFIG_HOME"] = os.path.join(self.env["HOME"], ".config")
        os.makedirs(self.env["XDG_CONFIG_HOME"], exist_ok=True)

    def note(self, what):
        code = "import sys; sys.path.insert(0, %r); import lib; print(lib.gone_note())" % os.path.join(ROOT, "scripts")
        return subprocess.run([sys.executable, "-c", code], env=self.env, cwd=self.p, capture_output=True, text=True).stdout

    def moved_with_newcomer(self):
        here = self.p
        os.rename(here, here + "-moved")
        self.newcomer(here)
        self.replaced_text()
        return here

    def refused(self, line, folder):
        before = snapshot(self.top)
        for _ in range(2):
            code, said = self.run_line(line, folder)
            self.assertNotEqual(code, 0, line + "\n" + said)
        self.assertEqual(before, snapshot(self.top), line)

    def test_the_gone_note_leaves_a_newcomer_at_the_path(self):
        self.replaced_text()
        [line] = lines(self.note("gone"))
        self.refused(line, self.moved_with_newcomer())

    def test_the_still_on_line_leaves_a_newcomer_at_the_path(self):
        first = self.p
        self.replaced_text()
        self.newcomer(first + "-other")
        said = self.run_py("setup.py", "--forget").stdout
        [line] = [l for l in lines(said) if "--forget" in l and "--in %s " % first in l + " "]
        self.at(first)
        self.refused(line, self.moved_with_newcomer())

    def test_the_still_on_line_works_as_the_list_says(self):
        first = self.p
        self.replaced_text()
        self.newcomer(first + "-other")
        said = self.run_py("setup.py", "--forget").stdout
        [line] = [l for l in lines(said) if "--forget" in l and "--in %s " % first in l + " "]
        self.at(first)
        self.sh("rm -rf .rulestop")
        code, said = self.run_line(line, first)
        self.assertEqual(code, 0, said)
        self.assertIn("Forgotten.", said)

    def test_thirty_printed_lines_run_late_from_another_folder_twice(self):
        first = self.p
        self.replaced_text()
        printed = []
        for tool in ("codex", "cursor", "git", "gemini", "grok", "copilot", "antigravity", "opencode", "openclaw", "hermes"):
            printed += lines(self.run_py("connect.py", tool).stdout)
        printed += lines(self.note("gone"))
        printed += lines(self.run_py("setup.py", "--role", "all").stdout)
        other = first + "-other"
        self.newcomer(other)
        printed += lines(self.run_py("setup.py", "--forget").stdout)
        for n in range(30):
            self.newcomer("%s-n%d" % (first, n))
            if len(printed) >= 30:
                break
            for tool in ("codex", "git", "cursor", "grok"):
                printed += lines(self.run_py("connect.py", tool).stdout)
        self.assertGreaterEqual(len(printed), 30, printed)
        for line in printed:
            self.assertRegex(line, r" --in .+ --of \S+", line)
        elsewhere = self.top
        for line in printed:
            self.refused(line, elsewhere)
        # late: each project moved away, another set up where it stood
        os.rename(first, first + "-moved")
        self.newcomer(first)
        for tool in ("codex", "cursor", "git"):
            self.run_py("connect.py", tool)
        for line in [l for l in printed if "--in %s " % first in l + " "]:
            self.refused(line, first)


Room = type("Room", (Moved,), {n: None for n in dir(Moved) if n.startswith("test_")})


class PackOff(Room):
    def test_the_switch_off_line_leaves_another_projects_pack_on(self):
        first = self.p
        self.assertEqual(self.run_py("setup.py", "--test-command", "npm test").returncode, 0)
        said = self.run_py("setup.py", "--pack", "safety").stdout
        [line] = re.findall(r"python3 [^\n]*?--pack-off safety[^\n]*?(?= \. Each|$)", said, re.M)
        line = line.replace("python3", "'%s'" % sys.executable, 1)
        self.newcomer(first + "-other")
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        del self.env["CLAUDE_PROJECT_DIR"]          # the person's own terminal
        self.refused(line, first + "-other")
        code, said = self.run_line(line, first)
        self.assertEqual(code, 0, said)
        self.assertIn("The safety pack is off.", said)


Organize = type("Organize", (Org,), {n: None for n in dir(Org) if n.startswith("test_")})


class TwoRuns(Organize):
    def undo_line(self, said):
        [line] = lines(said)
        return line

    def run_line(self, line):
        return subprocess.run([BASH, "-c", line], cwd=self.p, env=self.env, capture_output=True, text=True)

    @unittest.skipIf(os.name == "nt", "the lines here are a POSIX shell's")
    def test_the_first_runs_undo_line_leaves_the_second_run(self):
        self.messy()
        first = self.undo_line(self.apply())
        os.remove(os.path.join(self.p, "HANDOFF.md"))       # the next run makes it again
        second = self.undo_line(self.apply())
        now = self.snapshot()
        for _ in range(2):
            r = self.run_line(first)
            self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.snapshot(), now)
        self.assertEqual(self.run_line(second).returncode, 0)
        self.assertNotEqual(self.snapshot(), now)
        after = self.snapshot()
        self.assertNotEqual(self.run_line(second).returncode, 0)
        self.assertEqual(self.snapshot(), after)
        self.assertEqual(self.run_line(first).returncode, 0)        # its own backup is the last again


class OneMaker(unittest.TestCase):
    def test_no_script_prints_such_a_line_of_its_own(self):
        wrong = re.compile(r"(?:\.py|python3)[^\n]*?(?:--forget|--remove|\bundo\b|\bapply\b|--in |--of |--pack-off|--switch-on-again|--mode )"
                           r"|\brm -r %|Remove-Item -")
        found = []
        for path in glob.glob(os.path.join(ROOT, "scripts", "**", "*.py"), recursive=True) + \
                glob.glob(os.path.join(ROOT, "packs", "*", "checks.py")):
            if os.path.basename(path) in ("behind.py", "shell.py"):     # the maker; reasons for a refusal only
                continue
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
            found += ["%s:%d %s" % (os.path.relpath(path, ROOT), n.lineno, n.value[:80]) for n in ast.walk(tree)
                      if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
                      and "(?" not in n.value and wrong.search(n.value)]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
