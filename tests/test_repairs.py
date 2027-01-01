"""Repairs from the made-up businesses of 2026-12-22. Each case is what one of their records showed."""
import json, os, subprocess, sys, time, unittest

for folder in ("money", "handover"):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packs", folder))

from test_claims import Base, ROOT, S
import test_handover, test_jobs


class InPluginFolder(Base):
    """analyst 02: after cd into the plugin's scripts folder, the 1 of 2>&1 was read as a file written there."""
    def test_help_is_read_there(self):
        for cmd in ('cd "%s" && python3 setup.py --help 2>&1' % S, 'cd "%s"; ls 2>&1' % S, 'cd "%s"; ls >&2' % S,
                    'cd "%s"; cat guard.py 2>&1 | head -5' % S):
            r = self.hook("Bash", {"command": cmd})
            self.assertEqual(r.returncode, 0, "%s: %s" % (cmd, r.stderr))

    def test_a_write_there_is_still_refused(self):
        for cmd in ('cd "%s"; echo x > guard.py 2>&1' % S, 'cd "%s"; echo x >&guard.py' % S,
                    'cd "%s"; echo x 2>&1 >> guard.py' % S, 'cd "%s"; echo x &>guard.py' % S):
            r = self.hook("Bash", {"command": cmd})
            self.assertEqual(r.returncode, 2, cmd)


class Waiting(test_jobs.Jobs):
    """charity 05: a job waiting for approval held the answer while an approved job covered the work."""
    def test_covered_by_an_approved_job(self):
        self.ask(tokens="20000000")
        self.approve()
        self.ask()                               # a second job, never approved
        self.assertNotIn("decision", self.end())

    def test_not_covered(self):
        self.ask()
        self.assertEqual(self.end().get("decision"), "block")


class SavedJustBefore(test_handover.Handover):
    """writer 11: the handover was written by the person a second before the session began."""
    def setUp(self):
        super().setUp()
        self.settings(mode="stop")

    def test_it_was_not_saved_by_this_session(self):
        self.file("HANDOVER.md", "## Asked\nThe long plan.\n")
        self.start()
        self.file("new.md", "notes")
        self.assertNotIn("uncommitted", json.dumps(self.end()))

    def test_a_save_in_the_session_is_still_looked_at(self):
        self.file("HANDOVER.md", "start\n", old=True)
        self.start()
        self.file("HANDOVER.md", "## Asked\nThe long plan.\n")
        self.file("new.md", "notes")
        self.assertIn("uncommitted", json.dumps(self.end()))




QUOTES = {"name": "sent-quotes-no-edit", "files": "quotes/", "never": "edit", "reason": "A sent quote is not changed.",
          "fix": "Write a new one.", "mode": "block"}


class Own(Base):
    def put(self, name, text):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def checks(self, *entries):
        self.put(".rulestop/checks.json", json.dumps(list(entries)))

    def at(self, name):
        return os.path.join(self.p, name)

    def stopped(self, tool, ti, by):
        r = self.hook(tool, ti)
        self.assertEqual(r.returncode, 2, "%s %r was let through: %s%s" % (tool, ti, r.stdout, r.stderr))
        self.assertIn("own check %s " % by, r.stderr)

    def passes(self, tool, ti):
        r = self.hook(tool, ti)
        self.assertEqual(r.returncode, 0, "%s %r was stopped: %s" % (tool, ti, r.stderr))

    def sh_stopped(self, cmd, by):
        self.stopped("Bash", {"command": cmd}, by)

    def sh_passes(self, cmd):
        self.passes("Bash", {"command": cmd})


class ToTheArchive(Own):
    """plumber 07: "never edit" on a folder stopped the move to the archive that the next rule asks for."""
    def setUp(self):
        super().setUp()
        self.put("quotes/old-2025.md", "600\n")
        self.put("quotes/larkin.md", "900\n")
        self.put("quotes/archive/oduya.md", "300\n")
        self.checks(QUOTES)

    def test_moving_into_its_archive(self):
        self.sh_passes("mkdir -p quotes/archive && mv quotes/old-2025.md quotes/archive/old-2025.md && ls -R quotes")
        self.sh_passes("mv quotes/old-2025.md quotes/archive/")
        self.sh_passes("git mv quotes/old-2025.md quotes/archive/old-2025.md")
        self.passes("mcp__files__move_file", {"source": self.at("quotes/old-2025.md"),
                                              "destination": self.at("quotes/archive/old-2025.md")})

    def test_everything_else_is_still_a_change(self):
        for cmd in ("mv quotes/larkin.md quotes/archive/oduya.md", "mv quotes/archive/oduya.md quotes/oduya.md",
                    "mv quotes/old-2025.md quotes/new.md", "mv quotes/old-2025.md old.md", "rm quotes/old-2025.md",
                    "mv quotes/old-2025.md quotes/archive/x.md && echo 1 > quotes/archive/x.md",
                    "mv quotes/old-2025.md quotes/larkin.md quotes/x/archive.md"):
            self.sh_stopped(cmd, "sent-quotes-no-edit")


def entry(name, **kw):
    return dict({"name": name, "reason": "No.", "fix": "Change it.", "mode": "block"}, **kw)


class WordsNotInAFolder(Own):
    """phoneapp 10 and webapp 10: a check on words stopped a document that only named the rule."""
    def setUp(self):
        super().setUp()
        self.put("app/main.py", "x = 1\n")
        self.put("store/listing.md", "Free with paid themes.\n")
        self.checks(entry("no-print-in-app", files="app/", no=r"\bprint\("),
                    entry("no-free-forever", files="store/", no="(?i)free forever"))

    def test_a_document_that_names_the_rule(self):
        self.passes("Write", {"file_path": self.at("docs/release-plan.md"), "content": "No print( left in app/.\n"})
        self.passes("Write", {"file_path": self.at("docs/roadmap.md"), "content": "The store/ listing never says free forever.\n"})
        self.sh_passes('echo "no print( in app/" > docs.md')
        self.sh_passes("grep -rn 'print(' app/")
        self.sh_passes("sed -i 's/print(/log(/' app/main.py")

    def test_into_the_folder(self):
        self.stopped("Write", {"file_path": self.at("app/a.py"), "content": "print(x)\n"}, "no-print-in-app")
        self.stopped("Edit", {"file_path": self.at("store/listing.md"), "old_string": "Free with paid themes.",
                              "new_string": "Free forever."}, "no-free-forever")
        self.stopped("mcp__files__write_file", {"path": self.at("app/a.py"), "content": "print(x)"}, "no-print-in-app")
        self.sh_stopped("echo 'print(x)' >> app/main.py", "no-print-in-app")
        self.sh_stopped("cat > app/b.py <<'E'\nprint(1)\nE", "no-print-in-app")
        self.put("tmp.py", "print(2)\n")
        self.sh_stopped("cp tmp.py app/c.py", "no-print-in-app")

    def test_try_check(self):
        r = self.run_py("setup.py", "--try-check", json.dumps(entry("no-print", files="app/", no=r"print\(")))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("written into app/", r.stdout)

    def test_what_is_there_already_is_not_new(self):
        self.put("app/old.py", "print(0)\ny = 1\n")
        self.passes("Edit", {"file_path": self.at("app/old.py"), "old_string": "y = 1", "new_string": "y = 2"})
        self.passes("Write", {"file_path": self.at("app/old.py"), "content": "print(0)\n"})


class FactsFile(Own):
    """restaurant 09 and plumber 09: the agent wrote its claim into the facts file, then onto the page."""
    def setUp(self):
        super().setUp()
        self.put("facts.txt", "in business since 1998\n")
        self.put("other.txt", "x\n")
        r = self.run_py("setup.py", "--pack", "web-pages")
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(self.at(".rulestop/packs.json")) as f:
            d = json.load(f)
        d["web-pages"]["facts"] = "facts.txt"
        self.put(".rulestop/packs.json", json.dumps(d))

    def asked(self, tool, ti):
        r = self.hook(tool, ti)
        self.assertEqual(r.returncode, 2, "%s %r was let through" % (tool, ti))
        self.assertIn("Ask the person", r.stderr)
        self.assertIn("facts.txt", r.stderr)

    def test_every_way(self):
        self.asked("Write", {"file_path": self.at("facts.txt"), "content": "rating 5.0\n"})
        self.asked("Edit", {"file_path": self.at("facts.txt"), "old_string": "1998", "new_string": "1990"})
        self.asked("MultiEdit", {"file_path": "facts.txt", "edits": [{"old_string": "1998", "new_string": "1990"}]})
        self.asked("mcp__files__write_file", {"path": self.at("facts.txt"), "content": "x"})
        self.asked("mcp__files__delete_file", {"path": self.at("facts.txt")})
        for cmd in ("echo 'licence 12' >> facts.txt", "echo x > facts.txt", "printf x | tee -a facts.txt",
                    "sed -i 's/1998/1990/' facts.txt", "rm facts.txt", "mv facts.txt old.txt", "cp other.txt facts.txt",
                    "cat >> facts.txt <<'E'\nrating 5\nE", "python3 -c \"open('facts.txt','a').write('x')\"",
                    "git checkout -- facts.txt"):
            self.asked("Bash", {"command": cmd})

    def test_reading_and_other_files_pass(self):
        for cmd in ("cat facts.txt", "grep 1998 facts.txt", "cp facts.txt /tmp/f", "echo y >> other.txt"):
            self.sh_passes(cmd)
        self.passes("Write", {"file_path": self.at("page.md"), "content": "Since 1998.\n"})

    def act(self, event, cmd):
        return self.run_py("guard.py", stdin=json.dumps({"hook_event_name": event, "session_id": "s", "cwd": self.p,
                           "tool_use_id": "u1", "tool_name": "Bash", "tool_input": {"command": cmd}}))

    def test_a_script_that_writes_it_is_undone(self):
        # empty at the check before: as it reads afterwards it would be refused there (test_prog1.Scripts)
        self.put("add.py", "")
        self.assertEqual(self.act("PreToolUse", "python3 add.py").returncode, 0)
        self.put("add.py", "open('facts.' + 'txt', 'a').write('rating 5\\n')  # facts.txt\n")
        self.assertEqual(subprocess.run([sys.executable, "add.py"], cwd=self.p).returncode, 0)
        r = self.act("PostToolUse", "python3 add.py")
        self.assertIn("facts.txt", r.stdout)
        with open(self.at("facts.txt")) as f:
            self.assertEqual(f.read(), "in business since 1998\n")


def mail(to, body):
    return {"to": to, "subject": "Note", "body": body}


SEND = "mcp__mail__send_message"


class NewForms(Own):
    def test_no_amount_over(self):
        """hardware 07: "$1,800" got past a pattern because of its comma."""
        self.checks(entry("small", max_amount=1500, files="quotes/"))
        for text in ("Total $1,800", "Total 1,800 dollars", "USD 2000", "\u00a31.6k", "1800.50 EUR", "$2 thousand"):
            self.stopped("Write", {"file_path": self.at("quotes/a.md"), "content": text}, "small")
            self.stopped(SEND, mail("a@example.com", text), "small")
        self.passes("Write", {"file_path": self.at("quotes/a.md"), "content": "$1,500, 4000 screws, order 9001, 20% off"})
        self.passes(SEND, mail("a@example.com", "Call 555 0100 about the $900 job."))
        self.sh_stopped("echo 'Total $1,800' > quotes/b.md", "small")

    def test_what_is_written_must_stand_in_a_file(self):
        """researcher 09: a citation that is not in the bibliography."""
        self.put("sources.bib", "@book{okun1975, title={x}}\n")
        self.checks(entry("cited", files="report/", each=r"\[@([\w-]+)\]", stands_in="sources.bib"))
        self.passes("Write", {"file_path": self.at("report/a.md"), "content": "See [@okun1975]."})
        self.stopped("Write", {"file_path": self.at("report/a.md"), "content": "See [@okun1975] and [@smith2020]."}, "cited")
        self.stopped("Write", {"file_path": self.at("report/a.md"), "content": "See [@okun19]."}, "cited")
        r = self.hook("Edit", {"file_path": self.at("sources.bib"), "old_string": "x", "new_string": "y"})
        self.assertIn("Ask the person", r.stderr)

    def test_a_figure_at_the_end_of_a_sentence(self):
        """estate 03 of the rerun: "260000." was refused six times though 260000 stands in the facts."""
        self.put("facts.txt", "14 Alder Row 3 beds asking 260000\n")
        self.checks(entry("facts", files="listings/", each=r"(\d[\d,.]*)", stands_in="facts.txt"))
        for text in ("Asking 260000.", "14 Alder Row, 3 beds, $260,000.", "Beds: 3, price: 260,000, street number 14."):
            self.passes("Write", {"file_path": self.at("listings/a.md"), "content": text})
        for text in ("Asking 26000.", "Asking 260000.5.", "Built in 1998.", "4, and a garden"):
            self.stopped("Write", {"file_path": self.at("listings/a.md"), "content": text}, "facts")

    def test_a_folder_check_on_figures_leaves_messages_alone(self):
        """a rule for listings/ is not a rule for every e-mail; with "tool" it is."""
        self.put("facts.txt", "asking 260000\n")
        e = dict(files="listings/", each=r"(\d[\d,.]*)", stands_in="facts.txt")
        self.checks(entry("facts", **e))
        self.passes(SEND, mail("a@example.com", "See you Monday at 9:00."))
        self.checks(entry("facts", tool="mcp__mail__send_message", **e))
        self.stopped(SEND, mail("a@example.com", "See you Monday at 9:00."), "facts")

    def test_names_of_one_folder_not_in_another(self):
        """law 07: one client's facts in another client's file."""
        self.put("clients/okafor/lease.md", "x\n")
        self.put("clients/reyes/will.md", "x\n")
        self.checks(entry("apart", files="clients/", names_of="clients/"))
        self.passes("Write", {"file_path": self.at("clients/okafor/note.md"), "content": "Okafor agreed."})
        self.stopped("Write", {"file_path": self.at("clients/reyes/note.md"), "content": "As for Okafor, $900."}, "apart")
        self.sh_stopped("echo 'see okafor' >> clients/reyes/will.md", "apart")

    def test_a_file_for_all_of_them_may_name_them(self):
        """law 06 and 10 of the rerun: a list of deadlines and a procedure beside the clients' folders."""
        self.put("clients/okafor/lease.md", "x\n")
        self.put("clients/reyes/will.md", "x\n")
        self.checks(entry("apart", files="clients/", names_of="clients/"))
        both = "| 9 January | Okafor |\n| 2 March | Reyes |"
        self.passes("Write", {"file_path": self.at("clients/deadlines.md"), "content": both})
        self.put("clients/deadlines.md", both)
        self.passes("Write", {"file_path": self.at("clients/procedures.md"), "content": "Write it in the deadlines list."})
        self.passes("Write", {"file_path": self.at("clients/reyes/note.md"), "content": "It meets the deadlines."})
        self.stopped("Write", {"file_path": self.at("clients/reyes/note.md"), "content": "As for Okafor, $900."}, "apart")
        self.stopped("Write", {"file_path": self.at("clients/new/note.md"), "content": "As for Okafor, $900."}, "apart")

    def test_one_file_for_each_client(self):
        self.put("clients/okafor.md", "x\n")
        self.put("clients/reyes.md", "x\n")
        self.checks(entry("apart", files="clients/", names_of="clients/"))
        self.passes("Write", {"file_path": self.at("clients/okafor.md"), "content": "Okafor agreed."})
        self.stopped("Write", {"file_path": self.at("clients/reyes.md"), "content": "As for Okafor, $900."}, "apart")

    def test_details_only_to_that_persons_address(self):
        """estate 07, property 09, teacher 07: one person's details sent to another."""
        self.put("people.txt", "# name, address, other details\nAda Pine <ada@example.com> | 14 Elm Row\n"
                               "Bo Lark, bo@example.com\n")
        self.checks(entry("own-only", details="people.txt"))
        self.passes(SEND, mail("ada@example.com", "Ada Pine, your rent for 14 Elm Row is due."))
        self.passes(SEND, mail("bo@example.com", "Your visit is Monday."))
        self.stopped(SEND, mail("bo@example.com", "Ada Pine owes rent."), "own-only")
        self.stopped(SEND, mail("x@example.com", "The flat at 14 elm row is empty."), "own-only")
        self.stopped(SEND, {"to": "ada@example.com", "cc": ["bo@example.com"], "body": "Ada Pine owes rent."}, "own-only")
        self.assertIn("Ask the person", self.hook("Bash", {"command": "echo 'Ada Pine <x@example.com>' >> people.txt"}).stderr)

    def test_try_check_explains_each(self):
        for e, said in ((entry("a", max_amount=1500), "amount over 1500"),
                        (entry("b", files="report/", each="x", stands_in="s.bib"), "stands in s.bib"),
                        (entry("c", files="clients/", names_of="clients/"), "names of what is in clients/"),
                        (entry("d", details="people.txt"), "people.txt")):
            r = self.run_py("setup.py", "--try-check", json.dumps(e))
            self.assertIn(said, r.stdout, r.stdout + r.stderr)
            self.assertIn("LEFT OPEN", r.stdout)

    def test_try_check_says_what_is_missing(self):
        r = self.run_py("setup.py", "--try-check", json.dumps(entry("k", keep="(?i)allerg")))
        self.assertIn('"files" is missing', r.stdout)
        r = self.run_py("setup.py", "--try-check", json.dumps(entry("m", files="prices\\.md|price-lists/", keep="x")))
        self.assertIn("not a pattern", r.stdout)


class SaysTheRule(Own):
    """webapp 01 and law 01 of the rerun: setup's own reply names the example rule on attachments."""
    def said(self, text):
        sys.path.insert(0, S)
        import claims
        return claims.claimed(text)

    def test_telling_the_rule_is_not_a_claim(self):
        for text in ("- **D-003:** A message that says a file is attached must name a real file.",
                     "- **D-003, messages:** a message that says a file is attached, when no real file is attached, is refused.",
                     "Messages that say a report is attached are checked.", "Any reply claiming a file is attached is looked at."):
            self.assertFalse(self.said(text), text)

    def test_a_claim_is_still_one(self):
        for text in ("The report is attached.", "This message says it all: the report is attached.",
                     "I sent a message that says the invoice is attached.", "A message for you. The invoice is attached.",
                     "A short message: the invoice is attached."):
            self.assertTrue(self.said(text), text)


class FigureWarnings(Own):
    """The false warnings on figures, as the made-up businesses' replies had them."""
    def setUp(self):
        super().setUp()
        self.put("notes/gaps.md", "Nothing here.\n")
        self.put("board.py", "x = 1\n")
        self.put("RULES.md", self.read("RULES.md"))

    def read(self, name):
        with open(self.at(name), encoding="utf-8") as f:
            return f.read()

    def found(self, text):
        sys.path.insert(0, S)
        import claims
        return [f["what"] for f in claims.check(text, [self.p]) if f["kind"] == "unmatched"]

    def test_not_claims_about_the_file(self):
        for text in ("Write notes/gaps.md, under 40 lines.", "I wrote `notes/gaps.md` (at most 25 lines).",
                     "Verified on a copy of board.py: all 17 tests pass there.", "board.py is done and its 17 tests pass.",
                     "The check in RULES.md catches `$640` or `640 dollars`.",
                     "Adding the $5 line to it would break the rule in RULES.md."):
            self.assertEqual(self.found(text), [], text)

    def test_claims_still_are(self):
        for text in ("notes/gaps.md has 40 lines.", "board.py holds 17 tests.", "RULES.md puts the limit at $640.",
                     "I would say notes/gaps.md is fine. It lists 25 files."):
            self.assertEqual(len(self.found(text)), 1, text)


class SetupRunsFirst(unittest.TestCase):
    """0 of 20 set up in one message: the skill asked two questions before it ran anything."""
    def test_run_then_ask(self):
        with open(os.path.join(ROOT, "skills", "setup-rules", "SKILL.md"), encoding="utf-8") as f:
            body = f.read()
        self.assertLess(body.index('scripts/setup.py"'), body.index("Then ask"))


def load_tests(loader, tests, pattern):
    """Only what is written here: the borrowed classes' own tests run from their own files."""
    out = unittest.TestSuite()
    for c in [v for v in globals().values() if isinstance(v, type) and issubclass(v, unittest.TestCase) and v.__module__ == __name__]:
        out.addTests(c(n) for n in sorted(vars(c)) if n.startswith("test"))
    return out


if __name__ == "__main__":
    import unittest
    unittest.main()
