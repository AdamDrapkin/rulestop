"""Lines the organiser adds to a file with CRLF line ends end in CRLF too: under a heading, at the end, after a move."""
import re, unittest

from test_organize_jobs import Jobs

LF = re.compile(rb"(?<!\r)\n")


class Crlf(Jobs):
    def run_moves(self, files, moves, **jobs):
        for rel, text in files.items():
            self.add(rel, text)
        out = self.ask(self.nothing(**jobs), move=[{"at": at, "to": to} for at, to in moves])
        r = self.org("apply", "--yes", self.code(out))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def nothing(self, **changed):
        jobs = {str(n): {"answer": "nothing"} for n in range(1, 11)}
        jobs.update({k[1:]: v for k, v in changed.items()})
        return jobs

    def all_crlf(self, rel, *words):
        body = self.raw(rel)
        self.assertEqual(LF.findall(body), [], (rel, body))
        for w in words:
            self.assertIn(w, body)

    def test_moved_to_a_file_at_the_end_and_under_its_heading(self):
        self.run_moves({"CLAUDE.md": "# Shop\r\nCall the maker.\r\nWe chose oak, as it lasts.\r\n",
                        "notes/todo.txt": "Order compost.\r\n",
                        "NEXT.md": "# Next\r\n\r\n## The next step\r\nSweep.\r\n\r\n## Later\r\nNothing.\r\n",
                        "DECISIONS.md": "# Decisions"},
                       (("CLAUDE.md:2", "next"), ("CLAUDE.md:3", "decisions")),
                       j2={"answer": "yours", "at": ["notes/todo.txt:1"]})
        self.all_crlf("notes/todo.txt", b"Call the maker.\r\n", b"Order compost.\r\n")
        self.all_crlf("CLAUDE.md")

    def test_under_the_heading(self):
        self.run_moves({"CLAUDE.md": "# Shop\r\nCall the maker.\r\n",
                        "NEXT.md": "# Next\r\n\r\n## The next step\r\nSweep.\r\n\r\n## Later\r\nNothing.\r\n"},
                       (("CLAUDE.md:2", "next"),), j2={"answer": "yours", "at": ["NEXT.md:4"]})
        self.all_crlf("NEXT.md", b"Sweep.\r\nCall the maker.\r\n")

    def test_several_lines_and_a_question_at_the_end(self):
        self.run_moves({"CLAUDE.md": "# Shop\r\nCall the maker.\r\nThen the miller.\r\nBlue or green?\r\n",
                        "notes/todo.txt": "Order compost.\r\n", "QUESTIONS.md": "# Questions\r\n\r\n## Open\r\n"},
                       (("CLAUDE.md:2-3", "next"), ("CLAUDE.md:4", "unsure")),
                       j2={"answer": "yours", "at": ["notes/todo.txt:1"]}, j6={"answer": "yours", "at": ["QUESTIONS.md:1"]})
        self.all_crlf("notes/todo.txt", b"Call the maker.\r\n", b"Then the miller.\r\n")
        self.all_crlf("QUESTIONS.md", b"Blue or green?")


if __name__ == "__main__":
    unittest.main()
