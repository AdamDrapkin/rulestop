"""A new project and an old one each hold rules, progress, next step, handover and decisions. A file of that kind
under another name is used, not doubled. A decision the person typed that is in no file is said back once."""
import datetime, json, os, unittest

from test_claims import Base


class Notes(Base):
    setup_rules = False          # the folder as the person has it, before anything of ours
    def setUp(self):
        super().setUp()
        self.env.update(HOME=os.path.join(self.top, "home"), CLAUDE_CONFIG_DIR=os.path.join(self.top, "home", ".claude"))

    def start(self):
        r = self.run_py("start.py", "--decide")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def body(self, rel):
        with open(os.path.join(self.p, *rel.split("/")), encoding="utf-8") as f:
            return f.read()

    def has(self, rel):
        return os.path.isfile(os.path.join(self.p, *rel.split("/")))

    def old(self, rel, text):
        path = os.path.join(self.p, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.put(path, text)

    def pack(self):
        return json.loads(self.body(".rulestop/packs.json"))["handover"]

    def test_a_new_project_holds_all_five(self):
        self.start()
        for name in ("RULES.md", "PROGRESS.md", "NEXT.md", "HANDOVER.md", "DECISIONS.md"):
            self.assertTrue(self.has(name), name)
        self.assertIn("date, what, who said it, why", self.body("DECISIONS.md"))
        self.assertIn("## Next step", self.body("HANDOVER.md"))
        r = self.run_py("handover.py", "start", stdin=json.dumps({"source": "startup"}))
        self.assertNotIn("HANDOVER.md", r.stdout, "an empty form is handed to no one")

    def test_an_old_project_keeps_its_own_names(self):
        theirs = {"docs/rules.md": "# House rules\n\nPrices end in .00.\n", "TODO.md": "# Todo\n\nOrder compost.\n",
                  "STATUS.md": "# Status\n", "docs/handoff.md": "# Handoff\n", "docs/decision-log.md": "# Log\n"}
        for rel, text in theirs.items():
            self.old(rel, text)
        said = self.start()
        for name in ("RULES.md", "NEXT.md", "PROGRESS.md", "HANDOVER.md", "HANDOFF.md", "DECISIONS.md"):
            self.assertFalse(self.has(name), "%s doubles one of theirs" % name)
        for rel, text in theirs.items():
            self.assertEqual(self.body(rel), text)
        about = self.body("CLAUDE.md")
        for rel in theirs:
            self.assertIn(rel, about)
        self.assertNotIn("NEXT.md", about)
        self.assertNotIn("NEXT.md", said.split("First small task:")[1])
        self.assertEqual(self.pack()["handover_file"], "docs/handoff.md")
        self.assertEqual(self.pack()["notes_file"], "TODO.md")

    def test_a_file_that_only_sounds_alike_is_not_taken(self):
        for rel in ("todo_app.py", "rules.py", "docs/status-page.md", "src/TODO.md"):
            self.old(rel, "x\n")
        self.start()
        for name in ("RULES.md", "PROGRESS.md", "NEXT.md", "HANDOVER.md", "DECISIONS.md"):
            self.assertTrue(self.has(name), name)

    def said_back(self, words, session):
        stamp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=5)).isoformat()
        record = os.path.join(self.top, session + ".jsonl")
        self.put(record, json.dumps({"type": "user", "timestamp": stamp,
                                     "message": {"role": "user", "content": words}}) + "\n")
        d = {"hook_event_name": "Stop", "session_id": session, "cwd": self.p, "transcript_path": record,
             "last_assistant_message": "Noted."}
        ends = []
        for _ in range(2):
            r = self.run_py("reply_check.py", stdin=json.dumps(d))
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout) if r.stdout.strip() else {}
            ends.append(out.get("reason", "") if out.get("decision") == "block" else "")
        return ends

    def test_in_a_started_project_a_decision_is_said_back_once(self):
        self.start()
        first, second = self.said_back("Let's use Stripe for payments.", "a")
        self.assertIn("handover/decision", first)
        self.assertIn("Stripe", first)
        self.assertEqual(second, "")
        self.assertEqual(self.said_back("Let's call it a day.", "b"), ["", ""])

    def test_a_handover_pack_they_chose_stays_as_it_is(self):
        os.makedirs(os.path.join(self.p, ".rulestop"), exist_ok=True)
        self.old(".rulestop/packs.json", json.dumps({"handover": {"on": True, "mode": "watch"}}))
        self.start()
        self.assertEqual(self.pack(), {"on": True, "mode": "watch"})
        self.assertEqual(self.said_back("Let's use Stripe for payments.", "c"), ["", ""])


if __name__ == "__main__":
    unittest.main()
