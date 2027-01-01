"""Disk care: one warning, at most once a day, when free space is under the person's number."""
import json, os, time, unittest

from test_keep import Made


class Low(Made):
    def number(self, gb):
        self.run_py("setup.py", "--pack", "disk-care")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            chosen = json.load(f)
        chosen["disk-care"]["min_free_gb"] = gb
        self.write(path, json.dumps(chosen))

    def test_told_once_a_day_and_nothing_is_held(self):
        self.number(10 ** 9)
        first = self.bash("echo hello")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("disk-care/low-space", first.stdout)
        self.assertNotIn("disk-care/low-space", self.bash("echo hello").stdout)
        stamp = os.path.join(self.p, ".rulestop", "state", "disk-care-warned")
        yesterday = time.time() - 25 * 3600
        os.utime(stamp, (yesterday, yesterday))
        self.assertIn("disk-care/low-space", self.bash("echo hello").stdout)

    def test_a_number_with_a_fraction_counts(self):
        self.number(10 ** 9 + 0.5)
        self.assertIn("disk-care/low-space", self.bash("echo hello").stdout)

    def test_enough_space_says_nothing(self):
        self.number(0)
        self.assertNotIn("low-space", self.bash("echo hello").stdout)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
