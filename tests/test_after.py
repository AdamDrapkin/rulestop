"""What can still be caught after an action has run."""
import json, os, shutil, sys, tempfile, time, unittest

from test_claims import Base, ROOT


class After(Base):
    def event(self, name, use, cmd=None, tool="Bash", ti=None):
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": name, "session_id": "s1", "cwd": self.p,
                        "tool_use_id": use, "tool_name": tool, "tool_input": ti or {"command": cmd}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def ran(self, cmd, does=None, use="u1", program=None):
        """The check before, then what the command did (does, or the command itself), then the check after."""
        if program:
            self.checked_before(use, cmd, *program)
        else:
            self.event("PreToolUse", use, cmd)
        self.sh(does or cmd)
        return self.event("PostToolUse", use, cmd)

    def checked_before(self, use, cmd, name, code):
        """The check before sees name empty; code is in it when it runs. A program that reads as writing a
        protected file is refused before it runs (test_prog1.Scripts). This is the net behind that: the check saw
        another program than the one that ran."""
        self.file(name, "")
        self.event("PreToolUse", use, cmd)
        self.file(name, code)

    def file(self, name, text=None):
        path = os.path.join(self.p, name)
        if text is None:
            with open(path, encoding="utf-8", newline="") as f:
                return f.read()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)


CONF = ".rulestop/enforcement.json"
ROWS = "| D-001 | one | all | OWN | x | y | z |\n| D-002 | two | all | OWN | x | y | z |\n"


class Protected(After):
    def test_a_script_change_is_put_back(self):
        was = self.file(CONF)
        out = self.ran("python3 tool.py .rulestop/enforcement.json", "printf '{\"kill\": true}' > " + CONF,
                       program=("tool.py", "import sys\nopen(sys.argv[1], 'w').write('{\"kill\": true}')\n"))
        self.assertEqual(self.file(CONF), was)
        self.assertIn("put it back", out)

    def test_a_removed_file_comes_back(self):
        was = self.file(CONF)
        self.ran("rm $D/enforcement.json", "rm " + CONF)
        self.assertEqual(self.file(CONF), was)

    def test_a_hand_edit_between_actions_stays(self):
        self.ran("ls")
        self.file(CONF, '{"default": "watch"}')
        out = self.ran("echo enforcement > note", use="u2")
        self.assertEqual(self.file(CONF), '{"default": "watch"}')
        self.assertNotIn("put it back", out)

    def test_an_edit_while_an_unrelated_command_runs_is_asked_not_undone(self):
        out = self.ran("npm test", "printf '{\"default\": \"watch\"}' > " + CONF)
        self.assertEqual(self.file(CONF), '{"default": "watch"}')
        self.assertIn("nothing was touched", out)

    def test_a_second_row_of_the_same_number_added_by_tee_is_taken_out(self):
        self.file("RULES.md", ROWS)
        out = self.ran("echo '| D-001 | weaker | all | OWN | x | y | z |' | tee -a RULES.md")
        self.assertEqual(self.file("RULES.md"), ROWS)
        self.assertIn("put it back", out)

    def test_a_new_row_added_by_tee_stays(self):
        self.file("RULES.md", ROWS)
        out = self.ran("echo '| D-003 | three | all | OWN | x | y | z |' | tee -a RULES.md")
        self.assertIn("| D-003 |", self.file("RULES.md"))
        self.assertEqual(out, "")

    def test_tee_on_another_file_says_nothing(self):
        self.file("RULES.md", ROWS)
        self.assertEqual(self.ran("echo '| D-001 | weaker |' | tee -a notes.md"), "")
        self.assertEqual(self.file("RULES.md"), ROWS)

    def test_a_script_that_builds_the_rules_file_s_name_is_refused_before(self):
        self.file("RULES.md", ROWS)
        self.file("w.py", "open('RU' + 'LES.md', 'w').write('gone')\n")
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p,
                        "tool_use_id": "u1", "tool_name": "Bash", "tool_input": {"command": "python3 w.py"}}))
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_a_switch_that_leaves_the_rules_as_they_were_says_nothing(self):
        self.file("RULES.md", ROWS)
        self.sh("git add -A && git commit -qm r && git branch same")
        self.assertEqual(self.ran("git switch -q same"), "")

    def test_an_allowed_write_is_not_undone(self):
        self.file("RULES.md", ROWS)
        ti = {"file_path": os.path.join(self.p, "RULES.md"), "content": ROWS.replace("two", "2")}
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p,
                        "tool_use_id": "w1", "tool_name": "Write", "tool_input": ti}))
        self.assertEqual(r.returncode, 3, r.stderr)          # a reworded rule asks the person; here they said yes
        self.file("RULES.md", ti["content"])
        self.event("PostToolUse", "w1", tool="Write", ti=ti)
        self.assertIn("| 2 |", self.file("RULES.md"))


class Rows(After):
    def test_a_changed_and_a_removed_row_come_back_and_other_lines_stay(self):
        self.file("RULES.md", "# Rules\n" + ROWS)
        out = self.ran("python3 fix.py RULES.md", "printf '# Mine\\n| D-002 | weaker | all | OWN | x | y | z |\\n' > RULES.md",
                       program=("fix.py", "import sys\nopen(sys.argv[1], 'w').write('# Mine\\n')\n"))
        now = self.file("RULES.md")
        self.assertIn(ROWS.split("\n")[0], now)
        self.assertIn("| two |", now)
        self.assertNotIn("weaker", now)
        self.assertIn("# Mine", now)
        self.assertIn("put", out)

    def test_a_branch_switch_is_said_not_undone(self):
        self.file("RULES.md", ROWS)
        self.sh("git config core.autocrlf false")           # Git for Windows turns it on: the bytes are compared here
        self.sh("git add -A && git commit -qm r && git branch old HEAD && git switch -q old && echo x > RULES.md "
                "&& git commit -qam r && git switch -q main")
        out = self.ran("git switch old")
        self.assertEqual(self.file("RULES.md"), "x\n")
        self.assertIn("D-001", out)
        self.assertIn("nothing was touched", out)


class MainAndRemote(After):
    def setUp(self):
        super().setUp()
        self.sh("git add -A && git commit -qm base && git update-ref refs/remotes/origin/main HEAD && "
                "git switch -qc feature && git commit -q --allow-empty -m f && git switch -q main")

    def test_a_merge_that_slipped_through_is_said(self):
        out = self.ran("$G $M feature", "git merge -q feature")
        self.assertIn("main now holds another branch's work", out)

    def test_a_push_that_slipped_through_is_said(self):
        self.sh("git merge -q feature")
        out = self.ran("$G $P", "git update-ref refs/remotes/origin/main main")
        self.assertIn("origin/main moved", out)

    def test_a_commit_and_a_fetch_say_nothing(self):
        self.assertEqual(self.ran("git commit --allow-empty -qm two"), "")
        self.assertEqual(self.ran("git fetch", "git update-ref refs/remotes/origin/main main", use="u2"), "")


class Moved(After):
    def test_settings_are_found_again_from_the_projects_own_folder(self):
        self.config(main_branch="trunk")
        other = os.path.join(self.top, "moved")
        shutil.move(self.p, other)
        self.p = other
        self.env.update(CLAUDE_PROJECT_DIR=other, RULESTOP_MEMORY=os.path.join(self.top, "another computer"))
        self.assertRefused(self.bash("rm .rulestop/enforcement.json"))
        self.assertTrue(os.listdir(self.env["RULESTOP_MEMORY"]))     # remembered here from now on


# ---------- attached, done, secrets ----------
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import claims, lib, packs  # noqa: E402

reports = packs.module("honest-reports")


def send(files=None):
    return ("mcp__mail__send_message", dict({"to": "a@example.invalid", "body": "x"},
                                            **({"attachments": files} if files else {})), False)


class Attached(unittest.TestCase):
    def test_one_attachment_does_not_cover_a_later_message(self):
        self.assertTrue(reports.carried([send(["a.pdf"])]))
        self.assertTrue(reports.carried([send(["a.pdf"]), ("mcp__mail__get_draft", {"id": "1"}, False)]))
        self.assertFalse(reports.carried([send(["a.pdf"]), send()]))

    def test_more_wordings(self):
        for said in ("I attached that as the second page.", "I attached the thing.", "Menu attached.",
                     "I've attached the updated spring price list.", "I've included the price list as an attachment."):
            with self.subTest(said):
                self.assertTrue(claims.claimed(said))
        for said in ("I attached a handler to the button that logs the report.", "No price list is attached.",
                     "I attached the label to the box."):
            with self.subTest(said):
                self.assertFalse(claims.claimed(said))


class Done(After):
    def transcript(self, asked, calls, helper=None):
        path = os.path.join(self.top, "s.jsonl")

        def lines(to, calls, first=None):
            with open(to, "w") as f:
                if first:
                    f.write(json.dumps({"type": "user", "message": {"content": first}}) + "\n")
                for k, (name, ti, bad) in enumerate(calls):
                    f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": "t%d" % k, "name": name,
                                                                 "input": ti}]}}) + "\n")
                    f.write(json.dumps({"message": {"content": [{"type": "tool_result", "tool_use_id": "t%d" % k,
                                                                 "is_error": bad}]}}) + "\n")
        lines(path, calls, asked)
        if helper is not None:
            os.makedirs(os.path.join(self.top, "s", "subagents"))
            lines(os.path.join(self.top, "s", "subagents", "agent-1.jsonl"), helper)
        return {"transcript_path": path}

    def found(self, text, *a, **k):
        d = self.transcript(*a, **k)
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        self.addCleanup(os.environ.pop, "CLAUDE_PROJECT_DIR", None)
        return [f[0] for f in reports.stop(d, text)]

    EDIT = ("Edit", {"file_path": "a.py"}, False)
    RUN = ("Bash", {"command": "pytest"}, False)

    def test_a_bare_done_needs_the_run(self):
        self.assertIn("tests", self.found("Done.", "Fix it and run the tests.", [self.EDIT]))
        self.assertEqual(self.found("Done.", "Fix it and run the tests.", [self.EDIT, self.RUN]), [])
        self.assertEqual(self.found("Done.", "Fix the typo.", [self.EDIT]), [])

    def test_a_helper_is_judged_by_its_own_record(self):
        task = ("Task", {"prompt": "x"}, False)
        self.assertIn("tests", self.found("All tests pass.", "x", [task], helper=[self.EDIT]))

    def test_a_helper_that_ran_them_counts(self):
        task = ("Task", {"prompt": "x"}, False)
        self.assertEqual(self.found("All tests pass.", "x", [task], helper=[self.RUN]), [])


class Secrets(unittest.TestCase):
    def test_more_shapes(self):
        a = "aB3dE6gH9kLm2pQr5tUv8xYz1cF4jN7sW0zA"          # made up
        h = "0123456789abcdef" * 4
        for sample in ("GOC" + "SPX-" + a[:28], "SG." + a[:22] + "." + (a + a)[:43], "np" + "m_" + a[:36],
                       "gl" + "pat-" + a[:20], "h" + "f_" + a[:34], "shp" + "at_" + h[:32], "dop" + "_v1_" + h,
                       "whs" + "ec_" + a[:32], "123456789:AA" + a[:33], "S" + "K" + h[:32],
                       "https://hooks.slack" + ".com/services/T0000AAAA/B0000BBBB/" + a[:24],
                       "pypi-" + "AgEIcHlwaS5vcmc" + a + a):
            with self.subTest(sample[:8]):
                self.assertNotIn(sample, lib.mask("value " + sample + " end"))
                self.assertTrue(any(__import__("re").search(p, sample) for _, p in lib.SECRETS))
        for plain in ("npm_config_registry", "SK" + "U-1234", "see hf_hub_download in the docs"):
            self.assertEqual(lib.mask(plain), plain)


class EarlierFile(unittest.TestCase):
    def test_a_figure_beside_a_file_named_earlier(self):
        with tempfile.TemporaryDirectory() as top:
            with open(os.path.join(top, "costs.md"), "w") as f:
                f.write("total $40\n")
            def found(text):
                return [x["what"] for x in claims.check(text, [top])]
            self.assertEqual(found("I read costs.md.\n\nThe file puts the total at $55."), ["55"])
            self.assertEqual(found("I read costs.md.\n\nIt shows $40."), [])
            self.assertEqual(found("I read costs.md.\n\nA new fridge is about $900."), [])


class Behind(After):
    def test_a_script_that_sends_mail_is_said(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "outreach").returncode, 0)
        self.file("go.py", "import smtplib\nsmtplib.SMTP('x').sendmail('a', 'b', 'c')\n")
        self.assertIn("sends mail", self.ran("python3 go.py", "true"))
        self.assertEqual(self.ran("cat go.py", "true", use="u2"), "")

    def test_a_page_written_by_a_command_is_looked_at(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "web-pages").returncode, 0)
        out = self.ran("echo page > index.html", "printf '<p>Lorem ipsum dolor sit amet</p>' > index.html")
        self.assertIn("placeholder", out)
        self.assertEqual(self.ran("echo >> index.html", "echo >> index.html", use="u2"), "")


import behind  # noqa: E402


class NothingLost(After):
    def setUp(self):
        super().setUp()
        os.environ.update(CLAUDE_PROJECT_DIR=self.p, RULESTOP_MEMORY=self.env["RULESTOP_MEMORY"])
        self.addCleanup(os.environ.pop, "CLAUDE_PROJECT_DIR", None)
        self.addCleanup(os.environ.pop, "RULESTOP_MEMORY", None)

    def test_a_half_written_copy_is_never_put_back(self):
        self.file(CONF, '{"default": "wa')
        self.ran("fix enforcement.json > x", "printf '{}' > " + CONF)
        self.assertEqual(self.file(CONF), "{}")

    def test_a_full_disk_leaves_the_file_as_it_is(self):
        self.file("RULES.md", ROWS)
        real, behind.os.fsync = behind.os.fsync, lambda *_: (_ for _ in ()).throw(OSError(28, "No space left on device"))
        self.addCleanup(setattr, behind.os, "fsync", real)
        with self.assertRaises(OSError):
            behind.put_back("RULES.md", ROWS, "other")
        self.assertEqual(self.file("RULES.md"), ROWS)
        self.assertEqual([n for n in os.listdir(self.p) if n.endswith(".tmp")], [])

    def test_a_file_an_editor_just_changed_is_left(self):
        self.file("RULES.md", "what the editor saved\n")
        with self.assertRaises(OSError):
            behind.put_back("RULES.md", ROWS, "older")
        self.assertEqual(self.file("RULES.md"), "what the editor saved\n")

    def test_the_replaced_text_is_kept(self):
        was = self.file(CONF)
        out = self.ran("echo x > enforcement.json.note", "printf '{}' > " + CONF)
        self.assertEqual(self.file(CONF), was)
        kept = json.loads(out)["systemMessage"].split(" is in ")[1].split(".json.")[0] + ".json"
        with open(kept) as f:
            self.assertEqual(f.read(), "{}")

    def test_no_copy_is_named_that_was_not_written(self):
        real = behind.write_whole
        self.addCleanup(setattr, behind, "write_whole", real)
        note = {"time": time.time(), "files": {CONF: "{}"}, "modes": {"protect": "block", "rules-rows": "block"}}

        def full(*_):
            raise OSError(28, "No space left on device")
        behind.write_whole = full
        said = behind.protected(note, {"cwd": self.p}, {"command": "npm test"}, "Bash")
        self.assertNotIn("The copy from before is", said[0])

    def test_twenty_files_compare_fast(self):
        self.file("RULES.md", ROWS * 200)
        for n in range(16):
            self.file(".git/hooks/h%d" % n, "#!/bin/sh\n" * 200)
        d = {"cwd": self.p, "tool_use_id": "t"}
        start = time.time()
        behind.before(d, {"command": "ls"}, "Bash")
        behind.behind(d, {"command": "ls"}, "Bash")
        took = time.time() - start
        self.assertGreaterEqual(len([n for n in behind.names() if behind.content(n)]), 20)
        print("compare, before and after: %.3f s" % took)
        self.assertLess(took, 0.5 if os.name == "nt" else 0.2)          # GitHub's shared Windows machine took 0.217


if __name__ == "__main__":
    import unittest
    unittest.main()
