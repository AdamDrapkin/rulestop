"""The second look at locks. "Held" and "may be offered" are asked of the guard as it is set now; a
"use" is matched on the path or the command the guard would judge."""
import json, os, time, unittest

from test_locks_lock import ENTRY, TRY
from test_locks_mend import BLOCK, HELD, TIED, Mend as Made, part

KEPT = {"name": "data-kept", "files": "data/*", "never": "delete", "reason": "kept", "fix": "ask", "mode": "watch"}
OFFER = "MAY BE OFFERED"


class Mend2(Made):
    def put(self, name, text, *how):
        os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
        super().put(name, text, *how)

    def settings(self, **more):
        held = json.loads(self.get(".rulestop/enforcement.json"))
        held.update(more)
        self.put(".rulestop/enforcement.json", json.dumps(held))

    def added(self, entry, stop=None, through="ls", rule=None):
        args = ["--add-check", json.dumps(entry)] + (["--add-rule", rule] if rule else [])
        if stop:
            args += ["--stop", stop, "--pass", through]
        r = self.run_py("setup.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def seen(self, calls, name="data-kept", days=5, each=4):
        self.put(".rulestop/state/session-record.jsonl", "".join(json.dumps(
            {"t": int(time.time()) - d * 86400 - 60, "name": n, "what": w}) + "\n"
            for d in range(days) for _ in range(each) for n, w in calls))
        held = json.loads(self.get(".rulestop/state/locks.json"))
        held[name]["since"] = int(time.time()) - 10 * 86400
        self.put(".rulestop/state/locks.json", json.dumps(held))
        return self.locks("ready")[1]

    def not_held(self, word="by hand"):
        out = self.listed()
        self.assertEqual(part(out, HELD), "", out)
        return out

    # ----- the nine faults -----
    def test_1_the_ceiling_for_own_checks(self):
        self.added(BLOCK, "npm publish", "npm test", "Never publish by hand")
        self.settings(groups={"own-checks": "watch"})
        self.assertIn("by hand", part(self.not_held(), "ONLY NOTED"))

    def test_2_a_change_does_not_bless_a_reworded_row(self):
        self.added(BLOCK, "npm publish", "npm test", "Never publish by hand")
        self.put("RULES.md", self.get("RULES.md").replace("Never publish by hand", "Never delete the database"))
        r = self.run_py("setup.py", "--change-check", json.dumps(dict(BLOCK, reason="Other words.")))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("database", part(self.not_held(), TIED))

    def test_2_the_question_names_the_rows_the_yes_will_cover(self):
        self.added(BLOCK, "npm publish", "npm test", "Never publish by hand")
        cmd = self.command(dict(BLOCK, reason="Other words.")).split(" --stop")[0].replace("--add-check", "--change-check")
        self.assertIn("Never publish by hand", self.pre(cmd).stdout)

    def test_3_read_and_webfetch_are_not_shown_to_refuse(self):
        for tool in ("Read", "WebFetch"):
            entry = dict(BLOCK, name="t-" + tool, tool=tool, match="secret")
            out = self.added(entry, "open the secret", "hello", "Never open the secret " + tool)
            self.assertNotIn("refused from now on", out)
        self.not_held()

    def test_4_a_lost_record_ties_a_never_check(self):
        self.put("data/a.txt", "x\n")
        self.added(dict(KEPT, mode="block"), rule="Keep the data")
        self.assertIn("Keep the data", part(self.listed(), HELD))
        self.sh("rm .rulestop/state/locks.json")
        self.assertIn("Keep the data", part(self.not_held(), TIED))

    def test_5_words_are_no_use_of_a_files_check(self):
        self.put("data/a.txt", "x\n")
        self.added(KEPT)
        for call in (("Bash", {"command": "git commit -m 'update data notes'"}), ("Write", {"file_path": "database.md"}),
                     ("Write", {"file_path": "data-old/a.txt"}), ("Bash", {"command": "cat data/a.txt"}),
                     ("Bash", {"command": "echo data/a.txt"}), ("Bash", {"command": "git commit -m data/a.txt"})):
            self.assertIn(" 0 uses", self.seen([call]), call)
        for call in (("Bash", {"command": "rm data/a.txt"}), ("Write", {"file_path": "data/a.txt"}),
                     ("Bash", {"command": "cd data && rm a.txt"}), ("Bash", {"command": "echo y > data/a.txt"})):
            self.assertIn(" 20 uses", self.seen([call]), call)

    def test_6_no_use_while_off_or_killed(self):
        for how in ({"kill": True}, {"groups": {"own-checks": "off"}}, {"groups": {"no-publish": "off"}}):
            self.sh("rm -rf .rulestop/state")
            self.own()
            self.added(ENTRY, "npm publish", "npm test")
            was = self.get(".rulestop/enforcement.json")
            self.settings(**how)
            self.run_py("record.py", stdin=json.dumps(
                {"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                 "tool_input": {"command": "npm publish"}, "tool_response": {}}))
            self.put(".rulestop/enforcement.json", was)
            self.assertIn('"npm publish"', self.get(".rulestop/state/session-record.jsonl"), how)
            self.assertIn(" 0 uses", self.locks("ready")[1], how)

    def test_7_what_is_not_read_is_named(self):
        for name in (".cursor/rules/a.mdc", "sub/CLAUDE.md", ".windsurfrules", "sub/deep/AGENTS.md"):
            self.put(name, "- Never x\n")
        self.put("RULES.md", "# Never y\n\nNever z, in plain text.\n")
        out = self.listed()
        for words in (".cursor/rules/a.mdc", "sub/CLAUDE.md", ".windsurfrules", "sub/deep/AGENTS.md",
                      "RULES.md: not read as rules: 2 lines"):
            self.assertIn(words, out)

    def test_8_an_add_that_never_ran_counts_for_nothing(self):
        self.assertNotIn('"ask"', self.tried_add(ENTRY).stdout)
        self.assertNotIn('"ask"', self.tried_add(dict(ENTRY, name="two")).stdout)
        self.added(ENTRY, "npm publish", "npm test")
        self.assertIn('"ask"', self.tried_add(dict(ENTRY, name="two")).stdout)

    def test_9_an_add_is_called_an_add(self):
        out = self.tried_add(BLOCK, mode="bypassPermissions").stdout
        self.assertIn("adding a check", out)
        self.assertNotIn("changing or removing", out)

    # ----- the neighbours -----
    def test_n_a_group_named_for_the_check_wins(self):
        self.added(BLOCK, "npm publish", "npm test", "Never publish by hand")
        for mode in ("watch", "off"):
            self.settings(groups={"no-publish": mode})
            self.not_held()
        self.added(dict(ENTRY, name="two", match=ENTRY["match"].replace("npm", "yarn")), "yarn publish", "ls", "Never yarn")
        self.settings(groups={"two": "block"})
        self.assertIn("Never yarn", part(self.listed(), HELD))

    def test_n_own_checks_off(self):
        self.added(BLOCK, "npm publish", "npm test", "Never publish by hand")
        self.settings(groups={"own-checks": "off"})
        self.not_held()

    def test_n_no_offer_of_a_stop_that_would_not_refuse(self):
        for entry, stop in ((dict(ENTRY, ask=True), "npm publish"), (dict(ENTRY, tool="Read", match="secret"), "secret")):
            self.sh("rm -rf .rulestop/state")
            self.own()
            self.added(entry, stop, "hello")
            call = ("Bash", {"command": "npm publish"}) if "ask" in entry else ("Read", {"file_path": "secret"})
            out = self.seen([call], "no-publish")
            self.assertIn("20 uses", out, entry)
            self.assertNotIn(OFFER, out, entry)

    def test_n_no_offer_without_a_tried_line(self):
        self.put(".rulestop/checks.json", json.dumps([ENTRY]))
        self.locks("ready")
        out = self.seen([("Bash", {"command": "npm publish"})], "no-publish")
        self.assertNotIn(OFFER, out)

    def test_n_a_line_the_figures_file_now_holds(self):
        self.put("figures.txt", "price 5\n")
        entry = {"name": "sums", "files": "quotes/", "each": r"\$\d+", "stands_in": "figures.txt", "reason": "r",
                 "fix": "f", "mode": "block"}
        self.added(entry, "costs $9", "no figure", "Quote only listed figures")
        self.assertIn("listed figures", part(self.listed(), HELD))
        self.put("figures.txt", "price $9\n")
        self.not_held()

    def test_n_a_pattern_of_files_holds_a_new_file(self):
        self.put("site/a.html", "x\n")
        self.added({"name": "pl", "files": "site/*.html", "no": "TODO", "reason": "r", "fix": "f", "mode": "block"},
                   "a TODO", "done", "No TODO on the site")
        self.assertRefused(self.hook("Write", {"file_path": os.path.join(self.p, "site/new.html"), "content": "a TODO\n"}))

    def test_n_a_never_check_whose_place_left_the_project(self):
        self.put("data/a.txt", "x\n")
        self.added(dict(KEPT, mode="block"), rule="Keep the data")
        self.sh("rm -rf data && ln -s .. data")
        self.not_held()


for name in [n for n in dir(Made) if n.startswith("test_")]:
    setattr(Mend2, name, None)          # the first look's tests run in their own file
del Made


if __name__ == "__main__":
    unittest.main()
