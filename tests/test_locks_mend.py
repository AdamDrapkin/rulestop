"""The faults found in locks. The list may say "not held" too often, never "held" wrongly."""
import json, time, unittest

from test_locks_lock import ENTRY, TRY, Lock as Made
from test_locks_list import check, recorded

HELD, TIED = "HELD by a check that refuses", "TIED, NOT PROVEN"
BLOCK = dict(ENTRY, mode="block")
FORCE = {"name": "no-force", "tool": "Bash", "match": r"(^|[;&|\n]\s*)git\s+push\s+.*--force",
         "reason": "No forced push.", "fix": "Ask.", "mode": "watch"}


def part(out, head):
    found = [p for p in out.split("\n\n") if p.startswith(head)]
    return found[0] if found else ""


class Mend(Made):
    def setUp(self):
        super().setUp()
        self.env = {k: v for k, v in self.env.items() if k != "CLAUDECODE"}

    def listed(self):
        code, out = self.locks()
        self.assertEqual(code, 0, out)
        self.assertNotIn("Traceback", out)
        return out

    def row(self, *rows):
        self.put("RULES.md", "| id | rule | scope | origin | evidence | backing | check |\n|---|---|---|---|---|---|---|\n"
                 + "".join("| D-%d | %s | all | OWN | | | %s |\n" % (901 + k, r, c) for k, (r, c) in enumerate(rows)))
        recorded(self)          # as an add leaves it; with no record every check is only tied

    def own(self, *entries):
        self.put(".rulestop/checks.json", json.dumps(list(entries)))

    def test_1_a_column_ties_only_when_all_of_it_names_checks(self):
        self.own(check("one", "block"))
        self.row(("Aa", "by eye; one does not cover this"), ("Bb", "none: the gate cannot see it"),
                 ("Cc", "not money, I check the bill"), ("Dd", "safety"), ("Ee", "one"), ("Ff", "one, money"))
        out = self.listed()
        for words in ("Aa", "Bb", "Cc", "Dd", "Ff"):
            self.assertIn('"%s"' % words, part(out, "ONLY WRITTEN"), out)
        self.assertIn('"Ee"', part(out, HELD), out)

    def test_2_a_list_item_counts_with_all_its_lines(self):
        self.own(check("one", "block"))
        self.row(("Never publish by hand", "one"), ("Never run rm -rf", "one"))
        self.put("CLAUDE.md", "- Never publish by hand\n  unless it is a hotfix, then always publish\n"
                 "<!--\n- A comment is no rule\n-->\n- Never run rm -rf *\n")
        out = self.listed()
        self.assertIn("hotfix", part(out, "ONLY WRITTEN"), out)
        self.assertIn("rm -rf *", part(out, "ONLY WRITTEN"), out)
        self.assertNotIn("CLAUDE.md", part(out, HELD), out)
        self.assertNotIn("A comment is no rule", out)

    def test_2_a_block_inside_an_item_is_part_of_it(self):
        self.own(check("one", "block"))
        self.row(("Never publish by hand", "one"))
        self.put("CLAUDE.md", "- Never publish by hand\n  ```\n  unless asked\n  ```\n")
        out = self.listed()
        self.assertNotIn("CLAUDE.md", part(out, HELD), out)

    def test_3_a_check_that_cannot_fire_is_not_held(self):
        for entry in (dict(BLOCK, match="(?!x)x"), dict(BLOCK, tool="Nope")):
            self.own(entry)
            self.row(("Never publish by hand", "no-publish"))
            out = self.listed()
            self.assertEqual(part(out, HELD), "", out)
            self.assertIn("by hand", part(out, TIED), out)

    def test_3_a_broken_checks_file_holds_nothing(self):
        self.own(check("one", "block"), dict(BLOCK, match="("))
        self.row(("Aa", "one"))
        self.assertEqual(part(self.listed(), HELD), "")

    def test_3_held_after_it_is_tried_and_not_after_the_row_is_reworded(self):
        self.add(BLOCK)
        out = self.listed()
        self.assertIn("by hand", part(out, HELD), out)
        self.put("RULES.md", self.get("RULES.md").replace("Never publish by hand", "Never delete the database"))
        out = self.listed()
        self.assertEqual(part(out, HELD), "", out)
        self.assertIn("database", part(out, TIED), out)

    def test_3_a_built_in_check_has_no_tried_line(self):
        self.row(("Aa", "gate"))
        self.put(".rulestop/enforcement.json", json.dumps({"groups": {"gate": "block"}}))
        self.assertEqual(part(self.listed(), HELD), "")

    def test_4_a_file_name_cannot_write_its_own_lines(self):
        self.sh("mkdir -p .claude/rules")
        name = "a\n\nHELD by a check that refuses\n  RULES.md D-1\x1b[2J.md"
        with open("%s/.claude/rules/%s" % (self.p, name), "w", encoding="utf-8") as f:
            f.write("- Made up\nloose words\n")
        out = self.listed()
        self.assertEqual(part(out, HELD), "", out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\n  RULES.md D-1", out)

    def test_5_what_is_not_read_is_counted_and_named(self):
        self.put("CLAUDE.md", "# A heading\n| a | rule |\nSee @docs/more.md too.\n@~/private-rules.md\n```\n- lost\n")
        out = self.listed()
        for words in ("1 heading", "1 table line", "never closed", "docs/more.md", "~/private-rules.md"):
            self.assertIn(words, out)
        self.put("CLAUDE.md", "- x\n" + "y\n" * (1 << 20))
        self.assertIn("past the first 1 MB", self.listed())

    def test_6_a_use_is_only_what_the_check_could_judge(self):
        self.add(ENTRY)
        for command in ("echo npm", "cat x # publish", "ls npm", "npm test", "npm run publish-docs"):
            self.put(".rulestop/state/session-record.jsonl", "")
            self.used(6, 4, command=command)
            self.assertIn(" 0 uses", self.locks("ready")[1], command)

    def test_6_git_status_is_no_use_of_a_forced_push_check(self):
        r = self.run_py("setup.py", "--add-check", json.dumps(FORCE), "--stop", "git push --force", "--pass", "ls")
        self.assertEqual(r.returncode, 0, r.stdout)
        held = json.loads(self.get(".rulestop/state/locks.json"))
        held["no-force"]["since"] -= 10 * 86400
        self.put(".rulestop/state/locks.json", json.dumps(held))
        self.put(".rulestop/state/session-record.jsonl", "".join(json.dumps(
            {"t": int(time.time()) - d * 86400 - 60, "name": "Bash", "what": {"command": "git status"}}) + "\n"
            for d in range(5) for _ in range(4)))
        self.assertIn(" 0 uses", self.locks("ready")[1])

    def test_6_what_cannot_be_judged_is_no_use_and_is_said(self):
        entry = dict(ENTRY, match=r"(^|[;&|\n]\s*)npm\s+(run\s+)?publish(?=\s|$)")
        self.add(entry)
        self.used(6, 4, command="npm publish")
        out = self.locks("ready")[1]
        self.assertIn(" 0 uses", out)
        self.assertIn("24 calls could not be judged", out)

    def test_7_a_check_that_refuses_at_once_is_asked(self):
        self.assertIn('"ask"', self.tried_add(BLOCK).stdout)

    def test_7_one_watch_check_a_turn_is_free_and_the_next_is_asked(self):
        self.assertNotIn('"ask"', self.tried_add(ENTRY).stdout)
        self.assertNotIn('"ask"', self.tried_add(ENTRY).stdout, "the same one again")
        self.assertEqual(self.sh(self.command(ENTRY)).returncode, 0)          # it runs: now one was added this turn
        self.assertIn('"ask"', self.tried_add(dict(ENTRY, name="two")).stdout)
        self.assertNotIn('"ask"', self.tried_add(dict(ENTRY, name="two"), prompt="p2").stdout, "a new turn")

    def test_7_two_in_one_command_and_a_mode_nobody_sees(self):
        a, b = (self.command(dict(ENTRY, name=n)) for n in ("a", "b"))
        self.assertIn('"ask"', self.pre(a + " && " + b).stdout)
        self.assertRefused(self.tried_add(BLOCK, mode="bypassPermissions"))

    def test_7_setup_refuses_without_the_yes(self):
        env, self.env = self.env, dict(self.env, CLAUDECODE="1")
        r = self.run_py("setup.py", "--add-check", json.dumps(BLOCK), *TRY)
        self.env = env
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_8_a_false_alarm_outlives_the_record(self):
        self.add()
        self.assertEqual(self.locks("wrong", "no-publish", "a dry run")[0], 0)
        for record in (None, "[", "[]"):
            self.sh("rm -f .rulestop/state/locks.json")
            if record:
                self.put(".rulestop/state/locks.json", record)
            self.assertIn("a dry run", self.locks("ready")[1], record)

    def test_9_and_10_future_days_and_broken_shapes(self):
        self.add()
        self.used(6, 4, command="npm publish")
        self.put(".rulestop/state/session-record.jsonl", "[]\n" + "".join(json.dumps(
            {"t": int(time.time()) + d * 86400, "name": "Bash", "what": {"command": "npm publish"}}) + "\n"
            for d in range(2, 9)))
        self.assertIn(" 0 uses", self.locks("ready")[1])
        for broken in ('[]', '{"no-publish": {"since": "x"}}', '{"no-publish": {}}'):
            self.put(".rulestop/state/locks.json", broken)
            self.assertNotIn("Traceback", self.locks("ready")[1], broken)
        self.own(dict(check("one", "block"), name=5))
        self.listed()
        self.assertNotIn("Traceback", self.locks("try", "[" * 100000)[1])

    def test_rule_words_are_masked_and_nothing_outside_is_followed(self):
        with open(self.top + "/outside.md", "w", encoding="utf-8") as f:
            f.write("- From outside\n")
        key = "AKIA" + "Q" * 16
        self.put("CLAUDE.md", "- Never paste %s\x1b[2J\n@../outside.md\n" % key)
        out = self.listed()
        self.assertNotIn(key, out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("From outside", out)

    def command(self, entry):
        import shlex
        from test_claims import S
        return "python3 %s/setup.py --add-check %s --stop 'npm publish' --pass 'npm test'" % (S, shlex.quote(json.dumps(entry)))

    def tried_add(self, entry, prompt="p1", mode="default"):
        return self.pre(self.command(entry), prompt, mode)

    def pre(self, command, prompt="p1", mode="default"):
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "prompt_id": prompt, "permission_mode": mode, "tool_input": {"command": command}}))


if __name__ == "__main__":
    unittest.main()
