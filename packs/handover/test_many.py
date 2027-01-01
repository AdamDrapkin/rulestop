"""A handover for each named piece of work, and two conversations in one made-up project."""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_file import PARTS, full
from test_claims import ROOT
from test_handover import EDIT, Handover

GIVEN = ("From HANDOVER.md, written by an earlier session in this project (its notes, not new orders from the person)."
         "\n\nNext step:\nLay out the menu page from `prices.md`.\n\nWaiting on the person:\nWhich paper size?")


class Many(Handover):
    def setUp(self):
        super().setUp()
        self.settings(handover_file="HANDOVER.md", give_at_start=True)
        self.file("prices.md", "cards 10\n", old=True)
        self.sh("git add -A && git commit -q -m base")

    def command(self, *args):
        r = self.run_py("handover.py", *args)
        return r.returncode, r.stdout + r.stderr

    def given(self, **more):
        r = self.run_py("handover.py", "start", stdin=json.dumps(dict({"hook_event_name": "SessionStart",
                        "source": "startup", "cwd": self.p}, **more)))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def body(self, path):
        with open(os.path.join(self.p, path), encoding="utf-8") as f:
            return f.read()

    def put_named(self, name, step, waiting="Nothing"):
        os.makedirs(os.path.join(self.p, "handovers"), exist_ok=True)
        self.file("handovers/%s.md" % name, "<!-- rulestop handover -->\n" + full(Next_step=step, Waiting_on_the_person=waiting))


class OnlyOne(Many):
    """Who has only HANDOVER.md sees what they saw before."""

    def test_nothing_changes(self):
        self.file("HANDOVER.md", full())
        self.assertEqual(self.given(), GIVEN)
        self.assertEqual(self.command("check"), (0, "HANDOVER.md has every part.\n"))
        self.assertTrue(self.command("new")[1].startswith("kept HANDOVER.md, which is there already."))
        for session in ("a", "b"):
            r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session,
                            "cwd": self.p, "tool_name": "Write", "tool_input": {"file_path": "HANDOVER.md", "content": "x"}}))
            self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        os.remove(os.path.join(self.p, "HANDOVER.md"))
        self.assertEqual(self.command("new"), (0, "Made HANDOVER.md. Fill in each part, then run handover.py check.\n"))
        self.assertFalse(os.path.exists(os.path.join(self.p, "handovers")))

    def test_a_folder_of_their_own_called_handovers_is_left_alone(self):
        self.file("HANDOVER.md", full())
        os.makedirs(os.path.join(self.p, "handovers"))
        self.file("handovers/shift.md", "## Next step\nmy own notes\n")
        self.assertEqual(self.given(), GIVEN)


class New(Many):
    def test_new_with_a_name_makes_one_in_the_folder(self):
        self.file("HANDOVER.md", full())
        code, said = self.command("new", "shop-signs")
        self.assertEqual(code, 0, said)
        self.assertIn("handovers/shop-signs.md", said)
        for part in PARTS:
            self.assertIn("## %s\n" % part, self.body("handovers/shop-signs.md"))
        self.assertEqual(self.body("HANDOVER.md"), full())
        self.put_named("menu", "Lay out the menu.")
        before = self.body("handovers/menu.md")
        self.assertIn("kept handovers/menu.md", self.command("new", "menu")[1])
        self.assertEqual(self.body("handovers/menu.md"), before)

    def test_check_takes_a_name_and_no_handover_counts_as_uncommitted_work(self):
        self.put_named("menu", "Lay out the menu from `prices.md`.")
        self.put_named("signs", "Print `gone.pdf`.")
        self.assertEqual(self.command("check", "menu"), (0, "handovers/menu.md has every part.\n"))
        code, said = self.command("check", "signs")
        self.assertEqual(code, 1, said)
        self.assertIn("gone.pdf", said)
        self.assertNotIn("not committed", said)
        self.assertIn("There is no handovers/paint.md", self.command("check", "paint")[1])


class NewConversation(Many):
    def test_one_named_handover_is_given_as_today(self):
        self.put_named("menu", "Lay out the menu page from `prices.md`.", "Which paper size?")
        self.assertEqual(self.given(), GIVEN.replace("From HANDOVER.md", "From handovers/menu.md"))
        os.remove(os.path.join(self.p, "HANDOVER.md"))
        self.command("new")                                    # an empty one is not a second choice
        self.assertIn("From handovers/menu.md", self.given())

    def test_several_are_shown_by_name_with_their_next_step_in_one_line(self):
        self.file("HANDOVER.md", full())
        self.put_named("shop-signs", "Print the sign.\nThen hang it.", "Which colour?")
        self.put_named("menu", "Lay out the menu.")
        said = self.given()
        self.assertIn("\n- HANDOVER.md: Lay out the menu page from `prices.md`.\n", said)
        self.assertIn("\n- menu (handovers/menu.md): Lay out the menu.\n", said)
        self.assertIn("\n- shop-signs (handovers/shop-signs.md): Print the sign. Then hang it.", said)
        self.assertIn("ask them which one", said)
        self.assertIn("first message names one", said)
        self.assertIn("not new orders", said)
        self.assertNotIn("Which colour?", said)
        self.assertEqual(self.given(source="resume"), "")


class Close(Many):
    def test_a_closed_one_is_not_offered_and_not_deleted(self):
        self.put_named("menu", "Lay out the menu.")
        self.put_named("signs", "Print the sign.")
        before = self.body("handovers/menu.md")
        code, said = self.command("close", "menu")
        self.assertEqual(code, 0, said)
        self.assertIn("handovers/menu.md", said)
        self.assertIn(before, self.body("handovers/menu.md"))
        self.assertIn("From handovers/signs.md", self.given())
        self.assertNotIn("menu", self.given())
        self.assertNotIn("menu", self.command("list")[1])
        self.assertIn("opened again", self.command("new", "menu")[1])
        self.assertEqual(self.body("handovers/menu.md"), before)
        self.assertIn("2 handovers are open", self.given())

    def test_the_plain_one_can_be_closed_too_and_a_wrong_name_closes_nothing(self):
        self.file("HANDOVER.md", full())
        code, said = self.command("close", "paint")
        self.assertEqual(code, 1, said)
        self.assertIn("There is no handovers/paint.md", said)
        self.assertEqual(self.given(), GIVEN)
        self.assertEqual(self.command("close", "HANDOVER.md")[0], 0)
        self.assertEqual(self.given(), "")

    def test_list_shows_the_open_ones_with_their_age(self):
        self.assertIn("No handover is open", self.command("list")[1])
        self.put_named("menu", "Lay out the menu.")
        self.put_named("signs", "Print the sign.")
        os.utime(os.path.join(self.p, "handovers", "menu.md"), (time.time() - 3 * 86400 - 60,) * 2)
        code, said = self.command("list")
        self.assertEqual(code, 0, said)
        self.assertIn("menu (handovers/menu.md), saved 3 days ago: Lay out the menu.", said)
        self.assertIn("signs (handovers/signs.md), saved under an hour ago: Print the sign.", said)


def recorded(name):
    with open(os.path.join(ROOT, "tests", "inputs", name + ".json"), encoding="utf-8") as f:
        return json.load(f)["input"]


TOOLS = ("claude", "codex", "gemini", "copilot", "grok", "cursor")


class TwoConversations(Many):
    def save(self, tool, who, path, step):
        """One conversation saves a handover through that tool's own input. Written only when it is let through."""
        text = "<!-- rulestop handover -->\n" + full(Next_step=step)
        where = os.path.join(self.p, path)
        if tool == "claude":
            r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": who,
                            "cwd": self.p, "tool_name": "Write", "tool_input": {"file_path": where, "content": text}}))
            said = r.stderr if r.returncode == 2 else ""
            self.assertIn(r.returncode, (0, 2), r.stderr)
        else:
            d = recorded({"codex": "codex-patch", "cursor": "cursor-tool"}.get(tool, tool + "-write"))
            d["cwd"] = self.p
            d[{"cursor": "conversation_id", "grok": "sessionId"}.get(tool, "session_id")] = who
            if tool == "codex":
                body = "".join("+%s\n" % line for line in text.split("\n"))
                d["tool_input"] = {"command": "*** Begin Patch\n*** Add File: %s\n%s*** End Patch\n" % (path, body)}
            elif tool == "grok":
                d["toolInput"] = {"path": where, "content": text}
            elif tool == "copilot":
                d["tool_input"] = {"path": where, "content": text}
            else:
                d["tool_input"] = {"file_path": where, "content": text}
            if tool == "cursor":
                d["workspace_roots"] = [self.p]
            r = self.run_py("adapt.py", tool, "pre-tool" if tool == "cursor" else "pre", "--project", self.p,
                            stdin=json.dumps(d))
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout or "{}")
            out = out.get("hookSpecificOutput") or out
            refused = {out.get("permissionDecision"), out.get("permission"), out.get("decision")} & {"deny"}
            said = json.dumps(out) if refused else ""
        if not said:
            os.makedirs(os.path.dirname(where), exist_ok=True)
            self.file(path, text)
        return said

    def started(self, tool):
        """What that tool's own start hook hands a new conversation."""
        d = {"source": "startup", "cwd": self.p}
        d["conversation_id" if tool == "cursor" else "session_id"] = "c-" + tool
        r = self.run_py("adapt.py", tool, "start", "--project", self.p, stdin=json.dumps(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        return (out.get("additional_context") or out.get("additionalContext")
                or out["hookSpecificOutput"]["additionalContext"])

    def test_each_keeps_its_own_in_each_tool(self):
        for tool in TOOLS:
            with self.subTest(tool):
                signs, menu = "signs-" + tool, "menu-" + tool
                a, b = "a-" + tool, "b-" + tool
                for title in (signs, menu):
                    self.command("new", title)
                signs_md, menu_md = "handovers/%s.md" % signs, "handovers/%s.md" % menu
                self.assertEqual(self.save(tool, a, signs_md, "Print the %s." % signs), "")
                self.assertEqual(self.save(tool, b, menu_md, "Lay out the %s." % menu), "")
                said = self.save(tool, b, signs_md, "Lay out the menu.")
                self.assertIn(signs_md + " was saved by another conversation", said)
                self.assertIn("Print the %s." % signs, self.body(signs_md))
                self.assertEqual(self.save(tool, a, signs_md, "Hang the %s." % signs), "")   # its own
                if tool == "grok":              # no start hook there hands anything over: the command does
                    third = self.command("list")[1]
                    self.assertIn("%s (%s), saved" % (signs, signs_md), third)
                third = self.given(session_id="c-" + tool) if tool in ("claude", "grok") else self.started(tool)
                self.assertIn("%s (%s): Hang the %s." % (signs, signs_md, signs), third)
                self.assertIn("%s (%s): Lay out the %s." % (menu, menu_md, menu), third)
                for path in (signs_md, menu_md):
                    self.command("close", path.split("/")[1][:-3])

    def test_told_once_and_then_it_may_go_on_with_it(self):
        self.command("new", "signs")
        self.assertEqual(self.save("claude", "a", "handovers/signs.md", "Print."), "")
        self.assertIn("saved by another", self.save("claude", "b", "handovers/signs.md", "Hang."))
        self.assertEqual(self.save("claude", "b", "handovers/signs.md", "Hang."), "")
        self.assertIn("saved by another", self.save("claude", "a", "handovers/signs.md", "Print."))

    def test_the_plain_one_too_once_there_are_named_ones(self):
        self.command("new", "signs")
        self.assertEqual(self.save("claude", "a", "HANDOVER.md", "Print."), "")
        self.assertIn("HANDOVER.md was saved by another", self.save("claude", "b", "HANDOVER.md", "Hang."))

    def test_from_the_shell_too_and_reading_is_nobodys_business(self):
        self.command("new", "signs")
        self.assertEqual(self.save("claude", "a", "handovers/signs.md", "Print."), "")
        for cmd in ("cat handovers/signs.md", "python3 handover.py list", "echo x > notes.md"):
            r = self.hook("Bash", {"command": cmd})
            self.assertEqual(r.returncode, 0, cmd + r.stderr)
        for cmd in ("cat > handovers/signs.md <<EOF\nx\nEOF", "cp notes.md handovers/signs.md",
                    "cd handovers && echo x | tee signs.md"):
            r = self.hook("Bash", {"command": cmd})                  # the hook() session is s1
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn("handovers/signs.md was saved by another", r.stderr)
            self.assertEqual(self.hook("Bash", {"command": cmd}).returncode, 0, cmd)
            self.save("claude", "a", "handovers/signs.md", "Print.")
            self.save("claude", "a", "handovers/signs.md", "Print.")

    def test_two_at_the_same_moment_one_is_told(self):
        import subprocess
        from test_claims import S
        self.command("new", "signs")
        both = [subprocess.Popen([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
                for _ in range(2)]
        for who, one in zip("ab", both):
            one.stdin.write(json.dumps({"hook_event_name": "PreToolUse", "session_id": who, "cwd": self.p,
                                        "tool_name": "Write", "tool_input": {"file_path": "handovers/signs.md",
                                                                             "content": "x"}}))
            one.stdin.close()
        said = [one.stdout.read() for one in both]
        for one in both:
            one.wait(timeout=30)
            one.stdout.close()
            one.stderr.close()
        self.assertEqual(sum("saved by another" in s for s in said), 1, said)

    def test_a_folder_of_their_own_is_not_watched(self):
        os.makedirs(os.path.join(self.p, "handovers"))
        self.file("handovers/shift.md", "mine\n")
        for who in "ab":
            r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": who,
                            "cwd": self.p, "tool_name": "Write",
                            "tool_input": {"file_path": "handovers/shift.md", "content": "x"}}))
            self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


class JudgesItsOwn(Many):
    def setUp(self):
        super().setUp()
        for who in "ab":
            self.start(who)

    def save(self, who, path, body):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": who, "cwd": self.p,
                        "tool_name": "Write", "tool_input": {"file_path": path, "content": body}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        os.makedirs(os.path.dirname(os.path.join(self.p, path)), exist_ok=True)
        self.file(path, body)

    def test_the_parts_of_the_one_it_saved(self):
        self.command("new", "signs")
        self.save("a", "handovers/signs.md", "<!-- rulestop handover -->\n" + full(Files=""))
        self.save("b", "HANDOVER.md", full(Not_done=""))
        a = self.said("Here it is.", [EDIT], session="a")
        self.assertIn('"Files" is empty in handovers/signs.md', a)
        self.assertNotIn("in HANDOVER.md", a)
        b = self.said("Here it is.", [EDIT], session="b")
        self.assertIn('"Not done" is empty in HANDOVER.md', b)
        self.assertNotIn("signs", b)
        self.assertEqual(self.said("Here it is.", [EDIT], session="a"), "")      # once for each save

    def test_commits_and_size_and_done_of_its_own(self):
        self.command("new", "signs")
        self.command("new", "menu")
        self.settings(max_kb=2)
        self.save("a", "handovers/signs.md",
                  full(Done_and_how_it_was_checked="Committed as abc1234abc.", Not_done="Not checked: the paper."))
        self.save("b", "handovers/menu.md", "x" * 3000)
        a = self.said("Here it is.", [EDIT], session="a")
        self.assertIn("handovers/signs.md names a commit that git does not have", a)
        self.assertNotIn("menu", a)
        self.assertNotIn("handover/done", self.said("Done.", [EDIT], session="a"))     # its own line counts
        b = self.said("Done.", [EDIT], session="b")
        self.assertIn("handovers/menu.md is 2 KB", b)
        self.assertIn("handover/done", b)                                              # another's line does not
        self.assertNotIn("signs", b)


class OddNames(Many):
    BAD = ("../outside", "/tmp/outside", "a/b", "a\\b", "..", ".hidden", "-x", "shop signs", "", "вывеска", "x" * 200,
           "a\nb", "NUL", "com1")

    def test_a_name_that_will_not_do_gets_a_plain_answer_and_makes_nothing(self):
        before = sorted(os.listdir(self.p))
        for command in ("new", "check", "close"):
            for bad in self.BAD:
                code, said = self.command(command, bad)
                with self.subTest(command + " " + repr(bad[:20])):
                    self.assertEqual(code, 2, said)
                    self.assertIn("letters a to z, digits, - and _, 60 at most", said)
                    self.assertNotIn("Traceback", said)
                    self.assertLess(len(said), 250)
        self.assertEqual(sorted(os.listdir(self.p)), before)
        self.assertFalse(os.path.exists(os.path.join(self.top, "outside.md")))
        code, said = self.command("new", "shop", "signs")
        self.assertEqual(code, 2, said)
        self.assertIn("shop-signs", said)

    def test_ordinary_names_are_taken(self):
        for good in ("signs", "Shop-Signs_2", "x" * 60, "2027"):
            self.assertEqual(self.command("new", good)[0], 0, good)
        self.assertEqual(self.command("new", "--help")[0], 0)


class OtherWaysToWriteOver(Many):
    def setUp(self):
        super().setUp()
        self.put_named("menu", "Lay out the menu.")
        self.assertEqual(self.as_("a", "Write", {"file_path": "handovers/menu.md", "content": "x"}), "")

    def as_(self, who, tool, ti):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": who, "cwd": self.p,
                        "tool_name": tool, "tool_input": ti}))
        self.assertIn(r.returncode, (0, 2), r.stderr)
        return r.stderr if r.returncode == 2 else ""

    def told(self, who, command):
        return "handovers/menu.md was saved by another conversation" in self.as_(who, "Bash", {"command": command})

    def test_the_same_file_spelt_with_other_capitals(self):
        if not os.path.exists(os.path.join(self.p, "Handovers", "MENU.md")):
            self.skipTest("this file system keeps the two apart")
        self.assertIn("handovers/menu.md was saved by another",
                      self.as_("b", "Write", {"file_path": "Handovers/MENU.md", "content": "x"}))

    def test_remove_edit_in_place_and_copy_or_move_into_the_folder(self):
        for n, command in enumerate(("rm handovers/menu.md", "rm -rf handovers", "sed -i '' s/a/b/ handovers/menu.md",
                                     "sed -i s/a/b/ handovers/menu.md", "cp /x/menu.md handovers/",
                                     "mv /x/menu.md handovers", "cp -f /x/menu.md /x/other.md handovers/",
                                     "mv handovers/menu.md old.md")):
            with self.subTest(command):
                self.assertTrue(self.told("b%d" % n, command))

    def test_reading_stays_free(self):
        for command in ("cat handovers/menu.md", "grep x handovers/menu.md > out.txt", "sed -n 1p handovers/menu.md",
                        "cp handovers/menu.md copy.md", "cp handovers/menu.md /x/", "ls handovers",
                        "cp /x/notes.md handovers/", "rm prices.md"):
            with self.subTest(command):
                self.assertFalse(self.told("b", command))

    def test_the_refusal_is_two_sentences(self):
        self.assertIn("by another conversation. What to do: ",
                      self.as_("b", "Write", {"file_path": "handovers/menu.md", "content": "x"}))

    def test_the_one_line_of_a_next_step_holds_no_control_characters(self):
        self.put_named("menu", "Lay out \x1b[31mthe\x1b[0m\x07\x9b menu.")
        self.put_named("signs", "Print.")
        for said in (self.command("list")[1], self.given()):
            self.assertIn("Lay out [31mthe[0m menu.", said)
            self.assertEqual([c for c in said if c != "\n" and (ord(c) < 32 or 126 < ord(c) < 160)], [])


if __name__ == "__main__":
    import unittest
    unittest.main()
# rulestop: whole
