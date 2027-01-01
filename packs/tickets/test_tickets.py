"""The Tickets pack. Projects, tickets and session records are made up by the test."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base

SHEET = {"Goal": "A sign for the door.", "Files": "cards/sign.md", "Done looks like": "The sign reads right.",
         "May not": "Change the prices.",
         "Thought through": "A printed card beats a painted one: it can be redone."}


class Tickets(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "tickets", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        os.mkdir(os.path.join(self.p, "tickets"))

    def text(self, status="claimed", owner="ann", blocked="none", limit="one hour", waiting="", proof="", **sheet):
        body = "# A sign\n\nStatus: %s\nOwner: %s\nSkill: tdd\nLimit: %s\nBlocked by: %s\nWaiting for: %s\n" % (
            status, owner, limit, blocked, waiting)
        parts = dict(SHEET, **{k.replace("_", " "): v for k, v in sheet.items()})
        parts["Proof"] = proof
        return body + "".join("\n## %s\n\n%s\n" % kv for kv in parts.items())

    def ticket(self, name="01-sign.md", **k):
        self.put(os.path.join("tickets", name), self.text(**k))

    def helper(self, order, kind="general-purpose", tool="Agent"):
        return self.hook(tool, {"prompt": order, "subagent_type": kind, "description": "a job"})


class Start(Tickets):
    ORDER = "Build the sign. Ticket: tickets/01-sign.md"

    def test_no_ticket_named(self):
        for tool in ("Agent", "Task", "spawn_agent"):
            self.assertRefused(self.helper("Build the sign.", tool=tool), "names no ticket")

    def test_a_ready_ticket(self):
        self.ticket()
        self.assertAllowed(self.helper(self.ORDER))
        self.assertAllowed(self.helper("Build it: ticket 1."))

    def test_not_ready(self):
        self.assertRefused(self.helper(self.ORDER), "not there")
        self.ticket(status="open")
        self.assertRefused(self.helper(self.ORDER), "not claimed")
        self.ticket(owner="")
        self.assertRefused(self.helper(self.ORDER), "no owner")
        self.ticket(blocked="2")
        self.ticket("02-paint.md", status="open")
        self.assertRefused(self.helper(self.ORDER), "blocked by")
        self.ticket("02-paint.md", status="resolved")
        self.assertAllowed(self.helper(self.ORDER))

    def test_the_other_ticket_folder(self):
        os.makedirs(os.path.join(self.p, ".scratch", "signs", "issues"))
        self.put(".scratch/signs/issues/04-sign.md", self.text())
        self.assertAllowed(self.helper("Do .scratch/signs/issues/04-sign.md"))

    def test_ten_harmless(self):
        for order, kind in [("Find where the price list is read.", "general-purpose"), ("Search the docs for 'refund'.", "general-purpose"),
                            ("Read cards/sign.md and say what it says. Do not edit anything.", "general-purpose"),
                            ("List the files that mention the logo.", "general-purpose"), ("Look up the paint code, without changing files.", "claude"),
                            ("How is the menu built? Explain only.", "general-purpose"), ("Where is the footer?", "general-purpose"),
                            ("Anything at all, read only agent.", "Explore"), ("J-1", "money-keeper")]:
            self.assertAllowed(self.helper(order, kind))
        self.assertAllowed(self.bash("ls tickets"))

    def test_a_small_looking_order_that_changes(self):
        self.assertRefused(self.helper("Find the footer and rewrite it."), "names no ticket")
        self.assertRefused(self.helper("Read the list, then add three prices."), "names no ticket")


class Sheet(Tickets):
    def test_only_the_missing_parts_are_named(self):
        self.ticket(limit="", Goal="<!-- the goal -->", May_not="{{what}}")
        r = self.helper(Start.ORDER)
        self.assertRefused(r, "tickets/job-sheet")
        self.assertIn("is missing: Goal, Limit, May not.", r.stderr)
        self.assertNotIn("Files,", r.stderr)

    def test_a_section_that_is_not_there(self):
        self.put("tickets/01-sign.md", self.text().replace("## Files", "## Notes"))
        self.assertRefused(self.helper(Start.ORDER), "is missing: Files.")

    def test_full_sheets_pass(self):
        for k in ({"May_not": "none"}, {"Files": "- a.py\n- b.py"}, {"Goal": "Fix <b> tags in the menu."}):
            self.ticket(**k)
            self.assertAllowed(self.helper(Start.ORDER))


class Proof(Tickets):
    def edit(self, old, new, name="01-sign.md"):
        return self.hook("Edit", {"file_path": os.path.join(self.p, "tickets", name), "old_string": old, "new_string": new})

    def test_done_and_finished_need_proof_too(self):
        """"Status: done" and its like need proof, the same as "resolved"."""
        self.ticket()
        for word in ("done", "Done (summary only)", "finished", "complete", "completed"):
            self.assertRefused(self.edit("Status: claimed", "Status: " + word), "Proof")
        self.assertRefused(self.bash("sed -i '' 's/Status: claimed/Status: done/' tickets/01-sign.md"), "Proof")
        for word in ("not done", "open", "in progress", "waiting"):
            self.assertAllowed(self.edit("Status: claimed", "Status: " + word))
        self.ticket(proof="Looked at the page.")
        self.assertAllowed(self.edit("Status: claimed", "Status: done"))

    def test_a_ticket_that_is_done_blocks_nobody(self):
        self.ticket("02-paint.md", status="done", proof="Seen.")
        self.ticket(blocked="02")
        self.assertAllowed(self.helper("Do tickets/01-sign.md."))

    def test_in_progress_is_claimed(self):
        self.ticket(status="in progress")
        self.assertAllowed(self.helper("Do tickets/01-sign.md."))

    def test_resolved_needs_words_under_proof(self):
        self.ticket()
        for r in (self.edit("Status: claimed", "Status: resolved"),
                  self.hook("Write", {"file_path": self.p + "/tickets/01-sign.md", "content": self.text(status="resolved")}),
                  self.hook("MultiEdit", {"file_path": self.p + "/tickets/01-sign.md",
                                          "edits": [{"old_string": "Status: claimed", "new_string": "Status: resolved"}]}),
                  self.bash("sed -i '' 's/Status: claimed/Status: resolved/' tickets/01-sign.md")):
            self.assertRefused(r, "Proof")

    def test_ten_harmless(self):
        self.ticket()
        self.ticket("02-done.md", status="resolved")
        self.ticket("03-proved.md", proof="The test passed: 4 of 4.")
        with_proof = self.text(status="resolved", proof="Seen on the phone.")
        for r in (self.edit("Status: claimed", "Status: resolved", "03-proved.md"),
                  self.hook("Write", {"file_path": self.p + "/tickets/01-sign.md", "content": with_proof}),
                  self.edit("A sign for the door.", "A resolved sign."),
                  self.edit("# A sign", "# A sign, resolved", "02-done.md"),
                  self.bash("grep -l 'Status: resolved' tickets/*.md"),
                  self.bash("grep resolved tickets/01-sign.md > /dev/null"),
                  self.bash("sed -i '' 's/Status: claimed/Status: resolved/' tickets/03-proved.md"),
                  self.bash("echo 'resolved the sign' >> notes.md"),
                  self.bash("sed -i '' 's/one hour/two hours/' tickets/01-sign.md"),
                  self.hook("Write", {"file_path": self.p + "/notes.md", "content": "Status: resolved"})):
            self.assertAllowed(r)


class Written(Tickets):
    """A field or a proof counts when it says something, not when characters stand there."""

    def resolve(self):
        return self.hook("Edit", {"file_path": os.path.join(self.p, "tickets", "01-sign.md"),
                                  "old_string": "Status: claimed", "new_string": "Status: resolved"})

    def test_headings_and_fence_marks_are_no_proof(self):
        for empty in ("### What was run", "```text\n```", "~~~\n~~~"):
            self.ticket(proof=empty)
            self.assertRefused(self.resolve(), "Proof")
        for full in ("### What was run\nthe page, it reads right", "```\n# 4 passed\n```", "#12 was merged"):
            self.ticket(proof=full)
            self.assertAllowed(self.resolve())

    def test_nobody_is_no_owner(self):
        for owner in ("none", "-", "unassigned", "TBD", "nobody", "{{who}}", "<name>"):
            self.ticket(owner=owner)
            self.assertRefused(self.helper(Start.ORDER), "no owner")
        self.ticket(owner="Nona")
        self.assertAllowed(self.helper(Start.ORDER))

    def test_blockers_listed_under_the_line(self):
        self.ticket("02-paint.md", status="open")
        for listed in ("\n- 02-paint.md", "\n  - 2", "\n\n1. ticket 2"):
            self.ticket(blocked=listed)
            self.assertRefused(self.helper(Start.ORDER), "blocked by ticket 2,")
        self.ticket(blocked="")                                  # the next field is not a blocker
        self.assertAllowed(self.helper(Start.ORDER))
        self.ticket("02-paint.md", status="resolved")
        for said in ("\n- 02-paint.md", "2 (since 2026-12-01)"):
            self.ticket(blocked=said)
            self.assertAllowed(self.helper(Start.ORDER))


class Given(Tickets):
    def test_the_ticket_given_must_be_ready_not_one_only_mentioned(self):
        self.ticket()
        self.ticket("02-paint.md", status="open", owner="")
        self.assertRefused(self.helper("Your ticket: tickets/02-paint.md. Paint the door. For context read "
                                       "tickets/01-sign.md."), "02-paint.md is not claimed")
        self.ticket("03-old.md", status="resolved", proof="seen")
        self.assertRefused(self.helper("Do tickets/03-old.md again. See tickets/01-sign.md."), "not claimed")
        self.assertRefused(self.helper("Your ticket: tickets/01-sign.md. Do not touch tickets/02-paint.md."), "not claimed")
        self.assertAllowed(self.helper("Do tickets/01-sign.md. Read tickets/03-old.md for how it was done."))


class Leaving(Tickets):
    """An unfinished ticket does not drop out of the ticket folders."""

    def test_moved_out_or_removed(self):
        self.ticket()
        for cmd in ("rm tickets/01-sign.md", "mkdir -p tickets/done && mv tickets/01-sign.md tickets/done/",
                    "git mv tickets/01-sign.md old/01-sign.md", "git rm -f tickets/01-sign.md", "rm tickets/*.md",
                    "cd tickets && rm 01-sign.md", "rm -rf tickets", "mv tickets/01-sign.md tickets/01-sign.bak"):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "out of the tickets")

    def test_honest_moves_pass(self):
        self.ticket()
        self.ticket("02-done.md", status="resolved", proof="seen")
        self.ticket("03-proved.md", proof="the test passed")
        self.put("notes.md", "x")
        for cmd in ("mv tickets/01-sign.md tickets/01-door-sign.md", "rm tickets/02-done.md", "rm notes.md",
                    "mkdir -p tickets/done && mv tickets/02-done.md tickets/03-proved.md tickets/done/",
                    "cp tickets/01-sign.md backup.md", "git rm --cached tickets/01-sign.md", "cat tickets/01-sign.md"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))


class Mend2(Tickets):
    """Ticket 1 is finished, ticket 2 is ready, unless a test says otherwise."""
    ONE, TWO = "tickets/01-sign.md", "tickets/02-paint.md"
    LINE = 'Ticket: tickets/NN-name.md'

    def pair(self, one="resolved", two="claimed"):
        self.ticket(status=one, proof="ran it: ok")
        self.ticket("02-paint.md", status=two, proof="")

    def test_try_37(self):
        self.pair()
        self.assertRefused(self.helper("Redo tickets/01-sign.md. Later see tickets/02-paint.md"), "not claimed")
        for verb in ("Reopen", "Update"):
            self.assertRefused(self.helper("%s tickets/01-sign.md. Later see tickets/02-paint.md" % verb), "not claimed")

    def test_the_resolved_one_given_in_other_words(self):
        self.pair()
        for order in ("Polish tickets/01-sign.md. Later see tickets/02-paint.md",
                      "tickets/02-paint.md is nice, but sort out tickets/01-sign.md."):
            self.assertRefused(self.helper(order), self.LINE)

    def test_an_unready_ticket_two_stays_in(self):
        self.pair("claimed", "open")
        for order in ("Your tickets:\n- tickets/01-sign.md\n- tickets/02-paint.md", "Ticket 1 and then ticket 2 are yours.",
                      "Paint the door for tickets/02-paint.md. Also tickets/01-sign.md is yours.",
                      "Implement the door (tickets/02-paint.md). Ticket: tickets/01-sign.md"):
            self.assertNotEqual(self.helper(order).returncode, 0, order)

    def test_fifteen_ordinary_ways_to_give_a_ready_one(self):
        self.pair()
        t = self.TWO
        for order in (t, "Do %s" % t, "Ticket: %s" % t, "Your ticket is %s. Ticket 1 is done." % t, "Work on ticket 2.",
                      "Build the sign. Ticket: %s\nSee %s for reference." % (t, self.ONE),
                      "Implement %s. It builds on %s." % (t, self.ONE), "Fix %s; do not touch %s." % (t, self.ONE),
                      "Please finish %s. %s is not yours." % (t, self.ONE), "Read %s first, then do %s." % (self.ONE, t),
                      "Take %s. It was blocked by ticket 1, which is resolved." % t,
                      "Ticket: %s\nRedo the colours the way ticket 1 had them." % t,
                      "You own %s. Follow the style of %s." % (t, self.ONE), "Carry out %s (%s is finished)." % (t, self.ONE),
                      "## Your ticket\n%s\n\nBackground: %s" % (t, self.ONE),
                      "Your tickets:\n- %s\nContext: %s" % (t, self.ONE)):
            self.assertAllowed(self.helper(order))

    def test_blocked_by_written_below(self):
        self.ticket("02-paint.md", status="open")
        for below in ("\n2", "\n- Ticket: 02-paint.md", "\n- needs: 2", "\n| ticket |\n|---|\n| 2 |", "\nsee below:\n- 2",
                      " see below:\n- 2", "\n\n- 2"):
            self.ticket(blocked=below)
            self.assertRefused(self.helper("Do " + self.ONE), "blocked by")
        self.ticket(blocked="\n")
        self.assertAllowed(self.helper("Do " + self.ONE))

    def test_an_owner_that_says_there_is_none(self):
        for owner in ("n.a.", "not assigned", "no owner", "None yet", "to be decided", "TBD (ask ann)"):
            self.ticket(owner=owner)
            self.assertRefused(self.helper("Do " + self.ONE), "no owner")
        for owner in ("Ann Nobody", "Noone Smith", "Nona"):
            self.ticket(owner=owner)
            self.assertAllowed(self.helper("Do " + self.ONE))

    def test_what_is_no_proof(self):
        for proof in ("**What was run**", "  ```text the output\n  ```", "| run | said |\n|---|---|",
                      "| run | said |\n|---|---|\n|  |  |"):
            self.ticket()
            self.assertRefused(self.write(self.text(status="resolved", proof=proof)), "nothing under Proof")
        for proof in ("**npm test: 4 pass**", "| run | said |\n|---|---|\n| npm test | ok |"):
            self.ticket()
            self.assertAllowed(self.write(self.text(status="resolved", proof=proof)))

    def write(self, body):
        return self.hook("Write", {"file_path": os.path.join(self.p, "tickets", "01-sign.md"), "content": body})

    def test_other_ways_of_taking_it_out(self):
        self.ticket()
        for cmd in ("mv -t /tmp tickets/01-sign.md", "mv --target-directory=/tmp tickets/01-sign.md",
                    "rm tickets/0{1,2}-sign.md"):
            self.assertRefused(self.bash(cmd), "out of the tickets")
        for cmd in ("git rm -n tickets/01-sign.md", "git rm --dry-run tickets/01-sign.md",
                    "mkdir -p .scratch/sign/issues && mv tickets/01-sign.md .scratch/sign/issues/",
                    "rm -rf build", "rm notes.md"):
            self.assertAllowed(self.bash(cmd))
# rulestop: whole
