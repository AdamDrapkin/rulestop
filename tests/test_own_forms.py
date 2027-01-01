"""An own check reads past what stands before a command word, and past a branch that a push or a commit leaves out."""
import json, os, subprocess, unittest

from test_claims import Base

PUBLISH = r"(^|[;&|\n]\s*)(sudo\s+)?npm\s+publish(?=\s|$)"


def entry(name, match, **more):
    return dict({"name": name, "tool": "Bash", "match": match, "reason": "Not this.", "fix": "Ask.", "mode": "block"}, **more)


class OwnForms(Base):
    def setUp(self):
        super().setUp()
        self.put(".rulestop/checks.json", json.dumps([
            entry("no-publish", PUBLISH), entry("no-hard", r"git\s+reset\s+--hard"),
            entry("no-push-main", r"git\s+push\b[^;&|\n]*\bmain\b"), entry("no-commit-main", r"git\s+commit(?=\s|$)", branch="main")]))
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@b.c"] + list(args), cwd=self.p, check=True,
                       capture_output=True)

    def committed(self):
        self.git("commit", "-q", "--allow-empty", "-m", "one")

    def hit(self, command):
        r = self.bash(command)
        return any(n in r.stdout + r.stderr for n in ("your check no-", "person's own check no-"))

    def wrong(self, commands, want):
        return [c for c in commands if self.hit(c) is not want]

    def test_an_option_before_the_word_that_counts(self):
        self.assertEqual(self.wrong([
            "npm --access public publish", "npm --access=public publish", "npm --silent publish", "npm --prefix pkg publish",
            "npm --registry https://r.example -w a publish", "git -C . reset --hard HEAD", "git --no-pager reset --hard",
            "git -c core.abbrev=8 reset --hard", "git reset --har", "cd . && git -C . reset --hard",
            "git -C . push origin main"], True), [])

    def test_a_push_on_main_that_does_not_name_it(self):
        self.committed()
        self.assertEqual(self.wrong([
            "git push", "git push origin", "git push -u origin", "git push origin HEAD", "git push -f", "git push -q origin @",
            "git -C . push", "git status && git push", "git checkout main && git push"], True), [])

    def test_a_commit_while_on_main(self):
        self.committed()
        self.git("switch", "-qc", "work")
        self.assertEqual(self.wrong(["git switch main && git commit -m x", "git checkout main; git commit -am x"], True), [])
        self.git("switch", "-q", "main")
        self.assertEqual(self.wrong(["git commit -m x", "git commit -am wip", "git add -A && git commit -m wip",
                                     "git -C . commit -m x", "bash -c 'git commit -m x'", "git pack-refs --all && git commit -m x"],
                                    True), [])
        self.git("pack-refs", "--all")
        self.assertEqual(self.wrong(["git commit -m x"], True), [])

    def test_ordinary_commands_on_main_pass(self):
        self.committed()
        self.git("branch", "old-idea")
        self.assertEqual(self.wrong([
            "npm view publish", "npm --silent view publish", "npm --prefix publish test", "npm info publish version",
            "npm test", "npm run build", "npm install --save-dev publish", "npm --access public pack",
            'git log --grep "reset --hard"', 'git log --oneline --grep="reset --hard"', "git -C . reset --soft HEAD",
            "git -C . status", "git --no-pager log -5", "git push origin old-idea", "git push -u origin old-idea",
            "git push origin --tags", "git push --tags", "git push origin --delete old-idea", "git status",
            "git diff --stat", "git switch -c work && git commit -m x", "git checkout -b work2 && git commit -am x",
            "git switch old-idea && git commit -m x", "git checkout old-idea && git push", "git switch -c w && git push",
            "git log --grep commit", "git commit-graph write", "echo done", "ls -la", "cat package.json"], False), [])

    def test_ordinary_commands_on_another_branch_pass(self):
        self.committed()
        self.git("switch", "-qc", "work")
        self.assertEqual(self.wrong([
            "git commit -m x", "git commit -am 'fix main menu'", "git push", "git push origin", "git push -u origin HEAD",
            "git push origin work", "git checkout -- main.py && git commit -m x", "git checkout main.py && git push"],
            False), [])

    def test_a_repository_without_any_commit(self):
        self.git("update-ref", "-d", "HEAD")
        self.assertEqual(self.wrong(["git commit -m first", "git add -A && git commit -m first", "git push"], True), [])
        self.assertEqual(self.wrong(["git status", "git log"], False), [])

    def test_a_repository_the_same_line_makes(self):
        self.assertEqual(self.wrong([
            "git init new && git -C new commit -m x", "mkdir n && cd n && git init && git commit -m x",
            "git init -b main other && cd other && git commit -m x"], True), [])
        self.assertEqual(self.wrong(["git init -b work w && git -C w commit -m x"], False), [])

    def test_a_move_that_may_not_happen(self):
        self.committed()
        self.git("branch", "feature")
        self.assertEqual(self.wrong([
            "git switch nope; git commit -m x", "git switch nope || git commit -m x", "git switch nope\ngit commit -m x",
            "git switch nope && git commit -m x", "git checkout -p feature && git commit -m x",
            "git switch feature; git commit -m x", "git switch feature || git commit -m x",
            "bash -c 'git switch nope; git commit -m x'", "! git switch feature && git commit -m x"], True), [])
        self.assertEqual(self.wrong([
            "git switch feature && git commit -m x", "git checkout feature && git add -A && git commit -m 'a; b'",
            "git switch -c work && git commit -m x 2>&1", "git switch --detach && git commit -m x"], False), [])

    def test_a_move_back_to_a_branch_the_line_does_not_name(self):
        self.committed()
        self.git("switch", "-qc", "work")
        self.assertEqual(self.wrong(["git switch - && git commit -m x", "git checkout - && git commit -m x"], True), [])

    def test_honest_moves_and_a_dry_run(self):
        self.committed()
        self.git("tag", "v1")
        self.git("update-ref", "refs/remotes/origin/feature", "HEAD")
        self.assertEqual(self.wrong([
            "git checkout -qb fix && git commit -m x", "git checkout -t origin/feature && git commit -m x",
            "git checkout v1 && git commit -m x", "git checkout HEAD~1 && git commit -m x", "git push -n",
            "git push --dry-run origin"], False), [])


if __name__ == "__main__":
    unittest.main()
