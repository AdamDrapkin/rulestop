"""CONTRIBUTING.md says how to run the tests. A newcomer types those words, so they are read from the page and run."""
import glob, os, re, subprocess, sys, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
# run in full, the page's way: two small packs whose tests need tests/ and name it in different files
IN_FULL = ("honest-reports", "slips")


# What `discover` does before it runs anything, with the same loader: every file is imported. No test runs, so the
# look at tests/ cannot start this file again.
LOAD = """
import sys, unittest
def each(suite):
    for one in suite:
        yield from each(one) if isinstance(one, unittest.TestSuite) else [one]
found = list(each(unittest.defaultTestLoader.discover(".")))
broken = [str(t._exception) for t in found if type(t).__name__ == "_FailedTest"]
sys.exit("\\n".join(broken) if broken else 0 if found else "no tests found")
"""


def page():
    """The page's command, split into the folder it starts in and the arguments for Python."""
    with open(os.path.join(ROOT, "CONTRIBUTING.md"), encoding="utf-8") as f:
        said = re.search(r"Run the tests: `cd (\S+) && python3 ([^`]+)`, and the same in each folder of `(\S+?)/`", f.read())
    if not said:
        raise AssertionError("CONTRIBUTING.md no longer says how to run the tests in the words this test reads")
    return said.group(1), said.group(2).split(), said.group(3)


def run(folder, args):
    # a newcomer's shell: no PYTHONPATH that could stand in for a missing path line
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable] + args, cwd=os.path.join(ROOT, folder), env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=600)


class Contributing(unittest.TestCase):
    def test_every_folder_the_page_names_can_be_loaded(self):
        first, args, packs = page()
        self.assertEqual(args, ["-m", "unittest", "discover"], "LOAD below no longer stands for the page's command")
        folders = sorted({os.path.relpath(os.path.dirname(f), ROOT)
                          for f in glob.glob(os.path.join(ROOT, packs, "*", "test_*.py"))})
        self.assertTrue(folders)
        for folder in [first] + folders:
            with self.subTest(folder=folder):
                done = run(folder, ["-c", LOAD])
                self.assertEqual(done.returncode, 0, done.stderr[-3000:])

    def test_packs_pass_when_run_the_page_way(self):
        _, args, packs = page()
        for name in IN_FULL:
            with self.subTest(pack=name):
                done = run(os.path.join(packs, name), args)
                self.assertEqual(done.returncode, 0, done.stderr[-3000:])
                self.assertRegex(done.stderr, r"(?m)^Ran [1-9]\d* tests?")


if __name__ == "__main__":
    unittest.main()
