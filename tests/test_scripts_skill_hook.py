"""skill_hook.py writes only when asked in so many words, and says what it did. Run on a copy of the two hook files."""
import json, os, shutil, subprocess, sys, tempfile, unittest

from test_claims import ROOT


class Copy(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.top, True)
        os.mkdir(os.path.join(self.top, "scripts"))
        shutil.copy(os.path.join(ROOT, "scripts", "skill_hook.py"), os.path.join(self.top, "scripts"))
        shutil.copy(os.path.join(ROOT, "scripts", "own_code.py"), os.path.join(self.top, "scripts"))
        shutil.copytree(os.path.join(ROOT, "hooks"), os.path.join(self.top, "hooks"))
        self.path = os.path.join(self.top, "hooks", "hooks.json")
        data = json.loads(self.read("hooks.json"))
        data["hooks"]["PreToolUse"][0]["hooks"][0]["command"] += " # new"
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def read(self, name):
        with open(os.path.join(self.top, "hooks", name), encoding="utf-8") as f:
            return f.read()

    def run_it(self, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(self.top, "scripts", "skill_hook.py")] + list(args),
                              capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_help_and_a_wrong_word_write_nothing(self):
        before = self.read("skill.json")
        r = self.run_it("--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--check", r.stdout)
        r = self.run_it("--chek")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Nothing was written", r.stdout)
        self.assertEqual(self.read("skill.json"), before)

    def test_it_says_what_it_did(self):
        self.assertEqual(self.run_it("--check").returncode, 1)
        self.assertIn("Wrote hooks/skill.json", self.run_it().stdout)
        self.assertIn("nothing was written", self.run_it().stdout.lower())
        self.assertEqual(self.run_it("--check").returncode, 0)

    def test_a_broken_file_is_named(self):
        with open(self.path, "w") as f:
            f.write("{")
        r = self.run_it()
        self.assertEqual(r.returncode, 1)
        self.assertIn("hooks/hooks.json", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
