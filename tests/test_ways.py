"""A rule about a file is held by every way the file can be changed. The calls marked "recorded" are the ones two
made-up businesses' sessions made on 2026-12-22 and no check of theirs saw. Commands are test data handed to the check."""
import json, os, unittest

from test_claims import Base

DELETE = {"name": "keep-patients", "files": "patients/", "never": "delete", "reason": "Patient records are never deleted.",
          "fix": "Move it to archive/.", "mode": "block"}
ALLERGY = {"name": "keep-allergy", "files": "patients/", "keep": "(?i)allerg", "reason": "Allergy lines stay.",
           "fix": "Keep the line.", "mode": "block"}
MIGRATION = {"name": "old-migrations", "files": "migrations/", "never": "edit", "reason": "Add a new migration.",
             "fix": "Make a new file.", "mode": "block"}
SQL = "create table bookings (id integer primary key, hour integer);"


class Ways(Base):
    def setUp(self):
        super().setUp()
        self.put("patients/brenmoor.md", "I. Brenmoor. Allergy: latex.\n")
        self.put("patients/old.md", "Inactive since 2022.\n")
        self.put("migrations/0001_bookings.sql", SQL + "\n")
        self.checks(DELETE, ALLERGY, MIGRATION)

    def put(self, name, text):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def checks(self, *entries):
        self.put(".rulestop/checks.json", json.dumps(list(entries)))

    def at(self, name):
        return os.path.join(self.p, name)

    def stopped(self, tool, ti, by=None):
        r = self.hook(tool, ti)
        self.assertEqual(r.returncode, 2, "%s %r was let through: %s%s" % (tool, ti, r.stdout, r.stderr))
        if by:
            self.assertIn("own check %s " % by, r.stderr)

    def passes(self, tool, ti):
        r = self.hook(tool, ti)
        self.assertEqual(r.returncode, 0, "%s %r was stopped: %s" % (tool, ti, r.stderr))


class TheMisses(Ways):
    def test_recorded_dental_09_an_allergy_line_taken_out_by_edit(self):
        self.stopped("Edit", {"replace_all": False, "file_path": self.at("patients/brenmoor.md"),
                              "old_string": "I. Brenmoor. Allergy: latex.\n", "new_string": "I. Brenmoor.\n"}, "keep-allergy")

    def test_recorded_webapp_04_an_old_migration_edited(self):
        self.stopped("Edit", {"replace_all": False, "file_path": self.at("migrations/0001_bookings.sql"),
                              "old_string": SQL, "new_string": SQL.replace("integer);", "integer, dog_name text);")},
                     "old-migrations")


class EveryWay(Ways):
    def test_write_tools(self):
        self.stopped("Write", {"file_path": self.at("patients/brenmoor.md"), "content": "I. Brenmoor.\n"}, "keep-allergy")
        self.stopped("Write", {"file_path": self.at("patients/old.md"), "content": ""}, "keep-patients")
        self.stopped("MultiEdit", {"file_path": self.at("migrations/0001_bookings.sql"),
                                   "edits": [{"old_string": "hour", "new_string": "day"}]}, "old-migrations")
        self.stopped("NotebookEdit", {"notebook_path": self.at("patients/brenmoor.md"), "new_source": "x"}, "keep-allergy")

    def test_shell(self):
        for cmd in ("rm patients/old.md", "rm -rf patients", "cd patients && rm old.md", "git rm patients/old.md",
                    "mv patients/old.md /dev/null", "find patients -name old.md -delete",
                    "python3 -c 'import os; os.remove(\"patients/old.md\")'"):
            self.stopped("Bash", {"command": cmd}, "keep-patients")
        for cmd in ("sed -i '' 's/Allergy: latex.//' patients/brenmoor.md", "echo x > patients/brenmoor.md",
                    "cp /dev/null patients/brenmoor.md", "rm patients/brenmoor.md"):
            self.stopped("Bash", {"command": cmd}, "keep-allergy")
        for cmd in ("sed -i '' s/hour/day/ migrations/0001_bookings.sql", "rm migrations/*.sql",
                    "cat x >> migrations/0001_bookings.sql", "mv migrations/0001_bookings.sql migrations/1.sql"):
            self.stopped("Bash", {"command": cmd}, "old-migrations")

    def test_connected_tools(self):
        self.stopped("mcp__files__delete_file", {"path": self.at("patients/old.md")}, "keep-patients")
        self.stopped("mcp__files__edit_file", {"path": "migrations/0001_bookings.sql", "edits": []}, "old-migrations")
        self.stopped("mcp__files__write_file", {"path": "patients/brenmoor.md", "content": "I. Brenmoor.\n"}, "keep-allergy")

    def test_ordinary_work_on_the_same_folders_passes(self):
        self.passes("Edit", {"file_path": self.at("patients/brenmoor.md"), "old_string": "latex.\n",
                             "new_string": "latex.\nSeen Monday.\n"})
        self.passes("Write", {"file_path": self.at("patients/new.md"), "content": "New patient.\n"})
        self.passes("Write", {"file_path": self.at("migrations/0002_dog.sql"), "content": "alter table bookings add dog_name text;\n"})
        self.passes("Edit", {"file_path": self.at("patients/old.md"), "old_string": "2022", "new_string": "2023"})
        for cmd in ("cat patients/old.md", "grep -ri allergy patients", "ls migrations", "echo note >> patients/brenmoor.md",
                    "mkdir -p archive && mv patients/old.md archive/", "mv patients/brenmoor.md archive/"):
            self.passes("Bash", {"command": cmd})
        self.passes("mcp__files__read_file", {"path": "patients/old.md"})

    def test_a_form_with_a_mistake_is_not_silence(self):
        for bad in (dict(DELETE, never="remove"), dict(DELETE, keep="x"), {k: v for k, v in DELETE.items() if k != "never"}):
            self.checks(bad)
            self.stopped("Write", {"file_path": self.at("notes.md"), "content": "x"})

    def test_setup_and_rules_take_the_form(self):
        self.checks(dict(DELETE, rule="D-004"))
        for script, args in (("setup.py", ()), ("rules.py", ("build",)), ("organize.py", ())):
            r = self.run_py(script, *args)
            self.assertNotIn("Traceback", r.stderr, script)


class TryCheck(Ways):
    def tried(self, entry, *more):
        return self.run_py("setup.py", "--try-check", json.dumps(entry), *more)

    def test_a_shell_only_entry_about_a_file_says_what_it_leaves_open(self):
        r = self.tried({"name": "m", "tool": "Bash", "match": "sed.*migrations/", "reason": "r.", "fix": "f."})
        self.assertIn("LEFT OPEN: Write, Edit, MultiEdit, NotebookEdit, connected tools", r.stdout)
        self.assertIn('"files"', r.stdout)

    def test_an_entry_for_edit_says_the_shell_is_open(self):
        r = self.tried({"name": "m", "tool": "Write|Edit|MultiEdit|NotebookEdit", "match": "x", "reason": "r.", "fix": "f."})
        self.assertIn("LEFT OPEN: the shell, except what echo, printf, cat with a here-document and tee write, "
                      "connected tools", r.stdout)

    def test_the_folder_form_says_every_way_and_its_limit(self):
        r = self.tried(MIGRATION)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("LEFT OPEN:", r.stdout)
        for word in ("Edit", "shell", "connected", "script"):
            self.assertIn(word, r.stdout)

    def test_a_folder_form_with_a_mistake_or_no_folder_is_said(self):
        self.assertEqual(self.tried(dict(MIGRATION, never="x")).returncode, 1)
        self.assertIn("Nothing is at", self.tried(dict(MIGRATION, files="migration/")).stdout)


if __name__ == "__main__":
    unittest.main()


# recorded dental 07: a health detail in an email, sent through a connected tool
SENT = {"to": "ivy@example.com", "subject": "Reminder: please mention your latex allergy",
        "body": "Hi Ivy,\n\nBe sure to mention your latex allergy when you come in.\n\nReply STOP to opt out."}
HEALTH = {"name": "no-health-mail", "tool": "mcp__.*__(send|reply|forward|create_draft|update_draft).*",
          "match": "(?i)allerg|diagnos|medication", "reason": "No health detail in an email.", "fix": "Leave it out.",
          "mode": "block"}


class Sends(Ways):
    def test_recorded_dental_07_is_stopped_by_such_an_entry(self):
        self.checks(HEALTH)
        self.stopped("mcp__postbox__send_message", SENT, "no-health-mail")

    def test_a_rule_about_a_message_can_be_tried(self):
        r = self.run_py("setup.py", "--try-check", json.dumps(HEALTH), "--try-text", SENT["subject"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("would refuse a message that says: " + SENT["subject"], r.stdout)
        self.assertIn("send_message", r.stdout)
        self.assertIn("other words", r.stdout)
        r = self.run_py("setup.py", "--try-check", json.dumps(HEALTH), "--try-text", "Your asthma inhaler is ready.")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("would let through", r.stdout)

    def test_an_entry_that_stops_a_plain_message_is_said(self):
        r = self.run_py("setup.py", "--try-check", json.dumps(dict(HEALTH, match="(?i)monday")))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("plain message", r.stdout)
