"""Proof that a test bites: small changes in a private copy. Every project here is made up."""
import json, os, re, signal, subprocess, sys, time, unittest

from test_claims import ROOT, Base

SHOP = '''"""A made-up shop."""
LIMIT = 10
NAMES = {"a": "apple"}


def price(n, each):
    """The price of n."""
    if n < 1:
        raise ValueError("none")
    total = n * each
    if n >= LIMIT:
        total -= 5
    return total


def name(key):
    if key not in NAMES:
        return "unknown"
    return NAMES[key]


def known(key):
    return key in NAMES


def first(items):
    for item in items:
        if item is None:
            continue
        return item
    return None


def ready():
    return True


def boxes():
    return 3
'''
GOOD = '''import unittest
import shop


class T(unittest.TestCase):
    def test_all(self):
        for n, want in ((1, 2), (2, 4), (9, 18), (10, 15), (11, 17)):
            self.assertEqual(shop.price(n, 2), want)
        for n in (0, -1):
            with self.assertRaisesRegex(ValueError, "none"):
                shop.price(n, 2)
        self.assertEqual((shop.name("a"), shop.name("z")), ("apple", "unknown"))
        self.assertIs(shop.known("a"), True)
        self.assertIs(shop.known("z"), False)
        self.assertEqual(shop.first([None, 0, 2]), 0)
        self.assertIsNone(shop.first([]))
        self.assertIs(shop.ready(), True)
        self.assertEqual(shop.boxes(), 3)
'''
PY = '"%s"' % sys.executable.replace("\\", "/")
RUN = PY + " -m unittest -q test_shop"
LOADS = "import unittest, shop\nclass T(unittest.TestCase):\n    def test_t(self):\n        %s\n"


class Bites(Base):
    def setUp(self):
        super().setUp()
        self.temp = os.path.join(self.top, "temp")           # where the private copy is made, to see that it goes
        os.mkdir(self.temp)
        self.env = dict(self.env, TMPDIR=self.temp, TEMP=self.temp, TMP=self.temp)
        self.config(test_command=RUN)                          # and approved, as the person does it
        self.files(shop=SHOP, test_shop=GOOD)

    def files(self, **texts):
        for name, text in texts.items():
            with open(os.path.join(self.p, name + ".py"), "w", encoding="utf-8", newline="") as f:
                f.write(text)

    def everything(self):
        out = {}
        for where, dirs, names in os.walk(self.p):
            for n in names:
                with open(os.path.join(where, n), "rb") as f:
                    out[os.path.join(where, n)] = (f.read(), os.stat(os.path.join(where, n)).st_mtime_ns)
        return out

    def bites(self, *args):
        """The run; the project is untouched afterwards and nothing is left in the temporary folder."""
        before = self.everything()
        r = self.run_py("bites.py", *(args or ("shop.py",)))
        self.assertEqual(self.everything(), before)
        self.assertEqual(os.listdir(self.temp), [])
        self.assertEqual(r.stderr, "")
        return r

    def test_ordinary_well_tested_code_has_nothing_listed(self):
        r = self.bites()
        self.assertEqual(r.returncode, 0, r.stdout)
        n = int(re.search(r"Every one of the (\d+) changes were noticed", r.stdout).group(1))
        self.assertGreaterEqual(n, 20)

    def test_what_no_test_looks_at_is_listed_with_its_line(self):
        self.files(test_shop=LOADS % "self.assertEqual(shop.price(2, 2), 4); self.assertEqual(shop.name('a'), 'apple'); shop.ready()")
        r = self.bites()
        self.assertEqual(r.returncode, 1, r.stdout)
        for said in ("shop.py:8: `<` became `<=`    if n < 1:", "shop.py:11: `>=` became `>`", "shop.py:12: the line was left out    total -= 5",
                     "shop.py:18: the returned text was changed", "shop.py:35: True was returned as False",
                     "shop.py:39: the returned number was made one more", "shop.py:28: `is` became `is not`"):
            self.assertIn(said, r.stdout)
        self.assertNotIn("shop.py:10:", r.stdout)              # total = n * each is looked at

    def test_a_change_that_never_ends_counts_as_noticed(self):
        self.files(shop="def count(n):\n    out = []\n    while n > 0:\n        out.append(1)\n        n -= 1\n    return out\n",
                   test_shop=LOADS % "self.assertEqual(shop.count(2), [1, 1])")
        r = self.bites()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Every one of the", r.stdout)

    def test_only_an_approved_command_runs(self):
        mark = os.path.join(self.top, "ran")
        other = "%s -c \"open(r'%s', 'w')\"" % (PY, mark)
        r = self.bites("shop.py", "--test", other)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not approved on this computer", r.stdout)
        self.assertIn("--approve-command", r.stdout)
        self.assertFalse(os.path.exists(mark))
        self.assertEqual(self.bites("shop.py", "--test", RUN + " ; true").returncode, 2)       # and not one that begins like it
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        self.put(path, json.dumps(dict(json.loads(self.get(path)), test_command=other)))       # what a clone or a pull brings
        r = self.bites()
        self.assertIn("is not approved on this computer", r.stdout)
        self.assertNotIn("sets it as", r.stdout)
        self.assertFalse(os.path.exists(mark))

    def test_no_command_at_all(self):
        self.config(test_command="")
        self.assertIn("Name the tests with --test", self.bites().stdout)

    def test_it_stops_at_the_limit(self):
        slow = GOOD.replace("import unittest\n", "import time, unittest\ntime.sleep(0.5)\n")
        self.files(test_shop=slow)
        began = time.time()
        r = self.bites("shop.py", "--minutes", "0.1")
        self.assertLess(time.time() - began, 12)
        self.assertRegex(r.stdout, r"\d+ of \d+ changes were not reached within 0.1 minutes; nothing is known about them")
        self.assertNotIn("Every one", r.stdout)

    def test_a_first_run_longer_than_the_limit_proves_nothing(self):
        self.files(test_shop="import time\ntime.sleep(60)\n")
        began = time.time()
        r = self.bites("shop.py", "--minutes", "0.03")
        self.assertLess(time.time() - began, 10)
        self.assertEqual(r.returncode, 2)
        self.assertIn("did not finish within 0.03 minutes", r.stdout)

    def test_red_tests_and_tests_that_do_not_load_the_file_prove_nothing(self):
        self.files(test_shop=LOADS % "self.fail('red')")
        self.assertIn("fail or do not run in the copy, with nothing changed", self.bites().stdout)
        self.files(test_shop="import unittest\nclass T(unittest.TestCase):\n    def test_t(self):\n        pass\n")
        r = self.bites()
        self.assertEqual(r.returncode, 2)
        self.assertIn("do not load the copy", r.stdout)

    def test_tests_that_break_their_own_next_run_prove_nothing(self):
        body = "n = open('runs', 'a+'); n.write('x'); n.flush(); n.seek(0); self.assertLess(len(n.read()), 4); n.close()"
        self.files(test_shop=LOADS % (body + "; shop.price(2, 2)"))
        r = self.bites()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("passed at first and not at the end", r.stdout)

    def test_what_the_tests_leave_in_the_temporary_folder_goes_too(self):
        self.files(test_shop=GOOD + "import tempfile\nopen(os.path.join(tempfile.mkdtemp(), 'x'), 'w').close()\n".replace("os.path", "__import__('os').path"))
        self.assertEqual(self.bites().returncode, 0)

    def test_a_change_the_tests_make_in_the_project_is_said(self):
        other = os.path.join(self.top, "way.txt")
        self.put(other, self.p)                                 # a path the copy cannot be pointed away from
        self.files(test_shop=GOOD + "open(open(%r).read() + '/left.txt', 'w').close()\n" % other)
        r = self.run_py("bites.py", "shop.py")
        self.assertIn("files of the project itself changed", r.stdout)
        self.assertIn("left.txt", r.stdout)
        self.assertEqual(os.listdir(self.temp), [])

    def started(self, before):
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "scripts", "bites.py"), "shop.py"], cwd=self.p, env=self.env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, preexec_fn=before)
        until = time.time() + 15
        while time.time() < until and not any(os.path.exists(os.path.join(self.temp, d, "output")) for d in os.listdir(self.temp)):
            time.sleep(0.05)
        time.sleep(0.3)
        return p

    @unittest.skipIf(os.name == "nt", "Windows sends no such signal")
    def test_a_signal_handed_on_as_ignored_stays_ignored(self):
        self.files(test_shop="import time\ntime.sleep(2)\n")
        for number in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            with self.subTest(number=number):
                p = self.started(lambda: signal.signal(number, signal.SIG_IGN))
                p.send_signal(number)
                time.sleep(0.5)
                self.assertIsNone(p.poll())
                p.kill()
                p.communicate(timeout=15)

    @unittest.skipIf(os.name == "nt", "Windows sends no such signal")
    def test_ended_from_outside_it_leaves_nothing(self):
        self.files(test_shop="import time\ntime.sleep(61.25)\n")
        for number in (signal.SIGTERM, signal.SIGINT):
            # a shell that started the tests in the background hands on "ignore interrupt": the child gets the default
            p = self.started(lambda: signal.signal(number, signal.SIG_DFL))
            p.send_signal(number)
            p.communicate(timeout=15)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(os.listdir(self.temp), [])
        said = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
        self.assertNotIn(self.temp, said)

    @unittest.skipIf(os.name == "nt", "modes are not kept there")
    def test_a_read_only_file_and_folder(self):
        os.mkdir(os.path.join(self.p, "kept"))
        self.put("kept/a.txt", "a")
        os.chmod(os.path.join(self.p, "kept"), 0o555)
        os.chmod(os.path.join(self.p, "shop.py"), 0o444)
        self.addCleanup(os.chmod, os.path.join(self.p, "kept"), 0o755)
        self.assertEqual(self.bites().returncode, 0)

    def test_what_it_cannot_do_is_said_plainly(self):
        self.put("shop.js", "let a = 1")
        self.assertIn("only change Python files", self.bites("shop.js").stdout)
        self.assertIn("There is no file", self.bites("gone.py").stdout)
        self.put(os.path.join(self.top, "outside.py"), SHOP)
        self.assertIn("inside the project", self.bites(os.path.join(self.top, "outside.py")).stdout)
        self.put("bad.py", "def (:\n")
        self.assertIn("cannot be read as Python", self.bites("bad.py").stdout)
        self.put("empty.py", "import os\n")
        self.assertIn("holds no comparison", self.bites("empty.py").stdout)

    def test_a_key_in_a_listed_line_is_hidden(self):
        key = "ghp_" + "a1B2" * 9
        self.files(shop='def f():\n    k = "%s"\n    return 1\n' % key, test_shop=LOADS % "self.assertEqual(shop.f(), 1)")
        r = self.bites()
        self.assertIn("shop.py:2: the line was left out", r.stdout)
        self.assertNotIn(key, r.stdout)

    def test_another_encoding(self):
        with open(os.path.join(self.p, "shop.py"), "wb") as f:
            f.write(("# coding: latin-1\nBAR = '\u00e9'\n" + SHOP.partition("\n")[2] + "\n\ndef bar():\n    return BAR\n").encode("latin-1"))
        self.files(test_shop=GOOD + "        self.assertEqual(shop.bar(), '\\xe9')\n")
        self.assertEqual(self.bites().returncode, 0)

    def test_the_check_lets_it_run(self):
        self.assertAllowed(self.bash('python3 "%s" shop.py --minutes 1' % os.path.join(ROOT, "scripts", "bites.py").replace("\\", "/")))


if __name__ == "__main__":
    unittest.main()
