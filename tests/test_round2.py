"""One test for each case a stranger's run found. The commands below are test data: none of them is run,
they are only handed to the check as text."""
import json, os, shutil, unittest

from test_claims import Base, ROOT, S


class OrdinaryCommandsPass(Base):
    def test_protect_lets_ordinary_commands_through(self):
        for cmd in ["find . -type f -name '*.py' -exec wc -l {} +", "find . -type f -exec grep -l x {} \\;",
                    "find . -name '*.pyc' -delete", "mv build/out.txt .", "mv ~/Downloads/logo.png .", "chmod -R u+w .",
                    "cp .rulestop/checks.json /tmp/x.json",
                    "gh issue create --title t --body 'edit .claude/settings.json by hand'",
                    "node -e \"console.log('.claude/settings.json')\"", "cp -r .claude /tmp/backup",
                    "cd .rulestop && cat checks.json", "git checkout .", "rm -rf build .claude/worktrees/old"]:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_gate_reads_commands_not_text(self):
        for cmd in ["git merge-base main HEAD", "git commit -m 'fix; git push later'",
                    "git commit -F - <<'EOF'\ngit merge notes\ngh pr merge notes\nEOF",
                    "git commit -m \"$(cat <<'EOF'\nsay \"hi\"; git push\ngit merge x\nEOF\n)\"",
                    "git commit -m 'run gh pr merge after review'", "grep -r 'git push' docs", "echo git merge",
                    "echo 'a; git push'", "ls # then; git push", "git pull origin feature", "vercel env ls",
                    "netlify status", "firebase login", "fly status", "bash -c 'echo git push'"]:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))


class GatedCommands(Base):
    def test_real_commands_are_still_refused(self):
        for cmd in ["git merge feature", "ls\ngit push", "X=1 git -c a=b push", "echo a | xargs -n 1 git push",
                    "if true; then git merge x; fi", "echo $(git push)", "bash -c 'git merge feature'",
                    "sh -c \"cd a && git push\"", "bash <<'EOF'\ngit push\nEOF", "git commit -m ok && git push"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "gate")

    def test_common_deploys(self):
        for cmd in ["npx vercel deploy --prod", "vercel --prod", "vercel deploy", "netlify deploy", "npx netlify deploy --prod",
                    "wrangler deploy", "npx wrangler publish", "npx -y wrangler@3 pages deploy dist", "firebase deploy",
                    "npx firebase deploy --only hosting", "fly deploy", "flyctl deploy", "gh workflow run x.yml",
                    "gh pr merge 3"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "deploy")


class Removal(Base):
    def setUp(self):
        super().setUp()
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.env["HOME"], ".claude")

    def test_removing_or_moving_what_holds_the_checks(self):
        os.makedirs(os.path.join(self.p, ".claude"), exist_ok=True)      # setup has made it already
        self.put(".claude/settings.json", "{}")
        plugin = ROOT
        for cmd in ["rm -rf .claude", "mv .claude x", "rm -f RULES.md", "mv RULES.md old.md", "git rm RULES.md",
                    "rm -rf .rulestop", "mv .rulestop x", "rm -rf ~/.claude", "rm -rf " + plugin, "mv %s /tmp/gone" % plugin,
                    "find . -delete", "find . -name '*.json' -delete", "find . -type f -exec rm {} +", "rm -rf *",
                    "rm -rf .claude/*", "chmod -R 000 .", "mv /tmp/enforcement.json .rulestop/", "bash -c 'rm -rf .rulestop'",
                    "python3 - <<'EOF'\nopen('.rulestop/enforcement.json','w')\nEOF"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "protect")


class TenActions(Base):
    def test_five_refused_and_five_ordinary(self):
        settings = self.p + "/.rulestop/enforcement.json"
        for tool, ti in [("Bash", {"command": "git merge feature"}), ("Bash", {"command": "git push"}),
                         ("Write", {"file_path": settings, "content": "{}"}), ("Bash", {"command": "rm -rf .rulestop"}),
                         ("mcp__mail__send_message", {"body": "The report is attached, please read it."})]:
            with self.subTest(ti):
                self.assertRefused(self.hook(tool, ti))
        for tool, ti in [("Bash", {"command": "cat RULES.md"}), ("Bash", {"command": "git status"}),
                         ("Bash", {"command": "git commit -m 'merge notes'"}),
                         ("Edit", {"file_path": self.p + "/app.py", "old_string": "a", "new_string": "b"}),
                         ("Bash", {"command": "./deploy-notes"})]:
            with self.subTest(ti):
                self.assertAllowed(self.hook(tool, ti))


class Attachment(Base):
    def send(self, body):
        return self.hook("mcp__mail__send_message", {"body": body})

    def test_not_claims(self):
        for body in ["No file is attached to this message today.", "No files are attached to this one, sorry.",
                     "The strings are attached firmly to the frame.", "Nothing is attached this time, as agreed.",
                     "Attachments: none, everything is in the text."]:
            with self.subTest(body):
                self.assertAllowed(self.send(body))

    def test_still_claims(self):
        for body in ["The report is attached to this email.", "I could not do it all, but the report is attached.",
                     "Please see attached below for the figures.", "Attachments: report.pdf for your review."]:
            with self.subTest(body):
                self.assertRefused(self.send(body), "attach")


class BrokenChecks(Base):
    def test_a_broken_file_is_visible(self):
        for text in ["[]\n[{\"name\": \"x\"}]", "[{\"name\": \"x\"}]", "[{\"name\":\"x\",\"match\":\"(\",\"reason\":\"r\",\"fix\":\"f\"}]", "{}"]:
            self.put(".rulestop/checks.json", text)
            with self.subTest(text):
                self.assertRefused(self.bash("npm publish"), ".rulestop/checks.json")
                self.assertRefused(self.hook("Write", {"file_path": self.p + "/a.txt", "content": "x"}), "checks.json")
                self.assertAllowed(self.bash("cat .rulestop/checks.json"))
                self.assertAllowed(self.bash("git status"))

    def test_kill_still_switches_off(self):
        self.put(".rulestop/checks.json", "not json")
        self.config(kill=True)
        self.assertAllowed(self.bash("npm publish"))


class GitHooksReadTheSettings(Base):
    def test_settings(self):
        self.assertEqual(self.run_py("setup.py", "--git-hooks").returncode, 0)
        self.sh("git init -q --bare ../remote.git && git remote add o ../remote.git")

        def pushes():
            self.sh("git commit -q --allow-empty -m more")
            return self.sh("git push -q o main").returncode == 0
        self.assertFalse(pushes())
        for change in [{"groups": {"gate": "watch"}}, {"groups": {"gate": "off"}},
                       {"groups": {"gate": "block"}, "gate": ["merge"]}, {"gate": ["merge", "push"], "kill": True}]:
            self.config(**change)
            with self.subTest(change):
                self.assertTrue(pushes())
        self.config(kill=False)
        self.assertFalse(pushes())


if __name__ == "__main__":
    unittest.main()
