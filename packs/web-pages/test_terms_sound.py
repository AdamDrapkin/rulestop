"""The terms look on sound sites: each links its terms, or its foot cannot be read. Every page and name is made up."""
import os, unittest

from test_web import Web
from test_site import doc

PAGE = doc("<h1>Ferns</h1>")


def html(foot):
    return {"index.html": doc("<h1>Ferns</h1>" + foot)}


SOUND = {
    # the five of test_often.py
    "privacy and terms": html('<footer><a href="/privacy.html">Privacy</a> <a href="/terms.html">Terms</a></footer>'),
    "address says terms": html('<footer><a href="/legal/terms-of-service">Legal</a></footer>'),
    "tos": html('<footer><a href="/tos.html">Terms of use</a></footer>'),
    "conditions": html('<footer><a href="/conditions">Conditions</a></footer>'),
    "another address": html('<footer><a href="/agb">Terms &amp; Conditions</a></footer>'),
    # fifteen more
    "words before Terms": html('<footer><a href="/legal/agreement.html">Our Terms of Service</a></footer>'),
    "jsx footer file": {
        "src/components/Footer.jsx": 'export default () => <footer><Link to="/terms">Terms of Service</Link></footer>;',
        "src/pages/Home.jsx": "export default () => <main><Footer /></main>;"},
    "next layout": {
        "app/layout.tsx": 'export default ({children}) => <html><body>{children}<footer><Link href="/legal/terms">Terms</Link>'
                          '</footer></body></html>;'},
    "route table and translated words": {
        "src/layout/Footer.tsx": 'export const Footer = () => <footer><Link href={routes.terms}>{t("footer.terms")}</Link></footer>;'},
    "vue named route": {
        "src/components/SiteFooter.vue": "<template><footer><router-link :to=\"{ name: 'terms' }\">The legal bit</router-link>"
                                         "</footer></template>"},
    "svelte base path": {
        "src/routes/+layout.svelte": '<slot /><footer><a href="{base}/terms">Small print</a></footer>'},
    "astro list in the front": {
        "src/components/Footer.astro": "---\nconst links = [{ label: 'Terms and Conditions', href: '/terms-and-conditions' }];\n"
                                       "---\n<footer>{links.map(l => <a href={l.href}>{l.label}</a>)}</footer>"},
    "list outside the foot": {
        "src/App.jsx": 'const LINKS = [["/terms", "Terms"], ["/privacy", "Privacy"]];\nexport default () => <footer>'
                       '{LINKS.map(([to, text]) => <Link key={to} to={to}>{text}</Link>)}</footer>;'},
    "links in their own component": {
        "src/App.jsx": "export default () => <><main /><footer><SiteLinks /></footer></>;",
        "src/components/SiteLinks.jsx": 'export default () => <nav><a href="/terms">Terms</a></nav>;'},
    "links in an included file": {
        "index.njk": doc('<h1>Ferns</h1><footer>{% include "small-links.njk" %}</footer>'),
        "small-links.njk": '<a href="/terms/">Terms</a>'},
    "user agreement": html('<footer><a href="/user-agreement">User Agreement</a></footer>'),
    "website terms": html('<footer><a href="/t.html">Website Terms</a></footer>'),
    "spanish": html('<footer><a href="/terminos">T\u00e9rminos y condiciones</a></footer>'),
    "words in a span": html('<footer><a href="/doc/7"><span class="s">Read our terms</span></a></footer>'),
    "foot filled by a script": {
        "index.html": doc('<h1>Ferns</h1><footer id="foot"></footer><script src="foot.js"></script>'),
        "foot.js": 'document.getElementById("foot").innerHTML = \'<a href="/terms.html">Terms</a>\';'},
}

# the same ways of making a foot, with no terms link in it
MISSING = {
    "plain": html('<footer><a href="/privacy.html">Privacy</a></footer>'),
    "word outside a link": html('<footer>Ferns on our terms. <a href="/about">About</a></footer>'),
    "own component with none": {
        "src/App.jsx": "export default () => <footer><SiteLinks /></footer>;",
        "src/components/SiteLinks.jsx": 'export default () => <nav><a href="/about">About</a></nav>;'},
    "included file with none": {
        "index.njk": doc('<footer>{% include "small-links.njk" %}</footer>'), "small-links.njk": '<a href="/about">About</a>'},
    "loop over a list with none": {
        "src/App.jsx": 'const L = [["/about", "About"]];\nexport default () => <footer>{L.map(([to]) => <Link to={to} />)}</footer>;'},
    "empty foot and no script": html('<footer></footer>'),
    "self-closed link then words": {
        "src/Footer.jsx": 'export default () => <footer><Link to="/a" />On your terms<Link to="/b">B</Link></footer>;'},
}


class TermsSound(Web):
    def setUp(self):
        super().setUp()
        self.settings(also=["terms"])

    def test_sound_sites_pass(self):
        wrong = []
        for label, files in SOUND.items():
            written = [self.file(n, b) for n, b in files.items()]
            if self.deploy():
                wrong.append(label)
            for path in written:
                os.remove(path)
        print("\nterms: %d wrong out of %d %s" % (len(wrong), len(SOUND), wrong))
        self.assertEqual((len(SOUND), wrong), (20, []))

    def test_a_missing_link_is_still_named(self):
        for label, files in MISSING.items():
            with self.subTest(label):
                written = [self.file(n, b) for n, b in files.items()]
                self.assertIn("terms page", self.deploy())
                for path in written:
                    os.remove(path)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
