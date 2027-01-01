"""What is checked before an action: the faults of the second list, and the ordinary work next to them.
Commands here are text handed to the check, or git run in throwaway repositories made by the test."""
import glob, json, os, shutil, subprocess, sys, unittest

from test_claims import BASH
from test_fourteen import Case, ROOT, S


class NoPython(Case):
    """Line 35: without Python, only a project that was set up refuses."""
    def hook_without_python(self, project):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        broken = os.path.join(self.top, "bin")
        os.makedirs(broken, exist_ok=True)
        for name in ("python3", "python"):
            path = os.path.join(broken, name)
            self.put(path, "#!/bin/sh\nexit 1\n")
            os.chmod(path, 0o755)
        env = dict(self.env, CLAUDE_PROJECT_DIR=project, CLAUDE_PLUGIN_ROOT=ROOT, PATH=broken + os.pathsep + self.env["PATH"])
        return subprocess.run([BASH, "-c", command], env=env, input="{}", capture_output=True, text=True)

    def test_only_set_up_projects_refuse(self):
        other = os.path.join(self.top, "other")
        os.mkdir(other)
        self.assertEqual(self.hook_without_python(other).returncode, 0)
        r = self.hook_without_python(self.p)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Python", r.stderr)

    def test_settings_gone_still_refuses(self):
        self.passes("ls")                       # any check remembers the project
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        code = self.hook_without_python(self.p).returncode
        self.assertEqual(code, 2, code != 2 and self.looked_for())

    def looked_for(self):
        """What the hook compares and what is stored, said only when it failed: the cause shows on Windows only."""
        said = self.sh('cd "$CLAUDE_PROJECT_DIR"; echo "pwd: $(pwd -P)"; echo "cygpath: $(cygpath -wl "$(pwd -P)" 2>&1)"; '
                       'echo "given: $CLAUDE_PROJECT_DIR"').stdout
        stored = glob.glob(os.path.join(glob.escape(self.env["RULESTOP_MEMORY"]), "*.json"))
        for path in stored:
            with open(path, encoding="utf-8") as f:
                said += "stored: %r\n" % json.load(f).get("project")
        return "\n" + said + "%d stored\n" % len(stored)


class Asks(Case):
    def asked(self, *commands, word=""):
        for c in commands:
            with self.subTest(c):
                r = self.bash(c)
                self.assertEqual(r.returncode, 3, "not asked: " + r.stdout + r.stderr)
                self.assertIn(word, r.stderr)


class AnotherComputer(Asks):
    """Line 31: a delete on another computer is not judged by its path here; it asks."""
    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "safety")
        self.config(gate=[])

    def test_asks(self):
        self.asked("ssh deploy@web1 rm -rf /srv/app/old", 'ssh -i key.pem web1 "cd /srv && rm -rf cache"',
                   "docker exec -it db rm -rf /var/lib/data", 'docker compose exec web sh -c "rm -rf /app/tmp"',
                   "kubectl exec pod-1 -- rm /etc/conf", "kubectl delete deployment web", "aws s3 rm s3://bucket/x --recursive",
                   "gsutil rm -r gs://bucket/x", "gcloud compute instances delete vm1", "ssh web1 find /srv -delete",
                   "gh repo delete me/old --yes", "rclone purge remote:photos", word="another computer")
        r = self.hook("mcp__drive__delete_file", {"file_id": "abc123"})
        self.assertEqual(r.returncode, 3, r.stderr)

    def test_ordinary(self):
        self.passes("ssh web1 uptime", "ssh web1 'ls /srv'", "docker exec db pg_dump x", "kubectl get pods", "aws s3 ls",
                    "gcloud compute instances list", "docker compose exec web npm test", "kubectl logs pod-1")


class OtherWaysOntoMain(Asks):
    """Line 9: reset, cherry-pick and rebase that put code on main are stopped like a merge."""
    def setUp(self):
        super().setUp()
        self.sh("git commit -q --allow-empty -m two && git switch -qc feature && git commit -q --allow-empty -m three"
                " && git switch -q main")

    def test_stopped(self):
        self.refused("git reset --hard feature", "git cherry-pick feature", "git rebase feature",
                     "git rebase feature main", "git reset --keep feature", word="Merge")
        self.sh("git switch -q feature")
        self.refused("git switch main && git cherry-pick feature", "git checkout main && git reset --hard feature",
                     word="Merge")

    def test_with_tests_no_reason_covers_them(self):
        self.config(test_command="true")
        self.gate("push")
        self.refused("git cherry-pick feature", "git reset --hard feature", word="without the tests")

    def test_ordinary(self):
        self.passes("git reset", "git reset --hard HEAD~1", "git reset HEAD README.md", "git reset --soft HEAD~1",
                    "git rebase HEAD~1", "git cherry-pick --abort", "git rebase --abort", "git reset --hard")
        self.sh("git switch -q feature")
        self.passes("git rebase main", "git reset --hard main", "git cherry-pick main", "git rebase main feature")


class PullRequestMerge(Asks):
    """Line 12: gh pr merge and a connected merge need the logged test pass of that exact code."""
    def setUp(self):
        super().setUp()
        self.config(test_command="true")
        self.sh("git add RULES.md .rulestop && git commit -qm rules && git switch -qc feature && git commit -q --allow-empty -m two")

    def test_no_pass_no_merge(self):
        self.gate("deploy")
        self.refused("gh pr merge", "gh pr merge feature --squash", word="tests")
        self.gate("deploy")
        self.refused("gh pr merge 12", word="branch")
        self.assertRefused(self.hook("mcp__github__merge_pull_request", {"owner": "o", "repo": "r", "pullNumber": 12}), "gh pr merge")

    def test_with_the_pass(self):
        self.assertEqual(self.gate("merge").returncode, 0)
        self.gate("deploy")
        self.passes("gh pr merge feature --squash")
        self.gate("deploy")
        self.refused("gh pr merge feature --squash", word="tests")             # one pass covers one merge

    def test_connected_merge_that_names_the_tested_code(self):
        self.assertEqual(self.gate("merge").returncode, 0)
        self.assertAllowed(self.hook("mcp__github__merge_pull_request", {"pullNumber": 12, "head": "feature"}))

    def test_code_changed_since(self):
        self.gate("merge")
        self.sh("echo x > a.txt && git add a.txt && git commit -qm three")
        self.gate("deploy")
        self.refused("gh pr merge feature", word="tests")

    def test_without_a_test_command_as_before(self):
        self.config(test_command="")
        self.gate("deploy")
        self.passes("gh pr merge 12")


class ChangedTests(Asks):
    """Line 14: a test pass names the test files changed since main, and asks when there are any."""
    def setUp(self):
        super().setUp()
        self.config(test_command="true")
        self.sh("git add RULES.md .rulestop && git commit -qm rules && git switch -qc feature && mkdir tests"
                " && echo x > tests/test_a.py && git add tests && git commit -qm t")

    def test_named_and_asked(self):
        self.assertIn("tests/test_a.py", self.gate("merge").stdout)
        self.sh("git switch -q main")
        self.asked("git merge feature", word="tests/test_a.py")

    def test_no_test_file_no_question(self):
        self.sh("git switch -q main && git switch -qc code && echo y > a.py && git add a.py && git commit -qm c")
        self.assertNotIn("Test files", self.gate("merge").stdout)
        self.sh("git switch -q main")
        self.passes("git merge code")


class OneLevelDown(Asks):
    """Line 7: a script, make target, npm script or git alias is read before it runs."""
    def setUp(self):
        super().setUp()
        os.mkdir(os.path.join(self.p, "scripts"))
        self.put("scripts/ship.sh", "#!/bin/bash\nset -e\nnpm run build\ngit push origin main\n")
        self.put("scripts/ok.sh", "#!/bin/sh\nT=$(mktemp -d)\nrm -rf \"$T\"\necho done\n")
        os.chmod(os.path.join(self.p, "scripts", "ship.sh"), 0o755)
        self.put("Makefile", "SITE = dist\n\nship: build\n\t@vercel deploy --prod\n\nbuild:\n\techo $(SITE)\n\nwipe:\n\trm -rf .rulestop\n")
        self.put("package.json", json.dumps({"scripts": {"release": "netlify deploy --prod", "test": "node t.js"}}))
        self.sh("git config alias.shove 'push origin main' && git config alias.st status && git config alias.boom '!git push'")

    def test_read(self):
        self.refused("bash scripts/ship.sh", "./scripts/ship.sh", "sh ./scripts/ship.sh --fast", "git shove", "git boom", word="Push")
        self.refused("make ship", "npm run release", "yarn release", word="Deploy")
        self.refused("make wipe", word="Change")

    def test_ordinary(self):
        self.passes("bash scripts/ok.sh", "make build", "npm test", "npm run nothing", "git st")

    def test_what_cannot_be_read_is_said(self):
        for cmd in ("bash missing.sh", "make -C nowhere all"):
            r = self.bash(cmd)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("could not read", r.stdout)


class Variables(Asks):
    """Line 8, before the command runs: a variable set in the same command is filled in."""
    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "safety")
        self.config(gate=["merge", "push", "deploy"])

    def test_filled(self):
        self.refused("V=push; git $V origin main", 'C="git push"; $C origin main', word="Push")
        self.refused("F=.rulestop && rm -rf $F", "export F=RULES.md; rm ${F}", word="Change")
        self.refused('D=/etc; X=$D/nginx; rm -rf "$X"', word="delete-outside")

    def test_ordinary(self):
        self.passes('D=build; rm -rf "$D"', "B=main; git log $B", "T=$(mktemp -d); rm -rf \"$T\"", "for f in a b; do echo $f; done")


if __name__ == "__main__":
    unittest.main()
