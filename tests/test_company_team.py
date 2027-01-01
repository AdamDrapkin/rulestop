"""company.py team: one command sets up a whole team, writes only after a yes, and writes over nothing."""
import json, os, subprocess, sys, unittest

from test_company import SCRIPT, Base, git

ALL = ["builder-1", "builder-2", "checker", "lead"]


class Team(Base):
    def setUp(self):
        super().setUp()
        git(self.p, "init", "-q")
        for key, value in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
            git(self.p, "config", key, value)
        git(self.p, "commit", "-q", "--allow-empty", "-m", "one")

    def members(self):
        return sorted(f[:-5] for f in os.listdir(os.path.join(self.p, "company", "members")))

    def member(self, who):
        return json.loads(self.read("members", who + ".json"))

    def whole(self):
        """Every file of the project outside git's own folder, with its text."""
        found = {}
        for path in self.files():
            if not path.startswith(".git" + os.sep):
                with open(os.path.join(self.p, path), encoding="utf-8") as f:
                    found[path] = f.read()
        return found

    def commits(self):
        return subprocess.run(["git", "-C", self.p, "rev-list", "--count", "HEAD"], capture_output=True,
                              text=True).stdout.strip()

    def terminal(self, answers, *args):
        """Run at a made-up terminal, giving one answer to each question."""
        try:
            import pty
        except ImportError:
            self.skipTest("no terminal to make here")
        top, bottom = pty.openpty()
        os.write(top, "".join(a + "\n" for a in answers).encode())
        try:
            return subprocess.run([sys.executable, SCRIPT, "team"] + list(args), cwd=self.p, stdin=bottom,
                                  capture_output=True, text=True, timeout=60)
        finally:
            os.close(top)
            os.close(bottom)

    def test_without_a_yes_it_shows_what_it_would_write_and_writes_nothing(self):
        said = self.c("team", ok=False)
        for word in ALL + ["company/company.json", "--yes", "Nothing is written"]:
            self.assertIn(word, said)
        self.assertEqual(self.whole(), {})

    def test_one_line_sets_up_the_team_and_commits_only_its_own_files(self):
        with open(os.path.join(self.p, "ferns.txt"), "w") as f:
            f.write("sage\n")
        git(self.p, "add", "ferns.txt")
        said = self.c("team", "--yes")
        self.assertEqual(self.members(), ALL)
        self.assertEqual(self.member("lead")["answers_to"], "person")
        for who in ("builder-1", "builder-2", "checker"):
            self.assertEqual(self.member(who)["answers_to"], "lead")
        self.assertEqual(said.count("The first message to give"), 4)
        self.assertEqual(self.commits(), "2")
        shown = subprocess.run(["git", "-C", self.p, "show", "--name-only", "--format=", "HEAD"], capture_output=True,
                               text=True).stdout.split()
        self.assertEqual(sorted(shown), ["company/.gitignore", "company/LEAD-WINDOW.md", "company/company.json"])
        # an agent's one line confirms nothing for the person, and that is all that is left
        last = said.strip().splitlines()[-1]
        self.assertIn("confirm", last)
        faults = self.run_in(self.p, "check").stdout
        self.assertEqual([l for l in faults.splitlines() if l.startswith("- ") and "confirmed by nobody" not in l], [])

    def test_at_a_terminal_the_person_confirms_and_check_finds_nothing_missing(self):
        r = self.terminal(["3", "boss", "judge", "", "", "Sam", "yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.members(), ["boss", "builder-1", "builder-2", "builder-3", "judge"])
        self.assertEqual(r.stdout.strip().splitlines()[-1], "Nothing is missing, in 5 members checked.")
        self.assertIn("Nothing is missing, in 5 members", self.c("check"))

    def test_a_no_at_the_terminal_writes_nothing(self):
        r = self.terminal(["", "", "", "", "", "Sam", "no"])
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.whole(), {})

    def test_the_person_is_not_one_of_the_members(self):
        r = self.terminal(["", "", "", "", "", "lead", "yes"])
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.whole(), {})

    def test_twice_in_a_row_changes_nothing(self):
        self.c("team", "--yes")
        first, commits = self.whole(), self.commits()
        said = self.c("team", "--yes")
        self.assertIn("Nothing to add", said)
        self.assertEqual((self.whole(), self.commits()), (first, commits))

    def test_run_again_at_a_terminal_it_only_asks_for_the_missing_yes(self):
        self.c("team", "--yes")
        r = self.terminal(["", "", "", "Sam", "yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip().splitlines()[-1], "Nothing is missing, in 4 members checked.")

    def test_members_that_are_there_are_kept_as_they_are(self):
        self.c("init", "--yes")
        self.c("member", "head", "--answers-to", "person", "--model", "mine", "--may", "read")
        self.c("member", "ann", "--answers-to", "head", "--model", "mine", "--may", "read")
        had = {who: self.read("members", who + ".json") for who in ("head", "ann")}
        self.c("team", "--yes")
        self.assertEqual({who: self.read("members", who + ".json") for who in had}, had)
        self.assertEqual(self.members(), ["ann", "checker", "head"])
        self.assertEqual(self.member("checker")["answers_to"], "head")

    def test_files_of_the_same_name_are_not_written_over(self):
        os.makedirs(os.path.join(self.p, "company", "orders"))
        for rel, text in (("LEAD-WINDOW.md", "mine\n"), ("orders/builder-1.md", "my list\n")):
            with open(os.path.join(self.p, "company", *rel.split("/")), "w") as f:
                f.write(text)
        said = self.c("team", "--yes")
        self.assertIn("kept", said)
        self.assertEqual(self.read("LEAD-WINDOW.md"), "mine\n")
        # as init does, a line saying where the program is may be added under theirs; theirs stays
        self.assertTrue(self.read("orders", "builder-1.md").startswith("my list\n"))
        shown = subprocess.run(["git", "-C", self.p, "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertIn("?? company/LEAD-WINDOW.md", shown)

    def test_a_file_called_company_is_left_alone(self):
        with open(os.path.join(self.p, "company"), "w") as f:
            f.write("my notes\n")
        said = self.c("team", "--yes", ok=False)
        self.assertIn("Nothing is written", said)
        self.assertEqual(self.whole(), {"company": "my notes\n"})

    def test_bad_numbers_and_words_write_nothing(self):
        for args in (["--builders", "0"], ["--builders", "99"], ["--builders", "two"], ["--lead", "person"],
                     ["--lead", "a b"], ["--banana", "1"], ["--lead"]):
            self.c("team", "--yes", *args, ok=False)
        self.assertEqual(self.whole(), {})

    def test_one_who_leads_and_checks(self):
        self.c("team", "--builders", "1", "--lead", "ann", "--checker", "ann", "--yes")
        self.assertEqual(self.members(), ["ann", "builder-1"])

    def test_a_folder_that_is_no_git_project(self):
        self.p = self.p + "-plain"
        os.mkdir(self.p)
        said = self.c("team", "--yes")
        self.assertIn("not a git project", said)
        self.assertEqual(self.members(), ALL)
        self.assertFalse(json.loads(self.read("company.json"))["pushed_first"])

    def test_a_helper_given_an_order_must_still_take_it(self):
        self.c("team", "--yes")
        self.c("order", "builder-1", "sign", "Paint the sign.")
        self.assertIn("order sign is open and not claimed", self.run_in(self.p, "check").stdout)


if __name__ == "__main__":
    unittest.main()
