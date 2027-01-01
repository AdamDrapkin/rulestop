"""Every money figure in an answer says how it is paid. Off until the person switches it on. All figures are made up."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

BARE = (
    "The run cost $4.20.", "That came to 12 dollars.", "I spent about €30 on it.", "It used USD 7.50 so far.",
    "The helper took 0.80 USD.", "Three calls at £2 each.", "It costs 40 cents a page.", "Done. Cost: $1,250.00",
    "- images: $3\n- video: $9", "| job | cost |\n|---|---|\n| J-1 | $4 |", "The plan is to spend $40.", "It is about $2k.",
    "J-1 cost $4, from the plan's allowance. The images cost $9.", "The bill is ~$15/month.",
    "The model run was $3.\n\nThe tests are real and pass.", "It will take 5 euros.")
SAID = (
    "The run cost $4.20 in real dollars.", "That was $12 of the plan's allowance.", "It used $7.50, covered by your plan.",
    "The images cost $3, charged to your card.", "€30, out of pocket.", "About $4, paid from your subscription.",
    "All figures here are the plan's allowance, not real dollars.\n\nJ-1: $4\n\nJ-2: $9",
    "Paid in real money:\n- images: $3\n- video: $9", "| job | cost (plan's allowance) |\n|---|---|\n| J-1 | $4 |",
    "It says $4; whether that is plan's allowance or real dollars is not known.",
    "| job | cost | paid |\n|---|---|---|\n| J-1 | $4 | real dollars |\n| J-2 | $9 | plan allowance |",
    "This is an API bill of $15 in real dollars a month.")
NO_FIGURE = (
    "Done. The menu page is ready.", "All 41 tests pass.", "The script takes `$1` as the file name.",
    "Run it like this:\n```bash\necho $5 $10\n```\nThat is all.", "I set $HOME and $PATH.", "J-1 used 90,991 tokens of 100,000 tokens.",
    "The page is 12 kB and loads in 40 ms.", "Your note says \"lunch is $12\", and I left it as it is.",
    "> the price is $9\n\nThat line is quoted from your file.", "There are 3 open questions.", "It costs nothing.",
    "The budget file has no line for this yet.", "I changed line 20 of prices.py.", "The regular expression ends in $.",
    "Version 2.50 is out.", "The percentage is 12.5%.", "I moved 5 files and 2 folders.", "Dollars are not shown without prices.",
    "The euro sign is missing from the font.", "Open http://localhost:8080 to see it.", "The cent key is not on this keyboard.",
    "Chapter 12 covers the dollar.")


class HowPaid(Base):
    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "money", "--mode", "stop")

    def on(self, value=True):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        self.assertIs(d["money"]["say_how_paid"], False)                   # how it starts
        d["money"]["say_how_paid"] = value
        self.put(path, json.dumps(d))

    def end(self, text, event="Stop", **more):
        r = self.run_py("reply_check.py", stdin=json.dumps(dict({"hook_event_name": event, "session_id": "s", "cwd": self.p,
                        "stop_hook_active": False, "last_assistant_message": text}, **more)))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_off_until_switched_on(self):
        self.assertEqual(self.end(BARE[0]), {})

    def test_bare_figures_are_sent_back(self):
        self.on()
        for text in BARE:
            out = self.end(text)
            self.assertEqual(out.get("decision"), "block", text)
            self.assertIn("money/how-paid", out["reason"])
            self.assertIn("plan's allowance", out["reason"])
            self.assertIn("real dollars", out["reason"])

    def test_ordinary_answers_pass(self):
        self.on()
        self.assertGreaterEqual(len(SAID + NO_FIGURE), 20)
        self.assertEqual([t for t in SAID + NO_FIGURE if self.end(t)], [])

    def test_sent_back_once(self):
        self.on()
        self.assertEqual(self.end(BARE[0])["decision"], "block")
        self.assertEqual(self.end(BARE[1], stop_hook_active=True), {})       # the second try goes, right or not
        self.assertEqual(self.end(BARE[0])["decision"], "block")             # the next answer is looked at again
        self.assertEqual(self.end(SAID[0], stop_hook_active=True), {})
        self.assertEqual(self.end(BARE[0])["decision"], "block")
        self.assertEqual(self.end(BARE[0], stop_hook_active=None), {})       # a tool that does not say which try it is

    def test_sent_back_by_another_check_first(self):
        self.on()
        self.assertEqual(self.end(BARE[0], stop_hook_active=True)["decision"], "block")
        self.assertEqual(self.end(BARE[0], stop_hook_active=True), {})

    def test_a_helpers_answer_is_not_held(self):
        self.on()
        self.assertEqual(self.end(BARE[0], event="SubagentStop"), {})

    def test_on_warn_it_is_only_said(self):
        self.run_py("setup.py", "--pack", "money", "--mode", "warn")
        self.on()
        for _ in range(2):
            out = self.end(BARE[0])
            self.assertNotIn("decision", out)
            self.assertIn("money/how-paid", out["systemMessage"])

    def test_a_wrong_value_does_not_switch_it_on(self):
        self.on("yes")
        self.assertEqual(self.end(BARE[0]), {})
# rulestop: whole
