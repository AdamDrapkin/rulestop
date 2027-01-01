"""The Web pages pack: the checks that are off until the person switches them on. Every page and name is made up."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import ROOT
from test_web import Web, page

SHEET = ("rating 4.8 from 212 reviews | Dana, e-mail | 2026-12-01 | open\n"
         "in business since 1998 | the owner, call | 2026-12-02 | confirmed\n"
         "we make every morning | a sign in a photo | 2026-12-02 | not confirmed\n")


class Sheet(Web):
    def setUp(self):
        super().setUp()
        self.file("facts.txt", SHEET)
        self.settings(also=["open"])

    def test_an_open_line_the_page_uses_is_said_once(self):
        said = self.write("index.html", page("<p>Rating 4.8 from 212 reviews.</p>"))
        self.assertIn("web-pages/open", said)
        self.assertIn("4.8", said)
        self.assertNotIn("web-pages/open", self.write("about.html", page("<p>We make every morning.</p>")))

    def test_an_open_line_said_in_words(self):
        self.assertIn("web-pages/open", self.write("index.html", page("<p>We make every morning.</p>")))

    def test_confirmed_lines_and_unused_open_lines_pass(self):
        for name, body in (("a.html", "<p>In business since 1998.</p>"), ("b.html", "<p>Open daily from seven.</p>")):
            self.assertEqual(self.write(name, page(body)), "", name)

    def test_the_date_in_a_line_backs_no_claim(self):
        self.assertIn("web-pages/fact", self.write("index.html", page("<p>2 out of 5</p>")))

    def test_off_until_switched_on(self):
        self.settings(also=[])
        self.assertEqual(self.write("index.html", page("<p>Rating 4.8 from 212 reviews.</p>")), "")


class Guides(Web):
    def setUp(self):
        super().setUp()
        self.settings(guides=["brand-guide", "page-copy"])

    PAGE = "<p>Open daily from seven.</p>"

    def test_said_once_until_each_is_written_down(self):
        said = self.write("index.html", page(self.PAGE))
        self.assertIn("web-pages/guides", said)
        self.assertIn("brand-guide", said)
        self.assertEqual(self.write("about.html", page(self.PAGE)), "")

    def test_used_or_left_out_with_a_reason_passes(self):
        self.file("guides.md", "- brand-guide: left out, there is no brand yet\n- page-copy: used\n")
        self.assertEqual(self.write("index.html", page(self.PAGE)), "")

    def test_left_out_with_no_reason_is_named(self):
        self.file("guides.md", "- brand-guide: left out\n- page-copy: used\n")
        said = self.write("index.html", page(self.PAGE))
        self.assertIn("brand-guide", said)
        self.assertNotIn("page-copy", said)

    def test_on_stop_the_write_is_refused_each_time(self):
        self.settings(mode="stop")
        for name in ("index.html", "about.html"):
            r = self.hook("Write", {"file_path": self.p + "/" + name, "content": page(self.PAGE)})
            self.assertIn("web-pages/guides", r.stdout + r.stderr)
            self.assertTrue(r.returncode == 2 or '"deny"' in r.stdout, r.stdout)

    def test_the_note_itself_and_other_files_are_not_held(self):
        self.settings(mode="stop")
        for name in ("guides.md", "notes.txt", "server.py"):
            self.assertEqual(self.write(name, "brand-guide: used"), "", name)

    def test_off_until_a_guide_is_listed(self):
        self.settings(guides=[])
        self.assertEqual(self.write("index.html", page(self.PAGE)), "")


HEAD = ('<title>Shop</title><meta name="description" content="Ferns"><meta property="og:image" content="/s.png">')
FOOT = '<footer><a href="/privacy.html">Privacy</a></footer>'


def doc(body, head=HEAD):
    return "<!doctype html><html><head>%s</head><body>%s</body></html>" % (head, body)


class Badge(Web):
    def setUp(self):
        super().setUp()
        self.settings(also=["badge"])

    def test_twice_on_one_page(self):
        for name, body in (("a.html", '<img src="/img/logo.png" alt="Shop"><main><img src="/img/logo.png" alt="Shop">'
                                      '<img src="/img/logo.png" alt="Shop"></main>'),
                           ("b.html", '<img src="/b/safe-badge.png" alt="Certified"><footer><img src="/b/safe-badge.png" '
                                      'alt="Certified"></footer>')):
            self.assertIn("web-pages/badge", self.write(name, page(body)), name)

    def test_ordinary_pages_pass(self):
        logo = '<img src="/logo.svg" alt="Shop">'
        for name, body in (
                ("a.html", "<header>%s</header><main><h1>Ferns</h1></main><footer>%s</footer>" % (logo, logo)),
                ("b.html", "<nav>%s</nav><p>x</p><footer>%s</footer>" % (logo, logo)),
                ("c.html", '<img src="/sage.jpg" alt="Sage"><img src="/sage.jpg" alt="Sage">'),
                ("d.html", '%s<div aria-hidden="true">%s</div>' % (logo, '<img src="/logo.svg" alt="" aria-hidden="true">')),
                ("e.html", '<img class="hidden md:block" src="/logo.svg" alt="B"><img class="md:hidden" src="/logo.svg" alt="B">'),
                ("f.html", '<img src="/badge-a.png" alt="A"><img src="/badge-b.png" alt="B">')):
            self.assertEqual(self.write(name, page(body)), "", name)


class Site(Web):
    ALL = ["privacy", "notfound", "share"]

    def setUp(self):
        super().setUp()
        self.settings(also=self.ALL)

    def site(self, files):
        for name, body in files.items():
            self.file(name, body)
        return self.deploy()

    GOOD = {"index.html": doc("<h1>Ferns</h1>" + FOOT), "privacy.html": doc("<p>We keep nothing.</p>" + FOOT),
            "404.html": doc("<p>Not here.</p>" + FOOT, "<title>Not found</title>")}

    def test_a_whole_site_passes(self):
        self.assertEqual(self.site(self.GOOD), "")

    def test_each_missing_thing_is_named(self):
        said = self.site({"index.html": doc("<h1>Ferns</h1><footer>Shop</footer>", "<title>Shop</title>")})
        for check in self.ALL:
            self.assertIn("web-pages/" + check, said)

    def test_each_can_be_switched_off_alone(self):
        bad = {"index.html": doc("<h1>Ferns</h1><footer>Shop</footer>", "")}
        for off in self.ALL:
            self.settings(also=[c for c in self.ALL if c != off])
            said = self.site(bad)
            self.assertNotIn("web-pages/" + off, said, off)
            self.assertEqual(said.count("web-pages/"), 2, said)

    def test_off_until_switched_on(self):
        self.settings(also=[])
        self.assertEqual(self.site({"index.html": doc("<h1>Ferns</h1>", "")}), "")

    def test_a_footer_made_as_a_component(self):
        self.assertEqual(self.site({"src/components/Footer.jsx": 'export default () => <Link to="/privacy">Privacy</Link>;',
                                    "src/pages/Home.jsx": "export default () => <main><Footer /></main>;",
                                    "src/pages/NotFound.jsx": "export default () => <p>Not here.</p>;"}), "")

    def test_a_framework_app_it_cannot_judge_is_not_held(self):
        self.assertEqual(self.site({"index.html": '<!doctype html><html><head><title>B</title><meta name="description" '
                                    'content="x"><meta property="og:image" content="/s.png"></head><body><div id="root">'
                                    '</div><script type="module" src="/src/main.jsx"></script></body></html>',
                                    "src/App.jsx": 'export default () => <Route path="*" element={<Lost />} />;'}), "")

    def test_next_layout_with_metadata_and_a_layout_with_a_head_component(self):
        self.assertEqual(self.site({
            "app/layout.tsx": 'export const metadata = {title: "B", description: "x", openGraph: {images: ["/s.png"]}};\n'
                              'export default ({children}) => <html><body>{children}<footer><a href="/privacy">Privacy</a>'
                              '</footer></body></html>;',
            "app/not-found.tsx": "export default () => <p>Not here.</p>;",
            "src/layouts/Base.astro": "<html><head><Seo /></head><body><slot /></body></html>"}), "")

    def test_a_preview_folder_is_left_out(self):
        self.settings(preview_folders=["previews"])
        self.assertEqual(self.site(dict(self.GOOD, **{"previews/x/index.html":
                                    doc("<h1>Draft</h1>", '<meta name="robots" content="noindex">')})), "")


class Words(unittest.TestCase):
    """What no program can see is asked for in the checklist and the walk review."""

    def body(self, skill):
        with open(os.path.join(ROOT, "skills", skill, "SKILL.md"), encoding="utf-8") as f:
            return " ".join(f.read().split()).lower()

    def test_the_checklist_and_the_walk_review_ask(self):
        for skill in ("launch-checklist", "page-walk-review"):
            for words in ("logo unchanged", "behind", "scrolling up", "into view", "asked for", "ai answers"):
                self.assertIn(words, self.body(skill), (skill, words))
        self.assertIn("promise no place", self.body("launch-checklist"))

    def test_the_checklist_says_when_a_page_is_ready(self):
        """Ready is never said from memory: a box needs something seen, and the launch needs the person's yes."""
        for words in ("tick a box only with something you ran or saw", "otherwise say not checked",
                      "a passing tool is not \"looked at\"", "a launch waits for the person's yes", "## a preview",
                      "## before launch", "noindex", "the person said yes to the launch"):
            self.assertIn(words, self.body("launch-checklist"), words)

    def test_page_copy_starts_from_the_fact_sheet(self):
        for words in ("fact sheet", "signature", "confirmed"):
            self.assertIn(words, self.body("page-copy"))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
