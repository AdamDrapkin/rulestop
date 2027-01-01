"""A file of their own for decisions, and nothing named at start that is not there."""
import datetime, json, os, unittest

from test_start import ANSWERS, Start, files

FIVE = ("RULES.md", "DECISIONS.md", "PROGRESS.md", "NEXT.md", "HANDOVER.md")


class Decisions(Start):
    def test_the_first_line_is_the_persons_own_answers_with_no_invented_reason(self):
        self.start(*ANSWERS)
        line = self.body("DECISIONS.md")
        for words in ("a page for a shop", "people on the street", "never delete the records", "the owner reads it",
                      "20 dollars a month", "Said by: you", "Reason: not given."):
            self.assertIn(words, line)
        for name in ("CLAUDE.md", "AGENTS.md"):
            self.assertNotIn("\n## Decisions\n", self.body(name))

    def test_the_project_file_says_when_to_write_in_each_of_the_five(self):
        self.start(*ANSWERS)
        for name in ("CLAUDE.md", "AGENTS.md"):
            body = self.body(name)
            for rel in FIVE:
                self.assertIn("- %s: " % rel, body, (name, rel))
            self.assertIn("date, what, who said it, why", body)

    def test_what_was_decided_for_them_is_not_written_as_their_answer(self):
        self.start("--what", "a shop", "--decide")
        line = self.body("DECISIONS.md")
        self.assertIn("a shop", line)
        for words in ("nothing beyond", "the person who runs", "Delete or overwrite"):
            self.assertNotIn(words, line)

    def test_an_old_project_keeps_its_files_and_gets_the_file(self):
        self.put("CLAUDE.md", "# Mine\n")
        self.put("AGENTS.md", "# Mine\n")
        self.start(*ANSWERS)
        self.assertEqual((self.body("CLAUDE.md"), self.body("AGENTS.md")), ("# Mine\n", "# Mine\n"))
        self.assertIn("Reason: not given.", self.body("DECISIONS.md"))

    def test_a_file_of_that_kind_is_used_and_not_changed(self):
        for rel in ("docs/decisions.md", "DECISION-LOG.md"):
            with self.subTest(rel):
                self.setUp()
                self.put(rel, "# Ours\n")
                out = self.start(*ANSWERS)
                self.assertNotIn("DECISIONS.md", files(self.p))
                self.assertEqual(self.body(rel), "# Ours\n")
                self.assertIn("- %s: " % rel, self.body("CLAUDE.md"))
                self.assertIn("Reason: not given.", out)

    def test_a_folder_of_decision_records_is_used(self):
        self.put("docs/adr/0001-sheds.md", "# Sheds\n")
        self.start(*ANSWERS)
        self.assertNotIn("DECISIONS.md", files(self.p))
        self.assertIn("- docs/adr: ", self.body("CLAUDE.md"))

    def test_budget_approve_is_named_only_when_the_job_is_there(self):
        self.assertIn("budget.py approve J-1", self.start(*ANSWERS))

    def test_with_no_sum_no_job_is_named(self):
        out = self.start("--what", "a shop", "--decide")
        self.assertNotIn("J-1", out)

    def test_a_done_test_does_not_name_a_file_that_is_not_there(self):
        self.start("--what", "a shop", "--proof", "python3 check.py passes", "--decide")
        for rel in ("NEXT.md", "tickets/01-first-step.md"):
            self.assertNotIn("check.py", self.body(rel), rel)
            self.assertIn("not there yet", self.body(rel), rel)
        self.assertNotIn("check.py", self.body("CLAUDE.md"))
        self.assertIn("python3 check.py passes", self.body("DECISIONS.md"))        # their own words, kept as said

    def test_a_done_test_naming_a_file_that_is_there_is_kept_as_said(self):
        self.put("check.py", "print(1)\n")
        self.start("--what", "a shop", "--proof", "python3 check.py passes", "--decide")
        self.assertIn("python3 check.py passes", self.body("CLAUDE.md").split("## Never")[0])

    def test_a_website_is_offered_a_fact_sheet_before_any_design(self):
        out = self.start("--what", "a website for a shop", "--decide")
        for words in ("fact sheet", "before any design", "signature", "who said it", "confirmed or open", '"also": ["open"]'):
            self.assertIn(words, out)

    def test_other_work_is_offered_none(self):
        self.assertNotIn("fact sheet", self.start("--what", "a tracker", "--decide"))

    def test_a_project_started_before_gets_the_handover_file_when_start_is_run_again(self):
        self.start(*ANSWERS)
        os.remove(os.path.join(self.p, "HANDOVER.md"))              # as one started before start made it
        self.put("NEXT.md", "# Mine\n")
        out = self.start(*ANSWERS)
        self.assertIn("## Next step", self.body("HANDOVER.md"))
        self.assertIn("created HANDOVER.md", out)
        self.assertNotIn("Nothing was changed", out)
        self.assertEqual(self.body("NEXT.md"), "# Mine\n")
        self.put("HANDOVER.md", "# Mine\n")
        self.assertIn("Nothing was changed", self.start(*ANSWERS))
        self.assertEqual(self.body("HANDOVER.md"), "# Mine\n")

    def test_their_own_handoff_file_is_not_doubled_on_a_second_run(self):
        self.put("HANDOFF.md", "# Ours\n")
        self.start(*ANSWERS)
        self.start(*ANSWERS)
        self.assertNotIn("HANDOVER.md", files(self.p))
        self.assertEqual(self.body("HANDOFF.md"), "# Ours\n")

    TWO = ("decisions_said_back", "decisions_even_on_warn")

    def older(self, drop=TWO, **handover):
        """A started project whose packs.json is as an earlier version left it: `drop` is not in it."""
        self.start("--what", "a shop", "--decide")
        d = json.loads(self.body(".rulestop/packs.json"))
        for key in drop:
            del d["handover"][key]
        d["handover"].update(handover)
        self.put(".rulestop/packs.json", json.dumps(d, indent=2) + "\n")
        return d

    def now(self):
        return json.loads(self.body(".rulestop/packs.json"))

    def test_an_older_project_gets_the_two_decision_settings_and_is_told(self):
        for again in ("start.json kept", "start.json deleted"):
            with self.subTest(again):
                self.setUp()
                before = self.older(max_kb=7)
                if again == "start.json deleted":
                    os.remove(os.path.join(self.p, ".rulestop", "start.json"))
                out = self.start("--what", "a shop", "--decide")
                self.assertEqual([self.now()["handover"].get(k) for k in self.TWO], [True, True])
                for words in self.TWO + (".rulestop/packs.json", "asked for once"):
                    self.assertIn(words, out)
                self.assertNotIn("Nothing was changed", out)
                for key in self.TWO:
                    before["handover"][key] = True
                self.assertEqual(self.now(), before)          # every other setting is as it was
                self.assertIn('"decision": "block"', self.said("d", "Let's go with Stripe for payments."))

    def test_a_setting_the_person_set_is_not_changed(self):
        for key in self.TWO:
            with self.subTest(key):
                self.setUp()
                self.older(**{key: False})
                self.start("--what", "a shop", "--decide")
                self.assertIs(self.now()["handover"][key], False)

    def test_what_the_person_switched_off_is_left_as_it_is(self):
        for name, handover in (("the pack is off", {"on": False}), ("both are off", dict.fromkeys(self.TWO, False))):
            with self.subTest(name):
                self.setUp()
                self.older(**handover)
                was = self.body(".rulestop/packs.json")
                out = self.start("--what", "a shop", "--decide")
                self.assertEqual(self.body(".rulestop/packs.json"), was)
                self.assertIn("Nothing was changed", out)

    def test_a_pack_switched_off_in_enforcement_json_gets_nothing(self):
        self.older()
        config = json.loads(self.body(".rulestop/enforcement.json"))
        config.setdefault("groups", {})["handover"] = "off"
        self.put(".rulestop/enforcement.json", json.dumps(config))
        was = self.body(".rulestop/packs.json")
        self.start("--what", "a shop", "--decide")
        self.assertEqual(self.body(".rulestop/packs.json"), was)

    def test_a_packs_file_that_cannot_be_read_is_left_alone_and_named(self):
        for broken in ('{"handover": {"on": true,}', '["handover"]', '{"handover": "on"}',
                       '{"handover": {"on": true}, "handover": {"on": true}}'):
            for again in ("start.json kept", "start.json deleted"):
                with self.subTest((broken, again)):
                    self.setUp()
                    self.start("--what", "a shop", "--decide")
                    if again == "start.json deleted":
                        os.remove(os.path.join(self.p, ".rulestop", "start.json"))
                    self.put(".rulestop/packs.json", broken)
                    r = self.run_py("start.py", "--what", "a shop", "--decide")
                    self.assertEqual(self.body(".rulestop/packs.json"), broken, r.stdout)
                    self.assertIn("packs.json", r.stdout)
                    self.assertNotIn("Traceback", r.stderr)

    def test_a_pack_the_person_switched_on_themselves_stays_as_it_is_on_every_run(self):
        self.put(".rulestop/packs.json", json.dumps({"handover": {"on": True, "mode": "watch"}}))
        for run in range(3):
            self.start("--what", "a shop", "--decide")
            self.assertEqual(self.now()["handover"], {"on": True, "mode": "watch"}, run)
        os.remove(os.path.join(self.p, ".rulestop", "start.json"))
        self.start("--what", "a shop", "--decide")
        self.assertEqual(self.now()["handover"], {"on": True, "mode": "watch"})

    def test_a_second_run_changes_nothing(self):
        self.older()
        self.start("--what", "a shop", "--decide")
        was = self.body(".rulestop/packs.json")
        out = self.start("--what", "a shop", "--decide")
        self.assertEqual(self.body(".rulestop/packs.json"), was)
        self.assertIn("Nothing was changed", out)

    def test_with_no_decisions_file_it_says_one_is_needed(self):
        self.older()
        os.remove(os.path.join(self.p, "DECISIONS.md"))
        self.assertIn("make DECISIONS.md", self.start("--what", "a shop", "--decide"))

    def said(self, session, text):
        """What the end of an answer is sent back with, after the person typed `text`."""
        path = os.path.join(self.p, ".rulestop", session + ".jsonl")
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
        self.put(".rulestop/%s.jsonl" % session, json.dumps({"type": "user", "timestamp": now,
                                                             "message": {"role": "user", "content": text}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": "Stop", "session_id": session, "cwd": self.p, "transcript_path": path,
             "last_assistant_message": "Fine."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_what_start_sets_up_says_back_a_decision_and_stops_no_ordinary_answer(self):
        self.start("--what", "a shop", "--decide")
        wrong = [w for n, w in enumerate(ORDINARY) if "handover/decision" in self.said("o%d" % n, w)]
        self.assertGreaterEqual(len(ORDINARY), 20)
        self.assertEqual(wrong, [], "%d wrong stops of %d" % (len(wrong), len(ORDINARY)))
        self.assertIn('"decision": "block"', self.said("d", "Let's go with Stripe for payments."))


# what a person types that is no decision
ORDINARY = (
    "Morning! How are you?", "Thanks, that looks great.", "ok go ahead", "yes do it", "let's go", "let's do it",
    "let's see what happens", "let's keep going", "Should we use Postgres?", "What if we go with the blue one?",
    "maybe we'll use Postgres, not sure", "Fix the header.", "Can you use the debugger?", "We use git here.",
    "Let's call it a day.", "Let's keep it short.", "We'll keep you posted.", "Let's keep an eye on it.",
    "Let's use common sense.", "Go with your gut.", "I've decided I need a coffee.", "We'll drop off the package at 3.",
    "What did we change today?", "Run the tests again.")


if __name__ == "__main__":
    unittest.main()
