"""rules.py says when it found nothing, and writes nothing where there is no RULES.md."""
import os, unittest

from test_claims import Base


class NoRules(Base):
    setup_rules = False

    def test_nothing_to_work_on(self):
        for cmd in ("seed", "build", "check"):
            r = self.run_py("rules.py", cmd)
            self.assertEqual(r.returncode, 1, cmd + r.stdout)
            self.assertIn("no RULES.md", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop")))


class Lookup(Base):
    def test_no_match_says_so(self):
        r = self.run_py("rules.py", "for", "zebra")
        self.assertEqual(r.returncode, 0)
        self.assertIn("No live rule holds", r.stdout)


if __name__ == "__main__":
    unittest.main()
