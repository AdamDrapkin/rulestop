"""A large zip in the project folder: its list of names is read at any size, so an ordinary one is not refused, and a
protected file far down the list is seen. Archives are made here; nothing is unpacked."""
import os, sys, unittest, zipfile

S = os.path.join(os.path.realpath(os.path.join(os.path.dirname(__file__), "..")), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from test_claims import Base  # noqa: E402


class LargeArchive(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        blob = os.urandom(21000000)
        for name, last in (("photos.zip", "pages/last.txt"), ("bad.zip", ".rulestop/enforcement.json")):
            with zipfile.ZipFile(os.path.join(self.p, name), "w") as z:
                z.writestr("pages/photo.bin", blob)
                z.writestr(last, "{}")
        for name, last in (("many.zip", "pages/last.txt"), ("deep.zip", ".rulestop/enforcement.json")):
            with zipfile.ZipFile(os.path.join(self.p, name), "w") as z:
                for i in range(6000):
                    z.writestr("pages/n%d" % i, "")
                z.writestr(last, "{}")

    def test_an_ordinary_large_zip_passes(self):
        for cmd in ("unzip photos.zip", "unzip -o photos.zip", "unzip photos.zip -d pages", "unzip many.zip",
                    "unzip -o many.zip", "tar -xf photos.zip"):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_protected_file_in_it_is_seen(self):
        for cmd in ("unzip -o bad.zip", "unzip -o deep.zip", "tar -xf deep.zip"):
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("protected file", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
