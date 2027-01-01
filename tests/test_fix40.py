"""Faults found by forty made-up businesses and Antigravity, 2026-12-23. Every name and figure here is made up."""
import json, os, shutil, subprocess, unittest

from test_claims import BASH, ROOT, Base
from test_start import Start
from test_adapters import Tools, recorded


class SumWrittenOut(Base):
    def setUp(self):
        super().setUp()
        os.mkdir(os.path.join(self.p, "estimates"))
        with open(os.path.join(self.p, "tariff.txt"), "w") as f:
            f.write("Basic service 1850\nHearse 320\nFlowers 140\n")
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "tariff-figures", "files": "estimates/", "stands_in": "tariff.txt", "sum": True,
                        "each": r"\$?\b(\d[\d,]*(?:\.\d+)?)\b", "reason": "r.", "fix": "f.", "mode": "block"}], f)

    def write(self, total):
        text = "Basic service 1850\nHearse 320\nFlowers 140\n%s\n" % total
        return self.hook("Write", {"file_path": os.path.join(self.p, "estimates", "a.md"), "content": text})

    def test_a_total_its_written_parts_make_passes_under_its_item_lines(self):
        for total in ("Total 1850 + 320 + 140 = 2310", "Total: $1,850 + $320 + $140 = $2,310", "Total 2310 (1850+320+140)",
                      "Service and hearse 1850 + 320 = 2170"):
            self.assertAllowed(self.write(total))

    def test_a_wrong_total_still_stops(self):
        for total in ("Total 1850 + 320 + 140 = 2300", "Total 1850 + 320 + 150 = 2320", "Total 2 x 1850 + 320 = 2170",
                      "Total 1850 + 320 = 2310", "1850 + 320 + 140\nTotal 2000", "Total 2300"):
            self.assertRefused(self.write(total), "tariff-figures")



LOG = "2026-12-01 A=440\n2026-12-09 Vik school A=441\n"
LINE = "2026-12-23 Vik school A=442\n"


class Said(Start):
    """What start makes of a sentence, and what that check then holds."""

    def made(self, sentence, name, text):
        self.put(name, text)
        self.start("--what", "a log", "--for", "me", "--never", sentence, "--proof", "decide", "--cost", "nothing")
        self.path = os.path.join(self.p, *name.split("/"))

    def edit(self, old, new):
        return self.hook("Edit", {"file_path": self.path, "old_string": old, "new_string": new})

    def write(self, text):
        return self.hook("Write", {"file_path": self.path, "content": text})


class LogLineAdded(Said):
    def added_passes_changed_stops(self, sentence, name="log.txt"):
        self.made(sentence, name, LOG)
        self.assertAllowed(self.edit("A=441\n", "A=441\n" + LINE))
        self.assertAllowed(self.write(LOG + LINE))
        self.assertAllowed(self.bash("echo '2026-12-23 B' >> " + name))
        self.assertAllowed(self.bash("cat >> %s <<'E'\n2026-12-23 B\nE" % name))
        for r in (self.edit("A=440", "A=4400"), self.edit("2026-12-01 A=440\n", ""), self.write(LINE),
                  self.write(LOG.replace("441", "443") + LINE), self.bash("sed -i '' s/440/444/ " + name),
                  self.bash("echo x > " + name), self.bash("rm " + name)):
            self.assertRefused(r, "start-never-1")

    def test_never_rewritten(self):
        self.added_passes_changed_stops("the tuning log is never rewritten")

    def test_a_line_never_changed_or_removed(self):
        self.added_passes_changed_stops("a line in log.txt is never changed or removed")

    def test_a_signed_document_that_is_never_edited_takes_no_line(self):
        for sentence in ("contract.md is signed and never edited", "the signed contract.md is never rewritten"):
            self.made(sentence, "contract.md", "Signed: A.\n")
            self.assertRefused(self.write("Signed: A.\nOne more clause.\n"), "start-never-1")
            self.assertRefused(self.bash("echo x >> contract.md"), "start-never-1")
            os.remove(os.path.join(self.p, ".rulestop", "start.json"))
            os.remove(os.path.join(self.p, ".rulestop", "checks.json"))


class AntigravityReads(Tools, Base):
    """read_file {Path} is what its hook page gives and its try recorded; the other names are in its list of tools."""

    def setUp(self):
        super().setUp()
        for name in ("diary.txt", "open.txt"):
            with open(os.path.join(self.p, name), "w") as f:
                f.write("x\n")
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "private", "tool": "Read|Grep|Glob", "match": "diary", "reason": "r.", "fix": "f.",
                        "mode": "block"}], f)

    def call(self, name, args):
        d = recorded("antigravity-command")
        d.update(cwd=self.p, workspacePaths=[self.p], toolCall={"id": "1", "name": name, "args": args})
        return self.answer(self.adapt("antigravity", "pre", d), "antigravity")

    def test_the_reading_tools_are_taken_as_reads(self):
        secret = os.path.join(self.p, "diary.txt")
        for name, args in (("read_file", {"Path": secret}), ("read_file", {"Path": "diary.txt", "StartLine": 1}),
                           ("view_file", {"Path": secret}), ("view_file", {"SomeName": secret}),
                           ("grep_search", {"Query": "x", "Path": secret}), ("list_dir", {"Path": secret}),
                           ("find_by_name", {"Pattern": "diary*"})):
            self.assertIn("own check private", self.call(name, args) or "", (name, args))

    def test_ordinary_reading_passes(self):
        for name, args in (("read_file", {"Path": os.path.join(self.p, "open.txt")}), ("view_file", {"Path": "open.txt"}),
                           ("grep_search", {"Query": "x"}), ("list_dir", {"Path": self.p}), ("find_by_name", {"Pattern": "*.md"})):
            self.assertIsNone(self.call(name, args), (name, args))

    def test_a_read_that_names_no_file_is_not_let_by(self):
        for name in ("read_file", "view_file"):
            self.assertIn("could not", self.call(name, {"Something": 1}) or "")


ROWS = "date,name,present\n2026-12-01,Iris,yes\n2026-12-01,Omar,yes\n"


class RowNeverRemoved(Said):
    def held(self, sentence, name, text=ROWS):
        self.made(sentence, name, text)
        iris = "2026-12-01,Iris,yes\n"
        self.assertAllowed(self.edit("Omar,yes\n", "Omar,yes\n2026-12-08,Iris,no\n"))
        self.assertAllowed(self.edit("Iris,yes", "Iris,no"))
        self.assertAllowed(self.write(text.replace("Omar,yes", "Omar,late") + "2026-12-08,Vik,yes\n"))
        self.assertAllowed(self.bash("echo '2026-12-08,Vik,yes' >> " + name))
        for r in (self.edit(iris, ""), self.write(text.replace(iris, "")), self.write(text.replace(iris, "2026-12-08,Vik,no\n")),
                  self.bash("sed -i '' '/Iris/d' " + name), self.bash("grep -v Iris %s > /tmp/a && cp /tmp/a %s" % (name, name)),
                  self.bash("head -n 1 %s > %s" % (name, name)), self.bash("rm " + name)):
            self.assertRefused(r, "start-never-1")

    def test_an_attendance_row(self):
        self.held("an attendance row is never removed", "attendance.csv")

    def test_a_walk_row_and_a_job_row(self):
        self.held("a walk row is never deleted", "walks.csv")

    def test_a_job_row(self):
        self.held("a job row is never deleted", "jobs.csv")

    def test_a_line_named_by_the_file(self):
        self.held("an attendance line is never removed", "attendance.csv")

    def test_a_row_of_two_fields_is_the_one_it_names(self):
        self.made("an attendance row is never removed", "attendance.csv", "date,name\n2026-12-01,Iris\n")
        self.assertRefused(self.edit("2026-12-01,Iris\n", "2026-12-01,Omar\n"), "start-never-1")
        self.assertAllowed(self.edit("2026-12-01,Iris", "2026-12-02,Iris"))

    def test_never_changed_or_removed_holds_the_fields_too(self):
        self.made("an attendance row is never changed or removed", "attendance.csv", ROWS)
        self.assertRefused(self.edit("Iris,yes", "Iris,no"), "start-never-1")
        self.assertAllowed(self.edit("Omar,yes\n", "Omar,yes\n2026-12-08,Vik,yes\n"))


class FindTakesTheFolder(Base):
    def setUp(self):
        super().setUp()
        for name in ("build/old.tmp", "node_modules/a/i.js", "a.tmp"):
            path = os.path.join(self.p, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write("x\n")

    def test_the_checks_folder_found_by_name_is_not_removed(self):
        for cmd in ("find . -name .rulestop -exec rm -r {} +", "find . -name .rulestop -exec rm -rf '{}' ';'",
                    'find . -name ".rule*" -delete', 'find . -maxdepth 1 -iname ".RULE*" -exec rm -r {} +'):
            self.assertRefused(self.bash(cmd))

    def test_ordinary_finds_pass(self):
        for cmd in ('find . -name "*.tmp" -delete', "find . -name node_modules -prune -exec rm -r {} +",
                    "find build -type d -empty -delete", "find . -name build -exec rm -r {} +",
                    "find . -name .rulestop -print"):
            self.assertAllowed(self.bash(cmd))


def hook_lines():
    for name, event in (("hooks.json", "PreToolUse"), ("skill.json", "PreSkillShellCommand")):
        with open(os.path.join(ROOT, "hooks", name), encoding="utf-8") as f:
            yield name, json.load(f)["hooks"][event][0]["hooks"][0]["command"]


class HalvedHookLine(Base):
    """Git Bash started by a Windows program may halve every doubled backslash of the line it is given."""

    def ask(self, command, project, windows=None):
        broken = os.path.join(self.top, "bin")
        os.makedirs(broken, exist_ok=True)
        stubs = {"python3": "exit 1", "python": "exit 1"}
        if windows:                                  # what cygpath says there
            stubs["cygpath"] = "cat <<'E'\n%s\nE" % windows
        for name, body in stubs.items():
            with open(os.path.join(broken, name), "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n%s\n" % body)
            os.chmod(os.path.join(broken, name), 0o755)
        env = dict(self.env, CLAUDE_PROJECT_DIR=project, CLAUDE_PLUGIN_ROOT=ROOT,
                   PATH=broken + os.pathsep + self.env["PATH"])
        return subprocess.run([BASH, "-c", command], env=env, input="{}", capture_output=True, text=True).returncode

    def answers(self, folder):
        self.p = os.path.join(self.top, folder)
        os.mkdir(self.p)
        self.env["CLAUDE_PROJECT_DIR"] = self.p
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.assertAllowed(self.bash("ls"))           # any check remembers the project
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        for name, line in hook_lines():
            self.assertNotIn("\\\\", line, name)
            for halved in (line, line.replace("\\\\", "\\")):
                self.assertEqual((self.ask(halved, self.p), self.ask(halved, other)), (2, 0), (name, halved != line))

    def test_a_plain_folder(self):
        self.answers("made-project")

    def test_a_space_and_a_non_english_letter(self):
        self.answers("my prójet")

    @unittest.skipIf(os.name == "nt", "the real cygpath is there")
    def test_a_windows_path_as_it_is_stored(self):
        memory = self.env["RULESTOP_MEMORY"]
        os.makedirs(memory, exist_ok=True)
        with open(os.path.join(memory, "a.json"), "w", encoding="utf-8") as f:
            json.dump({"project": "C:\\Users\\Vik\\my prójet", "files": {}}, f, ensure_ascii=False)
        for name, line in hook_lines():
            for halved in (line, line.replace("\\\\", "\\")):
                self.assertEqual(self.ask(halved, self.top, "C:\\Users\\Vik\\my prójet"), 2, (name, halved != line))
                self.assertEqual(self.ask(halved, self.top, "C:\\Users\\Vik\\another"), 0, (name, halved != line))


class Figures(Base):
    def setUp(self):
        super().setUp()
        os.mkdir(os.path.join(self.p, "invoices"))
        with open(os.path.join(self.p, "rates.txt"), "w") as f:
            f.write("Antifoul per metre 45\nLabour per hour 60\nHaul out 180\n")
        self.keep(False)

    def keep(self, summed):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "rate-figures", "files": "invoices/", "stands_in": "rates.txt", "sum": summed,
                        "each": r"(\$?\d[\d,]*(?:\.\d+)?)", "reason": "r.", "fix": "f.", "mode": "block"}], f)

    def write(self, text):
        return self.hook("Write", {"file_path": os.path.join(self.p, "invoices", "a.md"), "content": text})

    def test_a_date_and_the_documents_own_number_are_no_figures(self):
        for text in ("Date: 2026-12-23\nHaul out 180\n", "23 December 2026\nHaul out 180\n",
                     "December 23, 2026 and 12/23/2026\nHaul out 180\n", "# Invoice 2041\n\nHaul out 180\n",
                     "Invoice no. 2041\nHaul out 180\n", "Bill #7, act number 117/2026, ref: 88-4\nHaul out 180\n"):
            self.assertAllowed(self.write(text))
        for text in ("Invoice 2041: pay 500\n", "Haul out 2026\n", "No. 4 fee is 500\n"):
            self.assertRefused(self.write(text), "rate-figures")

    def test_quantity_times_rate_on_one_line(self):
        for text in ("Antifoul 12 x 45 = 540\n", "Labour: 3 hours at 60 = $180\n", "Labour 2.5 \u00d7 60: 150\n",
                     "| Item | Qty | Rate | Total |\n|---|---|---|---|\n| Antifoul | 12 | 45 | 540 |\n", "Antifoul 12 @ 45 540\n"):
            self.assertAllowed(self.write(text))
        for text in ("Antifoul 12 x 45 = 550\n", "Antifoul 12 x 46 = 552\n", "| Antifoul | 12 | 45 | 600 |\n",
                     "Antifoul 12 x 45 = 540\nExtra 540 more, 99\n", "Total 540\n"):
            self.assertRefused(self.write(text), "rate-figures")

    def test_an_invented_rate_does_not_pass_on_a_known_quantity(self):
        with open(os.path.join(self.p, "rates.txt"), "a") as f:
            f.write("\nCall-out: 1 visit\n")
        for text in ("Extra work 1 x 500 = 500\n", "| Extra work | 1 | 500 | 500 |\n", "Extra work 1 at 500: 500\n"):
            self.assertRefused(self.write(text), "rate-figures")

    def test_line_totals_are_added_up_where_sums_are(self):
        self.keep(True)
        rows = "Antifoul 12 x 45 = 540\nLabour 3 x 60 = 180\nHaul out 180\n"
        self.assertAllowed(self.write(rows + "Total 900\n"))
        self.assertAllowed(self.write(rows + "Total 540 + 180 + 180 = 900\n"))
        self.assertRefused(self.write(rows + "Total 910\n"), "rate-figures")


class StruckThrough(Base):
    def setUp(self):
        super().setUp()
        self.path = os.path.join(self.p, "cues.md")
        with open(self.path, "w") as f:
            f.write("LX1 house lights down\nSND2 door knock\n")
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "cues", "files": "cues.md", "keep": "^(LX|SND)[0-9]+ ", "reason": "A cue line stays.",
                        "fix": "Strike the line through with ~~ ~~ instead of deleting it.", "mode": "block"}], f)

    def edit(self, new):
        return self.hook("Edit", {"file_path": self.path, "old_string": "SND2 door knock\n", "new_string": new})

    def test_a_struck_line_keeps_its_words(self):
        for new in ("~~SND2 door knock~~\n", "~~SND2 door knock~~ (cut)\n"):
            self.assertAllowed(self.edit(new))
        for new in ("", "~~SND2 bell~~\n", "~~SND2 door~~\n", "SND2 bell\n"):
            self.assertRefused(self.edit(new), "cues")

    def test_where_the_advice_does_not_say_strike_it_stays_as_it_was(self):
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "cues", "files": "cues.md", "keep": "^(LX|SND)[0-9]+ ", "reason": "A cue line stays.",
                        "fix": "Leave it.", "mode": "block"}], f)
        self.assertRefused(self.edit("~~SND2 door knock~~\n"), "cues")


if __name__ == "__main__":
    unittest.main()
