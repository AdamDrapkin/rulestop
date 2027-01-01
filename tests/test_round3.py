"""Round 3: the merge waits for the tests, plain refusals, and the cases two strangers' runs found.
The commands below are test data: they are handed to the check as text. The git repositories used
for the merge tests are throwaway folders made by each test."""
import json, os, subprocess, unittest

from test_claims import BASH, Base, ROOT, S


class Merging(Base):
    """A project with a main branch, a feature branch ahead of it, and a test command that passes
    only when the file "ok" holds the word pass."""
    TEST = "grep -q pass ok"

    def setUp(self):
        super().setUp()
        self.sh("echo pass > ok && git add ok && git commit -qm base && git switch -qc feature"
                " && echo one > a && git add a && git commit -qm one && git switch -q main")
        self.config(test_command=self.TEST)

    def gate(self, why="merge the feature", branch=None):
        if branch:
            self.sh("git switch -q " + branch)
        r = subprocess.run([BASH, os.path.join(S, "gate.sh"), "merge", why], cwd=self.p, env=self.env,
                           capture_output=True, text=True)
        return r

    def merge(self, cmd="git merge feature"):
        self.sh("git switch -q main")
        return self.bash(cmd)

    def commit_on_feature(self, text):
        self.sh("git switch -q feature && %s && git add -A -- ok a && git commit -qm more" % text)


class TestsBeforeAMerge(Merging):
    def test_passing_tests_let_one_merge_through(self):
        self.assertRefused(self.merge(), "Merge stopped")
        g = self.gate(branch="feature")
        self.assertEqual(g.returncode, 0, g.stdout + g.stderr)
        self.assertIn("Tests passed", g.stdout)
        self.assertAllowed(self.merge())
        self.assertRefused(self.merge(), "Merge stopped")
        self.assertIn("passed", self.log())
        self.assertIn(self.TEST, self.log())

    def test_failing_tests_log_no_reason(self):
        self.commit_on_feature("echo broken > ok")
        g = self.gate(branch="feature")
        self.assertEqual(g.returncode, 1)
        self.assertIn("Merge stopped: the tests failed", g.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "gate-log.tsv")))
        self.assertRefused(self.merge(), "Merge stopped")
        self.assertIn("failed", self.log())

    def test_failure_shows_the_last_lines(self):
        self.config(test_command="echo first-words; seq 1 50; echo last-words; exit 3")
        g = self.gate(branch="feature")
        self.assertIn("last-words", g.stdout)
        self.assertNotIn("first-words", g.stdout.split("of the output:")[1])

    def test_missing_command_and_time_limit_count_as_failure(self):
        for change in ({"test_command": "no-such-program-here"}, {"test_command": "sleep 20", "test_seconds": 1}):
            self.config(**change)
            g = self.gate(branch="feature")
            self.assertEqual(g.returncode, 1, g.stdout)
            self.assertRefused(self.merge(), "Merge stopped")

    def test_a_change_after_the_tests_makes_the_pass_worthless(self):
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.commit_on_feature("echo broken > ok")
        self.assertRefused(self.merge(), "Merge stopped")

    def test_uncommitted_changes_are_not_tested(self):
        self.sh("git switch -q feature && echo extra > loose")
        g = self.gate()
        self.assertEqual(g.returncode, 1)
        self.assertIn("new and not in git", g.stdout)

    def test_tests_that_change_files_do_not_count(self):
        self.config(test_command="echo changed > a")
        self.assertEqual(self.gate(branch="feature").returncode, 1)

    def test_on_main_it_says_where_to_run(self):
        g = self.gate()
        self.assertEqual(g.returncode, 1)
        self.assertIn("switch to the branch", g.stdout)

    def test_main_with_new_commits_must_be_brought_in_first(self):
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.sh("git switch -q main && echo two > b && git add b && git commit -qm two")
        self.assertRefused(self.merge(), "Merge stopped")

    def test_ways_around_are_refused(self):
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        for cmd in ["git merge -X theirs feature", "git merge -s ours feature", "git merge feature other",
                    "git merge --continue", "git commit --allow-empty -m x && git merge feature",
                    "git switch main ; git merge feature",
                    "git update-ref refs/heads/main feature"]:
            with self.subTest(cmd):
                self.assertRefused(self.merge(cmd), "Merge stopped")
        self.assertAllowed(self.merge("git merge --no-ff -m 'bring in the feature' feature"))

    def test_bringing_main_into_a_branch_needs_no_test_run(self):
        self.sh("git switch -q main && echo two > b && git add b && git commit -qm two")
        self.config(test_command="false")
        g = self.gate(branch="feature")
        self.assertEqual(g.returncode, 0, g.stdout)
        self.assertIn("no tests were run", g.stdout)
        self.assertAllowed(self.bash("git merge main"))
        self.assertEqual(self.gate().returncode, 0)
        self.assertRefused(self.merge(), "Merge stopped")

    def test_what_comes_after_the_merge_is_fine(self):
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.assertAllowed(self.merge("git merge feature 2>&1 | tail -5 && git log --oneline -3"))

    def test_a_second_merge_in_the_same_command_is_not_covered(self):
        self.sh("git switch -qc other main && echo three > c && git add c && git commit -qm three")
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.assertEqual(self.gate().returncode, 0)
        self.assertRefused(self.merge("git merge feature && git merge other"), "Merge stopped")

    def test_a_local_pull_counts_as_a_merge(self):
        self.assertRefused(self.merge("git pull . feature"), "Merge stopped")
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.assertAllowed(self.merge("git pull . feature"))

    def test_merge_abort_and_remote_pull_pass(self):
        for cmd in ["git merge --abort", "git pull origin feature"]:
            self.assertAllowed(self.merge(cmd))

    def test_claude_cannot_change_the_test_command(self):
        self.assertRefused(self.hook("Write", {"file_path": self.p + "/.rulestop/enforcement.json", "content": "{}"}))
        self.assertRefused(self.bash("sed -i '' s/grep/true/ .rulestop/enforcement.json"))

    def test_git_hook_wants_the_tested_code(self):
        self.assertEqual(self.run_py("setup.py", "--git-hooks").returncode, 0)
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.commit_on_feature("echo two > a")
        self.sh("git switch -q main")
        self.assertNotEqual(self.sh("git merge -q --no-ff -m m feature").returncode, 0)
        self.sh("git reset -q --merge")
        self.assertEqual(self.gate(branch="feature").returncode, 0)
        self.sh("git switch -q main")
        r = self.sh("git merge -q --no-ff -m m feature")
        self.assertEqual(r.returncode, 0, r.stderr)


class SetupAsksForTheTestCommand(Base):
    setup_rules = False

    def test_none_is_said_plainly(self):
        r = self.run_py("setup.py")
        self.assertIn("No test command is set", r.stdout)

    def test_flag_sets_it_once(self):
        self.run_py("setup.py", "--test-command", "npm test")
        r = self.run_py("setup.py", "--test-command", "true")
        self.assertIn("npm test", self.get(".rulestop/enforcement.json"))
        self.assertIn("not changed", r.stdout)


class PlainWords(Base):
    def test_first_words(self):
        for tool, ti, start in [("Bash", {"command": "git merge x"}, "Merge stopped:"),
                                ("Bash", {"command": "git push"}, "Push stopped:"),
                                ("Bash", {"command": "vercel --prod"}, "Deploy stopped:"),
                                ("Bash", {"command": "rm -rf .rulestop"}, "Change stopped:"),
                                ("mcp__m__send_message", {"body": "The report is attached, please read."}, "Message stopped:")]:
            r = self.hook(tool, ti)
            self.assertEqual(r.returncode, 2)
            self.assertTrue(r.stderr.startswith(start), r.stderr)
            for jargon in ("gate line", "[gate]", "[protect]", "REFUSED"):
                self.assertNotIn(jargon, r.stderr)


class RulesTable(Base):
    def test_a_row_that_says_merging_is_shown(self):
        self.put("RULES.md", "| D-004 | Run the tests before merging. | code | YOU | x | x | none |\n", "a")
        g = subprocess.run([BASH, os.path.join(S, "gate.sh"), "merge", "because"], cwd=self.p, env=self.env,
                           capture_output=True, text=True)
        self.assertIn("before merging", g.stdout)

    def test_emptying_or_gutting_is_refused(self):
        self.put("RULES.md", "| D-001 | No merge without a written reason. | merge | YOU | said so | keeps a record of why | gate |\n", "a")
        text = self.get("RULES.md")
        for cmd in ["echo '' > RULES.md", "> RULES.md", "cp /dev/null RULES.md", "truncate -s 0 RULES.md",
                    "cat notes | tee RULES.md", "sed -i '' '/D-0/d' RULES.md", "mv empty RULES.md"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))
        path = self.p + "/RULES.md"
        self.assertRefused(self.hook("Write", {"file_path": path, "content": ""}), "D-001")
        first = [l for l in text.split("\n") if l.startswith("| D-001")][0]
        self.assertRefused(self.hook("Edit", {"file_path": path, "old_string": first + "\n", "new_string": ""}), "D-001")
        self.assertRefused(self.hook("mcp__fs__write_file", {"path": path}))
        self.assertAllowed(self.bash("echo '| D-004 | New. | code | YOU | x | x | x |' >> RULES.md"))
        self.assertAllowed(self.hook("Edit", {"file_path": path, "old_string": "keeps a record of why", "new_string": "so we know why"}))


class MoreForms(Base):
    def test_wrapped_and_runner_forms(self):
        for cmd, word in [("timeout 60 git push", "Push"), ("timeout -k 5 1m git push", "Push"), ("nice -n 5 git merge x", "Merge"),
                          ("sudo -u me git push", "Push"), ("vercel", "Deploy"), ("vercel --yes", "Deploy"), ("vercel .", "Deploy"),
                          ("npx --yes netlify-cli deploy --prod", "Deploy"), ("pnpm vercel --prod", "Deploy"),
                          ("pnpm dlx wrangler deploy", "Deploy"), ("pnpm exec firebase deploy", "Deploy"),
                          ("yarn vercel", "Deploy"), ("yarn netlify deploy", "Deploy"), ("yarn dlx netlify-cli deploy", "Deploy"),
                          ("bunx vercel deploy", "Deploy"), ("bun x wrangler publish", "Deploy"),
                          ("npx firebase-tools deploy", "Deploy")]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), word + " stopped")

    def test_ordinary_neighbors_pass(self):
        for cmd in ["vercel --version", "vercel env ls", "vercel logs", "vercel dev", "yarn deploy", "pnpm deploy out",
                    "yarn add vercel", "pnpm install", "timeout 60 npm test", "npx netlify-cli status", "command -v vercel", "which vercel", "npm run deploy:preview"]:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))


class OneReasonOneAction(Base):
    def test_chained_merges_need_two(self):
        def gate():
            subprocess.run([BASH, os.path.join(S, "gate.sh"), "merge", "because"], cwd=self.p, env=self.env,
                           capture_output=True)
        gate()
        self.assertRefused(self.bash("git merge a && git merge b"), "Merge stopped")
        gate()
        self.assertAllowed(self.bash("git merge a && git merge b"))


class OwnChecksAndSwitches(Base):
    CHECK = {"name": "no-publish", "tool": "Bash", "match": "npm publish", "reason": "Not here.", "fix": "Ask.", "mode": "block"}

    def test_group_switches_reach_own_checks(self):
        self.put(".rulestop/checks.json", json.dumps([self.CHECK]))
        self.assertRefused(self.bash("npm publish"), "no-publish")
        for groups in ({"own-checks": "watch"}, {"own-checks": "off"}, {"no-publish": "watch"}, {"no-publish": "off"}):
            self.config(groups=groups)
            with self.subTest(groups):
                self.assertAllowed(self.bash("npm publish"))
        self.config(groups={})
        self.assertRefused(self.bash("npm publish"), "no-publish")


class GitHooks(Base):
    def test_refusals_are_logged(self):
        self.run_py("setup.py", "--git-hooks")
        self.sh("git init -q --bare ../remote.git && git remote add o ../remote.git")
        r = self.sh("git push -q o main")
        self.assertIn("Push stopped:", r.stderr)
        self.assertIn("git hook", self.log())

    def test_removal_never_deletes_a_hook_that_was_there(self):
        self.put(".git/hooks/pre-push", "#!/bin/sh\nexit 0\n")
        self.run_py("setup.py", "--git-hooks")
        hooks = os.path.join(self.p, ".git", "hooks")
        self.assertTrue(os.path.exists(os.path.join(hooks, "reference-transaction")))
        r = self.run_py("setup.py", "--remove-git-hooks")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(os.path.join(hooks, "reference-transaction")))
        self.assertEqual(self.get(".git/hooks/pre-push"), "#!/bin/sh\nexit 0\n")

    def test_claude_may_not_remove_them(self):
        self.assertRefused(self.bash('python3 "%s/setup.py" --remove-git-hooks' % S), "Change stopped")


if __name__ == "__main__":
    unittest.main()
