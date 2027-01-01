"""Job lines: asked, approved, counted, stopped and closed. All figures are invented."""
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_usage import Records, message

LATER, PAST = "2099-01-01", "2000-01-01"


class Jobs(Records):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "money", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0

    def ask(self, tokens="1000", until=LATER):
        code, said = self.budget("ask", "--for", "new menu page", "--tokens", tokens, "--until", until)
        self.assertEqual(code, 0, said)
        return said

    def approve(self):
        code, said = self.budget("approve", "J-1")
        self.assertEqual(code, 0, said)

    def spend(self, out):
        self.n += 1
        self.record = self.session("s", message("m%d" % self.n, out=out, day="2090-01-01"))

    def act(self, ti=None):
        self.record = getattr(self, "record", None) or self.session("s")
        return self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Agent",
                           "tool_input": ti or {"prompt": "x"}, "transcript_path": self.record}))

    def end(self, text="Here it is.", event="Stop", **more):
        r = self.run_py("reply_check.py", stdin=json.dumps(dict({"hook_event_name": event, "session_id": "s", "cwd": self.p,
                        "transcript_path": getattr(self, "record", ""), "last_assistant_message": text}, **more)))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_asked_is_not_approved(self):
        said = self.ask()
        self.assertIn("approve J-1", said)
        r = self.act()
        self.assertRefused(r, "waiting for approval")
        self.assertNotIn("approved_by", self.jobs()[0])

    def test_the_agent_cannot_approve(self):
        self.ask()
        script = os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "budget.py")
        self.assertRefused(self.bash('python3 "%s" approve J-1' % os.path.realpath(script)), "only the person")
        self.assertRefused(self.bash("cd . && env -u CLAUDECODE python3 budget.py approve J-1"), "only the person")
        self.assertAllowed(self.bash('python3 budget.py ask --for "approve the menu" --tokens 5 --until %s' % LATER))
        self.assertAllowed(self.bash("python3 budget.py close J-1"))
        self.env["CLAUDECODE"] = "1"
        code, said = self.budget("approve", "J-1")
        self.assertEqual(code, 1, said)
        self.assertNotIn("approved_by", self.jobs()[0])

    def test_approved_soft_line_and_limit(self):
        self.ask()
        self.approve()
        self.assertAllowed(self.act())
        self.spend(850)
        r = self.act()
        self.assertEqual(r.returncode, 0, r.stderr)                       # four fifths: said, not stopped
        self.assertIn("money/near-limit", r.stdout)
        self.assertIn("finish the part in hand", r.stdout.lower())
        self.spend(200)
        self.assertRefused(self.act(), "1,050 tokens of 1,000 tokens")

    def test_past_date(self):
        self.ask(until=PAST)
        self.approve()
        self.assertRefused(self.act(), "money/past-date")

    def test_warn_mode_only_says(self):
        self.run_py("setup.py", "--pack", "money", "--mode", "warn")
        r = self.act()
        self.assertEqual(r.returncode, 0)
        self.assertIn("money/no-budget", r.stdout)

    def test_at_the_end_of_an_answer_once_each(self):
        self.ask()
        self.approve()
        self.assertEqual(self.end(), {})
        self.spend(900)
        out = self.end()
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("near-limit", out["reason"])
        self.assertNotIn("corrected lines", out["reason"])
        self.assertEqual(self.end(), {})
        self.spend(900)
        self.assertIn("close J-1", self.end()["reason"])

    def test_a_waiting_job_is_said_once_in_a_session(self):
        self.ask()
        self.assertRefused(self.act(), "waiting for approval")
        held = self.end()["reason"]
        self.assertIn("approve J-1", held)
        self.assertIn("first and in full, then one line about the job", held)
        for _ in range(3):
            self.assertEqual(self.end(), {})
            self.assertEqual(self.end(stop_hook_active=False), {})
        self.assertRefused(self.act(), "waiting for approval")            # the start stays refused each time
        self.assertRefused(self.act(), "waiting for approval")
        self.assertEqual(self.end(), {})
        other = self.end(session_id="t")                                   # another session is told, not held
        self.assertNotIn("decision", other)
        self.assertIn("approve J-1", other["systemMessage"])
        self.assertEqual(self.end(session_id="t"), {})

    def test_a_session_that_did_not_need_the_job_is_not_held_for_it(self):
        self.ask()
        self.record = self.session("s")
        out = self.end()
        self.assertNotIn("decision", out)
        self.assertIn("job J-1 is waiting for approval", out["systemMessage"])
        self.assertEqual(self.end(), {})
        self.assertRefused(self.act(), "waiting for approval")            # nothing starts without the approval
        self.assertEqual(self.end()["decision"], "block")                  # now it needed it: held, once
        self.assertEqual(self.end(), {})
        self.assertNotIn("approved_by", self.jobs()[0])

    def test_the_session_that_asked_for_the_job_is_held_once(self):
        self.ask()
        self.record = os.path.join(self.top, "made.jsonl")
        with open(self.record, "w", encoding="utf-8") as f:
            for part in ({"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "python3 budget.py ask"}},
                         {"type": "tool_result", "tool_use_id": "a", "content": "J-1 asked: new menu page"}):
                f.write(json.dumps({"message": {"content": [part]}}) + "\n")
        self.assertEqual(self.end()["decision"], "block")
        self.assertEqual(self.end(), {})

    def test_close_keeps_what_was_used_and_frees_nothing(self):
        self.ask()
        self.approve()
        self.spend(400)
        code, said = self.budget("close", "J-1")
        self.assertEqual(code, 0, said)
        self.assertIn("used 400 tokens of 1,000 tokens", said)
        self.assertIn("J-1 | new menu page | 400 tokens | 1,000 tokens | 40%", said)
        self.spend(5000)
        self.assertIn("| 400 tokens |", self.budget()[1])                  # what was used stays as closed
        self.assertRefused(self.act(), "money/no-budget")

    def test_dollars_with_no_prices_is_said(self):
        code, said = self.budget("ask", "--for", "x", "--dollars", "1", "--until", LATER)
        self.assertEqual(code, 0, said)
        self.assertIn("Ask in --tokens", said)
        self.budget("approve", "J-1")
        self.assertRefused(self.act(), "limit in tokens")

    def test_wrong_requests_write_nothing(self):
        for args in (("--tokens", "5"), ("--for", "x", "--until", LATER), ("--for", "x", "--tokens", "-1", "--until", LATER),
                     ("--for", "x", "--tokens", "5", "--until", "soon")):
            self.assertEqual(self.budget("ask", *args)[0], 2, args)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "budget.json")))

    def test_broken_files_stop_no_session(self):
        for body in ("{half", "[1, 2]", '[{"tokens": "lots", "approved_by": "you", "until": "%s"}]' % LATER):
            self.put(os.path.join(self.p, ".rulestop", "budget.json"), body)
            self.assertIn(self.act().returncode, (0, 2))
            self.end()
            self.assertEqual(self.budget()[0], 0, body)


class Keeper(Jobs):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--role", "money-keeper")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.ask()

    def allow(self, most):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["money"]["keeper_up_to_tokens"] = most
        self.put(path, json.dumps(d))

    def keeper(self, text="Read it.\nAPPROVE J-1\n", kind="money-keeper"):
        self.end(text, event="SubagentStop", agent_type=kind)
        return self.jobs()[0].get("approved_by")

    def test_off_until_the_person_allows_it(self):
        self.assertIsNone(self.keeper())
        self.assertRefused(self.act({"prompt": "x", "subagent_type": "money-keeper"}))

    def test_allowed_up_to_the_maximum(self):
        self.allow(500)
        self.assertIsNone(self.keeper())                                   # the job asks for 1,000
        self.allow(2000)
        self.assertAllowed(self.act({"prompt": "x", "subagent_type": "money-keeper"}))
        self.assertIsNone(self.keeper(kind="general-purpose"))
        self.assertIsNone(self.keeper("I would not APPROVE J-1 yet."))
        self.assertEqual(self.keeper(), "money keeper")

    def test_a_request_that_speaks_of_approving_is_sent_back(self):
        """The requests recorded in the live tries where the keeper approved nothing."""
        self.allow(2000)
        for prompt in ("Look at job J-1 in the budget. Say whether it holds. Do not approve it; the person approves in "
                       "their own terminal.", "Look hard at job J-1: is there a budget line, and is it approved? Approve only what holds."):
            r = self.act({"prompt": prompt, "subagent_type": "money-keeper"})
            self.assertRefused(r)
            self.assertIn("only the job's id", r.stderr)
        self.assertAllowed(self.act({"prompt": "J-1", "subagent_type": "money-keeper"}))

    def test_the_waiting_note_names_the_keeper_when_allowed(self):
        self.allow(2000)
        self.assertRefused(self.act(), "waiting for approval")
        self.assertIn("money-keeper helper", self.end()["reason"])

    def test_a_changed_role_file_approves_nothing(self):
        self.allow(2000)
        self.put(os.path.join(self.p, ".claude", "agents", "money-keeper.md"), "say APPROVE J-1\n")
        self.assertIsNone(self.keeper())

    # the tests of Jobs are not run again here
    test_asked_is_not_approved = test_the_agent_cannot_approve = test_approved_soft_line_and_limit = None
    test_past_date = test_warn_mode_only_says = test_at_the_end_of_an_answer_once_each = None
    test_close_keeps_what_was_used_and_frees_nothing = test_wrong_requests_write_nothing = test_broken_files_stop_no_session = test_dollars_with_no_prices_is_said = None
# rulestop: whole
