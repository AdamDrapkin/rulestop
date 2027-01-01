"""would.py answers --help, and names what is wrong with broken settings."""
import os, unittest

from test_claims import Base


class Would(Base):
    def test_help(self):
        r = self.run_py("would.py", "--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Would this command be stopped", r.stdout)

    def test_broken_settings_are_named(self):
        self.put(os.path.join(self.p, ".rulestop", "enforcement.json"), "broken")
        r = self.run_py("would.py", "git push")
        self.assertIn(".rulestop/enforcement.json cannot be read", r.stdout)


if __name__ == "__main__":
    unittest.main()
