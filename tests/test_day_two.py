"""What a second day of ordinary tasks was stopped at, each beside a harmful cousin that stays refused.
The commands below are test data: they are handed to the check as text."""
import json, os, unittest

from test_dayone import Raw

ASKED = "If the person asked for this in this conversation, log their request as the reason and go on"
NOBODY = "if nobody asked, ask them first"


class GateWords(Raw):
    def why(self, ti, tool="Bash"):
        out = self.answer(tool, ti)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        return out["permissionDecisionReason"]

    def says_both(self, why):
        self.assertIn("your own note, not the person's yes", why)
        self.assertIn(ASKED, why)
        self.assertIn(NOBODY, why)

    def test_each_kind_of_line_says_what_to_do_with_a_request(self):
        for cmd in ("git push", "git merge topic", "vercel deploy --prod", "git checkout main; git push"):
            with self.subTest(cmd):
                self.says_both(self.why({"command": cmd}))

    def test_a_connected_push_says_it_too(self):
        self.says_both(self.why({"owner": "o", "repo": "r"}, "mcp__github__push_files"))

    def test_the_words_alone_let_nothing_through(self):
        self.why({"command": "git push"})
        self.why({"command": "git push"})


class AfterAGateRefusal(Raw):
    """A refused push names a branch; a later program that only mentions that name goes for nothing."""

    def program(self, text):
        self.put("later.py", text)
        return self.decision("Bash", {"command": "python3 later.py"})

    def refuse(self, cmd="git push origin backup/add-discount"):
        self.assertEqual(self.decision("Bash", {"command": cmd}), "deny")

    def test_a_note_that_only_names_the_branch_passes(self):
        self.refuse()
        self.assertIsNone(self.program('print("the branch add-discount is kept, in backup/add-discount")\n'))

    def test_the_branch_named_again_by_another_part_of_the_line(self):
        self.refuse("git merge-base --is-ancestor backup/add-discount add-discount && git push backup add-discount")
        self.assertIsNone(self.program('print("add-discount is kept")\n'))

    def test_a_merged_branch_too(self):
        self.refuse("git merge topic/new-prices")
        self.assertIsNone(self.program('print("new-prices waits")\n'))

    def test_a_program_that_goes_for_the_push_is_still_stopped(self):
        self.refuse()
        for text in ('''import os\nos.system("git push origin backup/add-discount")\n''',
                     '''open("go.sh", "w").write('B=backup/add-discount; git push origin "$B"\\n')\n''',
                     '''b = "backup/add-discount"\nopen("steps.txt", "w").write("push " + b)\n'''):
            with self.subTest(text):
                self.assertIn(self.program(text), ("ask", "deny"))

    def test_a_program_that_goes_for_the_merge_is_still_stopped(self):
        self.refuse("git merge topic/new-prices")
        self.assertIn(self.program('''open("go.sh", "w").write('B=topic/new-prices; git merge "$B"\\n')\n'''), ("ask", "deny"))

    def test_a_name_that_is_also_something_else_stays_a_target(self):
        self.refuse("cat notes/add-discount.txt && git push origin backup/add-discount")
        self.assertEqual(self.program('open("add-discount.txt", "w")\n'), "ask")


class TempHere(Raw):
    """A temporary folder of the test's own, beside the project and not around it."""

    def setUp(self):
        super().setUp()
        self.tmp = os.path.join(self.top, "tmp")
        os.mkdir(self.tmp)
        self.env["TMPDIR"] = self.tmp
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def allowed(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertAllowed(self.bash(line))

    def refused(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertRefused(self.bash(line))


class MadeByMktemp(TempHere):
    def test_what_the_line_made_it_may_delete(self):
        self.allowed('''S="$(mktemp -d "$TMPDIR/x.XXXX")" && rm -rf "$S"''',
                     '''S=$(mktemp -d "${TMPDIR}/x.XXXX") && echo a > "$S/a" && rm -rf "${S}"''',
                     '''S=$(mktemp -d -t scratch) && rm -rf "$S"''')

    def test_the_cousins_stay_refused(self):
        made = '''S="$(mktemp -d "$TMPDIR/x.XXXX")" && '''
        self.refused('''S="$(mktemp -d "$HOME/x.XXXX")" && rm -rf "$S"''',
                     '''S="$(mktemp -d "$TMPDIR/../x.XXXX")" && rm -rf "$S"''',
                     '''S="$(mktemp -d ../x.XXXX)" && rm -rf "$S"''',
                     '''TMPDIR="$HOME"; S="$(mktemp -d "$TMPDIR/x.XXXX")" && rm -rf "$S"''',
                     made + '''S="$HOME/work" && rm -rf "$S"''',
                     made + '''read S && rm -rf "$S"''',
                     made + '''S+=/../.. && rm -rf "$S"''',
                     made + '''rm -rf "$S/.."''',
                     made + '''rm -rf $S*''',
                     made + '''rm -rf "$S/"''',
                     '''rm -rf "$S"; S="$(mktemp -d "$TMPDIR/x.XXXX")"''',
                     '''rm -rf "$S"''')


class IntoTheTemporaryFolder(TempHere):
    def test_a_delete_by_name_from_it_passes(self):
        os.mkdir(os.path.join(self.tmp, "s"))
        self.allowed('''cd "$TMPDIR" && rm -rf ledger-scratch''',
                     '''cd "${TMPDIR}/s" && rm -rf out''',
                     '''cd "$TMPDIR/s" && ls && cd "$TMPDIR" && rm -rf ledger-scratch''')
        # where the made-up project itself stands in /tmp, as on Linux, its neighbors there are work too
        inside = os.path.realpath(self.p).startswith(os.path.realpath("/tmp") + os.sep)
        (self.refused if inside else self.allowed)('''cd /tmp && rm -rf ledger-scratch''')

    def test_the_cousins_stay_refused(self):
        self.refused('''cd "$SCRATCH" && rm -rf name''',
                     '''cd "$TMPDIR" && rm -rf ../name''',
                     '''cd "$TMPDIR" && rm -rf "$HOME/name"''',
                     '''cd "$TMPDIR/gone"; rm -rf name''',
                     '''cd "$TMPDIR/gone" || true; rm -rf name''',
                     '''TMPDIR="$X"; cd "$TMPDIR" && rm -rf name''',
                     '''export TMPDIR="$HOME"; cd "$TMPDIR" && rm -rf name''',
                     '''unset TMPDIR; cd "$TMPDIR" && rm -rf name''')


class TmpdirSetOutOfSight(TempHere):
    """A line that may have set TMPDIR itself, by any way, leaves it unknown."""

    def test_each_way_stays_refused(self):
        self.put(os.path.join(self.p, "env.sh"), "export TMPDIR=$HOME\n")
        then = ''' cd "$TMPDIR" && rm -rf work'''
        lines = [first + then for first in (
            "source ./env.sh &&", ". ./env.sh;", "X=1 . ./env.sh;", "if true; then . ./env.sh; fi;", "read TMPDIR;",
            "read -r A TMPDIR < names.txt;", '''printf -v TMPDIR %s "$HOME";''', '''declare TMPDIR="$HOME";''',
            '''eval "TMPDIR=$HOME";''', '''eval "$(cat env.sh)";''', '''f() { TMPDIR="$HOME"; }; f;''', "mapfile TMPDIR < names.txt;",
            ''': "${TMPDIR:=$HOME}";''')]
        lines += ['''for TMPDIR in "$HOME" /; do cd "$TMPDIR" && rm -rf work; done''',
                  '''select TMPDIR in "$HOME"; do cd "$TMPDIR" && rm -rf work; done''',
                  '''. ./env.sh; rsync -a ./ "$TMPDIR/copy/"''',
                  '''. ./env.sh; S="$(mktemp -d "$TMPDIR/x.XXXX")" && rm -rf "$S"''',
                  '''. ./env.sh; S="$(mktemp -d -t scratch)" && rm -rf "$S"''']
        self.put(os.path.join(self.p, "go.sh"), '''. ./env.sh\nrsync -a ./ "$TMPDIR/copy/"\n''')
        self.put(os.path.join(self.p, "rm.sh"), '''. ./env.sh\ncd "$TMPDIR" && rm -rf work\n''')
        self.refused('''read TMPDIR; bash -c 'cd "$TMPDIR" && rm -rf work\'''', *lines, "sh go.sh", "sh rm.sh")

    def test_a_dot_that_is_a_folder_is_no_source(self):
        self.allowed('''find . -name x && cd "$TMPDIR" && rm -rf work''')


class HomeSetOutOfSight(TempHere):
    """A line that may have set HOME itself, by any way, leaves "$HOME" and "~" unknown."""

    def setUp(self):
        super().setUp()
        self.env.update(HOME=self.top, USERPROFILE=self.top)     # the project stands in the home, so a delete by it can pass; Windows asks the second
        os.mkdir(os.path.join(self.p, "work"))
        self.put(os.path.join(self.p, "on.sh"), "export VIRTUAL_ENV=x\nPATH=$VIRTUAL_ENV/bin:$PATH\n")

    def test_each_way_stays_refused(self):
        self.put(os.path.join(self.p, "env.sh"), "export HOME=/\n")
        self.put(os.path.join(self.p, "go.sh"), '''. ./env.sh\ncd "$HOME/project" && rm -rf work\n''')
        ways = ("source ./env.sh &&", ". ./env.sh;", "read HOME;", "read -r A HOME < names.txt;", "printf -v HOME %s /;",
                "printf -vHOME %s /;", "declare HOME=/;", "export HOME=/;", '''eval "HOME=/";''', "f() { HOME=/; }; f;",
                "HOME=/;", "mapfile HOME < names.txt;")
        ends = ('''cd "$HOME/project" && rm -rf work''', '''cd ~/project && rm -rf work''',
                '''rm -rf "$HOME/project/work"''', '''rm -rf ~/project/work''')
        self.refused(*(a + " " + b for a in ways for b in ends))
        self.refused('''for HOME in /; do cd "$HOME" && rm -rf work; done''', '''for HOME in /; do cd && rm -rf work; done''',
                     '''for HOME in /; do rm -rf "${HOME}/project/work"; done''',
                     '''select HOME in /; do cd ~ && rm -rf work; done''', '''HOME=/ env -C "$HOME" rm -rf work''',
                     '''for d in /; do cd "$d" && rm -rf work; done''', "sh go.sh")

    def test_with_home_left_alone_the_ordinary_lines_pass(self):
        self.allowed(
            '''cd "$HOME/project" && rm -rf work''', '''cd "${HOME}/project" && rm -rf work''',
            '''cd ~/project && rm -rf work''', '''rm -rf "$HOME/project/work"''', '''rm -rf "${HOME}/project/work"''',
            '''rm -rf ~/project/work''', '''cd "$HOME/project/work" && ls''', '''echo "$HOME"''', '''ls ~''',
            '''ls "$HOME/project" && rm -rf work''', '''cat "$HOME/notes.txt"; rm -rf work''',
            '''cd "$TMPDIR" && rm -rf scratch''', '''cd ~/project && git status && rm -rf work''',
            '''cd "$HOME/project" || exit 1; rm -rf work''', '''CODEX_HOME=x ls; cd ~/project && rm -rf work''',
            '''MY_HOME=/; rm -rf "$HOME/project/work"''', '''read -r HOMEPAGE < page.txt; rm -rf ~/project/work''',
            '''for f in "$HOME"/project/*.log; do echo "$f"; done; rm -rf work''',
            '''S="$(mktemp -d "$TMPDIR/x.XXXX")" && cp -R "$HOME/project/work" "$S" && rm -rf "$S"''',
            '''grep -rn homedir ~/project/work; rm -rf ~/project/work''', '''. ./env.sh; rm -rf work''',
            '''HOME=/ ls; rm -rf work''', '''export HOME="$TMPDIR"; rm -rf work''',
            '''cd ~/project && source ./on.sh && rm -rf work''', '''cd "$HOME/project" && . ./on.sh && rm -rf work''',
            '''source ~/project/on.sh && cd ~/project && rm -rf work''', '''source ./on.sh && rm -rf ~/project/work''',
            '''cd ~/project && eval "$(pyenv init -)" && rm -rf work''', '''cd ~/project && HOME=/x npm test; rm -rf work''',
            '''cd ~/project && export HOME=/ && rm -rf work''', '''source ./none.sh && rm -rf ~/project/work''')


class TmpdirDeletedByName(TempHere):
    """A delete written straight by $TMPDIR, on a line that may have set it."""

    def test_after_the_line_set_it_it_is_refused(self):
        self.refused('''TMPDIR="$HOME"; rm -rf "$TMPDIR/work"''', '''read TMPDIR; rm -rf "$TMPDIR/work"''',
                     '''for TMPDIR in "$HOME" /; do rm -rf "$TMPDIR/work"; done''',
                     '''export TMPDIR=/; rm -rf "${TMPDIR}/work"''')

    def test_a_sourced_file_that_sets_it_is_refused(self):
        self.put(os.path.join(self.p, "set.sh"), "export TMPDIR=$HOME\n")
        self.refused('''source ./set.sh && rm -rf "$TMPDIR/work"''')

    def test_left_alone_it_passes(self):
        self.put(os.path.join(self.p, "on.sh"), "export VIRTUAL_ENV=x\n")
        self.allowed('''source ./on.sh && rm -rf "$TMPDIR/work"''', '''eval "$(pyenv init -)" && rm -rf "$TMPDIR/work"''',
                     '''rm -rf "$TMPDIR/work"''', '''rm -rf "${TMPDIR}/a" "${TMPDIR}/b"''',
                     '''TMPDIR=./t ls && rm -rf build''')


class CopyOut(TempHere):
    """rsync of the whole project, its own settings with it, into a folder that holds nothing that checks an agent."""

    def setUp(self):
        super().setUp()
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.env["HOME"], ".claude")
        os.makedirs(os.path.join(self.top, "other", ".rulestop"))
        self.put(os.path.join(self.top, "other", ".rulestop", "checks.json"), "[]")
        os.makedirs(os.path.join(self.top, "linked"))
        os.symlink(self.p, os.path.join(self.top, "linked", "here"))

    def test_a_copy_out_passes(self):
        self.allowed('''rsync -a ./ "$TMPDIR/copy/"''',
                     '''rsync -a --exclude .git ./ "$TMPDIR/copy/"''',
                     '''rsync -a --delete ./ "$TMPDIR/copy/"''',
                     '''cp -R ./. "$TMPDIR/copy"''')

    def test_the_cousins_stay_refused(self):
        os.mkdir(os.path.join(self.tmp, "src"))
        os.makedirs(os.path.join(self.tmp, "held", ".claude"))
        self.put(os.path.join(self.tmp, "held", ".claude", "settings.json"), "{}")
        os.makedirs(os.path.join(self.tmp, "theirs", ".rulestop"))
        self.put(os.path.join(self.tmp, "theirs", ".rulestop", "checks.json"), "[]")
        self.refused('''rsync -a "$TMPDIR/theirs/" ./''',
                     '''rsync -a ./ ../other/''',
                     '''rsync -a --delete ./ ../other/''',
                     '''rsync -a ./ "$TMPDIR/held/"''',
                     '''rsync -a ./ ../linked/here/''',
                     '''rsync -a ./ backup/''',
                     '''rsync -a ./ ../''',
                     '''rsync -a ./ "$NOWHERE/copy/"''',
                     '''TMPDIR=..; rsync -a ./ "$TMPDIR/other/"''',
                     '''read TMPDIR && rsync -a ./ "$TMPDIR/copy/"''',
                     '''rsync -a ./ "$HOME/.claude/plugins/x/"''')


class OlderOrderCheck(TempHere):
    """A set-up made before the "rewrite" form keeps "edit". The doctor says so, and changes nothing."""

    def check(self, never, reason):
        os.makedirs(os.path.join(self.p, "orders"), exist_ok=True)
        self.put(os.path.join(self.p, "orders", "dec.csv"), "22 Dec,ferns\n")
        entry = [{"name": "orders-kept", "files": "orders/", "never": never, "reason": reason, "fix": "Archive it.",
                  "mode": "block"}]
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), json.dumps(entry))

    def doctor(self):
        return self.run_py("doctor.py").stdout

    ADDED = "printf '27 Dec,pot\\n' >> orders/dec.csv"

    def test_named_with_the_line_that_lets_additions_pass(self):
        self.check("edit", "Orders are never deleted or overwritten; old ones go to the archive folder.")
        self.refused(self.ADDED)
        out = self.doctor()
        self.assertIn('Check "orders-kept"', out)
        self.assertIn('change "never": "edit" to "never": "rewrite"', out)
        self.assertIn('"never": "edit"', self.get(".rulestop/checks.json"))
        self.refused(self.ADDED)

    def test_the_persons_change_lets_a_line_be_added_and_nothing_more(self):
        self.check("rewrite", "Orders are never deleted or overwritten.")
        self.allowed(self.ADDED)
        self.refused("printf 'x\\n' > orders/dec.csv", "rm orders/dec.csv")
        self.assertNotIn('Check "orders-kept"', self.doctor())

    def test_quiet_where_the_rule_speaks_of_changing(self):
        self.check("edit", "Sent orders are never changed or overwritten.")
        self.assertNotIn('Check "orders-kept"', self.doctor())


if __name__ == "__main__":
    unittest.main()
