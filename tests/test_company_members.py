"""company.py member and check: one new member from start to end, and what each member still lacks."""
import json, os, subprocess, sys, unittest

from test_company import SCRIPT, Base, git

GIVEN = ["--answers-to", "person", "--model", "some-model", "--may", "read files and run tests"]


class Members(Base):
    def put(self, rel, text):
        path = os.path.join(self.p, "company", *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def change(self, rel, **new):
        self.put(rel, json.dumps(dict(json.loads(self.read(*rel.split("/"))), **new)))

    def team(self):
        """A lead and a helper with nothing missing."""
        self.c("init", "--yes")
        for who, boss in (("lead", "person"), ("ann", "lead")):
            self.c("member", who, "--answers-to", boss, "--model", "m1", "--may", "read files")
            self.change("members/%s.json" % who, model_confirmed_by="sam", may_confirmed_by="sam")
        self.c("order", "ann", "door", "Fix the door.")
        self.c("take", "ann", "door")
        self.c("done", "ann", "door", "--proof", "12 tests pass")

    def faults(self):
        r = self.run_in(self.p, "check")
        self.assertNotIn("Traceback", r.stderr)
        found = [line[2:] for line in r.stdout.splitlines() if line.startswith("- ")]
        self.assertEqual(r.returncode, 1 if found else 0, r.stdout + r.stderr)
        return found

    def one(self, *words):
        found = self.faults()
        self.assertEqual(len(found), 1, found)
        for word in words:
            self.assertIn(word, found[0])

    def test_a_team_without_fault_passes_and_says_what_it_cannot_see(self):
        self.team()
        self.assertEqual(self.faults(), [])
        self.assertIn("cannot see", self.c("check"))

    def test_the_first_message_says_how_to_send_the_report(self):
        self.c("init", "--yes")
        said = self.c("member", "ann", "--answers-to", "person", "--model", "m1", "--may", "read")
        self.assertIn(" report JOB FILE", said)
        self.assertNotIn("the person or the person", said)

    def test_nobody_recorded_does_not_pass(self):
        self.assertIn("No member", self.c("check", ok=False))

    def test_no_member_is_taken_for_a_woman_or_a_man(self):
        self.c("init", "--yes")
        for who in ("ann", "bob"):
            self.c("member", who, "--answers-to", "person", "--model", "m", "--may", "read")
        self.change("members/ann.json", answers_to="", orders="gone.md", model="", may="")
        self.c("order", "bob", "roof", "Fix.")
        self.put("may-clear-bob", "yes\n")
        said = "\n".join(self.faults())
        for words in ("whom they answer to", "their orders are missing", "their claim", "their clearing line: they were",
                      "what they may do"):
            self.assertIn(words, said)
        self.assertNotRegex(said, r"(?i)\b(she|her|hers|he|him|his)\b")

    def test_whom_a_member_answers_to(self):
        self.team()
        self.c("member", "bob", "--answers-to", "ghost", "--model", "m", "--may", "read")
        self.change("members/bob.json", model_confirmed_by="sam", may_confirmed_by="sam")
        self.c("order", "bob", "roof", "Fix.")
        self.c("take", "bob", "roof")
        self.one("bob", "ghost")
        self.change("members/bob.json", answers_to="")
        self.one("bob", "whom they answer to")

    def test_orders_file_gone(self):
        self.team()
        os.remove(os.path.join(self.p, "company", "orders", "ann.md"))
        self.one("ann", "orders")

    def test_an_open_order_not_claimed(self):
        self.team()
        self.c("order", "ann", "roof", "Fix the roof.")
        self.one("ann", "claim", "roof")

    def test_nothing_claimed(self):
        self.team()
        self.c("member", "bob", "--answers-to", "lead", "--model", "m", "--may", "read")
        self.change("members/bob.json", model_confirmed_by="sam", may_confirmed_by="sam")
        self.one("bob", "claim")

    def test_told_to_clear_and_not_cleared(self):
        git(self.p, "init", "-q")
        self.team()
        self.c("iam", "lead")                     # the word is given from the marked place of the one above
        self.c("may-clear", "ann", "--by", "lead")
        self.one("ann", "clear")

    def test_the_clearing_rule_is_gone(self):
        self.team()
        os.remove(os.path.join(self.p, "company", "LEAD-WINDOW.md"))
        self.one("LEAD-WINDOW.md")

    def test_done_without_proof_or_without_report(self):
        self.team()
        claim = self.read("claims", "door.json")
        self.change("claims/door.json", proof="")
        self.one("ann", "proof", "door")
        self.put("claims/door.json", claim)
        lines = self.read("orders", "ann.md").splitlines(True)
        self.put("orders/ann.md", "".join(x for x in lines if not x.startswith("done: ")))
        self.one("ann", "report", "door")

    def test_model_and_may_confirmed(self):
        self.team()
        self.change("members/ann.json", model_confirmed_by=None)
        self.one("ann", "model")
        self.change("members/ann.json", model_confirmed_by="sam", may_confirmed_by="")
        self.one("ann", "without asking")

    def test_a_loop(self):
        self.team()
        self.change("members/lead.json", answers_to="ann")
        self.one("loop", "ann", "lead")

    def test_a_lead_with_no_helpers(self):
        self.team()
        self.change("members/ann.json", answers_to="person")
        self.one("lead", "no helpers")

    def test_member_writes_and_prints(self):
        out = self.c("member", "Ann", *GIVEN)
        got = json.loads(self.read("members", "ann.json"))
        self.assertEqual(got, {"name": "ann", "answers_to": "person", "model": "some-model",
                               "may": "read files and run tests", "orders": "company/orders/ann.md",
                               "model_confirmed_by": None, "may_confirmed_by": None})
        self.assertIn("# Orders for ann", self.read("orders", "ann.md"))
        for word in ("You are ann", "answer to the person", "read files and run tests", " next ann", " done ann ",
                     "READY TO CLEAR", "clear ann", "NOT confirmed", "starts no session", "/permissions"):
            self.assertIn(word, out)

    def test_member_writes_over_nothing_without_a_terminal(self):
        self.c("order", "ann", "j", "keep me")
        self.c("member", "ann", *GIVEN)
        was = self.read("members", "ann.json"), self.read("orders", "ann.md")
        self.assertIn("keep me", was[1])
        self.c("member", "ann", "--answers-to", "person", "--model", "other", "--may", "all", ok=False)
        self.assertEqual((self.read("members", "ann.json"), self.read("orders", "ann.md")), was)

    def test_what_is_refused_writes_nothing(self):
        for args in ([], ["ann"], ["ann", "--model", "m"], ["../x"] + GIVEN, ["person"] + GIVEN,
                     ["ann"] + GIVEN + ["--bye", "x"], ["ann", "--answers-to", "ann", "--model", "m", "--may", "r"]):
            self.c("member", *args, ok=False)
        self.assertEqual(self.files(), [])

    def test_an_orders_place_of_her_own(self):
        out = self.c("member", "ann", *GIVEN, "--orders", "notes/ann.md")
        self.assertEqual(json.loads(self.read("members", "ann.json"))["orders"], "notes/ann.md")
        self.assertTrue(os.path.exists(os.path.join(self.p, "notes", "ann.md")))
        self.assertIn("notes/ann.md", out)
        self.assertNotIn(" next ann", out)

    @unittest.skipUnless(os.name == "posix", "needs a terminal made by the test")
    def test_a_person_at_a_terminal_is_asked_and_confirms(self):
        import pty

        def ask(answers):
            top, bottom = pty.openpty()
            x = subprocess.Popen([sys.executable, SCRIPT, "member"], cwd=self.p, stdin=bottom,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            os.write(top, "".join(a + "\n" for a in answers).encode())
            out = x.communicate(timeout=60)[0].decode()
            os.close(top)
            os.close(bottom)
            return x.returncode, out

        code, out = ask(["ann", "", "m1", "read files", "", "sam", ""])
        self.assertEqual(code, 0, out)
        got = json.loads(self.read("members", "ann.json"))
        self.assertEqual((got["answers_to"], got["model_confirmed_by"], got["may_confirmed_by"]),
                         ("person", "sam", None))
        self.assertEqual(ask(["ann", ""])[0], 1)                                  # no yes, so it stays
        self.assertEqual(json.loads(self.read("members", "ann.json")), got)
        self.assertEqual(ask(["ann", "yes", "", "m2", "read", "", "sam", "sam"])[0], 0)
        self.assertEqual(json.loads(self.read("members", "ann.json"))["model"], "m2")


if __name__ == "__main__":
    unittest.main()
