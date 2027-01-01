"""Git commands and another conversation's handover that is not saved in git: stopped exactly when it would be lost.
Each command is also really run in a copy of the made-up project, so that git says what would be lost."""
import os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_file import full
import test_many
from test_many import Many

SIGNS = "handovers/signs.md"
LINE = "Print the signs."

LOSES = ("git checkout -f", "git checkout --force main", "git switch -f other", "git switch --discard-changes other",
         "git restore :/", "git restore '*.md'", "git checkout -- '*.md'", "git checkout .", "git restore -s HEAD -- handovers",
         "git checkout HEAD -- :/", "git -C handovers restore :/", "git reset --hard", "git stash", "git stash push -- handovers",
         "git rm -rf .", "git co", "git wipe", "git restore -- {handovers,handovers}/signs.md", "f=handovers; git restore -- $f",
         "echo handovers/signs.md | xargs git restore", "git checkout-index -f -a", "git read-tree -u --reset HEAD",
         "git checkout-index -f handovers/signs.md")
FREE = ("git status", "git log --oneline", "git diff", "git show HEAD", "git add -A", "git commit -qam work", "git branch x",
        "git checkout -b y", "git checkout other", "git switch other", "git restore --staged .", "git restore notes.txt",
        "git checkout -- notes.txt", "git rm --cached handovers/signs.md", "git rm -q notes.txt", "git clean -n", "git clean -fd src",
        "git reset", "git reset --merge", "git stash list", "git stash push -- notes.txt", "git grep Print", "git ls-files",
        "git fetch -q . main", "git merge-base HEAD other", "git checkout -m other", "git mv notes.txt kept.txt", "git rm -r -q src")


class Git(Many):
    save = test_many.TwoConversations.save

    def setUp(self):
        super().setUp()
        self.put_named("signs", "Old.")
        os.makedirs(os.path.join(self.p, "src"))
        self.file("src/a.py", "a\n")
        self.file("notes.txt", "n\n")
        self.sh("git add -A && git commit -q -m two && git branch other")
        self.sh("git config alias.co 'checkout -f' && git config alias.wipe '!git checkout -f'")

    def mine(self):
        """Saved by conversation a, not by git."""
        for _ in range(2):
            self.save("claude", "a", SIGNS, LINE)

    def lost(self, cmd):
        top = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, top, True)
        shutil.copytree(self.p, top + "/p", symlinks=True)
        subprocess.run(cmd, shell=True, executable=shutil.which("bash"), cwd=top + "/p", env=self.env, capture_output=True)
        try:
            with open(os.path.join(top, "p", SIGNS), encoding="utf-8") as f:
                return LINE not in f.read()
        except OSError:
            return True

    def check(self, cmd, stopped):
        self.mine()
        r = self.hook("Bash", {"command": cmd})
        self.assertEqual(r.returncode, 2 if stopped else 0, cmd + "\n" + r.stderr)
        if stopped:
            self.assertIn("saved by another conversation", r.stderr)

    def test_what_would_lose_it_asks_first(self):
        for cmd in LOSES:
            with self.subTest(cmd):
                self.mine()
                self.assertTrue(self.lost(cmd), "git itself keeps it: " + cmd)
                self.check(cmd, True)

    def test_ordinary_work_is_free(self):
        for cmd in FREE:
            with self.subTest(cmd):
                self.mine()
                self.assertFalse(self.lost(cmd), "git itself loses it: " + cmd)
                self.check(cmd, False)

    def test_one_git_does_not_track(self):
        self.sh("git rm -q --cached %s && git commit -qm untracked" % SIGNS)
        for cmd, stopped in (("git clean -fd handovers", True), ("git clean -f handovers", True), ("git stash -u", True),
                             ("git clean -f src", False), ("git clean -nd", False), ("git checkout -f", False),
                             ("git reset --hard", False), ("git stash", False), ("git restore .", False),
                             ("git clean -fd -e signs.md handovers", False)):
            with self.subTest(cmd):
                self.mine()
                self.assertEqual(self.lost(cmd), stopped, cmd)
                self.check(cmd, stopped)

    def test_once_git_has_it_nothing_is_lost(self):
        self.mine()
        self.sh("git commit -qam saved")
        for cmd in ("git checkout -f", "git restore :/", "git reset --hard", "git rm -q " + SIGNS):
            with self.subTest(cmd):
                self.assertEqual(self.hook("Bash", {"command": cmd}).returncode, 0, cmd)


    def stops(self, cmd):
        r = self.hook("Bash", {"command": cmd})
        self.assertIn(r.returncode, (0, 2), cmd + "\n" + r.stderr)
        return r.returncode == 2

    def test_a_verb_that_only_reads_passes_whatever_its_folder_or_variables(self):
        for cmd in ('git -C "$(pwd)" log --oneline -1', 'git -C "$PWD" status', 'git -C "$REPO" diff', 'git --git-dir="$D" log',
                    'git -C "$X" add -A', 'git -C "$X" commit -qm s', 'git log --grep="$T"', 'git diff "$A" -- {src,handovers}'):
            with self.subTest(cmd):
                self.mine()
                self.assertFalse(self.stops(cmd))
        for cmd in ('git -C "$X" reset --hard', 'git -C "$X" co', 'git -C "$X" checkout -f', 'git -C "$X" diff --output=' + SIGNS):
            with self.subTest(cmd):
                self.mine()
                self.assertTrue(self.stops(cmd))

    def test_the_stop_is_the_stopped_command_s_own(self):
        for harmless in ('git checkout "$BRANCH"', "git checkout -- src/{a,b}.py", "git ls-files src | git restore --pathspec-from-file=-",
                         "git add -A && git commit -qm s && git reset --hard"):
            with self.subTest(harmless):
                self.mine()
                self.assertTrue(self.stops(harmless))
                self.assertFalse(self.stops(harmless), "the same again")
                for harmful, other in (("git reset --hard", "git restore :/"), ("git checkout -f", "git stash"), ("rm " + SIGNS, None)):
                    self.assertTrue(self.stops(harmful), "after it: " + harmful)
                    self.assertFalse(self.stops(harmful), "the same again: " + harmful)
                    if other:
                        self.assertTrue(self.stops(other), "another after " + harmful)

    def test_one_left_unrepeated_and_a_file_edit(self):
        self.mine()
        self.assertTrue(self.stops('git checkout "$BRANCH"'))
        self.assertTrue(self.stops("git reset --hard"))
        self.mine()
        edit = {"file_path": SIGNS, "content": "x"}
        self.assertEqual(self.hook("Write", edit).returncode, 2)
        self.assertTrue(self.stops("git reset --hard"))
        self.assertEqual(self.hook("Write", dict(edit, content="read it, written anew")).returncode, 0)

    def test_dry_run_takes_nothing(self):
        for cmd in ("git reset --hard -q $(git rev-parse HEAD) --dry-run", "git rm -rf handovers --dry-run", "git add -A --dry-run"):
            with self.subTest(cmd):
                self.mine()
                self.assertFalse(self.lost(cmd))
                self.assertFalse(self.stops(cmd))
        for cmd in ("git reset --hard -q $(git rev-parse HEAD)", "git rm -rf handovers", 'git reset --hard "$(git rev-parse HEAD)"\n--dry-run'):
            with self.subTest(cmd):
                self.mine()
                self.assertTrue(self.stops(cmd))

    def test_clean_without_f_where_git_does_not_ask_for_it(self):
        self.sh("git rm -q --cached %s && git commit -qm untracked" % SIGNS)

        def both(cmd, stopped):
            with self.subTest(cmd):
                self.mine()
                self.assertEqual(self.lost(cmd), stopped, cmd)
                self.check(cmd, stopped)
        for word in ("requireForce=false", "requireforce=no", "requireForce=off", "requireForce=0"):
            both("git -c clean.%s clean -d handovers" % word, True)
        both("git -c clean.requireForce=false clean -nd handovers", False)
        both("git clean -d handovers", False)
        self.sh("git config clean.requireForce off")
        both("git clean -d handovers", True)
        both("git clean -d src", False)
        both("git -c clean.requireForce=true clean -d handovers", False)


class Words(Many):
    def said(self, done):
        self.file("HANDOVER.md", full(Done_and_how_it_was_checked=done))
        out = self.command("check")[1]
        return [k for k, words in (("uncommitted", "are not committed"), ("git", "does not have"),
                                   ("git", "are on no remote")) if words in out]

    def test_a_dash_nil_and_na_are_nothing(self):
        self.file("loose.txt", "x\n")
        for text in ("Uncommitted files: n/a", "Uncommitted: nil", "Not committed: -", "There isn't anything uncommitted."):
            with self.subTest(text):
                self.assertIn("uncommitted", self.said(text))
        for text in ("Not committed:\n- loose.txt", "Uncommitted: loose.txt - a draft"):
            with self.subTest(text):
                self.assertNotIn("uncommitted", self.said(text))

    def test_a_commit_said_to_be_gone_is_not_put_forward(self):
        for text in ("Commit deadbeef1234 does not exist any more.", "I reverted commit deadbeef1234 and dropped it.",
                     "Squashed away commit deadbeef1234.", "Commit deadbeef1234 no longer exists."):
            with self.subTest(text):
                self.assertNotIn("git", self.said(text))
        self.assertIn("git", self.said("Fixed it in commit deadbeef1234."))

    def test_the_remote_control_page_is_no_push(self):
        self.file("a.txt", "x\n")
        self.sh("git add -A && git commit -qm a")
        self.assertNotIn("git", self.said("The photo is on the remote control page."))
        for text in ("It is on the remote.", "It is on the remote now.", "It is on the remote branch."):
            with self.subTest(text):
                self.assertIn("git", self.said(text))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
