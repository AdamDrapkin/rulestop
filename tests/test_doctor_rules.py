"""The doctor says which of the person's rules have a check that was seen to stop something, and which only stand in
words. Rules, checks and actions are made up."""
import json, os

from test_claims import Base

ROW = "| %s | %s | all | OWN |  |  | %s |\n"
HEAD = "# Rules\n\n| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n"
SEEN, YET, WORDS = "HELD", "NOTED", "ONLY WORDS"
ORDINARY = ("ls", "git status", "git diff", "cat menu.txt", "npm test", "python3 build.py", "mkdir out", "echo done",
            "git add -A", "git commit -m menu", "grep -r price .", "head -5 menu.txt", "wc -l menu.txt", "git log --oneline",
            "cp a.txt b.txt", "touch notes.md", "find . -name '*.md'", "date", "pwd", "sort menu.txt")


class Rules(Base):
    def setUp(self):
        super().setUp()
        self.put("RULES.md", HEAD + ROW % ("D-001", "No curl.", "no-curl") + ROW % ("D-002", "No push without a reason.", "gate")
                 + ROW % ("D-003", "Be kind to customers.", "none") + ROW % ("D-004", "No wget.", "no-wget")
                 + ROW % ("SHOP-5", "No telnet.", "") + ROW % ("D-006", "Say what it costs.", ""))
        self.entries([self.entry("no-curl", "curl"), self.entry("no-wget", "wget", mode="watch"),
                      self.entry("no-telnet", "telnet", rule="SHOP-5")])

    def entry(self, name, match, mode="block", **more):
        return dict({"name": name, "match": match, "reason": "no.", "fix": "Ask.", "mode": mode}, **more)

    def entries(self, found):
        self.put(".rulestop/checks.json", json.dumps(found))

    def said(self):
        r = self.run_py("doctor.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return {start: next((l for l in r.stdout.split("\n") if l.startswith(start)), "") for start in (SEEN, YET, WORDS)}

    def test_nothing_was_stopped_yet(self):
        said = self.said()
        self.assertIn("(0): none", said[SEEN])
        for name in ("D-001 (no-curl)", "D-002 (gate)", "D-004 (no-wget, only notes)", "SHOP-5 (no-telnet)"):
            self.assertIn(name, said[YET])
        self.assertIn("(2): D-003: Be kind to customers.; D-006: Say what it costs.", said[WORDS])

    def test_a_refusal_moves_its_rule_and_no_other(self):
        self.assertRefused(self.bash("curl http://made.example"))
        self.assertRefused(self.bash("telnet made.example"))
        self.bash("wget http://made.example")                               # only noted: that is no stop
        said = self.said()
        self.assertIn("(2): D-001 (no-curl); SHOP-5 (no-telnet)", said[SEEN])
        self.assertNotIn("D-001", said[YET] + said[WORDS])
        self.assertIn("D-004 (no-wget, only notes)", said[YET])
        self.assertIn("D-002 (gate)", said[YET])

    def test_ordinary_work_is_no_sign_of_a_stop(self):
        self.assertGreaterEqual(len(ORDINARY), 20)
        for command in ORDINARY:
            self.assertAllowed(self.bash(command))
        self.assertIn("(0): none", self.said()[SEEN])

    def test_a_check_that_is_off_or_gone_leaves_words(self):
        self.assertRefused(self.bash("curl http://made.example"))
        self.entries([self.entry("no-curl", "curl", mode="off")])
        said = self.said()
        self.assertIn("(0): none", said[SEEN])
        for name in ("D-001: No curl.", "D-004: No wget.", "SHOP-5: No telnet."):
            self.assertIn(name, said[WORDS])

    def test_turned_down_after_it_stopped(self):
        self.assertRefused(self.bash("curl http://made.example"))
        self.entries([self.entry("no-curl", "curl", mode="watch")])
        self.assertIn("D-001 (no-curl, only notes)", self.said()[YET])

    def test_a_packs_check_and_a_whole_pack(self):
        self.put("RULES.md", HEAD + ROW % ("D-001", "No forced push.", "safety/force-push") + ROW % ("D-002", "Be safe.", "safety")
                 + ROW % ("D-003", "No secrets.", "safety/secret") + ROW % ("D-004", "Budget first.", "money"))
        self.run_py("setup.py", "--pack", "safety", "--mode", "stop")
        self.assertRefused(self.bash("git push --force origin main"))
        said = self.said()
        self.assertIn("(1): D-001 (safety/force-push)", said[SEEN])
        self.assertIn("D-002: Be safe. (a pack is named, not a check: safety)", said[WORDS])
        self.assertIn("D-003 (safety/secret)", said[YET])
        self.assertIn("D-004: Budget first.", said[WORDS])                  # that pack is not on

    def test_retired_rules_loose_lines_and_no_rules(self):
        self.put(".rulestop/state.tsv", "D-003\tretired\t2030-01-01 10:00\tx\n", "a")
        self.put("RULES.md", "\n- Never swear.\n- Be brief.\n", "a")
        said = self.said()
        self.assertNotIn("D-003", said[WORDS])
        self.assertIn("2 lines in RULES.md that are not rows", said[WORDS])
        self.put("RULES.md", HEAD)
        self.assertIn("(0): none", self.said()[WORDS])

    def test_broken_files(self):
        self.put(".rulestop/checks.json", "{half")
        os.makedirs(os.path.join(self.p, ".rulestop", "log"), exist_ok=True)
        self.put(".rulestop/log/2030-01-01.jsonl", '{half\n[1]\n{"result": "block"}\n{"time": "2030", "group": ["x"], "result": "block"}\n')
        self.assertIn("D-001: No curl.", self.said()[WORDS])

    def test_a_check_that_broke_did_not_stop_anything(self):
        self.env["RULESTOP_TEST_CRASH"] = "1"
        self.assertRefused(self.bash("git push"), "could not run")
        del self.env["RULESTOP_TEST_CRASH"]
        self.assertIn("(0): none", self.said()[SEEN])

    def test_a_long_list_is_whole(self):
        self.put("RULES.md", HEAD + "".join(ROW % ("D-%03d" % n, "Rule %d." % n, "none") for n in range(1, 41)))
        self.assertIn("(40): ", self.said()[WORDS])
        self.assertIn("D-040", self.said()[WORDS])


if __name__ == "__main__":
    import unittest
    unittest.main()
