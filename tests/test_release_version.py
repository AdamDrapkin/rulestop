"""The version: one step raises it in every file that carries it, and code changed since the last published version
under the same number is a red test."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import release  # noqa: E402


def number(text):
    return tuple(int(n) for n in text.split("."))


class Version(unittest.TestCase):
    def test_changed_code_has_a_new_number(self):
        with open(os.path.join(ROOT, "released.json")) as f:
            last = json.load(f)
        changed = release.changed(ROOT, last)
        self.assertTrue(not changed or number(release.version(ROOT)) > number(last["version"]),
                        "%d files changed since %s and the number did not (first: %s). Run: python3 "
                        "scripts/release.py <new number>" % (len(changed), last["version"], ", ".join(changed[:3])))

    def test_the_files_that_carry_the_number_agree(self):
        here = release.version(ROOT)
        for name, pattern in release.CARRIES:
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                self.assertEqual([m.group(2) for m in re.finditer(pattern, f.read(), re.M)], [here], name)

    def test_every_file_carries_the_same_number_after_the_step(self):
        box = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, box, True)
        for name, _ in release.CARRIES:
            os.makedirs(os.path.dirname(os.path.join(box, name)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, name), os.path.join(box, name))
        release.raise_to(box, "7.8.9")
        for name, pattern in release.CARRIES:
            with open(os.path.join(box, name), encoding="utf-8") as f:
                self.assertEqual([m.group(2) for m in re.finditer(pattern, f.read(), re.M)], ["7.8.9"], name)
        with self.assertRaises(SystemExit):
            release.raise_to(box, "7.8.9")

    def test_no_file_that_carries_a_version_is_left_out(self):
        listed = {name for name, _ in release.CARRIES}
        found = subprocess.run(["git", "ls-files", "*.json", "*.yaml"], cwd=ROOT, capture_output=True, text=True)
        for name in found.stdout.split():
            if name.startswith(("tests/", "office/", "examples/")) or name == "released.json":
                continue
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                if re.search(r'^\s*"?version"?\s*:\s*"?\d+\.\d+\.\d+', f.read(), re.M):
                    self.assertIn(name, listed)

    def test_a_changed_file_is_seen(self):
        box = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, box, True)
        os.makedirs(os.path.join(box, "scripts"))
        path = os.path.join(box, "scripts", "a.py")
        with open(path, "w") as f:
            f.write("a = 1\n")
        last = {"files": release.hashes(box)}
        self.assertEqual(release.changed(box, last), [])
        with open(path, "w") as f:
            f.write("a = 2\n")
        self.assertEqual(release.changed(box, last), ["scripts/a.py"])


if __name__ == "__main__":
    unittest.main()
