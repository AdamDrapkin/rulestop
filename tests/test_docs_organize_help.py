"""organize.py's own help says what `look` lists; both agree. A list of what nothing checks was taken out of the
program on purpose (test_organize.py), so the help does not promise one."""
import os, unittest

from test_claims import Base


class Help(Base):
    def test_the_help_promises_no_list_that_look_does_not_print(self):
        self.put(os.path.join(self.p, "CLAUDE.md"), "# Shop\nNever send mail unasked.\n")
        help_ = self.run_py("organize.py", "--help").stdout
        self.assertNotIn("nothing checks", help_)
        self.assertIn("what the hooks run", help_)
        self.assertIn("WHAT EACH HOOK RUNS", self.run_py("organize.py", "look").stdout)


if __name__ == "__main__":
    unittest.main()
