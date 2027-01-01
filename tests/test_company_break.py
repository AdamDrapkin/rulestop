"""Ways round claims and the clearing rule that company.py now refuses."""
import json, os, subprocess, sys, tempfile, unittest

from test_company import Base, SCRIPT, git
import test_company_shared as sh

MEMBER = ["--answers-to", "person", "--model", "m", "--may", "read", "--orders"]


class Orders(Base):
    def setUp(self):
        super().setUp()
        git(self.p, "init", "-q")
        self.c("init", "--yes")

    def test_orders_path_cannot_make_a_record_or_leave_the_project(self):
        outside = os.path.join(os.path.dirname(self.p), "out.md")
        os.symlink(os.path.join(self.p, "company"), os.path.join(self.p, "link"))
        for place in ("company/may-clear-lead", "Company/May-Clear-lead", "./company/claims/j.json",
                      "link/may-clear-lead", "company/members/x.json", "company/orders/other.md", "../out.md",
                      outside, ".git/rulestop-member", "."):
            self.c("member", "h9", *MEMBER, place, ok=False)
        self.assertFalse(os.path.exists(outside))
        self.assertFalse(os.path.exists(os.path.join(self.p, "company", "may-clear-lead")))
        self.assertIn("Nobody told", self.c("clear", "lead", ok=False))

    def test_ordinary_orders_paths_still_pass(self):
        places = ["docs/a.md", "a.txt", "notes/deep/b.md", os.path.join(self.p, "c.md"), "./d.md",
                  "docs/company/e.md", "company-notes/f.md", "company/orders/h7.md"]
        for n, place in enumerate(places):
            self.c("member", "h%d" % n, *MEMBER, place)
        self.c("member", "u", *MEMBER, "./company/orders/u.md")
        self.assertIn("next v", self.c("member", "v", *MEMBER, "company/orders/v.md"))


class Damaged(Base):
    def put(self, job, data):
        os.makedirs(os.path.join(self.p, "company", "claims"), exist_ok=True)
        with open(os.path.join(self.p, "company", "claims", job + ".json"), "wb") as f:
            f.write(data)

    def test_a_damaged_claim_is_held_and_breaks_nothing(self):
        self.c("order", "h", "j0", "Do it.")
        for n, data in enumerate((b"", b"[]", b"{}", b"5", b"\xff\xfe", b'{"by": "a", "at": "x", "done": false}')):
            self.put("j%d" % n, data)
            self.assertIn("by ?", self.c("claim", "j%d" % n, "--by", "b", ok=False))
        self.assertIn("j3  ?", self.c("claims"))
        self.assertIn("No open order", self.c("next", "h"))
        self.c("done", "h", "j1", "--proof", "ran it, saw it", ok=False)

    def test_another_agents_words_send_no_codes_to_the_terminal(self):
        self.put("j", json.dumps({"by": "a\x1b[2J\nforged  b  0.0 h  done", "at": 0, "done": False}).encode())
        for said in (self.c("claims"), self.c("claim", "j", "--by", "b", ok=False)):
            self.assertNotIn("\x1b", said)
            self.assertNotIn("\nforged", said)
        self.c("order", "h", "k", "red \x1b[31m and\x07 bell")
        said = self.c("next", "h")
        self.assertIn("red [31m and bell", said)


class Clearing(Base):
    def setUp(self):
        super().setUp()
        tmp = os.path.dirname(self.p)
        self.bare = os.path.join(tmp, "o.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.bare], check=True)
        git(self.p, "init", "-q", "-b", "main")
        self.c("init", "--yes")
        with open(os.path.join(self.p, "company", "company.json"), "w") as f:
            json.dump({"pushed_first": True}, f)
        git(self.p, "add", "company")
        git(self.p, "commit", "-q", "-m", "one")
        git(self.p, "remote", "add", "origin", self.bare)
        git(self.p, "push", "-q", "-u", "origin", "main")
        self.senior_of("lead")
        self.c("may-clear", "lead", "--by", "senior")

    def test_pushed_work_clears(self):
        self.assertIn("READY TO CLEAR", self.c("clear", "lead"))

    def test_a_local_upstream_is_not_a_push(self):
        git(self.p, "commit", "-q", "--allow-empty", "-m", "two")
        git(self.p, "branch", "here")
        git(self.p, "branch", "-q", "-u", "here")
        self.assertIn("push first", self.c("clear", "lead", ok=False))

    def test_hidden_untracked_files_are_still_not_committed(self):
        git(self.p, "config", "status.showUntrackedFiles", "no")
        with open(os.path.join(self.p, "work.txt"), "w") as f:
            f.write("x")
        self.assertIn("commit first", self.c("clear", "lead", ok=False))

    def test_one_word_clears_once_when_two_ask_at_once(self):
        # both have read the word; the one that finds it gone when it takes it is refused
        code = ("import sys, os; sys.path.insert(0, %r); import company as c\n"
                "was = c.remove_record\n"
                "def late(rel):\n    was(rel)\n    return was(rel)\n"
                "c.remove_record = late\n"
                "c.clear('lead')\n") % os.path.dirname(SCRIPT)
        r = subprocess.run([sys.executable, "-c", code], cwd=self.p, capture_output=True, text=True)
        self.assertNotIn("READY TO CLEAR", r.stdout)
        self.assertIn("used", r.stderr)


class SharedBreaks(sh.Base):
    def test_a_claim_branch_with_garbage_is_held(self):
        git(self.clones[0], "push", "-q", "origin", "HEAD:refs/heads/company/claim/j")
        self.assertIn("by ?", self.c(1, "claim", "j", "--by", "b", ok=False))
        self.assertIn("j  ?", self.c(1, "claims"))
        self.c(1, "order", "h", "k", "text")
        git(self.clones[0], "push", "-q", "origin", "HEAD:refs/heads/company/claim/k")
        self.assertIn("No open order", self.c(1, "next", "h"))

    def test_a_remote_named_like_an_option_is_not_used(self):
        where = self.clones[1]
        with open(os.path.join(where, ".git", "config"), "a") as f:
            f.write('[remote "--upload-pack=x"]\n\turl = %s\n' % self.bare)
        self.c(1, "share", "--upload-pack=x", ok=False)
        with open(os.path.join(where, "company", "company.json"), "w") as f:
            json.dump({"shared": "--upload-pack=x"}, f)
        self.assertIn("starts with -", self.c(1, "claim", "j", "--by", "b", ok=False))


if __name__ == "__main__":
    unittest.main()
