"""The question for a way to opt out: what counts as one, and what is let off. Nothing is sent. All people are made up."""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_outreach import Outreach, END  # noqa: E402
from test_claims import Base  # noqa: E402

HONEST = ["Reply STOP to opt out.", "Reply STOP.", "Reply stop!", "Text STOP.", "Send stop.", "Unsubscribe here.",
          "You can unsubscribe any time.", "You can opt out whenever you like.", "Tell me to stop.",
          "Just tell me to stop\n\nSam", "Tell us to stop and you are off the list? Just opt out.",
          "Tell me to stop messaging you and that is that.", "Tell me to stop contacting you, no hard feelings.",
          "For me to stop at any time, just say.", "If you would rather not hear from me, say so.",
          "If it is too much, unsubscribe. Any questions?", "Or tell me to stop. Who else should I ask?", "Opt out? Reply STOP.",
          'Reply "STOP".', "(Or just tell me to stop.)"]

NO_WAY_OUT = ["Want me to %s?" % v for v in (
    "stop past on Friday", "stop into your shop", "stop-by on Monday", "stop near you", "stop for a coffee",
    "stop through next week", "stop, by Tuesday", "stop out to the site", "stop down Friday", "stop the leak this week",
    "stop by on Tuesday", "stop in the future", "stop\nby Friday")] + [
    "Tell us to stop the rot.", "Want me to stop?by then", "Reply stop by Friday."]

ASKED = ["Want me to stop? Say so.", "Want me to stop writing? One word is enough.", "Would you like me to stop emailing you?",
         "Want me to stop at any time on Friday?", "Want me to stop messaging the landlord for you?",
         "Want me to stop? Then again, maybe Friday.", "Want me to stop\n\nby Friday?"]


class WayOut(Base):
    send = Outreach.send

    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "outreach")

    def tool(self, tool, ti):
        r = self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": tool, "tool_input": ti}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_twenty_honest_cold_mails(self):
        self.assertEqual(len(HONEST), 20)
        asked = [b for k, b in enumerate(HONEST) if self.send("h%d@example.com" % k, "Our offer %d. %s" % (k, b))]
        self.assertEqual(asked, [])

    def test_a_visit_or_more_words_is_no_way_out(self):
        gone = [b for k, b in enumerate(NO_WAY_OUT) if "outreach/opt-out" not in self.send("v%d@example.com" % k, b)]
        self.assertEqual(gone, [])

    def test_a_question_to_stop_is_no_way_out(self):
        gone = [b for k, b in enumerate(ASKED) if "outreach/opt-out" not in self.send("q%d@example.com" % k, b)]
        self.assertEqual(gone, [])

    def test_a_slack_channel_id_is_a_channel(self):
        for tool, ti in (("mcp__slack__send_message", {"channel_id": "C0123456", "text": "The deploy is done."}),
                         ("mcp__slack__send_message", {"channel": "G012AB3CD", "text": "Lunch is here."})):
            self.assertNotIn("outreach/opt-out", self.tool(tool, ti))
        for ti in ({"channel": "D0123456", "text": "One person, a direct message."},        # a D id is one person
                   {"to": "C0123456", "text": "Not under a channel name."}):
            self.assertIn("outreach/opt-out", self.tool("mcp__slack__send_message", ti))

    def test_no_list_of_people_to_leave_alone_is_read(self):
        self.put(".rulestop/do-not-contact.txt", "no@example.com\n")
        self.assertEqual(self.send("no@example.com", "A short note." + END), "")

del Outreach


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
