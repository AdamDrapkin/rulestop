"""The one command for the office tests (scripts/office_tests.mjs), tried on small made-up test files."""
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "office_tests.mjs")
HEAD = "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
FILES = {
    "good.test.mjs": "test('adds', () => assert.equal(1 + 1, 2));\n"
                     "test('later', { skip: 'no such thing here' }, () => {});\n"
                     "test('not yet', { todo: true }, () => assert.fail('x'));\n",
    "bad.test.mjs": "test('is wrong', () => assert.equal(1, 2));\n",
    "crash.test.mjs": "test('before the end', () => {});\nsetTimeout(() => process.exit(7), 50);\n"
                      "test('cut off', () => new Promise((ok) => setTimeout(ok, 5000)));\n",
    "empty.test.mjs": "",
    "hang.test.mjs": "import { spawn } from 'node:child_process';\nimport fs from 'node:fs';\n"
                     "test('never ends', async () => {\n"
                     "  const c = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], { detached: true, stdio: 'ignore' });\n"
                     "  fs.writeFileSync(process.env.PID_FILE, String(c.pid));\n"
                     "  await new Promise(() => setInterval(() => {}, 1000));\n});\n",
    "own.test.mjs": "import fs from 'node:fs';\nimport os from 'node:os';\nimport path from 'node:path';\n"
                    "test('has its own port and temporary folder', () => {\n"
                    "  fs.writeFileSync(path.join(process.env.SEEN, path.basename(import.meta.url)),\n"
                    "    process.env.OFFICE_PORT + '\\n' + os.tmpdir());\n});\n",
}
FILES["own2.test.mjs"] = FILES["own.test.mjs"]


@unittest.skipUnless(shutil.which("node"), "no node here")
class OfficeRunner(unittest.TestCase):
    def setUp(self):
        # left behind on purpose: nothing here deletes a folder
        self.dir = tempfile.mkdtemp(prefix="office-runner-")
        self.seen = tempfile.mkdtemp(prefix="office-seen-")
        for name, body in FILES.items():
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                f.write(HEAD + body if body else "")

    def run_it(self, *args):
        env = dict(os.environ, SEEN=self.seen, PID_FILE=os.path.join(self.seen, "pid"))
        env.pop("OFFICE_PLAYWRIGHT", None)
        done = subprocess.run(["node", SCRIPT, "--dir", self.dir] + list(args), cwd=ROOT, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return done.returncode, done.stdout, done.stdout.strip().splitlines()[-1] if done.stdout.strip() else done.stderr

    def test_every_kind_of_end_is_counted(self):
        code, out, last = self.run_it("--timeout", "8", "--jobs", "4")
        self.assertEqual(code, 1, out)
        self.assertIn("OFFICE_PLAYWRIGHT is not set", out.splitlines()[0])
        for words in ("bad.test.mjs: is wrong", "hang.test.mjs: ran over", "crash.test.mjs", "empty.test.mjs: no results"):
            self.assertIn(words, out)
        self.assertRegex(last, r"^tests \d+, passed \d+, failed \d+, skipped 1 \(no such thing here: 1\), todo 1")
        self.assertGreaterEqual(int(re.search(r"failed (\d+)", last).group(1)), 4, out)
        if os.name != "nt":
            with open(os.path.join(self.seen, "pid")) as f:
                pid = int(f.read())
            for _ in range(50):
                if not alive(pid):
                    break
                time.sleep(0.1)
            self.assertFalse(alive(pid), "what the hung test started is still running")

    def test_a_skip_with_no_reason_names_its_file(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'bare.test.mjs').write_text(
                "import test from 'node:test';\ntest('bare', { skip: true }, () => {});\n")
            out = subprocess.run(['node', str(Path(__file__).resolve().parents[1] / 'scripts' / 'office_tests.mjs'),
                                  '--dir', folder], capture_output=True, text=True, timeout=60).stdout
        self.assertIn('no reason given, in bare.test.mjs: 1', out.strip().splitlines()[-1])

    def test_named_files_only_each_part_apart(self):
        code, out, last = self.run_it("own.test.mjs", os.path.join(self.dir, "own2.test.mjs"), "--jobs", "2")
        self.assertEqual(code, 0, out)
        self.assertEqual(last, "tests 2, passed 2, failed 0, skipped 0, todo 0, cancelled 0")
        got = []
        for name in ("own.test.mjs", "own2.test.mjs"):
            with open(os.path.join(self.seen, name)) as f:
                got.append(f.read().split("\n"))
        self.assertNotEqual(got[0][0], got[1][0])
        self.assertNotEqual(got[0][1], got[1][1])

    def test_a_name_that_is_not_there_fails(self):
        code, out, last = self.run_it("nothing.test.mjs")
        self.assertNotEqual(code, 0, out)


def alive(pid):
    try:
        with open("/proc/%d/stat" % pid) as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        if os.path.isdir("/proc/self"):
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


if __name__ == "__main__":
    unittest.main()
