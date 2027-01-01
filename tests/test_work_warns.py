"""setup.py --work: a pack that will only warn is named as one before the yes, with the line for stopping, and again
after it."""
import unittest

from test_claims import Base


class WorkWarns(Base):
    def test_the_preview_and_the_answer_name_the_packs_that_only_warn(self):
        before = self.run_py("setup.py", "--work", "3", "4").stdout
        self.assertIn("will only warn: they stop nothing", before)
        self.assertIn("Stopping is recommended", before)
        for name in ("money", "outreach"):
            self.assertIn("--pack %s --mode stop" % name, before)
        self.assertNotIn("--pack safety --mode stop", before)      # Safety stops from the start
        after = self.run_py("setup.py", "--work", "3", "4", "--yes").stdout
        said = [l for l in after.splitlines() if l.startswith("Only warn, stopping nothing: ")]
        self.assertEqual(len(said), 1, after)
        for name in ("money", "outreach"):
            self.assertIn(name, said[0])
            self.assertIn("--pack %s --mode stop" % name, after)
        self.assertNotIn("safety", said[0])
        for name in ("money", "outreach"):                          # the line it gives does what it says
            self.assertEqual(self.run_py("setup.py", "--pack", name, "--mode", "stop").returncode, 0)
        again = self.run_py("setup.py", "--work", "3", "4").stdout
        self.assertNotIn("will only warn", again)


if __name__ == "__main__":
    unittest.main()
