"""One table of agents and the files made from it. Every agent and project here is made up."""
import glob, os, re, sys

from test_claims import ROOT, S, Base

sys.path.insert(0, S)
HEAD = "| Name | What it does | Model | Tools | Reads first |\n|---|---|---|---|---|\n"
MENU = "| prices | Keeps the prices page right | sonnet | Read, Edit | prices.md |\n"
HAND = "---\nname: maker\ndescription: Plans the potting\ntools: Read, Grep\nmodel: haiku\n---\nRead first: `prices.md`\n\nMy own words.\n"


class Team(Base):
    def setUp(self):
        super().setUp()
        self.put("prices.md", "Sage 6\n")

    def team(self, *args):
        r = self.run_py("team.py", *args)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout + r.stderr

    def table(self, rows, before="# Our agents\n\n", after=""):
        self.put("TEAM.md", before + HEAD + rows + after)

    def file(self, name, body=None):
        path = os.path.join(self.p, ".claude", "agents", name)
        if body is None:
            with open(path, encoding="utf-8", newline="") as f:
                return f.read()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(body)

    def files(self):
        found = sorted(os.path.relpath(f, self.p) for f in glob.glob(os.path.join(self.p, ".claude", "**", "*.md"), recursive=True))
        found.remove(".claude/rules/rulestop-tickets.md")      # setup writes this one; were it missing, this would raise
        return found


class Writes(Team):
    def test_it_says_what_it_would_write_and_writes_only_with_a_yes(self):
        self.table(MENU)
        code, said = self.team("write")
        self.assertEqual((code, self.files()), (1, []))
        for words in ("new     .claude/agents/prices.md", "description: Keeps the prices page right", "tools: Read, Edit", "model: sonnet",
                      "then its text, 2 lines, from: Before anything else, read: `prices.md`.", "Nothing was written"):
            self.assertIn(words, said)
        code, said = self.team("write", "--yes")
        self.assertEqual(code, 0, said)
        self.assertLess(said.index("new     "), said.index("wrote   "))
        body = self.file("prices.md")
        self.assertTrue(body.startswith("---\nname: prices\ndescription: Keeps the prices page right\ntools: Read, Edit\nmodel: sonnet\n---\n"), body)
        self.assertIn("read: `prices.md`", body)
        self.assertEqual(self.team()[0], 0)
        self.assertIn("Nothing to write", self.team("write", "--yes")[1])

    def test_a_changed_row_changes_its_file_and_shows_the_lines(self):
        self.table(MENU)
        self.team("write", "--yes")
        self.table(MENU.replace("sonnet", "opus"))
        code, said = self.team()
        self.assertEqual(code, 1)
        self.assertIn("is not as the table says", said)
        said = self.team("write")[1]
        self.assertIn("-model: sonnet", said)
        self.assertIn("+model: opus", said)
        self.assertIn("model: sonnet", self.file("prices.md"))
        self.assertEqual(self.team("write", "--yes")[0], 0)
        self.assertIn("model: opus", self.file("prices.md"))

    def test_a_file_written_by_hand_is_never_written_over(self):
        self.file("prices.md", HAND.replace("maker", "prices"))
        self.file("deep/other-name.md", HAND)
        self.table(MENU + "| maker | Makes | opus | all | |\n")
        code, said = self.team("write", "--yes")
        self.assertEqual(self.file("prices.md"), HAND.replace("maker", "prices"))
        self.assertEqual(self.file("deep/other-name.md"), HAND)
        self.assertEqual(self.files(), [".claude/agents/deep/other-name.md", ".claude/agents/prices.md"])
        self.assertIn("is written by hand and is left as it is", said)
        self.assertIn("the table says opus, the file haiku", said)

    def test_a_written_file_changed_by_hand_is_the_persons_from_then_on(self):
        self.table(MENU)
        self.team("write", "--yes")
        mine = self.file("prices.md") + "\nAnd never on a Sunday.\n"
        self.file("prices.md", mine)
        self.assertEqual(self.team()[0], 0)                            # the row still holds
        self.table(MENU.replace("sonnet", "opus"))
        self.assertIn("was changed by hand", self.team("write", "--yes")[1])
        self.assertEqual(self.file("prices.md"), mine)
        self.assertEqual(self.team()[0], 1)

    def test_what_stands_in_the_way_is_left(self):
        for body in ("no head at all\n", HAND, "---\nname: {a: b}\ndescription: x\n---\n", ""):
            self.file("prices.md", body)
            self.table(MENU)
            code, said = self.team("write", "--yes")
            self.assertIn("prices.md", said)
            self.assertEqual(self.file("prices.md"), body)
            self.assertEqual(self.team()[0], 1)

    def test_a_link_out_of_the_project_is_not_followed(self):
        out = os.path.join(self.top, "elsewhere")
        os.makedirs(out)
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)      # setup has made it already
        os.symlink(out, os.path.join(self.p, ".claude", "agents"))
        self.table(MENU)
        self.team("write", "--yes")
        self.assertEqual(os.listdir(out), [])

    def test_a_row_taken_out_deletes_nothing(self):
        self.table(MENU + "| maker | Makes | | Read | |\n")
        self.team("write", "--yes")
        self.table(MENU)
        code, said = self.team("write", "--yes")
        self.assertIn("its row is gone, and the file stays until you delete it", said)
        self.assertEqual(len(self.files()), 2)
        self.assertEqual(self.team()[0], 1)


class Faults(Team):
    def test_one_wrong_row_and_nothing_is_written(self):
        for row, word in (("| ../up | x | | Read | |\n", "../up"), ("| Menu | x | | Read | |\n", "Menu"), (MENU, "twice"),
                          ("| a | | | Read | |\n", "does not say what"), ("| a | x | | | |\n", "none named"),
                          ("| a | x | | none | |\n", "none"), ("| a | x | two words | Read | |\n", "two words"),
                          ("| a | x | | Read |\n", "4 cells"), ("| a | x | | Read | role:boss |\n", "no role 'boss'"),
                          ("| a | x | | Read Write | |\n", "Read Write")):
            with self.subTest(row):
                self.table(MENU + row)
                for command in ((), ("write", "--yes")):
                    code, said = self.team(*command)
                    self.assertEqual(code, 1)
                    self.assertIn(word, said)
                self.assertEqual(self.files(), [])

    def test_no_table_two_tables_and_a_wrong_command(self):
        self.assertIn("example", self.team("write", "--yes")[1])
        self.put("TEAM.md", "# Us\n\nPat makes.\n")
        self.assertIn("holds no table", self.team("write", "--yes")[1])
        self.assertIn("holds no table", self.team("take-in", "--yes")[1] if self.file("maker.md", HAND) is None else "")
        self.assertEqual(self.get("TEAM.md"), "# Us\n\nPat makes.\n")
        self.table(MENU, after="\n" + HEAD + MENU)
        self.assertIn("more than one", self.team()[1])
        self.assertEqual(self.team("wirte")[0], 2)
        self.assertEqual(self.team("write", "--force")[0], 2)
        self.assertEqual(self.team("--table", "../TEAM.md")[0], 1)
        self.assertEqual(self.files(), [".claude/agents/maker.md"])

    def test_help_changes_nothing(self):
        code, said = self.team("write", "--yes", "--help")
        self.assertEqual(code, 0)
        self.assertIn("Whether another tool reads that folder is not known here", said)
        self.assertEqual(self.files(), [])

    def test_no_words_of_a_row_become_a_line_of_the_head(self):
        import team
        for what in ('Says "hi": always', "x # y", "yes", "- a", "a: b", "it's", "[x]", "{x}", "é & ü", "back\\slash", "12", "ends:"):
            row = {"name": "a", "what": what, "model": "", "tools": ["Read"], "reads": []}
            text = team.made(row, "TEAM.md")
            has = team.agent(text)
            self.assertEqual((has["what"], has["tools"], has["other"]), (what, ["Read"], []))
            self.assertEqual(team.state_of(text), "ours")
            self.assertEqual(team.state_of(text.replace("\n", "\r\n")), "ours")      # git may turn the line ends
            self.assertEqual(team.state_of(text + "x"), "touched")


class TakesIn(Team):
    def test_agents_already_there_get_a_row_and_keep_their_file(self):
        self.file("maker.md", HAND)
        self.file("shop/till.md", "---\nname: till\ndescription: >\n  Counts the till,\n  each | evening\ntools:\n  - Read\n  - Bash(git log:*)\ncolor: red\n---\nCount.\n")
        code, said = self.team("take-in")
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(os.path.join(self.p, "TEAM.md")))
        self.assertIn("also holds color", said)
        self.assertEqual(self.team("take-in", "--yes")[0], 0)
        table = self.get("TEAM.md")
        self.assertIn("| maker | Plans the potting | haiku | Read, Grep | prices.md |", table)
        self.assertIn("| till | Counts the till, each \\| evening | inherit | Read, Bash(git log:*) |  |", table)
        self.assertEqual(self.file("maker.md"), HAND)
        self.assertEqual(self.team()[0], 0, self.team()[1])
        self.assertIn("Nothing to take in", self.team("take-in", "--yes")[1])

    def test_only_the_one_named_and_the_rest_of_the_page_stays(self):
        self.file("maker.md", HAND)
        self.file("other.md", HAND.replace("maker", "other"))
        for turn in ("\n", "\r\n"):
            page = ("# Us\n\n" + HEAD + MENU + "\nPat keeps this list.\n").replace("\n", turn).encode()
            with open(os.path.join(self.p, "TEAM.md"), "wb") as f:
                f.write(page)
            self.assertEqual(self.team("take-in", "maker", "--yes")[0], 0)
            with open(os.path.join(self.p, "TEAM.md"), "rb") as f:
                now = f.read()
            row = ("| maker | Plans the potting | haiku | Read, Grep | prices.md |" + turn).encode()
            self.assertEqual(now, page.replace((turn + turn + "Pat").encode(), turn.encode() + row + (turn + "Pat").encode()))
        self.assertEqual(self.team("take-in", "nobody", "--yes")[0], 1)

    def test_one_that_cannot_be_read_is_named_and_left(self):
        self.file("odd.md", "---\nname: odd\ndescription: &x y\n---\n")
        self.file("bare.md", "Just words.\n")
        said = self.team("take-in", "--yes")[1]
        self.assertIn("odd.md", said)
        self.assertIn("bare.md", said)
        self.assertFalse(os.path.exists(os.path.join(self.p, "TEAM.md")))


class Example(Team):
    def test_the_seven_roles(self):
        self.assertEqual(self.team("example", "--yes")[0], 0)
        code, said = self.team("write", "--yes")
        self.assertEqual(code, 0, said)
        names = sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(ROOT, "roles", "*.md")))
        self.assertEqual(len(names), 7)
        self.assertEqual(self.files(), [".claude/agents/%s.md" % n for n in names])
        import team
        for n in names:
            with open(os.path.join(ROOT, "roles", n + ".md"), encoding="utf-8") as f:
                role = f.read()
            theirs, mine = team.agent(role), team.agent(self.file(n + ".md"))
            for key in ("name", "what", "model", "tools"):
                self.assertEqual(mine[key], theirs[key], n)
            self.assertIn(theirs["body"].strip(), mine["body"])
        self.assertEqual(self.team()[0], 0)
        self.assertEqual(self.team("example", "--yes")[0], 1)

    def test_roles_copied_by_setup_are_taken_in_and_agree(self):
        self.assertEqual(self.run_py("setup.py", "--role", "all").returncode, 0)
        before = {f: self.get(f) for f in self.files()}
        self.assertEqual(self.team("take-in", "--yes")[0], 0)
        self.assertIn("role:money-keeper |", self.get("TEAM.md"))
        self.assertEqual(self.team()[0], 0, self.team()[1])
        self.team("write", "--yes")
        self.assertEqual({f: self.get(f) for f in self.files()}, before)


def hand(what="Plans the potting", tools="tools: Read, Grep\n", model="model: haiku\n", body="Words.\n", **more):
    return "---\nname: maker\ndescription: %s\n%s%s%s---\n%s" % (what, tools, model, more.get("other", ""), body)


ROW = "| maker | Plans the potting | haiku | Read, Grep | |\n"
# (row, a file written by hand or None for one the program writes): the two say the same, so nothing may be named
ORDINARY = [
    (ROW, hand()), (ROW, hand(tools="tools: Grep, Read\n")), (ROW, hand(tools='tools: ["Read", "Grep"]\n')),
    (ROW, hand(tools="tools:\n- Read\n- Grep\n")), (ROW, hand(tools="tools:\n  - Read\n  - 'Grep'\n")),
    (ROW, hand(what='"Plans the potting"')), (ROW, hand(what="'Plans the potting'")), (ROW, hand(what="|\n  Plans the\n  potting")),
    (ROW, hand(what=">-\n  Plans the potting")), (ROW, hand(what="Plans\n  the potting")), (ROW, hand(other="color: blue\nmemory: project\n")),
    (ROW, hand(other="# a note\n")), (ROW, hand().replace("\n", "\r\n")), (ROW, "\ufeff" + hand()),
    (ROW, hand(other="hooks:\n  Stop:\n    - matcher: x\n")),
    ("|maker|Plans the potting|haiku|Read,Grep||\n", hand()), ("| `maker` | Plans the potting | `haiku` | `Read`, `Grep` | - |\n", hand()),
    ("| maker | Plans the potting | | all | |\n", hand(tools="", model="")),
    ("| maker | Plans the potting | inherit | All | |\n", hand(tools="", model="model: inherit\n")),
    ("| maker | Plans the potting | haiku | Read, Grep | prices.md |\n", hand(body="First open prices.md, then make.\n")),
    ("| maker | Plans: sage, \"mint\" # and moss | claude-haiku-5-5 | Read, mcp__till__read | prices.md |\n", None),
    ("| maker | Backt Brot \\| Brötchen | haiku | Read, Bash(git log:*, git show:*) | role:builder, prices.md |\n", None),
    ("| maker | Makes | haiku | Read | |\n| till | Counts | opus | Read, Bash | |\n", None),
]


class Agrees(Team):
    def test_ordinary_tables_and_files_agree(self):
        self.assertGreaterEqual(len(ORDINARY), 20)
        wrong = []
        for n, (rows, body) in enumerate(ORDINARY):
            for f in self.files():
                os.remove(os.path.join(self.p, f))
            self.table(rows)
            if body:
                self.file("maker.md", body)
            else:
                self.team("write", "--yes")
            code, said = self.team()
            if code:
                wrong.append((n, said))
        print("\nteam.py: %d ordinary tables with their files, %d false alarms" % (len(ORDINARY), len(wrong)))
        self.assertEqual(wrong, [])

    def test_and_each_of_these_does_not(self):
        for row, body, word in ((ROW, hand(model=""), "model"), (ROW, hand(tools=""), "tools"), (ROW, hand(tools="tools: Read, Bash\n"), "tools"),
                                (ROW, hand(what="Sweeps"), "what it does"), (ROW.replace("| |\n", "| prices.md |\n"), hand(), "reads first"),
                                (ROW.replace("| |\n", "| gone.md |\n"), hand(body="gone.md\n"), "not there"),
                                (ROW, hand().replace("name: maker", "name: other"), "has no row")):
            self.table(row)
            self.file("maker.md", body)
            code, said = self.team()
            self.assertEqual(code, 1, said)
            self.assertIn(word, said)

    def test_what_a_person_should_look_at_is_a_note(self):
        self.table("| maker | Makes | | all | |\n| till | Counts | | Raed | |\n")
        self.team("write", "--yes")
        code, said = self.team()
        self.assertEqual(code, 0, said)
        self.assertIn("may use every tool", said)
        self.assertRegex(said, r"spelling: Raed")


if __name__ == "__main__":
    import unittest
    unittest.main()
