"""A past use is judged by what its job was when it was used, not by what it is now. All figures are made up."""
import datetime, glob, json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "scripts")]
from test_usage import Records, message

NOW = lambda days=0: datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days)
DAY = lambda days: NOW(days).astimezone().date().isoformat()
FAR = "2099-01-01"


def own_checks():
    """This pack's checks.py by its path: in the one test run every pack has a module named checks."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("money_checks", os.path.join(os.path.dirname(__file__), "checks.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Base_(Records):
    limits = (10_000_000, 100_000)

    def setUp(self):
        super().setUp()
        self.n = 0
        for i, limit in enumerate(self.limits, 1):
            self.budget("ask", "--for", "job %d" % i, "--tokens", str(limit), "--until", FAR)
            self.budget("approve", "J-%d" % i)
        for i in range(1, len(self.limits) + 1):
            self.change(i, since=NOW(-10).isoformat())

    def change(self, number, **terms):
        book = self.jobs()
        for k, v in terms.items():
            book[number - 1].pop(k, None) if v is None else book[number - 1].update({k: v})
        self.put(".rulestop/budget.json", json.dumps(book))

    def helper(self, order, out, t=None):
        self.n += 1
        s = (t or NOW(-5)).isoformat()
        said = message("h%d" % self.n, out=out)
        said["timestamp"] = s
        first = {"type": "user", "timestamp": s, "message": {"role": "user", "content": order}}
        self.session("s", first, said, helper="h%d" % self.n)

    def used(self):
        code, said = self.budget()
        self.assertEqual(code, 0, said)
        return [int(r.split(" | ")[2].split()[0].replace("not", "0").replace(",", "")) for r in said.split("\n") if r.startswith("J-")]


class AsUsed(Base_):
    def test_closing_at_once_leaves_the_other_job_alone(self):
        for k in range(3):                                       # the second of the close can be the second of the use
            self.helper("J-1: go", 1000, NOW())
        self.budget("close", "J-1")
        self.assertEqual(self.used()[1], 0)

    def test_use_after_a_close_still_counts(self):
        self.helper("J-2: go", 1)
        self.budget("close", "J-1")
        self.helper("J-1: go", 500, NOW(0.001))
        self.assertEqual(self.used()[1], 501)

    def test_date_moved_before_a_use(self):
        self.helper("J-1: go", 5_000_000)
        self.assertEqual(self.used(), [5_000_000, 0])
        self.change(1, until=DAY(-7))
        self.assertEqual(self.used()[1], 0)

    def test_date_extended_after_it_passed(self):
        self.change(1, until=DAY(-7))
        self.used()                                              # looked at, as at every helper start
        self.helper("J-1: go", 500, NOW())                       # used when J-1 was past its date
        self.assertEqual(self.used()[1], 500)
        self.change(1, until=FAR)
        self.assertEqual(self.used()[1], 500)

    def test_limit_lowered_later(self):
        self.helper("J-1: go", 5_000_000)
        self.assertEqual(self.used()[1], 0)
        self.change(1, tokens=1000)
        self.assertEqual(self.used()[1], 0)

    def test_limit_raised_by_hand_later(self):
        self.change(1, tokens=1000)
        self.used()
        self.helper("J-1: go", 5000, NOW())                      # no room when it was used
        self.assertEqual(self.used()[1], 5000)
        self.change(1, tokens=10_000_000)
        self.assertEqual(self.used()[1], 5000)

    def test_second_round_started_later(self):
        self.change(1, tokens=1000, fixes=9000, fixes_approved=9000)
        self.used()
        self.helper("J-1: go", 5000, NOW())
        self.assertEqual(self.used()[1], 5000)
        self.budget("fixes", "J-1")
        self.assertEqual(self.used()[1], 5000)

    def test_second_round_of_a_book_never_looked_at_before(self):
        self.change(1, tokens=10_000, fixes=0, fixes_approved=9000, fixes_started=NOW(-1).isoformat())
        for kept in glob.glob(os.path.join(self.p, ".rulestop", "state", "money-terms*")):
            os.remove(kept)
        self.helper("J-1: go", 5000)
        self.assertEqual(self.used()[1], 5000)

    def test_closed_and_opened_again(self):
        self.change(1, closed=NOW(-7).isoformat(), used=0)
        self.used()
        self.helper("J-1: go", 500, NOW())                       # used while J-1 was closed
        self.assertEqual(self.used()[1], 500)
        self.change(1, closed=None, used=None)
        self.assertEqual(self.used(), [500, 500])

    def test_covers_changed_later(self):
        self.helper("J-1: go", 500)
        self.assertEqual(self.used()[1], 0)
        self.change(1, covers="generate_image")
        self.assertEqual(self.used()[1], 0)


class Ordinary(Base_):
    limits = (10_000, 10_000, 10_000)

    def test_each_helper_under_its_own_job(self):
        for i, out in ((1, 100), (2, 200), (3, 300)):
            self.helper("J-%d: go" % i, out)
        self.assertEqual(self.used(), [100, 200, 300])

    def test_two_helpers_of_one_job(self):
        self.helper("J-2: a", 100)
        self.helper("J-2: b", 100, NOW(-4))
        self.assertEqual(self.used(), [0, 200, 0])

    def test_unnamed_counts_to_all(self):
        self.helper("Compare the menus.", 50)
        self.assertEqual(self.used(), [50, 50, 50])

    def test_two_names_count_to_all(self):
        self.helper("Compare J-1 and J-2.", 50)
        self.assertEqual(self.used(), [50, 50, 50])

    def test_main_session_counts_to_all(self):
        said = message("main", out=70)
        said["timestamp"] = NOW(-5).isoformat()
        self.session("s", said)
        self.assertEqual(self.used(), [70, 70, 70])

    def test_close_one_then_another(self):
        self.helper("J-1: go", 100)
        self.helper("J-2: go", 200)
        self.budget("close", "J-1")
        self.budget("close", "J-2")
        self.assertEqual(self.used(), [100, 200, 0])

    def test_job_approved_after_a_close(self):
        self.helper("J-1: go", 100)
        self.budget("close", "J-1")
        self.budget("ask", "--for", "more", "--tokens", "9000", "--until", FAR)
        self.budget("approve", "J-4")
        self.assertEqual(self.used()[3], 0)

    def test_past_date_of_one_takes_nothing_from_others(self):
        self.helper("J-1: go", 100)
        self.used()
        self.change(1, until=DAY(-2))
        self.assertEqual(self.used(), [100, 0, 0])

    def test_no_room_counts_to_all(self):
        self.helper("J-1: go", 20_000)
        self.assertEqual(self.used(), [20_000, 20_000, 20_000])

    def test_a_yes_given_later_changes_no_earlier_room(self):
        self.change(2, since=NOW(-3).isoformat())
        self.helper("J-2: x", 10_000)                            # J-2 had no yes then, so it used J-1's room
        self.helper("J-1: y", 500, NOW(-4))
        self.assertEqual(self.used()[2], 10_500)

    def test_looking_twice_says_the_same(self):
        self.helper("J-3: go", 300)
        self.assertEqual(self.used(), self.used())


class Refused(unittest.TestCase):
    def test_answers_of_a_call_that_never_ran(self):
        checks = own_checks()
        for said in ("Permission to use Agent has been denied.",
                     "Permission to use Bash with command claude -p hi has been denied.",
                     "Permission for this action has been denied by the Claude Code auto mode classifier. Reason: x",
                     "Permission for this action was denied by the Claude Code auto mode classifier.",
                     "PreToolUse:Agent hook error: [python3 other.py]: not now",
                     "<tool_use_error>Agent type 'helpr' not found. Available agents: claude</tool_use_error>",
                     "Agent type 'helpr' not found. Available agents: claude"):
            with self.subTest(said):
                self.assertTrue(checks.never_ran({"is_error": True, "content": said}))
                self.assertFalse(checks.never_ran({"content": said}))

    def test_a_call_that_ran_and_failed_is_a_use(self):
        checks = own_checks()
        for said in ("Exit code 1\nPermission to use it has been denied.", "The helper failed: permission denied.",
                     "API Error: overloaded", "[Request interrupted by user for tool use]"):
            with self.subTest(said):
                self.assertFalse(checks.never_ran({"is_error": True, "content": said}))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
