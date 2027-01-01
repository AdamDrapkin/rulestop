"""Two columns of the table: whom an agent works as and whom it reports to. Every agent here is made up."""
import unittest

from test_team import Team

HEAD = "| Name | What it does | Model | Tools | Reads first | Works as | Reports to |\n|---|---|---|---|---|---|---|\n"
SITE = "| site | Builds the pages | | Read | | %s | lead |\n"
FORMS = "| forms | Builds the forms | | Read | | %s | lead |\n"


class Roles(Team):
    def put_rows(self, rows):
        self.put("TEAM.md", "# Our agents\n\n" + HEAD + rows)

    def test_a_role_changes_no_agent_file(self):
        self.put_rows(SITE % "" + FORMS % "")
        self.assertEqual(self.team("write", "--yes")[0], 0)
        was = self.file("site.md"), self.file("forms.md")
        self.put_rows(SITE % "builder" + FORMS % "builder")
        code, said = self.team("write", "--yes")
        self.assertIn("Nothing to write", said)
        self.assertEqual((self.file("site.md"), self.file("forms.md")), was)
        self.assertNotIn("one makes and one checks", said)

    def test_a_maker_and_its_checker_in_one_role_is_warned_of(self):
        self.put_rows(SITE % "builder" + "| proof | Checks the pages | | Read | | builder | |\n")
        self.assertIn("one makes and one checks", self.team()[1])

    def test_who_may_send_and_who_may_not_in_one_role_is_warned_of(self):
        self.put_rows(SITE % "builder" + "| post | Sends the letters | | Read | | builder | |\n")
        self.assertIn("may spend, send or publish", self.team()[1])

    def test_a_table_made_before_still_takes_rows(self):
        self.table("| menu | Keeps the menu page right | sonnet | Read, Edit | menu.md |\n")
        self.file("maker.md", "---\nname: maker\ndescription: Makes\ntools: Read\n---\nText.\n")
        self.assertEqual(self.team("take-in", "--yes")[0], 0)
        self.assertNotIn("faults", self.team()[1])

    def test_a_new_table_has_the_two_columns(self):
        self.assertEqual(self.team("example", "--yes")[0], 0)
        with open(self.p + "/TEAM.md", encoding="utf-8") as f:
            self.assertIn("| Reads first | Works as | Reports to |", f.read())


if __name__ == "__main__":
    unittest.main()
