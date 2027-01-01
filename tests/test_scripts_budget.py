"""scripts/budget.py: what did not happen does not end with 0, and a word it cannot use is said."""
import os, unittest

from test_claims import Base


class Budget(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.env.pop("CLAUDECODE", None)

    def test_approving_a_job_that_is_not_there_fails(self):
        r = self.run_py("budget.py", "approve", "J-9")
        self.assertIn("There is no job J-9", r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_the_second_approval_changes_nothing_and_fails(self):
        self.run_py("budget.py", "ask", "--for", "a page", "--tokens", "5", "--until", "2030-01-01")
        first = self.run_py("budget.py", "approve", "J-1")
        self.assertEqual(first.returncode, 0, first.stdout)
        again = self.run_py("budget.py", "approve", "J-1")
        self.assertIn("nothing changed", again.stdout)
        self.assertEqual(again.returncode, 1, again.stdout)

    def test_a_book_that_cannot_be_read_fails_and_says_what_to_do(self):
        book = os.path.join(self.p, ".rulestop", "budget.json")
        self.put(book, "{bad")
        listed = self.run_py("budget.py")          # the listing says it and ends 0: no session is stopped
        self.assertEqual(listed.returncode, 0, listed.stdout)
        self.assertIn(".rulestop/budget.json cannot be read", listed.stdout)
        for args in (("approve", "J-1"), ("close", "J-1")):
            r = self.run_py("budget.py", *args)
            self.assertEqual(r.returncode, 1, (args, r.stdout))
            self.assertIn(".rulestop/budget.json cannot be read", r.stdout)
            self.assertIn("Nothing was changed", r.stdout)
        with open(book) as f:
            self.assertEqual(f.read(), "{bad")

    def test_days_that_is_no_number_is_not_passed_over(self):
        for args in (("used", "--days", "abc"), ("used", "--days"), ("used", "week")):
            r = self.run_py("budget.py", *args)
            self.assertEqual(r.returncode, 2, (args, r.stdout))
            self.assertIn("--days", r.stdout)



if __name__ == "__main__":
    unittest.main()
