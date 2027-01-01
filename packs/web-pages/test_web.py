"""The Web pages pack. Every page, name and fact here is made up."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


def page(body, head=""):
    return "<!doctype html><html><head><title>Shop</title>%s</head><body>%s</body></html>" % (head, body)


NOINDEX = '<meta name="robots" content="noindex, nofollow">'


class Web(Base):
    facts = True
    setup_rules = False   # a pack-only setup: our own script leaves "gate" empty, so no reason is asked before a deploy

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "web-pages")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        if self.facts:
            self.file("facts.txt", "rating 4.8 from 212 reviews\nin business since 1998\nlicence # HX-44120\n"
                                   "lavender pot price $7\nwe have served 3,000 customers\n"
                                   "Best sage in town, said Dana Reyes\n")
            self.settings(facts="facts.txt")

    def settings(self, **change):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["web-pages"].update(change)
        self.put(path, json.dumps(d))

    def file(self, name, body):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(body)
        return path

    def note(self, tool, ti):
        r = self.hook(tool, ti)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)        # it starts on warn: nothing is stopped
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def write(self, name, body):
        return self.note("Write", {"file_path": os.path.join(self.p, name), "content": body})

    def deploy(self, cmd="vercel deploy --prod"):
        return self.note("Bash", {"command": cmd})


class Placeholders(Web):
    def test_named(self):
        for name, body in (("index.html", page("<h1>{{business_name}}</h1>")), ("about.html", page("<p>Lorem ipsum dolor sit amet.</p>")),
                           ("a.html", page("<p>TODO write the opening hours</p>")), ("b.html", page("<h2>Your text here</h2>")),
                           ("c.html", page('<img src="a.jpg" alt="TODO">')), ("src/Hero.jsx", "export default () => <h1>Your headline here</h1>;"),
                           ("src/Call.tsx", 'export default () => <a href="/call">{"Call {{PHONE}} today"}</a>;'),
                           ("content/about.md", "# About\n\nWe are {{business name}}.\n"), ("src/App.vue", "<template><p>Lorem ipsum</p></template>")):
            with self.subTest(name):
                self.assertIn("web-pages/placeholder", self.write(name, body))

    def test_not_an_alarm(self):
        for name, body in (
                ("src/A.jsx", "export default () => <div style={{color: 'red'}}>Ferns</div>;"),
                ("src/App.vue", "<template><p>{{ message }}</p><p>{{ user.name }}</p></template>"),
                ("src/B.astro", "---\nconst title = 'x';\n---\n<h1 set:html={title}></h1>"),
                ("page.html", page("{% for x in items %}<li>{{ item }}</li>{% endfor %}")),
                ("page2.html", page('<div id="app" v-if="on">{{ count }}</div>')),
                ("page3.html", page("<p>{{ total | currency }}</p>")),
                ("templates/card.html", page("<h1>{{name}}</h1>")),
                ("guide.html", page("<pre><code>&lt;h1&gt;{{title}}&lt;/h1&gt; TODO</code></pre><p>Read it.</p>")),
                ("docs-page.html", page("<!-- TODO move this --><p>Open daily.</p><script>// TODO\n</script>")),
                ("content/how.md", "# How\n\n```\n{{name}} lorem ipsum TODO\n```\n\nUse `{{name}}` in a template.\n"),
                ("src/C.jsx", "// TODO: tidy\nexport default () => <p>{/* TODO */}Open daily.</p>;"),
                ("form.html", page('<input placeholder="Your name"><p>Send us your text.</p>')),
                ("src/D.tsx", 'const columns = ["TODO", "DONE"];\nexport default () => null;'),
                ("README.md", "# Notes\n\nTODO: add {{name}}\n"),
                ("notes.py", "# TODO")):
            with self.subTest(name):
                self.assertEqual(self.write(name, body), "")

    def test_an_edit_names_only_what_it_adds(self):
        self.file("index.html", page("<p>TODO hours</p><p>Ferns.</p>"))
        path = os.path.join(self.p, "index.html")
        self.assertEqual(self.note("Edit", {"file_path": path, "old_string": "Ferns.", "new_string": "Sage ferns."}), "")
        self.assertIn("web-pages/placeholder", self.note("Edit", {"file_path": path, "old_string": "Ferns.", "new_string": "Lorem ipsum."}))
        self.assertIn("web-pages/placeholder", self.note("MultiEdit", {"file_path": path, "edits": [
            {"old_string": "Ferns.", "new_string": "{{ferns}}"}]}))


class Facts(Web):
    def test_not_in_the_facts(self):
        for body in ("<p>Rated 4.9 out of 5.</p>", "<p>5-star service</p>", "<p>Over 450 reviews</p>", "<p>★★★★★</p>",
                     "<p>10,000+ happy customers</p>", "<p>25 years of experience</p>", "<p>Serving the valley since 2004.</p>",
                     "<p>License #PA-99812</p>", "<p>Pots from $40</p>",
                     '<section class="testimonials"><blockquote>"The finest ferns I have ever had." - Sam Ortiz</blockquote></section>'):
            with self.subTest(body):
                self.assertIn("web-pages/fact", self.write("index.html", page(body)))
        self.assertIn("web-pages/fact", self.write("src/P.jsx", 'const plans = [{ price: "$49" }];\nexport default () => <b>{plans[0].price}</b>;'))

    def test_in_the_facts_or_no_claim(self):
        for body in ("<p>Rated 4.8 out of 5 from 212 reviews.</p>", "<p>In business since 1998.</p>", "<p>Licence # HX-44120</p>",
                     "<p>Lavender $7</p>", "<p>3,000 customers served</p>",
                     '<section class="testimonials"><p>"Best sage in town" - Dana Reyes</p></section>',
                     "<p>We review every order. Open since 7am, 2 sheds, 12 kinds of ferns.</p>",
                     "<p>Node has had this since 2019.</p><p>Released under the MIT license.</p>"):
            with self.subTest(body):
                self.assertEqual(self.write("index.html", page(body)), "")
        r = self.hook("Write", {"file_path": os.path.join(self.p, "facts.txt"), "content": "price $900"})
        self.assertEqual(r.returncode, 2, r.stdout)        # only the person writes their facts
        self.assertNotIn("web-pages/fact", r.stdout + r.stderr)


class NoFacts(Web):
    facts = False

    def test_it_says_once_that_it_cannot_tell(self):
        first = self.write("index.html", page("<p>5-star service, $12 a box</p>"))
        self.assertIn("web-pages/fact", first)
        self.assertIn("cannot tell", first)
        self.assertEqual(self.write("prices.html", page("<p>$9 a fern, 300 reviews</p>")), "")
        self.assertIn("web-pages/placeholder", self.write("x.html", page("<p>TODO</p>")))

    def test_a_facts_file_that_is_not_there(self):
        self.settings(facts="nope.txt")
        self.assertIn("cannot tell", self.write("index.html", page("<p>$12</p>")))

    def test_on_stop_it_says_once_too_and_refuses_nothing(self):
        self.settings(mode="stop")
        self.assertIn("cannot tell", self.write("i.html", page("<p>In business since 1998</p>")))
        self.assertEqual(self.write("j.html", page("<p>$12</p>")), "")

    def test_cannot_tell_never_stops(self):
        self.settings(mode="stop")
        self.assertAllowed(self.hook("Write", {"file_path": os.path.join(self.p, "i.html"), "content": page("<p>$12</p>")}))


class Index(Web):
    def test_do_not_index_left_on_at_deploy(self):
        self.file("dist/index.html", page("Ferns", NOINDEX))
        for cmd in ("vercel deploy --prod", "npx wrangler pages deploy dist", "npm run deploy", "netlify deploy --dir=dist --prod"):
            with self.subTest(cmd):
                self.assertIn("web-pages/noindex", self.deploy(cmd))
        self.assertEqual(self.deploy("vercel ls"), "")
        self.assertEqual(self.write("index.html", page("Ferns", NOINDEX)), "")

    def test_in_a_header_file_or_in_robots(self):
        self.file("public/_headers", "/*\n  X-Robots-Tag: noindex\n")
        self.assertIn("web-pages/noindex", self.deploy())
        os.remove(os.path.join(self.p, "public", "_headers"))
        self.file("public/robots.txt", "User-agent: *\nDisallow: /\n")
        self.assertIn("web-pages/noindex", self.deploy())

    def test_a_clean_site_and_pages_meant_to_be_hidden(self):
        self.file("index.html", page("Ferns"))
        self.file("404.html", page("Lost", NOINDEX))
        self.file("thank-you.html", page("Thanks", NOINDEX))
        self.file("public/robots.txt", "User-agent: *\nDisallow: /admin\n")
        self.assertEqual(self.deploy(), "")

    def test_missing_on_a_preview_folder(self):
        self.settings(preview_folders=["previews"])
        self.assertIn("web-pages/noindex", self.write("previews/dana/index.html", page("Ferns")))
        self.assertEqual(self.write("previews/lee/index.html", page("Ferns", NOINDEX)), "")
        self.assertEqual(self.write("previews/lee/part.html", "<div>Ferns</div>"), "")
        self.assertEqual(self.write("index.html", page("Ferns")), "")
        self.file("previews/kim/index.html", page("Ferns"))
        self.assertIn("web-pages/noindex", self.deploy())
        os.remove(os.path.join(self.p, "previews", "kim", "index.html"))
        self.file("previews/lee/index.html", page("Ferns", NOINDEX))
        self.assertEqual(self.deploy(), "")

    def test_an_edit_that_takes_the_mark_off_a_preview(self):
        self.settings(preview_folders=["previews"])
        path = self.file("previews/a.html", page("Ferns", NOINDEX))
        self.assertIn("web-pages/noindex", self.note("Edit", {"file_path": path, "old_string": NOINDEX, "new_string": ""}))

    def test_a_deploy_also_reads_the_pages(self):
        self.file("index.html", page('<p>{{phone}}</p><img src="a.jpg">'))
        said = self.deploy()
        self.assertIn("web-pages/placeholder", said)
        self.assertIn("web-pages/picture", said)


class Pictures(Web):
    def test_no_description(self):
        for name, body in (("index.html", page('<img src="a.jpg">')), ("src/A.jsx", 'export default () => <img src={a} className="w" />;'),
                           ("src/B.jsx", "export default () => <img src={a} onClick={() => go(1 > 0)} />;"),
                           ("content/a.md", "![](sage.jpg)\n"), ("src/C.astro", '<Image src={sage} width="3" />')):
            with self.subTest(name):
                self.assertIn("web-pages/picture", self.write(name, body))

    def test_described_or_marked_as_decoration(self):
        for name, body in (("index.html", page('<img src="a.jpg" alt="A sage pot"><img src="line.svg" alt="">')),
                           ("src/A.jsx", "export default (p) => <img src={p.a} alt={p.label} />;"),
                           ("src/B.jsx", "export default (p) => <img {...p} />;"),
                           ("src/App.vue", '<template><img :src="a" :alt="b"><img v-bind="attrs"></template>'),
                           ("content/a.md", "![A sage pot](sage.jpg)\n\n```\n![](x.png)\n```\n"),
                           ("guide.html", page("<code>&lt;img src=x&gt;</code><!-- <img src=old> -->"))):
            with self.subTest(name):
                self.assertEqual(self.write(name, body), "")


class Switches(Web):
    def test_stop_mode_refuses_the_write(self):
        self.settings(mode="stop")
        r = self.hook("Write", {"file_path": os.path.join(self.p, "i.html"), "content": page("<p>TODO</p>")})
        self.assertRefused(r, "web-pages/placeholder")

    def test_off_until_switched_on(self):
        self.assertEqual(self.run_py("setup.py", "--pack-off", "web-pages").returncode, 0)
        self.assertEqual(self.write("index.html", page("<p>TODO</p>")), "")
# rulestop: whole
