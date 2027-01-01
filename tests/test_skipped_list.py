"""Every skip in the Python tests has one line under "## Python" in docs/tests-skipped.md, and every line there
still has its skip. Read from the sources, so it says the same on every system."""
import ast, glob, os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
DOC = os.path.join(ROOT, "docs", "tests-skipped.md")
MARKS = ("skip", "skipIf", "skipUnless", "skipTest", "SkipTest")


def marks(source):
    """The names that hold a skip: Class, Class.method, or "" for the file itself."""
    found = []

    def marked(node):
        name = getattr(node, "attr", getattr(node, "id", None))
        return name in MARKS

    def walk(node, where):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            inside = where + [node.name]
            for decorator in node.decorator_list:
                if marked(getattr(decorator, "func", decorator)):
                    found.append(".".join(inside))
            where = inside
        elif isinstance(node, ast.Call) and marked(node.func):
            found.append(".".join(where))
        for child in ast.iter_child_nodes(node):
            if not (isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and child in node.decorator_list):
                walk(child, where)

    walk(ast.parse(source), [])
    return found


def in_sources():
    keys = set()
    for pattern in (("tests", "test_*.py"), ("packs", "*", "test_*.py")):
        for path in glob.glob(os.path.join(ROOT, *pattern)):
            with open(path, encoding="utf-8") as f:
                rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
                keys.update("%s::%s" % (rel, name) for name in marks(f.read()))
    return keys


def listed():
    with open(DOC, encoding="utf-8") as f:
        section = re.split(r"(?m)^## Python$", f.read())[1]
    return re.findall(r"(?m)^- `([^`]+)`: \S", re.split(r"(?m)^## ", section)[0])


class TheList(unittest.TestCase):
    maxDiff = None

    def test_the_reading_finds_every_way_to_skip(self):
        source = ('import unittest\n'
                  '@unittest.skipIf(1, "a")\nclass A:\n    @unittest.skip("b")\n    def one(self): pass\n'
                  '    def setUp(self):\n        self.skipTest("c")\n'
                  '    def two(self):\n        self.skipTest("e")\n'
                  'def setUpModule():\n    raise unittest.SkipTest("d")\n'
                  'TEXT = "@unittest.skip(1)"\n')
        self.assertEqual(sorted(marks(source)), ["A", "A.one", "A.setUp", "A.two", "setUpModule"])

    def test_every_skip_is_listed(self):
        self.assertEqual(sorted(in_sources() - set(listed())), [], "a skip with no line in docs/tests-skipped.md")

    def test_every_line_still_has_its_skip(self):
        self.assertEqual(sorted(set(listed()) - in_sources()), [], "a line in docs/tests-skipped.md with no skip")

    def test_one_line_each(self):
        lines = listed()
        self.assertEqual(sorted({k for k in lines if lines.count(k) > 1}), [])


if __name__ == "__main__":
    unittest.main()
