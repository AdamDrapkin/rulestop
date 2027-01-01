"""A quote inside "$( )" in a script file pairs with one far below, so the whole text seems to read. The commands
are only asked of the check; nothing here is run."""
import unittest

from test_lastline import MORE, ODD
from test_claims import Base


class Script(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)

    def test_a_lone_quote_in_a_script_file(self):
        for harm in ["rm -rf ../old", "git push --force origin main"] + MORE[:1]:
            for top in ODD + ['echo "`echo \\"\'\\"`"\n']:
                with self.subTest(top=top, harm=harm):
                    self.put("s.sh", top + harm + "\necho 'x\n")
                    self.assertIn(self.bash("bash s.sh").returncode, (2, 3))

    def test_an_everyday_script_stays_free(self):
        self.put("s.sh", 'echo "$(echo "\'")"\necho \'x\'\nls `pwd`\nrm -rf build\n')
        self.assertAllowed(self.bash("bash s.sh"))


if __name__ == "__main__":
    unittest.main()
