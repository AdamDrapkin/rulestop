"""Patterns are made at their first use (backstop.later). A broken one, or a module that does not load, is found here
and not first in a person's session."""
import ast, glob, os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
FILES = sorted(glob.glob(os.path.join(SCRIPTS, "**", "*.py"), recursive=True)
               + glob.glob(os.path.join(ROOT, "packs", "*", "*.py")))
FILES = [f for f in FILES if not os.path.basename(f).startswith("test_")]
MAKE_ALL = """
import importlib, os, sys
sys.path.insert(0, sys.argv[1])
import backstop, packs
found = [importlib.import_module(os.path.relpath(f, sys.argv[1])[:-3].replace(os.sep, ".").replace(".__init__", ""))
         for f in sys.argv[2:]]
found += [packs.module(n) for n in packs.names() if os.path.isfile(os.path.join(packs.DIR, n, "checks.py"))]
made = {}
for m in found + [backstop]:
    for name, value in list(vars(m).items()):
        if type(value).__name__ == "later":
            try:
                value.pattern
            except Exception as e:
                sys.exit("%s.%s: %s" % (m.__name__, name, e))
            made[id(value)] = name
print(len(made))
"""


def trees():
    for path in FILES:
        with open(path, encoding="utf-8") as f:
            yield path, ast.parse(f.read(), path)


def late(tree):
    return {t.id for s in tree.body if isinstance(s, ast.Assign) and isinstance(s.value, ast.Call)
            and isinstance(s.value.func, ast.Name) and s.value.func.id == "later" for t in s.targets if isinstance(t, ast.Name)}


class Later(unittest.TestCase):
    def test_every_module_loads_and_every_pattern_is_made(self):
        own = [f for f in FILES if f.startswith(SCRIPTS + os.sep) and os.sep + "githooks" + os.sep not in f]
        r = subprocess.run([sys.executable, "-B", "-c", MAKE_ALL, SCRIPTS] + own, capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(int(r.stdout), sum(len(late(t)) for _, t in trees()), "a late pattern was not looked at")
        self.assertGreater(int(r.stdout), 150)

    def test_a_late_pattern_is_only_used_by_its_own_methods(self):
        """It is no compiled pattern to re.search and the like: they would fail, and a failed check lets much through."""
        names = {os.path.basename(p)[:-3]: late(t) for p, t in trees() if os.sep + "packs" + os.sep not in p}
        wrong = []
        for path, tree in trees():
            parent = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
            for n in ast.walk(tree):
                if isinstance(n, ast.Name):
                    ours = n.id in late(tree)
                elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                    ours = n.attr in names.get(n.value.id, ())
                else:
                    continue
                up = parent.get(n)
                # in a tuple that a loop walks, each is used by its own methods too
                walked = isinstance(up, ast.Tuple) and isinstance(parent[up], (ast.For, ast.comprehension))
                if ours and isinstance(n.ctx, ast.Load) and not walked and not isinstance(up, ast.Attribute):
                    wrong.append("%s:%d %s" % (os.path.relpath(path, ROOT), n.lineno, ast.dump(parent[n])[:80]))
        self.assertEqual(wrong, [])

    def test_a_late_pattern_answers_as_a_compiled_one(self):
        sys.path.insert(0, SCRIPTS)
        import backstop
        late_one, plain = backstop.later(r"(?m)^a(\d)", re.I), re.compile(r"(?m)^a(\d)", re.I)
        self.assertEqual(late_one.findall("A1\na2"), plain.findall("A1\na2"))
        self.assertEqual((late_one.pattern, late_one.flags), (plain.pattern, plain.flags))
        with self.assertRaises(re.error):
            backstop.later("(").search("x")


if __name__ == "__main__":
    unittest.main()
