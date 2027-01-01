"""One answer for every rule, HELD, NOTED or ONLY WORDS, and "on" only after a real call. All made up."""
import json, os, shutil, subprocess, unittest

from test_claims import Base, ROOT
from test_doctor_rules import HEAD, ROW

ORDINARY = ("ls", "git status", "git diff", "cat menu.txt", "npm test", "mkdir out", "echo done", "git add -A",
            "head -5 menu.txt", "git log --oneline")


class One(Base):
    def setUp(self):
        super().setUp()
        self.put("RULES.md", HEAD + "".join(ROW % r for r in (
            ("D-001", "No forced push.", "safety/force-push"), ("D-002", "Keep the customer list.", "safety"),
            ("D-003", "No curl.", "no-curl"), ("D-004", "Ask first.", "I will remember"),
            ("D-005", "No ssh.", "no-such-check"), ("D-006", "No wget.", "no-wget"))))
        self.put(".rulestop/checks.json", json.dumps([
            {"name": n, "match": m, "reason": "no.", "fix": "Ask.", "mode": how}
            for n, m, how in (("no-curl", "curl", "block"), ("no-wget", "wget", "off"))]))

    def pack(self):
        r = self.run_py("setup.py", "--pack", "safety", "--mode", "stop")
        return r.stdout

    def line(self, start):
        out = self.run_py("doctor.py").stdout
        return next((l for l in out.split("\n") if l.startswith(start)), "")

    def test_a_whole_pack_rides_on_no_stop(self):
        self.pack()
        self.assertRefused(self.bash("git push --force origin main"))
        self.assertIn("D-001", self.line("HELD"))
        self.assertNotIn("D-002", self.line("HELD") + self.line("NOTED"))
        self.assertIn("D-002", self.line("ONLY WORDS"))

    def office(self):
        code = ("import {rules} from %s; console.log(JSON.stringify(rules({project: process.argv[1]}).lines))"
                % json.dumps("file://" + os.path.join(ROOT, "office", "src", "work", "rules.mjs").replace("\\", "/")))
        r = subprocess.run(["node", "--input-type=module", "-e", code, self.p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {l["id"]: l for l in json.loads(r.stdout)}

    @unittest.skipUnless(shutil.which("node"), "no node")
    def test_the_office_asks_the_same(self):
        self.pack()
        self.assertEqual([i for i, l in self.office().items() if l["held"]], [])
        self.assertRefused(self.bash("curl http://made.example"))
        got = self.office()
        self.assertEqual([i for i, l in got.items() if l["held"]], ["D-003"])
        self.assertEqual([got[i]["word"] for i in ("D-002", "D-004", "D-005", "D-006")], ["ONLY WORDS"] * 4)
        self.assertEqual(got["D-001"]["word"], "NOTED")

    @unittest.skipUnless(shutil.which("node"), "no node")
    def test_the_office_drops_a_retired_rule(self):
        self.pack()
        with open(os.path.join(self.p, "RULES.md")) as f:
            text = f.read()
        self.put("RULES.md", text + "| D-007 | No telnet. | | | | | no-telnet |\n")
        with open(os.path.join(self.p, ".rulestop", "checks.json")) as f:
            entries = json.loads(f.read())
        entries.append({"name": "no-telnet", "match": "telnet", "reason": "no.", "fix": "Ask.", "mode": "block", "rule": "D-007"})
        self.put(".rulestop/checks.json", json.dumps(entries))
        with open(os.path.join(self.p, ".rulestop", "state.tsv"), "a") as f:
            f.write("D-007\twithdrawn\t2026-12-26 00:00\tsuperseded\n")
        self.assertRefused(self.bash("telnet made.example"))
        got = self.office()
        self.assertNotIn("D-007", got)                  # a retired rule's row is not shown at all, let alone held

    def test_the_report_counts_an_off_check_as_words(self):
        self.pack()
        out = self.run_py("report.py").stdout
        for i in ("D-002", "D-004", "D-005", "D-006"):
            self.assertIn(i, out.split("ONLY WORDS", 1)[-1])

    def test_setup_says_on_only_after_a_real_call(self):
        folder = os.path.join(self.top, "userclaude", "plugins")     # where setup.py looks in these tests
        os.makedirs(folder, exist_ok=True)
        record = os.path.join(folder, "installed_plugins.json")
        with open(record, "w", encoding="utf-8") as f:
            json.dump({"version": 2, "plugins": {"rulestop@rulestop": [{"scope": "user"}]}}, f)
        self.assertIn("No check has been seen to run yet", self.pack())
        self.assertRefused(self.bash("git push --force origin main"))
        out = self.pack()
        self.assertIn("The checks are on in", out)
        self.assertNotIn("No check has been seen to run yet", out)
        os.remove(record)
        self.assertIn("The checks are OFF in", self.pack())

    def test_hooks_off(self):
        self.pack()
        self.assertRefused(self.bash("curl http://made.example"))
        for body in ({"disableAllHooks": True}, {"enabledPlugins": {"rulestop@rulestop": False}}):
            self.put(".claude/settings.local.json", json.dumps(body))
            self.assertIn("D-003", self.line("ONLY WORDS"))
            self.assertIn("nothing is refused now", self.line("Settings:"))
            self.assertNotIn("checks are on", self.pack())

    def test_a_broken_check_file_is_said_on_the_settings_line(self):
        self.pack()
        self.put(".rulestop/checks.json", "{not json")
        self.assertIn("checks.json", self.line("Settings:"))
        self.assertIn("D-003", self.line("ONLY WORDS"))

    def test_ordinary_work_passes(self):
        self.pack()
        for command in ORDINARY:
            self.assertAllowed(self.bash(command))


if __name__ == "__main__":
    unittest.main()
