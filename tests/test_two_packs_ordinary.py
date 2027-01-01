"""False alarms of the Web pages and Handover packs: thirty ordinary page edits (six each in plain HTML, React,
Vue, Astro and Markdown) and twenty ordinary ends of a session. All of it is made up."""
import json, os, sys, unittest

from test_claims import ROOT, Base

for pack in ("web-pages", "handover"):
    sys.path.insert(0, os.path.join(ROOT, "packs", pack))
import test_handover, test_web  # noqa: E402

HEAD = '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'

PAGES = [
    # plain HTML
    ("index.html", test_web.page('<header><h1>Corner Shop</h1><nav><a href="/prices.html">Prices</a></nav></header>', HEAD)),
    ("prices.html", test_web.page('<table><tr><td>Lavender</td><td>$7</td></tr></table><p>Made from 6am, 5 days a week.</p>', HEAD)),
    ("contact.html", test_web.page('<form><label>Email <input type="email" placeholder="you@example.invalid" required></label>'
                                   '<textarea placeholder="Tell us what you need"></textarea><button>Send</button></form>', HEAD)),
    ("about.html", test_web.page('<p>We have been in business since 1998.</p><img src="shed.jpg" alt="The brick shed">', HEAD)),
    ("hours.html", test_web.page('<!-- holiday hours go here in December --><ul><li>Mon to Fri, 7 to 3</li></ul>', HEAD)),
    ("app.html", test_web.page('<div id="root"></div><script>const n = `${items.length} items`; // count\n</script>', HEAD)),
    # React
    ("src/App.jsx", 'import Hero from "./Hero";\nimport "./app.css";\nexport default function App() {\n  return <main><Hero /></main>;\n}\n'),
    ("src/Hero.jsx", 'export default function Hero({ title }) {\n  return (\n    <section style={{ padding: 24 }}>\n'
                     '      <h1>{title}</h1>\n      <img src="/fern.jpg" alt="A sage pot" />\n    </section>\n  );\n}\n'),
    ("src/Cart.tsx", 'type Line = { id: number; qty: number };\nexport function Cart({ lines }: { lines: Line[] }) {\n'
                     '  const total = lines.reduce((s, l) => s + l.qty, 0);\n  return <p>{total} in your basket</p>;\n}\n'),
    ("src/Nav.jsx", 'const links = [{ href: "/", label: "Home" }, { href: "/menu", label: "Menu" }];\nexport default () => (\n'
                    '  <nav>{links.map(l => <a key={l.href} href={l.href}>{l.label}</a>)}</nav>\n);\n'),
    ("src/Price.jsx", 'export const Price = ({ value }) => <span>${value.toFixed(2)}</span>;\nexport const slug = (s) => s.replace(/(\\s)+/g, "-");\n'),
    ("src/Theme.jsx", 'export default ({ children, theme, set }) => <Theme.Provider value={{ theme, set }}>{children}</Theme.Provider>;\n'),
    # Vue
    ("src/App.vue", '<template>\n  <h1>{{ title }}</h1>\n  <p v-if="open">Open now</p>\n</template>\n<script setup>\nconst title = "Corner Shop";\n</script>\n'),
    ("src/Menu.vue", '<template>\n  <ul><li v-for="item in items" :key="item.id">{{ item.name }}: {{ item.price }}</li></ul>\n</template>\n'),
    ("src/Card.vue", '<template>\n  <img :src="photo" :alt="name">\n  <slot />\n</template>\n<style scoped>\nimg { width: 100%; }\n</style>\n'),
    ("src/Form.vue", '<template>\n  <form @submit.prevent="send">\n    <input v-model="email" placeholder="Your email">\n  </form>\n</template>\n'),
    ("src/Count.vue", '<template>\n  <button @click="n++">{{ n }} ferns</button>\n</template>\n<script setup>\nimport { ref } from "vue";\nconst n = ref(0);\n</script>\n'),
    ("src/Foot.vue", '<template>\n  <footer>{{ new Date().getFullYear() }} Corner Shop</footer>\n</template>\n'),
    # Astro
    ("src/pages/index.astro", '---\nimport Base from "../layouts/Base.astro";\n---\n<Base title="Home"><h1>Ferns daily</h1></Base>\n'),
    ("src/layouts/Base.astro", '---\nconst { title } = Astro.props;\n---\n<html lang="en"><head><title>{title}</title></head><body><slot /></body></html>\n'),
    ("src/pages/prices.astro", '---\nconst items = ["Sage", "Mint"];\n---\n<ul>{items.map((i) => <li>{i}</li>)}</ul>\n'),
    ("src/components/Photo.astro", '---\nimport { Image } from "astro:assets";\nimport fern from "../fern.jpg";\n---\n<Image src={fern} alt="A mint pot" />\n'),
    ("src/components/Note.astro", '---\n// shown on the home page\n---\n<p class="note">Closed on public holidays.</p>\n'),
    ("src/pages/visit.astro", '<h2>Visit</h2>\n<p>Two minutes from the station, next to the post office.</p>\n'),
    # Markdown
    ("content/news.md", "---\ntitle: New sage\n---\n\n# New sage\n\nOut of the shed at 7am from Monday.\n"),
    ("content/record.md", "# Starter\n\nMix 50 g compost and 50 g water. Wait 24 hours. Feed it for 5 days.\n\n![The starter in a jar](jar.jpg)\n"),
    ("content/hours.md", "# Hours\n\n- Monday to Friday, 7 to 3\n- Saturday, 8 to 1\n"),
    ("content/code.md", "# Our till\n\n```js\nconst label = `{{name}}`; // TODO\n```\n"),
    ("README.md", "# Site\n\nRun the dev server, then open the page. TODO: photos.\n"),
    ("docs/plan.md", "# Plan\n\nTODO: choose the {{font}}.\n"),
]

E, R = test_handover.EDIT, test_handover.READ
ENDS = [                  # (the answer, what the session did, commits, the notes file updated)
    ("The shop's hours are in content/hours.md.", [R], 0, False),
    ("I read the three files. The price list has 12 ferns.", [R], 0, False),
    ("I changed the headline. Not checked: how it looks on a phone.", [E], 0, False),
    ("Done. Not checked: the form, because nothing is sending mail yet.", [E], 0, False),
    ("The work is done and committed. Not done: the photos, which you still have to send.", [E], 1, True),
    ("Committed the fix and added a line to NOTES.md.", [E], 1, True),
    ("Two commits made; the notes say what each holds.", [E], 2, True),
    ("Which of the two layouts do you want?", [], 0, False),
    ("The tests fail on the date check, so this is not finished.", [E], 0, False),
    ("I have not changed anything yet.", [R], 0, False),
    ("Here is a plan: first the menu, then the contact page.", [], 0, False),
    ("Once you are done with the photos, send them over.", [], 0, False),
    ("It will be complete after the hours are confirmed.", [E], 0, False),
    ("Yes, the shed notes are in the handover file.", [R], 0, False),
    ("I moved the old flyer to archive/.", [E], 0, False),
    ("The page builds. Still to do: the map.", [E], 1, True),
    ("All done. Untested: the printed menu.", [E], 1, True),
    ("Nothing needed changing.", [R], 0, False),
    ("The download is finished, and I am reading it now.", [R], 0, False),
    ("I drafted the reply in drafts/a.txt for you to send.", [E], 0, False),
]


class PageEdits(test_web.Web):
    def test_no_false_alarm(self):
        self.assertEqual(len(PAGES), 30)
        self.settings(preview_folders=["previews"])
        wrong = []
        for name, body in PAGES:
            said = self.write(name, body)
            if said:
                wrong.append((name, said))
        self.assertEqual(wrong, [])


class SessionEnds(test_handover.Handover):
    def test_no_false_alarm(self):
        self.assertEqual(len(ENDS), 20)
        self.settings(notes_file="NOTES.md", handover_file="HANDOVER.md")
        wrong = []
        for k, (text, calls, made, noted) in enumerate(ENDS):
            session = "s%d" % k
            self.start(session)
            for _ in range(made):
                self.commit()
            if noted:
                self.file("NOTES.md", "what was done, session %d\n" % k)
            said = self.said(text, calls, session=session)
            if said:
                wrong.append((text, said))
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()
