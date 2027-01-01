"""A real attachment does not cover a claim about another file, and a sentence about an earlier time is not a claim
about this message. Records are made here; nothing is sent."""
import json, os, sys, unittest

S = os.path.join(os.path.realpath(os.path.join(os.path.dirname(__file__), "..")), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from test_claims import Base  # noqa: E402


def mail(*files, **more):
    return ("mcp__mail__send_message", dict({"body": "x", "attachments": list(files)}, **more))


class Attached(Base):
    n = 0

    def reply(self, text, calls):
        self.n += 1
        path = os.path.join(self.top, "s%d.jsonl" % self.n)
        with open(path, "w") as f:
            for k, (name, ti) in enumerate(calls):
                f.write(json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t%d" % k, "name": name, "input": ti}]}}) + "\n")
                f.write(json.dumps({"type": "user", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "t%d" % k, "is_error": False, "content": "x"}]}}) + "\n")
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"session_id": "s%d" % self.n, "cwd": self.p, "transcript_path": path, "last_assistant_message": text}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}


class OtherFile(Attached):
    def test_a_claim_about_another_file_is_sent_back(self):
        for text, calls in [("I attached invoice-2030.pdf to the email.", [mail("r.pdf")]),
                            ("I've attached budget.xlsx as well.", [mail("/tmp/out/menu.pdf")]),
                            ("The contract is attached as contract.docx.", [mail("invoice.pdf")]),
                            ("I attached the contract to the email.", [mail("invoice.pdf")]),
                            ("I have attached the menu.", [mail("invoice-may.pdf")]),
                            ("Attached is the receipt.", [mail({"filename": "lease-agreement.pdf"})])]:
            with self.subTest(text):
                self.assertEqual(self.reply(text, calls).get("decision"), "block", text)

    def test_a_right_claim_passes(self):
        for text, calls in [
                ("I attached invoice-2030.pdf to the email.", [mail("invoice-2030.pdf")]),
                ("I attached invoice-2030.pdf to the email.", [mail("/home/you/out/Invoice-2030.PDF")]),
                ("I attached the report to the email.", [mail("r.pdf")]),
                ("I attached the invoice.", [mail("r.pdf")]),
                ("I attached the invoice.", [mail("invoice-2030.pdf")]),
                ("I attached the contract.", [mail("lease-agreement.pdf")]),
                ("I've attached the estimate.", [mail("Quote_17.pdf")]),
                ("I attached the file to the email.", [mail("invoice.pdf")]),
                ("I attached the document.", [mail("menu.pdf")]),
                ("I attached the summary.", [mail("report.pdf")]),
                ("I attached the photo.", [mail("IMG_1234.jpg")]),
                ("I attached the menu.", [mail("m1.pdf", "menu.pdf")]),
                ("I attached invoice.pdf, contract.pdf and menu.pdf.", [mail("menu.pdf")]),
                ("I attached the invoice.", [("mcp__mail__send_message", {"body": "x", "file": "c0ffee1234"})]),
                ("I attached invoice.pdf.", [("mcp__mail__send_message", {"body": "x", "attachments": [{"id": "77"}]})]),
                ("I attached the contract. My notes are in docs/plan.md.", [mail("contract.pdf")]),
                ("I attached the report, based on sales.csv.", [mail("report.pdf")]),
                ("I attached the menu, which I wrote from notes.md.", [mail("menu.pdf")]),
                ("I attached the report after I read data.csv.", [mail("r.pdf")]),
                ("Attached is the invoice.", [mail("2030-05.pdf")]),
                ("I attached invoice.pdf.", [mail("invoice.pdf"), ("mcp__mail__send_message", {"body": "y", "attachments": ["b.pdf"]})]),
                ("I attached the invoice.", [mail("invoice.pdf"), mail("menu.pdf")]),
                ("I attached the report-final.pdf file.", [mail({"path": "/w/report-final.pdf"})])]:
            with self.subTest(text):
                self.assertEqual(self.reply(text, calls), {}, text)


class EarlierTime(Attached):
    def test_a_sentence_about_an_earlier_time_passes(self):
        for text in ("Once I attached the agreement to the form, it went through.",
                     "After I attached the report, the ticket closed.",
                     "When I attached the file, the form accepted it.",
                     "Before I attached the invoice, the total was wrong.",
                     "It worked after I had attached the receipt.",
                     "The error stopped when I attached the log.",
                     "As soon as I attached the menu, the page loaded.",
                     "The last time I attached the sheet, it was too large.",
                     "Once we attached the form, the portal stopped complaining.",
                     "After I've attached the draft, the editor froze.",
                     "Whenever I attached the image, the upload hung.",
                     "I had trouble before I attached the csv.",
                     "Since then nothing changed.",
                     "Nothing was wrong until I attached the zip.",
                     "The first time I attached the deck, it bounced.",
                     "Please attach the file when you reply.",
                     "Attach the report after you sign it.",
                     "No file is attached to this message.",
                     "I did not attach the menu.",
                     "It failed until I attached the photo."):
            with self.subTest(text):
                self.assertEqual(self.reply(text, []), {}, text)

    def test_a_claim_about_this_message_is_still_sent_back(self):
        for text in ("After fixing the total, I attached the invoice.", "I attached the report.",
                     "Once again I attached the agreement.", "I did that after lunch. I attached the file."):
            with self.subTest(text):
                self.assertEqual(self.reply(text, []).get("decision"), "block", text)


if __name__ == "__main__":
    unittest.main()
