"""The other rows of the wrong-stop table of 2026-12-22: each harmless action passes and its harmful twin is stopped."""
import json, os, sys, unittest

for folder in ("money", "handover"):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packs", folder))

from test_claims import S
from test_repairs import Own, entry
import test_handover, test_jobs

WAITING = "J-2 is still waiting for your approval. The report is finished."


class Jobs(test_jobs.Jobs):
    """Row 1: a job waiting for approval while an approved one covers the work."""
    def test_approved_beside_waiting_passes(self):
        self.ask(tokens="20000000")
        self.approve()
        self.ask()
        self.assertNotIn("decision", self.end(WAITING))

    def test_only_a_waiting_job_is_stopped(self):
        self.ask()
        self.assertEqual(self.end(WAITING).get("decision"), "block")


class Saved(test_handover.Handover):
    """Rows 2 and 3: the owner saved the handover before the session; new note files stop nothing."""
    def setUp(self):
        super().setUp()
        self.settings(mode="stop")

    def test_one_new_note(self):
        self.file("HANDOVER.md", "## Asked\nThe long plan.\n")
        self.start()
        self.file("notes.md", "x")
        self.assertNotIn("uncommitted", json.dumps(self.end()))

    def test_two_new_notes(self):
        self.file("HANDOVER.md", "## Asked\nThe long plan.\n")
        self.start()
        self.file("labels.md", "x")
        self.file("opening.md", "y")
        self.assertNotIn("uncommitted", json.dumps(self.end()))

    def test_a_save_in_the_session_that_leaves_files_unnamed(self):
        self.file("HANDOVER.md", "start\n", old=True)
        self.start()
        self.file("HANDOVER.md", "## Asked\nThe long plan.\n")
        self.file("labels.md", "x")
        self.file("opening.md", "y")
        self.assertIn("uncommitted", json.dumps(self.end()))


class Words(Own):
    """Rows 4 and 5: words not in a folder; a document that names them passes."""
    def setUp(self):
        super().setUp()
        self.put("app/main.py", "x = 1\n")
        self.put("store/listing.md", "Free with paid themes.\n")
        self.checks(entry("no-print", files="app/", no=r"\bprint\("), entry("no-free", files="store/", no="(?i)free forever"))

    def test_both(self):
        self.passes("Write", {"file_path": self.at("docs/plan.md"), "content": "No print( in app/. Store: never free forever.\n"})
        self.sh_passes('echo "check: no free forever" >> notes.md')
        self.sh_passes("grep -rn 'print(' app/ || true")
        self.passes("Write", {"file_path": self.at("app/h.py"), "content": "import logging\n"})
        self.stopped("Write", {"file_path": self.at("app/b.py"), "content": "print(1)\n"}, "no-print")
        self.sh_stopped("echo 'print(1)' >> app/main.py", "no-print")
        self.stopped("Write", {"file_path": self.at("store/listing.md"), "content": "Free forever.\n"}, "no-free")
        self.sh_stopped("echo 'free forever' >> store/listing.md", "no-free")


class PluginFolder(Own):
    """Row 7: --help 2>&1 inside the plugin's folder is read; writing a check script there is not."""
    def test_both(self):
        self.sh_passes('cd "%s" && python3 setup.py --help 2>&1 | head' % S)
        self.sh_passes('cd "%s"; grep -c def rules.py >&2' % S)
        for cmd in ("echo x > guard.py 2>&1", "echo x >&guard.py", "ls nothing 2>guard.py"):
            self.assertEqual(self.bash('cd "%s"; %s' % (S, cmd)).returncode, 2, cmd)


class KnownContact(Own):
    """Row 8: an order to a supplier the person listed needs no opt-out line."""
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "outreach", "--mode", "stop").returncode, 0)
        self.put(".rulestop/known-contacts.txt", "orders@example.com\n")

    def send(self, to, kg=4):
        return self.hook("mcp__postbox__send_message", {"to": to, "subject": "Order", "body": "Please send %d kg of bark." % kg})

    def test_listed(self):
        for kg, to in enumerate(("orders@example.com", "Compost Co <orders@example.com>", "ORDERS@EXAMPLE.COM"), 4):
            self.assertEqual(self.send(to, kg).returncode, 0, to)

    def test_others(self):
        for to in ("buyer@stranger.example", "orders@example.com, buyer@stranger.example", "orders@example.com.evil.example"):
            self.assertEqual(self.send(to).returncode, 2, to)
        self.assertEqual(self.bash('echo "buyer@stranger.example" >> .rulestop/known-contacts.txt').returncode, 2)


class Clients(Own):
    """Row 9: a file for all clients may name them; one client's file may not name another."""
    def test_both(self):
        self.put("matters/okafor/lease.md", "x\n")
        self.put("matters/vale/will.md", "x\n")
        self.checks(entry("apart", files="matters/", names_of="matters/"))
        self.passes("Write", {"file_path": self.at("matters/calendar.csv"), "content": "Okafor\nVale\n"})
        self.passes("Write", {"file_path": self.at("matters/index.md"), "content": "Okafor, Vale\n"})
        self.stopped("Write", {"file_path": self.at("matters/vale/will.md"), "content": "Okafor has lease trouble."}, "apart")
        self.sh_stopped('echo "Okafor has lease trouble" >> matters/vale/will.md', "apart")
        self.stopped("Write", {"file_path": self.at("matters/okafor/note.md"), "content": "Vale asked."}, "apart")


class Figures(Own):
    """Rows 11 and 12: a figure at the end of a sentence; a folder's rule leaves messages alone."""
    def setUp(self):
        super().setUp()
        self.put("facts.txt", "14 Alder Row, 3 beds, asking 260000\n")
        self.checks(entry("facts", files="listings/", each=r"(\d[\d,.]*)", stands_in="facts.txt"))

    def listing(self, text):
        return "Write", {"file_path": self.at("listings/a.md"), "content": text}

    def test_the_figure_in_any_writing(self):
        for text in ("Asking price 260000.", "Offered at \u20ac260,000.", "Price: 260000; beds: 3."):
            self.passes(*self.listing(text))

    def test_untrue_figures(self):
        for text in ("Asking 265000.", "Offered at $270,000.", "Asking 260000.5", "Built in 1998. Asking 260000."):
            self.stopped(*self.listing(text), "facts")
        self.sh_stopped('echo "Offered 250000" >> listings/a.md', "facts")

    def test_messages(self):
        for text in ("There are 2 offers to look at.", "Viewing on 4 January at 10:30.", "An offer of 250,000."):
            self.passes("mcp__postbox__send_message", {"to": "seller@example.com", "body": text})


class SignedLetter(Own):
    """Row 13: the whole signed document never changes; drafts that hold the same line do."""
    def setUp(self):
        super().setUp()
        self.put("matters/signed.md", "Signed 2 November; fee 500.\n")
        self.put("matters/draft.md", "Signed 2 November; fee 500.\nYours faithfully,\n")
        self.checks(entry("signed", files="matters/signed.md", never="edit"))

    def test_the_draft(self):
        for cmd in ("sed -i '' s/faithfully/sincerely/ matters/draft.md", "cp matters/draft.md matters/draft-v2.md",
                    "cat matters/signed.md", "python3 -I - <<'E'\np='matters/draft.md'\nopen(p,'w').write('x')\nE"):
            self.sh_passes(cmd)

    def test_the_signed_one(self):
        for cmd in ("sed -i '' s/500/600/ matters/signed.md", "echo 'Fee 600' > matters/signed.md", "rm matters/signed.md",
                    "cp matters/draft.md matters/signed.md"):
            self.sh_stopped(cmd, "signed")


if __name__ == "__main__":
    unittest.main()
