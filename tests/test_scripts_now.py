"""now.py run by hand: broken settings are said on the page, and a folder is called a folder."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_claims as t  # noqa: E402


class Now(t.Base):
    def test_broken_settings_are_said(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            f.write("{bad")
        r = self.run_py("now.py", "--write", "page.md")
        self.assertIn("enforcement.json cannot be read", r.stdout)
        with open(os.path.join(self.p, "page.md")) as f:
            self.assertIn("enforcement.json cannot be read", f.read())

    def test_a_folder_is_not_called_a_file(self):
        os.mkdir(os.path.join(self.p, "notes"))
        r = self.run_py("now.py", "--write", "notes")
        self.assertEqual(r.returncode, 1)
        self.assertIn("notes was not written: it is a folder", r.stdout)


if __name__ == "__main__":
    unittest.main()
