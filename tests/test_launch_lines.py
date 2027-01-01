"""Every line that starts Python for a check starts it so that nothing a session can set changes what code is loaded:
-BEsS (no compiled files, no PYTHON* variables, no user site folder, no site or .pth processing)."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# file: the number of starts in it (None: a hook file, where every entry is read)
SOURCES = {"scripts/connect.py": (r'"\$py" (-\S+)', 3), "scripts/gate.sh": (r'"\$py" (-\S+)', 2),
           "scripts/adapt.py": (r'sys\.executable, "([^"]+)"', 1), "scripts/backstop.py": (r'sys\.executable, "([^"]+)"', 1),
           "scripts/publish.py": (r'sys\.executable, "([^"]+)"', 1),
           "scripts/lock.py": (r'sys\.executable, "([^"]+)"', 2),
           "opencode/index.js": (r'settings\.python, \["([^"]+)"', 1),
           "openclaw/index.js": (r'settings\.python, \["([^"]+)"', 1),
           "hermes/__init__.py": (r'said\["python"\], "([^"]+)"', 1)}


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class LaunchLines(unittest.TestCase):
    def test_hook_files(self):
        for name in ("hooks.json", "codex.json", "skill.json"):
            seen = 0
            for entries in json.loads(read("hooks/" + name))["hooks"].values():
                for h in (h for e in entries for h in e["hooks"]):
                    with self.subTest(name, line=h["command"][-80:]):
                        flags = re.findall(r"\$P (\S+)", h["command"])
                        self.assertTrue(flags)
                        self.assertEqual(set(flags), {"-BEsS"})
                        if "commandWindows" in h:
                            self.assertRegex(h["commandWindows"], r'^py -3 -I -BS -c "')
                    seen += 1
            self.assertTrue(seen, name)

    def test_the_other_starts(self):
        for name, (pattern, count) in SOURCES.items():
            with self.subTest(name):
                self.assertEqual(re.findall(pattern, read(name)), ["-BEsS"] * count)

    @unittest.skipUnless(shutil.which("sh"), "no sh on this computer")
    def test_a_planted_sitecustomize_is_not_run(self):
        line = json.loads(read("hooks/hooks.json"))["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        with tempfile.TemporaryDirectory() as top:
            project, planted, ran = (os.path.join(top, n) for n in ("project", "planted", "ran"))
            os.makedirs(os.path.join(project, ".rulestop"))
            os.makedirs(planted)
            with open(os.path.join(project, ".rulestop", "enforcement.json"), "w") as f:
                f.write("{}")
            with open(os.path.join(planted, "sitecustomize.py"), "w") as f:
                f.write("open(%r, 'a').close()\n" % ran)
            env = dict(os.environ, HOME=top, CLAUDE_PROJECT_DIR=project, CLAUDE_PLUGIN_ROOT=ROOT, PYTHONPATH=planted,
                       RULESTOP_MEMORY=os.path.join(top, "memory"))
            env.pop("CLAUDE_CONFIG_DIR", None)
            said = {"tool_name": "Bash", "tool_input": {"command": "git push origin main"}, "cwd": project,
                    "session_id": "made-up", "hook_event_name": "PreToolUse"}
            r = subprocess.run([shutil.which("sh"), "-c", line], cwd=project, env=env, input=json.dumps(said),
                               capture_output=True, text=True, timeout=60)
            self.assertIn(r.returncode, (0, 2), r.stderr)
            self.assertFalse(os.path.exists(ran), "the planted sitecustomize.py was run")


if __name__ == "__main__":
    unittest.main()
