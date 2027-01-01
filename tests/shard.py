"""One part of the tests: python3 -B tests/shard.py 1 12. The parts run side by side and together hold every test once.
Or only the files named in TESTS, a pack's too: TESTS="test_seen packs/disk-care/test_low.py" python3 -B tests/shard.py only"""
import glob, json, os, re, sys, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)


def units():
    """What is shared out: each file of tests/ by its name and each pack's test by its path. test_packs only
    gathers the packs' tests for a run of the whole folder, so here it is no unit of its own."""
    names = [os.path.basename(f)[:-3] for f in glob.glob(os.path.join(HERE, "test_*.py"))]
    packs = [os.path.relpath(f, ROOT).replace(os.sep, "/")
             for f in glob.glob(os.path.join(ROOT, "packs", "*", "test_*.py"))]
    return sorted([n for n in names if n != "test_packs"] + packs)


def part(n, of):
    """The units of one part, shared out by the measured seconds in shard_seconds.json; a new file counts 20."""
    with open(os.path.join(HERE, "shard_seconds.json"), encoding="utf-8") as f:
        seconds = json.load(f)
    parts = [[0, []] for _ in range(of)]
    for name in sorted(units(), key=lambda x: -seconds.get(x, 20)):
        lightest = min(parts, key=lambda p: p[0])
        lightest[0] += seconds.get(name, 20)
        lightest[1].append(name)
    return parts[n - 1][1]


def load(names):
    """The tests of these units. A pack's file is loaded from its path: it may be named like one in tests/."""
    loader, suite = unittest.defaultTestLoader, unittest.TestSuite()
    for name in names:
        if name.startswith("packs/"):
            import test_packs
            suite.addTests(test_packs.pack_tests(loader, os.path.join(ROOT, name)))
        else:
            suite.addTests(loader.loadTestsFromName(os.path.basename(name).removesuffix(".py")))
    return suite


def chosen(text):
    """The named test files, each one of the files that are there; anything else stops the run."""
    every = [os.path.relpath(f, ROOT).replace(os.sep, "/")
             for pattern in (("tests", "test_*.py"), ("packs", "*", "test_*.py")) for f in glob.glob(os.path.join(ROOT, *pattern))]
    known = {path: path for path in every}
    for path in every:                                  # a file of tests/ also by its own name
        if path.startswith("tests/"):
            known[os.path.basename(path)] = known[os.path.basename(path)[:-3]] = path
    names = [n for n in re.split(r"[\s,]+", text) if n]
    unknown = [n for n in names if n not in known]
    if unknown or not names:
        sys.exit("No such test file: %s" % (", ".join(map(repr, unknown)) or "the list is empty"))
    return [known[n] for n in names]


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    os.chdir(ROOT)
    if sys.argv[1:] == ["only"]:
        suite = load(chosen(os.environ.get("TESTS", "")))
    else:
        suite = load(part(int(sys.argv[1]), int(sys.argv[2])))
    sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
