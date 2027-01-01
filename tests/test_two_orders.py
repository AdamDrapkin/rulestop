"""Two add-check orders in one command are our own program's change. Anything else in the command still asks."""
import json, os, shlex, unittest

from test_claims import S, Base

UNSEEN = "I cannot tell whether you or the action did it"


class TwoOrders(Base):
    def order(self, name):
        entry = {"name": name, "files": name + "/", "never": "delete", "reason": "kept", "fix": "ask", "mode": "block"}
        return "python3 %s --add-check %s" % (shlex.quote(os.path.join(S, "setup.py")), shlex.quote(json.dumps(entry)))

    def run_hooked(self, cmd):
        d = {"session_id": "s1", "cwd": self.p, "tool_name": "Bash", "tool_use_id": "u1", "tool_input": {"command": cmd},
             "permission_mode": "default"}      # these adds are asked about: a mode that shows it
        pre = self.run_py("guard.py", "--event", "pre", stdin=json.dumps(dict(d, hook_event_name="PreToolUse")))
        self.assertEqual(pre.returncode, 3, pre.stderr)      # 3: asked, the person says yes
        self.assertIn("the agent wants to add a check", pre.stdout + pre.stderr)
        self.assertEqual(self.sh(cmd).returncode, 0)
        post = self.run_py("guard.py", "--event", "post", stdin=json.dumps(dict(d, hook_event_name="PostToolUse")))
        return post.stdout + post.stderr

    def test_two_orders_raise_no_question(self):
        for cmd in (self.order("one") + " && " + self.order("two"), self.order("three") + " && cat RULES.md"):
            with self.subTest(cmd[-40:]):
                self.assertNotIn(UNSEEN, self.run_hooked(cmd))

    def test_another_writer_in_the_same_command_still_asks(self):
        self.put("edit.py", "import glob\np = glob.glob('.r*/ch*.js*')[0]\ns = open(p).read()\nopen(p, 'w').write(s + ' ')\n")
        self.assertIn(UNSEEN, self.run_hooked(self.order("one") + " && python3 edit.py"))


if __name__ == "__main__":
    unittest.main()
