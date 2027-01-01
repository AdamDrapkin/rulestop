"""The lock says what is not committed. Asking must run no program that the folder's own git settings name."""
import os, subprocess, sys, tempfile, unittest

from test_claims import S

sys.path.insert(0, S)
import lock  # noqa: E402


class Uncommitted(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.p = os.path.join(self.top, "project")
        os.mkdir(self.p)
        self.ran = os.path.join(self.top, "ran")
        self.git("init", "-q")
        self.write("a.txt", "one\n")
        self.git("add", "a.txt")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one")

    def git(self, *args):
        subprocess.run(["git", "-C", self.p] + list(args), check=True, capture_output=True,
                       env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull))

    def write(self, name, text):
        with open(os.path.join(self.p, name), "w") as f:
            f.write(text)

    def program(self, rest="cat\n"):
        path = os.path.join(self.top, "named.sh")
        with open(path, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n%s" % (self.ran, rest))
        os.chmod(path, 0o755)
        return path

    @unittest.skipIf(os.name == "nt", "the named program is a shell script")
    def test_a_filter_is_not_run(self):
        self.git("config", "filter.x.clean", self.program())
        self.write(".gitattributes", "*.txt filter=x\n")
        self.write("a.txt", "two\n")
        said = lock.uncommitted(self.p)
        self.assertFalse(os.path.exists(self.ran))
        self.assertIn("not known", said)

    @unittest.skipIf(os.name == "nt", "the named program is a shell script")
    def test_a_file_watcher_is_not_run(self):
        self.git("config", "core.fsmonitor", self.program("exit 1\n"))
        self.write("a.txt", "two\n")
        said = lock.uncommitted(self.p)
        self.assertFalse(os.path.exists(self.ran))
        self.assertIn("a.txt", said)

    def test_an_ordinary_project_is_listed_as_before(self):
        self.assertEqual(lock.uncommitted(self.p), "")
        self.write("a.txt", "two\n")
        self.write("new.txt", "n\n")
        self.assertIn("a.txt", lock.uncommitted(self.p))
        self.assertIn("new.txt", lock.uncommitted(self.p))


if __name__ == "__main__":
    unittest.main()
