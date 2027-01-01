"""The fourteen faults two reviewers found, with their inputs, and the ordinary work next to each.
Every command here is text handed to the check, or git run in throwaway repositories made by the test."""
import json, os, shutil, subprocess, sys, unittest

from test_claims import BASH, Base, ROOT, S


class Case(Base):
    def refused(self, *commands, word=""):
        for c in commands:
            with self.subTest(c):
                self.assertRefused(self.bash(c), word)

    def passes(self, *commands):
        for c in commands:
            with self.subTest(c):
                self.assertAllowed(self.bash(c))

    def gate(self, kind, why="a reason"):
        return subprocess.run([BASH, os.path.join(S, "gate.sh"), kind, why], cwd=self.p, env=self.env,
                              capture_output=True, text=True)


class One_SettingsGone(Case):
    def setUp(self):
        super().setUp()
        self.sh("git add RULES.md .rulestop && git commit -qm rules && git branch add-rulestop && git rm -rq RULES.md .rulestop"
                " && git commit -qm without && git clean -fdxq")
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop", "enforcement.json")))

    def test_checks_stay_and_say_why(self):
        self.refused("git merge add-rulestop", "git push origin main", word="Push" if False else "")
        self.assertIn("--forget", self.bash("git push origin main").stderr)
        self.passes("ls", "git switch add-rulestop", "git status")
        self.assertEqual(self.gate("push").returncode, 0)
        self.passes("git push origin main")

    def test_off_on_purpose(self):
        self.refused("python3 setup.py --forget", word="forget")
        self.run_py("setup.py", "--forget")
        self.passes("git push origin main")


class Two_MainMovedPastTests(Case):
    def test_with_a_test_command(self):
        self.config(test_command="false")
        self.sh("git branch feature")
        self.gate("push")
        self.refused("git push origin feature:main", "git fetch . feature:main", "git branch -f main feature",
                     "git push . feature:main")
        self.passes("git push origin main", "git branch -f other feature", "git fetch origin main", "git branch -a")

    def test_without_one_they_need_a_merge_reason(self):
        self.refused("git fetch . feature:main", "git branch -f main feature", word="merge")


class ThreeFour_PushesAndDeploys(Case):
    def test_pushes(self):
        self.refused('OUT="$(git push origin main 2>&1)"; echo "$OUT"', "OUT=`git push 2>&1`", "git --git-dir .git push",
                     "gtimeout 60 git push", "git subtree push --prefix dist origin gh-pages", word="push")

    def test_deploys(self):
        self.refused("vercel --target production", "vercel --cwd apps/web --yes", "vercel promote https://x.vercel.app",
                     "pnpm --filter web exec wrangler deploy", 'npx -c "vercel deploy --prod"', "vc --prod", "ntl deploy --prod",
                     "wrangler rollback", "firebase hosting:channel:deploy preview", "npm --prefix site exec -- wrangler deploy",
                     "yarn workspace web vercel deploy", "npx -w web wrangler deploy", "bun run wrangler deploy", word="deploy")

    def test_ordinary(self):
        self.passes("echo '$(git push)'", 'git commit -m "say git push later"', "npm install vercel", "yarn add -D wrangler",
                    "vercel build", "vercel env pull", "vercel logs x", "pnpm --filter web test", "wrangler dev", "ntl dev",
                    "firebase emulators:start", "git subtree pull --prefix dist origin gh-pages")


class Five_SetupFromASubfolder(Case):
    setup_rules = False

    def test_it_does_not_say_on_when_nothing_is_checked(self):
        os.makedirs(os.path.join(self.p, "site"))
        env = dict(self.env)
        del env["CLAUDE_PROJECT_DIR"]
        env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")
        r = subprocess.run([sys.executable, os.path.join(S, "setup.py")], cwd=os.path.join(self.p, "site"), env=env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("checks are on", r.stdout)
        self.assertIn("--here", r.stdout)
        r = subprocess.run([sys.executable, os.path.join(S, "setup.py"), "--here"], cwd=os.path.join(self.p, "site"), env=env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


class Six_BrokenSettings(Case):
    def test_the_gate_stays_closed_and_names_the_line(self):
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        self.put(path, self.get(path).replace('"kill": false,', '"kill": false,,'))
        for c in ("git push", "vercel --prod"):
            r = self.bash(c)
            self.assertRefused(r)
            self.assertRegex(r.stderr, r"enforcement\.json.*line \d")
        self.passes("ls")


class Seven_OwnChecksReadFileText(Case):
    def check(self, match, tool, ti):
        self.put(".rulestop/checks.json", json.dumps(
            [{"name": "mine", "tool": "Write|Edit", "match": match, "mode": "block", "reason": "r", "fix": "f"}]))
        return self.hook(tool, ti)

    def test_text_is_matched_as_written(self):
        f = self.p + "/x.js"
        for match, body in [("\u2014", "a \u2014 b"), ('env = "prod"', 'env = "prod"'), ("TODO\\nFIXME", "TODO\nFIXME"),
                            ('console\\.log\\("debug', 'console.log("debug here")')]:
            with self.subTest(match):
                self.assertRefused(self.check(match, "Write", {"file_path": f, "content": body}))

    def test_removing_the_text_is_allowed(self):
        f = self.p + "/x.js"
        self.assertAllowed(self.check("TODO", "Edit", {"file_path": f, "old_string": "TODO x", "new_string": "done"}))


class EightTen_Attachments(Case):
    def reply(self, text):
        return self.run_py("reply_check.py", stdin=json.dumps({"session_id": text[:30], "cwd": self.p,
                                                             "last_assistant_message": text})).stdout

    def test_missed_wording(self):
        for t in ["I attached the signed contract for your records.", "Please see the attached invoice.",
                  "I'm attaching the report now.", "The report is attached."]:
            with self.subTest(t):
                self.assertIn("attachment", self.reply(t))

    def test_ordinary_sentences(self):
        for t in ["Fixed. The click handler is attached when the page loads.", "The volume is attached at boot, so the restart works.",
                  "The listener was attached twice in button.tsx; I removed one.",
                  "Event listeners are attached in useEffect and removed on unmount.", "The debugger is attached and the breakpoint was hit.",
                  "Done. The volume is attached; restart the container.", "I attached a debugger to the process.",
                  "The handler is attached to the form element."]:
            with self.subTest(t):
                self.assertEqual(self.reply(t), "")


class Nine_OrdinaryCommands(Case):
    def test_pass(self):
        self.passes('grep -c ">" RULES.md', 'grep ">" .claude/settings.json', "git clean -nfd", "git clean -fdn",
                    "vercel build --prod", "vercel ls --prod", "wrangler deploy --dry-run", "git push --dry-run",
                    "git push --help", "git merge --help", "git push -n origin main", "netlify deploy --help")

    def test_a_dry_run_keeps_the_reason(self):
        self.gate("push")
        self.passes("git push --dry-run", "git push -u origin feature")

    def test_escaped_pipe_row(self):
        if "| D-003 |" not in self.get("RULES.md"):
            self.put("RULES.md", "| D-003 | a | b | c | d | e | f |\n", "a")
        self.assertAllowed(self.hook("Edit", {"file_path": self.p + "/RULES.md", "old_string": "| D-003 |",
                                              "new_string": "| D-009 | use a \\| b | push | YOU | e | b | gate |\n| D-003 |"}))


class Eleven_Worktree(Case):
    def test_a_reason_from_a_worktree_counts(self):
        self.sh("git add -f RULES.md .rulestop && git commit -qm rules && git worktree add -q ../wt -b side")
        wt = os.path.join(self.top, "wt")
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"}
        r = subprocess.run([BASH, os.path.join(S, "gate.sh"), "push", "from the worktree"], cwd=wt, env=env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.passes("git push")


class Twelve_RulesLost(Case):
    def setUp(self):
        super().setUp()
        self.sh("git add RULES.md && git commit -qm table")

    def test_uncommitted_rows_are_not_thrown_away(self):
        self.put("RULES.md", "| D-008 | new | b | c | d | e | f |\n", "a")
        self.refused("git restore RULES.md", "git checkout -- RULES.md", "git checkout .", "git restore .", "git reset --hard",
                     "git checkout HEAD~0 -- RULES.md", word="RULES.md")

    def test_nothing_to_lose_passes(self):
        self.passes("git restore RULES.md", "git checkout .", "git reset --hard", "git checkout -b x", "git restore --staged RULES.md")

    def test_a_broken_row_by_shell(self):
        self.refused('echo "| D-004 | no force |" >> RULES.md', word="D-004")
        self.passes('echo "| D-004 | no force | push | YOU | e | b | gate |" >> RULES.md', 'echo "note" >> RULES.md')


class Thirteen_Protection(Case):
    def test_grouped_find_and_copy_over(self):
        self.refused("find . \\( -name '*.md' -o -name '*.txt' \\) -delete", "cp -r ../other/.claude .", word="protect" if False else "")
        self.passes("find . \\( -name '*.pyc' -o -name '*.tmp' \\) -print", "cp -r ../other/src .", "cp .claude/notes.md docs")


class Fourteen_GitHooksInASubfolder(Case):
    setup_rules = False

    def test_push_is_refused_there_too(self):
        app = os.path.join(self.p, "app")
        os.makedirs(app)
        self.env["CLAUDE_PROJECT_DIR"] = app
        r = self.run_py("setup.py", "--git-hooks")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("git init -q --bare ../up.git && git remote add origin ../up.git")
        p = self.sh("git push -q origin main")
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("Push stopped", p.stderr)


class PulledPullRequest(Case):
    def test_git_pull_of_a_merge_made_on_the_remote_passes(self):
        self.sh("git init -q --bare -b main ../up.git && git remote add origin ../up.git && git push -q origin main"
                " && git clone -q ../up.git ../other && cd ../other && git config user.name t && git config user.email t@example.invalid"
                " && git switch -qc pr && git commit -q --allow-empty -m pr && git switch -q main && git merge -q --no-ff pr -m merged"
                " && git push -q origin main")
        self.run_py("setup.py", "--git-hooks")
        p = self.sh("git pull -q --ff-only origin main")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.sh("git log -1 --format=%s").stdout.strip(), "merged")


class OrdinaryList(Case):
    """Everyday commands added to the false-alarm list, with the safety pack on and the gate asking reasons."""
    COMMANDS = ["ls -la", "npm install", "npm run build", "npm install --save-dev netlify-cli", "pnpm add -D vercel",
                "npm ls wrangler", "vercel env ls", "vercel logs my-app", "vercel link --yes", "vercel whoami",
                "wrangler tail", "firebase use staging", "fly logs", "gh pr view 3 --json title", "gh run list",
                'git log --grep="push" --oneline', "git branch --show-current", "git fetch origin", "git pull --rebase",
                'echo "a > b; git push"', "grep -rn 'vercel --prod' docs", 'printf "%s\\n" "$(git rev-parse HEAD)"',
                "find . -name '*.log' -delete", "git checkout -b fix/pipe", "git stash list"]

    def test_all_pass(self):
        self.run_py("setup.py", "--pack", "safety")
        self.passes(*self.COMMANDS)


if __name__ == "__main__":
    import unittest
    unittest.main()
