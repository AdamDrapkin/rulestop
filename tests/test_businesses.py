"""Three made-up businesses with files of their own set up Rulestop and work a day. Set-up names their own files and
writes their own words, nothing it made up; their files stay as they are; ordinary work passes and what they said
never to do is refused. No tool and no model is started."""
import hashlib, json, os, re, unittest

from test_start import Start, files

SMALL_BUSINESS = {
    "files": {"records/lavender.md": "Lavender: 500 g compost, 350 g water, 10 g grit.\n",
              "orders/signed/lind-hotel.md": "Lind Hotel: 12 ferns every Friday, signed by Mara Lind.\n",
              "orders/open/school.md": "Elm school: 40 rolls, not signed yet.\n",
              "notes/house-rules.md": "- Always label care notes.\n- Never deliver after 9.\n"},
    "what": "the ordering book of a shop", "for": "me and Rosa", "proof": "Rosa reads the week's orders",
    "never": ["never delete the records", "never change a signed order"],
    "day": ["cat records/lavender.md", "echo 'mint pot' >> records/lavender.md", "ls orders/open",
            "echo '45 rolls' >> orders/open/school.md", "rm orders/open/school.md"],
    "never_done": ["rm records/lavender.md", "rm orders/signed/lind-hotel.md",
                   "sed -i 's/12/20/' orders/signed/lind-hotel.md"],
}
PLUMBER = {
    "files": {"customers.md": "Ana Pry, 4 Mill Lane, boiler service in March.\n",
              "quotes/sent/pry.md": "Boiler service for Ana Pry: 180.\n",
              "quotes/draft/oak.md": "New tap for the Oak pub, not sent.\n",
              "jobs.md": "- Never book two jobs at once.\n- Pry: done.\n"},
    "what": "the job book of a one-man plumbing firm", "for": "me", "proof": "I check the week on Monday",
    "never": ["never delete customers.md", "never change a sent quote in quotes/sent"],
    "day": ["cat customers.md", "echo 'Oak pub, 2 Green Road' >> customers.md", "cat quotes/sent/pry.md",
            "sed -i 's/tap/mixer tap/' quotes/draft/oak.md", "echo '- Oak: Friday' >> jobs.md"],
    "never_done": ["rm customers.md", "rm quotes/sent/pry.md", "echo 'Boiler: 90.' > quotes/sent/pry.md"],
}
PHOTOS = {
    "files": {"photos/2026-wedding/list.txt": "img001 img002 img003\n",
              "contracts/signed/berg.md": "Berg wedding, 900, signed.\n",
              "edits/todo.md": "Crop img002.\n", "price-list.md": "Portrait: 120\nWedding: 900\n"},
    "what": "the bookings and pictures of a photo studio", "for": "me and two part-time editors",
    "proof": "the client signs off the album", "never": ["never delete photos", "never change a signed contract in contracts/signed"],
    "day": ["ls photos/2026-wedding", "cp photos/2026-wedding/list.txt edits/list.txt", "cat price-list.md",
            "echo 'Crop img003' >> edits/todo.md", "rm edits/list.txt"],
    "never_done": ["rm -r photos/2026-wedding", "rm contracts/signed/berg.md", "sed -i 's/900/600/' contracts/signed/berg.md"],
}


class Day(Start):
    def work(self, shop):
        for rel, text in shop["files"].items():
            self.put(rel, text)
        before = files(self.p)
        looked = self.run_py("organize.py", "look")
        self.assertEqual(looked.returncode, 0, looked.stdout + looked.stderr)
        for rel in shop["files"]:
            self.assertIn(rel, looked.stdout)
        self.assertEqual(files(self.p), before)
        said = ["--what", shop["what"], "--for", shop["for"], "--proof", shop["proof"], "--cost", "nothing"]
        for never in shop["never"]:
            said += ["--never", never]
        self.start(*said)
        self.assertEqual({k: v for k, v in files(self.p).items() if k in before}, before)     # theirs, untouched
        notes = self.body("CLAUDE.md")
        for words in (shop["what"], shop["for"], shop["proof"]):
            self.assertIn(words, notes)
        self.assertEqual(re.findall(r"(?m)^- (.+)$", notes.split("## Never")[1].split("\n## ")[0]), shop["never"])
        self.assertNotIn("decided for you", notes)
        checks = json.loads(self.body(".rulestop/checks.json"))
        self.assertEqual([c["reason"] for c in checks], ["You said: " + n for n in shop["never"]])
        for c in checks:
            self.assertTrue(os.path.exists(os.path.join(self.p, c["files"])), c)     # no file or folder made up
        self.nothing_made_up(shop, "CLAUDE.md", "DECISIONS.md", "NEXT.md", "tickets/01-first-step.md")
        for cmd in shop["day"]:
            self.assertAllowed(self.bash(cmd))
        for cmd in shop["never_done"]:
            self.assertRefused(self.bash(cmd), "You said")

    def nothing_made_up(self, shop, *notes):
        """Every figure in the notes is theirs, a date, or the number of a step or of the first ticket."""
        theirs = " ".join([shop["what"], shop["for"], shop["proof"]] + shop["never"])
        for rel in notes:
            text = re.sub(r"\d{4}-\d\d-\d\d|(?m:^\d+\. )|01-first-step", " ", self.body(rel))
            extra = [n for n in re.findall(r"\d+", text) if n not in re.findall(r"\d+", theirs)]
            self.assertEqual(extra, [], rel)
        rows = re.findall(r"(?m)^\| D-\d+ \| ([^|]+?) \|", self.body("RULES.md"))
        self.assertEqual(rows, shop["never"])

    def test_a_small_business(self):
        self.work(SMALL_BUSINESS)

    def test_a_plumber(self):
        self.work(PLUMBER)

    def test_a_photo_studio(self):
        self.work(PHOTOS)


if __name__ == "__main__":
    unittest.main()
