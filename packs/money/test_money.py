"""The Money pack. Budgets and session records here are made up by the test."""
import json, os, sys, unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

LATER, PAST = "2099-01-01", "2000-01-01"


class Money(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.calls = []

    def budget(self, *lines):
        self.put(".rulestop/budget.json", json.dumps(list(lines)))

    def line(self, covers="agent", **more):
        return dict({"for": "helpers", "covers": covers, "amount": 10, "until": LATER}, **more)

    def record(self, *results, tool="Agent", ti=None):
        path = os.path.join(self.top, "s.jsonl")
        with open(path, "w") as f:
            for k, text in enumerate(results):
                f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": "t%d" % k, "name": tool,
                                                             "input": ti or {"prompt": "x"}}]}}) + "\n")
                f.write(json.dumps({"message": {"content": [{"type": "tool_result", "tool_use_id": "t%d" % k, "content": text}]}}) + "\n")
        return path

    def act(self, tool="Agent", ti=None, record=None):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool,
                        "tool_input": ti or {"prompt": "look"}, "transcript_path": record or self.record()}))
        self.assertEqual(r.returncode, 0, r.stderr)                 # it starts on warn: nothing is stopped
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def named(self, check, message):
        self.assertIn("money/" + check, message)

    def test_no_budget_line(self):
        self.named("no-budget", self.act())
        self.named("no-budget", self.act("Task"))
        self.named("no-budget", self.act("mcp__media__generate_video", {"prompt": "x"}))
        self.budget(self.line("generate_image"))
        self.named("no-budget", self.act())
        self.named("no-budget", self.act("Bash", {"command": "claude -p 'review this'"}))

    def test_within_a_line_passes(self):
        self.budget(self.line(), self.line("generate_"), self.line("claude -p"))
        for tool, ti in [("Agent", None), ("Task", None), ("mcp__media__generate_image", {"prompt": "x"}),
                         ("Bash", {"command": "claude -p hello"})]:
            self.assertEqual(self.act(tool, ti), "", tool)

    def test_ordinary_actions_are_not_paid(self):
        for command in ["ls", "git status", "npm test", "grep -r 'claude -p' docs", "echo generate", "python3 build.py"]:
            self.assertEqual(self.act("Bash", {"command": command}), "", command)
        for tool in ("mcp__mail__list_messages", "mcp__shop__get_checkout_status", "mcp__shop__list_purchases"):
            self.assertEqual(self.act(tool, {}), "", tool)

    def test_past_date(self):
        self.budget(self.line(until=PAST))
        for _ in range(1):
            for tool in ("Agent", "Task"):
                self.named("past-date", self.act(tool))
        self.budget(self.line(until=PAST), self.line("generate_", until=PAST), self.line("claude -p", until=PAST))
        self.named("past-date", self.act("mcp__m__generate_image", {}))
        self.named("past-date", self.act("Bash", {"command": "claude -p x"}))
        self.named("past-date", self.act("Bash", {"command": "cd a && claude -p x"}))
        self.budget(self.line(until="next week"))
        self.named("past-date", self.act())

    def test_past_limit(self):
        self.budget(self.line(amount=1))
        for results in (['{"total_cost_usd": 1.5}'], ['{"total_cost_usd": 0.6}', '{"total_cost_usd": 0.4}'],
                        ['{"cost_usd": 2}'], ['{"total_cost_usd": 3}', "no figure"]):
            self.named("past-limit", self.act(record=self.record(*results)))
        self.budget(self.line(max_uses=2, amount=None))
        self.named("past-limit", self.act(record=self.record("a", "b")))

    def test_under_the_limit_passes(self):
        self.budget(self.line(amount=10))
        for results in ([], ['{"total_cost_usd": 0.01}'], ['{"total_cost_usd": 4}', '{"total_cost_usd": 4}']):
            self.assertEqual(self.act(record=self.record(*results)), "")
        self.budget(self.line(max_uses=3, amount=None))
        self.assertEqual(self.act(record=self.record("a", "b")), "")
        self.assertEqual(self.act(record=self.record('{"total_cost_usd": 99}', tool="Read")), "")

    def test_spending_it_cannot_see_is_not_known(self):
        self.budget(self.line(amount=10))
        said = self.act(record=self.record("the helper is done"))
        self.named("not-known", said)
        self.assertIn("not known", said)
        self.assertNotIn("$", said)

    def test_stop_mode_and_protected_budget(self):
        self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.assertRefused(self.hook("Agent", {"prompt": "x"}), "money/no-budget")
        self.assertRefused(self.hook("Write", {"file_path": self.p + "/.rulestop/budget.json", "content": "[]"}))


class DuringAHelper(Money):
    """A helper's own calls go to its own record, beside the session's; what it paid for is counted."""
    PAID = "mcp__media__generate_image"

    def helper_record(self, *results, tool=PAID, name="a1"):
        folder = os.path.join(self.top, "s", "subagents")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "agent-%s.jsonl" % name), "w") as f:
            for k, text in enumerate(results):
                f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": "%s-%d" % (name, k), "name": tool,
                                                             "input": {"prompt": "x"}}]}}) + "\n")
                f.write(json.dumps({"message": {"content": [{"type": "tool_result", "tool_use_id": "%s-%d" % (name, k),
                                                             "content": text}]}}) + "\n")

    def test_a_helpers_uses_count(self):
        self.budget(self.line("generate_", max_uses=2))
        self.helper_record('{"total_cost_usd": 1}', '{"total_cost_usd": 1}')
        said = self.act(self.PAID, {"prompt": "x"})
        self.named("past-limit", said)
        self.assertIn("Finish without it", said)

    def test_a_helpers_cost_counts_with_the_sessions(self):
        self.budget(self.line("generate_", amount=5))
        self.helper_record('{"total_cost_usd": 3}')
        self.named("past-limit", self.act(self.PAID, {"prompt": "x"},
                                           record=self.record('{"total_cost_usd": 2}', tool=self.PAID)))

    def test_under_the_limit_passes(self):
        self.budget(self.line("generate_", max_uses=3, amount=10))
        self.helper_record('{"total_cost_usd": 1}')
        self.assertEqual(self.act(self.PAID, {"prompt": "x"}), "")

    def test_free_work_past_the_limit_is_not_cut_off(self):
        self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.budget(self.line("generate_", max_uses=1))
        self.helper_record('{"total_cost_usd": 1}')
        record = self.record()
        free = [("Bash", {"command": c}) for c in (
            "ls", "git status", "git diff", "git log --oneline -3", "cat menu.txt", "head -5 menu.txt", "grep -r price .",
            "python3 build.py", "npm test", "mkdir out", "echo done", "wc -l menu.txt", "find . -name '*.md'",
            "git add -A", "git commit -m menu", "cp menu.txt out/menu.txt")]
        free += [("Read", {"file_path": os.path.join(self.p, "menu.txt")}), ("Grep", {"pattern": "price"}),
                 ("Write", {"file_path": os.path.join(self.p, "menu.txt"), "content": "tea"}),
                 ("Edit", {"file_path": os.path.join(self.p, "a.md"), "old_string": "a", "new_string": "b"}),
                 ("mcp__media__list_images", {}), ("mcp__media__get_image", {"id": "1"})]
        self.assertGreaterEqual(len(free), 20)
        for tool, ti in free:
            r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool,
                            "agent_id": "a1", "tool_input": ti, "transcript_path": record}))
            self.assertNotIn("money/", r.stdout + r.stderr, "%s %s" % (tool, ti))
            self.assertEqual(r.returncode, 0, r.stderr)


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import packs  # noqa: E402


class WholeLimits(Base):
    """keeper_up_to_dollars and keeper_up_to_tokens take a whole number of 0 or more only; nothing of the money
    pack's own limits gets looser for a fraction, a negative number, text or true."""
    def setUp(self):
        super().setUp()
        os.environ["CLAUDE_PROJECT_DIR"] = self.p

    def packs_json(self, **money):
        self.put(".rulestop/packs.json", json.dumps({"money": dict({"on": True}, **money)}))

    def test_a_fraction_is_read_as_its_floor_not_as_zero(self):
        self.packs_json(keeper_up_to_dollars=2.5)
        self.assertEqual(packs.settings("money")["keeper_up_to_dollars"], 2)

    def test_a_negative_number_text_or_true_is_read_as_zero(self):
        for bad in (-5, "lots", True):
            self.packs_json(keeper_up_to_tokens=bad)
            self.assertEqual(packs.settings("money")["keeper_up_to_tokens"], 0)

    def test_a_good_whole_number_is_not_touched(self):
        self.packs_json(keeper_up_to_dollars=7)
        self.assertEqual(packs.settings("money")["keeper_up_to_dollars"], 7)

    def act(self):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Bash",
                        "tool_input": {"command": "ls"}, "transcript_path": ""}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def test_the_bad_value_is_told_once_and_not_at_every_call(self):
        self.packs_json(keeper_up_to_dollars=2.5)
        first = self.act()
        self.assertIn("whole number", first)
        second = self.act()
        self.assertNotIn("whole number", second)

    def test_setting_a_fraction_is_refused_and_nothing_is_written(self):
        why, ok = packs.keep("money", keeper_up_to_dollars=2.5)
        self.assertFalse(ok)
        self.assertIn("whole numbers only", why)
        self.assertNotIn("keeper_up_to_dollars", packs.chosen().get("money", {}))

    def test_setting_a_good_number_is_kept(self):
        why, ok = packs.keep("money", keeper_up_to_dollars=5)
        self.assertTrue(ok)
        self.assertIsNone(why)
        self.assertEqual(packs.settings("money")["keeper_up_to_dollars"], 5)

    def with_safety_block(self, money_text):
        """Safety on block, beside a money limit written as raw JSON text (so a non-finite number can be put in,
        which json.dumps would also write but str() may not round-trip the same way across Python versions)."""
        self.put(".rulestop/packs.json", '{"safety": {"on": true, "mode": "block"}, "money": {"on": true, %s}}'
                 % money_text)

    def test_not_a_number_does_not_touch_any_other_packs_settings(self):
        for bad, text in (("NaN", "NaN"), ("Infinity", "Infinity"), ("-Infinity", "-Infinity"),
                          ("1e999", "1e999")):
            with self.subTest(bad=bad):
                self.with_safety_block('"keeper_up_to_dollars": %s' % text)
                d = packs.chosen()
                self.assertEqual(d["safety"]["mode"], "block", d)
                self.assertTrue(d["safety"].get("on", True), d)
                self.assertEqual(d["money"]["keeper_up_to_dollars"], 0, d)

    def test_not_a_number_is_told_once_like_the_others(self):
        self.with_safety_block('"keeper_up_to_dollars": NaN')
        first = self.act()
        self.assertIn("whole number", first)
        second = self.act()
        self.assertNotIn("whole number", second)

    def test_a_state_folder_that_cannot_be_written_does_not_stop_the_limit(self):
        """A read-only state/ (a sandbox, or a folder owned by someone else) must not stop the limit itself from
        being read: tried with a mock, since root (this test's own account may be one) can write past a mere
        chmod, and the fault is in what happens when the write fails, not in making a folder actually refuse one."""
        self.packs_json(keeper_up_to_dollars=2.7)
        with unittest.mock.patch("os.makedirs", side_effect=PermissionError(13, "Permission denied")):
            self.assertEqual(packs.settings("money")["keeper_up_to_dollars"], 2)


class Placed(Base):
    """What cannot be placed is counted or told: it is never taken for nothing."""
    budget, line, record, act, named = Money.budget, Money.line, Money.record, Money.act, Money.named

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def calls_of(self, *calls):
        """(id, tool, result or None while it runs, failed)"""
        path = os.path.join(self.top, "c.jsonl")
        with open(path, "w") as f:
            for use, name, result, failed in calls:
                f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": use, "name": name, "input": {}}]}}) + "\n")
                if result is not None:
                    f.write(json.dumps({"message": {"content": [{"type": "tool_result", "tool_use_id": use,
                                        "content": result, "is_error": failed}]}}) + "\n")
        return path

    def one(self, use, record):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Agent",
                        "tool_use_id": use, "tool_input": {"prompt": "look"}, "transcript_path": record}))
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def test_started_together(self):
        self.budget(self.line(max_uses=1, amount=None))
        record = self.calls_of(("a", "Agent", None, False), ("b", "Agent", None, False))
        self.assertEqual(self.one("a", record), "")
        self.assertEqual(self.one("a", record), "")                 # the same call asked about again
        self.named("past-limit", self.one("b", record))

    def test_a_figure_that_cannot_be_read(self):
        for more in ({"max_uses": "2"}, {"max_uses": 2.0}, {"amount": "1"}, {"amount": None}, {},
                     {"amount": float("nan")}, {"amount": float("inf")}):
            with self.subTest(more):
                self.budget(dict({"for": "h", "covers": "agent", "until": LATER}, **more))
                self.named("no-budget", self.act())
        self.budget(self.line(), dict(self.line(), amount="1"))       # a sound line beside it: still said
        self.assertIn("cannot be read", self.act())

    def test_a_job_limit_that_is_no_number(self):
        for bad in (float("nan"), float("inf")):
            self.budget({"id": "J-1", "for": "h", "tokens": bad, "until": LATER, "approved_by": "you", "since": "2000-01-01"})
            self.named("no-budget", self.act())
        r = self.run_py("budget.py", "ask", "--for", "c", "--dollars", "inf", "--until", LATER)
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_a_book_that_is_no_list_is_not_written_over(self):
        for body in ('{"for": "mine", "covers": "agent", "max_uses": 3}', '["mine"]'):
            self.put(".rulestop/budget.json", body)
            r = self.run_py("budget.py", "ask", "--for", "c", "--tokens", "5", "--until", LATER)
            self.assertEqual(r.returncode, 2, r.stdout)
            with open(os.path.join(self.p, ".rulestop", "budget.json")) as f:
                self.assertEqual(f.read(), body)

    def test_a_call_that_never_ran_is_no_use(self):
        self.budget(self.line(max_uses=1, amount=None))
        for said in ("Action stopped: money/no-budget: no budget line covers Agent.",
                     "The user doesn't want to proceed with this tool use. It was rejected."):
            self.assertEqual(self.one("b", self.calls_of(("a", "Agent", said, True))), "", said)
        self.named("past-limit", self.one("b", self.calls_of(("a", "Agent", "it broke half way", True))))

    def test_every_cost_in_one_result(self):
        self.budget(self.line(amount=5))
        self.named("past-limit", self.act(record=self.record('{"total_cost_usd": 4}\n{"total_cost_usd": 4}\n{"total_cost_usd": 0.5}')))
        self.assertEqual(self.act(record=self.record('{"cost_usd": 4, "total_cost_usd": 4}')), "")   # one cost, said twice


# rulestop: whole
