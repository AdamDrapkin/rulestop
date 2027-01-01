"""The install lines for Codex, Cursor, Antigravity, Gemini CLI, Grok Build, Copilot CLI and a tool with no hooks, taken
from the pages' own words and run as printed: in a fresh empty folder, with a throwaway HOME. Then the hook line each
one wrote is started as the tool would start it, with made-up calls. No tool is started. What this cannot show: that a
real tool loads the file and obeys the answer, its trust or approval step, a clone from GitHub, and the plugin lines
(`codex|copilot|grok plugin ...`), which need those tools."""
import json, os, re, shlex, shutil, subprocess, sys, tempfile, unittest

from test_claims import ROOT, BASH
from test_adapters import FILES, Tools
from test_connect1 import PRE, call

NAMES = {"Codex": "codex", "Grok Build, desktop app": "cursor", "Antigravity": "antigravity", "Gemini CLI": "gemini",
         "Grok Build, terminal": "grok", "Copilot CLI": "copilot", "Any other tool that uses git": "git"}


def page(*where):
    with open(os.path.join(ROOT, *where), encoding="utf-8") as f:
        return f.read()


def section(text, title):
    return text.split("\n## %s\n" % title, 1)[1].split("\n## ", 1)[0]


def blocks(text):
    return [b.strip().split("\n") for b in re.findall(r"^```(?:bash|sh)?\n(.*?)^```", text, re.M | re.S)]


OTHER = page("docs", "other-tools.md")
TRY = page("docs", "try-other-tools.md")


def six_lines():
    return blocks(section(OTHER, "What was tried"))[0]


def git_line():
    return blocks(section(OTHER, "A tool with no hooks"))[0]


def readme_rows():
    """{tool: line} from the front page's table of lines."""
    rows = re.findall(r"^\| ([^|(]+?)(?: \([^|]*\))? \| `(python3 [^`]+)` \|", page("README.md"), re.M)
    return {NAMES[name]: line for name, line in rows if name in NAMES}


class Fresh(Tools, unittest.TestCase):
    """An empty folder and a HOME that holds nothing but the clone, at the place the front page's line puts it."""

    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.home = os.path.join(self.top, "home")
        os.mkdir(self.home)
        clone = os.path.join(self.home, "rulestop")
        try:
            os.symlink(ROOT, clone, target_is_directory=True)
        except OSError:                                 # Windows without the right to make links
            shutil.copytree(ROOT, clone, ignore=shutil.ignore_patterns(".git"))
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("CLAUDE", "GIT_", "RULESTOP", "XDG_")) and k != "EMAIL"}
        self.env.update(HOME=self.home, USERPROFILE=self.home, GIT_CONFIG_NOSYSTEM="1")
        self.fresh("project")

    def fresh(self, name):
        self.p = os.path.join(self.top, name)
        os.mkdir(self.p)

    def identity(self):
        with open(os.path.join(self.home, ".gitconfig"), "w", encoding="utf-8") as f:
            f.write("[user]\n name = t\n email = t@example.invalid\n")

    def printed(self, line, cwd=None, **env):
        """The line as the page prints it; only the placeholder is filled in."""
        line = line.replace("path/to/rulestop", shlex.quote(ROOT.replace("\\", "/")))
        if os.name == "nt":                             # there "python3" may be the shop's stand-in
            line = re.sub(r"(^|&& )python3 ", lambda m: m[1] + shlex.quote(sys.executable.replace("\\", "/")) + " ", line)
        return subprocess.run([BASH, "-c", line], cwd=cwd or self.p, env=dict(self.env, **env), capture_output=True,
                              text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=60)

    def ran(self, line, cwd=None):
        r = self.printed(line, cwd)
        self.assertEqual(r.returncode, 0, line + "\n" + r.stdout + r.stderr)
        return r.stdout

    def hooked(self, tool, cmd):
        """The written hook line, started as the tool would. The reason when refused, None when it passed."""
        with open(os.path.join(self.p, FILES[tool]), encoding="utf-8") as f:
            line = PRE[tool](json.load(f))
        r = subprocess.run([BASH, "-c", line], cwd=self.p, env=self.env, input=json.dumps(call(tool, self.p, cmd)),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        return self.answer(r, tool)

    def guards(self, tool):
        self.assertIn("Push stopped", self.hooked(tool, "git push origin main") or "")
        self.assertIn("may not", self.hooked(tool, "rm -rf .rulestop") or "")
        self.assertIsNone(self.hooked(tool, "ls"))


class Lines(Fresh):
    def test_the_two_pages_print_a_line_for_every_tool(self):
        self.assertEqual([l.split()[-1] for l in six_lines()], ["codex", "cursor", "antigravity", "grok", "copilot"])
        self.assertEqual([l.split()[-1] for l in git_line()], ["git"])
        self.assertEqual(sorted(readme_rows()), sorted(v for v in NAMES.values() if v != "gemini"))
        for tool, line in readme_rows().items():
            self.assertEqual(line, "python3 ~/rulestop/scripts/connect.py " + tool)

    def test_each_line_of_the_page_on_other_tools_runs_in_an_empty_folder_and_checks(self):
        for line in six_lines():
            tool = line.split()[-1]
            with self.subTest(tool):
                self.fresh("page-" + tool)
                self.assertIn("wrote   " + FILES[tool], self.ran(line))
                self.assertTrue(os.path.isfile(os.path.join(self.p, "RULES.md")))
                self.guards(tool)
                self.ran(line + " --remove")
                self.assertFalse(os.path.exists(os.path.join(self.p, FILES[tool])))

    def test_each_line_of_the_front_page_does_the_same(self):
        for tool, line in readme_rows().items():
            if tool == "git":
                continue
            with self.subTest(tool):
                self.fresh("front-" + tool)
                self.assertIn("wrote   " + FILES[tool], self.ran(line))
                self.guards(tool)

    def test_the_line_that_switches_safety_on(self):
        said = blocks(section(OTHER, "What was tried"))[1]
        self.assertEqual(len(said), 1)
        self.ran(six_lines()[0])
        self.assertIsNone(self.hooked("codex", "rm -rf ../elsewhere"))
        self.ran(said[0])
        self.assertIn("safety/delete-outside", self.hooked("codex", "rm -rf ../elsewhere") or "")
        self.assertIsNone(self.hooked("codex", "rm -f notes.txt"))


class NoHooks(Fresh):
    """Git itself is the tool here, so its own commands are the harmful and the ordinary call."""

    def followed(self, line):
        self.identity()
        self.ran("git init -q -b main . && git commit -q --allow-empty -m one && git init -q --bare ../far.git"
                 " && git remote add origin ../far.git")
        self.assertIn("wrote   AGENTS.md", self.ran(line))
        r = self.printed("git push origin main")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Push stopped", r.stdout + r.stderr)
        self.ran("echo hello > notes.txt && git add notes.txt && git commit -q -m notes")
        self.ran(line + " --remove")
        self.ran("git push -q origin main")

    def test_the_line_of_the_page_on_other_tools(self):
        self.followed(git_line()[0])

    def test_the_line_of_the_front_page(self):
        self.followed(readme_rows()["git"])


class TryPage(Fresh):
    def make(self, tool):
        lines = blocks(section(TRY, "1. Make the folder and switch the checks on"))[0]
        self.assertEqual(len(lines), 1)
        return lines[0].replace("TOOL", tool)

    def test_the_first_line_makes_a_folder_that_checks_and_the_report_line_reads_it(self):
        self.identity()
        report = blocks(section(TRY, "4. Read what was really seen"))[0][0]
        for tool in [t for t in FILES if t != "gemini"]:     # its connector stays, no page offers it
            with self.subTest(tool):
                self.p = self.top
                self.assertIn("wrote   " + FILES[tool], self.ran(self.make(tool)))
                self.p = os.path.join(self.home, "rulestop-try-" + tool)
                row = [l for l in TRY.split("\n") if l.startswith("|") and "`%s`" % FILES[tool] in l]
                self.assertEqual(len(row), 1, "the table names the file the line writes")
                self.guards(tool)
                self.assertNotIn("refuse: not seen", self.ran(report.replace("TOOL", tool)))

    def test_the_line_can_be_run_again_after_git_asked_who_you_are(self):
        self.p = self.top
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="user.useConfigOnly", GIT_CONFIG_VALUE_0="true")
        self.assertNotEqual(self.printed(self.make("codex")).returncode, 0)
        self.identity()                                 # what the page says to do, then the same line
        self.assertIn("wrote   .codex/hooks.json", self.ran(self.make("codex")))

    def test_the_undo_line(self):
        self.identity()
        self.p = self.top
        self.ran(self.make("codex"))
        os.mkdir(os.path.join(self.home, ".Trash"))     # a Mac has it; the page says to delete by hand elsewhere
        self.ran(blocks(section(TRY, "Undo"))[0][0].replace("TOOL", "codex"))
        self.assertFalse(os.path.exists(os.path.join(self.home, "rulestop-try-codex")))


class PluginLines(unittest.TestCase):
    """Not run: they need the tool itself. Held: the name they ask for is the one the folder gives."""

    def test_the_name_asked_for_is_the_folders(self):
        rows = [l for l in section(OTHER, "One line to install").split("\n") if "plugin" in l and l.startswith("| ")]
        named = [l for l in rows if l.split("|")[1].strip() in ("Codex", "Copilot CLI")]
        self.assertEqual(len(named), 2)
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            market = json.load(f)
        for row in named:
            for plugin in market["plugins"]:
                self.assertIn("%s@%s`" % (plugin["name"], market["name"]), row)


if __name__ == "__main__":
    unittest.main()
