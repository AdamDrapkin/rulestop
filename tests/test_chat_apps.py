"""docs/chat-apps.md and the two chat files: what was not tried is said, and no stop is promised."""
import os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
APPS = ["Claude chat", "Claude Cowork", "ChatGPT", "Gemini", "Grok"]
SKILL, PASTE = "docs/chat/way-of-working/SKILL.md", "docs/chat/paste.md"
ACT = r"\b(?:block|stop|refus|prevent)\w*"
# a denial: "stops nothing", or a "not" word before the verb in the same clause
DENIED = r"%s nothing\b|\b(?:nothing|not|no|never|cannot)\b[^,;:]*%s" % (ACT, ACT)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def body(text):
    return re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S).strip()


def promises(text):
    """The sentences that speak of stopping an action and do not deny it."""
    sentences = re.split(r"(?<=[.!?])\s+|\n\s*\n|\n(?=\s*(?:[-*#|]|\d+\.))", text)
    return [s for s in sentences if len(re.findall(ACT, s, re.I)) > len(re.findall(DENIED, s, re.I))]


class Page(unittest.TestCase):
    def setUp(self):
        self.page = read("docs/chat-apps.md")

    def test_first_lines_say_nothing_was_tried(self):
        top = " ".join(self.page.split("\n")[:6])
        self.assertRegex(top, r"(?i)\b(nothing|none)\b[^.]*\btried\b")

    def test_one_row_for_each_app(self):
        self.assertIn("\n## The apps\n", self.page)
        part = self.page.split("\n## The apps\n", 1)[1].split("\n## ", 1)[0]
        rows = [[c.strip() for c in line.strip()[1:-1].split("|")]
                for line in part.split("\n") if line.strip().startswith("|")]
        self.assertGreater(len(rows), 2, "no table")
        self.assertEqual(rows[0][:4], ["App", "Verdict", "Tried", "What the maker's page says"])
        self.assertRegex(rows[0][4], r"\ASource \(opened (YYYY-MM-DD|\d{4}-\d\d-\d\d)\)\Z")
        rows = rows[2:]
        self.assertEqual(sorted(r[0] for r in rows), sorted(APPS))
        for row in rows:
            with self.subTest(app=row[0]):
                self.assertEqual(len(row), 5)
                self.assertIn(row[1], ("works", "only advises", "cannot"))
                self.assertEqual(row[2], "not tried")
                linked = re.search(r"\[[^\]]+\]\(https://[^)\s]+\)", " ".join(row))
                self.assertTrue(linked or "not known" in " ".join(row), "no source and not 'not known'")
                if re.search(r"\]\(https://", row[4]):
                    self.assertRegex(row[4], r"\b\d{4}-\d\d-\d\d\b")

    def test_links_the_two_files(self):
        for path in ("chat/way-of-working/SKILL.md", "chat/paste.md"):
            self.assertIn("](%s)" % path, self.page)


class Files(unittest.TestCase):
    def test_readme_links_the_page_once(self):
        self.assertEqual(read("README.md").count("](docs/chat-apps.md"), 1)

    def test_header(self):
        head = re.match(r"---\n(.*?)\n---\n", read(SKILL), re.S).group(1)
        self.assertIn("name: rulestop-way-of-working", head.split("\n"))
        said = re.search(r"^description: (.+)$", head, re.M).group(1)
        self.assertLess(len(said), 200)
        self.assertEqual(promises(said), [])

    def test_each_says_at_the_top_that_it_stops_nothing(self):
        for path in (SKILL, PASTE):
            top = " ".join(body(read(path)).split("\n")[:5])
            self.assertIn("stops nothing", top, path)

    def test_neither_promises_a_stop(self):
        for path in (SKILL, PASTE):
            self.assertEqual(promises(read(path)), [], path)

    def test_the_promise_finder_finds_a_promise(self):
        for said in ("It blocks a delete.", "This prevents mistakes.", "It does not send, and it refuses a delete."):
            self.assertEqual(len(promises(said)), 1, said)
        for said in ("It stops nothing.", "This page cannot block an action."):
            self.assertEqual(promises(said), [], said)

    def test_both_hold_the_same_way_of_working(self):
        self.assertEqual(body(read(SKILL)), read(PASTE).strip())


if __name__ == "__main__":
    unittest.main()
