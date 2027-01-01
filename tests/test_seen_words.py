"""No page says that Claude Code is needed. A page may name it as the place where something happens, and then says
what the other tools do. README.md and CHANGELOG.md are changed apart from the other pages and are not looked at."""
import os, re, subprocess, unittest

from test_claims import ROOT

CC = r"Claude Code(?!'s)"
SAYS = [re.compile(p, re.I) for p in (
    r"\b(needs?|needed|requires?)\b[:*\s]*(a |an |the )?Claude Code(?!'s)",
    CC + r"( [\d.]+( or later)?)? (is )?(needed|required)\b",
    CC + r"( [\d.]+( or later)?)? only\b",
    r"(?<!tried )(?<!seen )\bonly( works?)?( in| with| on| for| under)? " + CC + r"(?! is known)",
    r"\bworks? only (in|with) Claude Code",
    r"\bIt works in Claude Code\.")]
LEFT = ("README.md", "CHANGELOG.md")


def found(text):
    """What a page's text says that it should not. Lines wrap, so blank space counts as one space."""
    flat = " ".join(text.split())
    return [flat[max(0, m.start() - 60):m.end() + 20] for p in SAYS for m in p.finditer(flat)]


def pages():
    names = subprocess.run(["git", "ls-files", "-z", "*.md", "*.html"], cwd=ROOT, capture_output=True,
                           text=True, check=True).stdout.split("\0")
    return [n for n in names if n and n not in LEFT and not n.startswith("tests/")]


class NoPageSaysNeeded(unittest.TestCase):
    def test_the_patterns_see_what_they_are_for(self):
        for words in ("It needs Claude Code.", "This needs Claude\nCode 2.1.332 or later.", "- **You need:** Claude Code.",
                      "Claude Code only.", "Only Claude Code gets this line.", "work in Claude Code only.",
                      "It works in Claude Code."):
            self.assertTrue(found(words), words)
        for words in ("In Claude Code you are asked first.", "It needs a paid Claude plan.",
                      "Of temp folders only Claude Code's own.", "Only Claude Code is known here to read it.",
                      "The skills have been tried only in Claude Code."):
            self.assertEqual(found(words), [], words)

    def test_pages(self):
        said = []
        for name in pages():
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                said += ["%s: %s" % (name, words) for words in found(f.read())]
        self.assertEqual(said, [], "\n" + "\n".join(said))


if __name__ == "__main__":
    unittest.main()
