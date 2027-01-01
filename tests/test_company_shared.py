"""company.py shared by separate clones: claims, orders and reports on branches of a remote (a local bare one here)."""
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "company.py")


def git(where, *args):
    return subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.com",
                           "-c", "commit.gpgsign=false"] + list(args), check=True, capture_output=True,
                          text=True).stdout.strip()


class Base(unittest.TestCase):
    CLONES = 2

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.bare = os.path.join(tmp, "shared.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.bare], check=True)
        git(self.bare, "config", "core.logAllRefUpdates", "always")
        first = os.path.join(tmp, "first")
        subprocess.run(["git", "clone", "-q", self.bare, first], check=True, capture_output=True)
        os.mkdir(os.path.join(first, "company"))
        with open(os.path.join(first, "company", "company.json"), "w") as f:
            json.dump({"shared": "origin"}, f)
        git(first, "add", "company")
        git(first, "commit", "-q", "-m", "one")
        git(first, "push", "-q", "origin", "HEAD:main")
        self.main = git(self.bare, "rev-parse", "main")
        self.clones = [first]
        for n in range(1, self.CLONES):
            self.clones.append(os.path.join(tmp, "clone-%d" % n))
            subprocess.run(["git", "clone", "-q", self.bare, self.clones[-1]], check=True, capture_output=True)

    def start(self, n, *args):
        return subprocess.Popen([sys.executable, SCRIPT] + list(args), cwd=self.clones[n], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def end(self, p):
        out, err = p.communicate(timeout=150)
        return p.returncode, out + err

    def c(self, n, *args, ok=True):
        code, said = self.end(self.start(n, *args))
        self.assertEqual(code == 0, ok, "%s: %s" % (args, said))
        return said

    def state(self, n):
        """What no command may move: the clone's own branches and tags, HEAD, index and working files."""
        where = self.clones[n]
        with open(os.path.join(where, ".git", "index"), "rb") as f:
            index = f.read()
        return (git(where, "for-each-ref", "refs/heads", "refs/tags", "refs/stash"), git(where, "symbolic-ref", "HEAD"), index,
                git(where, "status", "--porcelain"))


class Race:
    def race(self, turns):
        for turn in range(turns):
            job = "job-%d" % turn
            all_ = [self.start(n, "claim", job, "--by", "h%d" % n) for n in range(self.CLONES)]
            got = [self.end(p) for p in all_]
            self.assertEqual(sorted(code for code, _ in got), [0] + [1] * (self.CLONES - 1), got)
            winner = "h%d" % [code for code, _ in got].index(0)
            self.assertIn("%s  %s " % (job, winner), self.c(0, "claims"))


class Two(Race, Base):
    def test_exactly_one_of_two_clones_wins(self):
        self.race(6)

    def test_an_order_done_and_report_cross_the_clones(self):
        before = [self.state(0), self.state(1)]
        self.c(0, "order", "helper-1", "sign", "Paint it. Done: looked at.")
        self.assertIn("Paint it.", self.c(1, "next", "helper-1"))
        self.c(1, "take", "helper-1", "sign")
        self.assertIn("helper-1", self.c(0, "claim", "sign", "--by", "other", ok=False))
        self.assertIn("No open order", self.c(0, "next", "helper-1"))
        self.c(1, "done", "helper-1", "sign", "--proof", "picture signs/new.jpg looked at")
        path = os.path.join(tempfile.mkdtemp(), "r.md")
        with open(path, "w") as f:
            f.write("All green\x1b[2J here\n")
        self.c(1, "report", "sign", path)
        self.assertIn("done", self.c(0, "claims"))
        said = self.c(0, "reports")
        self.assertIn("== sign, by helper-1", said)
        self.assertIn("All green[2J here", said)
        claim = json.loads(git(self.bare, "show", "company/claim/sign:claim.json"))
        self.assertEqual(claim["proof"], "picture signs/new.jpg looked at")
        self.assertIn("done: sign", git(self.bare, "show", "company/orders:orders/helper-1.md"))
        self.assertEqual([self.state(0), self.state(1)], before)
        self.assertFalse(os.path.exists(os.path.join(self.clones[1], "company", "claims")))
        self.assertEqual(git(self.bare, "rev-parse", "main"), self.main)

    def test_may_clear_is_seen_and_used_up(self):
        self.c(1, "member", "lead", "--answers-to", "senior", "--model", "m", "--may", "read")
        self.c(0, "iam", "senior")               # the word is given from the marked clone of the one above
        self.c(0, "may-clear", "lead", "--by", "senior")
        self.assertIn("may-clear-lead", git(self.bare, "ls-tree", "--name-only", "company/orders"))
        # the second clone has no upstream to be behind, and nothing uncommitted
        self.assertIn("READY TO CLEAR", self.c(1, "clear", "lead"))
        self.assertIn("Nobody told", self.c(0, "clear", "lead", ok=False))

    def test_no_report_without_a_claim(self):
        self.c(0, "report", "nothing", SCRIPT, ok=False)
        self.assertIn("No reports", self.c(1, "reports"))

    def test_a_name_that_is_no_branch_is_refused(self):
        self.assertIn("branch", self.c(0, "claim", "a..b", "--by", "h", ok=False))

    def test_an_unreachable_remote_takes_and_writes_nothing(self):
        self.c(0, "claim", "held", "--by", "a")
        self.c(1, "iam", "p")                    # so that may-clear gets as far as asking the remote
        git(self.clones[1], "remote", "set-url", "origin", self.bare + "-gone")
        for args in (["claim", "j", "--by", "b"], ["claims"], ["order", "h", "j", "text"], ["next", "h"],
                     ["take", "h", "j"], ["done", "h", "held", "--proof", "ran it, saw it"], ["reports"],
                     ["may-clear", "lead", "--by", "p"]):
            said = self.c(1, *args, ok=False)
            self.assertIn("could not be reached", said, args)
            self.assertIn("Try again", said)
        self.assertFalse(os.path.exists(os.path.join(self.clones[1], "company", "claims")))
        self.assertNotIn("j  ", self.c(0, "claims"))

    def test_a_remote_that_refuses_the_push_gives_no_claim(self):
        git(self.clones[1], "remote", "set-url", "--push", "origin", self.bare + "-gone")
        self.assertIn("nothing was taken", self.c(1, "claim", "j", "--by", "b", ok=False))
        self.assertIn("nothing was written", self.c(1, "order", "h", "j", "text", ok=False))
        self.assertIn("No claims", self.c(0, "claims"))

    def test_an_unknown_remote_is_not_a_local_claim(self):
        with open(os.path.join(self.clones[1], "company", "company.json"), "w") as f:
            json.dump({"shared": "--upload-pack=x"}, f)
        self.assertIn("no remote", self.c(1, "claim", "j", "--by", "b", ok=False))
        self.assertFalse(os.path.exists(os.path.join(self.clones[1], "company", "claims")))

    def test_share_sets_the_key(self):
        self.c(0, "share", "nowhere", ok=False)
        self.c(0, "share", "")
        self.c(0, "claim", "j", "--by", "a")
        self.assertTrue(os.path.exists(os.path.join(self.clones[0], "company", "claims", "j.json")))
        self.c(0, "share", "origin")
        self.c(0, "claim", "j", "--by", "a")
        self.assertTrue(git(self.bare, "rev-parse", "company/claim/j"))


class Ten(Race, Base):
    CLONES = 10

    def test_exactly_one_of_ten_clones_wins(self):
        self.race(4)

    def test_appends_at_once_lose_nothing_and_nothing_is_forced(self):
        git(self.bare, "config", "receive.denyNonFastForwards", "true")
        for turn in range(2):
            all_ = [self.start(n, "order", "helper-1", "job-%d-%d" % (turn, n), "Do it.") for n in range(10)]
            for p in all_:
                code, said = self.end(p)
                self.assertEqual(code, 0, said)
        text = git(self.bare, "show", "company/orders:orders/helper-1.md")
        self.assertEqual(sorted(line[3:] for line in text.splitlines() if line.startswith("## ")),
                         sorted("job-%d-%d" % (t, n) for t in range(2) for n in range(10)))
        # every move of the shared branch went forward from where it was
        seen = git(self.bare, "reflog", "show", "--format=%H", "company/orders").split()
        self.assertEqual(len(seen), 20)
        for new, old in zip(seen, seen[1:]):
            git(self.bare, "merge-base", "--is-ancestor", old, new)
        self.assertEqual(git(self.bare, "rev-parse", "main"), self.main)

    def test_no_force_in_the_source(self):
        with open(os.path.join(ROOT, "scripts", "company_shared.py"), encoding="utf-8") as f:
            source = f.read()
        for word in ("--force", '"-f"', '"+', "--mirror"):
            self.assertNotIn(word, source)


if __name__ == "__main__":
    unittest.main()
