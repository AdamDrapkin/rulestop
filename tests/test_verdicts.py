"""docs/verdicts.md gives a verdict for every line of docs/limits.md, and the two cannot drift apart."""
import os, re, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
KINDS = ("mended", "cannot", "open")


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def plain(text):
    return re.sub(r"\s+", " ", text.replace("`", "").replace("\\|", "|")).strip()


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def lines_of_the_page():
    """Every line of the page that says something: not a heading, a table's head, or words that lead into a list."""
    text = read("docs", "limits.md").split("\n")
    out = []
    for n, line in enumerate(text):
        head = line.startswith("|") and (line.startswith("|---") or text[n + 1:n + 2] and text[n + 1].startswith("|---"))
        if line.strip() and not line.startswith("#") and not head and not line.rstrip().endswith(":"):
            out.append(plain(line))
    return out


def verdicts():
    """(the page's words, the verdict, the proof or the reason) of each row."""
    rows = [cells(l) for l in read("docs", "verdicts.md").split("\n") if l.startswith("|") and not l.startswith("|---")]
    return [(plain(r[0]), r[1], r[2]) for r in rows if r[0] != "The page's words"]


class Verdicts(unittest.TestCase):
    def test_every_line_of_the_page_has_a_verdict(self):
        words = [w for w, _, _ in verdicts()]
        missing = [l[:90] for l in lines_of_the_page() if not any(w in l for w in words)]
        self.assertEqual(missing, [])

    def test_every_verdict_is_about_words_the_page_still_has(self):
        page = lines_of_the_page()
        stale = [w for w, _, _ in verdicts() if len(w) < 8 or not any(w in l for l in page)]
        self.assertEqual(stale, [])

    def test_the_kinds_and_what_each_must_say(self):
        for words, kind, said in verdicts():
            with self.subTest(words):
                self.assertIn(kind, KINDS)
                self.assertGreater(len(said), 10)
                if kind == "cannot":
                    self.assertIn(" Do: ", " " + said)

    def test_a_mended_line_names_tests_that_are_there(self):
        for words, kind, said in verdicts():
            if kind != "mended":
                continue
            with self.subTest(words):
                named = re.findall(r"`([\w./-]+\.py)::(?:\w+\.)?(test_\w+)`", said)
                self.assertTrue(named, "no test named")
                for path, test in named:
                    self.assertIn("def %s(" % test, read(*path.split("/")))


if __name__ == "__main__":
    unittest.main()
