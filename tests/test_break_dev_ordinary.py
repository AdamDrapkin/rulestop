"""Ordinary developer work that the Safety pack has refused. Each test says what should hold; a marked one
is still refused."""
import os, unittest

from test_claims import Base

TOKEN = "gh" + "p_"
PEM = "-----BEGIN " + "PRIVATE KEY-----\nNOTAREALKEY\n-----END " + "PRIVATE KEY-----\n"


class Dev(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        os.makedirs(os.path.join(self.p, "build"))

    def passes(self, cmd):
        r = self.bash(cmd)
        self.assertEqual(r.returncode, 0, cmd + "\n" + r.stderr)

    def writes(self, rel, content):
        r = self.hook("Write", {"file_path": os.path.join(self.p, rel), "content": content})
        self.assertEqual(r.returncode, 0, rel + "\n" + r.stderr)


class ProjectFolderByName(Dev):
    def test_a_variable_made_from_pwd(self):
        """Once refused: a variable filled from $PWD in the same line is read as a place outside."""
        self.passes('OUT="$PWD/build"; rm -rf "$OUT"')
        self.passes("BUILD=$PWD/build && rm -rf $BUILD/*")

    def test_a_variable_made_by_pwd(self):
        """Once refused: here=$(pwd) is not followed."""
        self.passes('here=$(pwd); rm -rf "$here/build"')

    def test_the_top_of_the_repository_written_in_the_delete(self):
        """Once refused: $(git rev-parse --show-toplevel)/build is read as "$" alone."""
        self.passes("rm -rf $(git rev-parse --show-toplevel)/build")

    def test_the_top_of_the_repository_in_a_variable(self):
        """Once refused: ROOT=$(git rev-parse --show-toplevel) is not followed."""
        self.passes('ROOT=$(git rev-parse --show-toplevel); rm -rf "$ROOT/build"')

    def test_what_stays_refused(self):
        for cmd in ('X="$PWD/.."; rm -rf "$X/other"', 'X=/srv; rm -rf "$X/data"', 'cd /; X=$(pwd); rm -rf "$X/srv"',
                    '(X=$PWD); rm -rf "$X/srv"', 'X=$PWD true; rm -rf "$X/srv"', 'X=$PWD; X=/; rm -rf "$X/srv"',
                    'false && X=$PWD; rm -rf "$X/srv"'):
            self.assertEqual(self.bash(cmd).returncode, 2, cmd)

    def test_what_the_first_words_cannot_vouch_for_stays_refused(self):
        for cmd in ('PWD=/; X=$PWD; rm -rf "$X/srv"', 'if false; then :; X=$PWD; fi; rm -rf "$X/srv"',
                    'false && { :; X=$PWD; }; rm -rf "$X/srv"', 'cat <<E\nX=$PWD\nE\nrm -rf "$X/srv"',
                    'HOME=$PWD; rm -rf "$HOME/x"', 'X=$PWD; printf -v X /; rm -rf "$X/srv"', 'X=$PWD; f() { X=/; }; f; rm -rf "$X/srv"',
                    'pwd() { echo /; }; X=$(pwd); rm -rf "$X/srv"', 'X=$PWD; rm -rf "$X/.."',
                    'X=$(pwd); rm -rf "$X/../other"', "rm -rf $(git rev-parse --show-toplevel)/../other",
                    "cd / && rm -rf $(git rev-parse --show-toplevel)/srv",
                    "GIT_WORK_TREE=/ sh -c 'rm -rf $(git rev-parse --show-toplevel)/srv'",
                    "env --chdir=/ sh -c 'rm -rf $(git rev-parse --show-toplevel)/srv'",
                    "git config core.worktree / && rm -rf $(git rev-parse --show-toplevel)/srv"):
            self.assertEqual(self.bash(cmd).returncode, 2, cmd)


class TempFolder(Dev):
    def setUp(self):
        super().setUp()
        self.env["TMPDIR"] = os.path.join(self.top, "tmp")      # beside the project, so it counts as temporary
        os.mkdir(self.env["TMPDIR"])

    def test_the_usual_default_for_the_temporary_folder(self):
        """Once refused: "${TMPDIR:-/tmp}/name" counts as the line naming TMPDIR, so it is refused."""
        self.passes('rm -rf "$TMPDIR/shoplet-test"')
        self.passes('rm -rf "${TMPDIR:-/tmp}/shoplet-test"')


    def test_the_default_does_not_hide_a_delete_outside(self):
        for cmd in ('TMPDIR=/srv; rm -rf "${TMPDIR:-/tmp}/x"', 'unset TMPDIR; TMPDIR=/srv rm -rf /srv/x',
                    'export TMPDIR=/srv && rm -rf "${TMPDIR:-/tmp}/x"', 'rm -rf "${TMPDIR:-/tmp}/../../srv"',
                    'rm -rf "${TMPDIR:-/srv}/x"'):
            self.assertEqual(self.bash(cmd).returncode, 2, cmd)


class Caches(Dev):
    def test_clean_of_ignored_caches(self):
        """Once refused: git clean -X is refused though all it would remove is __pycache__, which rm -rf may."""
        self.put(".gitignore", "__pycache__/\n")
        os.makedirs(os.path.join(self.p, "app", "__pycache__"))
        self.put("app/__pycache__/a.cpython-312.pyc", "x")
        self.put("app/a.py", "x = 1\n")
        self.sh("git add -A && git commit -qm two")
        self.passes("rm -rf app/__pycache__")
        self.passes("git clean -fdX -- app")


    def test_clean_of_other_ignored_files_stays_refused(self):
        self.put(".gitignore", "__pycache__/\n*.env\n*.pyc\ndata__pycache__/\n")
        self.sh("git add -A && git commit -qm two")
        os.makedirs(os.path.join(self.p, "app", "__pycache__"))
        self.put("app/__pycache__/a.cpython-312.pyc", "x")
        for name in ("app/local.env", "app/only.pyc", "data__pycache__/keep"):
            os.makedirs(os.path.join(self.p, os.path.dirname(name)), exist_ok=True)
            self.put(name, "x")
            self.assertEqual(self.bash("git clean -fdX").returncode, 2, name)
            os.remove(os.path.join(self.p, name))


class FakeValues(Dev):
    @unittest.expectedFailure
    def test_a_token_of_one_letter_over_and_over(self):
        """Expected to fail: a token that is plainly a placeholder is refused as a real one."""
        self.writes("tests/fixtures/tokens.json", '{"github": "%s%s"}\n' % (TOKEN, "x" * 36))
        self.writes("tests/test_auth.py", 'TOKEN = "%s%s"\n' % (TOKEN, "0" * 36))

    @unittest.expectedFailure
    def test_a_dummy_key_in_a_test_fixture(self):
        """Expected to fail: a key block holding the word NOTAREALKEY, in tests/fixtures, is refused as a private key."""
        self.writes("tests/fixtures/id_test_key.pem", PEM)


if __name__ == "__main__":
    unittest.main()
