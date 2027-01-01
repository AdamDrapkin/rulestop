"""A file of the plugin cut short or emptied (a copy stopped half way, a full disk) is said, never silent, and never
locks the agent out. Every file of code ends with its end mark."""
import glob, json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "# rulestop: whole"
CODE = ("scripts/**/*.py", "scripts/**/*.sh", "packs/**/*.py", "hooks/*.sh")


class Plugin(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.box, True)
        self.plugin = os.path.join(self.box, "plugin")
        for d in ("scripts", "packs", "hooks", "roles", "templates", "skills", ".claude-plugin"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(self.plugin, d),
                            ignore=shutil.ignore_patterns("__pycache__"))
        self.project = os.path.join(self.box, "project")
        os.makedirs(os.path.join(self.project, ".rulestop"))
        with open(os.path.join(self.project, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{}")
        self.env = dict(os.environ, CLAUDE_PROJECT_DIR=self.project, CLAUDE_PLUGIN_ROOT=self.plugin,
                        CLAUDE_CONFIG_DIR=os.path.join(self.box, "config"), PLUGIN_ROOT=self.plugin)
        for name in ("RULESTOP_MEMORY", "RULESTOP_OWNER"):
            self.env.pop(name, None)

    def break_file(self, name, keep=0.0):
        path = os.path.join(self.plugin, name)
        with open(path, "rb") as f:
            data = f.read()
        if keep == "no-start":            # cut where the rest still compiles and ends without a word
            data = data[:data.rindex(b'\nif __name__ == "__main__":')]
        else:
            data = data[:int(len(data) * keep)]
        with open(path, "wb") as f:
            f.write(data)

    def hook(self, command, file="hooks.json"):
        with open(os.path.join(self.plugin, "hooks", file)) as f:
            line = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        d = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": self.project,
             "tool_input": {"command": command}}
        return subprocess.run(["sh", "-c", line], input=json.dumps(d), capture_output=True, text=True,
                              env=self.env, cwd=self.project, timeout=60)

    def said_and_free(self, name, file="hooks.json"):
        risky = self.hook("rm -rf build", file)
        self.assertEqual(risky.returncode, 2, risky.stdout + risky.stderr)
        self.assertIn(name, risky.stderr)
        plain = self.hook("ls", file)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn(name, json.loads(plain.stdout)["systemMessage"])

    def test_every_file_of_code_ends_with_its_mark(self):
        bare = []
        for pattern in CODE:
            for path in glob.glob(os.path.join(ROOT, pattern), recursive=True):
                with open(path, "rb") as f:
                    if not f.read().rstrip().endswith(MARK.encode()):
                        bare.append(os.path.relpath(path, ROOT))
        self.assertEqual(sorted(bare), [])

    def test_every_python_file_added_since_the_join_has_its_mark(self):
        def names(*args):
            p = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)
            return p.stdout.splitlines() if not p.returncode else None
        since = names("diff", "--name-only", "--diff-filter=A", "683f93ea", "--", "*.py")
        if since is None:
            self.skipTest("a copy without this history")
        bare = []
        for name in since + names("ls-files", "--others", "--exclude-standard", "--", "*.py"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                if not f.read().rstrip().endswith(MARK):
                    bare.append(name)
        self.assertEqual(bare, [])

    def test_guard_emptied(self):
        self.break_file("scripts/guard.py")
        self.said_and_free("guard.py")

    def test_guard_cut_where_it_still_compiles(self):
        self.break_file("scripts/guard.py", "no-start")
        self.said_and_free("guard.py")

    def test_guard_cut_in_the_middle(self):
        self.break_file("scripts/guard.py", 0.5)
        self.said_and_free("guard.py")

    def test_a_pack_file_emptied(self):
        name = os.path.relpath(sorted(glob.glob(os.path.join(self.plugin, "packs", "safety", "*.py")))[0], self.plugin)
        self.break_file(name)
        self.said_and_free(name.replace(os.sep, "/"))

    def test_backstop_emptied_leaves_guard_on_and_is_said(self):
        self.break_file("scripts/backstop.py")
        plain = self.hook("ls")
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn("backstop.py", json.loads(plain.stdout)["systemMessage"])
        risky = self.hook("git push --force origin main")
        self.assertEqual(risky.returncode, 2, risky.stdout)
        self.assertIn("backstop.py", risky.stderr)

    def test_backstop_and_guard_both_emptied_never_lock_the_agent_out(self):
        self.break_file("scripts/backstop.py")
        self.break_file("scripts/guard.py", 0.5)
        plain = self.hook("ls")
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn("backstop.py", json.loads(plain.stdout)["systemMessage"])

    def test_codex_adapter_emptied(self):
        self.break_file("scripts/adapt.py")
        risky = self.hook("rm -rf build", "codex.json")
        self.assertEqual(risky.returncode, 2, risky.stdout + risky.stderr)
        self.assertIn("adapt.py", risky.stderr)

    def test_doctor_names_each_file_that_is_not_whole(self):
        for name in ("scripts/guard.py", "scripts/lib.py"):
            self.break_file(name, 0.4)
        r = subprocess.run([sys.executable, os.path.join(self.plugin, "scripts", "doctor.py")], capture_output=True,
                           text=True, env=self.env, cwd=self.project, timeout=60)
        self.assertIn("scripts/guard.py", r.stdout)
        self.assertIn("scripts/lib.py", r.stdout)
        self.assertIn("restore scripts/guard.py scripts/lib.py", r.stdout)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
