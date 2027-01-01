"""scripts/bites.py: with a settings file that cannot be read, that is what it says."""
import unittest

from test_claims import Base


class Broken(Base):
    def test_it_names_the_broken_file_and_not_a_missing_setting(self):
        self.put(__import__("os").path.join(self.p, "app.py"), "X = 1\n")
        self.put(__import__("os").path.join(self.p, ".rulestop", "enforcement.json"), "{bad")
        r = self.run_py("bites.py", "app.py")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(".rulestop/enforcement.json cannot be read", r.stdout)


if __name__ == "__main__":
    unittest.main()
