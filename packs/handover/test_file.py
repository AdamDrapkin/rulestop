"""The handover file with named parts, and what a new session is given. Made-up files."""
import json, os, time, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_handover import EDIT, Handover
from test_claims import ROOT

PARTS = ("Asked", "Done and how it was checked", "Not done", "Waiting on the person", "Next step", "Files")


def full(**change):
    body = dict(zip(PARTS, ('"a price list for the shop window"', "Wrote `prices.md`; read it through.", "The menu page.",
                            "Which paper size?", "Lay out the menu page from `prices.md`.", "- `prices.md`")))
    body.update({k.replace("_", " "): v for k, v in change.items()})
    return "# Handover\n\n" + "".join("## %s\n%s\n\n" % (k, v) for k, v in body.items() if v is not None)


class File(Handover):
    def setUp(self):
        super().setUp()
        self.settings(handover_file="HANDOVER.md")
        self.file("prices.md", "cards 10\n", old=True)
        self.sh("git add -A && git commit -q -m base")
        self.start()

    def write(self, body):
        self.file("HANDOVER.md", body)

    def command(self, *args):
        r = self.run_py("handover.py", *args)
        return r.returncode, r.stdout + r.stderr

    def given(self, **more):
        r = self.run_py("handover.py", "start", stdin=json.dumps(dict({"hook_event_name": "SessionStart",
                        "source": "startup", "cwd": self.p}, **more)))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def test_the_command_makes_the_template_and_overwrites_nothing(self):
        os.remove(os.path.join(self.p, "HANDOVER.md"))
        code, said = self.command("new")
        self.assertEqual(code, 0, said)
        with open(os.path.join(self.p, "HANDOVER.md")) as f:
            body = f.read()
        for part in PARTS:
            self.assertIn("## %s\n" % part, body)
        code, said = self.command("check")
        self.assertEqual(code, 1, said)
        self.assertIn('"Next step" is empty', said)
        self.write("mine\n")
        self.assertIn("kept", self.command("new")[1])
        with open(os.path.join(self.p, "HANDOVER.md")) as f:
            self.assertEqual(f.read(), "mine\n")

    def test_a_full_file_passes(self):
        self.write(full())
        self.assertEqual(self.command("check")[0], 0, self.command("check")[1])
        self.assertEqual(self.said("Here it is."), "")

    def test_each_part_is_looked_for(self):
        for part in PARTS:
            key = part.replace(" ", "_")
            self.write(full(**{key: None}))
            self.assertIn('"%s" is missing' % part, self.command("check")[1])
            self.write(full(**{key: ""}))
            self.assertIn('"%s" is empty' % part, self.command("check")[1])

    def run_here(self, command, go=True):
        """A shell command of this conversation: looked at first, then run."""
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p,
                                                      "tool_name": "Bash", "tool_input": {"command": command}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        if go:
            self.assertEqual(self.sh(command).returncode, 0)

    def test_a_copy_that_keeps_the_old_files_date_is_a_save(self):
        """PowerShell's cp keeps it, as mv and cp -p do: seen with Codex, Gemini and Copilot on Windows."""
        for how in ("cp -p", "mv"):
            with self.subTest(how):
                self.file("draft.md", full(Next_step=None), old=True)
                self.run_here("%s draft.md HANDOVER.md" % how)
                self.assertIn("handover/parts", self.said("Here it is."))
                self.assertEqual(self.said("Here it is."), "")               # said once for each save
                self.file("draft.md", full(), old=True)
                os.utime(os.path.join(self.p, "draft.md"), (1000000, 1000000))
                self.run_here("%s draft.md HANDOVER.md" % how)
                self.sh("rm -f draft.md")
                self.assertEqual(self.said("Here it is."), "")

    def test_an_old_handover_that_was_only_read_or_not_written_is_not_this_conversations(self):
        self.file("HANDOVER.md", full(Next_step=None), old=True)
        self.start("t")
        self.run_here("cat HANDOVER.md")
        self.run_here("cp -p nothing.md HANDOVER.md", go=False)              # refused or failed: the file stayed
        self.assertEqual(self.said("Here it is."), "")

    def test_uncommitted_work(self):
        self.write(full())
        self.file("menu.html", "<p>half</p>")
        code, said = self.command("check")
        self.assertEqual(code, 1, said)
        self.assertIn("menu.html", said)
        self.assertIn("handover/uncommitted", self.said("Here it is.", [EDIT]))
        self.write(full(Not_done="The menu page; menu.html is not committed."))
        self.assertEqual(self.command("check")[0], 0)

    def test_a_next_step_that_names_a_file_that_is_not_there(self):
        self.write(full(Next_step="Finish `menu/layout.css` and then poster.md."))
        said = self.command("check")[1]
        self.assertIn("menu/layout.css", said)
        self.assertIn("poster.md", said)
        self.assertIn("handover/next-step", self.said("Here it is.", [EDIT]))
        self.write(full(Next_step="Run `npm test`, then read prices.md at example.com, e.g. today."))
        self.assertEqual(self.command("check")[0], 0, self.command("check")[1])

    def test_a_file_the_next_step_is_to_make_is_not_missed(self):
        self.write(full(Next_step="Write cards/sign.md from `prices.md`.",
                        Files="- `prices.md`\n- cards/sign.md (not yet written)"))
        self.assertEqual(self.command("check")[0], 0, self.command("check")[1])
        self.write(full(Next_step="Make the menu. Then read `menu.css`."))
        self.assertIn("menu.css", self.command("check")[1])

    def test_said_once_for_each_save_and_not_for_free_notes(self):
        self.write(full(Files=""))
        self.assertIn("handover/parts", self.said())
        self.assertEqual(self.said(), "")
        self.write("Just notes.\n")
        self.assertEqual(self.said(), "")

    def test_a_new_session_is_given_two_parts_when_chosen(self):
        self.write(full())
        self.assertEqual(self.given(), "")                          # off until chosen
        self.settings(give_at_start=True)
        said = self.given()
        self.assertIn("Lay out the menu page", said)
        self.assertIn("Which paper size?", said)
        for other in ("a price list for the shop window", "read it through", "The menu page.", "## Files"):
            self.assertNotIn(other, said)
        self.assertEqual(self.given(source="resume"), "")

    def test_a_lead_opened_by_the_relay_is_given_nothing_at_start(self):
        self.write(full())
        self.settings(give_at_start=True)
        self.env["RULESTOP_LEAD"] = "signs"
        self.assertEqual(self.given(), "")
        del self.env["RULESTOP_LEAD"]
        self.assertIn("Lay out the menu page", self.given())

    def test_wrong_and_half_written_files_at_start(self):
        self.settings(give_at_start=True)
        for body in ("", "## Next st", "## Next step\n", "\0\0## Next step"):
            self.write(body)
            self.assertEqual(self.given(), "", repr(body))
        os.remove(os.path.join(self.p, "HANDOVER.md"))
        self.assertEqual(self.given(), "")
        r = self.run_py("handover.py", "start", stdin="not json")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


class Whole(Handover):
    """A new session gets the handover whole, or is told that something is missing and where it stands."""
    def setUp(self):
        Handover.setUp(self)
        self.settings(handover_file="HANDOVER.md")
        self.file("prices.md", "cards 10\n", old=True)
        self.sh("git add -A && git commit -q -m base")
        self.start()
        self.settings(give_at_start=True)

    write, command, given = File.write, File.command, File.given

    def gets(self, body):
        self.write(body)
        return self.given()

    def test_a_long_part_is_whole_or_marked(self):
        self.assertIn("LAST", self.gets(full(Next_step="x " * 700 + "LAST")))
        said = self.gets(full(Waiting_on_the_person="- a question\n" * 900 + "LAST"))
        self.assertIn("CUT HERE", said)
        self.assertIn("Read HANDOVER.md", said)

    def test_a_hash_line_does_not_end_a_part(self):
        for text in ("```\n# LAST\n```", "### Blocking\nLAST", "#12 LAST"):
            self.assertIn("LAST", self.gets(full(Next_step="Do:\n" + text)), text)
            self.assertEqual(self.command("check")[1].count("LAST"), 0)

    def test_a_form_that_is_not_plain_is_given_whole_and_says_why(self):
        for body, why in ((full() + "## Next step\nLAST\n", "written twice"),
                          (full(Next_step=None) + "## Next steps\nLAST\n", "not one of the six"),
                          (full(Next_step="", Waiting_on_the_person="LAST"), '"Next step" is empty'),
                          (full(Files=None, Not_done="LAST"), '"Files" is missing')):
            said = self.gets(body)
            self.assertIn("LAST", said, why)
            self.assertIn(why, said)
        self.write(full() + "## Next step\nLAST\n")
        self.assertIn("written twice", self.command("check")[1])

    def test_a_comment_mark_in_the_text_takes_nothing(self):
        self.assertIn("LAST", self.gets(full(Next_step="Keep `<!--`. LAST. Arrow -->")))

    def test_an_old_one_says_its_age(self):
        self.write(full())
        os.utime(os.path.join(self.p, "HANDOVER.md"), (time.time() - 21 * 86400,) * 2)
        self.assertIn("21 days ago", self.given())

    def test_utf16_is_read_by_start_and_check(self):
        with open(os.path.join(self.p, "HANDOVER.md"), "w", encoding="utf-16") as f:
            f.write(full(Next_step="Caf\u00e9 LAST"))
        self.assertIn("Caf\u00e9 LAST", self.given())
        self.assertNotIn("is missing", self.command("check")[1])

    def test_many_open_names_all_newest_first_and_marks_a_cut_line(self):
        for n in range(14):
            self.sh("mkdir -p handovers")
            path = os.path.join(self.p, "handovers", "j%02d.md" % n)
            self.file("handovers/j%02d.md" % n, "<!-- rulestop handover -->\n" + full(Next_step="word " * 50))
            os.utime(path, (time.time() - (20 - n) * 3600,) * 2)
        said = self.given()
        self.assertIn(" [...]", said)
        self.assertLess(said.index("j13"), said.index("j05"))
        self.assertIn("j00", said)

    def test_handover_file_inside_the_folder_is_listed_once(self):
        self.sh("mkdir -p handovers")
        self.settings(handover_file="handovers/main.md")
        self.file("handovers/main.md", "<!-- rulestop handover -->\n" + full())
        os.remove(os.path.join(self.p, "HANDOVER.md"))
        self.assertNotIn("handovers are open", self.given())

    def test_check_is_not_silenced_by_a_denial_or_a_wording(self):
        self.sh("git add -A && git commit -q -m h")
        self.file("new.py", "x")
        self.write(full(Not_done="Nothing is uncommitted."))
        self.assertIn("not committed", self.command("check")[1])
        self.write(full(Not_done="There are no uncommitted changes."))
        self.assertIn("not committed", self.command("check")[1])
        for done in ("Pushed after the tests passed.", "Commits: deadbeef1234, cafebabe5678.", "In commit hash deadbeef1234."):
            self.write(full(Done_and_how_it_was_checked=done))
            self.assertIn("git: ", self.command("check")[1], done)

    def test_a_name_inside_another_name_is_not_named(self):
        self.file("a.txt", "x")
        self.write(full(Done_and_how_it_was_checked="Read data.txt."))
        self.file("data.txt", "x")
        self.assertIn("a.txt", self.run_py("next_session.py").stdout.split("not committed")[-1])
        self.assertNotIn("is whole", self.run_py("next_session.py").stdout)

    def test_every_way_of_taking_another_s_handover_away_is_seen(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import handover
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        self.sh("mkdir -p handovers")
        self.file("handovers/a.md", "<!-- rulestop handover -->\n" + full())
        script = os.path.join(ROOT, "scripts", "handover.py").replace("\\", "/")
        def seen(*cmds):
            for cmd in cmds:
                self.assertIn("handovers/a.md", handover.written("Bash", {"command": cmd}, self.p), cmd)
        seen("git clean -fdx handovers", "truncate -s 0 handovers/a.md", "dd if=/dev/null of=handovers/a.md",
             "find handovers -name a.md -delete", 'python3 "%s" close a' % script)
        # git's own ways to put a version over it: it has one, and the file has gone on since
        self.sh("git add handovers/a.md && git commit -q -m a && echo more >> handovers/a.md")
        seen("git rm -f handovers/a.md", "git checkout HEAD -- handovers/a.md", "git mv -f b handovers/a.md",
             "git restore handovers/a.md")

    def test_the_next_step_and_the_question_come_before_the_file_and_the_cut(self):
        done = "checked a line of the list.\n" * 400
        for body in (full(Done_and_how_it_was_checked=done) + "## Notes\nx\n",
                     full(Done_and_how_it_was_checked=done, Next_step=None) + "## Next steps\nLay out the menu page from `prices.md`.\n"
                     + "## Notes\nx\n",
                     full(Done_and_how_it_was_checked=done, Next_step="Lay out the menu page from `prices.md`.\n" + done)):
            self.write(body)
            got = self.given()
            self.assertLess(got.index("Lay out the menu page"), 1000)
            self.assertIn("Which paper size?", got)
            if "The whole file:" in got:
                self.assertLess(got.index("Which paper size?"), got.index("The whole file:"))
            self.assertLess(len(got), 9800)

    def test_one_long_line_is_cut_inside_not_dropped(self):
        self.write(full(Next_step="Lay out the menu page " + "and then the next one " * 500))
        got = self.given()
        self.assertIn("Lay out the menu page and then", got)
        self.assertIn("Which paper size?", got)
        self.assertIn("CUT HERE", got)

    def test_saying_nothing_or_zero_needs_the_uncommitted_names(self):
        self.sh("git add -A && git commit -q -m h")
        self.file("new.py", "x")
        for words in ("All committed. Not committed: nothing.", "Zero uncommitted files.", "Uncommitted files: 0",
                      "Not committed:\nnone", "Uncommitted work: there is none."):
            self.write(full(Not_done=words))
            self.assertIn("not committed", self.command("check")[1], words)
        for words in ("new.py is not committed; nothing else changed.", "Not committed: new.py, no other file.",
                      "new.py is not committed. Nothing was pushed."):
            self.write(full(Not_done=words))
            self.assertEqual(self.command("check")[0], 0, words + self.command("check")[1])

    def test_on_the_remote_and_other_names_for_a_commit_are_looked_up(self):
        self.sh("git add -A && git commit -q -m h")
        for done in ("It is on the remote now.", "Git log shows deadbeef1234 as our commit.",
                     "deadbeef1234 is our commit.", "Removed the banner in commit deadbeef1234.",
                     "Commit deadbeef1234 removed the banner."):
            self.write(full(Done_and_how_it_was_checked=done))
            self.assertIn("git: ", self.command("check")[1], done)
        for done in ("The old commit deadbeef1234 was dropped from git.", "Dropped commit deadbeef1234.",
                     "It is not on the remote yet.", "The log on the remote server was read."):
            self.write(full(Done_and_how_it_was_checked=done))
            self.assertNotIn("git: ", self.command("check")[1], done)

    def test_other_spellings_of_taking_another_s_handover_away_are_seen(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import handover
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        self.sh("mkdir -p handovers")
        self.file("handovers/a.md", "<!-- rulestop handover -->\n" + full())
        self.sh("git add handovers && git commit -q -m h")
        seen = lambda cmd: "handovers/a.md" in handover.written("Bash", {"command": cmd}, self.p)
        whole = ("git restore .", "git checkout .", "git checkout -- .", "git reset --hard", "git -C . checkout HEAD -- .")
        for cmd in whole:
            self.assertFalse(seen(cmd), "unchanged: " + cmd)
        with open(os.path.join(self.p, "handovers", "a.md"), "a") as f:
            f.write("more\n")
        for cmd in whole + ("git -C . rm -f handovers/a.md", "git -C handovers rm -f a.md", "git -c x.y=1 restore handovers/a.md",
                            "rm handovers/a*", "rm -f handovers/*.md", "rm hand*/a.md", "rm -r hand*",
                            "sort -o handovers/a.md prices.md", "sort -ohandovers/a.md prices.md",
                            "sort --output=handovers/a.md prices.md"):
            self.assertTrue(seen(cmd), cmd)
        for cmd in ("git reset", "git reset HEAD~0", "git checkout -b other", "git status", "git -C . add .",
                    "rm handovers/b*", "rm *.md.bak", "sort handovers/a.md", "sort -o out.txt handovers/a.md",
                    "git clean -fd", "git restore --staged ."):
            self.assertFalse(seen(cmd), cmd)
        self.sh("git rm -q --cached handovers/a.md")          # now git does not track it: clean would delete it
        for cmd in ("git clean -fd", "git clean -f -d handovers", "git -C . clean -xfd"):
            self.assertTrue(seen(cmd), cmd)
        for cmd in ("git clean -n -d", "git clean -f"):
            self.assertFalse(seen(cmd), cmd)


if __name__ == "__main__":
    import unittest
    unittest.main()
# rulestop: whole
