"""company.py: one taker for each job, orders in one file for each helper, and a window cleared only when told."""
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "company.py")


def git(where, *args):
    subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false"] + list(args), check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "project")
        os.mkdir(self.p)

    def run_in(self, where, *args):
        return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=where, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)

    def c(self, *args, ok=True):
        r = self.run_in(self.p, *args)
        self.assertEqual(r.returncode == 0, ok, "%s: %s%s" % (args, r.stdout, r.stderr))
        return r.stdout

    def read(self, *parts):
        with open(os.path.join(self.p, "company", *parts), encoding="utf-8") as f:
            return f.read()

    def senior_of(self, lead):
        """Mark this worktree as the senior's, and record that the lead answers to it."""
        os.makedirs(os.path.join(self.p, "company", "members"), exist_ok=True)
        with open(os.path.join(self.p, "company", "members", lead + ".json"), "w") as f:
            json.dump({"answers_to": "senior"}, f)
        self.c("iam", "senior")

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.p) for d, _, fs in os.walk(self.p) for f in fs)


class Init(Base):
    def test_yes_takes_the_defaults_and_writes_over_nothing(self):
        self.c("init", "--yes")
        self.assertIn("READY TO CLEAR", self.read("LEAD-WINDOW.md"))
        self.assertTrue(json.loads(self.read("company.json"))["pushed_first"])
        with open(os.path.join(self.p, "company", "LEAD-WINDOW.md"), "w") as f:
            f.write("mine\n")
        self.assertIn("kept", self.c("init", "--yes"))
        self.assertEqual(self.read("LEAD-WINDOW.md"), "mine\n")

    def test_nobody_to_ask_writes_nothing(self):
        self.assertIn("--yes", self.c("init", ok=False))
        self.assertEqual(self.files(), [])

    def test_help_and_unknown_words_change_nothing(self):
        for args in (["--help"], ["init", "--help"], ["claim", "-h"]):
            self.assertIn("company.py", self.c(*args))
        for args in (["init", "--yse"], ["claim", "a", "--bye", "x"], ["banana"]):
            self.c(*args, ok=False)
        self.assertEqual(self.files(), [])


class Claims(Base):
    def test_of_many_at_once_exactly_one_wins(self):
        for turn in range(5):
            job = "job-%d" % turn
            all_ = [subprocess.Popen([sys.executable, SCRIPT, "claim", job, "--by", "h%d" % n], cwd=self.p,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE) for n in range(12)]
            codes = []
            for x in all_:
                x.communicate(timeout=60)
                codes.append(x.returncode)
            self.assertEqual(sorted(codes), [0] + [1] * 11)

    def test_capitals_are_the_same_job_and_a_path_is_no_name(self):
        self.c("claim", "Fix-Door", "--by", "a")
        self.assertIn("a", self.c("claim", "fix-door", "--by", "b", ok=False))
        self.c("claim", "../out", "--by", "a", ok=False)

    def test_two_worktrees_of_one_clone_share_the_claims(self):
        git(self.p, "init", "-q")
        git(self.p, "commit", "-q", "--allow-empty", "-m", "one")
        other = self.p + "-other"
        git(self.p, "worktree", "add", "-q", other)
        self.c("claim", "j", "--by", "a")
        self.assertEqual(self.run_in(other, "claim", "j", "--by", "b").returncode, 1)

    def test_an_old_claim_is_shown_and_stays(self):
        self.c("claim", "j", "--by", "a")
        path = os.path.join(self.p, "company", "claims", "j.json")
        with open(path) as f:
            d = json.load(f)
        d["at"] -= 90 * 3600
        with open(path, "w") as f:
            json.dump(d, f)
        self.assertIn("OLD", self.c("claims"))
        self.c("claim", "j", "--by", "b", ok=False)

    def test_no_terminal_frees_nothing(self):
        self.c("claim", "j", "--by", "a")
        self.assertIn("person", self.c("free", "j", ok=False))
        self.c("claim", "j", "--by", "b", ok=False)

    @unittest.skipUnless(os.name == "posix", "needs a terminal made by the test")
    def test_a_person_at_a_terminal_frees_it(self):
        import pty
        self.c("claim", "j", "--by", "a")
        for answer, code in ((b"\n", 1), (b"yes\n", 0)):
            top, bottom = pty.openpty()
            x = subprocess.Popen([sys.executable, SCRIPT, "free", "j"], cwd=self.p, stdin=bottom,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            os.write(top, answer)
            x.communicate(timeout=60)
            os.close(top)
            os.close(bottom)
            self.assertEqual(x.returncode, code)
        self.c("claim", "j", "--by", "b")


class Orders(Base):
    def test_a_helper_reads_its_own_file_takes_and_proves(self):
        self.c("init", "--yes")
        self.c("order", "helper-1", "door", "Fix the door.\ndone: door | this line is only words")
        self.c("order", "helper-2", "roof", "Fix the roof.")
        out = self.c("next", "helper-1")
        self.assertIn("Fix the door.", out)
        self.assertNotIn("roof", out)
        self.c("done", "helper-1", "door", "--proof", "tests pass", ok=False)     # not taken yet
        self.c("take", "helper-1", "door")
        self.assertIn("No open order", self.c("next", "helper-1"))
        self.c("done", "helper-1", "door", "--proof", " done ", ok=False)         # a word is not a proof
        self.c("done", "helper-2", "door", "--proof", "12 tests pass", ok=False)  # not yours
        self.c("done", "helper-1", "door", "--proof", "12 tests pass,\ncommit abc1234")
        self.assertRegex(self.read("orders", "helper-1.md"), r"(?m)^done: door \| .* \| 12 tests pass, commit abc1234$")
        self.c("take", "helper-1", "door", ok=False)

    def test_one_job_in_two_files_is_taken_once(self):
        self.c("order", "a", "j", "x")
        self.c("order", "b", "j", "x")
        self.c("take", "a", "j")
        self.c("take", "b", "j", ok=False)
        self.assertIn("No open order", self.c("next", "b"))

    def test_an_order_is_given_once_in_a_file(self):
        self.c("order", "a", "j", "x")
        self.c("order", "a", "j", "y", ok=False)
        self.c("take", "a", "nothing", ok=False)


class Window(Base):
    def test_only_when_told_and_only_once(self):
        self.c("init", "--yes")
        git(self.p, "init", "-q")
        self.assertNotIn("READY TO CLEAR", self.c("clear", "lead", ok=False))
        self.c("may-clear", "lead", "--by", "lead", ok=False)
        self.senior_of("lead")
        self.c("may-clear", "lead", "--by", "senior")
        self.assertIn("commit", self.c("clear", "lead", ok=False))                # files not committed
        git(self.p, "add", "-A")
        git(self.p, "commit", "-q", "-m", "one")
        self.assertIn("push", self.c("clear", "lead", ok=False))                  # pushed nowhere
        far = tempfile.mkdtemp()
        git(far, "init", "-q", "--bare")
        git(self.p, "remote", "add", "origin", far)
        git(self.p, "push", "-q", "-u", "origin", "HEAD")
        self.assertEqual(self.c("clear", "lead").splitlines()[-1], "READY TO CLEAR")
        self.c("clear", "lead", ok=False)

    def test_a_program_the_folder_names_is_not_run(self):
        self.c("init", "--yes")
        git(self.p, "init", "-q")
        mark = self.p + "-ran"
        git(self.p, "config", "filter.x.clean", "touch '%s'; cat" % mark)
        with open(os.path.join(self.p, ".gitattributes"), "w") as f:
            f.write("* filter=x\n")
        self.senior_of("lead")
        self.c("may-clear", "lead", "--by", "senior")
        self.assertIn("filter", self.c("clear", "lead", ok=False))
        self.assertFalse(os.path.exists(mark))


if __name__ == "__main__":
    unittest.main()
