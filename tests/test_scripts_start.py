"""scripts/start.py: an answer that would be lost or made up from a mistake stops the start; nothing is written."""
import os, unittest

from test_claims import Base


class Answers(Base):
    setup_rules = False

    def refused(self, *args):
        before = sorted(os.listdir(self.p))
        r = self.run_py("start.py", *args)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("Nothing was written", r.stdout)
        self.assertEqual(sorted(os.listdir(self.p)), before)
        return r.stdout

    def test_a_misspelled_name_in_the_answers_file_is_not_dropped(self):
        path = os.path.join(self.top, "a.json")
        self.put(path, '{"what": "a sign", "nevers": "send mail"}')
        self.assertIn('"nevers"', self.refused("--answers", path, "--decide"))

    def test_an_answers_file_that_holds_no_object(self):
        path = os.path.join(self.top, "a.json")
        self.put(path, '["send mail"]')
        self.assertIn("JSON object", self.refused("--answers", path, "--decide"))

    def test_the_next_option_is_not_taken_as_an_answer(self):
        self.assertIn("'--cost' is not an option of start.py, or has no value",
                      self.refused("--cost", "--decide"))


if __name__ == "__main__":
    unittest.main()
