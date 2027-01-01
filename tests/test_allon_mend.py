"""Faults found with every pack and question on."""
import json, os, re, glob, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


class Keys(unittest.TestCase):
    """Over all packs: what a page names or a check reads is declared, and what is declared is read."""

    def test_keys(self):
        code = "".join(read(p) for p in glob.glob(os.path.join(ROOT, "packs", "*", "*.py"))
                       + glob.glob(os.path.join(ROOT, "scripts", "*.py")) if not p.endswith("lib.py") and not os.path.basename(p).startswith("test_"))
        shape = set(re.findall(r'rules\.get\("(\w+)"', read(ROOT, "packs", "door", "checks.py")))
        for folder in sorted(glob.glob(os.path.join(ROOT, "packs", "*"))):
            name = os.path.basename(folder)
            pack = json.loads(read(folder, "pack.json"))
            declared = set(pack.get("settings") or {}) | set(pack.get("records") or {})
            asked = set(re.findall(r'(?:packs\.settings\((?:NAME|"%s")\)|\bsettings|\bs|\bset_)(?:\.get\(|\[)"(\w+)"(?=[\),\]])' % name,
                                   read(folder, "checks.py") if os.path.exists(os.path.join(folder, "checks.py")) else ""))
            if name == "night-watch":      # it reads Door keeper's
                asked -= {"idle_minutes", "command"}
            self.assertEqual(set(), asked - declared - {"on", "mode"}, "%s reads, does not declare" % name)
            self.assertEqual(set(), {k for k in declared - {"mode"} if '"%s"' % k not in code},
                             "%s declares, nothing reads" % name)
            for block in re.findall(r"```json\n(.*?)```", read(folder, "README.md"), re.S):
                inside = re.search(r'"shape":\s*\{(.*?)\}', block, re.S)
                if inside:
                    self.assertEqual(set(), set(re.findall(r'"(\w+)":', inside.group(1))) - shape, name)
                    block = block.replace(inside.group(0), '"shape": {}')
                for key in re.findall(r'"([a-z]+(?:_[a-z]+)+)":', block):
                    if name == "door":
                        self.assertIn(key, declared, "%s README" % name)
        rules = read(ROOT, "packs", "door", "rules.md")
        self.assertIn('"question_first" in "shape"', rules)
        self.assertIn('"open_work" in "shape"', rules)


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.plugin = ROOT
        self.dir = os.path.join(self.tmp, "proj")
        os.makedirs(self.dir)
        self.env = dict(os.environ, HOME=os.path.join(self.tmp, "home"), CLAUDE_PROJECT_DIR=self.dir)
        for k in ("CLAUDE_CONFIG_DIR", "RULESTOP_OWNER"):
            self.env.pop(k, None)
        subprocess.run(["git", "init", "-q"], cwd=self.dir, env=self.env, check=True)
        with open(os.path.join(self.dir, "a.txt"), "w") as f:
            f.write("one\n")

    def setup(self, *args):
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "setup.py"), *args], cwd=self.dir, env=self.env,
                       check=True, capture_output=True)

    def hook(self, script, data):
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=self.plugin)
        data = dict({"session_id": "s", "cwd": self.dir, "permission_mode": "default"}, **data)
        return subprocess.run([sys.executable, "-BEsS", os.path.join(self.plugin, "scripts", script)], cwd=self.dir,
                              env=env, input=json.dumps(data), capture_output=True, text=True, timeout=40).stdout

    def pre(self, tool, **ti):
        out = self.hook("guard.py", {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti,
                                     "tool_use_id": "t"})
        d = json.loads(out) if out.strip() else {}
        h = d.get("hookSpecificOutput", {})
        return h.get("permissionDecision", "allow"), h.get("permissionDecisionReason", ""), d.get("systemMessage", "")

    def write(self, name="new.txt"):
        return self.pre("Write", file_path=os.path.join(self.dir, name), content="x\n")

    def edit(self):
        return self.pre("Edit", file_path=os.path.join(self.dir, "a.txt"), old_string="one", new_string="two")


class Mistake(Project):
    def test_said_at_start_and_not_glued(self):
        self.setup("--pack", "safety", "--mode", "stop")
        path = os.path.join(self.dir, ".rulestop", "packs.json")
        packs = json.loads(read(path))
        packs["safety"]["no_such_key"] = True
        with open(path, "w") as f:
            json.dump(packs, f)
        start = self.hook("pins.py", {"hook_event_name": "SessionStart", "source": "startup"})
        self.assertIn("no_such_key", start)
        helper = self.hook("pins.py", {"hook_event_name": "SubagentStart"})
        self.assertNotIn("no_such_key", helper)
        decision, why, _ = self.pre("Bash", command="git push origin main")
        self.assertEqual("deny", decision)
        self.assertIn("no_such_key", why)       # a push is held by the mistake: said there
        decision, why, _ = self.pre("Bash", command="rm -rf ../home")
        self.assertEqual("deny", decision)
        self.assertNotIn("no_such_key", why)    # another refusal does not carry it


class Broken(Project):
    def break_pack(self, name, line):
        self.plugin = os.path.join(self.tmp, "plugin")
        shutil.copytree(ROOT, self.plugin, ignore=shutil.ignore_patterns(".git", "office", "tests"))
        path = os.path.join(self.plugin, "packs", name, "checks.py")
        old = read(path)
        with open(path, "w", encoding="utf-8") as f:
            f.write(line + old)

    def same(self, pack, line, want, named=None):
        self.setup("--pack", pack, "--mode", "stop")
        self.break_pack(pack, line)
        for decision, why, said in (self.write(), self.edit()):
            self.assertEqual(want, decision, why)
            self.assertIn(named or pack, (why + said).lower())
            self.assertNotIn("Name fewer files", why)
        self.assertEqual("deny", self.pre("Bash", command="rm -rf ../home")[0])

    def test_safety_late(self):
        self.same("safety", "__import__('__main__').late()\n", "deny", "the packs' checks")

    def test_safety_crash(self):
        self.same("safety", "raise RuntimeError('boom')\n", "ask")

    def test_money_late(self):
        self.same("money", "__import__('__main__').late()\n", "deny", "the packs' checks")

    def test_damaged_checks(self):
        self.setup()
        checks = os.path.join(self.dir, ".rulestop", "checks.json")
        with open(checks, "w") as f:
            f.write("\x01junk")
        for decision, why, _ in (self.write(), self.edit()):
            self.assertEqual("ask", decision, why)
        self.assertEqual("deny", self.write(".rulestop/checks.json")[0])
        self.assertEqual("deny", self.pre("Bash", command="echo [] > .rulestop/checks.json")[0])
        self.assertEqual("deny", self.pre("Bash", command="rm -rf ../home")[0])
        self.assertEqual("deny", self.write(".env")[0])


class SecondReader(Project):
    def test_refusal_says_the_helper_needs_a_line(self):
        for name in ("money", "outreach"):
            self.setup("--pack", name, "--mode", "stop")
        path = os.path.join(self.dir, ".rulestop", "packs.json")
        packs = json.loads(read(path))
        packs["outreach"]["second_reader"] = True
        with open(path, "w") as f:
            json.dump(packs, f)
        decision, why, _ = self.pre("mcp__mail__send_message", to="sam@example.com", subject="Hi",
                                    body="Ready. Reply unsubscribe to stop.")
        self.assertIn("second-reader", why)
        self.assertIn("budget.json", why)
        self.assertEqual("deny", self.pre("Agent", description="read", prompt="read it")[0])


class HowPaid(unittest.TestCase):
    def test_words(self):
        run = ("import sys; sys.path[:0]=[%r, %r]; import packs; m = packs.module('money'); "
               "print([m.unpaid_figures(t) for t in sys.argv[1:]])"
               % (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "packs", "money")))
        said = ["It cost 0 dollars real.", "No money was spent: 0 dollars.", "The run cost 5 dollars.",
                "No money was spent on tests, the run cost 5 dollars.", "That is 5 dollars real quick."]
        out = subprocess.run([sys.executable, "-c", run, *said], capture_output=True, text=True, check=True).stdout
        self.assertEqual("[[], [], ['5 dollars'], ['5 dollars'], ['5 dollars']]", out.strip())


if __name__ == "__main__":
    unittest.main()
