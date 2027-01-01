"""The packs' lines and the connect line are for the project that printed them: pasted in another one, in a copy of it
or in a worktree of it, they change nothing there; pasted in the project, they work."""
import json, os, re, shlex, shutil, subprocess, sys, unittest

import test_bind as base

Room = type("Room", (base.Bind,), {n: None for n in dir(base.Bind) if n.startswith("test_")})
END = "\nReply STOP to opt out."


@unittest.skipIf(os.name == "nt", "the lines here are a POSIX shell's")
class Packs(Room):
    def hook(self, folder, script, **event):
        env = dict(self.env, CLAUDE_PROJECT_DIR=folder)
        r = subprocess.run([sys.executable, os.path.join(self.plugin, "scripts", script)], cwd=folder, env=env,
                           input=json.dumps(dict({"session_id": "s", "cwd": folder}, **event)), capture_output=True, text=True)
        return self.said_by(r.stdout + r.stderr)

    def said_by(self, out):
        """Every string of a hook's JSON answer, as a person reads it; other words as they are."""
        def strings(v):
            if isinstance(v, str):
                return [v]
            return [s for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for s in strings(x)]
        found = []
        for text in out.split("\n"):
            try:
                found += strings(json.loads(text))
            except ValueError:
                found.append(text)
        return "\n".join(found)

    def line(self, said, flag):
        lines = re.findall(r"""python3 (?:"[^"\n]*"|(?:'[^'\n]*'|"'"|[^\s'"])+)(?: (?:'(?:[^'\n]|'"'"')*'|[\w.:=-]*\w))*?"""
                           r""" --in (?:'[^'\n]*'|"'"|[^\s'"])+ --of (?:[0-9a-f]+|none)\.[0-9a-f]+""", said)
        found = [x for x in lines if flag in x]
        self.assertTrue(found, "no line that names its project, with %s, in:\n%s" % (flag, said))
        return found[0]

    def others(self):
        """Q, set up on its own by both(); a copy of P; a worktree of P: each with what waits in P."""
        copy, tree = self.p + " copy", self.p + " tree"
        shutil.copytree(self.p, copy)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", tree], cwd=self.p, env=self.env, check=True)
        shutil.copytree(os.path.join(self.p, ".rulestop"), os.path.join(tree, ".rulestop"), dirs_exist_ok=True)
        return [self.q, copy, tree]

    def held(self, line, works, others=None):
        for other in others or self.others():
            before = self.seen(other)
            code, said = self.paste(line, other)
            self.assertEqual(before, self.seen(other), "%s was changed by:\n%s\n%s" % (other, line, said))
            self.assertNotEqual(code, 0, said)
            self.assertIn("this line is for", said)
        code, said = self.paste(line, self.p)
        self.assertEqual(code, 0, line + "\n" + said)
        self.assertIn(works, said)

    def money(self):
        ask = ("budget.py", "ask", "--for", "the site", "--tokens", "1000", "--until", "2090-01-01")
        self.both(("setup.py", "--pack", "money"), ask)

    def stop_said(self):
        return (self.hook(self.p, "reply_check.py", hook_event_name="Stop", transcript_path="",
                                      last_assistant_message="Done."))

    def test_money_approve(self):
        self.money()
        self.held(self.line(self.stop_said(), "approve"), "J-1 approved by you")

    def test_money_close_and_fixes(self):
        self.money()
        said = self.code(self.p, "import importlib.util, behind, packs\nsys.path.insert(0, %r)\nimport checks\n"
                         "print(checks.second_round({'id': 'J-1'}))" % os.path.join(self.plugin, "packs", "money"))
        fixes = self.line(said, "fixes")
        close = self.code(self.p, "import behind\nprint(behind.line('budget.py', 'close', 'J-1'))").strip()
        with open(os.path.join(self.plugin, "packs", "money", "checks.py")) as f:
            self.assertIn('behind.line("budget.py", "close"', f.read())
        others = self.others()
        for other in others:
            before = self.seen(other)
            self.assertIn("this line is for", self.paste(fixes, other)[1])
            self.assertEqual(before, self.seen(other))
        self.held(close, "J-1", others)

    def outreach(self, **setting):
        self.both(("setup.py", "--pack", "outreach", "--mode", "stop"))
        for folder in (self.p, self.q):
            path = os.path.join(folder, ".rulestop", "packs.json")
            with open(path) as f:
                data = json.load(f)
            data["outreach"].update(setting)
            with open(path, "w") as f:
                json.dump(data, f)
            self.code(folder, "lib.remember()")

    def send(self, folder, **more):
        return self.hook(folder, "guard.py", hook_event_name="PreToolUse", tool_name="mcp__mail__send_message",
                         tool_input={"to": "a@example.com", "body": "Hello, a short note." + END}, **more)

    def test_outreach_pass(self):
        self.outreach(second_pass=True)
        said = self.send(self.p)
        self.send(self.q)
        self.held(self.line(said, "passed.py"), "Passed, for this and nothing else")
        self.assertNotIn("second-pass", self.send(self.p))

    def test_second_reader_lines(self):
        self.outreach(second_reader=True)
        said = self.send(self.p, agent_id="writer")
        self.send(self.q, agent_id="writer")
        show = self.line(said, "--show")
        others = self.others()
        self.held(show, "Not passed yet, only shown.", others)
        mark = re.search(r"--show ([0-9a-f]{16})", show).group(1)
        passing = self.line(said.replace(show, ""), mark)
        self.held(passing, "Passed, for this and nothing else", others)

    def test_web_stamp(self):
        self.both(("setup.py", "--pack", "web-pages", "--mode", "stop"))
        line = self.code(self.p, "import behind\nprint(behind.line(%r, 'stamp'))"
                         % os.path.join(self.plugin, "packs", "web-pages", "proof.py")).strip()
        for other in self.others():
            before = self.seen(other)
            code, said = self.paste(line, other)
            self.assertEqual(before, self.seen(other), said)
            self.assertIn("this line is for", said)
        self.assertIn("No proof file", self.paste(line, self.p)[1])
        with open(os.path.join(self.plugin, "packs", "web-pages", "checks.py")) as f:
            self.assertIn('behind.line(path, "stamp")', f.read())

    def bash(self, folder, command, **more):
        return self.hook(folder, "guard.py", hook_event_name="PreToolUse", tool_name="Bash",
                         tool_input={"command": command}, **more)

    def test_the_agent_is_still_refused_the_bound_lines(self):
        self.money()
        self.assertIn("only the person", self.bash(self.p, self.line(self.stop_said(), "approve")))
        self.run_py(self.p, "setup.py", "--pack", "outreach", "--mode", "stop")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            data = json.load(f)
        data["outreach"]["second_reader"] = True
        with open(path, "w") as f:
            json.dump(data, f)
        self.code(self.p, "lib.remember()")
        said = self.send(self.p, agent_id="writer")
        show = self.line(said, "--show")
        passing = self.line(said.replace(show, ""), re.search(r"--show ([0-9a-f]{16})", show).group(1))
        self.assertIn("cannot be its second reader", self.bash(self.p, passing, agent_id="writer"))

    def test_connect_line(self):
        self.both()
        said = self.code(self.p, "import start\nstart.ending('x')")
        line = self.line(said, "connect.py").replace(" TOOL ", " codex ")
        self.held(line, "")

    def test_role_line(self):
        self.both()
        said = self.code(self.p, "import start\nprint(start.left_line(['money-keeper']))")
        self.held(self.line(said, "--role"), "")


if __name__ == "__main__":
    unittest.main()
