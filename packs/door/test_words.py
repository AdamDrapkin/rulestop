"""The pack's own texts say what is stopped and what is asked, never that a file cannot be changed."""
import ast, os, re, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OLD = re.compile(r"(?i)may (be )?(write|written)|\bwho may\b|keeps roles|keeps? (no|the|a|this) file|keeps nothing|"
                 r"protect|cannot be changed|\bshut\b|by the roles|only (one|some) may|kept (file|from)")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def section(text):
    return "## A file " + text.split("\n## A file ", 1)[1].split("\n## ", 1)[0]


def said(source):
    """The strings the program can show: every text in it but the notes for programmers."""
    tree = ast.parse(source)
    notes = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
             and n.body and isinstance(n.body[0], ast.Expr)}
    return "\n".join(n.value for n in ast.walk(tree)
                     if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in notes)


class Words(unittest.TestCase):
    def test_no_old_word_comes_back(self):
        texts = {"checks.py": said(read(HERE, "checks.py")), "rules.md": read(HERE, "rules.md"),
                 "pack.json": read(HERE, "pack.json"), "README.md": section(read(HERE, "README.md")),
                 "docs/limits.md": section(read(ROOT, "docs", "limits.md")),
                 "the front page": "\n".join(l for l in read(ROOT, "README.md").split("\n") if "packs/door/README.md#" in l)}
        for name, text in texts.items():
            self.assertEqual([], [m.group(0) for m in OLD.finditer(text)], name)

    def test_the_page_lists_what_is_not_seen(self):
        page = section(read(HERE, "README.md"))
        for word in ("handed on by another command", "a variable", "a list", "a pattern", "a script"):
            self.assertIn(word, page.split("**Not seen")[-1], word)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
