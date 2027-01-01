"""The faults the checker of the packs found, and the ordinary work next to each."""
import json, os, unittest

from test_claims import MERGE_ROW, Base
from test_fourteen import Case


class SettingsValues(Case):
    BAD = [{"kill": "false"}, {"groups": {"gate": "blok"}}, {"gate": "push"}, {"gate": ["pussh"]}, {"default": "on"},
           {"groups": {"gatee": "watch"}}, {"kil": True}, {"test_seconds": "ten"}, {"test_command": 5},
           {"main_branch": []}, {"outbound_tools": "("}]

    def test_a_wrong_value_closes_the_gate_and_names_itself(self):
        self.put("RULES.md", MERGE_ROW, "a")                        # a row to lose: the template holds none
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        good = self.get(path)
        for change in self.BAD:
            with self.subTest(change):
                self.put(path, good)
                self.config(**change)
                self.gate("push")                                   # a logged reason must not open it
                for command in ("git push", "vercel --prod"):
                    r = self.bash(command)
                    self.assertRefused(r)
                    self.assertIn(list(change)[0], r.stderr)
                self.assertRefused(self.hook("Write", {"file_path": self.p + "/RULES.md", "content": "x"}))
                self.assertAllowed(self.bash("ls"))

    def test_pack_settings_and_own_check_mode(self):
        self.run_py("setup.py", "--pack", "safety")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        for entry in ({"on": "false"}, {"on": True, "mode": "stpo"}, {"on": True, "may_delete_in": "/x"}):
            with self.subTest(entry):
                self.put(path, json.dumps({"safety": entry}))
                self.assertRefused(self.bash("git push -f"), "packs.json")
        self.put(path, json.dumps({"safety": {"on": True}}))
        self.put(".rulestop/checks.json", json.dumps([{"name": "n", "match": "publish", "reason": "r", "fix": "f", "mode": "blok"}]))
        self.assertRefused(self.bash("npm publish"), "mode")

    def test_good_values_pass(self):
        self.config(kill=False, gate=["push"], default="watch", test_seconds=30, main_branch="", groups={"gate": "block", "figures": "off"})
        self.passes("ls", "git merge x")

    def test_git_hook_stays_closed(self):
        self.run_py("setup.py", "--git-hooks")
        self.config(kill="false")
        self.sh("git init -q --bare ../up.git && git remote add origin ../up.git")
        self.assertNotEqual(self.sh("git push -q origin main").returncode, 0)


class Variants(Case):
    def test_refused(self):
        self.refused('eval "git push"', "eval git push origin main", word="push")
        self.refused("vercel alias set abc.vercel.app example.com", word="deploy")
        self.config(test_command="false")
        self.sh("git branch feature && git switch -q feature")
        self.refused("git checkout -B main feature", "git switch -C main feature", "git checkout -B main HEAD")

    def test_ordinary(self):
        self.passes("grep -- --test-command README.md", "grep -rn -- --test-command docs", "rg -- --forget scripts/setup.py",
                    "git checkout -B fix main", "git switch -C fix", "vercel alias ls", "git checkout main")
        self.run_py("setup.py", "--pack", "safety")
        self.passes('tmp=$(mktemp -d); rm -rf "$tmp"', 'd="$(mktemp -d)" && rm -rf "$d/build"')
        for name, value in [("password_field", "input[name=password2]"), ("SECRET_KEY_NAME", "DJANGO_SECRET_KEY_V2"),
                            ("const csrfTokenHeader", "X-CSRF-Token-v1"), ("TOKEN_PATH", "/var/run/app1/token.sock")]:
            with self.subTest(name):
                self.assertAllowed(self.hook("Write", {"file_path": self.p + "/s.py", "content": '%s = "%s"' % (name, value)}))

    def test_still_stopped(self):
        self.run_py("setup.py", "--pack", "safety")
        self.refused('tmp=$(mktemp -d); tmp=$HOME; rm -rf "$tmp"', 'rm -rf "$other"', word="delete-outside")
        self.assertRefused(self.hook("Write", {"file_path": self.p + "/s.py", "content": 'db_password_prod = "Tr0ub4dor9xKq"'}))


class Words(Case):
    def reply(self, text, calls=True):
        path = os.path.join(self.top, "t.jsonl")
        with open(path, "w") as f:
            f.write("")
        return self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": str(hash(text)), "cwd": self.p, "transcript_path": path, "last_assistant_message": text})).stdout

    def test_missed_attachment_wording(self):
        for t in ["I've attached the spreadsheet with the March numbers.", "Attaching the invoice now."]:
            with self.subTest(t):
                self.assertIn("attach", self.reply(t))

    def test_ordinary_sentences(self):
        self.run_py("setup.py", "--pack", "honest-reports")
        t = "The changes are committed to memory by the cache layer."
        self.assertEqual(self.reply(t), "")

    def test_a_sentence_that_holds_the_claim_is_a_claim(self):
        # these four once passed: "above", "you opened" and somebody else's word no longer excuse a claim
        self.run_py("setup.py", "--pack", "honest-reports")
        for t in ["I added a short explanation above.", "CI reports that tests pass on the main branch.",
                  "The docs say all tests pass on Linux.", "Your files are attached to the ticket you opened."]:
            with self.subTest(t):
                self.assertIn("honest-reports/", self.reply(t))


if __name__ == "__main__":
    import unittest
    unittest.main()
