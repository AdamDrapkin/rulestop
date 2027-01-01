"""phonewalk.mjs keeps to the site it was given and says NOT CHECKED when it could not look. All made up.

A browser is used only where RULESTOP_BROWSER_MODULES names a node_modules folder that holds playwright.
Without it the tests that need one are skipped: nothing is installed for them."""
import json, os, shutil, subprocess, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "phonewalk.mjs")
NODE = shutil.which("node")
MODULES = os.environ.get("RULESTOP_BROWSER_MODULES", "")
BROWSER = bool(NODE and MODULES and os.path.isdir(os.path.join(MODULES, "playwright")))


def page(body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>A made-up shop</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" href="data:,">'
            '<style>body{font:16px sans-serif}button,a{display:inline-block;min-width:48px;min-height:48px}</style>'
            '</head><body>%s</body></html>' % body)


def walk(*args, cwd, modules=True):
    env = dict(os.environ)
    env.pop("NODE_PATH", None)
    if modules:
        env["NODE_PATH"] = MODULES
    return subprocess.run([NODE, SCRIPT] + list(args), cwd=cwd, env=env, capture_output=True, text=True, timeout=200)


def server(pages, seen):
    """A local server that notes every request. A page given as ("to", address) answers with a redirect."""
    class Handler(BaseHTTPRequestHandler):
        def answer(self):
            seen.append((self.command, self.path))
            body = pages.get(self.path, page("<p>Nothing here.</p>"))
            if isinstance(body, tuple):
                self.send_response(302)
                self.send_header("Location", body[1])
                return self.end_headers()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body.encode())

        do_GET = do_POST = do_HEAD = answer

        def log_message(self, *args):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = d.name
        self.site = os.path.join(self.d, "site")
        self.out = os.path.join(self.d, "out")
        os.mkdir(self.site)

    def write(self, body):
        with open(os.path.join(self.site, "index.html"), "w") as f:
            f.write(page(body))

    def serve(self, pages, seen):
        s = server(pages, seen)
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return "http://127.0.0.1:%d" % s.server_address[1]

    def not_checked(self, r):
        said = r.stdout + r.stderr
        self.assertEqual(r.returncode, 2, said)
        self.assertIn("NOT CHECKED", said)
        for word in ("passed", "no fault", "Nothing found"):
            self.assertNotIn(word, said)
        return said


@unittest.skipUnless(NODE, "skipped, no node here")
class NotChecked(Base):
    def test_without_playwright(self):
        self.write("<p>Ferns.</p>")
        said = self.not_checked(walk(self.site, "--out", self.out, cwd=self.d, modules=False))
        self.assertIn("npx playwright install", said)
        self.assertIn("your choice", said)

    def test_an_address_that_is_not_local(self):
        for address in ("https://example.com/", "http://127.0.0.1.example.com/", "file:///etc/hosts"):
            with self.subTest(address):
                self.assertIn("local address", self.not_checked(walk(address, cwd=self.d, modules=False)))

    def test_a_missing_folder(self):
        r = walk(os.path.join(self.d, "gone"), "--json", cwd=self.d, modules=False)
        self.not_checked(r)
        self.assertFalse(json.loads(r.stdout)["checked"])

    def test_pictures_are_not_written_into_the_site(self):
        self.write("<p>Ferns.</p>")
        self.not_checked(walk(self.site, "--out", os.path.join(self.site, "shots"), cwd=self.d, modules=False))
        self.assertEqual(os.listdir(self.site), ["index.html"])


@unittest.skipUnless(BROWSER, "skipped, no browser here")
class Safety(Base):
    def test_no_request_reaches_another_server(self):
        other, seen = [], []
        away = self.serve({}, other)
        start = page('<img src="%(a)s/p.png" alt="p"><img src="/hop" alt="h"><iframe src="/hop"></iframe>'
                     '<a href="%(a)s/link">Away</a> <a href="/hop">Hop</a>'
                     '<button onclick="location.href=\'%(a)s/go\'">Go</button>'
                     '<button onclick="window.open(\'/hop\')">Open</button>'
                     '<script>fetch("%(a)s/f").catch(()=>{});fetch("/hop").catch(()=>{});'
                     'new WebSocket("%(w)s/ws")</script>' % {"a": away, "w": away.replace("http", "ws")})
        home = self.serve({"/": start, "/hop": ("to", away + "/redirected")}, seen)
        r = walk(home + "/", "--out", self.out, cwd=self.d)
        self.assertIn(r.returncode, (0, 1, 2), r.stdout + r.stderr)
        self.assertIn(("GET", "/hop"), seen)
        self.assertEqual(other, [], r.stdout)

    def test_a_post_button_sends_nothing(self):
        seen = []
        home = self.serve({"/": page('<form method="post" action="/order"><button>Order</button></form>'
                                     '<button onclick="fetch(\'/save\',{method:\'POST\'})">Save</button>'
                                     '<button onclick="navigator.sendBeacon(\'/beacon\',\'x\')">Ping</button>'
                                     '<a href="/logout">Log out</a>')}, seen)
        r = walk(home + "/", "--out", self.out, cwd=self.d)
        # clean: 0 where both engines looked, else 2 (NOT CHECKED)
        self.assertEqual(r.returncode, 0 if "webkit checked" in r.stdout else 2, r.stdout + r.stderr)
        self.assertEqual([s for s in seen if s[0] == "POST" or s[1] == "/logout"], [])

    def chromium_only(self):
        """A made-up playwright: the real Chromium, and a WebKit that does not start."""
        made = os.path.join(self.d, "made", "playwright")
        os.makedirs(made)
        with open(os.path.join(made, "index.js"), "w") as f:
            f.write("const real = require(%s)\nmodule.exports = { chromium: real.chromium, webkit: { launch: () => "
                    "Promise.reject(new Error('made up: not there')) } }\n" % json.dumps(os.path.join(MODULES, "playwright")))
        return dict(os.environ, NODE_PATH=os.path.dirname(made))

    def test_nothing_found_without_webkit_is_not_checked(self):
        self.write("<p>Ferns.</p>")
        r = subprocess.run([NODE, SCRIPT, self.site, "--out", self.out], cwd=self.d, env=self.chromium_only(),
                           capture_output=True, text=True, timeout=200)
        self.assertIn("chromium checked, webkit not there", self.not_checked(r))

    def test_a_finding_without_webkit_is_still_a_finding(self):
        self.write('<img id="s" src="/gone.png" alt="s" width="9" height="9">')
        r = subprocess.run([NODE, SCRIPT, self.site, "--out", self.out], cwd=self.d, env=self.chromium_only(),
                           capture_output=True, text=True, timeout=200)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("missing-picture", r.stdout)

    def test_the_folder_is_not_left_by_a_link_in_it(self):
        with open(os.path.join(self.d, "secret.png"), "w") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"/>')
        os.symlink(os.path.join(self.d, "secret.png"), os.path.join(self.site, "out.png"))
        self.write('<img id="s" src="/out.png" alt="s" width="9" height="9">')
        r = walk(self.site, "--out", self.out, "--json", cwd=self.d)
        found = json.loads(r.stdout)["findings"]
        self.assertIn(("missing-picture", "#s"), [(f["kind"], f["where"]) for f in found], r.stdout)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
