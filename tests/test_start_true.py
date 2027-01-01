"""What start and setup say is true. Every project here is made up."""
import json, os, shutil, subprocess, sys, unittest

from test_start import ANSWERS, Start
from test_claims import ROOT, rmtree

NEVER = ("--never", "delete the old folder", "--never", "leak a password", "--decide")


class SafetySaid(Start):
    def packs(self, **safety):
        self.put(".rulestop/packs.json", json.dumps({"safety": safety}))

    def said(self):
        out = self.start(*NEVER)
        return out[out.index('Your "never"'):].split("\nMoney:")[0]

    def test_on_stop_it_says_stops(self):
        out = self.said()
        self.assertIn("The safety pack stops: deleting outside", out)
        self.assertIn("The safety pack stops keys", out)

    def test_on_warn_it_says_warns(self):
        self.packs(on=True, mode="warn")
        out = self.said()
        self.assertNotIn("safety pack stops", out)
        self.assertIn("The safety pack only warns", out)

    def test_off_it_says_off_names_the_command_and_leaves_it_off(self):
        self.packs(on=False)
        out = self.said()
        self.assertNotIn("safety pack stops", out)
        self.assertIn("The safety pack is off, so it does not stop", out)
        self.assertRegex(out, r"setup\.py['\"]? --pack safety --mode stop --in [^`]+`\.")
        self.assertRegex(self.body("RULES.md"), r"delete the old folder.*safety pack \(off\) \|")
        self.assertFalse(json.loads(self.body(".rulestop/packs.json"))["safety"]["on"])

class MoneyAndKill(Start):
    ANSWERS = ("--never", "spend money without asking", "--never", "delete the old folder", "--decide")

    def said(self):
        out = self.start(*self.ANSWERS)
        return out[out.index('Your "never"'):].split("\nMoney:")[0]

    def held(self, **settings):
        self.run_py("setup.py", "--pack", "money")
        now = json.loads(self.body(".rulestop/enforcement.json"))
        now.update(settings)
        self.put(".rulestop/enforcement.json", json.dumps(now))

    def test_on_stop_the_money_pack_stops(self):
        self.assertIn("the money pack stops a helper agent", self.said())

    def test_on_warn_it_says_warns(self):
        self.put(".rulestop/packs.json", json.dumps({"money": {"on": True, "mode": "warn"}}))
        said = self.said()
        self.assertNotIn("money pack stops", said)
        self.assertIn("The money pack only warns", said)

    def test_off_it_says_off_and_how_to_switch_it_on(self):
        self.put(".rulestop/packs.json", json.dumps({"money": {"on": False}}))
        said = self.said()
        self.assertNotIn("money pack stops", said)
        self.assertIn("The money pack is off, so it does not stop", said)
        self.assertRegex(said, r"setup\.py['\"]? --pack money --mode stop --in [^`]+`\.")
        self.assertNotRegex(self.body("RULES.md"), r"old folder.*safety pack \(off\)")
        self.assertRegex(self.body("RULES.md"), r"spend money.*money pack \(off\) \|")

    def test_a_group_held_off_is_named(self):
        self.held(groups={"money": "off"})
        said = self.said()
        self.assertNotIn("money pack stops", said)
        self.assertIn('"money": "off" to "block"', said)

    def test_with_kill_the_list_says_first_that_everything_only_warns(self):
        self.held(kill=True)
        said = self.said()
        first = said.split("\n")[1]
        for words in ('"kill": true', "every check only warns", ".rulestop/enforcement.json"):
            self.assertIn(words, first)
        self.assertNotIn("money pack stops", said)

    def test_without_kill_there_is_no_such_line(self):
        self.assertNotIn('"kill"', self.said())


class HeldOff(Start):
    def test_what_start_says_to_do_makes_the_hook_stop_the_delete(self):
        for held in ("off", "watch"):
            for chosen_off in (True, False):
                with self.subTest(held=held, chosen_off=chosen_off):
                    self.tearDown_project()
                    self.run_py("setup.py", "--pack", "safety")
                    path = os.path.join(self.p, ".rulestop", "enforcement.json")
                    settings = json.loads(self.body(".rulestop/enforcement.json"))
                    settings.setdefault("groups", {})["safety"] = held
                    self.put(".rulestop/enforcement.json", json.dumps(settings))
                    if chosen_off:
                        self.run_py("setup.py", "--pack-off", "safety")
                    out = self.start(*NEVER)
                    said = out[out.index('Your "never"'):].split("\nMoney:")[0]
                    self.assertIn(".rulestop/enforcement.json", said)
                    self.assertIn('"safety": "%s" to "block"' % held, said)
                    self.assertEqual('--pack safety --mode stop' in said, chosen_off, said)
                    outside = "rm -rf %s" % os.path.join(self.top, "outside")
                    self.assertEqual(self.bash(outside).returncode, 0)
                    if chosen_off:
                        self.run_py("setup.py", "--pack", "safety", "--mode", "stop")
                    settings = json.loads(self.body(".rulestop/enforcement.json"))
                    settings["groups"]["safety"] = "block"
                    self.put(".rulestop/enforcement.json", json.dumps(settings))
                    self.assertRefused(self.bash(outside))

    def tearDown_project(self):
        """An empty project again, for the next state."""
        rmtree(self.p)
        shutil.rmtree(os.path.join(self.top, "memory"), True)
        os.mkdir(self.p)
        self.sh("git init -q -b main && git config user.name t && git config user.email t@example.invalid"
                " && git commit -q --allow-empty -m one")


FULL = """import errno, sys
sys.path.insert(0, sys.argv[1])
import lib, start
real = lib.write_whole
def full(path, *a, **k):
    if path.endswith(sys.argv[2]):
        raise OSError(errno.ENOSPC, "No space left on device", path)
    return real(path, *a, **k)
lib.write_whole = full
sys.exit(start.main(sys.argv[3:]))
"""


class FullDisk(Start):
    def test_a_write_that_fails_is_said_in_a_sentence_and_a_second_run_finishes(self):
        r = subprocess.run([sys.executable, "-c", FULL, os.path.join(ROOT, "scripts"), "NEXT.md"] + list(ANSWERS),
                           cwd=self.p, env=self.env, capture_output=True, text=True)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertNotIn("Traceback", out)
        for words in ("NEXT.md was not written (No space left on device)",
                      "Written by this run: RULES.md, .rulestop/enforcement.json, CLAUDE.md, AGENTS.md, tickets/01-first-step.md.",
                      "Not written: NEXT.md, PROGRESS.md, HANDOVER.md, DECISIONS.md, .rulestop/start.json.",
                      "Run start again with the same answers to finish"):
            self.assertIn(words, out)
        self.start(*ANSWERS)
        for rel in ("NEXT.md", "PROGRESS.md", ".rulestop/start.json", ".rulestop/checks.json"):
            self.assertTrue(os.path.isfile(os.path.join(self.p, rel)), rel)


class MoneyLine(Start):
    def test_a_line_that_could_not_be_written_is_made_by_the_second_run(self):
        os.makedirs(os.path.join(self.p, ".rulestop", "budget.json"))      # nothing can be written over a folder
        args = ("--decide", "--cost", "20 dollars a month")
        r = self.run_py("start.py", *args)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertNotIn("Traceback", out)
        for words in ("The money line was not made", ".rulestop/start.json", "Run start again"):
            self.assertIn(words, out)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "start.json")))
        os.rmdir(os.path.join(self.p, ".rulestop", "budget.json"))
        out = self.start(*args)
        self.assertIn("this project: 20 dollars", self.body(".rulestop/budget.json"))
        self.assertNotIn("These rows are not in it", out)
        self.assertEqual(self.body("RULES.md").count("\n| D-"), 2)

    def test_less_than_one_token_is_no_limit_and_start_finishes(self):
        out = self.start("--decide", "--cost", "0.4 tokens")
        self.assertIn("no limit was asked for", out)
        self.assertTrue(os.path.isfile(os.path.join(self.p, ".rulestop", "start.json")))


CUT = """import errno, sys
sys.path.insert(0, sys.argv[1])
import lib, start
real = lib.write_whole
def cut(path, data, *a, **k):
    if path.endswith("packs.json") and "NEXT.md" in data:       # the write of the handover pack's own settings
        raise OSError(errno.ENOSPC, "No space left on device", path)
    return real(path, data, *a, **k)
lib.write_whole = cut
sys.exit(start.main(sys.argv[2:]))
"""


class Handover(Start):
    def handover(self):
        return json.loads(self.body(".rulestop/packs.json"))["handover"]

    def test_a_pack_cut_off_is_made_whole_by_the_second_run(self):
        r = subprocess.run([sys.executable, "-c", CUT, os.path.join(ROOT, "scripts"), "--decide"],
                           cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("handover", json.loads(self.body(".rulestop/packs.json")))     # whole or not at all
        self.start("--decide")
        now = self.handover()
        self.assertEqual((now["notes_file"], now["give_at_start"], now["handover_file"]), ("NEXT.md", True, "HANDOVER.md"))
        self.assertEqual((now["on"], now["mode"], now["max_kb"], now["window_tokens"]), (True, "watch", 40, 150000))

    def test_a_pack_the_person_switched_on_and_left_as_it_is_stays_so(self):
        self.run_py("setup.py", "--pack", "handover")
        entry = self.handover()
        self.assertEqual((entry["notes_file"], entry["give_at_start"]), ("", False))
        self.start("--decide")
        self.assertEqual(self.handover(), entry)

    def test_a_value_the_person_set_is_not_changed(self):
        for theirs in ({"notes_file": "MY.md"}, {"give_at_start": True}, {"handover_file": "H.md"}, {"on": False}):
            with self.subTest(theirs=theirs):
                entry = dict({"on": True, "mode": "warn", "notes_file": "", "handover_file": "",
                              "give_at_start": False}, **theirs)
                self.put(".rulestop/packs.json", json.dumps({"handover": entry}))
                self.start("--decide")
                self.assertEqual(self.handover(), entry)
                os.remove(os.path.join(self.p, ".rulestop", "start.json"))


class Examples(Start):
    def test_the_example_rows_are_not_rules_of_the_persons(self):
        self.start("--decide")
        text = self.body("RULES.md")
        self.assertIn("Example", text)
        self.assertNotIn("| YOU |", text)
        rows = [l for l in text.split("\n") if l.startswith("| D-")]
        self.assertEqual(len(rows), 2, rows)      # the two decided for them, and no example
        self.assertTrue(rows[0].startswith("| D-001 |"), rows)
        self.assertEqual(self.body(".rulestop/live-rules.md"), "")
        out = self.run_py("rules.py", "for", "merge").stdout
        self.assertNotIn("written reason", out)


class NewRules(Start):
    def write(self, content):
        return self.hook("Write", {"file_path": os.path.join(self.p, "RULES.md"), "content": content})

    def test_a_new_projects_rules_file_is_not_emptied_and_its_table_stays(self):
        self.run_py("setup.py")            # the file as it is made: no row yet
        text = self.body("RULES.md")
        for content in ("", "\n\n", "other content\n"):
            self.assertRefused(self.write(content), "RULES.md")
        self.put("RULES.md", text + "\nA prose rule of my own.\n")
        self.assertRefused(self.write(""), "RULES.md")
        self.assertRefused(self.write("A prose rule of my own.\n"), "table")
        self.assertRefused(self.hook("Edit", {"file_path": os.path.join(self.p, "RULES.md"),
                                              "old_string": text[text.index("| id |"):], "new_string": ""}), "table")
        other = "| name | value |\n|---|---|\n| a | b |\n"
        self.assertRefused(self.write(other), "table")                 # another table is not the rules table
        self.put("RULES.md", text + "\n" + other)
        self.assertEqual(self.write(text).returncode, 0)               # and may go
        for content in (text + "| D-001 | New. | all | yours | x | x | none |\n", text + "A line.\n",
                        text.replace("One rule per row", "One rule in each row")):
            self.put("RULES.md", text)
            self.assertEqual(self.write(content).returncode, 0, content)


if __name__ == "__main__":
    unittest.main()
