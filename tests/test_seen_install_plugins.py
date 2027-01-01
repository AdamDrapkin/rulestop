"""The install lines of Claude Code, the plugin tools, OpenClaw, OpenCode and Hermes, taken from the pages' own text
and run as printed in an empty folder with a made-up home. The tools themselves are stand-ins: a `claude` that lays
out what `claude plugin install` would, and programs that only write down how they were called. So this shows what the
printed lines and our programs do, not what a real tool does with them. No network: the public address is replaced by
this copy of the code, and `path/to/rulestop` by a clone of it."""
import glob, json, os, re, shutil, subprocess, sys, tempfile, unittest

from test_claims import BASH, ROOT

URL = "https://github.com/AdamDrapkin/rulestop.git"
OWN = ("openclaw", "hermes", "opencode")
TOOLS = ("claude", "codex", "copilot", "grok") + OWN


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def section(page, title):
    return page.split("\n## %s\n" % title, 1)[1].split("\n## ", 1)[0]


def blocks(text):
    return [b.strip() for b in re.findall(r"^```[a-z]*\n(.*?)^```", text, re.S | re.M)]


def install_blocks(title):
    return blocks(section(read("docs", "install.md"), title))


def one_line_table():
    rows = re.findall(r"^\| ([^|]+?) \| `([^`]+)`[^|]*\|$", section(read("docs", "other-tools.md"), "One line to install"), re.M)
    return dict(rows)


# the stand-in for `claude`: the layout docs/install.md counts on, filled from the marketplace and plugin files
CLAUDE = r'''
import json, os, shutil, sys
source_of_url, url = SOURCE, URL
folder = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
kept = os.path.join(folder, "plugins", "marketplaces.json")
load = lambda p: json.load(open(p, encoding="utf-8"))
a = sys.argv[1:]
def lay(name, market):
    source = load(kept)[market]
    listed = load(os.path.join(source, ".claude-plugin", "marketplace.json"))
    entry = [p for p in listed["plugins"] if p["name"] == name][0]
    made = os.path.join(source, entry["source"])
    version = load(os.path.join(made, ".claude-plugin", "plugin.json"))["version"]
    into = os.path.join(folder, "plugins", "cache", market, name, version)
    shutil.copytree(made, into, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    with open(os.path.join(folder, "plugins", "installed_plugins.json"), "w") as f:
        json.dump({"version": 2, "plugins": {name + "@" + market: [{"installPath": into}]}}, f)
if a[:3] == ["plugin", "marketplace", "add"] and len(a) == 4:
    source = source_of_url if a[3] == url else os.path.abspath(a[3])
    market = load(os.path.join(source, ".claude-plugin", "marketplace.json"))["name"]
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    json.dump({market: source}, open(kept, "w"))
elif a[:3] == ["plugin", "marketplace", "update"] and len(a) == 4:
    load(kept)[a[3]]
elif a[:2] in (["plugin", "install"], ["plugin", "update"]) and len(a) == 3:
    lay(*a[2].split("@"))
else:
    sys.exit("stand-in claude: not a line it knows: %r" % a)
'''

OPENCLAW = r'''
if sys.argv[1:] == ["plugins", "inspect", "rulestop", "--runtime", "--json"]:
    print(json.dumps({"plugin": {"id": "rulestop", "status": "loaded", "error": None},
                      "typedHooks": [{"name": "before_tool_call"}]}))
'''


class Fresh(unittest.TestCase):
    """An empty folder, a home of its own and the stand-ins first on PATH."""

    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.home, self.p, self.bin = (os.path.join(self.top, n) for n in ("home", "project", "bin"))
        for folder in (self.home, self.p, self.bin):
            os.mkdir(folder)
        self.code = os.path.join(self.top, "cloned", "rulestop")
        r = subprocess.run(["git", "clone", "-q", ROOT, self.code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.called = os.path.join(self.top, "called")
        for tool in TOOLS:
            self.stand_in(tool, {"claude": "SOURCE, URL = %r, %r\n%s" % (self.code, URL, CLAUDE),
                                 "openclaw": OPENCLAW}.get(tool, ""))
        drop = ("CLAUDE", "OPENCLAW", "HERMES", "XDG", "RULESTOP", "OPENCODE")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
        self.env.update(HOME=self.home, USERPROFILE=self.home, GIT_CONFIG_GLOBAL=os.devnull, PYTHONDONTWRITEBYTECODE="1",
                        PATH=self.bin + os.pathsep + self.env["PATH"])

    def stand_in(self, tool, body):
        program = os.path.join(self.bin, tool + "_stand_in.py")
        with open(program, "w", encoding="utf-8") as f:
            f.write("import json, sys\nwith open(%r, 'a') as f:\n    f.write(json.dumps([%r] + sys.argv[1:]) + '\\n')\n%s"
                    % (self.called, tool, body))
        with open(os.path.join(self.bin, tool), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\nexec '%s' -B '%s' \"$@\"\n" % (sys.executable, program))
        os.chmod(os.path.join(self.bin, tool), 0o755)

    def calls(self):
        try:
            with open(self.called, encoding="utf-8") as f:
                return [json.loads(line) for line in f]
        except FileNotFoundError:
            return []

    def run_line(self, line, cwd=None, fails=False):
        line = line.replace("path/to/rulestop", self.code)
        r = subprocess.run([BASH, "-e", "-c", line], cwd=cwd or self.p, env=self.env, capture_output=True, text=True,
                           encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode != 0, fails, "%s\n%s%s" % (line, r.stdout, r.stderr))
        return r.stdout + r.stderr

    def git_init(self):
        self.run_line("git init -q -b main && git -c user.name=t -c user.email=t@example.invalid"
                      " commit -q --allow-empty -m one")

    def tree(self, folder):
        return sorted(os.path.relpath(os.path.join(d, n), folder) for d, _, names in os.walk(folder) for n in names)


@unittest.skipIf(os.name == "nt", "the stand-ins are shell scripts")
class ClaudeCode(Fresh):
    def push_refused(self, plugin):
        """The plugin's own hook line, run as Claude Code runs it: True when a push is refused."""
        with open(os.path.join(plugin, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        given = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                 "tool_input": {"command": "git push origin main"}}
        r = subprocess.run([BASH, "-c", line], cwd=self.p, input=json.dumps(given), capture_output=True, text=True,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=plugin), timeout=60)
        return r.returncode == 2 or '"deny"' in r.stdout

    def installed(self):
        return glob.glob(os.path.join(self.home, ".claude", "plugins", "cache", "rulestop", "rulestop", "*"))[0]

    def follow(self):
        (install,), (switch_on,), (packs,) = (install_blocks(t) for t in (
            "3. Install the plugin", "4. Switch it on in the project", "Switch a pack on"))
        update, after = install_blocks("Update")
        for check in re.findall(r"`(\w+ --version)`", section(read("docs", "install.md"), "2. Check what is there")):
            # the page takes the first Python that answers: "python" stands in only where there is no "python3"
            self.run_line("python3 --version || python --version" if check == "python --version" else check)
        self.git_init()
        self.run_line(install)
        said = self.run_line(switch_on)
        listed = self.run_line(packs)                    # the pack is switched on, set both ways and switched off again
        self.assertIn("money", listed)
        return said, update, after

    def test_the_page_from_top_to_bottom(self):
        said, update, after = self.follow()
        self.assertTrue(os.path.isfile(os.path.join(self.p, "RULES.md")))
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["test_command"], "npm test")
        self.assertIn("Before a merge, this has to pass: npm test", said)
        self.assertTrue(glob.glob(os.path.join(self.home, ".claude", "rulestop", "*.json")))
        self.assertTrue(self.push_refused(self.installed()))
        self.run_line(update)
        self.assertIn("Installed: as a Claude Code plugin", self.run_line(after))

    def test_without_a_test_command_it_says_merges_are_not_tested(self):
        install, = install_blocks("3. Install the plugin")
        switch_on, = install_blocks("4. Switch it on in the project")
        self.git_init()
        self.run_line(install)
        self.assertIn("merges are not tested", self.run_line(switch_on.replace(' --test-command "npm test"', "")))

    def test_the_front_page_lines_and_the_skill_it_names(self):
        front = section(read("README.md"), "Add it to your project")
        install = blocks(front)[1]
        self.assertEqual([install], install_blocks("3. Install the plugin"))
        self.git_init()
        self.run_line(install)
        self.assertFalse(self.push_refused(self.installed()))     # "Until you do, nothing is checked there"
        self.assertIn("/rulestop:setup-rules", front)
        self.assertTrue(os.path.isfile(os.path.join(self.installed(), "skills", "setup-rules", "SKILL.md")))
        where = [b for b in blocks(front) if b.startswith("R=")][0]
        self.assertIn("doctor.py", front)
        self.assertIn("Installed: as a Claude Code plugin", self.run_line(where + '\npython3 "$R/scripts/doctor.py"'))

    def test_the_page_it_asks_the_agent_to_read_is_this_one(self):
        named = re.search(r"[Rr]ead (~/\S+) and follow it", read("README.md")).group(1)
        self.assertEqual(named, "~/rulestop/docs/install.md")


@unittest.skipIf(os.name == "nt", "the stand-ins are shell scripts")
class PluginLines(Fresh):
    def test_the_claude_line_of_the_table_in_an_empty_folder(self):
        self.run_line(one_line_table()["Claude Code"])
        self.assertTrue(glob.glob(os.path.join(self.home, ".claude", "plugins", "cache", "rulestop", "rulestop", "*")))

    def test_the_other_plugin_lines_name_what_the_files_name(self):
        """Codex, Copilot and Grok: only the words handed to the tool can be shown here."""
        market = json.loads(read(".claude-plugin", "marketplace.json"))
        self.assertEqual([p["name"] for p in market["plugins"]], ["rulestop"])
        self.assertEqual(market["name"], "rulestop")
        self.assertEqual(json.loads(read(".claude-plugin", "plugin.json"))["name"], "rulestop")
        table = one_line_table()
        for tool in ("Codex", "Copilot CLI", "Grok Build"):
            self.run_line(table[tool])
        self.assertEqual(self.calls(), [
            ["codex", "plugin", "marketplace", "add", self.code], ["codex", "plugin", "add", "rulestop@rulestop"],
            ["copilot", "plugin", "marketplace", "add", self.code], ["copilot", "plugin", "install", "rulestop@rulestop"],
            ["grok", "plugin", "install", self.code, "--trust"]])


@unittest.skipIf(os.name == "nt", "the stand-ins are shell scripts")
class Connected(Fresh):
    """OpenClaw, Hermes Agent and OpenCode: every place a page gives their line."""
    NAMES = {"openclaw": "OpenClaw", "hermes": "Hermes Agent", "opencode": "OpenCode"}

    def written(self, tool):
        """What the connection wrote in the person's home: (python, script, the projects)."""
        if tool == "openclaw":
            with open(os.path.join(self.home, ".openclaw", "openclaw.json"), encoding="utf-8") as f:
                data = json.load(f)["plugins"]
            self.assertEqual(data["load"]["paths"], [os.path.join(self.code, "openclaw")])
            said = data["entries"]["rulestop"]["config"]
        else:
            folder = {"hermes": (".hermes",), "opencode": (".config", "opencode")}[tool]
            into = os.path.join(self.home, *folder, "plugins", "rulestop")
            with open(os.path.join(into, "settings.json"), encoding="utf-8") as f:
                said = json.load(f)
            source = os.path.join(self.code, tool)
            for name in os.listdir(source):
                if name.endswith((".py", ".js", ".yaml", ".json")):
                    self.assertTrue(os.path.isfile(os.path.join(into, name)), name)
        return said["python"], said["script"], said["projects"]

    def refused(self, tool, cmd):
        python, script, _ = self.written(tool)
        given = {"sessionId": "s1", "cwd": self.p, "toolName": {"openclaw": "exec", "hermes": "terminal",
                 "opencode": "bash"}[tool], "params": {"command": cmd}}
        r = subprocess.run([python, "-B", script, tool, "pre", "--project", self.p], input=json.dumps(given), cwd=self.p,
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return "stopped:" in r.stdout

    def line_of(self, tool, page):
        if page == "table":
            return one_line_table()[self.NAMES[tool]]
        if page == "section":
            return blocks(section(read("docs", "other-tools.md"), self.NAMES[tool]))[0]
        row = re.search(r"^\| %s \| `([^`]+)` \|" % self.NAMES[tool], read("README.md"), re.M)
        return row.group(1)

    def check(self, tool, page):
        if tool == "hermes":                              # "Start Hermes once before this, so that its folder is there"
            os.mkdir(os.path.join(self.home, ".hermes"))
        if page == "front":
            clone = blocks(section(read("README.md"), "Add it to your project"))
            clone = [b for b in clone if b.startswith("git clone")][0]
            self.assertIn(URL[:-len(".git")], clone)
            self.run_line(clone.replace(URL[:-len(".git")], ROOT))
            self.code = os.path.join(self.home, "rulestop")
        line = self.line_of(tool, page)
        self.run_line(line)                               # an empty folder: no git, never set up
        self.assertTrue(os.path.isfile(os.path.join(self.p, "RULES.md")))
        self.assertEqual(self.written(tool)[2], [self.p])
        self.assertTrue(self.refused(tool, "git push origin main"))
        self.assertFalse(self.refused(tool, "ls"))
        doctor = self.run_line("python3 %s/scripts/doctor.py" % self.code).lower()
        self.assertIn(tool, doctor)
        self.assertEqual([c for c in self.calls() if c[0] != "openclaw"], [])
        self.run_line(line + " --remove")
        kept = [n for n in self.tree(self.home) if "rulestop" in n and not n.startswith(("rulestop/", ".claude/"))]
        self.assertEqual(kept, [], "left in the home folder")

    def test_openclaw_table(self):
        self.check("openclaw", "table")

    def test_openclaw_section(self):
        self.check("openclaw", "section")

    def test_openclaw_front_page(self):
        self.check("openclaw", "front")

    def test_hermes_table_and_section(self):
        self.assertEqual(self.line_of("hermes", "table"), self.line_of("hermes", "section"))
        self.check("hermes", "section")

    def test_hermes_front_page(self):
        self.check("hermes", "front")

    def test_hermes_never_started(self):
        said = self.run_line(self.line_of("hermes", "section"), fails=True)
        self.assertIn("start Hermes once", said)
        self.assertEqual(self.tree(self.p), [])

    def test_opencode_table_and_section(self):
        self.assertEqual(self.line_of("opencode", "table"), self.line_of("opencode", "section"))
        self.check("opencode", "section")

    def test_opencode_front_page(self):
        self.check("opencode", "front")

    def test_no_file_in_the_project_names_this_computer(self):
        os.mkdir(os.path.join(self.home, ".hermes"))
        for tool in OWN:
            self.run_line(self.line_of(tool, "section"))
        for name in self.tree(self.p):
            if not name.startswith(os.path.join(".rulestop", "state")):
                with open(os.path.join(self.p, name), encoding="utf-8", errors="replace") as f:
                    self.assertNotIn(self.top, f.read(), name)

    def test_a_moved_project_is_not_checked_until_the_line_is_run_again_and_the_page_says_so(self):
        """What connect.py writes holds the project's full path, outside the project."""
        os.mkdir(os.path.join(self.home, ".hermes"))
        for tool in OWN:
            self.run_line(self.line_of(tool, "section"))
        old, self.p = self.p, os.path.join(self.top, "moved")
        os.rename(old, self.p)
        for tool in OWN:
            with self.subTest(tool):
                python, script, projects = self.written(tool)
                self.assertEqual(projects, [old])
                given = {"sessionId": "s1", "cwd": self.p, "toolName": "bash" if tool == "opencode" else
                         "exec" if tool == "openclaw" else "terminal", "params": {"command": "git push origin main"}}
                r = subprocess.run([python, "-B", script, tool, "pre", "--project", projects[0]], cwd=self.p,
                                   input=json.dumps(given), env=self.env, capture_output=True, text=True, timeout=60)
                self.assertNotIn("stopped:", r.stdout)            # the first listed folder is gone
                said = section(read("docs", "other-tools.md"), self.NAMES[tool])
                self.assertIn("After you move or rename the project, run the line again", said)
                self.run_line(self.line_of(tool, "section"))
                self.assertIn(self.p, self.written(tool)[2])
                self.assertTrue(self.refused(tool, "git push origin main"))

    def test_the_git_row(self):
        self.git_init()
        self.run_line(one_line_table()["Any other tool that uses git"])
        with open(os.path.join(self.p, "AGENTS.md"), encoding="utf-8") as f:
            self.assertIn("rulestop", f.read().lower())


if __name__ == "__main__":
    unittest.main()
