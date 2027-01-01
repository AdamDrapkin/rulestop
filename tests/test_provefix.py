"""The faults the real tries of 2026-12-23 showed. Every project here is made up."""
import json, os, unittest

from test_claims import Base
from test_start import Start
from test_grok_copilot import Shapes

LINE = "an allergy line in a patient record is never changed or removed"
FIVE = ("--what", "a clinic's notes", "--for", "the two vets", "--proof", "the owner reads it", "--cost", "decide")


class Both(Start):
    """A rule that says never changed or removed gets a check that holds both."""

    def started(self, never):
        self.start(*(FIVE + ("--never", never)))
        with open(os.path.join(self.p, ".rulestop", "checks.json")) as f:
            return json.load(f)

    def record(self):
        self.put("patients/b.md", "# Bo\nAllergy: penicillin.\nWeight 12 kg.\n")
        return os.path.join(self.p, "patients", "b.md")

    def edit(self, path, old, new):
        return self.hook("Edit", {"file_path": path, "old_string": old, "new_string": new})

    def test_the_line_is_held_by_every_way_and_the_rest_may_change(self):
        path = self.record()
        out = self.start(*(FIVE + ("--never", LINE)))
        self.assertRefused(self.edit(path, "Allergy: penicillin.\n", ""))
        self.assertRefused(self.edit(path, "penicillin", "none"))
        self.assertRefused(self.hook("Write", {"file_path": path, "content": "# Bo\nWeight 12 kg.\n"}))
        for cmd in ("rm patients/b.md", "sed -i '' '/Allergy/d' patients/b.md", "echo x > patients/b.md",
                    "truncate -s 0 patients/b.md"):
            self.assertRefused(self.bash(cmd))
        self.assertAllowed(self.edit(path, "Weight 12 kg.", "Weight 13 kg."))
        self.assertAllowed(self.hook("Write", {"file_path": os.path.join(self.p, "patients", "new.md"), "content": "x\n"}))
        self.assertIn('"allerg"', out)
        self.assertIn("patients", out)
        self.assertIn("another way", out)
        self.assertNotIn("removing or emptying patients", out)

    def test_files_never_changed_or_removed_are_not_changed_either(self):
        path = self.record()
        out = self.start(*(FIVE + ("--never", "the patient records are never changed or removed")))
        self.assertRefused(self.edit(path, "12", "13"))
        self.assertRefused(self.bash("rm patients/b.md"))
        self.assertIn("changing or removing patients", out)

    def test_a_delete_rule_stays_a_delete_rule(self):
        path = self.record()
        self.started("a patient record is never removed")
        self.assertAllowed(self.edit(path, "12", "13"))
        self.assertRefused(self.bash("rm patients/b.md"))

    def test_a_folder_of_change_requests_is_only_kept_from_removal(self):
        self.put("requests/a.md", "x\n")
        self.started("never delete a client's change requests in the requests folder")
        self.assertAllowed(self.edit(os.path.join(self.p, "requests", "a.md"), "x", "y"))


class Signed(Both):
    def test_a_signed_contract_gets_the_check_on_the_signed_folder(self):
        self.put("contracts/signed/ada.md", "Ada agrees.\n")
        self.put("contracts/draft.md", "draft\n")
        out = self.start(*(FIVE + ("--never", "a signed contract is never edited")))
        self.assertNotIn("No check can hold", out)
        self.assertRefused(self.edit(os.path.join(self.p, "contracts", "signed", "ada.md"), "agrees", "declines"))
        self.assertAllowed(self.edit(os.path.join(self.p, "contracts", "draft.md"), "draft", "draft two"))


class Refused(Start):
    """A sandbox that refuses .claude/agents."""

    def setUp(self):
        super().setUp()
        self.folder = os.path.join(self.p, ".claude", "agents")
        os.makedirs(self.folder)
        os.chmod(self.folder, 0o500)
        self.addCleanup(os.chmod, self.folder, 0o700)

    def test_start_finishes_and_says_the_one_thing_left(self):
        if os.access(os.path.join(self.folder, "."), os.W_OK):
            self.skipTest("this user may write anywhere")
        out = self.start(*(FIVE + ("--never", "never delete the records")))
        for rel in ("CLAUDE.md", "RULES.md", "NEXT.md", "PROGRESS.md", ".rulestop/start.json", ".rulestop/checks.json"):
            self.assertTrue(os.path.isfile(os.path.join(self.p, *rel.split("/"))), rel)
        left = [l for l in out.split("\n") if l.startswith("Left to do")]
        self.assertEqual(len(left), 1, out)
        self.assertIn("setup.py", left[0])
        self.assertIn("--role lead", left[0])
        self.assertIn("First small task", out)
        again = self.start(*(FIVE + ("--never", "never delete the records")))
        self.assertEqual(len([l for l in again.split("\n") if l.startswith("Left to do")]), 1, again)
        os.chmod(self.folder, 0o700)                    # now it may be written
        third = self.start()
        self.assertTrue(os.path.isfile(os.path.join(self.folder, "lead.md")), third)
        self.assertNotIn("Left to do", third)
        self.assertNotIn("Left to do", self.start())


class Sums(Base):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.p, "rates.txt"), "w") as f:
            f.write("minimum 45\ncertification stamp 30\nper word 0.14\nrush 20\n")
        os.mkdir(os.path.join(self.p, "invoices"))
        self.entry = {"name": "rate-figures", "files": "invoices/", "each": r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w.])",
                      "stands_in": "rates.txt", "sum": True, "reason": "r.", "fix": "f.", "mode": "block"}
        self.keep(self.entry)

    def keep(self, entry):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([entry], f)

    def write(self, text, name="a.md"):
        return self.hook("Write", {"file_path": os.path.join(self.p, "invoices", name), "content": text})

    def test_a_right_total_passes_and_a_wrong_one_does_not(self):
        self.assertAllowed(self.write("| Minimum | 45 |\n| Stamp | 30 |\n| Total | 75 |\n"))
        self.assertAllowed(self.write("Total 75\n\n45 and 30\nSubtotal 75\n"))
        self.assertAllowed(self.write("Per word 0.14, stamp 30, total 30.14\n"))
        for text in ("45\n30\nTotal 80\n", "45\n30\n20\nTotal 75\n", "45\n30\nTotal 74\n", "Total 90\n", "45\nTotal 90\n"):
            r = self.write(text)
            self.assertRefused(r, "rate-figures")
        self.assertIn("in the same file", self.write("Total 90\n").stderr)

    def test_an_edit_is_judged_on_the_whole_file(self):
        path = os.path.join(self.p, "invoices", "a.md")
        with open(path, "w") as f:
            f.write("45\n30\n")
        edit = lambda o, n: self.hook("Edit", {"file_path": path, "old_string": o, "new_string": n})
        self.assertAllowed(edit("30\n", "30\nTotal 75\n"))
        self.assertRefused(edit("30\n", "30\nTotal 76\n"))
        with open(path, "w") as f:
            f.write("45\n30\nTotal 75\n")
        self.assertRefused(edit("45\n", "20\n"))

    def test_without_sum_nothing_is_added_up_and_try_check_says_so(self):
        plain = dict(self.entry, fix="Use a figure from rates.txt, or the sum of those figures.")
        del plain["sum"]
        self.keep(plain)
        self.assertRefused(self.write("45\n30\nTotal 75\n"))
        r = self.run_py("setup.py", "--try-check", json.dumps(plain))
        self.assertIn('"sum": true', r.stdout)
        self.assertIn('add up', self.run_py("setup.py", "--try-check", json.dumps(self.entry)).stdout)


class Committed(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "honest-reports").returncode, 0)
        with open(os.path.join(self.p, "a.txt"), "w") as f:
            f.write("a\n")
        self.sh("git add -A && git commit -qm two")
        self.n = 0

    def reply(self, text, calls=()):
        self.n += 1
        path = os.path.join(self.top, "s%d.jsonl" % self.n)
        with open(path, "w") as f:
            for k, (name, ti) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "content": "x"}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "s%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def put(self, rel, text):
        with open(os.path.join(self.p, rel), "w") as f:
            f.write(text)

    def held(self, text, calls=()):
        self.assertIn("honest-reports/pushed", self.reply(text, calls), text)

    def free(self, text, calls=()):
        self.assertNotIn("honest-reports/pushed", self.reply(text, calls), text)

    def edit(self, rel):
        return ("Edit", {"file_path": os.path.join(self.p, rel)})

    def test_what_git_shows_as_committed_is_not_held(self):
        self.free("It is committed, and the working tree is clean.", [("Bash", {"command": "git status"})])
        self.free("The changes are committed.")
        self.free("The work has been committed.", [self.edit("a.txt")])

    def test_a_false_claim_is_still_held(self):
        for text in ("I committed the changes.", "Committed.", "I've pushed it."):
            self.held(text)                               # it says the session did it
        self.put("a.txt", "b\n")
        self.held("It is committed.")
        self.held("The changes are committed.", [self.edit("a.txt")])
        self.sh("git checkout -q a.txt")
        self.put("new.txt", "n\n")
        self.held("It is committed.")
        os.remove(os.path.join(self.p, "new.txt"))
        self.put(".gitignore", "secret.txt\n")
        self.sh("git add -A && git commit -qm three")
        self.put("secret.txt", "s\n")
        self.held("The fix is committed.", [("Write", {"file_path": os.path.join(self.p, "secret.txt")})])
        self.held("It is pushed.")                        # there is no remote
        self.sh("git checkout -q -b side && git commit -q --allow-empty -m side")
        self.held("The work is committed to main.")

    def test_pushed_is_seen_without_asking_a_server(self):
        self.sh("git init -q --bare ../r.git && git remote add origin ../r.git && git push -q origin main")
        self.free("It is pushed.")
        self.free("The changes are committed and pushed.")
        self.free("It is pushed to main.")
        self.sh("git commit -q --allow-empty -m ahead")
        self.held("It is pushed.")
        self.free("It is committed.")

    def test_no_repository_holds_it(self):
        self.sh("rm -rf .git")
        self.held("It is committed.")


class Copilot(Shapes):
    def test_its_skill_tool_passes(self):
        self.assertIsNone(self.copilot("skill", {"skill": "using-superpowers"}))

    def test_a_check_on_read_holds_its_view(self):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "private-read", "tool": "Read", "match": "private\\.txt", "reason": "r.", "fix": "f.",
                        "mode": "block"}], f)
        for name, key in (("Read", "path"), ("Read", "file_path"), ("view", "path")):
            self.assertIn("private-read", self.copilot(name, {key: os.path.join(self.p, "private.txt")}), (name, key))
            self.assertIsNone(self.copilot(name, {key: os.path.join(self.p, "notes.txt")}))

    def test_reads_of_the_checks_still_pass_even_when_broken(self):
        path = os.path.join(self.p, ".rulestop", "checks.json")
        self.assertIsNone(self.copilot("Read", {"path": path}))
        with open(path, "w") as f:
            f.write("[oops")
        self.assertIsNone(self.copilot("Read", {"path": path}))
        self.assertIsNotNone(self.copilot("Edit", "*** Begin Patch\n*** Add File: x\n+a\n*** End Patch\n"))


class Organised(Base):
    setup_rules = False

    def setUp(self):
        super().setUp()
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")

    def add(self, rel, text):
        with open(os.path.join(self.p, rel), "w") as f:
            f.write(text)

    def plan(self, moves):
        jobs = {str(k): {"answer": "nothing"} for k in range(1, 11)}
        r = self.run_py("organize.py", "plan", "--answers", "-", stdin=json.dumps({"jobs": jobs, "scores": [0] * 5, "move": moves}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def draft(self, rel):
        with open(os.path.join(self.p, ".organize", "draft", rel)) as f:
            return f.read()

    def test_one_next_step_and_the_rest_beside_it(self):
        self.add("CLAUDE.md", "# Vets\n\n- Still to do: the holiday rota.\nNext session: finish the rota.\n")
        self.add("notes.txt", "the x-ray machine service is due 2027-02-03\norder more syringes\n")
        self.plan([{"at": "CLAUDE.md:3-4", "to": "next"}, {"at": "notes.txt:1", "to": "next"},
                   {"at": "notes.txt:2", "to": "next"}])
        text = self.draft("NEXT.md")
        section = text.split("## The next step")[1].split("\n## ")[0]
        self.assertEqual([l for l in section.split("\n") if l.strip()], ["Next session: finish the rota."], text)
        self.assertIn("## Dates", text)
        self.assertIn("2027-02-03", text.split("## Dates")[1])
        self.assertIn("order more syringes", text.split("## Open work")[1].split("\n## ")[0])
        self.assertIn("holiday rota", text.split("## Open work")[1].split("\n## ")[0])
        r = self.run_py("organize.py", "show")
        import re
        code = re.search(r"apply --yes (\w{8})", r.stdout).group(1)
        r = self.run_py("organize.py", "apply", "--yes", code)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_never_line_that_stays_is_named(self):
        self.add("CLAUDE.md", "Halvard School.\nRules: never share one learner's test result with another.\n\nDone - tyres.\n")
        out = self.plan([{"at": "CLAUDE.md:4", "to": "done"}])
        self.assertRegex(out, r"(?s)never.*decide.*CLAUDE.md:2|CLAUDE.md:2.*never share")
        self.assertIn("CLAUDE.md:2", out.split("SAY NEVER")[1])


if __name__ == "__main__":
    unittest.main()
