"""try_result.py fails, and says why, when it cannot read what it was asked to."""
import os, unittest

from test_claims import Base


class TryResult(Base):
    setup_rules = False

    def test_a_folder_that_is_not_there(self):
        r = self.run_py("try_result.py", "codex", "--project", os.path.join(self.top, "nope"))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("there is no folder", r.stdout)

    def test_a_project_that_is_not_set_up(self):
        r = self.run_py("try_result.py", "codex")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("not set up", r.stdout)

    def test_a_time_that_is_not_one(self):
        r = self.run_py("try_result.py", "codex", "--since", "yesterday")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("'yesterday'", r.stdout)


if __name__ == "__main__":
    unittest.main()
