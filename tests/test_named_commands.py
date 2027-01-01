"""A refusal that names a command of ours names one that is itself let through.
The merge steps are in test_merge_names.py. Commands for the person are not tried."""
import json, os, re, unittest

from test_claims import Base

# `bash "<script>" word "<words>"` or `python3 "<script>" word`, as a refusal prints it
NAMED = re.compile(r'(?:bash|python3|python) "?[^"\s]+\.(?:sh|py)"?(?: (?:merge|push|deploy|new|stamp(?: --in \S+ --of \S+)?))?(?: "<what and why>")?')

# the reason script as each system's refusal names it: on Windows "bash" can be the Linux layer, so Python is named
GATE_WITH, GATE = ("python", "gate.py") if os.name == "nt" else ("bash", "gate.sh")


class Named(Base):
    def named(self, refused, script):
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        found = [c for c in NAMED.findall(refused.stderr) if re.search(r"/%s\b" % re.escape(script), c)]
        self.assertTrue(found, refused.stderr)
        if script == GATE:
            self.assertTrue(found[0].startswith(GATE_WITH + ' "'), found[0])
        return found[0].replace("<what and why>", "made up")

    def through(self, cmd):
        self.assertAllowed(self.bash(cmd))

    def pack(self, name, *more):
        r = self.run_py("setup.py", "--pack", name, *more)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def write(self, who, ti):
        return self.run_py("guard.py", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": who, "cwd": self.p, "tool_name": "Write", "tool_input": ti}))

    def packs(self, name, **change):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d[name].update(change)
        self.put(path, json.dumps(d))

    def test_the_reason_script_for_a_merge_a_push_and_a_deploy(self):
        for kind, cmd in (("merge", "git merge x"), ("push", "git push origin main"), ("deploy", "npx wrangler deploy")):
            with self.subTest(kind):
                line = self.named(self.bash(cmd), GATE)
                self.through(line)
                r = self.sh(line)
                self.assertEqual(r.returncode, 0, line + "\n" + r.stdout + r.stderr)
                self.through(cmd)

    def test_the_line_for_where_bash_cannot_run_it(self):
        said = self.bash("git push origin main").stderr
        script = re.search(r'python "([^"]+/gate\.py)"', said).group(1)
        self.through('python "%s" push "made up"' % script)

    def test_a_connected_tool(self):
        self.through(self.named(self.hook("mcp__github__merge_pull_request", {"pullNumber": 1}), GATE))

    def test_another_conversations_handover(self):
        self.pack("handover")
        self.packs("handover", handover_file="HANDOVER.md")
        for who in "ab":                        # each has done one thing before either saves
            self.write(who, {"file_path": os.path.join(self.p, "other.txt"), "content": "x\n"})
        self.assertEqual(self.run_py("handover.py", "new", "signs").returncode, 0)
        path = os.path.join(self.p, "handovers", "signs.md")
        write = {"file_path": path, "content": "<!-- rulestop handover -->\nnext: made up\n"}
        self.assertEqual(self.write("a", write).returncode, 0)
        self.put(path, write["content"])
        line = self.named(self.write("b", write), "handover.py") + " other"
        self.through(line)
        r = self.sh(line)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_web_pages_stamp(self):
        self.pack("web-pages", "--mode", "stop")
        self.packs("web-pages", proof="proof/ready.json")
        self.config(gate=[])
        line = self.named(self.bash("npx wrangler pages deploy dist"), "proof.py")
        self.assertIn(" stamp --in ", line)
        self.through(line)


if __name__ == "__main__":
    unittest.main()
