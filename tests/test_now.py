"""now.py: one short page of what goes on in a project. It reads only; what is missing is left out."""
import os
import unittest

from test_claims import Base

TICKET = "Status: %s\nOwner: %s\nWaiting for:%s\n\n## Goal\n%s\n"


class Now(Base):
    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.p)
                      for d, _, fs in os.walk(self.p) if ".git" not in d.split(os.sep) for f in fs)

    def now(self, *args):
        r = self.run_py("now.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def fill(self):
        os.mkdir(os.path.join(self.p, "tickets"))
        self.put("NEXT.md", "# Next\n\n## The next step\nPaint the door sign.\n")
        self.put("tickets/01-sign.md", TICKET % ("claimed", "ann", "", "A sign for the door."))
        self.put("tickets/02-shelf.md", TICKET % ("open", "", " person", "A shelf."))
        self.put("tickets/03-old.md", TICKET % ("resolved", "bo", "", "Old."))
        self.put("QUESTIONS.md", "# Questions\n\n## Open\n- Which colour for the sign?\n")
        self.put("DECISIONS.md", "# Decisions\n\n" + "".join("- 2026-01-0%d: choice number %d\n" % (n, n) for n in range(1, 6)))
        self.put("HANDOVER.md", "<!-- rulestop handover -->\n# Handover\n\n## Waiting on the person\nSay yes to the price.\n")

    def test_every_part(self):
        self.fill()
        self.assertRefused(self.bash("git push origin main"))
        said = self.now()
        for words in ("Paint the door sign.", "01-sign.md", "ann", "02-shelf.md", "Which colour", "Say yes to the price",
                      "choice number 5", "choice number 3", "tickets/", "git push origin main"):
            self.assertIn(words, said)
        for words in ("choice number 2", "03-old"):
            self.assertNotIn(words, said)

    def test_it_only_reads(self):
        self.fill()
        before = self.files()
        self.now()
        self.assertEqual(self.files(), before)

    def test_a_missing_file_is_left_out(self):
        said = self.now()
        for title in ("Next step", "Claimed tickets", "Waiting for you", "decisions", "Last stops"):
            self.assertNotIn(title, said)

    def test_nothing_there_yet_is_said_plainly(self):
        self.env["CLAUDE_PROJECT_DIR"] = os.path.join(self.top, "empty")
        os.mkdir(self.env["CLAUDE_PROJECT_DIR"])
        r = self.run_py("now.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Nothing to show yet", r.stdout)
        self.assertEqual(os.listdir(self.env["CLAUDE_PROJECT_DIR"]), [])

    def test_write_only_when_asked_and_never_over_your_file(self):
        self.fill()
        before = self.files()
        self.now("--write", "page.md")
        self.assertEqual(sorted(before + ["page.md"]), self.files())
        self.assertIn("Paint the door sign.", self.get("page.md"))
        self.now("--write", "page.md")                  # its own earlier page is replaced
        for path in ("DECISIONS.md", ".rulestop/enforcement.json", ".rulestop/new.md"):
            held = self.get(path) if os.path.exists(os.path.join(self.p, path)) else None
            r = self.run_py("now.py", "--write", path)
            self.assertEqual(r.returncode, 1, path + r.stdout)
            self.assertIn("not written", r.stdout)
            self.assertEqual(self.get(path) if held is not None else None, held)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "new.md")))

    def test_a_key_in_a_note_is_hidden(self):
        key = "ghp_" + "a1B2" * 10
        self.put("NEXT.md", "## The next step\nUse %s today.\n" % key)
        self.assertNotIn(key, self.now())

    def test_help_and_unknown_option(self):
        before = self.files()
        self.assertIn("--write", self.now("--help"))
        r = self.run_py("now.py", "--wrte", "x")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.files(), before)


if __name__ == "__main__":
    unittest.main()
