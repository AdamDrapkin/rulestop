"""A decision the person typed and that is in no file is said back to the agent once, to be written down."""
import datetime, importlib.util, json, os, sys, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

# what a person types that is no decision
ORDINARY = (
    "Morning! How are you?", "Thanks, that looks great.", "ok go ahead", "yes do it", "let's go", "let's do it",
    "let's see what happens", "let's keep going", "Should we use Postgres?", "What if we go with the blue one?",
    "maybe we'll use Postgres, not sure", "If it fails, we'll use the old one.", "I think we will go with Stripe, maybe?",
    "Can you use the debugger?", "Fix the header.", "Use grep to find the function.", "We use git here.",
    "We are using Python 3.9 at the moment.", "He said: let's go with the blue one", "I'm thinking about whether we'll drop it",
    "let's use the logs to find out why", "> let's go with Postgres", "```\nlet's go with Postgres\n```",
    "<pasted_content id=\"1\">\nWe decided to drop Windows.\n</pasted_content id=\"1\">",
    "<system-reminder>from now on use tabs</system-reminder>",
    "<agent-message from=\"x\">we'll go with Postgres</agent-message>")
DECISIONS = ("Let's go with Postgres for the database.", "ok, we'll charge 40 dollars a month",
             "I've decided to drop Windows support.", "From now on the logo stays green.",
             "Go with the blue header.", "We will not ship on Fridays.", "Decision: the launch is in March.")

# talk that starts like a decision and decides nothing
SMALL_TALK = (
    "Let's call it a day.", "Ok, let's call it a night.", "Let's drop it.", "Let's drop the kids off first, back in an hour.",
    "Let's keep in touch.", "Let's keep it short.", "Let's skip the small talk.", "We'll use the time to chat.",
    "Let's use the bathroom before we start.", "From now on I'm going to bed earlier, lol.", "Go with God.",
    "Let's stick to the facts.", "Let's keep our fingers crossed.", "We'll keep you posted.", "Let's not use that tone.",
    "Let's skip to the end.", "Let's keep the momentum going.", "Let's drop by later.", "We'll ship it and see, ha.",
    "Let's switch to something else, how was your weekend.", "Let's remove all doubt and test it.", "Let's skip lunch today.",
    "Let's use common sense.", "Let's keep this between us.", "We'll call it even.", "Let's go with the flow.",
    "Let's keep an eye on it.", "We will not forget this.", "Let's skip ahead.", "Let's keep it simple.", "Let's keep calm.",
    "Let's use your best judgment.", "We'll use what we have.", "Let's remove the duplicates in that file.",
    "Go with your gut.", "I've decided I need a coffee.", "From now on I am a morning person, haha.",
    "Let's use Monday to catch up, no rush.", "From now on it's all downhill.", "We'll ship off at 5, bye!",
    "We've decided nothing yet.", "We'll drop off the package at 3.")
# choices a shop, an office and a software project make
MORE_DECISIONS = (
    "Let's use Stripe for payments.", "We'll go with the second option.", "Let's drop the free tier.",
    "We will not take orders after noon.", "Let's call it Maple.", "From now on invoices go out on Mondays.",
    "Let's switch to weekly delivery.", "We'll keep the old logo.", "Let's skip the signup form.",
    "We've decided to close on Sundays.", "Let's stick with the blue theme.", "We'll launch on 3 May.")


class Matcher(unittest.TestCase):
    def test_small_talk_and_real_choices(self):
        found = checks().decisions
        false = [w for w in SMALL_TALK + ORDINARY if found(w)]
        missed = [w for w in DECISIONS + MORE_DECISIONS if not found(w)]
        self.assertEqual((false, missed), ([], []))


def checks():
    top = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(top, os.pardir, os.pardir, "scripts"))
    spec = importlib.util.spec_from_file_location("handover_checks", os.path.join(top, "checks.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Decided(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "handover", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.put("DECISIONS.md", "# Decisions\n")
        os.utime(os.path.join(self.p, "DECISIONS.md"), (1_700_000_000,) * 2)
        self.setting(decisions_said_back=True)

    def setting(self, **values):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d["handover"].update(window_tokens=0, **values)
        self.put(path, json.dumps(d))

    def line(self, session, **entry):
        entry.setdefault("timestamp", datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"))
        with open(os.path.join(self.top, session + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def typed(self, text, session="s", **entry):
        self.line(session, type="user", message={"role": "user", "content": text}, **entry)

    def end(self, session="s", text="Done with that part.", **more):
        d = dict({"hook_event_name": "Stop", "session_id": session, "cwd": self.p, "last_assistant_message": text,
                  "transcript_path": os.path.join(self.top, session + ".jsonl")}, **more)
        r = self.run_py("reply_check.py", stdin=json.dumps(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "") if out.get("decision") == "block" else ""

    def test_it_is_said_back_once_with_the_words(self):
        for n, words in enumerate(DECISIONS):
            with self.subTest(words):
                s = "d%d" % n
                self.typed(words, s)
                said = self.end(s)
                self.assertIn("handover/decision", said)
                self.assertIn("DECISIONS.md", said)
                self.assertIn(words.split(", ")[-1].rstrip(".")[-20:], said)
                self.assertEqual(self.end(s), "")

    def test_what_is_no_decision(self):
        false = []
        for n, words in enumerate(ORDINARY):
            self.typed(words, "o%d" % n)
            if "handover/decision" in self.end("o%d" % n):
                false.append(words)
        self.assertEqual(false, [], "%d false stops of %d" % (len(false), len(ORDINARY)))

    def test_only_the_persons_own_typed_words(self):
        words = "Let's go with Postgres."
        self.line("a", type="assistant", message={"content": [{"type": "text", "text": words}]})
        self.line("a", type="user", message={"content": [{"type": "tool_result", "content": words}]}, toolUseResult=words)
        for flag in ("isMeta", "isSidechain", "isCompactSummary"):
            self.typed(words, "a", **{flag: True})
        self.typed(words, "a", origin={"kind": "task-notification"})
        self.assertEqual(self.end("a"), "")

    def test_one_that_is_written_down_passes(self):
        self.typed("Let's go with Postgres for the database.", "w")
        self.put("DECISIONS.md", "# Decisions\n- today: the database is Postgres. Said by: you.\n")
        self.assertEqual(self.end("w"), "")                    # the file was written after the words
        os.utime(os.path.join(self.p, "DECISIONS.md"), (1_700_000_000,) * 2)
        self.typed("Let's go with Postgres for the database.", "w2")
        self.put("DECISIONS.md", "# Decisions\n- go with Postgres for the database\n")
        os.utime(os.path.join(self.p, "DECISIONS.md"), (1_700_000_000,) * 2)
        self.assertEqual(self.end("w2"), "")                   # the words are there already

    def test_off_until_switched_on_and_without_a_decisions_file(self):
        self.typed("Let's go with Postgres.")
        self.setting(decisions_said_back=False)
        self.assertEqual(self.end(), "")
        self.setting(decisions_said_back=True)
        os.remove(os.path.join(self.p, "DECISIONS.md"))
        self.assertEqual(self.end(), "")

    def test_not_while_an_answer_is_being_redone(self):
        self.typed("Let's go with Postgres.")
        self.assertEqual(self.end(stop_hook_active=True), "")
        self.assertIn("handover/decision", self.end())


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
