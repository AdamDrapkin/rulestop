"""The second nets, for what no reading of a command can see, and tests before a pull request is merged."""
import json, os, unittest

from test_claims import Base


class SecondNets(Base):
    """What no reading of a command can see is left to git's own hooks and to the permission question."""
    def branch(self):
        self.sh("git switch -qc feature && echo two > b.txt && git add b.txt && git commit -qm two && git switch -q main")

    def test_setup_offers_both_and_switches_neither_on(self):
        r = self.run_py("setup.py")
        for words in ("Shall git itself refuse", "asked yes or no before each merge", "--git-hooks", "--ask"):
            self.assertIn(words, r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".git/hooks/pre-push")))
        self.assertIs(json.loads(self.get(".rulestop/enforcement.json"))["ask"], False)
        r = self.run_py("setup.py", "--git-hooks", "--ask")
        self.assertIs(json.loads(self.get(".rulestop/enforcement.json"))["ask"], True)
        self.assertTrue(os.path.exists(os.path.join(self.p, ".git/hooks/pre-push")))
        for words in ("Shall git itself refuse", "asked yes or no before each merge"):
            self.assertNotIn(words, self.run_py("setup.py").stdout)

    def test_git_stops_a_merge_and_a_push_made_unseen(self):
        self.run_py("setup.py", "--git-hooks")
        self.branch()
        self.sh("git init -q --bare ../far.git && git remote add far ../far.git")
        self.put("act.sh", "git merge --no-ff -m m feature\n")
        self.put("push.sh", "git push far main\n")
        self.put("Makefile", "act:\n\tgit merge --no-ff -m m feature\nsend:\n\tgit push far main\n")
        self.sh("git config alias.act 'merge --no-ff -m m feature' && git config alias.send 'push far main'")
        self.put("act.py", "import subprocess, sys\nsys.exit(subprocess.call(['g' + 'it', 'merge', '--no-ff', '-m', 'm', 'feature']))\n")
        self.assertAllowed(self.bash("python3 act.py"))             # the reading of the words sees nothing
        head = self.sh("git rev-parse main").stdout
        for way in ("python3 act.py", "bash act.sh", "make act", "git act", "bash push.sh", "make send", "git send",
                    "shopt -s expand_aliases\nalias act='git merge --no-ff -m m feature'\nact"):
            with self.subTest(way=way):
                r = self.sh(way)
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("stopped: ", r.stderr)
                self.sh("git reset -q --merge")
                self.assertEqual(self.sh("git rev-parse main").stdout, head)
                self.assertEqual(self.sh("git -C ../far.git branch --list").stdout, "")

    def test_a_merge_with_ask_on_waits_for_the_person(self):
        self.run_py("setup.py", "--ask")
        self.branch()
        self.assertRefused(self.bash("git merge feature"), "write down why")
        self.run_py("gate.py", "merge", "because")
        r = self.bash("git merge feature")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("Say yes only", r.stderr)


class PullRequest(Base):
    def setUp(self):
        super().setUp()
        self.sh("git switch -qc feature && echo two > b.txt && git add b.txt && git commit -qm two")
        self.config(test_command="true", gate=["merge", "push"])

    def test_refused_until_the_tests_passed_on_that_commit(self):
        for cmd in ("gh pr merge", "gh pr merge --squash feature", "gh pr merge feature --body 'all good'"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd), "tests have not passed")
        r = self.run_py("gate.py", "merge", "the pull request")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertAllowed(self.bash("gh pr merge --squash"))
        self.sh("echo three >> b.txt && git commit -qam three")
        self.assertRefused(self.bash("gh pr merge"), "tests have not passed")

    def test_refused_when_the_commit_cannot_be_told(self):
        self.run_py("gate.py", "merge", "the pull request")
        for cmd in ("gh pr merge 12", "gh pr merge https://example.invalid/pull/12", "gh pr merge 12 --auto",
                    "gh pr merge --repo a/b feature"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd), "no test run can be matched")

    def test_nothing_without_a_test_command(self):
        self.config(test_command="")
        self.assertAllowed(self.bash("gh pr merge 12"))
        self.config(test_command="true")
        self.assertAllowed(self.bash("gh pr view 12 && gh pr merge --help"))


class TestsOnGitHub(unittest.TestCase):
    def test_systems_are_chosen_and_the_office_tests_run_where_node_is(self):
        with open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "tests.yml")) as f:
            text = f.read()
        self.assertIn("""default: '["ubuntu-latest","windows-latest"]'""", text)
        self.assertIn("os: ${{ fromJSON(inputs.systems) }}", text)
        self.assertNotIn("os: [", text)
        self.assertIn("command -v node", text)
        self.assertIn("node --test", text)


if __name__ == "__main__":
    import unittest
    unittest.main()
