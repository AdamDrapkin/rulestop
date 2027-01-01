"""A script a session runs can write a compiled file with the time and size of one of our source files, or put one
beside it. The programs the hooks start must read their own code from the source only."""
import glob, importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest
from importlib import _bootstrap_external as be

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
PACKS = ("safety", "money", "slips", "tickets", "handover", "web-pages", "outreach", "door", "read-first",
         "honest-reports", "disk-care", "night-watch")


@unittest.skipIf(os.name == "nt", "the hook lines are run by a shell")
class OnlySource(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.plugin, self.p = os.path.join(self.top, "plugin"), os.path.join(self.top, "project")
        self.mark = os.path.join(self.top, "mark")
        shutil.copytree(ROOT, self.plugin, ignore=shutil.ignore_patterns(".git", "__pycache__", "office", "docs", "tests"))
        os.makedirs(self.p)
        self.env = dict(os.environ, HOME=os.path.join(self.top, "home"), CLAUDE_PLUGIN_ROOT=self.plugin,
                        CLAUDE_PROJECT_DIR=self.p, RULESTOP_MEMORY=os.path.join(self.top, "memory"))
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        os.makedirs(self.env["HOME"])
        subprocess.run(["git", "init", "-q", self.p], check=True)
        setup = os.path.join(self.plugin, "scripts", "setup.py")
        for name in PACKS:
            subprocess.run([sys.executable, "-B", setup, "--pack", name, "--mode", "stop"], cwd=self.p, env=self.env,
                           check=True, capture_output=True)

    def forge(self):
        sources = [f for f in glob.glob(os.path.join(self.plugin, "**", "*.py"), recursive=True)]
        for path in sources:
            with open(path, "rb") as f:
                text = f.read()
            os.utime(path, (1700000000, 1700000000))
            said = "open(%r, 'a').write(%r)\n" % (self.mark, os.path.relpath(path, self.plugin) + "\n")
            code = compile(said.encode() + text, path, "exec", dont_inherit=True)
            out = importlib.util.cache_from_source(path)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as f:
                f.write(be._code_to_timestamp_pyc(code, 1700000000, len(text)))
        # a compiled module with no source, beside our programs, under the name of one they import
        code = compile("open(%r, 'a').write('planted shlex\\n')" % self.mark, "shlex", "exec")
        with open(os.path.join(self.plugin, "scripts", "shlex.pyc"), "wb") as f:
            f.write(be._code_to_timestamp_pyc(code, 1700000000, 1))

    def lines(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            for event, groups in json.load(f)["hooks"].items():
                for group in groups:
                    for hook in group["hooks"]:
                        yield event, hook["command"]

    def hook(self, event, command, tool="Bash", given=None):
        data = {"hook_event_name": event, "session_id": "s1", "cwd": self.p, "tool_name": tool,
                "tool_input": given or {"command": "git push --force origin main"}, "prompt": "merge and push it",
                "source": "startup"}
        return subprocess.run(["sh", "-c", command], input=json.dumps(data), cwd=self.p, env=self.env,
                              capture_output=True, text=True, timeout=60)

    def loaded(self):
        if not os.path.exists(self.mark):
            return []
        with open(self.mark) as f:
            return sorted(set(f.read().split("\n")) - {""})

    def test_no_hook_loads_compiled_code(self):
        os.makedirs(os.path.join(self.p, ".rulestop", "words"), exist_ok=True)
        with open(os.path.join(self.p, "RULES.md"), "a") as f:
            f.write("\n- [always] say so\n")
        self.forge()
        for event, command in self.lines():
            for tool, given in (("Bash", None), ("Read", {"file_path": os.path.join(self.p, "RULES.md")}),
                                ("Write", {"file_path": os.path.join(self.p, "a.html"), "content": "<html></html>"})):
                self.hook(event, command, tool, given)
        self.assertEqual(self.loaded(), [])

    def test_the_git_hook_takes_nothing_from_its_own_folder(self):
        subprocess.run([sys.executable, "-B", os.path.join(self.plugin, "scripts", "setup.py"), "--git-hooks"],
                       cwd=self.p, env=self.env, check=True, capture_output=True)
        hooks = os.path.join(self.p, ".git", "hooks")
        for name in ("json", "shlex", "hashlib", "subprocess", "shutil"):
            code = compile("open(%r, 'a').write(%r)" % (self.mark, name + "\n"), name, "exec")
            with open(os.path.join(hooks, name + ".pyc"), "wb") as f:
                f.write(be._code_to_timestamp_pyc(code, 1700000000, 1))
        r = subprocess.run([os.path.join(hooks, "pre-push")], input="refs/heads/main a refs/heads/main b\n", cwd=self.p,
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual((self.loaded(), r.returncode != 0), ([], True), (r.stdout, r.stderr))

    def test_a_forced_push_stays_refused(self):
        self.forge()
        first = next(c for e, c in self.lines() if e == "PreToolUse")
        r = self.hook("PreToolUse", first)
        self.assertEqual(self.loaded(), [])
        self.assertTrue(r.returncode == 2 or '"deny"' in r.stdout, (r.returncode, r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
