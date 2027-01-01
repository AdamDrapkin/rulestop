"""The skill search-first: short, free ways before paid ones, a reason, a source, nothing from memory."""
import os, re, unittest

from test_claims import ROOT


class SearchFirst(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "skills", "search-first", "SKILL.md"), encoding="utf-8") as f:
            self.body = f.read()

    def test_the_head(self):
        head = self.body.split("\n---\n", 1)[0].split("\n")
        self.assertEqual(head[:2], ["---", "name: search-first"])
        self.assertTrue(head[2].startswith("description: "))
        self.assertLessEqual(len(head[2]) - len("description: "), 1024)
        self.assertEqual(len(head), 3)

    def test_short(self):
        self.assertLessEqual(len(self.body.split("\n")), 40)

    def test_the_four_points_in_their_order(self):
        said = " ".join(self.body.split())
        at = [said.index(w) for w in ("Free ways first", "The project:", "The maker's own page", "A paid way needs a reason first",
                                      "Name the source beside each fact", "Do not fill the gap from memory")]
        self.assertEqual(at, sorted(at))

    def test_it_says_it_is_no_check(self):
        self.assertRegex(self.body, r"not a check")

    def test_the_researcher_role_names_it(self):
        with open(os.path.join(ROOT, "roles", "researcher.md"), encoding="utf-8") as f:
            self.assertTrue(re.search(r"(?m)^Skills it follows .*`search-first`", f.read()))


if __name__ == "__main__":
    unittest.main()
