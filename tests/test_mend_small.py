"""A git that hangs while a switch of branch is judged, settings orders over a broken settings file, a git hook
that cannot run, and a watch of a folder that is not set up. git is a stand-in that only sleeps."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S

ORDINARY = ["ls -l", "cat a.md", "head -5 a.md", "wc -l a.md", "grep -r one .", "echo x >> log.txt", "echo x > fresh.md",
            "mkdir -p out", "python3 -m unittest -q", "npm test", "npm install", "git status", "git log --oneline",
            "git diff", "git add -A", "git commit -qm more", "git fetch origin", "git branch -a", "git stash list",
            "git switch -c topic", "git checkout -b topic2", "git switch --help", "git show HEAD:c.py"]


@unittest.skipIf(os.name == "nt", "the stand-in git is a shell script")
class Hangs(Base):
    def setUp(self):
        super().setUp()
        self.sh("mkdir -p kept drafts && echo one > kept/a.md && git add -A && git commit -qm files && git branch other")
        self.check("delete")

    def check(self, never):
        self.put(".rulestop/checks.json", json.dumps(
            [{"name": n, "files": "kept/", "never": never, "reason": "r", "fix": "f", "mode": "block"}
             for n in ("k", "k2", "k3", "k4")]))           # several entries wait for one hang, not one each

    def hang(self):
        folder = os.path.join(self.top, "stand-in")
        os.mkdir(folder)
        with open(os.path.join(folder, "git"), "w") as f:
            f.write("#!/bin/sh\nexec sleep 30\n")
        os.chmod(os.path.join(folder, "git"), 0o755)
        self.env["PATH"] = folder + os.pathsep + self.env["PATH"]

    def broken(self):
        return [line for line in str(self.log()).split("\n") if "TimeoutExpired" in line]

    def test_a_switch_is_refused_by_the_check_and_is_not_a_broken_one(self):
        self.hang()
        r = self.bash("git switch other")
        self.assertRefused(r, "own check k")
        self.assertIn("did not answer", r.stdout)
        self.assertEqual(self.broken(), [])

    def test_a_checkout_does_not_go_through(self):
        # other parts of the hook ask git about a checkout too, so here the hook's own time may be what runs out
        self.hang()
        self.assertEqual(self.bash("git checkout other").returncode, 2)

    def test_with_nothing_kept_there_is_nothing_to_refuse_for(self):
        os.remove(os.path.join(self.p, "kept", "a.md"))
        self.hang()
        self.assertAllowed(self.bash("git switch other"))
        self.assertEqual(self.broken(), [])

    def test_kept_lines(self):
        self.put(".rulestop/checks.json", json.dumps(
            [{"name": "k", "files": "kept/", "keep": "signed", "reason": "r", "fix": "f", "mode": "block"}]))
        self.hang()
        self.assertAllowed(self.bash("git switch other"))            # no line of the kind is there to lose
        self.put("kept/a.md", "signed by ann\n")
        self.assertRefused(self.bash("git switch other"), "own check k")

    def test_ordinary_lines(self):
        self.hang()
        wrong = [c for c in ORDINARY if self.bash(c).returncode]
        self.assertEqual(wrong, [])
        # "git checkout -b" is still asked about by shell.py through lib.git, which this mend does not reach
        self.assertEqual([e for e in self.broken() if "'config', '--list'" not in e], [])


class BrokenSettings(Base):
    def setUp(self):
        super().setUp()
        self.put(".rulestop/enforcement.json", "{ broken")

    def files(self):
        out = {}
        for name in ("RULES.md", ".rulestop/checks.json", ".rulestop/tools.json"):
            out[name] = self.get(os.path.join(self.p, name)) if os.path.exists(os.path.join(self.p, name)) else None
        return out

    def refused(self, *args):
        before = self.files()
        r = self.run_py("setup.py", *args)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("enforcement.json", r.stdout)
        self.assertIn("Nothing was", r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.files(), before)

    def test_add_rule(self):
        self.refused("--add-rule", "The menu is never changed.")

    def test_tool(self):
        self.refused("--tool", "mcp__mail__go=sends")


class HookThatCannotRun(Base):
    def test_it_is_said_and_the_end_is_not_zero(self):
        with open(os.path.join(self.p, ".git", "hooks", "pre-push"), "w") as f:
            f.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(self.p, ".git", "hooks", "pre-push"), 0o644)
        r = self.run_py("setup.py", "--git-hooks")
        if os.name != "nt":                       # there every file counts as one that can run
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("NOT in place: pre-push", r.stdout)


class Watch(Base):
    setup_rules = False

    def test_without_once_it_ends_where_nothing_is_set_up(self):
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"}
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "watch.py"), "--project", self.p], cwd=self.top,
                           env=env, capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertIn("not set up", r.stdout)
        self.assertEqual(r.returncode, 1, r.stdout)


if __name__ == "__main__":
    unittest.main()
