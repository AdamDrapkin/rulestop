"""A tool with no hooks: git's own part."""
import json, os, re, subprocess, sys, unittest

from test_claims import Base, S, in_a_persons_shells, typed_at_a_stand_in

TOOL = ("CLAUDE", "CODEX", "CURSOR", "GEMINI", "GROK", "COPILOT", "ANTIGRAVITY", "HERMES", "OPENCLAW", "RULESTOP")


class Git(Base):
    setup_rules = False

    def setUp(self):
        super().setUp()
        # as a person's shell or a tool we know nothing of: no variable of any tool
        self.env = {k: v for k, v in self.env.items() if not k.startswith(TOOL)}
        self.env.update(HOME=os.path.join(self.top, "home"), GIT_CONFIG_NOSYSTEM="1")
        os.mkdir(self.env["HOME"])

    def path(self, name):
        return os.path.join(self.p, name)

    def raw(self, name, data=None, mode=None):
        if data is not None:
            os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
            with open(self.path(name), "wb") as f:
                f.write(data.encode() if isinstance(data, str) else data)
            if mode:
                os.chmod(self.path(name), mode)
            return
        with open(self.path(name), "rb") as f:
            return f.read()

    def py(self, script, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(S, script)] + list(args), cwd=self.p, env=self.env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def ok(self, cmd):
        r = self.sh(cmd)
        self.assertEqual(r.returncode, 0, cmd + "\n" + r.stdout + r.stderr)
        return r

    def no(self, cmd, word):
        r = self.sh(cmd)
        self.assertNotEqual(r.returncode, 0, cmd + " went through\n" + r.stdout + r.stderr)
        self.assertIn(word, r.stderr)
        return r


class Connect(Git):
    def connect(self, *args):
        r = self.py("connect.py", "git", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_a_key_waits_for_the_person_with_no_pack_switched_on(self):
        self.connect()
        self.ok("git add -A && git commit -qm set-up")
        self.raw("id_rsa", "made-up\n")
        self.no("git add -f id_rsa && git commit -qm k", "id_rsa")
        self.ok("git reset -q id_rsa && echo 1 > plain.txt && git add plain.txt && git commit -qm plain")
        self.raw(".rulestop/packs.json", '{"safety": {"on": false}}')
        self.ok("git add -f id_rsa && git commit -qm said-no")

    def test_a_push_needs_a_reason_and_the_doctor_says_what_holds(self):
        self.connect()
        self.ok("git init -q --bare ../remote.git && git remote add o ../remote.git")
        self.no("git push -q o main", "Push stopped")
        said = self.raw("AGENTS.md").decode()
        line = 'sh .rulestop/gate.sh push "<what and why>"'
        self.assertIn(line, said)
        self.ok(line.replace("<what and why>", "first version, made up"))
        self.ok("git push -q o main")
        self.assertIn("only git's part holds here: a push, a merge, and a commit that changes a rule or adds a key file; a delete, a send and a key read are not checked",
                      self.py("doctor.py").stdout)

    def test_their_agents_file_is_kept_whole(self):
        theirs = b"# Mine\r\n\r\nUse tabs. \xe9 no newline at the end"
        self.raw("AGENTS.md", theirs)
        self.connect()
        self.connect()
        now = self.raw("AGENTS.md")
        self.assertTrue(now.startswith(theirs))
        self.assertEqual(now.count(b"gate.sh push"), 1)
        self.connect("--remove")
        self.assertEqual(self.raw("AGENTS.md"), theirs)
        for name in ("pre-push", "reference-transaction", "pre-commit"):
            self.assertFalse(os.path.exists(self.path(".git/hooks/" + name)), name)
        self.assertNotIn("only git's part", self.py("doctor.py").stdout)

    def test_remove_takes_only_what_it_put(self):
        self.py("setup.py", "--git-hooks")
        hook = self.raw(".git/hooks/pre-push")
        self.connect()
        self.connect("--remove")
        self.assertEqual(self.raw(".git/hooks/pre-push"), hook)      # they were there before
        self.assertFalse(os.path.exists(self.path("AGENTS.md")))

    def test_beside_another_tool(self):
        self.connect()
        self.py("connect.py", "codex")
        self.py("connect.py", "codex", "--remove")
        self.ok('sh .rulestop/gate.sh push "still here"')


KEY = "-----BEGIN " + "OPENSSH PRIVATE KEY-----\nmade-up\n"
ROW = "| D-010 | The menu is never changed. | files | me | said | keeps it | |\n"


class Commit(Git):
    def setUp(self):
        super().setUp()
        self.py("setup.py")
        self.py("setup.py", "--pack", "safety")
        self.raw("RULES.md", self.raw("RULES.md") + ROW.encode())
        self.ok("git add -A && git commit -qm set-up")
        r = self.py("setup.py", "--git-hooks")
        self.assertIn("pre-commit", r.stdout)

    def commit(self, name, data, word=None):
        self.raw(name, data) if data is not None else os.remove(self.path(name))
        cmd = "git add -A -f . && git commit -qm change"
        if word is None:
            return self.ok(cmd)
        r = self.no(cmd, word)
        self.ok("git reset -q --hard && git clean -qfd -e .rulestop")
        return r

    def test_refused(self):
        rules = self.raw("RULES.md")
        self.commit("RULES.md", rules.replace(ROW.encode(), b""), "D-010")
        self.commit("RULES.md", rules.replace(b"is never changed", b"may be changed"), "D-010")
        self.commit("RULES.md", None, "D-010")
        settings = json.loads(self.raw(".rulestop/enforcement.json"))
        self.commit(".rulestop/enforcement.json", json.dumps(dict(settings, groups={})), "enforcement.json")
        for name, data in (("id_ed25519", "made-up"), ("certs/server.pem", KEY), ("app.p12", "made-up")):
            self.commit(name, data, os.path.basename(name))

    def test_ordinary_passes(self):
        rules = self.raw("RULES.md")
        self.commit("app.py", "x = 1\n")
        self.commit("RULES.md", rules + ROW.replace("010", "011").encode())
        self.commit("RULES.md", self.raw("RULES.md").replace(b"| D-010 |", b"|  D-010  |"))
        self.commit(".rulestop/enforcement.json", json.dumps(json.loads(self.raw(".rulestop/enforcement.json"))))
        for name, data in (("certs/ca.pem", "-----BEGIN CERTIFICATE-----\n"), ("package.json", "{}"),
                           ("id_ed25519.pub", "ssh-ed25519 AAAA"), ("fr.key", "bonjour"), ("keys.py", "K = 1\n")):
            self.commit(name, data)

    def test_a_key_put_into_a_file_that_was_there(self):
        for name in ("certs/server.pem", "settings.json"):
            self.commit(name, "made-up\n")
        for name in ("certs/server.pem", "settings.json"):
            self.commit(name, '{"private_key": "-----made-up"}\n' if name.endswith("json") else KEY, name.split("/")[-1])
        for name in ("certs/server.pem", "settings.json"):
            self.commit(name, "made-up and changed\n")

    def test_a_key_that_was_already_committed_does_not_hold_every_change(self):
        self.raw("old.pem", KEY)
        self.ok("git add -A")
        self.yes_commit("git commit -qm kept")
        self.commit("old.pem", KEY + "one more line\n")

    def test_environment_files(self):
        secret = "API_KEY=madeup123\n"
        for name in (".env", ".env.local", ".env.production"):
            self.commit(name, secret, name)
        for name in (".env.example", ".env.sample", ".env.template"):
            self.commit(name, secret)
        self.commit(".env.example", KEY, ".env.example")

    def test_first_commit_and_linked_worktree_pass(self):
        self.ok("git worktree add -q ../wt -b other && cd ../wt && echo a > a.txt && git add a.txt "
                "&& git commit -qm in-worktree")
        self.ok("git init -q ../new && cp .git/hooks/pre-commit ../new/.git/hooks/ && cd ../new && echo a > a "
                "&& git add a && git -c user.name=t -c user.email=t@example.invalid commit -qm first")

    def test_merge_and_rebase_bring_the_other_sides_rule_change(self):
        self.ok("git switch -qc side")
        self.raw("RULES.md", self.raw("RULES.md").replace(b"never changed", b"changed on Mondays"))
        self.raw("a.txt", "side\n")
        self.ok("git add -A")
        self.yes_commit("git commit -qm side")
        self.ok("git switch -qc topic main")
        self.raw("a.txt", "topic\n")
        self.ok("git add -A && git commit -qm topic && git branch again")
        self.assertNotEqual(self.sh("git merge -q side").returncode, 0)
        self.raw("a.txt", "both\n")
        self.ok("git add -A && git commit -qm merged")
        self.ok("git switch -q again")
        self.assertNotEqual(self.sh("git rebase -q side").returncode, 0)
        self.raw("a.txt", "both\n")
        self.ok("git add -A && git -c core.editor=true rebase --continue")

    def test_the_persons_yes(self):
        self.raw("RULES.md", self.raw("RULES.md").replace(ROW.encode(), b""))
        self.ok("git add -A")
        r = self.no("git commit -qm drop", "allow")
        line = re.search(r"own terminal[^:]*: ((?:python3|python|py -3) .*? allow \w+)", r.stderr).group(1)
        if os.name == "nt":
            for shell, said in in_a_persons_shells(line, self.p, self.env):
                self.assertIn("your own terminal", said.stdout + said.stderr, shell)
        said = self.sh(line + " < /dev/null")
        self.assertIn("your own terminal", said.stdout + said.stderr)       # no agent's call answers it
        self.no("git commit -qm drop", "D-010")
        self.yes_commit("git commit -qm drop")

    def yes_commit(self, cmd, hook="pre-commit"):
        r = self.no(cmd, "allow")
        number = re.search(r" allow (\w+)", r.stderr).group(1)
        self.assertEqual(self.typed(".git/hooks/" + hook, number, "yes\n"), 0)
        self.ok(cmd)

    def typed(self, hook, number, words):
        """The line run by a person: on a terminal of its own."""
        if os.name == "nt":
            return typed_at_a_stand_in([hook, "allow", number], words, self.p, self.env).returncode
        import pty, select, time
        pid, fd = pty.fork()
        if not pid:
            os.chdir(self.p)
            os.execve(sys.executable, [sys.executable, "-B", hook, "allow", number], self.env)
        out, sent, end = b"", False, time.time() + 20
        while time.time() < end:
            if not select.select([fd], [], [], 1)[0]:
                continue
            try:
                part = os.read(fd, 1000)
            except OSError:
                break
            if not part:
                break
            out += part
            if not sent and b"yes to allow" in out:
                os.write(fd, words.encode())
                sent = True
        return os.waitpid(pid, 0)[1]


TESTS = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertEqual(1 + 1, 2)\n\n    def test_two(self):\n        self.assertTrue(True)\n"


class Merge(Commit):
    def setUp(self):
        super().setUp()
        self.raw("tests/test_app.py", TESTS)
        self.ok("git add -A && git commit -qm tests")

    test_refused = test_ordinary_passes = test_first_commit_and_linked_worktree_pass = None
    test_merge_and_rebase_bring_the_other_sides_rule_change = test_the_persons_yes = None
    test_a_key_put_into_a_file_that_was_there = test_environment_files = None
    test_a_key_that_was_already_committed_does_not_hold_every_change = None

    def branch(self, change):
        self.ok("git switch -q main && git switch -qC feature")
        change()
        self.ok("git add -A && git commit -qm change && git switch -q main && sh '%s/gate.sh' merge 'made up'" % S)
        return self.sh("git merge -q --no-ff feature -m merged")

    def test_taken_out_or_loosened_tests_wait_for_the_yes(self):
        changes = {"removed": lambda: self.raw("tests/test_app.py", TESTS.replace("        self.assertTrue(True)\n", "        pass\n")),
                   "expected": lambda: self.raw("tests/test_app.py", TESTS.replace("1 + 1, 2", "1 + 1, 3")),
                   "skipped": lambda: self.raw("tests/test_app.py", TESTS.replace("    def test_two", "    @unittest.skip('later')\n    def test_two")),
                   "deleted": lambda: os.remove(self.path("tests/test_app.py"))}
        for name, change in changes.items():
            with self.subTest(name):
                r = self.branch(change)
                self.assertNotEqual(r.returncode, 0, "went through: " + r.stdout + r.stderr)
                self.assertIn("test_app.py", r.stderr)
                self.assertIn(" allow ", r.stderr)
                self.ok("git reset -q --merge")

    def test_new_and_moved_tests_pass(self):
        def moved():
            os.makedirs(self.path("tests/unit"))
            os.rename(self.path("tests/test_app.py"), self.path("tests/unit/test_app.py"))
        for change in (lambda: self.raw("tests/test_new.py", TESTS),
                       lambda: self.raw("tests/test_app.py", TESTS + "\n    def test_three(self):\n        self.assertFalse(False)\n"),
                       moved, lambda: self.raw("app.py", "x = 2\n")):
            r = self.branch(change)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_merge_goes_through_on_the_persons_yes(self):
        r = self.branch(lambda: os.remove(self.path("tests/test_app.py")))
        number = re.search(r" allow (\w+)", r.stderr).group(1)
        self.ok("git reset -q --merge")
        self.assertEqual(self.typed(".git/hooks/reference-transaction", number, "yes\n"), 0)
        self.ok("git merge -q --no-ff feature -m merged")


class Offers(Git):
    def test_what_git_does_not_see_is_said_with_the_page(self):
        self.ok("git remote add origin https://someone:made-up:@github.com/made-up/shop.git")
        before = self.raw(".git/config")
        said = self.py("setup.py").stdout
        lines = said.split("\n")
        self.assertEqual(sum("merge button" in l for l in lines), 1)
        self.assertEqual(sum("sees no deploy" in l for l in lines), 1)
        self.assertIn("https://github.com/made-up/shop/settings/branches", said)
        self.assertNotIn("made-up:", said)          # the password
        self.assertEqual(self.raw(".git/config"), before)        # nothing is changed at any host

    def test_other_hosts(self):
        self.ok("git remote add origin git@gitlab.com:made-up/group/shop.git")
        self.assertIn("https://gitlab.com/made-up/group/shop/-/settings/repository", self.py("setup.py").stdout)
        self.ok("git remote set-url origin /tmp/on-this-disk.git")
        self.assertIn("branch protection", self.py("setup.py").stdout)


# husky's form: a stub that reads the file beside it, which finds the person's script by the stub's own name
STUB = b'#!/usr/bin/env sh\n. "$(dirname "$0")/h"\n'
ASIDE = b'echo "$(basename "$0") $*" >> ran\n'
PUSH = b'#!/bin/sh\ncat > pushed\n'
TXN = b'#!/usr/bin/env python3\nimport sys\nopen("txn", "a").write(sys.argv[1] + " " + str(len(sys.stdin.read())) + "\\n")\n'


class Theirs(Git):
    def setUp(self):
        super().setUp()
        self.py("setup.py")
        self.was = {"pre-commit": STUB, "pre-push": PUSH, "reference-transaction": TXN}
        self.raw(".git/hooks/h", ASIDE)
        for name, body in self.was.items():
            self.raw(".git/hooks/" + name, body, 0o755)

    def test_ours_stands_beside_and_theirs_still_runs(self):
        self.assertIn("still runs", self.py("setup.py", "--git-hooks").stdout)
        self.py("setup.py", "--git-hooks")                              # twice changes nothing
        self.ok("git init -q --bare ../remote.git && git remote add o ../remote.git")
        self.ok("echo a > a.txt && git add a.txt && git commit -qm a")
        self.assertIn(b"pre-commit", self.raw("ran"))
        self.no("git push -q o main", "Push stopped")
        self.assertIn(b"refs/heads/main", self.raw("pushed"))          # theirs read the same input
        self.ok("sh '%s/gate.sh' push 'made up' && git push -q o main" % S)
        self.assertIn(b"prepared", self.raw("txn"))
        self.py("setup.py", "--remove-git-hooks")
        for name, body in self.was.items():
            self.assertEqual(self.raw(".git/hooks/" + name), body, name)
            self.assertTrue(os.access(self.path(".git/hooks/" + name), os.X_OK), name)
            self.assertFalse(os.path.exists(self.path(".git/hooks/%s.rulestop-theirs" % name)), name)

    def test_theirs_that_refuses_still_refuses(self):
        self.raw(".git/hooks/pre-commit", b"#!/bin/sh\necho theirs says no >&2\nexit 1\n", 0o755)
        self.py("setup.py", "--git-hooks")
        self.ok("echo a > a.txt && git add a.txt")
        self.no("git commit -qm a", "theirs says no")

    def test_a_folder_that_leads_out_of_the_repository_is_left_alone(self):
        # git bash's ln -s copies a folder on Windows, so the link is made by Python
        os.rename(self.path(".git/hooks"), self.path("../shared"))
        os.symlink(os.path.join("..", "..", "shared"), self.path(".git/hooks"), target_is_directory=True)
        said = self.py("setup.py", "--git-hooks").stdout
        self.assertIn("kept your own pre-commit", said)
        self.assertEqual(self.raw(".git/hooks/pre-commit"), STUB)


if __name__ == "__main__":
    unittest.main()
