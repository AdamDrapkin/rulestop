"""A line that changes something is for the project that printed it: pasted in another one, where the same thing
waits, it changes nothing there and says what to do. Tried with a space, an apostrophe and an umlaut in both paths."""
import hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = {"name": "no-foo", "reason": "foo breaks it", "fix": "use bar", "match": "(^|[;&|\\n]\\s*)foo-run(?=\\s|$)", "mode": "block"}
TOKEN = r"""(?: (?:(?:[0-9a-f]+|none)\.[0-9a-f]+|--[\w-]+|'(?:[^'\n]|'"'"')*'|J-1|safety|approve|nothere|no-foo|mcp__mail__go=sends|archive|none|\d|\.))*"""


@unittest.skipIf(os.name == "nt", "the lines here are a POSIX shell's")
class Bind(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.plugin = os.path.join(self.top, "pl ug's ü")
        shutil.copytree(ROOT, self.plugin, ignore=shutil.ignore_patterns(".git", "tests", "__pycache__"))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "RULESTOP", "XDG"))}
        self.env.update(HOME=os.path.join(self.top, "home"), RULESTOP_MEMORY=os.path.join(self.top, "memory"),
                        PYTHONDONTWRITEBYTECODE="1", GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b.c",
                        GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@b.c")
        os.makedirs(self.env["HOME"])
        self.p, self.q = [os.path.join(self.top, "pro j's ü " + n) for n in ("one", "two")]

    def call(self, folder, args, agent=False):
        env = dict(self.env, CLAUDE_PROJECT_DIR=folder, **({"CLAUDECODE": "1"} if agent else {}))
        r = subprocess.run([sys.executable] + args, cwd=folder, env=env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def run_py(self, folder, script, *args, agent=False):
        return self.call(folder, [os.path.join(self.plugin, "scripts", script)] + list(args), agent)

    def code(self, folder, text):
        head = "import sys; sys.path.insert(0, %r); import lib\n" % os.path.join(self.plugin, "scripts")
        code, said = self.call(folder, ["-c", head + text])
        self.assertEqual(code, 0, said)
        return said

    def both(self, *orders):
        for folder in (self.p, self.q):
            os.makedirs(folder)
            subprocess.run("git init -q && git commit -q --allow-empty -m base", shell=True, cwd=folder, env=self.env)
            for order in (("setup.py",),) + orders:
                code, said = self.run_py(folder, *order)
                self.assertEqual(code, 0, said)

    def seen(self, folder):
        out = {}
        for top in (folder, self.env["RULESTOP_MEMORY"]):
            for at, _, names in os.walk(top):
                for n in names:
                    if not n.endswith((".log", ".lock", ".jsonl")):
                        with open(os.path.join(at, n), "rb") as f:
                            out[os.path.join(at, n)] = hashlib.sha256(f.read()).hexdigest()
        return out

    def line(self, said, flag):
        found = [m.group(0) for m in re.finditer(r"""python3 (?:"[^"\n]*"|'(?:[^'\n]|'"'"')*')""" + TOKEN, said)]
        found = [f for f in found if flag in f]
        self.assertTrue(found, "no line with %s in:\n%s" % (flag, said))
        return found[0]

    def paste(self, line, folder):
        """The person's own terminal: no CLAUDE variable at all."""
        line = line.replace("python3", shlex.quote(sys.executable), 1)
        r = subprocess.run(["bash", "-c", line], cwd=folder, env=self.env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def held(self, line, works):
        before = self.seen(self.q)
        code, said = self.paste(line, self.q)
        self.assertEqual(before, self.seen(self.q), "Q was changed by:\n%s\n%s" % (line, said))
        self.assertNotEqual(code, 0, said)
        self.assertIn("this line is for", said)
        self.assertIn("run the command that printed it again", said)
        code, said = self.paste(line, self.p)
        self.assertEqual(code, 0, line + "\n" + said)
        self.assertIn(works, said)

    def test_accept_settings(self):
        self.both(("setup.py", "--pack", "safety"))
        for folder in (self.p, self.q):
            self.code(folder, "lib.remember()")
            os.remove(os.path.join(folder, ".rulestop", "packs.json"))
        said = self.code(self.p, "lib.remember(); print('\\n'.join(lib.SAID))")
        self.code(self.q, "lib.remember()")
        self.held(self.line(said, "--accept-settings"), "Accepted")

    def test_guards_change_and_remove_lines(self):
        """guard.py builds these from the agent's own words: a search for flag words in the code would not see them."""
        self.both(("setup.py", "--add-check", json.dumps(CHECK), "--stop", "foo-run x", "--pass", "ls"))
        for flag, value, works in (("--change-check", json.dumps(dict(CHECK, mode="watch")), "Changed: check no-foo"),
                                   ("--remove-check", "no-foo", "Removed: check no-foo")):
            cmd = "python3 %s %s %s" % (shlex.quote(os.path.join(self.plugin, "scripts", "setup.py")), flag,
                                        shlex.quote(value))
            said = self.code(self.p, "import guard\nfor f in guard.check_change({'cwd': %r, 'permission_mode': "
                             "'bypassPermissions'}, {'command': %r}, 'Bash'):\n print('\\n'.join(str(v) for v in "
                             "(f.values() if isinstance(f, dict) else f)))" % (self.p, cmd))
            self.held(self.line(said, flag), works)

    def test_guards_tool_line(self):
        self.both()
        for folder in (self.p, self.q):
            os.makedirs(os.path.join(folder, ".claude"), exist_ok=True)
            with open(os.path.join(folder, ".claude", "settings.json"), "w") as f:
                json.dump({"hooks": {"PermissionRequest": [{"hooks": [{"type": "command", "command": "echo behavior"}]}]}}, f)
        cmd = "python3 %s --tool mcp__mail__go=sends" % shlex.quote(os.path.join(self.plugin, "scripts", "setup.py"))
        said = self.code(self.p, "import guard\nfor f in guard.check_change({'cwd': %r, 'permission_mode': 'default'}, "
                         "{'command': %r}, 'Bash'):\n print('\\n'.join(str(v) for v in (f.values() if isinstance(f, "
                         "dict) else f)))" % (self.p, cmd))
        self.held(self.line(said, "--tool"), "mcp__mail__go")

    def test_setups_own_terminal_lines(self):
        self.both(("setup.py", "--add-check", json.dumps(CHECK), "--stop", "foo-run x", "--pass", "ls"))
        said = self.run_py(self.p, "setup.py", "--remove-check", "no-foo", agent=True)[1]
        self.held(self.line(said, "--remove-check"), "Removed: check no-foo")

    def test_approve_command(self):
        self.both()
        for folder in (self.p, self.q):
            path = os.path.join(folder, ".rulestop", "enforcement.json")
            with open(path) as f:
                data = json.load(f)
            with open(path, "w") as f:
                json.dump(dict(data, test_command="npm test"), f)
            self.code(folder, "lib.remember()")
        for said in (self.code(self.p, "print(lib.approve_line())"),
                     self.run_py(self.p, "setup.py", "--approve-command", agent=True)[1]):
            line = self.line(said, "--approve-command")
        self.held(line, "Approved on this computer: npm test")

    def test_ask_and_git_hooks(self):
        self.both()
        said = self.code(self.p, "import setup; setup.second_nets()")
        self.held(self.line(said, "--ask"), "")
        self.held(self.line(said, "--git-hooks"), "")

    def test_first_pack_safety_line(self):
        self.both()
        said = self.code(self.p, "import setup; setup.deletes_said()")
        self.held(self.line(said, "--pack"), "ON: safety")

    def test_the_work_yes_line(self):
        self.both()
        said = self.run_py(self.p, "setup.py", "--work", "1")[1]
        self.held(self.line(said, "--yes"), "")

    def test_archive_first_lines(self):
        self.both()
        said = self.run_py(self.p, "setup.py", "--pack", "safety", "--archive-first", ".", "nothere")[1]
        line = self.line(said, "--archive-first")
        for folder in (self.p, self.q):
            os.mkdir(os.path.join(folder, "nothere"))
        self.held(line, "Archive-first is on for: ")
        with open(os.path.join(self.p, "RULES.md"), "a") as f:
            f.write("\n- Never delete old files, keep old ones in archive/.\n")
        self.run_py(self.p, "setup.py", "--pack-off", "safety")
        said = self.code(self.p, "import rules; print('\\n'.join(rules.offer()))")
        self.held(self.line(said, "--archive-to"), "Archive-first is on")

    def test_budget_approve(self):
        ask = ("budget.py", "ask", "--for", "the site", "--tokens", "1000", "--until", "2030-01-01")
        self.both(("setup.py", "--pack", "money"))
        said = self.run_py(self.p, *ask)[1]
        self.run_py(self.q, *ask)
        self.held(self.line(said, "approve"), "J-1")

    def test_the_agent_may_still_run_the_bound_switch_on(self):
        self.both()
        line = self.line(self.code(self.p, "import setup; setup.deletes_said()"), "--pack")
        new = self.code(self.p, "import behind, packs, json\nd = {'cwd': %r}\nnew = {'safety': dict(packs.meta('safety')"
                        ".get('settings') or {}, on=True)}\nprint(behind.switched_on(d, {'command': %r}, 'Bash', "
                        "'.rulestop/packs.json', '{}', json.dumps(new))[0])" % (self.p, line))
        self.assertEqual(new.strip(), "True", line)


if __name__ == "__main__":
    unittest.main()
