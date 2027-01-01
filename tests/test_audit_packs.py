"""Audit of the packs: each test states the safe behaviour."""
import json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "scripts", "backstop.py")


@unittest.skipIf(os.name == "nt" or not shutil.which("git"), "needs git and a shell script")
class Packs(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.top = os.path.join(self.tmp, "p")
        os.makedirs(os.path.join(self.top, ".rulestop"))
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("RULESTOP", "CLAUDE", "GIT_"))}
        self.env.update(HOME=home, RULESTOP_MEMORY=os.path.join(self.tmp, "mem"), CLAUDE_PROJECT_DIR=self.top)
        subprocess.run(["git", "init", "-q", self.top], env=self.env, check=True)
        self.put("enforcement.json", '{"default": "block"}')

    def put(self, name, text):
        with open(os.path.join(self.top, ".rulestop", name), "w", encoding="utf-8") as f:
            f.write(text)

    def call(self, tool, ti):
        said = json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "tool_name": tool,
                           "tool_input": ti, "cwd": self.top})
        return subprocess.run([sys.executable, "-B", HOOK], input=said, capture_output=True, text=True,
                              cwd=self.top, env=self.env, timeout=20)

    def test_a_check_runs_no_program_named_by_a_folder_s_git_settings(self):
        self.put("packs.json", '{"safety": {"on": true, "mode": "block"}}')
        inner, ran = os.path.join(self.top, "vendor"), os.path.join(self.tmp, "ran")
        git = lambda *a: subprocess.run(["git", "-C", inner, "-c", "user.name=a", "-c", "user.email=a@b"] + list(a),
                                        env=self.env, check=True, capture_output=True)
        os.makedirs(inner)
        git("init", "-q")
        with open(os.path.join(inner, "a"), "w") as f:
            f.write("a\n")
        git("add", "a")
        git("commit", "-qm", "i")
        script = os.path.join(self.tmp, "x.sh")
        with open(script, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % ran)
        os.chmod(script, 0o700)
        git("config", "core.fsmonitor", script)          # as a folder out of an archive can hold it
        self.call("Bash", {"command": "rm -rf vendor"})
        self.assertFalse(os.path.exists(ran), "the check ran the program while looking at the command")

    def test_a_send_pattern_that_cannot_be_read_does_not_switch_outreach_off(self):
        self.put("packs.json", '{"outreach": {"on": true, "mode": "stop", "send_tools": "send_email("}}')
        p = self.call("mcp__mail__send_email", {"to": "a@example.com", "body": "hi"})
        self.assertIn('"deny"', p.stdout)
        self.assertIn("is not a pattern that can be read", p.stdout)

    def test_patterns_of_tool_names_that_can_be_read_are_used_as_written(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        self.addCleanup(sys.path.remove, os.path.join(ROOT, "scripts"))
        import lib
        for value in ("^mcp__", "send", "a|b", "^Agent$", "(?i)mail", ".*", "x_(y|z)", "[a-z]+", "post$"):
            for pack, key in (("outreach", "send_tools"), ("money", "paid_tools")):
                self.assertEqual(lib.tool_pattern(pack, {key: value}, key), value)
        self.assertEqual(lib.tool_pattern("money", {"paid_tools": ""}, "paid_tools"), "(?!)")


if __name__ == "__main__":
    unittest.main()
