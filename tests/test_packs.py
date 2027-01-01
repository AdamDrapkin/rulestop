"""Each pack keeps its tests in its own folder; this file brings them into the one test run."""
import glob, importlib.util, os, sys

from test_claims import ROOT


def pack_tests(loader, path):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))           # a pack's test may import the one beside it
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(os.path.dirname(path))
    return loader.loadTestsFromModule(module)


def load_tests(loader, tests, pattern):
    for path in sorted(glob.glob(os.path.join(ROOT, "packs", "*", "test_*.py"))):
        tests.addTests(pack_tests(loader, path))
    return tests


if __name__ == "__main__":
    import unittest
    unittest.main()
