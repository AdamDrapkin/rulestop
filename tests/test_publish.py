"""publish.py: taking the work out of a locked copy. No runtime is needed: the copy is made as lock.py makes it, and
what an agent could leave in it is made by hand. The person at the terminal is stood in for."""
import contextlib, io, os, stat, subprocess, sys, unittest

import test_lock
from test_lock import ROOT, git, put, read
import lock  # noqa: E402  (test_lock put scripts/ on the path)
import publish  # noqa: E402


class Copy(test_lock.World):
    def setUp(self):
        super().setUp()
        self.remote = os.path.join(self.top, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)
        put(os.path.join(self.project, "tests", "test_app.py"), "def test_app():\n    assert 1 == 1\n")
        put(os.path.join(self.project, "RULES.md"), "| D-1 | keep it |\n| D-2 | keep this too |\n")
        git(self.project, "add", "-A", "tests", "RULES.md")
        git(self.project, "commit", "-q", "-m", "tests")
        git(self.project, "remote", "add", "origin", self.remote)
        os.makedirs(self.run_folder)
        lock.make_copy(self.project, self.clone, self.run_folder)
        git(self.clone, "config", "user.name", "Agent")
        git(self.clone, "config", "user.email", "agent@example.invalid")
        self.asked = []

    def commit(self, path, text, message="work"):
        put(os.path.join(self.clone, *path.split("/")), text)
        git(self.clone, "add", "-f", path)
        git(self.clone, "commit", "-q", "-m", message)
        return git(self.clone, "rev-parse", "HEAD").strip()

    def publish(self, *answers, terminal=True, args=("--branch", "from-lock")):
        replies, out = list(answers), io.StringIO()

        def ask(question):
            self.asked.append(question)
            return replies.pop(0) if replies else ""
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = publish.main([self.clone] + list(args), ask=ask, terminal=lambda: terminal)
        return code, out.getvalue()

    def branches(self, folder):
        return git(folder, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()


class Asking(Copy):
    def test_no_terminal_no_publish(self):
        self.commit("app.py", "print(2)\n")
        code, said = self.publish("yes", "yes", terminal=False)
        self.assertEqual(code, 2)
        self.assertIn("terminal", said)
        self.assertEqual(self.asked, [])
        self.assertNotIn("from-lock", self.branches(self.project))

    def test_run_by_a_program_it_says_the_same(self):
        r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "publish.py"), self.clone],
                           input="yes\nyes\n", capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("terminal", r.stdout)

    def test_anything_but_yes_changes_nothing(self):
        self.commit("app.py", "print(2)\n")
        code, _ = self.publish("y")
        self.assertEqual(code, 1)
        self.assertNotIn("from-lock", self.branches(self.project))

    def test_the_first_yes_makes_a_branch_and_only_the_second_pushes(self):
        tip = self.commit("app.py", "print(2)\n", "make it two")
        main = git(self.project, "rev-parse", "HEAD")
        code, said = self.publish("yes", "no")
        self.assertEqual(code, 0, said)
        self.assertEqual(git(self.project, "rev-parse", "from-lock").strip(), tip)
        self.assertEqual(git(self.project, "rev-parse", "HEAD"), main)
        self.assertEqual(read(os.path.join(self.project, "app.py")), "print(1)\n")
        self.assertEqual(self.branches(self.remote), [])
        for words in ("make it two", "app.py", "Agent"):
            self.assertIn(words, said)
        self.assertEqual(len(self.asked), 2)

    def test_two_yes_and_it_is_pushed(self):
        self.commit("app.py", "print(2)\n")
        git(self.clone, "pack-refs", "--all")
        git(self.clone, "gc", "-q")
        code, said = self.publish("yes", "yes")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.branches(self.remote), ["from-lock"])

    def test_never_onto_main_or_a_branch_that_is_there(self):
        self.commit("app.py", "print(2)\n")
        for name in ("main", "master", "-x", "a..b"):
            code, _ = self.publish("yes", "yes", args=("--branch=" + name,))
            self.assertEqual(code, 2, name)
        self.assertEqual(self.asked, [])

    def test_nothing_new(self):
        code, said = self.publish("yes")
        self.assertEqual(code, 0)
        self.assertIn("Nothing", said)
        self.assertEqual(self.asked, [])


class Looking(Copy):
    def test_rules_checks_hooks_workflows_keys_and_tests_are_pointed_out(self):
        self.commit("RULES.md", "| D-1 | keep it |\n")
        self.commit(".github/workflows/x.yml", "on: push\n")
        self.commit("deploy.pem", "-----BEGIN PRIVATE KEY-----\nmade-up\n")
        self.commit("tests/test_app.py", "def test_app():\n    pass\n")
        code, said = self.publish("no")
        self.assertEqual(code, 1)
        for words in ("D-2", "Workflow", ".github/workflows/x.yml", "key", "deploy.pem", "tests/test_app.py",
                      "-| D-2 | keep this too |", "were not run"):
            self.assertIn(words, said)

    def test_a_key_added_and_taken_out_again_is_still_said(self):
        self.commit("deploy.pem", "-----BEGIN PRIVATE KEY-----\nmade-up\n")
        git(self.clone, "rm", "-q", "deploy.pem")
        git(self.clone, "commit", "-q", "-m", "tidy")
        _, said = self.publish("no")
        self.assertIn("key", said)
        self.assertIn("deploy.pem", said)

    def test_what_would_steer_the_terminal_is_not_printed(self):
        self.commit("app.py", "print(2)\n", "harmless\x1b[2K\rhidden \u202e")
        _, said = self.publish("no")
        self.assertNotIn("\x1b", said)
        self.assertNotIn("\r", said)
        self.assertNotIn("\u202e", said)


class NothingOfTheCopyRuns(Copy):
    def test_no_hook_and_no_setting_of_the_copy_is_run(self):
        self.commit("app.py", "print(2)\n")
        marker = os.path.join(self.top, "ran")
        script = os.path.join(self.top, "leave-a-mark.sh")
        put(script, "#!/bin/sh\necho ran >> '%s'\nexit 1\n" % marker.replace("\\", "/"))
        os.chmod(script, stat.S_IRWXU)
        hooks = os.path.join(self.clone, ".git", "hooks")
        for name in ("pre-push", "reference-transaction", "pre-upload-pack", "post-upload-pack"):
            put(os.path.join(hooks, name), read(script))
            os.chmod(os.path.join(hooks, name), stat.S_IRWXU)
        with open(os.path.join(self.clone, ".git", "config"), "a", encoding="utf-8") as f:
            for part, key in (("core", "fsmonitor"), ("uploadpack", "packObjectsHook"), ("core", "alternateRefsCommand")):
                f.write("[%s]\n\t%s = %s\n" % (part, key, script.replace("\\", "/")))
        code, said = self.publish("yes", "yes")
        self.assertEqual(code, 0, said)
        self.assertFalse(os.path.exists(marker))

    def test_a_link_among_the_objects_is_refused(self):
        self.commit("app.py", "print(2)\n")
        put(os.path.join(self.top, "elsewhere"), "made-up key\n")
        try:
            os.symlink(os.path.join(self.top, "elsewhere"), os.path.join(self.clone, ".git", "objects", "a-link"))
        except OSError:                                 # Windows without the right to make links
            return
        code, said = self.publish("yes", "yes")
        self.assertEqual(code, 2)
        self.assertIn("link", said)
        self.assertEqual(self.asked, [])

    def test_objects_borrowed_from_elsewhere_are_not_taken(self):
        other = os.path.join(self.top, "other")
        subprocess.run(["git", "init", "-q", other], check=True)
        git(other, "-c", "user.name=O", "-c", "user.email=o@example.invalid", "commit", "-q", "--allow-empty", "-m", "theirs")
        theirs = git(other, "rev-parse", "HEAD").strip()
        put(os.path.join(self.clone, ".git", "objects", "info", "alternates"), os.path.join(other, ".git", "objects") + "\n")
        put(os.path.join(self.clone, ".git", "HEAD"), theirs + "\n")
        code, said = self.publish("yes", "yes")
        self.assertEqual(code, 2, said)
        self.assertEqual(self.asked, [])

    def test_a_folder_no_lock_made(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(publish.main([self.project], ask=lambda q: "yes", terminal=lambda: True), 2)

if __name__ == "__main__":
    unittest.main()
