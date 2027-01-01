"""The log of what went out: a message a connected tool was let through to send is in it, and in read-log's list.
Nothing is sent: the calls are only handed to the check. Addresses are examples."""
import json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_claims import Base, S  # noqa: E402

SEND = "mcp__mail__send_message"
HEAD = "Went out without a logged reason"


class SentLog(Base):
    def listed(self):
        r = self.run_py("report.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.split(HEAD)[1].split("\n\n")[0] if HEAD in r.stdout else ""

    def test_a_message_that_was_let_through_is_listed(self):
        self.run_py("setup.py")
        r = self.hook(SEND, {"to": "a@example.com", "body": "Plum tree is back on Friday."})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(SEND, self.listed())
        self.assertNotIn("Plum tree", self.log())

    def test_a_refused_message_and_a_draft_are_not(self):
        self.run_py("setup.py")
        self.assertRefused(self.hook(SEND, {"to": "a@example.com", "body": "The report is attached, please read it."}))
        self.hook("mcp__mail__create_draft", {"to": "a@example.com", "body": "Plum tree is back on Friday."})
        self.assertNotIn("mcp__mail__", self.listed())

    def sent(self):
        path = os.path.join(self.p, ".rulestop", "outreach-log.tsv")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()

    def outreach(self):
        self.run_py("setup.py")
        r = self.run_py("setup.py", "--pack", "outreach", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_message_another_check_stops_is_not_logged_and_an_earlier_one_stays(self):
        self.outreach()
        self.assertAllowed(self.hook(SEND, {"to": "b@example.com", "body": "Quince is in. Reply stop to opt out."}))
        before = self.sent()
        self.assertEqual(len(before), 1)
        self.put(os.path.join(".rulestop", "checks.json"), json.dumps(
            [{"name": "no-plum", "tool": SEND, "match": "Plum", "reason": "Not yet.", "fix": "Wait.", "mode": "block"}]))
        mail = {"to": "a@example.com", "body": "Plum tree is back. Reply stop to opt out."}
        self.assertRefused(self.hook(SEND, mail))
        self.assertEqual(self.sent(), before)

    def test_it_is_in_the_shared_log_while_the_other_checks_still_look(self):
        """A second session that asks before the first is answered must already find it."""
        self.outreach()
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import packs\n"
                "m = packs.module('outreach')\n"
                "def ask():\n"
                "    d = {'cwd': '.', 'session_id': 's'}\n"
                "    return [f[0] for f in m.pre(d, 'mcp__mail__send_message', {'to': 'a@example.com',\n"
                "            'body': 'Plum tree. Reply stop to opt out.'})]\n"
                "print(ask(), ask())")
        r = subprocess.run([sys.executable, "-c", code, S], cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "[] ['twice']", r.stderr)


if __name__ == "__main__":
    unittest.main()
