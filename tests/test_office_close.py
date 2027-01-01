"""An office test whose browser cannot start, or cannot open a page, must still end: its server is closed."""
import glob
import os
import shutil
import signal
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NO = "async () => { throw new Error('stand-in: no browser here'); }"
# Two stand-ins for Playwright: one whose browser does not start, one whose browser starts and opens nothing.
STAND_INS = {
    "no-launch": NO,
    "no-page": "async () => ({ newContext: %s, newPage: %s, close: async () => {} })" % (NO, NO),
}
LIMIT = 90


def run(path, lib):
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if not k.startswith("NODE_TEST")}
        env.update(OFFICE_PLAYWRIGHT=lib, TMPDIR=tmp)
        p = subprocess.Popen(["node", "--test", path], cwd=ROOT, env=env, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            return p.wait(timeout=LIMIT)
        except subprocess.TimeoutExpired:
            return None
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)  # only the group this run started
            except ProcessLookupError:
                pass
            p.wait()


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class OfficeTestsEnd(unittest.TestCase):
    def test_every_browser_test_file_ends_without_a_browser(self):
        files = []
        for path in sorted(glob.glob(os.path.join(ROOT, "office", "test", "*.test.mjs"))):
            with open(path, encoding="utf-8") as f:
                if "OFFICE_PLAYWRIGHT" in f.read():
                    files.append(path)
        self.assertTrue(files)
        with tempfile.TemporaryDirectory() as tmp:
            jobs = []
            for name, launch in STAND_INS.items():
                lib = os.path.join(tmp, name + ".mjs")
                with open(lib, "w", encoding="utf-8") as f:
                    f.write("const kind = { launch: %s, executablePath: () => '/nowhere' };\n"
                            "export default { chromium: kind, webkit: kind, firefox: kind };\n" % launch)
                jobs += [(name, path, "file://" + lib) for path in files]
            with ThreadPoolExecutor(12) as pool:
                codes = list(pool.map(lambda j: run(j[1], j[2]), jobs))
        ended = {(name, os.path.basename(path)): code for (name, path, _), code in zip(jobs, codes)}
        self.assertEqual([], sorted(k for k, code in ended.items() if code is None), "these never ended")
        for name in STAND_INS:
            self.assertNotEqual(0, ended[name, "sizes-browser.test.mjs"])


if __name__ == "__main__":
    unittest.main()
