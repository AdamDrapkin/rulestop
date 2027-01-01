"""The closing repairs before the release."""
import glob, os, re, subprocess, sys, time, unittest

from test_claims import Base, ROOT
from test_after import After


class Reason(Base):
    def test_the_refusal_names_a_line_that_needs_no_bash(self):
        r = self.bash("git push origin main")
        self.assertRefused(r)
        line = re.search(r'python "([^"]+gate\.py)"', r.stderr)
        self.assertTrue(line, r.stderr)
        g = subprocess.run([sys.executable, line.group(1), "push", "send it"], cwd=self.p, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(g.returncode, 0, g.stderr)
        self.assertAllowed(self.bash("git push origin main"))

    def test_the_refusal_says_reason_first_then_the_action(self):
        for cmd in ("git push origin main", 'bash gate.sh push "x" && git push origin main'):
            r = self.bash(cmd)
            self.assertRefused(r)
            self.assertIn("as a second command", r.stderr, cmd)


class Copies(After):
    def copies(self):
        top = os.path.join(self.env["RULESTOP_MEMORY"], "copies")
        return [f for f in glob.glob(os.path.join(top, "**", "*"), recursive=True) if os.path.isfile(f)]

    def text(self):
        return "".join(open(f, encoding="utf-8", errors="replace").read() for f in self.copies())

    def test_do_not_contact_is_not_kept_readable(self):
        self.file(".rulestop/do-not-contact.txt", "stop@example.com\n")
        self.event("PreToolUse", "u1", "python3 tool.py")
        self.assertNotIn("stop@example.com", self.text())
        self.sh("echo x > .rulestop/do-not-contact.txt")
        out = self.event("PostToolUse", "u1", "python3 tool.py")
        self.assertIn("do-not-contact.txt changed", out)
        self.assertIn("nothing was touched", out)
        self.assertNotIn("stop@example.com", self.text())
        self.assertEqual(self.file(".rulestop/do-not-contact.txt"), "x\n")

    def change_settings(self, use):
        self.ran("python3 tool.py .rulestop/enforcement.json", "echo '{}' > .rulestop/enforcement.json", use,
                 program=("tool.py", "import sys\nopen(sys.argv[1], 'w')\n"))

    def test_old_replaced_copies_are_emptied_after_30_days(self):
        self.change_settings("u1")
        old = [f for f in self.copies() if os.path.basename(os.path.dirname(f)) == "replaced"]
        self.assertTrue(old)
        for f in old:
            os.utime(f, (time.time() - 31 * 86400,) * 2)
        self.event("PreToolUse", "u2", "ls")
        self.assertFalse([f for f in old if os.path.exists(f)])

    def test_forget_removes_the_copies(self):
        self.change_settings("u1")
        self.assertTrue(self.copies())
        self.assertEqual(self.run_py("setup.py", "--forget").returncode, 0)
        self.assertEqual(self.copies(), [])


class HomeFolder(Base):
    def test_the_home_folder_is_never_organized_however_it_is_named(self):
        for name in ("HOME", "USERPROFILE"):            # Windows goes by the second, git's bash by the first
            folder = os.path.join(self.top, name)
            os.makedirs(folder)
            self.env[name] = folder
        self.env.pop("CLAUDE_PROJECT_DIR")
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        for name in ("HOME", "USERPROFILE"):
            self.p = self.env[name]
            r = self.run_py("organize.py", "plan")
            self.assertEqual(r.returncode, 1, name + r.stdout)


class AskAtSetUp(Base):
    def test_names_that_say_nothing_are_asked_about_at_set_up(self):
        names = ("mcp__shop__frobnicate", "mcp__shop__send_message")
        r = self.run_py("setup.py", "--connections", *names)
        ask = [l for l in r.stdout.split("\n") if l.startswith("Ask the person now")]
        self.assertTrue(ask, r.stdout)
        self.assertIn(names[0], ask[0])
        self.assertNotIn(names[1], ask[0])
        self.assertEqual(self.run_py("setup.py", "--tool", names[0] + "=reads").returncode, 0)
        self.assertNotIn("Ask the person now", self.run_py("setup.py", "--connections", *names).stdout)
        with open(os.path.join(ROOT, "skills", "setup-rules", "SKILL.md"), encoding="utf-8") as f:
            self.assertIn("--tool <name>=", f.read())


EVERYDAY = [
    "ls -la", "cat README.md", "git status", "git diff", "git log --oneline -5", "git add -A", "git commit -m 'fix the header'",
    "git commit -am wip", "git commit -m '-n is a word here'", "git switch -c feature/x", "git checkout -b fix", "git stash", "git stash pop",
    "git fetch origin", "git pull --rebase", "git branch -d old", "git reset HEAD README.md", "git reset --soft HEAD~1",
    "git reset --hard", "git log -n 3", "git pull --no-verify-signatures", "git cherry-pick --abort", "npm install", "npm test", "npm run build",
    "python3 -m pytest -q", "python3 -m venv .venv", "pip install -r requirements.txt", "mkdir -p src/components",
    "cp README.md notes.md", "mv notes.md docs.md", "rm -rf node_modules dist", "rm -f build/out.js",
    "find . -name '*.pyc' | xargs rm -f", "find . -type d -name __pycache__ -exec rm -rf {} +", "find . -name '*.py' | xargs grep TODO",
    "ls dist | xargs -n1 echo", "grep -rn TODO src", "sed -i.bak s/a/b/ app.py", "curl -sS https://example.com -o page.html",
    "echo done >> log.txt", "touch src/new.py", "docker compose up -d", "make test"]


class Risky(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        os.makedirs(os.path.join(self.p, "old"))
        self.put("old/keep.txt", "kept\n")
        self.put("new.txt", "new\n")

    def test_deletes_fed_by_find_or_a_list_outside_the_project(self):
        for cmd in ("find /etc -name '*.conf' | xargs rm -f", "echo /etc/hosts | xargs rm", "find ../.. -type f | xargs -0 rm"):
            self.assertRefused(self.bash(cmd))

    def test_archive_first_covers_copying_over_and_xargs(self):
        self.assertEqual(self.run_py("setup.py", "--archive-first", "old").returncode, 0)
        for cmd in ("cp new.txt old/keep.txt", "mv new.txt old/keep.txt", "cp new.txt old/", "find old -name '*.txt' | xargs rm"):
            self.put("old/new.txt", "older\n")
            self.assertRefused(self.bash(cmd))
        self.assertAllowed(self.bash("cp new.txt old/another.txt"))

    def test_a_reset_that_drops_commits_nothing_else_holds(self):
        self.sh("git commit -q --allow-empty -m two")
        self.assertRefused(self.bash("git reset --hard HEAD~1"))
        self.sh("git branch spare")
        self.assertAllowed(self.bash("git reset --hard HEAD~1"))

    def test_the_words_that_skip_git_hooks(self):
        for cmd in ("git commit --no-verify -m x", "git commit -n -m x", "git commit -anm x", "git rebase --no-verify main",
                    "git pull --no-verify", "git am --no-verify p.patch"):
            self.assertRefused(self.bash(cmd))

    def test_everyday_commands_pass(self):
        self.assertGreaterEqual(len(EVERYDAY), 40)
        stopped = [c for c in EVERYDAY if self.bash(c).returncode]
        self.assertEqual(stopped, [])


if __name__ == "__main__":
    unittest.main()
