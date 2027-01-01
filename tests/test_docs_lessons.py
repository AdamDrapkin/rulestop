"""docs/lessons.md: the picture and pages it names are there, and its words for the picture do not overstate."""
import os, re, unittest

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
with open(os.path.join(DOCS, "lessons.md"), encoding="utf-8") as f:
    PAGE = f.read()


class Page(unittest.TestCase):
    def test_what_it_names_is_there(self):
        named = re.findall(r'src="([^"]+)"', PAGE) + re.findall(r"\]\(([\w.-]+\.md)\)", PAGE)
        self.assertEqual(len(named), 2)
        self.assertEqual([n for n in named if not os.path.isfile(os.path.join(DOCS, n))], [])

    def test_two_desks_in_the_picture_are_empty_so_it_does_not_say_each(self):
        self.assertNotIn("figure at each desk", PAGE)      # looked at by eye: office.png has two empty desks


if __name__ == "__main__":
    unittest.main()
