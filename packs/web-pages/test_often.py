"""The Web pages pack: a terms page, a logo file that is changed, and crawlers shut out. Every page and name is made up."""
import unittest

from test_web import Web
from test_site import FOOT, HEAD, doc

BOTH = '<footer><a href="/privacy.html">Privacy</a> <a href="/terms.html">Terms</a></footer>'


class Terms(Web):
    def setUp(self):
        super().setUp()
        self.settings(also=["terms"])

    def site(self, foot, **more):
        self.file("index.html", doc("<h1>Ferns</h1>" + foot))
        return self.deploy()

    def test_no_terms_link_is_named(self):
        said = self.site(FOOT)
        self.assertIn("web-pages/privacy", said)
        self.assertNotIn("privacy page", said)

    def test_ordinary_feet_pass(self):
        for foot in (BOTH, '<footer><a href="/legal/terms-of-service">Legal</a></footer>',
                     '<footer><a href="/tos.html">Terms of use</a></footer>', '<footer><a href="/conditions">Conditions</a></footer>',
                     '<footer><a href="/agb">Terms &amp; Conditions</a></footer>'):
            with self.subTest(foot):
                self.assertEqual(self.site(foot), "")

    def test_off_until_switched_on(self):
        self.settings(also=[])
        self.assertEqual(self.site(FOOT), "")


class Logo(Web):
    def setUp(self):
        super().setUp()
        self.settings(also=["logo"])
        for name in ("logo.svg", "assets/company-logo.png", "public/logo192.png", "assets/CompanyLogo.webp", "img/hero.jpg",
                     "logos/partner.png", "dist/logo.svg", "src/Logo.jsx", "new-mark.svg"):
            self.file(name, "old " + name)

    def run_it(self, cmd):
        return self.note("Bash", {"command": cmd})

    def test_a_write_over_the_logo_is_named(self):
        self.assertIn("web-pages/badge", self.write("logo.svg", "<svg/>"))
        self.assertIn("web-pages/badge", self.note("Edit", {"file_path": self.p + "/logo.svg", "old_string": "old", "new_string": "new"}))

    def test_a_command_over_the_logo_is_named(self):
        for cmd in ("cp new-mark.svg logo.svg", "mv new-mark.svg public/logo192.png", "echo '<svg/>' > logo.svg",
                    "sed -i 's/red/blue/' logo.svg", "convert img/hero.jpg assets/company-logo.png",
                    "mogrify -resize 50% assets/company-logo.png", "cd assets && magick CompanyLogo.webp -trim CompanyLogo.webp",
                    "sips -Z 100 public/logo192.png", "curl -o logo.svg https://example.com/a.svg",
                    "cp img/hero.jpg assets/CompanyLogo.webp"):
            with self.subTest(cmd):
                self.assertIn("web-pages/badge", self.run_it(cmd))

    def test_on_stop_both_are_refused(self):
        self.settings(mode="stop")
        for tool, ti in (("Bash", {"command": "cp new-mark.svg logo.svg"}),
                         ("Write", {"file_path": self.p + "/logo.svg", "content": "<svg/>"})):
            r = self.hook(tool, ti)
            self.assertIn("web-pages/badge", r.stdout + r.stderr)
            self.assertTrue(r.returncode == 2 or '"deny"' in r.stdout, r.stdout)

    def test_ordinary_work_passes(self):
        self.file("copy-of-logo.svg", "old logo.svg")
        ordinary = ["cp logo.svg public/logo.svg", "cp logo.svg dist/logo.svg", "cp copy-of-logo.svg logo.svg", "cp logo.svg backup.svg",
                    "mv assets/company-logo.png assets/old.png", "rm public/logo192.png", "cat logo.svg", "ls -l assets/company-logo.png",
                    "convert assets/company-logo.png -resize 32x32 favicon.png", "magick identify assets/company-logo.png public/logo192.png",
                    "sips -g pixelWidth public/logo192.png", "cp img/hero.jpg img/hero2.jpg", "cp img/hero.jpg logos/partner.png",
                    "sed -i 's/a/b/' src/Logo.jsx", "sed -n 1p logo.svg", "git add logo.svg", "git checkout -- logo.svg",
                    "npm run build", "grep -r logo src > found.txt", "cp new-mark.svg assets/logo-new.svg",
                    "mogrify -path thumbs -resize 50% assets/company-logo.png", "file logo.svg", "cp -r img public/img"]
        wrong = [c for c in ordinary if "web-pages/" in self.run_it(c)]
        wrong += [n for n, b in (("index.html", '<img src="/logo.svg" alt="B">'), ("favicon.svg", "<svg/>"),
                                 ("assets/logo-dark.svg", "<svg/>")) if self.write(n, b)]
        print("\nlogo: %d wrong out of %d" % (len(wrong), len(ordinary) + 3))
        self.assertEqual(wrong, [])

    def test_off_until_switched_on(self):
        self.settings(also=[])
        self.assertEqual(self.write("logo.svg", "<svg/>") + self.run_it("cp new-mark.svg logo.svg"), "")


class Crawlers(Web):
    def setUp(self):
        super().setUp()
        self.settings(also=["crawlers"])
        self.file("index.html", doc("<h1>Ferns</h1>"))

    def robots(self, body, name="robots.txt"):
        self.file(name, body)
        return self.deploy()

    def test_a_search_or_answer_crawler_shut_out_is_named(self):
        for body in ("User-agent: OAI-SearchBot\nDisallow: /\n", "User-agent: GPTBot\nUser-agent: PerplexityBot\nDisallow: /\n",
                     "User-agent: *\nAllow: /\n\n# no\nuser-agent: googlebot   # x\ndisallow: /\n",
                     "Sitemap: https://example.com/s.xml\nUser-agent: Claude-SearchBot\nCrawl-delay: 1\nDisallow: /\n"):
            with self.subTest(body):
                said = self.robots(body, "public/robots.txt")
                self.assertIn("web-pages/noindex", said)

    def test_ordinary_robots_files_pass(self):
        ordinary = ["", "User-agent: *\nDisallow:\n", "User-agent: *\nAllow: /\n", "User-agent: *\nDisallow: /admin/\n",
                    "User-agent: *\nDisallow: /api/\nSitemap: https://example.com/sitemap.xml\n", "User-agent: GPTBot\nDisallow: /\n",
                    "User-agent: CCBot\nDisallow: /\n", "User-agent: Google-Extended\nDisallow: /\n",
                    "User-agent: ClaudeBot\nDisallow: /\n", "User-agent: Googlebot\nDisallow: /search\n",
                    "User-agent: Googlebot\nDisallow: /\nAllow: /$\n", "User-agent: Bingbot\nDisallow:\n",
                    "User-agent: AhrefsBot\nDisallow: /\n", "User-agent: SemrushBot\nDisallow: /\n\nUser-agent: *\nDisallow:\n",
                    "# User-agent: Googlebot\n# Disallow: /\nUser-agent: *\nDisallow:\n",
                    "User-agent: Googlebot\nAllow: /\n\nUser-agent: Bytespider\nDisallow: /\n",
                    "User-agent: PerplexityBot\nCrawl-delay: 10\n", "User-agent: *\nDisallow: /cart\nDisallow: /account\n",
                    "User-agent: Googlebot-Image\nDisallow: /\n", "User-agent: *\nDisallow: /*.pdf$\n"]
        wrong = [b for b in ordinary if self.robots(b)]
        print("\ncrawlers: %d wrong out of %d" % (len(wrong), len(ordinary)))
        self.assertEqual(wrong, [])

    def test_off_until_switched_on(self):
        self.settings(also=[])
        self.assertEqual(self.robots("User-agent: Googlebot\nDisallow: /\n"), "")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
