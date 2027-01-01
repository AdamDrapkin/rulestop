"""look.mjs: a built page opened in a real browser. The pages are made up, one good and one for each fault.

A browser is used only where RULESTOP_BROWSER_MODULES names a node_modules folder that holds playwright
(and axe-core). Without it these tests are skipped: nothing is installed for them."""
import os, shutil, subprocess, sys, tempfile, unittest

from test_claims import ROOT

LOOK = os.path.join(ROOT, "skills", "page-walk-review", "scripts", "look.mjs")
NODE = shutil.which("node")
MODULES = os.environ.get("RULESTOP_BROWSER_MODULES", "")
BROWSER = bool(NODE and MODULES and os.path.isdir(os.path.join(MODULES, "playwright")))
AXE = BROWSER and os.path.isdir(os.path.join(MODULES, "axe-core"))
NONE = "skipped, no browser here"

PICTURE = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40"/></svg>'


def html(body, head=""):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1"><title>A made-up shop</title>'
            '<link rel="icon" href="data:,"><style>body{margin:16px;font:16px/1.5 sans-serif;color:#111;'
            'background:#fff}a.big,button{display:inline-block;min-width:48px;min-height:48px}</style>%s</head>'
            '<body><main><h1>A made-up shop</h1>%s</main></body></html>' % (head, body))


# What a good page may hold and no check may stop.
GOOD = html('''
<p>Ferns are potted here each morning, and <a href="/two">the second page</a> says when.</p>
<p><a class="big" href="/two.html#hours">Hours</a> <a class="big" href="#top">Back up</a></p>
<p id="order">Order at the counter or by telephone on any weekday.</p>
<p><a class="big" href="#order">How to order</a> <a class="big" href="tel:+10000000000">Call</a></p>
<img src="/fern.svg" alt="A fern" width="40" height="40">
<p style="position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);font-size:8px">For readers</p>
<ul><li style="margin:30px 0"><a href="/">Home, a small link with room round it</a></li></ul>
<div style="height:1600px"></div>
<p class="late">This line fades in where scripts run and is there without them too.</p>
<form hidden id="zip"><label>A form marked hidden until its script is there</label></form>
<div role="status" id="hello"></div>
<p id="count">We have potted 400 ferns.</p>
<script>
  document.getElementById("zip").hidden = false
  document.getElementById("hello").textContent = "A note that only a script writes, in a status box."
  document.getElementById("count").textContent = "We have potted 412 ferns."
</script>''')

FAULTS = {
    "noscript": html('<div id="x"></div><script>document.getElementById("x").textContent = '
                     '"Our opening hours are written by a script."</script>'),
    "hidden": html('<p id="p" style="opacity:0">This paragraph waits for a script to show it.</p>'
                   '<script>document.getElementById("p").style.opacity = 1</script>'),
    "wide": html('<div style="width:900px;height:20px;background:#eee">a wide strip</div>'),
    "picture": html('<img src="/gone.png" alt="A pot" width="40" height="40">'),
    "request": html('<script>fetch("/missing.json")</script><p>A page that asks for a file.</p>'),
    "console": html('<script>console.error("the basket broke")</script><script>nothingThere()</script>'),
    "small": html('<p style="font-size:9px">Terms in very small print.</p>'),
    "tap": html('<p><a href="/" style="display:inline-block;width:14px;height:14px;font-size:14px;'
                'overflow:hidden">a</a><a href="/two" style="display:inline-block;width:14px;height:14px;'
                'font-size:14px;overflow:hidden">b</a></p>'),
    "pale": html('<p style="color:#ddd">Words too pale to read on white.</p>'),
    "picture-behind": html('<p style="background:linear-gradient(#000,#fff);color:#777">Words over a shade.</p>'),
    "dead": html('<p><a class="big" href="/nowhere">Menu</a> <a class="big" href="#nothing">Jobs</a></p>'),
}


def write(folder, name, text):
    path = os.path.join(folder, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# Node looks for a package in every folder above the one it is run from, so a node_modules higher up (in the home
# folder, say, which holds the temp folder here) lends the script what a test says is not there. These names are
# not found while the script runs, wherever they lie.
NOT_THERE = """const Module = require('module')
const found = Module._resolveFilename
Module._resolveFilename = function (name, ...more) {
  if (%s.includes(name)) throw Object.assign(new Error('Cannot find module ' + name), { code: 'MODULE_NOT_FOUND' })
  return found.call(this, name, ...more)
}
"""
BROWSERS = ["playwright", "@playwright/test", "playwright-core"]


def node_without(folder, names):
    """node, told that these packages are nowhere. The file that tells it is written into folder."""
    path = os.path.join(folder, "not-there.cjs")
    with open(path, "w", encoding="utf-8") as f:
        f.write(NOT_THERE % names)
    return [NODE, "--require", path]


def look(*args, cwd, modules=True, timeout=55, node=None):
    env = dict(os.environ)
    env.pop("NODE_PATH", None)
    if modules:
        env["NODE_PATH"] = MODULES
    return subprocess.run((node or [NODE]) + [LOOK] + list(args), cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def site(folder, pages):
    write(folder, "fern.svg", PICTURE)
    for name, text in pages.items():
        write(folder, name, text)


@unittest.skipUnless(BROWSER, NONE)
class Good(unittest.TestCase):
    def test_a_good_page_has_no_fault(self):
        with tempfile.TemporaryDirectory() as d:
            site(d, {"index.html": GOOD, "two.html": html('<p id="hours">Open from seven.</p>'
                                                          '<p><a class="big" href="/">Home</a></p>')})
            r = look(d, cwd=d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("No fault found by these checks on 2 page(s)", r.stdout)
        self.assertNotIn("compliant", r.stdout.lower())


@unittest.skipUnless(BROWSER, NONE)
class Faults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            site(d, dict({"%s.html" % k: v for k, v in FAULTS.items()},
                         **{"index.html": html("<p>Home.</p>"), "two.html": html("<p>Two.</p>")}))
            cls.r = look(d, cwd=d)

    def of(self, page):
        return [x for x in self.r.stdout.split("\n") if x.startswith("/%s (" % (page and page + ".html"))]

    def has(self, page, *words):
        lines = self.of(page)
        self.assertTrue(any(all(w in x for w in words) for x in lines), (words, lines, self.r.stdout, self.r.stderr))

    def test_it_ends_as_a_fail(self):
        self.assertEqual(self.r.returncode, 1, self.r.stdout + self.r.stderr)

    def test_text_that_needs_scripts(self):
        self.has("noscript", "scripts off", "Our opening hours")
        self.has("hidden", "scripts off", "waits for a script")

    def test_sideways(self):
        self.has("wide", "(phone)", "sideways")
        self.assertFalse(any("computer" in x and "sideways" in x for x in self.of("wide")), self.of("wide"))

    def test_a_picture_that_did_not_load(self):
        self.has("picture", "picture did not load", "gone.png")

    def test_a_failed_request(self):
        self.has("request", "request failed", "404", "missing.json")

    def test_console_errors(self):
        self.has("console", "console error", "the basket broke")
        self.has("console", "console error", "nothingThere")

    def test_small_text_on_a_phone(self):
        self.has("small", "(phone)", "9px", "Terms in very small")

    def test_small_tap_targets_on_a_phone(self):
        self.has("tap", "(phone)", "tap target", "14x14")

    def test_a_dead_link_in_the_site(self):
        self.has("dead", "dead link", "/nowhere")
        self.has("dead", "dead link", "#nothing")

    @unittest.skipUnless(AXE, "skipped, no accessibility scanner here")
    def test_what_the_accessibility_scan_finds(self):
        self.has("pale", "accessibility:", "contrast")

    @unittest.skipUnless(AXE, "skipped, no accessibility scanner here")
    def test_what_it_cannot_decide_is_left_to_a_person(self):
        self.has("picture-behind", "look yourself", "color-contrast")
        self.assertFalse(any("accessibility:" in x for x in self.of("picture-behind")), self.of("picture-behind"))
        self.assertNotIn("compliant", self.r.stdout.lower())

    def test_the_good_pages_beside_them_are_quiet(self):
        self.assertEqual(self.of("") + self.of("two"), [])


@unittest.skipUnless(NODE, "skipped, no node here")
class Missing(unittest.TestCase):
    def test_without_playwright_one_sentence_says_how_and_whose_choice_it_is(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as aside:
            site(d, {"index.html": html("<p>Home.</p>")})
            before = sorted(os.listdir(d))
            r = look(d, cwd=d, modules=False, node=node_without(aside, BROWSERS))
            self.assertEqual(sorted(os.listdir(d)), before)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        said = (r.stdout + r.stderr).strip()
        self.assertEqual(len(said.split("\n")), 1, said)
        for words in ("npm i -D playwright", "npx playwright install chromium", "your choice"):
            self.assertIn(words, said)

    @unittest.skipUnless(BROWSER, NONE)
    def test_without_the_scanner_the_rest_is_looked_at_and_that_is_said(self):
        with tempfile.TemporaryDirectory() as d:
            only = os.path.join(d, "modules")
            os.makedirs(only)
            try:
                os.symlink(os.path.join(MODULES, "playwright"), os.path.join(only, "playwright"))
            except OSError:
                self.skipTest("no links here")
            site(os.path.join(d, "site"), {"index.html": html("<p>Home.</p>")})
            env = dict(os.environ, NODE_PATH=only)
            r = subprocess.run(node_without(d, ["axe-core"]) + [LOOK, os.path.join(d, "site")], cwd=d, env=env,
                               capture_output=True, text=True,
                               timeout=55)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for words in ("accessibility scan was not run", "npm i -D axe-core", "your choice"):
            self.assertIn(words, r.stdout)

    def test_both_licences_are_named(self):
        with open(os.path.join(ROOT, "THIRD-PARTY.md"), encoding="utf-8") as f:
            page = f.read()
        self.assertRegex(page, r"Playwright.*Apache License 2\.0")
        self.assertRegex(page, r"axe-core.*Mozilla Public License 2\.0")


class Told(unittest.TestCase):
    def read(self, name):
        with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
            return f.read()

    def test_the_walk_review_names_the_script_in_its_first_part_and_what_it_does_not_see(self):
        first = self.read("page-walk-review").split("\n## ")[1]
        line = [x for x in first.split("\n") if "look.mjs" in x]
        self.assertEqual(len(line), 1, first)
        self.assertIn('node "${CLAUDE_PLUGIN_ROOT}/skills/page-walk-review/scripts/look.mjs"', line[0])
        for words in ("does not see", "real phone", "keyboard"):
            self.assertIn(words, " ".join(first.split()))

    def test_the_launch_checklist_points_to_it(self):
        self.assertIn("look.mjs", self.read("launch-checklist"))

    def test_the_front_page_and_the_limits_page_say_what_it_misses(self):
        for name in ("README.md", os.path.join("docs", "limits.md")):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                rows = [x for x in f.read().split("\n") if x.startswith("|") and "look.mjs" in x]
            self.assertEqual(len(rows), 1, name)
            for words in ("real phone", "keyboard"):
                self.assertIn(words, rows[0], name)


@unittest.skipUnless(BROWSER, NONE)
class Address(unittest.TestCase):
    def test_only_a_local_address(self):
        with tempfile.TemporaryDirectory() as d:
            r = look("https://example.com/", cwd=d)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("local", r.stdout + r.stderr)

    def test_a_local_address_is_walked_by_its_links_and_the_pictures_are_saved(self):
        with tempfile.TemporaryDirectory() as d:
            site(os.path.join(d, "site"), {"index.html": html('<p><a class="big" href="/two.html">Two</a></p>'),
                                           "two.html": html('<p style="font-size:9px">Small on two.</p>')})
            server = subprocess.Popen([sys.executable, "-B", "-m", "http.server", "0", "--bind", "127.0.0.1"],
                                      cwd=os.path.join(d, "site"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      text=True, env=dict(os.environ, PYTHONUNBUFFERED="1"))
            try:
                port = server.stdout.readline().split("port ")[1].split()[0]
                r = look("http://127.0.0.1:%s/" % port, "--shots", os.path.join(d, "shots"), cwd=d)
            finally:
                server.kill()
                server.wait()
                server.stdout.close()
            pictures = os.listdir(os.path.join(d, "shots")) if os.path.isdir(os.path.join(d, "shots")) else []
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("/two.html (phone)", r.stdout)
        for part in ("home-phone-000", "home-computer-000", "home-width-320", "home-width-1024", "two-phone-000"):
            self.assertTrue(any(p.startswith(part) for p in pictures), (part, pictures))


if __name__ == "__main__":
    unittest.main()
