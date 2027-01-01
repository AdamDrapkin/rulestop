"""The site folders a person named: links, and the look at the end of an answer with the build. All made up."""
import json, os, subprocess, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT, S
from test_web import Web, page

sys.path.insert(0, S)
PY = '"%s"' % sys.executable.replace("\\", "/")
GOOD = page('<h1>Shop</h1><a href="about.html">About us</a>')
MADE = "made.txt"                          # what a build in these tests leaves behind


class Site(Web):
    mode = "stop"

    def setUp(self):
        super().setUp()
        self.settings(site_folders=["site"], mode=self.mode)
        self.file("site/index.html", GOOD)
        self.file("site/about.html", page('<h1 id="team">About</h1><a href="/">Home</a>'))

    def approve_as_person(self, command):
        """The person's yes, written the way setup.py --approve-command writes it."""
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import lib; "
                            "lib.approve(sys.argv[2])", S, command], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def build(self, code, yes=True):
        """A build program in the project: counts its runs, then does what `code` says."""
        self.file("build.py", "open(%r, 'a').write('x')\n%s\n" % (MADE, code))
        command = PY + " build.py"
        self.settings(build=command)
        if yes:
            self.approve_as_person(command)
        return command

    def runs(self):
        path = os.path.join(self.p, MADE)
        return len(self.get(path)) if os.path.exists(path) else 0

    def edit(self, name, body):
        """The hook before the write, then the write itself: (exit, all that was said)."""
        r = self.hook("Write", {"file_path": os.path.join(self.p, name), "content": body})
        if r.returncode == 0:
            self.file(name, body)
        return r.returncode, r.stdout + r.stderr

    def end(self, active=False, event="Stop", text="The page is changed."):
        r = self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": event, "session_id": "s1", "cwd": self.p,
                        "stop_hook_active": active, "last_assistant_message": text}))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", ""), out.get("systemMessage", "")


BAD_LINKS = [
    ("about.html", '<a href="menu.html">Menu</a>', "menu.html"), ("a.html", '<a href="/shop/">Shop</a>', "/shop/"),
    ("b.html", '<a class="x" href=\'../prices.html\'>Prices</a>', "../prices.html"), ("c.html", "<a href=contact.html>C</a>", "contact.html"),
    ("d.html", '<a href="#hours">Hours</a>', "#hours"), ("e.html", '<a href="about.html#prices">Prices</a>', "about.html#prices"),
    ("f.html", '<a href="files/menu.pdf">The menu</a>', "files/menu.pdf"), ("g.html", '<a href="file:///Users/pat/x.html">x</a>', "file:///"),
    ("h.html", '<map><area href="map.html"></map>', "map.html"), ("i.html", '<a href="our%20menu.html?x=1">x</a>', "our%20menu.html"),
    ("sub/j.html", '<a href="about.html">x</a>', "about.html"), ("k.html", '<a href="/contact">x</a>', "/contact")]

# (file, body, files that are there): each of these must raise nothing at the edit and nothing at the end
ORDINARY = [
    ("index.html", page('<a href="about.html">About</a>'), {}),
    ("index.html", page('<a href="/about.html#team">Team</a>'), {}),
    ("index.html", page('<a href="about">A host without .html</a>'), {}),
    ("index.html", page('<a href="./">Home</a><a href="/">Home</a><a href="">Again</a>'), {}),
    ("new.html", page('<a href="new.html">This page itself</a>'), {}),
    ("index.html", page('<a href="#">Top</a><a href="#top">Top</a>'), {}),
    ("index.html", page('<a href="#hours">Hours</a><h2 id="hours">Hours</h2>'), {}),
    ("index.html", page("<a href='#old'>Old</a><a name=old></a>"), {}),
    ("index.html", page('<a href="https://example.com/x">Out</a><a href="//cdn.example.com/x">Out</a>'), {}),
    ("index.html", page('<a href="mailto:pat@example.com">Mail</a><a href="tel:+15550100">Call</a>'), {}),
    ("index.html", page('<a href="javascript:void(0)">Open</a>'), {}),
    ("index.html", page('<a href="blog/">Blog</a>'), {"site/blog/index.html": GOOD.replace("about.html", "../about.html")}),
    ("index.html", page('<a href="our%20menu.pdf">Menu</a>'), {"site/our menu.pdf": "x"}),
    ("index.html", page('<a href="about.html?from=home&amp;x=1">About</a>'), {}),
    ("index.html", page('<a href="/menu.pdf">Menu</a>'), {"site/public/menu.pdf": "x"}),
    ("index.html", page('<a href="/old">Old</a>'), {"site/_redirects": "/old /about.html 301\n"}),
    ("index.html", page('<a href="/login">Log in</a>'), {"app.py": "import flask\n"}),
    ("index.html", page('<a href="/api/export.csv">Export</a><a href="/sitemap.xml">Map</a>'), {}),
    ("index.html", page('<!-- <a href="gone.html">x</a> --><p>Ferns</p>'), {}),
    ("index.html", page('<pre><a href="gone.html">an example</a></pre>'), {}),
    ("index.html", page('<script>var t = \'<a href="gone.html">x</a>\';</script><p>Ferns</p>'), {}),
    ("index.html", page('<a href="{{ page.url }}">x</a><a href="/made-by-the-program">x</a>'), {}),
    ("index.html", "---\nlayout: main\n---\n<a href=\"/about-us/\">x</a>", {}),
    ("index.html", page('<a href="gone.html">x</a>', '<base href="https://example.com/">'), {}),
    ("index.html", page('<div id="root"></div><a href="/basket">Basket</a><script type="module" src="/src/main.js"></script>'), {}),
    ("index.html", page('<a href="#tab-2">Two</a><script>show("tab-2")</script>'), {}),
    ("index.html", page('<a href="post.html">Post</a>'), {"site/post.md": "# Post\n"}),
    ("index.html", page('<img src="line.png" alt=""><img src="fern.jpg" alt="A sage pot">'), {}),
    ("style.css", "body { color: #222 }", {}),
    ("app.js", "// TODO tidy\nlocation.href = 'gone.html'", {}),
    ("content/about.md", "# About\n\n[Gone](gone.md)\n", {}),
    ("Hero.jsx", 'export default () => <a href="/basket">Basket</a>;', {}),
]


class Links(Site):
    def test_a_dead_link_is_said_at_the_edit_and_sent_back_at_the_end(self):
        for name, link, word in BAD_LINKS:
            with self.subTest(link):
                code, said = self.edit("site/" + name, page(link))
                self.assertEqual(code, 0, said)                       # never refused: the page may come next
                self.assertIn("web-pages/links", said)
                self.assertIn(word, said)
                reason, _ = self.end()
                self.assertIn("[web-pages/links]", reason)
                self.assertIn(word, reason)
                self.file("site/" + name, page("<p>Ferns</p>") if name != "about.html" else page('<h1 id="team">A</h1>'))
                self.assertEqual(self.end(active=True), ("", ""))

    def test_ordinary_edits_raise_nothing(self):
        self.assertGreaterEqual(len(ORDINARY), 20)
        self.build("pass")
        wrong = []
        for n, (name, body, there) in enumerate(ORDINARY):
            for path, text in there.items():
                self.file(path, text)
            said = self.edit("site/" + name, body)
            ended = self.end()
            if said != (0, "") or ended != ("", ""):
                wrong.append((n, name, said, ended))
            for path in there:
                os.remove(os.path.join(self.p, path))
            self.file("site/index.html", GOOD)
        print("\nweb-pages, site folders: %d ordinary edits, %d false stops or notes" % (len(ORDINARY), len(wrong)))
        self.assertEqual(wrong, [])

    def test_pages_written_one_after_the_other(self):
        """The first page links to one not written yet: said once, and nothing at the end."""
        self.assertIn("news.html", self.edit("site/index.html", page('<a href="news.html">News</a>'))[1])
        self.assertEqual(self.edit("site/index.html", page('<a href="news.html">All news</a>')), (0, ""))
        self.assertEqual(self.edit("site/news.html", page('<a href="index.html">Home</a>')), (0, ""))
        self.assertEqual(self.end(), ("", ""))

    def test_what_was_there_before_is_not_said(self):
        self.file("site/old.html", page('<a href="gone.html">x</a><img src="a.png"><p>Lorem ipsum dolor</p>'))
        self.assertEqual(self.edit("site/old.html", page('<a href="gone.html">x</a><img src="a.png"><p>Lorem ipsum dolor</p><p>New</p>')),
                         (0, ""))
        self.assertEqual(self.end(), ("", ""))

    def test_a_shell_command_that_adds_a_dead_link_is_told(self):
        def event(name, use="u1"):
            r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": name, "session_id": "s1", "cwd": self.p,
                            "tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": use}))
            return r.stdout
        cmd = "cat > site/x.html <<'END'\n%s\nEND\n" % page('<a href="gone.html">x</a>')
        event("PreToolUse")
        self.assertEqual(self.sh(cmd).returncode, 0)
        self.assertIn("gone.html", event("PostToolUse"))


class Off(Site):
    def test_off_until_a_folder_is_named(self):
        with open(os.path.join(ROOT, "packs", "web-pages", "pack.json"), encoding="utf-8") as f:
            start = json.load(f)["settings"]
        self.assertEqual((start["site_folders"], start["build"]), ([], ""))
        self.build("raise SystemExit(1)")
        self.settings(site_folders=[])
        self.assertEqual(self.edit("site/index.html", page('<a href="gone.html">x</a>')), (0, ""))
        self.assertEqual(self.end(), ("", ""))
        self.assertEqual(self.runs(), 0)

    def test_a_file_outside_the_folder(self):
        self.build("raise SystemExit(1)")
        for name in ("notes.html", "sites/index.html", "site.html"):
            self.assertEqual(self.edit(name, page('<a href="gone.html">x</a>')), (0, ""), name)
        self.assertEqual(self.end(), ("", ""))
        self.assertEqual(self.runs(), 0)

    def test_a_folder_name_that_leads_out_names_nothing(self):
        self.settings(site_folders=["..", "/", " ", "../project/site"])
        self.assertEqual(self.edit("site/index.html", page('<a href="gone.html">x</a>')), (0, ""))

    def test_a_named_folder_the_pack_else_skips_and_the_whole_project(self):
        for folders, name in ((["examples/shop"], "examples/shop/index.html"), (["."], "start.html"), (["./site/"], "site/x.html")):
            self.settings(site_folders=folders)
            code, said = self.edit(name, page('<a href="nowhere-%s">x</a>' % name.replace("/", "-")))
            self.assertIn("web-pages/links", said, name)


class End(Site):
    def test_placeholder_and_picture_that_came_after_the_check(self):
        self.edit("site/index.html", GOOD.replace("Shop</h1>", "Shop!</h1>"))
        self.file("site/index.html", page('<p>Lorem ipsum dolor</p><img src="fern.jpg">'))      # a program changed it after
        reason, _ = self.end()
        self.assertIn("[web-pages/placeholder]", reason)
        self.assertIn("[web-pages/picture]", reason)
        self.assertIn("fern.jpg", reason)

    def test_said_once_until_something_changes(self):
        self.edit("site/index.html", page('<a href="gone.html">x</a>'))
        self.assertIn("gone.html", self.end()[0])
        self.assertEqual(self.end(), ("", ""))                         # the next answer, nothing changed
        self.edit("site/index.html", page('<a href="gone.html">x</a><p>More</p>'))
        self.assertIn("gone.html", self.end()[0])

    def test_a_refused_edit_changes_nothing(self):
        self.build("raise SystemExit(1)")
        self.assertEqual(self.edit("site/index.html", page("<h1>Lorem ipsum</h1>"))[0], 2)
        self.assertEqual(self.end(), ("", ""))
        self.assertEqual(self.runs(), 0)

    def test_a_helper_agents_end_is_not_judged(self):
        self.build("raise SystemExit(1)")
        self.edit("site/index.html", page('<a href="gone.html">x</a>'))
        self.assertEqual(self.end(event="SubagentStop"), ("", ""))
        self.assertEqual(self.runs(), 0)


class Warns(Site):
    mode = "warn"

    def test_on_warn_the_person_is_told_and_nothing_is_sent_back(self):
        self.build("print('no such layout'); raise SystemExit(3)")
        self.edit("site/index.html", page('<a href="gone.html">x</a>'))
        reason, note = self.end()
        self.assertEqual(reason, "")
        self.assertIn("web-pages/links", note)
        self.assertIn("no such layout", note)


class Build(Site):
    def test_it_runs_at_the_end_only_and_a_failure_is_sent_back(self):
        self.build("print('page layout main not found'); raise SystemExit(2)")
        self.assertEqual(self.edit("site/style.css", "p {}"), (0, ""))
        self.assertEqual(self.runs(), 0)
        reason, _ = self.end()
        self.assertEqual(self.runs(), 1)
        for word in ("[web-pages/build]", "code 2", "page layout main not found"):
            self.assertIn(word, reason)

    def test_mended_elsewhere_and_built_again(self):
        command = self.build("raise SystemExit(2)")
        self.edit("site/style.css", "p {}")
        self.assertIn("web-pages/build", self.end()[0])
        self.file("build.py", "open(%r, 'a').write('x')\n" % MADE)
        self.assertEqual(self.end(active=True), ("", ""))
        self.assertEqual(self.runs(), 2)
        self.assertEqual(self.end(), ("", ""))
        self.assertEqual(self.runs(), 2, command)

    def test_no_change_no_build(self):
        self.build("pass")
        self.assertEqual(self.end(), ("", ""))
        self.assertEqual(self.runs(), 0)

    def test_none_set_is_off(self):
        self.edit("site/style.css", "p {}")
        self.assertEqual(self.end(), ("", ""))

    def test_one_that_came_with_the_project_waits_for_the_persons_yes(self):
        command = self.build("pass", yes=False)
        self.edit("site/style.css", "p {}")
        reason, note = self.end()
        self.assertEqual((reason, self.runs()), ("", 0))
        self.assertIn("not approved on this computer", note)
        self.assertIn("--approve-command", note)
        self.edit("site/style.css", "p { }")
        self.assertEqual(self.end(), ("", ""))                          # said once
        self.assertEqual(self.runs(), 0)
        self.approve_as_person(command)
        self.edit("site/style.css", "p {  }")
        self.assertEqual(self.end(), ("", ""))
        self.assertEqual(self.runs(), 1)

    def test_a_yes_holds_for_that_exact_command(self):
        command = self.build("pass")
        self.settings(build=command + " --other")
        self.edit("site/style.css", "p {}")
        self.assertIn("not approved", self.end()[1])
        self.assertEqual(self.runs(), 0)

    def test_a_key_in_the_output_is_hidden(self):
        key = "AKIA" + "Q7RSTUVWXYZ23456"
        self.build("print(%r); raise SystemExit(1)" % ("key " + key))
        self.edit("site/style.css", "p {}")
        reason, _ = self.end()
        self.assertIn("web-pages/build", reason)
        self.assertNotIn(key, reason)

    def test_one_that_does_not_end_is_stopped_and_not_called_a_pass_or_a_fault(self):
        self.build("import time; time.sleep(60)")
        self.edit("site/style.css", "p {}")
        start = time.time()
        reason, note = self.end()
        self.assertLess(time.time() - start, 15)
        self.assertEqual(reason, "")
        self.assertIn("not known whether the site builds", note)
        self.edit("site/style.css", "p { }")
        self.assertEqual(self.end(), ("", ""))                          # not started again in this session
        self.assertEqual(self.runs(), 1)


class Quick(Site):
    def test_the_check_of_one_edit_takes_little(self):
        """In one process, without starting Python: a page of 100 KB with 200 links."""
        body = page("".join('<p>Sage ferns, fresh each day.</p><a href="about.html#team">x</a><a href="p%d.html">y</a>' % (n % 5)
                            for n in range(200)) + "<p>words</p>" * 6500)
        code = ("import sys, time; sys.path.insert(0, sys.argv[1]); import lib, packs\n"
                "m = packs.module('web-pages'); s = packs.settings('web-pages'); body = sys.stdin.read()\n"
                "part = m.site_part(s); t = time.perf_counter()\n"
                "for _ in range(10): found = part.dead_links('site/index.html', body, s)\n"
                "print(len(found), (time.perf_counter() - t) * 100)")
        r = subprocess.run([sys.executable, "-B", "-c", code, S], cwd=self.p, env=self.env, input=body, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        found, ms = r.stdout.split()
        print("\nlinks of a page of %d KB: %.1f ms" % (len(body) // 1000, float(ms)))
        self.assertEqual(found, "5")
        self.assertLess(float(ms), 250)
# rulestop: whole
