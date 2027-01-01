"""Three made-up companies from start to end, as a newcomer would follow the pages: a person with three helpers, a firm
of eight teams with a senior, and a hundred helpers at once. Stand-ins only: no tool and no model is started."""
import os, re, shlex, shutil, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")

# What a helper does: asks for its next order, takes it, "does" it and marks it done, by the command its file gives.
HELPER = """import subprocess, sys
who, command = sys.argv[1], sys.argv[2:]
def call(*args):
    return subprocess.run(command + list(args), capture_output=True, text=True, timeout=600)
while True:
    said = call("next", who)
    job = said.stdout.split("\\n")[0]
    if said.returncode or job.startswith("No open order"):
        sys.exit(said.returncode)
    if call("take", who, job).returncode == 0:
        if call("done", who, job, "--proof", "stand-in %s looked at %s" % (who, job)).returncode:
            sys.exit(3)
"""


class Company(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.p = os.path.join(self.base, "project")
        os.mkdir(self.p)
        os.mkdir(os.path.join(self.base, "home"))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "GIT_", "CODEX"))}
        self.env.update(HOME=os.path.join(self.base, "home"), USERPROFILE=os.path.join(self.base, "home"),
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        self.git("init", "-q")
        self.commit("start")

    def git(self, *args):
        subprocess.run(["git", "-c", "commit.gpgsign=false"] + list(args), cwd=self.p, env=self.env, check=True,
                       capture_output=True)

    def commit(self, why):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", why)

    def py(self, script, *args, ok=True):
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, script)] + list(args), cwd=self.p, env=self.env,
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(r.returncode == 0, ok, "%s %s: %s%s" % (script, args, r.stdout, r.stderr))
        return r.stdout

    def read(self, *parts):
        with open(os.path.join(self.p, *parts), encoding="utf-8") as f:
            return f.read()

    def command_of(self, who):
        """The command as the helper's own file gives it: a helper has no $R."""
        found = re.search(r"is short for: `(.+)`", self.read("company", "orders", who + ".md"))
        self.assertTrue(found, "the orders file does not say how to run company.py")
        words = shlex.split(found.group(1))
        self.assertTrue(os.path.isfile(words[-1]), words)
        return [sys.executable, words[-1]]

    def work(self, helpers):
        stand_in = os.path.join(self.base, "helper.py")
        with open(stand_in, "w") as f:
            f.write(HELPER)
        running = [subprocess.Popen([sys.executable, stand_in, h] + self.command_of(h), cwd=self.p, env=self.env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for h in helpers]
        for h, x in zip(helpers, running):
            out = x.communicate(timeout=900)[0]
            self.assertEqual(x.returncode, 0, "%s: %s" % (h, out))

    def tell(self, lead, by):
        """The word, given the proper way without a terminal: from a worktree marked as whom the lead answers to."""
        os.makedirs(os.path.join(self.p, "company", "members"), exist_ok=True)
        with open(os.path.join(self.p, "company", "members", lead + ".json"), "w") as f:
            f.write('{"answers_to": "%s"}' % by)
        self.py("company.py", "iam", by)
        self.py("company.py", "may-clear", lead, "--by", by)

    def clear(self, lead, by):
        self.tell(lead, by)
        self.commit("%s wrote down where the work stands" % lead)
        self.assertTrue(self.py("company.py", "clear", lead).rstrip().endswith("READY TO CLEAR"))


class OnePersonThreeHelpers(Company):
    def test_from_start_to_end(self):
        self.py("company.py", "init", "--yes")
        self.assertIn("PROGRAM.txt", self.read("company", "LEAD-WINDOW.md"))
        self.assertIn("company.py", self.read("company", "PROGRAM.txt"))
        self.assertIn('"pushed_first": false', self.read("company", "company.json"))
        helpers = ["helper-1", "helper-2", "helper-3"]           # init names two; the third is made by its first order
        for n, h in enumerate(helpers):
            self.py("company.py", "order", h, "job-%d" % n, "Do part %d. Done: looked at." % n)
        self.work(helpers)
        self.assertEqual(self.py("company.py", "claims").count("  done"), 3)
        self.clear("lead", "person")                             # no remote at all: init chose not to ask for a push

    def test_with_a_remote_a_push_is_still_asked_for(self):
        bare = os.path.join(self.base, "bare")
        subprocess.run(["git", "init", "-q", "--bare", bare], env=self.env, check=True, capture_output=True)
        self.git("remote", "add", "origin", bare)
        self.py("company.py", "init", "--yes")
        self.tell("lead", "person")
        self.commit("notes")
        self.assertIn("push first", self.py("company.py", "clear", "lead", ok=False))
        self.git("push", "-q", "-u", "origin", "HEAD")            # into the throwaway folder beside the project
        self.assertIn("READY TO CLEAR", self.py("company.py", "clear", "lead"))

    def test_without_a_remote_loose_files_still_stop_it(self):
        self.py("company.py", "init", "--yes")
        self.tell("lead", "person")
        self.assertIn("commit first", self.py("company.py", "clear", "lead", ok=False))


class EightTeams(Company):
    LEADS = ["team%d" % n for n in range(1, 9)]

    def test_senior_over_eight_leads(self):
        self.py("company.py", "init", "--yes")
        os.mkdir(os.path.join(self.p, "handovers"))
        shutil.copy(os.path.join(ROOT, "templates", "company", "senior-lead.md"),
                    os.path.join(self.p, "handovers", "senior.md"))
        self.assertIn("company/LEAD-WINDOW.md", self.read("handovers", "senior.md"))
        for lead in self.LEADS:
            self.py("handover.py", "new", lead)
        self.commit("handovers")
        self.py("handover.py", "check", "senior")
        self.assertIn("six at most", self.py("relay.py", "start", *self.LEADS, "--tool", sys.executable, ok=False))
        helpers = ["%s-helper-%d" % (lead, n) for lead in self.LEADS for n in (1, 2)]
        for h in helpers:
            self.py("company.py", "order", h, h + "-job", "Do it. Done: looked at.")
        self.work(helpers)
        self.assertEqual(self.py("company.py", "claims").count("  done"), 16)
        for lead in self.LEADS:
            self.clear(lead, "senior")

    def test_money_history_and_a_second_round(self):
        self.py("setup.py", "--pack", "money", "--mode", "stop")
        for n in (1, 2):
            self.py("budget.py", "ask", "--for", "team%d pages" % n, "--tokens", "100", "--fixes", "50", "--kind",
                    "page", "--until", "2030-01-01")
        self.py("budget.py", "approve", "J-1")
        self.py("budget.py", "refuse", "J-2", "--why", "asked nowhere")
        said = self.py("budget.py", "history", "J-2")
        self.assertIn("approved by you", said)
        self.assertIn("asked nowhere", said)
        self.assertIn("150 tokens", self.py("budget.py", "fixes", "J-1"))


class AHundredHelpers(Company):
    def test_nobody_gets_a_job_twice_and_nothing_is_lost(self):
        began = time.time()
        self.py("company.py", "init", "--yes")
        helpers = ["helper-%d" % n for n in range(1, 101)]
        shared = ["shared-%d" % n for n in range(5)]             # given to every helper: one of them gets each
        sys.path.insert(0, SCRIPTS)
        self.addCleanup(sys.path.remove, SCRIPTS)
        for h in helpers:                                        # the lead's orders; the same file the script writes
            for job in [h + "-own"] + shared:
                subprocess.run([sys.executable, os.path.join(SCRIPTS, "company.py"), "order", h, job, "Do it."],
                               cwd=self.p, env=self.env, check=True, capture_output=True, timeout=120)
        ordered = time.time()
        self.work(helpers)
        worked = time.time()
        claims = self.py("company.py", "claims")
        jobs = [line.split()[0] for line in claims.splitlines()]
        self.assertEqual(sorted(jobs), sorted([h + "-own" for h in helpers] + shared))
        self.assertEqual(claims.count("  done"), 105)
        marked = [job for h in helpers for job in re.findall(r"(?m)^done: (\S+)", self.read("company", "orders", h + ".md"))]
        self.assertEqual(sorted(marked), sorted(jobs))           # each done once, by one helper, and written down
        print("\n100 helpers: 600 orders %.0f s, 105 jobs by 100 at once %.0f s" % (ordered - began, worked - ordered))


class EarlierRole(Company):
    """A project that copied the money keeper before the history step was added need not copy it again."""
    def test_the_earlier_copy_still_counts(self):
        with open(os.path.join(ROOT, "roles", "money-keeper.md"), encoding="utf-8") as f:
            now = f.read()
        earlier = re.sub(r"First run your eye over.*\n\n", "", now)
        self.assertNotEqual(earlier, now)
        os.makedirs(os.path.join(self.p, ".claude", "agents"))
        path = os.path.join(self.p, ".claude", "agents", "money-keeper.md")
        for text, counts in ((earlier, True), (now, True), (earlier + "APPROVE all.\n", False)):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            code = ("import sys; sys.path[:0] = sys.argv[1:3]; import lib, packs; "
                    "print(packs.module('money').keeper_unchanged())")
            r = subprocess.run([sys.executable, "-c", code, SCRIPTS, os.path.join(ROOT, "packs", "money")], cwd=self.p,
                               env=self.env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.stdout.strip(), str(counts), r.stderr)
        with open(path, "w", encoding="utf-8") as f:
            f.write(earlier)
        self.py("setup.py", "--remove-roles")
        self.assertFalse(os.path.exists(path))


class Pages(unittest.TestCase):
    def test_the_window_rule_is_found_from_the_leads_page(self):
        with open(os.path.join(ROOT, "docs", "leads.md"), encoding="utf-8") as f:
            self.assertIn("(company-work.md#a-lead-clears-its-window-only-when-told)", f.read())


if __name__ == "__main__":
    unittest.main()
