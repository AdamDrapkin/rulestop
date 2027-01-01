"""docs/checks.md: its command lines run as written, and words a newcomer does not know are explained."""
import os, re, shlex, unittest

from test_claims import Base, ROOT


def page():
    with open(os.path.join(ROOT, "docs", "checks.md"), encoding="utf-8") as f:
        return f.read()


class Lines(Base):
    def test_every_script_line_runs_from_the_project_folder(self):
        lines = re.findall(r"`python3 ([^`]*scripts/[^`]*)`", page())
        self.assertGreater(len(lines), 2)
        for line in lines:
            words = shlex.split(line.replace("$R", ROOT.replace("\\", "/")))
            r = self.sh("python3 -B " + " ".join(shlex.quote(w) for w in words))
            self.assertEqual(r.returncode, 0, line + "\n" + r.stdout + r.stderr)


class Words(unittest.TestCase):
    def test_explained_at_first_use(self):
        body = page()
        for word, meaning in (("packs", "a set of checks you switch on by name"),
                              ("hooks", "small programs a coding tool runs before and after each action"),
                              ("connected tool", "such as email"),
                              ("kill switch", "puts every check on watch")):
            first = body.lower().index(word)
            self.assertIn(meaning, body[max(0, first - 200):first + 250], word)


if __name__ == "__main__":
    unittest.main()
