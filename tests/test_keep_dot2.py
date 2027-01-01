"""A new check is tied to its new rule, folder or none; capitals are the disk's; a full path is the folder. All made up."""
import json, os, unittest

from test_claims import Base

CURL = {"name": "no-curl", "match": r"(^|[;&|\n]\s*)curl(?=\s|$)", "reason": "No curl.", "fix": "Ask.", "mode": "block"}
TRIED = ("--stop", "curl http://a.example", "--pass", "ls", "--pass", "git status")
ORDERS = {"name": "keep-orders", "files": "orders/", "never": "delete", "reason": "Never delete files in orders/.",
          "fix": "Ask.", "mode": "block"}


class KeepDot2(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")

    def folder(self, name):
        os.makedirs(os.path.join(self.p, name))
        self.put(name + "/a.csv", "x\n")

    def add(self, check, rule, *more):
        return self.run_py("setup.py", "--add-check", json.dumps(check), "--add-rule", rule, "--said", rule, *more)

    def reword(self, old, new):
        self.put("RULES.md", self.get("RULES.md").replace("| %s |" % old, "| %s |" % new, 1))

    def checked(self):
        return self.run_py("rules.py", "check").stdout

    def word(self):
        return [r["word"] for r in json.loads(self.run_py("holds.py", "--json").stdout)]

    def entry(self):
        return json.loads(self.get(".rulestop/checks.json"))[0]

    def test_a_new_check_with_no_folder_is_tied_and_a_reword_is_said(self):
        self.assertEqual(self.add(CURL, "No curl.", *TRIED).returncode, 0)
        self.assertIn("PASS", self.checked())
        self.reword("No curl.", "Never call my mother.")
        self.assertRefused(self.bash("curl http://made.example"))
        self.assertIn("old words of D-001", self.checked())
        self.assertEqual(self.word(), ["NOTED"])
        self.assertIn("old words", self.run_py("doctor.py").stdout)

    def test_a_tied_check_is_not_tied_again_to_words_with_no_folder(self):
        self.add(CURL, "No curl.", *TRIED)
        self.reword("No curl.", "Never call my mother.")
        changed = dict(CURL, match=r"(^|[;&|\n]\s*)(curl|wget)(?=\s|$)")
        r = self.run_py("setup.py", "--change-check", json.dumps(changed))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("old words of D-001", self.checked())
        self.assertEqual(self.run_py("setup.py", "--tie", "no-curl").returncode, 0)    # the person's yes
        self.assertIn("PASS", self.checked())

    def test_other_capitals_on_disk_are_said(self):
        self.folder("Orders")
        self.add(ORDERS, "Never delete files in Orders/")
        if os.path.exists(os.path.join(self.p, "orders")):
            self.skipTest("this file system does not tell capitals apart")
        self.assertIn("acts on no folder", self.checked())

    def test_capitals_in_the_words_still_ask_which_rule_stays(self):
        self.folder("orders")
        self.add(ORDERS, "Never delete files in orders/")
        r = self.add(dict(CURL, name="n2"), "Delete old files in ORDERS/", *TRIED)
        self.assertIn("an older one covers this ground", r.stdout + r.stderr)

    def test_a_full_path_is_the_folder(self):
        self.folder("orders")
        self.add(ORDERS, "Never delete files in orders/")
        root = self.p.replace("\\", "/")
        for words in ("Clear out $PWD/orders/ every night", "Clear out ${PWD}/orders/ every night",
                      "Clear out %s/orders/ every night" % root):
            r = self.add(dict(CURL, name="n2"), words, *TRIED)
            self.assertIn("an older one covers this ground", r.stdout + r.stderr, words)

    def test_another_tree_with_the_same_tail_is_not_the_folder(self):
        self.folder("orders")
        self.add(ORDERS, "Never delete files in orders/")
        r = self.add(dict(CURL, name="n2"), "Clear out /elsewhere%s/orders/ every night" % self.p, *TRIED)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_check_written_with_the_full_path_holds_its_rule(self):
        self.folder("orders")
        r = self.add(dict(ORDERS, files=self.p.replace("\\", "/") + "/orders/"), "Never delete files in orders/")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", self.checked())


if __name__ == "__main__":
    unittest.main()
