"""A pack or a file of checks that ends with no answer when it is read: broken, never a yes."""
import json, os, shutil, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_allon_mend import ROOT, Project, read

ENDS = {"exit": "import sys\nsys.exit(0)\n", "quit": "raise SystemExit\n", "hard": "import os\nos._exit(0)\n",
        "hard2": "import os\nos._exit(2)\n", "interrupt": "raise KeyboardInterrupt\n",
        "junk": "def (:\n", "loud": "print('hello')\nraise ValueError('x')\n"}


class Ends(Project):
    def plug(self):
        if self.plugin == ROOT:
            self.plugin = os.path.join(self.tmp, "plugin")
            shutil.copytree(ROOT, self.plugin, ignore=shutil.ignore_patterns(".git", "office", "tests"))

    def add(self, pack, text, top=True):
        self.plug()
        path = os.path.join(self.plugin, "packs", pack, "checks.py")
        old = read(path)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text + old if top else old + text)

    def pre(self, tool, **ti):
        import subprocess
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=self.plugin)
        data = {"session_id": "s", "cwd": self.dir, "permission_mode": "default", "hook_event_name": "PreToolUse",
                "tool_name": tool, "tool_input": ti, "tool_use_id": "t"}
        p = subprocess.run([sys.executable, "-BEsS", os.path.join(self.plugin, "scripts", "backstop.py")], cwd=self.dir,
                           env=env, input=json.dumps(data), capture_output=True, text=True, timeout=40)
        if p.returncode == 2:
            return "deny", p.stderr, ""
        self.assertEqual(0, p.returncode, p.stderr)
        d = json.loads(p.stdout) if p.stdout.strip() else {}
        h = d.get("hookSpecificOutput", {})
        return h.get("permissionDecision", "allow"), h.get("permissionDecisionReason", ""), d.get("systemMessage", "")

    def held(self, pack):
        """Writes ask and name the file; what the Safety pack refuses stays refused; a read passes."""
        for decision, why, said in (self.write(), self.edit()):
            self.assertEqual("ask", decision, why + said)
            self.assertIn("packs/%s/checks.py" % pack, why + said)
        self.assertEqual("deny", self.pre("Bash", command="rm -rf ../home")[0])
        self.assertIn(self.pre("Bash", command="git push --force origin main")[0], ("deny", "ask"))
        self.assertEqual("allow", self.pre("Read", file_path=os.path.join(self.dir, "a.txt"))[0])

    def one(self, pack, way):
        self.setup("--pack", "safety", "--mode", "stop")
        if pack != "safety":
            self.setup("--pack", pack, "--mode", "stop")
        self.add(pack, ENDS[way])
        self.held(pack)

    def test_safety_exit(self): self.one("safety", "exit")
    def test_safety_quit(self): self.one("safety", "quit")
    def test_safety_hard(self): self.one("safety", "hard")
    def test_safety_hard2(self): self.one("safety", "hard2")
    def test_safety_interrupt(self): self.one("safety", "interrupt")
    def test_safety_junk(self): self.one("safety", "junk")
    def test_money_exit(self): self.one("money", "exit")
    def test_money_hard(self): self.one("money", "hard")
    def test_money_junk(self): self.one("money", "junk")
    def test_money_loud(self): self.one("money", "loud")

    def test_two_broken(self):
        self.setup("--pack", "safety", "--mode", "stop")
        self.setup("--pack", "money", "--mode", "stop")
        self.add("safety", ENDS["hard"])
        self.add("money", ENDS["hard"])
        decision, why, said = self.write()
        self.assertEqual("ask", decision, why)
        self.assertIn("packs/safety/checks.py", why + said)
        self.assertIn("packs/money/checks.py", why + said)

    def test_ends_in_its_check(self):
        for way in ("sys.exit(0)", "os._exit(0)"):
            with self.subTest(way):
                self.setup("--pack", "safety", "--mode", "stop")
                self.plugin = ROOT
                shutil.rmtree(os.path.join(self.tmp, "plugin"), True)
                self.add("safety", "\ndef pre(d, tool, ti):\n    import os, sys\n    %s\n" % way, top=False)
                decision, why, said = self.write()
                self.assertEqual("ask", decision, why)
                self.assertIn("packs/safety/checks.py", why + said)

    def test_reply_check_goes_on(self):
        self.setup("--pack", "money", "--mode", "stop")
        self.add("money", ENDS["hard"])
        out = self.hook("reply_check.py", {"hook_event_name": "Stop", "last_assistant_message": "I attached report.pdf."})
        self.assertIn("money", out)
        self.assertIn("attach", out.lower())


class Empty(Project):
    def file(self, text):
        self.setup()
        with open(os.path.join(self.dir, ".rulestop", "checks.json"), "w") as f:
            f.write(text)

    def held(self):
        for decision, why, _ in (self.write(), self.edit()):
            self.assertEqual("ask", decision, why)
            self.assertIn("checks.json", why)
        self.assertEqual("deny", self.write(".rulestop/checks.json")[0])
        self.assertEqual("allow", self.pre("Read", file_path=os.path.join(self.dir, "a.txt"))[0])

    def test_empty(self):
        self.file("")
        self.held()

    def test_blank(self):
        self.file("\n  \n")
        self.held()

    def test_nested_too_deep(self):
        self.file("[" * 100000)
        self.held()

    def test_empty_list_is_quiet(self):
        self.file("[]\n")
        self.assertEqual("allow", self.write()[0])

    def test_no_file_is_quiet(self):
        self.setup()
        os.remove(os.path.join(self.dir, ".rulestop", "checks.json"))
        self.assertEqual("allow", self.write()[0])


if __name__ == "__main__":
    unittest.main()
