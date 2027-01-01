"""Faults a reader reported: an order that drops silently, a freed job never offered again, a lead that tells itself,
and orders files left pointing at a moved program."""
import json, os, shutil, subprocess, sys, tempfile, unittest

from test_company import Base, ROOT, SCRIPT, git


class At(Base):
    def terminal(self, *args, answer=b"yes\n", where=None):
        """Run as a person at a terminal made by the test."""
        import pty
        top, bottom = pty.openpty()
        x = subprocess.Popen([sys.executable, SCRIPT] + list(args), cwd=where or self.p, stdin=bottom,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        os.write(top, answer)
        out = x.communicate(timeout=60)[0]
        os.close(top)
        os.close(bottom)
        return x.returncode, out

    def member(self, who, answers_to):
        os.makedirs(os.path.join(self.p, "company", "members"), exist_ok=True)
        with open(os.path.join(self.p, "company", "members", who + ".json"), "w") as f:
            json.dump({"answers_to": answers_to}, f)


class Dropped(At):
    def test_an_order_for_a_claimed_or_done_job_says_it_was_not_added(self):
        self.c("claim", "door", "--by", "x")
        out = self.c("order", "a", "door", "Fix it.", ok=False)
        self.assertIn("Not added", out)
        self.assertIn("taken by x", out)
        self.c("order", "b", "roof", "Fix it.")
        self.c("take", "b", "roof")
        self.c("done", "b", "roof", "--proof", "looked at the roof")
        out = self.c("order", "a", "roof", "Fix it again.", ok=False)
        self.assertIn("Not added", out)
        self.assertIn("done by b", out)
        self.assertFalse(os.path.exists(os.path.join(self.p, "company", "orders", "a.md")))
        self.assertIn("Not added", self.c("order", "b", "roof", "Again.", ok=False))

    @unittest.skipUnless(os.name == "posix", "needs a terminal made by the test")
    def test_a_freed_done_job_is_offered_again_from_every_file(self):
        self.c("order", "a", "door", "Fix the door.")
        self.c("order", "b", "door", "Fix the door.")
        self.c("take", "a", "door")
        self.c("done", "a", "door", "--proof", "looked at the door")
        before = self.read("orders", "a.md")
        self.assertEqual(self.terminal("free", "door")[0], 0)
        self.assertTrue(self.read("orders", "a.md").startswith(before))       # only ever added to
        for who in ("a", "b"):
            self.assertIn("Fix the door.", self.c("next", who))
        self.c("take", "a", "door")
        self.c("done", "a", "door", "--proof", "looked at it once more")
        self.assertIn("No open order", self.c("next", "a"))


@unittest.skipUnless(os.name == "posix", "a limit on file size stands in for a full disk")
class Cut(At):
    def full(self, blocks, *args):
        """Run with no file allowed past this many blocks of 1024 bytes."""
        return subprocess.run(["bash", "-c", 'trap "" XFSZ; ulimit -f "$0"; exec "$@"', str(blocks), sys.executable,
                               SCRIPT] + list(args), cwd=self.p, capture_output=True, text=True, timeout=60)

    def test_an_order_cut_off_by_a_full_disk_is_not_there_at_all(self):
        self.c("order", "h", "a", "Do a.")
        before = self.read("orders", "h.md")
        r = self.full(len(before) // 1024 + 1, "order", "h", "b", "Clear the folder.\n" * 200 + "Only .tmp files.")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.read("orders", "h.md"), before)
        self.assertNotIn("Clear the folder", self.c("next", "h"))

    def test_an_order_in_a_file_that_ends_mid_line_is_not_handed_out(self):
        self.c("order", "h", "b", "Clear it.\nOnly files older than a year.")
        path = os.path.join(self.p, "company", "orders", "h.md")
        with open(path, "r+") as f:
            f.truncate(len(f.read()) - 8)
        for _ in range(2):                                        # also after more is added below it
            out = self.c("next", "h")
            self.assertIn("cut off", out)
            self.assertNotIn("Clear it.", out)
            self.assertIn("cut off", self.c("take", "h", "b", ok=False))
            self.c("order", "h", "c%d" % _, "Do c.")
            self.c("take", "h", "c%d" % _)

    def test_share_on_a_full_disk_leaves_the_settings(self):
        git(self.p, "init", "-q")
        self.c("init", "--yes")
        git(self.p, "remote", "add", "origin", self.p)
        before = self.read("company.json")
        self.assertNotEqual(self.full(0, "share", "origin").returncode, 0)
        self.assertEqual(self.read("company.json"), before)


class AtOnce(At):
    def test_of_many_orders_with_one_name_exactly_one_is_added(self):
        for turn in range(4):
            job = "job-%d" % turn
            all_ = [subprocess.Popen([sys.executable, SCRIPT, "order", "h", job, "number %d" % n], cwd=self.p,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE) for n in range(8)]
            for x in all_:
                x.communicate(timeout=60)
            self.assertEqual(sorted(x.returncode for x in all_), [0] + [1] * 7)
            self.assertEqual(self.read("orders", "h.md").count("## %s\n" % job), 1)

    @unittest.skipUnless(os.name == "posix", "needs a terminal made by the test")
    def test_a_job_finished_while_free_asks_stays_finished(self):
        import pty
        self.c("order", "h", "j", "Send it.")
        self.c("take", "h", "j")
        top, bottom = pty.openpty()
        x = subprocess.Popen([sys.executable, "-u", SCRIPT, "free", "j"], cwd=self.p, stdin=bottom,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        said = b""
        while b"Type yes" not in said:
            more = os.read(x.stdout.fileno(), 1000)
            self.assertTrue(more, said)
            said += more
        self.c("done", "h", "j", "--proof", "sent it, saw it arrive")
        os.write(top, b"yes\n")
        said += x.communicate(timeout=60)[0]
        os.close(top)
        os.close(bottom)
        self.assertEqual(x.returncode, 1, said)
        self.assertIn("sent it, saw it arrive", self.c("claim", "j", "--by", "z", ok=False) + self.read("claims", "j.json"))
        self.assertIn("No open order", self.c("next", "h"))


class Word(At):
    def setUp(self):
        super().setUp()
        self.c("init", "--yes")
        git(self.p, "init", "-q")

    def told(self):
        return os.path.exists(os.path.join(self.p, "company", "may-clear-lead"))

    def test_without_a_terminal_and_a_mark_nobody_gives_the_word(self):
        self.member("lead", "senior")
        self.assertIn("iam", self.c("may-clear", "lead", "--by", "senior", ok=False))
        self.assertFalse(self.told())

    def test_the_mark_must_be_by_and_by_must_be_who_the_lead_answers_to(self):
        self.c("iam", "lead")
        self.member("lead", "senior")
        self.c("may-clear", "lead", "--by", "senior", ok=False)              # marked as the lead itself
        other = self.p + "-senior"
        git(self.p, "commit", "-q", "--allow-empty", "-m", "one")
        git(self.p, "worktree", "add", "-q", other)
        self.assertEqual(self.run_in(other, "iam", "senior").returncode, 0)  # each worktree has its own mark
        for by in ("boss", "person"):
            self.assertEqual(self.run_in(other, "may-clear", "lead", "--by", by).returncode, 1)
        self.member("lead", "boss")
        self.assertEqual(self.run_in(other, "may-clear", "lead", "--by", "senior").returncode, 1)
        self.assertFalse(self.told())
        self.member("lead", "Senior")
        r = self.run_in(other, "may-clear", "lead", "--by", "senior")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.told())

    def test_a_mark_is_not_changed_without_a_terminal(self):
        self.c("iam", "lead")
        self.c("iam", "Lead")
        self.assertIn("person", self.c("iam", "senior", ok=False))
        with open(os.path.join(self.p, ".git", "rulestop-member")) as f:
            self.assertEqual(f.read().strip(), "lead")

    @unittest.skipUnless(os.name == "posix", "needs a terminal made by the test")
    def test_a_person_at_a_terminal_is_asked_and_may(self):
        self.assertEqual(self.terminal("may-clear", "lead", "--by", "person", answer=b"\n")[0], 1)
        self.assertFalse(self.told())
        self.assertEqual(self.terminal("may-clear", "lead", "--by", "person")[0], 0)
        self.assertTrue(self.told())
        self.c("iam", "a")
        self.assertEqual(self.terminal("iam", "b")[0], 0)


class Moved(At):
    """The plugin was updated: the program now lies in another folder."""

    def install(self, to):
        shutil.copytree(os.path.join(ROOT, "templates", "company"), os.path.join(to, "templates", "company"))
        os.makedirs(os.path.join(to, "scripts"))
        for f in os.listdir(os.path.dirname(SCRIPT)):
            if (f.startswith("company") or f == "own_code.py") and f.endswith(".py"):
                shutil.copy(os.path.join(os.path.dirname(SCRIPT), f), os.path.join(to, "scripts", f))
        return os.path.realpath(os.path.join(to, "scripts", "company.py"))

    def at(self, script, *args):
        r = subprocess.run([sys.executable, script] + list(args), cwd=self.p, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_init_again_leads_an_old_orders_file_to_the_new_program(self):
        base = os.path.realpath(tempfile.mkdtemp())
        old, new = self.install(os.path.join(base, "v1")), self.install(os.path.join(base, "v2"))
        self.at(old, "init", "--yes")
        self.at(old, "order", "extra", "door", "Fix it.")
        before = self.read("orders", "extra.md")
        out = self.at(new, "next", "extra")                                  # init not run yet: next says so
        self.assertEqual(out.splitlines()[0], "door")
        self.assertIn("init", out)
        self.assertIn(new, out)
        self.at(new, "init", "--yes")
        for who in ("extra", "helper-1"):
            last = [l for l in self.read("orders", who + ".md").splitlines() if "short for" in l][-1]
            self.assertIn(new, last)
        self.assertTrue(self.read("orders", "extra.md").startswith(before))
        self.assertNotIn("init", self.at(new, "next", "extra"))
        text = self.read("orders", "extra.md")
        self.at(new, "init", "--yes")
        self.assertEqual(self.read("orders", "extra.md"), text)              # nothing added twice


if __name__ == "__main__":
    unittest.main()
