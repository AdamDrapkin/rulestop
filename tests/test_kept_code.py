"""A check that is changed answers at once. Python keeps a compiled copy of a file and trusts it while the file's
length and its second of change are the same, -B or not, so a check changed inside that second kept answering as before."""
import os, shutil, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASK = "import sys; sys.path.insert(0, sys.argv[1]); import packs; print(packs.module(sys.argv[2]).answer())"


class Changed(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        shutil.copytree(os.path.join(ROOT, "scripts"), os.path.join(self.top, "scripts"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        self.check = os.path.join(self.top, "packs", "mine", "checks.py")
        os.makedirs(os.path.dirname(self.check))
        os.mkdir(os.path.join(self.top, "home"))
        self.env = dict(os.environ, HOME=os.path.join(self.top, "home"))
        for name in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX"):
            self.env.pop(name, None)

    def write(self, word):
        with open(self.check, "w", encoding="utf-8") as f:
            f.write("def answer():\n    return %r\n" % word)
        return int(os.stat(self.check).st_mtime)

    def ask(self, *flags):
        r = subprocess.run([sys.executable, *flags, "-c", ASK, os.path.join(self.top, "scripts"), "mine"],
                           env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_the_new_one_answers_when_the_length_and_the_second_are_the_same(self):
        for _ in range(5):                       # again on a slow machine, until both writes fall in one second
            time.sleep(1.02 - time.time() % 1)
            first = self.write("old")
            self.assertEqual(self.ask(), "old")  # run without -B: Python keeps a compiled copy
            if self.write("new") == first:
                break
        else:
            self.fail("the two writes never fell in one second")
        self.assertEqual(self.ask("-B"), "new")  # the way a hook runs it
        self.assertEqual(self.ask(), "new")

    def test_an_unchanged_check_answers_from_the_kept_copy_and_without_one(self):
        self.write("old")
        for flags in (("-B",), (), ("-B",), ()):
            self.assertEqual(self.ask(*flags), "old")


if __name__ == "__main__":
    unittest.main()
