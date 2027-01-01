"""Three made-up teams, start to end, with only the commands, as docs/company-team.md tells a stranger to."""
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "company.py")


def git(where, *args):
    return subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.com",
                           "-c", "commit.gpgsign=false"] + list(args), check=True, capture_output=True,
                          text=True).stdout.strip()


@unittest.skipUnless(os.name == "posix", "needs a terminal made by the test")
class Team(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def c(self, where, *args, ok=True):
        r = subprocess.run([sys.executable, SCRIPT] + list(args), cwd=where, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=150)
        self.assertEqual(r.returncode == 0, ok, "%s: %s%s" % (args, r.stdout, r.stderr))
        return r.stdout

    def member(self, where, who, boss):
        """A person answers `member`'s questions and confirms the model and the permission."""
        import pty
        top, bottom = pty.openpty()
        x = subprocess.Popen([sys.executable, SCRIPT, "member"], cwd=where, stdin=bottom, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        os.write(top, "".join(a + "\n" for a in (who, boss, "stand-in", "read files", "", "sam", "sam")).encode())
        out, err = x.communicate(timeout=150)
        os.close(top)
        os.close(bottom)
        self.assertEqual(x.returncode, 0, out + err)
        self.assertIn("You are " + who, out)

    def commit(self, where, message, push=False):
        git(where, "add", "company")
        git(where, "commit", "-q", "-m", message)
        if push:
            git(where, "push", "-q", "origin", "HEAD:main")

    def job(self, where, boss_at, who, job):
        self.c(boss_at, "order", who, job, "Do %s. Done: looked at." % job)
        self.assertIn("Do " + job, self.c(where, "next", who))
        self.c(where, "take", who, job)

    def finish(self, where, who, job):
        self.c(where, "done", who, job, "--proof", "stand-in ran the check of %s, saw it pass" % job)
        # the report file lies outside the project, so that it does not stand in the way of clear
        path = os.path.join(self.tmp, job + ".md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("%s by %s: done, nothing open.\n" % (job, who))
        self.c(where, "report", job, path)

    def clear(self, above_at, where, who, boss):
        self.c(where, "clear", who, ok=False)                      # nobody told it yet
        self.c(above_at, "may-clear", who, "--by", boss)
        self.assertIn("told to clear", self.c(above_at, "check", ok=False))
        self.assertTrue(self.c(where, "clear", who).rstrip().endswith("READY TO CLEAR"))

    def test_one_lead_two_helpers_on_one_computer(self):
        p = os.path.join(self.tmp, "project")
        os.mkdir(p)
        git(p, "init", "-q", "-b", "main")
        self.c(p, "init", "--yes")
        self.commit(p, "company")
        for who, boss in (("lead", "person"), ("helper-1", "lead"), ("helper-2", "lead")):
            self.member(p, who, boss)
        self.c(p, "iam", "lead")
        for who, job in (("helper-1", "sign"), ("helper-2", "door")):
            self.job(p, p, who, job)
        for who, job in (("helper-1", "sign"), ("helper-2", "door")):
            self.finish(p, who, job)
        self.assertIn("sign by helper-1", self.c(p, "reports"))
        self.assertIn("Nothing is missing", self.c(p, "check"))
        for who in ("helper-1", "helper-2"):
            self.clear(p, p, who, "lead")
        self.assertIn("Nothing is missing", self.c(p, "check"))

    # --- separate clones

    def shared_project(self):
        self.bare = os.path.join(self.tmp, "shared.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.bare], check=True)
        first = self.clone("person")
        self.c(first, "init", "--yes")
        self.c(first, "share", "origin")          # before the first member: what was recorded earlier is not moved
        self.commit(first, "company", push=True)
        return first

    def clone(self, who):
        where = os.path.join(self.tmp, who)
        subprocess.run(["git", "clone", "-q", self.bare, where], check=True, capture_output=True)
        return where

    def senior_and_helpers(self, at, senior, helpers):
        self.member(at["person"], senior, "lead")
        at[senior] = self.clone(senior)
        self.c(at[senior], "iam", senior)
        for h in helpers:
            self.member(at["person"], h, senior)
            at[h] = self.clone(h)

    def start_part(self, at, senior, helpers):
        part = "part-" + senior
        self.job(at[senior], at["lead"], senior, part)              # the goal comes down
        for h in helpers:
            self.job(at[h], at[senior], h, "job-" + h)

    def end_part(self, at, senior, helpers):
        for h in helpers:
            self.finish(at[h], h, "job-" + h)
        said = self.c(at[senior], "reports")
        for h in helpers:
            self.assertIn("job-%s by %s" % (h, h), said)
            self.clear(at[senior], at[h], h, senior)
        self.finish(at[senior], senior, "part-" + senior)
        self.clear(at["lead"], at[senior], senior, "lead")

    def company(self):
        at = {"person": self.shared_project()}
        self.member(at["person"], "lead", "person")
        at["lead"] = self.clone("lead")
        self.c(at["lead"], "iam", "lead")
        teams = {"senior-%d" % s: ["h-%d" % n for n in range(4 * s - 3, 4 * s + 1)] for s in (1, 2)}
        for senior, helpers in teams.items():
            self.senior_and_helpers(at, senior, helpers)
            self.start_part(at, senior, helpers)
        return at, teams

    def test_one_lead_two_seniors_eight_helpers_on_separate_clones(self):
        at, teams = self.company()
        for senior, helpers in teams.items():
            self.end_part(at, senior, helpers)
        self.assertIn("part-senior-2 by senior-2", self.c(at["lead"], "reports"))
        self.assertIn("Nothing is missing, in 11 members", self.c(at["lead"], "check"))

    def test_a_team_grows_in_the_middle_of_work(self):
        at, teams = self.company()
        new = ["h-%d" % n for n in range(9, 13)]
        self.senior_and_helpers(at, "senior-3", new)
        self.assertIn("nothing is claimed", self.c(at["lead"], "check", ok=False))    # until the new ones take work
        self.start_part(at, "senior-3", new)
        self.assertIn("Nothing is missing, in 16 members", self.c(at["lead"], "check"))
        teams["senior-3"] = new
        for senior, helpers in teams.items():
            self.end_part(at, senior, helpers)
        self.assertIn("Nothing is missing, in 16 members", self.c(at["lead"], "check"))


if __name__ == "__main__":
    unittest.main()
