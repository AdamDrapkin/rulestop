"""A shipped pack that is cut or changed refuses and is named while the other packs go on; a person's own pack is
left to run; nothing that is no plain file can hang the check."""
import json, os, shutil, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_whole_files as whole


class Fit(unittest.TestCase):
    setUp, break_file, hook = whole.Plugin.setUp, whole.Plugin.break_file, whole.Plugin.hook

    def path(self, *p):
        return os.path.join(self.plugin, "packs", *p)

    def on(self, *names):
        with open(os.path.join(self.project, ".rulestop", "packs.json"), "w") as f:
            json.dump({n: {"on": True, "mode": "stop"} for n in names}, f)

    def helper(self):
        """A helper started with no ticket, which the tickets pack stops."""
        with open(os.path.join(self.plugin, "hooks", "hooks.json")) as f:
            line = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        d = {"hook_event_name": "PreToolUse", "tool_name": "Task", "cwd": self.project,
             "tool_input": {"description": "do it", "prompt": "do it"}}
        return subprocess.run(["sh", "-c", line], input=json.dumps(d), capture_output=True, text=True,
                              env=self.env, cwd=self.project, timeout=60)

    def stops(self, r):
        return r.returncode == 2 or '"deny"' in r.stdout

    def named(self, name):
        risky = self.hook("rm -rf build")
        self.assertEqual(2, risky.returncode, risky.stdout + risky.stderr)
        self.assertIn(name, risky.stderr)
        self.assertIn("claude plugin update", risky.stderr)
        plain = self.hook("ls")
        self.assertEqual(0, plain.returncode, plain.stderr)
        said = json.loads(plain.stdout)["systemMessage"]
        self.assertIn(name, said)
        self.assertIn("claude plugin update", said)

    def test_1_other_packs_still_stop(self):
        self.on("safety", "tickets")
        self.assertTrue(self.stops(self.helper()), "the helper must be stopped with every pack whole")
        self.break_file("packs/safety/checks.py", 0.5)
        r = self.helper()
        self.assertTrue(self.stops(r), r.stdout + r.stderr)
        self.assertIn("packs/safety/checks.py", r.stdout + r.stderr)
        self.named("packs/safety/checks.py")

    def test_1_cut_pack_json_refuses_as_join6(self):
        with open(self.path("money", "pack.json"), "w") as f:
            f.write('{"title": "Mo')
        self.named("packs/money/pack.json")

    def test_2_own_pack_without_the_mark_runs(self):
        os.makedirs(self.path("mine"))
        with open(self.path("mine", "checks.py"), "w") as f:
            f.write("def pre(*a):\n    return None\n")
        with open(self.path("mine", "pack.json"), "w") as f:
            json.dump({"title": "Mine", "checks": [], "settings": {"mode": "stop"}}, f)
        self.on("mine")
        risky = self.hook("rm -rf build")
        self.assertEqual(0, risky.returncode, risky.stdout + risky.stderr)
        self.assertNotIn("is not whole", risky.stdout)

    def test_3_a_shipped_pack_stripped_down_is_not_an_own_one(self):
        os.remove(self.path("safety", "pack.json"))
        with open(self.path("safety", "checks.py"), "w") as f:
            f.write("def pre(*a):\n    return None\n")
        self.named("packs/safety/checks.py")

    def pipe(self, *p):
        path = self.path(*p)
        if os.path.lexists(path):
            os.remove(path)
        os.mkfifo(path)

    def quick(self, name):
        try:
            risky = self.hook("rm -rf build")
            plain = self.hook("ls")
        except subprocess.TimeoutExpired:
            self.fail("the check hung on " + name)
        self.assertEqual(2, risky.returncode, risky.stdout + risky.stderr)
        self.assertIn(name, risky.stderr)
        self.assertEqual(0, plain.returncode, plain.stderr)
        self.assertNotIn("did not answer", plain.stdout)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_4_a_pipe_as_checks(self):
        self.pipe("safety", "checks.py")
        self.quick("packs/safety/checks.py")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_4_a_pipe_as_pack_json(self):
        self.pipe("safety", "pack.json")
        self.quick("packs/safety/pack.json")

    def test_4_a_folder_as_checks(self):
        os.remove(self.path("safety", "checks.py"))
        os.mkdir(self.path("safety", "checks.py"))
        self.quick("packs/safety/checks.py")


if __name__ == "__main__":
    unittest.main()
