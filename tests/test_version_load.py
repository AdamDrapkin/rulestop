"""A pack folder that is not there is said; the release record is not written over under the same number."""
import json, os, shutil, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_whole_files import ROOT, Plugin

WHY = "rm -rf ../elsewhere"


class Missing(Plugin):
    def gone(self, *path):
        p = os.path.join(self.plugin, *path)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)

    def said(self, name):
        risky = self.hook("rm -rf build")
        self.assertEqual(2, risky.returncode, risky.stdout + risky.stderr)
        self.assertIn(name, risky.stderr)
        self.assertEqual(0, self.hook("ls").returncode)
        d = subprocess.run([sys.executable, os.path.join(self.plugin, "scripts", "doctor.py")], cwd=self.project,
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertIn("Not whole: " + name, d.stdout)

    def test_folder(self):
        self.gone("packs", "safety")
        self.said("packs/safety/checks.py")

    def test_every_pack(self):
        self.gone("packs", "money")
        self.said("packs/money/checks.py")

    def test_pack_json(self):
        self.gone("packs", "safety", "pack.json")
        self.said("packs/safety/pack.json")

    def test_all_packs(self):
        self.gone("packs")
        self.said("packs/")

    def test_lists_are_the_folders(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        real = sorted(n for n in os.listdir(os.path.join(ROOT, "packs")) if os.path.isdir(os.path.join(ROOT, "packs", n)))
        for script in ("backstop.py", "doctor.py"):
            with open(os.path.join(ROOT, "scripts", script), encoding="utf-8") as f:
                line = [l for l in f.read().split("\n") if l.startswith("PACKS = ")][0]
            self.assertEqual(real, sorted(line.split('"')[1].split()), script)


class Published(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.top = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.top, True)
        for part in (".claude-plugin", "scripts"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(self.top, part),
                            ignore=shutil.ignore_patterns("__pycache__"))

    def published(self):
        return subprocess.run([sys.executable, os.path.join(self.top, "scripts", "release.py"), "--published"],
                              capture_output=True, text=True, timeout=60)

    def record(self):
        with open(os.path.join(self.top, "released.json"), encoding="utf-8") as f:
            return f.read()

    def test_refuses_same_number(self):
        self.assertEqual(0, self.published().returncode)        # the first record
        before = self.record()
        self.assertEqual(0, self.published().returncode)        # nothing differs
        with open(os.path.join(self.top, "scripts", "new.py"), "w") as f:
            f.write("x = 1\n")
        r = self.published()
        self.assertNotEqual(0, r.returncode, r.stdout)
        self.assertIn("number", r.stdout + r.stderr)
        self.assertEqual(before, self.record())
        with open(os.path.join(self.top, ".claude-plugin", "plugin.json")) as f:
            d = json.load(f)
        d["version"] = "9.0.0"
        with open(os.path.join(self.top, ".claude-plugin", "plugin.json"), "w") as f:
            json.dump(d, f)
        self.assertEqual(0, self.published().returncode)
        self.assertIn("new.py", self.record())


if __name__ == "__main__":
    del Plugin
    unittest.main()
