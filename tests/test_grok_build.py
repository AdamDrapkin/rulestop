"""Cursor is now Grok Build, with two surfaces that read two files: connect.py cursor protects both."""
import os, unittest

from test_adapters import FILES, Tools
from test_claims import Base

GROK, CURSOR = FILES["grok"], FILES["cursor"]


class BothSurfaces(Tools, Base):
    def there(self, name):
        return os.path.exists(os.path.join(self.p, name))

    def test_cursor_writes_the_terminals_file_too_and_says_so_in_one_line(self):
        r = self.connect("cursor")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(self.there(CURSOR))
        self.assertIn("adapt.py.sh grok pre", self.get(GROK))
        said = [x for x in r.stdout.splitlines() if GROK in x]
        self.assertEqual(len(said), 1, r.stdout)
        self.assertIn("/hooks-trust", said[0])
        self.connect("cursor")                              # again: still this command's to take out
        self.connect("cursor", "--remove")
        self.assertFalse(self.there(GROK))
        self.assertFalse(self.there(CURSOR))

    def test_remove_leaves_a_grok_connection_made_alone(self):
        for order in (("grok", "cursor"), ("cursor", "grok")):
            for tool in order:
                self.connect(tool)
            self.connect("cursor", "--remove")
            self.assertTrue(self.there(GROK), order)
            self.assertFalse(self.there(CURSOR), order)
            self.connect("grok", "--remove")
            self.assertFalse(self.there(GROK), order)

    def test_a_grok_file_that_cannot_be_read_changes_nothing(self):
        os.makedirs(os.path.dirname(os.path.join(self.p, GROK)))
        self.put(GROK, "{ not json")
        r = self.connect("cursor")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(GROK, r.stdout)
        self.assertFalse(self.there(CURSOR))

    def test_the_doctor_says_when_only_the_desktop_apps_file_is_there(self):
        self.connect("cursor")
        only = "its terminal (the command grok) runs no check"
        self.assertNotIn(only, self.run_py("doctor.py").stdout)
        os.remove(os.path.join(self.p, GROK))
        self.assertIn(only, self.run_py("doctor.py").stdout)


if __name__ == "__main__":
    unittest.main()
