"""Proof that a test can fail: one branch of a copy is broken at a time. Every project here is made up."""
import json, os, sys, unittest

from test_claims import Base

# ordinary code, every branch and return of it tested below: nothing here may be listed
PRICE = '''import math

RATE = 0.06
NAMES = {"a": "apple", "b": "ferns"}


def tax(amount):
    """Tax on an amount."""
    return round(amount * RATE, 2)


def total(items):
    amount = 0
    for item in items:
        amount += item
    return amount + tax(amount)


def label(key):
    if key in NAMES:
        return NAMES[key]
    return "unknown"


def size(n):
    return "big" if n > 10 else "small"


def evens(numbers):
    return [n for n in numbers
            if n % 2 == 0]


def countdown(n):
    out = []
    while n > 0:
        out.append(n)
        n -= 1
    return out


def nothing():
    return None
'''
PRICE_TEST = '''import unittest
import price


class T(unittest.TestCase):
    def test_all(self):
        self.assertEqual(price.tax(100), 6.0)
        self.assertEqual(price.total([1, 2]), 3.18)
        self.assertEqual(price.label("a"), "apple")
        self.assertEqual(price.label("z"), "unknown")
        self.assertEqual(price.size(11), "big")
        self.assertEqual(price.size(2), "small")
        self.assertEqual(price.evens([1, 2, 3, 4]), [2, 4])
        self.assertEqual(price.countdown(2), [2, 1])
        self.assertIsNone(price.nothing())
'''
RUN = "%s -m unittest -q test_price" % ('"%s"' % sys.executable.replace("\\", "/"))


class Prove(Base):
    setup_rules = False

    def files(self, **texts):
        for name, text in texts.items():
            path = os.path.join(self.p, name.replace("__", os.sep) + ".py")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)

    def prove(self, program="price.py", test=RUN, *more):
        return self.run_py("prove.py", program, "--test", test, *more)

    def everything(self):
        out = {}
        for folder, _, names in os.walk(self.p):
            if ".git" in folder.split(os.sep):
                continue
            for name in names:
                with open(os.path.join(folder, name), "rb") as f:
                    out[os.path.join(folder, name)] = f.read()
        return out

    def test_a_well_tested_program_has_nothing_listed(self):
        self.files(price=PRICE, test_price=PRICE_TEST)
        self.assertGreater(len([line for line in PRICE.split("\n") if line.strip()]), 20)
        r = self.prove()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Every one of the 11 breaks was noticed", r.stdout)
        self.assertNotIn("price.py:", r.stdout)

    def test_a_branch_no_test_looks_at_is_listed_with_file_and_line(self):
        self.files(price=PRICE + "\n\ndef free(n):\n    if n > 100:\n        return 0\n    return n\n",
                   test_price=PRICE_TEST)
        before = self.everything()
        r = self.prove()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for words in ("price.py:47: the condition was turned round", "price.py:48: the return was emptied",
                      "price.py:49: the return was emptied", "3 of 14 breaks were noticed by no test"):
            self.assertIn(words, r.stdout)
        self.assertEqual(self.everything(), before)          # the person's files are not touched

    def test_another_language_is_said_plainly(self):
        self.files(test_price=PRICE_TEST)
        with open(os.path.join(self.p, "price.js"), "w") as f:
            f.write("module.exports = 1\n")
        r = self.prove("price.js")
        self.assertEqual(r.returncode, 2)
        self.assertIn("can only break Python", r.stdout)

    def test_it_stops_at_the_limit_and_says_how_much_it_did_not_reach(self):
        slow = PRICE_TEST + "\nimport time\ntime.sleep(1)\n"
        self.files(price=PRICE, test_price=slow)
        r = self.prove("price.py", RUN, "--minutes", "0.06")
        self.assertIn("of 11 breaks were not reached", r.stdout, r.stdout + r.stderr)
        self.assertNotIn("Every one", r.stdout)

    def test_with_time_for_no_break_it_does_not_say_noticed(self):
        self.files(price=PRICE, test_price=PRICE_TEST + "\nimport time\ntime.sleep(3)\n")
        r = self.prove("price.py", RUN, "--minutes", "0.08")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("noticed", r.stdout)
        self.assertIn("No break was tried", r.stdout)

    def test_a_break_that_loops_for_ever_counts_as_noticed(self):
        self.files(price="def down(n):\n    while n > 0:\n        n -= 1\n    return n\n",
                   test_price="import unittest, price\nclass T(unittest.TestCase):\n    def test_d(self):\n"
                              "        self.assertEqual(price.down(2), 0)\n        self.assertEqual(price.down(-1), -1)\n")
        r = self.prove("price.py", RUN, "--minutes", "1")
        self.assertIn("Every one of the 2 breaks was noticed", r.stdout, r.stdout + r.stderr)

    def test_a_file_outside_the_project_is_not_taken(self):
        self.files(test_price=PRICE_TEST)
        outside = os.path.join(self.top, "other.py")
        with open(outside, "w") as f:
            f.write("x = 1\n")
        r = self.prove(outside)
        self.assertEqual(r.returncode, 2)
        self.assertIn("inside the folder", r.stdout)

    def test_red_tests_prove_nothing(self):
        self.files(price=PRICE, test_price=PRICE_TEST.replace("6.0", "7.0"))
        r = self.prove()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("fail or do not run in the copy, with nothing broken", r.stdout)
        self.assertNotIn("noticed", r.stdout)

    def test_a_command_that_is_not_there_proves_nothing(self):
        self.files(price=PRICE)
        r = self.prove("price.py", "no-such-test-runner-here")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("fail or do not run", r.stdout)

    def test_tests_that_never_load_the_file_prove_nothing(self):
        self.files(price=PRICE, test_other="import unittest\nclass T(unittest.TestCase):\n    def test_o(self):\n        pass\n")
        r = self.prove("price.py", '"%s" -m unittest -q test_other' % sys.executable.replace("\\", "/"))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("do not load", r.stdout)
        self.assertNotIn("noticed", r.stdout)

    def test_an_environment_deeper_down_is_there_in_the_copy_too(self):
        self.files(price=PRICE, test_price=PRICE_TEST + "\nimport os\nassert os.path.isfile('tools/env/pyvenv.cfg')\n")
        os.makedirs(os.path.join(self.p, "tools", "env"))
        open(os.path.join(self.p, "tools", "env", "pyvenv.cfg"), "w").close()
        r = self.prove()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_command_that_hides_a_failure_proves_nothing(self):
        self.files(price=PRICE, test_price=PRICE_TEST)
        r = self.prove("price.py", RUN + " || exit 0")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("hides a failure", r.stdout)

    def test_ordinary_green_ways_of_running_tests_are_not_called_red(self):
        """Twenty layouts and commands that pass where they are must pass in the copy too."""
        py = '"%s"' % sys.executable.replace("\\", "/")
        body = "import unittest, lib\nclass T(unittest.TestCase):\n    def test_f(self):\n        self.assertEqual(lib.f(1), 2)\n"
        self.files(lib="def f(n):\n    return n + 1\n", test_lib=body, check="import lib\nassert lib.f(1) == 2\n",
                   tests__test_in=body, tests__run="import os, sys\nsys.path.insert(0, os.getcwd())\nimport lib\nassert lib.f(1) == 2\n")
        unit = py + " -m unittest"
        here = os.path.realpath(self.p).replace("\\", "/")
        commands = [unit, unit + " -q test_lib", unit + " -v test_lib", unit + " test_lib.T", unit + " test_lib.T.test_f",
                    unit + " discover", unit + " discover -q", unit + " discover -p 'test_lib*'", unit + " discover -s . -t .",
                    py + " check.py", py + " -B check.py", py + " -W error check.py", py + " -O test_lib.py -h",
                    py + " tests/run.py", py + " ./check.py", py + ' -c "import lib; assert lib.f(1) == 2"',
                    py + " -m check", "cd tests && " + py + ' -c "import sys; sys.path.insert(0, \'..\'); import lib; assert lib.f(1)"',
                    py + ' "%s/check.py"' % here, py + " check.py && " + py + " check.py", py + " -u check.py"]
        self.assertGreaterEqual(len(commands), 20)
        wrong = []
        for command in commands:
            if os.name == "nt" and "'" in command:
                continue
            r = self.prove("lib.py", command)
            if "Nothing is proved" in r.stdout and "-h" not in command:
                wrong.append((command, r.stdout))
        self.assertEqual(wrong, [])


class SeenRed(Base):
    def ran(self, command, failed=False):
        self.run_py("record.py", stdin=json.dumps({"hook_event_name": "PostToolUseFailure" if failed else "PostToolUse",
                    "session_id": "s1", "tool_name": "Bash", "tool_input": {"command": command}}))

    def report(self):
        r = self.run_py("prove.py", "--seen")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_a_red_run_before_the_green_one_is_said(self):
        self.ran("pytest tests/a.py", True)
        self.ran("pytest tests/a.py")
        self.ran("npm test")
        self.ran("go test ./...", True)
        self.ran("cargo test")             # red only after it had passed
        self.ran("cargo test", True)
        out = self.report()
        for line in ("seen failing first: pytest tests/a.py", "never seen failing: npm test",
                     "only seen failing, never passed: go test ./...", "never seen failing: cargo test"):
            self.assertIn(line, out)
        logs = os.path.join(self.p, ".rulestop", "log")
        text = "".join(open(os.path.join(logs, n), encoding="utf-8").read() for n in os.listdir(logs))
        self.assertIn("seen failing first: pytest tests/a.py", text)

    def test_ordinary_commands_are_not_taken_for_test_runs(self):
        for command in ("ls -l", "git status", "git log --oneline", "cat tests/a.py", "grep -r test .", "rm tests/old.py",
                        "python3 app.py", "npm install", "npm install jest", "npm run build", "make latest", "cd tests",
                        "vim test_a.py", "pip install pytest", "echo pytest", "pytest --help", "pytest --version",
                        "docker pull pytest", "git commit -m 'add tests'", "wc -l test_a.py", "mkdir tests",
                        "pytest -q | tail -3", "pytest; echo done"):
            self.ran(command)
        self.assertIn("No test run is on record", self.report())

    def test_the_project_s_own_test_command_counts_and_a_prove_run_says_it(self):
        self.config(test_command="./verify-all")
        self.ran("./verify-all", True)
        self.ran("./verify-all")
        self.assertIn("seen failing first: ./verify-all", self.report())

    def test_after_a_proof_it_says_whether_that_command_was_seen_failing(self):
        with open(os.path.join(self.p, "lib.py"), "w") as f:
            f.write("def f(n):\n    return n\n")
        with open(os.path.join(self.p, "check.py"), "w") as f:
            f.write("import lib\nassert lib.f(1) == 1\n")
        command = "python3 check.py" if os.name != "nt" else "python check.py"
        r = self.run_py("prove.py", "lib.py", "--test", command)
        self.assertIn("never seen failing: " + command, r.stdout, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
