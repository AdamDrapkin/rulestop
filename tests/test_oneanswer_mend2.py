"""HELD only when this very rule, in the words it has now, would be refused now. All made up."""
import json, re, shutil, subprocess, sys, os, unittest

from test_claims import ROOT
from test_doctor_rules import HEAD, ROW
import test_oneanswer


def check(name, word, **more):
    return dict({"name": name, "match": word, "reason": "no.", "fix": "Ask.", "mode": "block"}, **more)


class Mend(test_oneanswer.One):
    def write(self, rows, checks=()):
        self.put("RULES.md", HEAD + "".join(ROW % r for r in rows))
        self.put(".rulestop/checks.json", json.dumps(list(checks)))

    def words(self):
        """{line of the report: its ids}, from scripts/holds.py --json: [(id, word)] in the order of the rows."""
        r = self.run_py("holds.py", "--json")
        got = json.loads(r.stdout)    # a dict by id before the mend
        return [(i, x["word"]) for i, x in got.items()] if isinstance(got, dict) else [(x["id"], x["word"]) for x in got]

    def curl(self):
        self.assertRefused(self.bash("curl http://made.example"))

    def test_a1_a_check_of_another_rule(self):
        self.pack()
        self.write([("D-001", "No curl.", "c-curl"), ("D-002", "Never contact Quentin.", "c-curl")],
                   [check("c-curl", "curl", rule="D-001")])
        self.curl()
        self.assertEqual(self.words(), [("D-001", "HELD"), ("D-002", "ONLY WORDS")])

    def test_a2_a_group_word(self):
        self.pack()
        self.write([("D-001", "Never use emojis.", "protect"), ("D-002", "Never swear.", "gate"),
                    ("D-003", "Ask before a merge.", "gate"), ("D-004", "Never change the checks.", "protect")])
        self.assertRefused(self.bash("echo x > .rulestop/enforcement.json"))
        self.assertRefused(self.bash("gh pr merge 5"))
        self.assertEqual(self.words(), [("D-001", "ONLY WORDS"), ("D-002", "ONLY WORDS"), ("D-003", "NOTED"),
                                        ("D-004", "HELD")])

    def test_a3_the_own_checks_switch(self):
        self.pack()
        self.write([("D-001", "No curl.", "no-curl")], [check("no-curl", "curl")])
        self.curl()
        config = json.loads(open(os.path.join(self.p, ".rulestop", "enforcement.json")).read())
        for said, word in (("off", "ONLY WORDS"), ("watch", "NOTED"), ("block", "HELD")):
            config.setdefault("groups", {})["own-checks"] = said
            self.put(".rulestop/enforcement.json", json.dumps(config))
            self.assertEqual(self.words(), [("D-001", word)], said)

    def test_a4_one_id_on_two_rows(self):
        self.pack()
        self.write([("D-001", "No curl.", "no-curl"), ("D-001", "Never contact Quentin.", "none")],
                   [check("no-curl", "curl", rule="D-001")])
        self.curl()
        self.assertEqual(self.words(), [("D-001", "HELD"), ("D-001", "ONLY WORDS")])
        self.assertIn("used on 2 rows", self.run_py("doctor.py").stdout)
        if shutil.which("node"):
            self.assertEqual([l["word"] for l in self.listed()], ["HELD", "ONLY WORDS"])

    def test_a5_reworded(self):
        self.pack()
        rows = [("D-001", "Never delete my photos.", "no-curl"), ("D-002", "No forced push.", "safety/force-push")]
        self.write(rows, [check("no-curl", "curl")])
        self.curl()
        self.assertRefused(self.bash("git push --force origin main"))
        self.assertEqual(self.words(), [("D-001", "HELD"), ("D-002", "HELD")])
        self.write([(i, "Never call my mother.", c) for i, _, c in rows], [check("no-curl", "curl")])
        self.assertEqual(self.words(), [("D-001", "NOTED"), ("D-002", "NOTED")])

    def test_a5_the_check_changed(self):
        self.pack()
        self.write([("D-001", "No curl.", "no-curl")], [check("no-curl", "curl")])
        self.curl()
        self.write([("D-001", "No curl.", "no-curl")], [check("no-curl", "wget")])
        self.assertEqual(self.words(), [("D-001", "NOTED")])

    def test_a6_setup_gives_the_answer(self):
        self.pack()
        self.write([("D-001", "No curl.", "no-curl")], [check("no-curl", "curl")])
        self.curl()
        self.assertRegex(self.pack(), r"(?m)^HELD, .*\(1\): D-001")

    def listed(self):
        code = ("import {rules} from %s; console.log(JSON.stringify(rules({project: process.argv[1]}).lines))"
                % json.dumps("file://" + os.path.join(ROOT, "office", "src", "work", "rules.mjs").replace("\\", "/")))
        r = subprocess.run(["node", "--input-type=module", "-e", code, self.p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    @unittest.skipUnless(shutil.which("node"), "no node")
    def test_a7_the_office_lists_the_same_rows(self):
        self.pack()
        self.write([("LONGRULE-1", "No curl.", "none"), ("D-002", "No ssh.", "none")])
        self.assertEqual([l["id"] for l in self.listed()], [i for i, _ in self.words()])

    def test_a8_all_are_listed(self):
        self.pack()
        self.write([("D-%03d" % n, "Rule %d." % n, "none") for n in range(1, 21)])
        self.assertIn("D-020", self.line("ONLY WORDS"))
        self.assertNotIn("more", self.line("ONLY WORDS"))

    def test_twenty_held_stay_held(self):
        self.pack()
        rows = [("D-%03d" % n, "No tool%02d." % n, "c%02d" % n) for n in range(1, 21)]
        self.write(rows, [check("c%02d" % n, "tool%02d" % n, **({"rule": "D-%03d" % n} if n % 2 else {}))
                          for n in range(1, 21)])
        for n in range(1, 21):
            self.assertRefused(self.bash("tool%02d run" % n))
        self.assertEqual(self.words(), [(r[0], "HELD") for r in rows])


for name in [n for n in vars(test_oneanswer.One) if n.startswith("test_")]:
    setattr(Mend, name, None)

if __name__ == "__main__":
    unittest.main()
