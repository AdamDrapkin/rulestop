"""The optional second verdict before work reaches the main branch. The actions are only asked about, never run."""
import json, os

from test_tickets import Tickets


class Verdict(Tickets):
    def setUp(self):
        super().setUp()
        self.sh("git branch feature && git branch ticket-1-sign")
        self.ticket()

    def on(self):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["tickets"]["verdict_before_merge"] = True
        self.put(path, json.dumps(d))
        self.config(gate=[])                                 # the merge's own logged reason is another check

    def verdict(self, first="PASS", by="bo"):
        self.put("tickets/01-verdict.md", "%s\nBy: %s\n\nLooked at it.\n" % (first, by))

    def test_off_by_default(self):
        self.config(gate=[])
        self.assertAllowed(self.bash("git merge ticket-1-sign"))

    def test_needs_a_pass_from_someone_else(self):
        self.on()
        for cmd in ("git merge ticket-1-sign", "git switch main && git merge ticket-1-sign", "gh pr merge ticket-1-sign"):
            self.assertRefused(self.bash(cmd), "no verdict")
        self.verdict("FAIL")
        self.assertRefused(self.bash("git merge ticket-1-sign"), "not PASS")
        self.verdict(by="Ann")
        self.assertRefused(self.bash("git merge ticket-1-sign"), "its own owner")
        self.verdict(by="")
        self.assertRefused(self.bash("git merge ticket-1-sign"), "By:")
        self.verdict()
        self.assertAllowed(self.bash("git merge ticket-1-sign"))

    def test_the_owner_with_a_full_stop_or_a_word_behind_is_still_the_owner(self):
        self.on()
        for by in ("Ann.", "ann (builder)", "**ann**"):
            self.verdict(by=by)
            self.assertRefused(self.bash("git merge ticket-1-sign"), "its own owner")
        self.verdict(by="Ann Bo")
        self.assertAllowed(self.bash("git merge ticket-1-sign"))

    def test_a_pass_with_more_on_the_line_is_not_one(self):
        self.on()
        for first in ("PASS with two must-fix", "PASS once the sign is moved", "PASSED"):
            self.verdict(first)
            self.assertRefused(self.bash("git merge ticket-1-sign"), "not PASS")
        for first in ("**PASS**", "PASS."):
            self.verdict(first)
            self.assertAllowed(self.bash("git merge ticket-1-sign"))

    def test_a_pull_request_by_number_is_told_what_works(self):
        self.on()
        self.verdict()
        self.assertRefused(self.bash("gh pr merge 7"), "gh pr merge <branch>")
        self.assertAllowed(self.bash("gh pr merge ticket-1-sign"))

    def test_bringing_main_up_to_its_own_copy_is_no_merge_of_work(self):
        self.on()
        self.assertAllowed(self.bash("git merge --ff-only @{u}"))

    def test_a_flag_with_a_word_of_its_own_is_not_the_branch(self):
        self.on()
        self.verdict()
        for flag in ("-R o/r", "--repo o/r", "--body x", "-t x", "--repo=o/r", "--squash"):
            self.assertAllowed(self.bash("gh pr merge %s ticket-1-sign" % flag))
            self.assertAllowed(self.bash("gh pr merge ticket-1-sign %s" % flag))
        self.assertRefused(self.bash("gh pr merge -R o/r 7"), "names no branch")
        self.assertRefused(self.bash("gh pr merge https://example.com/o/r/pull/7"), "names no branch")

    def test_grouped_flags_and_git_flags_with_a_word(self):
        self.on()
        self.verdict()
        for cmd in ("gh pr merge -sdR o/r ticket-1-sign", "gh pr merge -sb 'x y' ticket-1-sign",
                    "git merge -X theirs ticket-1-sign", "git merge -s ort ticket-1-sign", "git merge --cleanup strip ticket-1-sign",
                    "gh -R o/r pr merge ticket-1-sign", "gh pr -R o/r merge ticket-1-sign",
                    "git pull --depth 1 origin ticket-1-sign"):
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_the_repository_named_before_the_word_merge(self):
        self.on()
        for cmd in ("gh -R o/r pr merge ticket-1-sign", "gh pr -R o/r merge ticket-1-sign", "gh --repo=o/r pr merge ticket-1-sign"):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "no verdict")

    def test_main_with_its_own_copy_named(self):
        self.on()
        for cmd in ("git merge main@{u}", "git merge main@{upstream}", "git merge @{U}"):
            self.assertAllowed(self.bash(cmd))

    def test_no_ticket_can_be_told(self):
        self.on()
        self.assertRefused(self.bash("git merge feature"), "which ticket")

    def test_the_ticket_the_branch_changed(self):
        self.on()
        self.sh("git switch -q feature && git add tickets && git commit -qm t && git switch -q main")
        self.assertRefused(self.bash("git merge feature"), "01-sign")
        self.sh("git switch -q feature")
        os.makedirs(os.path.join(self.p, "tickets"), exist_ok=True)
        self.verdict()
        self.sh("git add tickets && git commit -qm v && git switch -q main")
        self.assertAllowed(self.bash("git merge feature"))

    def test_ten_harmless(self):
        self.on()
        for cmd in ("git merge origin/main", "git merge --abort", "git pull", "git pull origin main", "git log --merges",
                    "git merge-base main feature", "git switch feature && git merge main", "grep -r merge docs",
                    "git commit --allow-empty -m 'merge the sign'", "git merge --continue"):
            self.assertAllowed(self.bash(cmd))
# rulestop: whole
