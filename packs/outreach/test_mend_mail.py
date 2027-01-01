"""The Outreach pack and mail sent by a Python program's own code. Nothing is sent: the commands are only handed
to the check. Addresses are examples."""
import json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base  # noqa: E402

SEND = """import smtplib
from email.message import EmailMessage
ME = "me@example.org"
msg = EmailMessage()
msg["From"] = ME
msg["To"] = "%s"
msg["Subject"] = "Hello"
msg.set_content("%s")
with smtplib.SMTP("mail.example.org", 587) as s:
    s.login(ME, "x")
    s.send_message(msg)
"""
END = "A short note. Reply STOP to opt out."
ASK = "A short note. Can we talk?"            # no way out: the check has something to say


class Scripted(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "outreach")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def said(self, cmd):
        r = self.bash(cmd)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def test_a_script_file(self):
        self.put("send.py", SEND % ("no@example.com", ASK))
        for cmd in ("python3 send.py", "python send.py", "./send.py", "cat send.py | python3", "python3 < send.py"):
            self.assertIn("outreach/opt-out", self.said(cmd), cmd)

    def test_code_in_the_command(self):
        code = 'import smtplib; s=smtplib.SMTP("h"); s.sendmail("me@example.org", ["no@example.com"], "hi there")'
        self.assertIn("outreach/opt-out", self.said("python3 -c '%s'" % code))
        self.assertIn("outreach/opt-out", self.said("python3 - <<'EOF'\n%sEOF" % (SEND % ("no@example.com", ASK))))
        heard = self.said("python3 - <<'EOF'\n%sEOF" % (SEND % ("new@example.com", "Can we talk?")))
        self.assertIn("outreach/opt-out", heard)

    def test_a_list_and_a_template(self):
        self.put("all.py", 'import smtplib\nTEXT = "Hi {name}. Can we talk?"\n'
                           'PEOPLE = [("A", "a@example.com"), ("B", "no@example.com")]\n'
                           's = smtplib.SMTP_SSL("mail.example.org")\nfor name, to in PEOPLE:\n'
                           '    s.sendmail("me@example.org", to, "Subject: Our sage\\n\\n" + TEXT.format(name=name))\n')
        heard = self.said("python3 all.py")
        self.assertIn("outreach/opt-out", heard)
        self.assertNotIn("placeholder", heard)

    def test_ordinary_lines(self):
        self.put("ok.py", SEND % ("new@example.com", END))
        self.put("read.py", 'import smtplib\nTO = "no@example.com"\nprint(smtplib.__doc__, TO)\n')
        self.put("local.py", (SEND % ("no@example.com", END)).replace("mail.example.org", "localhost"))
        self.put("talk.py", '"""Uses smtplib and sendmail. Ask no@example.com."""\nprint("sendmail no@example.com")\n')
        self.put("send.py", SEND % ("no@example.com", END))
        self.put("app.py", "def send(to):\n    return to\nsend('no@example.com')\n")
        for cmd in ("python3 ok.py", "python3 read.py", "python3 local.py", "python3 talk.py", "python3 app.py",
                    "cat send.py", "grep -n smtplib send.py", "head -5 send.py", "wc -l send.py", "git add send.py",
                    "git diff send.py", "python3 -m py_compile send.py", "python3 -m unittest -q", "ruff check send.py",
                    "cp send.py copy.py", "python3 -c 'print(1)'", "python3 -c 'import smtplib'",
                    "python3 -c 'print(\"no@example.com\")'", "python3 send.py --dry-run", "python3 --version",
                    "python3 missing.py", "ls", "pip show secure-smtplib", "sed -n 1,5p send.py", "chmod +x send.py",
                    "echo 'python3 send.py'"):
            self.assertEqual(self.said(cmd), "", cmd)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
