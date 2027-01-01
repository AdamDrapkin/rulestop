"""docs/locked-mode.md: what has to be there before the lock starts, and words a newcomer does not know."""
import argparse, os, subprocess, sys, unittest
from unittest import mock

from test_claims import Base, ROOT, S

sys.path.insert(0, S)
import lock


def page():
    with open(os.path.join(ROOT, "docs", "locked-mode.md"), encoding="utf-8") as f:
        return f.read()


@unittest.skipIf(os.name == "nt", "there is no lock on native Windows")
class Before(Base):
    setup_rules = False

    def refusal(self):
        options = argparse.Namespace(folder=self.p, allow=[], env=[], mask=[], read=[])
        with mock.patch.object(lock, "runtime", return_value=["/opt/srt"]):
            with self.assertRaises(lock.Stop) as stopped:
                lock.start(options, ["bash"])
        return str(stopped.exception)

    def test_the_page_says_what_the_lock_refuses_to_start_without(self):
        self.assertIn("no RULES.md", self.refusal())
        start = page().split("## Start it", 1)[1].split("```sh\npython3", 1)[0]
        self.assertIn("no `RULES.md`", start)
        self.assertIn("no git commit", start)


class Screen(unittest.TestCase):
    """lock.py gives a tool no terminal of its own on a Mac, so the page must not tell anyone to start its screen."""

    def test_the_start_line_is_one_request_at_a_time(self):
        line = [l for l in page().splitlines() if l.startswith('python3 "$R/scripts/lock.py"')]
        self.assertEqual(len(line), 1)
        self.assertIn('-- claude -p "', line[0])

    def test_the_page_says_why_and_what_was_seen_of_terminals(self):
        said = " ".join(page().split())
        for words in ("one request at a time", "write into another terminal",
                      "cannot read what is typed into another terminal"):
            self.assertIn(words, said)


class Words(unittest.TestCase):
    def test_explained_at_first_use(self):
        body = page()
        for word, meaning in (("box", "a closed-off space"), ("loopback", "its own private network"),
                              ("here-document", "lines typed into a command")):
            first = body.index(word)
            self.assertIn(meaning, body[max(0, first - 200):first + 250], word)


if __name__ == "__main__":
    unittest.main()
