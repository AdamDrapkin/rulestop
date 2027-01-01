"""team.py run by hand: a question that gets no answer is a no, said plainly."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_claims as t  # noqa: E402


class Team(t.Base):
    setup_rules = False

    def test_the_end_of_input_at_the_question_is_a_no(self):
        r = t.typed_at_a_stand_in([os.path.join(t.S, "team.py"), "example"], "", self.p, self.env)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("Nothing was written", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, "TEAM.md")))


if __name__ == "__main__":
    unittest.main()
