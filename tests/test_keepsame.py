"""A rule's words and the check that holds it are one thing: when one side moves, it is said, and retiring asks."""
import json, os, shlex, unittest

from test_claims import Base, ROOT

S = os.path.join(ROOT, "scripts").replace("\\", "/")
ORDERS = {"name": "keep-orders", "files": "orders/", "never": "delete", "reason": "Never delete files in orders/.",
          "fix": "Ask.", "mode": "block"}
RULE = "Never delete files in orders/"


class Tie(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        for d in ("orders", "drafts", "notes"):
            os.makedirs(os.path.join(self.p, d))
            self.put(d + "/a.csv", "x\n")
        self.ok("setup.py", "--add-check", json.dumps(ORDERS), "--add-rule", RULE, "--said", RULE)

    def ok(self, *a):
        r = self.run_py(*a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def entry(self, name="keep-orders"):
        return next(c for c in json.loads(self.get(".rulestop/checks.json")) if c["name"] == name)

    def hook(self, tool, ti):
        d = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti, "cwd": self.p,
             "session_id": "s", "permission_mode": "default"}
        out = self.run_py("guard.py", stdin=json.dumps(d)).stdout.strip()
        got = json.loads(out).get("hookSpecificOutput", {}) if out else {}
        return got.get("permissionDecision", "pass"), got.get("permissionDecisionReason", "")

    def bash(self, cmd):
        return self.hook("Bash", {"command": cmd})

    def rules_set(self, state):
        return 'python3 "%s/rules.py" set D-001 %s' % (S, state)

    def held(self):
        return self.ok_any("doctor.py")

    def ok_any(self, *a):
        return self.run_py(*a).stdout

    def reword(self, old="orders/", new="drafts/"):
        self.put("RULES.md", self.get("RULES.md").replace("Never delete files in " + old, "Never delete files in " + new, 1))

    # F4: either side moves
    def test_reworded_row_is_said(self):
        self.assertIn("PASS", self.ok("rules.py", "check"))
        self.reword()
        r = self.run_py("rules.py", "check")
        self.assertIn("keep-orders still holds the old words of D-001", r.stdout)
        self.assertIn("--tie", r.stdout)
        self.assertIn("--tie keep-orders --in ", r.stdout)        # printed as the other lines to copy are

    def test_changed_check_is_said_and_link_kept(self):
        out = self.ok("setup.py", "--change-check", json.dumps(dict(ORDERS, files="drafts/")))
        self.assertIn("old words of D-001", out)
        self.assertEqual(self.entry()["rule"], "D-001")                      # F6
        self.assertIn("old words", self.run_py("rules.py", "check").stdout)

    def test_check_that_follows_the_row_is_tied_again(self):
        self.reword()
        self.ok("setup.py", "--change-check", json.dumps(dict(ORDERS, files="drafts/", reason="Never delete files in drafts/.")))
        self.assertIn("PASS", self.ok("rules.py", "check"))

    def test_tie_by_the_person(self):
        self.reword()
        self.ok("setup.py", "--tie", "keep-orders")
        self.assertIn("PASS", self.ok("rules.py", "check"))

    def test_agent_cannot_tie_alone(self):
        self.reword()
        self.env["CLAUDECODE"] = "1"
        self.assertNotEqual(self.run_py("setup.py", "--tie", "keep-orders").returncode, 0)
        self.assertEqual(self.bash('python3 "%s/setup.py" --tie keep-orders' % S)[0], "ask")

    def test_edit_question_names_the_check(self):
        said = self.hook("Edit", {"file_path": os.path.join(self.p, "RULES.md"), "old_string": "| " + RULE + " |",
                                  "new_string": "| Never delete files in drafts/ |"})
        self.assertEqual(said[0], "ask")
        self.assertIn("keep-orders", said[1])

    # label F4: seen to stop goes with the words and the check that stood then
    def test_seen_to_stop_does_not_outlive_the_words(self):
        self.assertEqual(self.bash("rm orders/a.csv")[0], "deny")
        self.assertIn("seen to stop for it (1)", self.held())
        self.reword()
        self.assertIn("seen to stop for it (0)", self.held())

    def test_seen_to_stop_does_not_outlive_the_check(self):
        self.bash("rm orders/a.csv")
        self.ok("setup.py", "--change-check", json.dumps(dict(ORDERS, files="drafts/")))
        self.assertIn("seen to stop for it (0)", self.held())

    # F1
    def test_retired_rule_names_the_removing_line_and_rebuilds(self):
        self.bash(self.rules_set("withdrawn"))                               # the person's yes
        out = self.ok("rules.py", "set", "D-001", "withdrawn")
        self.assertIn("--remove-check keep-orders", out)
        self.assertNotIn("D-001", self.get(".rulestop/live-rules.md"))
        self.assertIn("is withdrawn", self.run_py("rules.py", "check").stdout)

    # F2
    def test_agent_retiring_asks_by_each_state(self):
        self.env["CLAUDECODE"] = "1"
        for state in ("withdrawn", "superseded", "paused", "one-off", "done"):
            got = self.bash(self.rules_set(state))
            self.assertEqual(got[0], "ask", state)
            self.assertIn("D-001", got[1])
        self.assertEqual(self.bash("cd . && " + self.rules_set("withdrawn") + " --why x")[0], "ask")

    def test_agent_retiring_without_a_yes_changes_nothing(self):
        self.env["CLAUDECODE"] = "1"
        r = self.run_py("rules.py", "set", "D-001", "withdrawn")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("D-001", self.get(".rulestop/live-rules.md"))

    def test_yes_lets_it_through_once(self):
        self.env["CLAUDECODE"] = "1"
        self.bash(self.rules_set("paused"))
        self.ok("rules.py", "set", "D-001", "paused")
        self.assertNotEqual(self.run_py("rules.py", "set", "D-001", "withdrawn").returncode, 0)

    def test_back_to_live_and_agents_own_rule_pass(self):
        self.ok("setup.py", "--add-rule", "Write short notes")
        self.env["CLAUDECODE"] = "1"
        self.assertEqual(self.bash(self.rules_set("live"))[0], "pass")
        self.ok("rules.py", "set", "D-002", "done")

    # F5
    def test_older_ground_is_shown_and_asked(self):
        r = self.run_py("setup.py", "--add-rule", "Delete files in orders/ each day")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("D-001", r.stdout)
        self.assertIn("Which one stays", r.stdout)
        self.assertNotIn("each day", self.get("RULES.md"))
        new = dict(ORDERS, name="orders-new", never="edit", reason="Change orders/ freely.")
        self.assertNotEqual(self.run_py("setup.py", "--add-check", json.dumps(new)).returncode, 0)
        self.ok("setup.py", "--add-check", json.dumps(new), "--beside", "D-001")

    def test_keeping_both_needs_the_yes(self):
        self.env["CLAUDECODE"] = "1"
        cmd = ("--add-rule", "Count files in orders/", "--beside", "D-001")
        self.assertNotEqual(self.run_py("setup.py", *cmd).returncode, 0)
        line = "python3 %s %s" % (shlex.quote(S + "/setup.py"), " ".join(map(shlex.quote, cmd)))
        self.assertEqual(self.bash(line)[0], "ask")
        self.ok("setup.py", *cmd)

    # A1: a small change of the check does not take on words it does not guard
    def move_row(self, new="invoices/"):
        os.makedirs(os.path.join(self.p, new), exist_ok=True)
        self.put(new + "a.csv", "x\n")
        self.reword("orders/", new)

    def test_a_small_change_keeps_the_old_words(self):
        self.move_row()
        for small in ({"fix": "Ask first."}, {"mode": "watch"}, {"mode": "block", "reason": "Never delete files in invoices/."},
                      {"files": "drafts/"}):
            out = self.ok("setup.py", "--change-check", json.dumps(dict(ORDERS, **small)))
            self.assertIn("old words of D-001", out, small)
            self.assertIn("old words", self.run_py("rules.py", "check").stdout, small)

    def test_the_question_shows_the_words_it_would_take_on(self):
        self.move_row()
        line = "python3 %s --change-check %s" % (shlex.quote(S + "/setup.py"),
                                                  shlex.quote(json.dumps(dict(ORDERS, files="invoices/"))))
        got = self.bash(line)
        self.assertEqual(got[0], "ask")
        self.assertIn("Never delete files in invoices/", got[1])

    def test_new_check_on_another_folder_than_its_words_is_said(self):
        os.makedirs(os.path.join(self.p, "invoices"))
        new = dict(ORDERS, name="wrong-place", files="drafts/")
        out = self.ok("setup.py", "--add-check", json.dumps(new), "--add-rule", "Never delete files in invoices/")
        self.assertIn("wrong-place", self.run_py("rules.py", "check").stdout, out)

    # A4: without a terminal it is not the person, whatever the environment says
    def test_no_terminal_no_retiring(self):
        r = self.run_py("rules.py", "set", "D-001", "withdrawn")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("D-001", self.get(".rulestop/live-rules.md"))

    # A5: a row tied by hand
    def test_row_tied_by_hand(self):
        self.ok("setup.py", "--add-check", json.dumps(dict(ORDERS, name="notes-stay", files="notes/", reason="Notes stay.")))
        self.put("RULES.md", self.get("RULES.md").rstrip("\n") + "\n| D-002 | Keep the minutes | all | OWN | x | | notes-stay |\n")
        said = self.run_py("rules.py", "check").stdout
        self.assertIn("never tied", said)
        self.assertIn("--tie notes-stay --in ", said)        # printed as the other lines to copy are
        self.assertNotIn("PASS", said)
        self.ok("setup.py", "--tie", "notes-stay")
        self.assertIn("PASS", self.ok("rules.py", "check"))
        self.put("RULES.md", self.get("RULES.md").replace("Keep the minutes", "Keep the agenda"))
        self.assertIn("old words of D-002", self.run_py("rules.py", "check").stdout)

    def test_a_folder_without_its_slash_is_said_not_compared(self):
        self.assertIn("name/", self.ok("setup.py", "--add-rule", "Empty the orders folder every evening"))

    # A6
    def test_changed_scope_is_said(self):
        self.put("RULES.md", self.get("RULES.md").replace("| all |", "| everywhere except orders/old |", 1))
        self.assertIn("old words of D-001", self.run_py("rules.py", "check").stdout)

    # A3: the doctor names a check that no longer holds its rule
    def test_doctor_names_a_retired_rule_and_its_check(self):
        self.bash("rm orders/a.csv")
        self.bash(self.rules_set("withdrawn"))
        self.ok("rules.py", "set", "D-001", "withdrawn")
        said = self.held()
        self.assertIn("keep-orders still holds rule D-001", said)
        self.assertIn("seen to stop for it (0)", said)

    def test_doctor_names_old_words(self):
        self.reword()
        self.assertIn("keep-orders still holds the old words of D-001", self.held())

    # ordinary uses that were stopped
    def test_a_note_about_a_covered_folder(self):
        self.ok("setup.py", "--add-rule", "Invoices in orders/ are numbered in order")

    def test_a_second_check_on_it_and_one_inside(self):
        os.makedirs(os.path.join(self.p, "orders", "2026"))
        for name, extra in (("orders-unedited", {"never": "edit", "reason": "Orders are not edited."}),
                            ("orders-2026", {"files": "orders/2026/", "reason": "This year's orders stay."})):
            self.ok("setup.py", "--add-check", json.dumps(dict(ORDERS, name=name, **extra)))
        self.ok("setup.py", "--add-check", json.dumps(dict(ORDERS, name="orders-kept", never="edit")),
                "--add-rule", "Never edit files in orders/")
        self.assertIn("PASS", self.ok("rules.py", "check"))

    def test_done_on_a_task_that_no_check_holds(self):
        self.ok("setup.py", "--add-rule", "Print the price list", "--said", "Print the price list")
        self.env["CLAUDECODE"] = "1"
        self.assertEqual(self.bash(self.rules_set("done").replace("D-001", "D-002"))[0], "pass")
        self.ok("rules.py", "set", "D-002", "done")

    def test_done_on_a_standing_rule_still_asks(self):
        self.ok("setup.py", "--add-rule", "Always answer in plain words", "--said", "x")
        self.env["CLAUDECODE"] = "1"
        self.assertEqual(self.bash(self.rules_set("done").replace("D-001", "D-002"))[0], "ask")

    def test_words_that_only_hold_the_command(self):
        self.env["CLAUDECODE"] = "1"
        for cmd in ("echo it's in rules.py set x", "echo don't run rules.py set here"):
            self.assertEqual(self.bash(cmd)[0], "pass", cmd)
        self.assertEqual(self.bash("echo it's ; python3 %s/rules.py set D-001 withdrawn" % S)[0], "ask")

    # ordinary uses
    def test_ordinary(self):
        self.env["CLAUDECODE"] = "1"
        for cmd in ("cat RULES.md", "grep orders RULES.md", "python3 %s/rules.py check" % S,
                    "python3 %s/rules.py for orders" % S, "python3 %s/rules.py build" % S, "rm notes/a.csv",
                    "echo 'rules.py set D-001 done'", "cat drafts/a.csv"):
            self.assertEqual(self.bash(cmd)[0], "pass", cmd)
        self.ok("setup.py", "--add-rule", "Answer in plain words")
        new = dict(ORDERS, name="drafts-stay", files="drafts/", reason="Drafts stay.", mode="watch")
        self.ok("setup.py", "--add-check", json.dumps(new), "--add-rule", "Never delete files in drafts/")
        self.assertIn("PASS", self.ok("rules.py", "check"))


if __name__ == "__main__":
    unittest.main()
