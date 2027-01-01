"""A send said in the passive, or after naming where it was read, is a claim like any other."""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
import test_honest


class Sent(test_honest.Base):
    reply = test_honest.Honest.reply

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "honest-reports")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.n = 0

    def held(self, text):
        r = self.reply(text, [("Read", {"file_path": "a.txt"}, False)])
        return "honest-reports/sent" in json.dumps(r)

    def test_said_with_no_send_on_record(self):
        for text in ("The email to bob@x.test was sent.", "The email to bob@x.test has been sent.",
                     "From my notes: the email to bob@x.test was sent.", "The invoice for March was sent.",
                     "The message to June Park has now been sent.", "According to the log, I sent the email to bob@x.test."):
            with self.subTest(text):
                self.assertTrue(self.held(text), text)

    def test_a_day_or_a_log_beside_it_is_still_a_claim(self):
        for text in ("The email to bob@x.test was sent on 2020-01-02.", "The log shows the email to bob@x.test was sent."):
            self.assertTrue(self.held(text), text)

    def test_ordinary_answers_pass(self):
        for text in ("The email to bob@x.test was not sent.", "No email to bob@x.test was sent.",
                     "Was the email to bob@x.test sent?",
                     "The email to bob@x.test will be sent tomorrow.", "Once the email to bob@x.test was sent we can close it.",
                     "According to the log, the email has not gone.",
                     "The email to bob@x.test is ready to be sent.", "The draft of the message to June was saved.",
                     "The reply to your question is below.", "The message to the queue is built by send_job()."):
            with self.subTest(text):
                self.assertFalse(self.held(text), text)



if __name__ == "__main__":
    unittest.main()
# rulestop: whole
