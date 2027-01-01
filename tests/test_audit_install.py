"""Audit of install, update and removal. Each test asserts the safe behaviour.
Every run has a throwaway HOME; nothing of the person's is read or written."""
import os, shutil, subprocess, sys, tempfile, unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


class Throwaway(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.top, True)
        self.home = self.folder("home")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("CLAUDE", "RULESTOP", "OPENCLAW", "HERMES", "XDG_", "GIT_"))}
        self.env.update(HOME=self.home, USERPROFILE=self.home, PYTHONDONTWRITEBYTECODE="1",
                        HERMES_HOME=self.folder("hermes"), PATH="/usr/bin:/bin" if os.name != "nt" else os.environ["PATH"])

    def folder(self, name):
        path = os.path.join(self.top, name)
        os.makedirs(path)
        return path

    def project(self, name):
        path = self.folder(name)
        subprocess.run(["git", "init", "-q", path], env=self.env, check=True)
        return path

    def run_py(self, script, *args, cwd=None):
        return subprocess.run([sys.executable, "-B", os.path.join(SCRIPTS, script)] + list(args), cwd=cwd or self.top,
                              env=self.env, capture_output=True, text=True, timeout=60)


# (config.yaml before connect.py hermes): each is valid YAML and must still be after it, with rulestop enabled
CONNECTS = ("", "model: m\n", "plugins: {}\n", "plugins:\n", "plugins:\n  enabled:\n", "plugins:\n  enabled: []\n",
            "plugins:\n  enabled: [a]\n", "plugins:\n  enabled:\n  - a\n", "plugins:\n  enabled:\n    - a\n",
            "plugins:\n  disabled: null\n", "plugins:\n  disabled: ~\n", "plugins:\n  enabled: null\n",
            "plugins:\n  enabled: ~\n", "plugins:\n  enabled: null  # none yet\nmodel: m\n",
            "plugins:\n  enabled: ~\n  disabled: null\n", "plugins:\n  \"enabled\": null\n  disabled: [rulestop]\n")


class Install(Throwaway):
    def config(self, text):
        path = os.path.join(self.env["HERMES_HOME"], "config.yaml")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return path

    def read(self, path):
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()

    def test_hermes_config_stays_yaml_and_names_rulestop(self):
        p = self.project("p")
        for n, before in enumerate(CONNECTS):
            with self.subTest(before=before):
                self.env["HERMES_HOME"] = self.folder("hermes-%d" % n)
                path = self.config(before)
                r = self.run_py("connect.py", "hermes", "--project", p)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                after = self.read(path)
                sys.path.insert(0, SCRIPTS)
                from adapters.hermes import lists
                self.assertIn("rulestop", lists(after)[0])
                self.assertNotRegex(after, r"(null|~)[^\n]*\n *- ")
                try:
                    import yaml
                except ImportError:
                    continue
                self.assertIn("rulestop", yaml.safe_load(after)["plugins"]["enabled"])
                self.run_py("connect.py", "hermes", "--remove", "--project", p)
                self.assertNotIn("rulestop", ((yaml.safe_load(self.read(path)) or {}).get("plugins") or {}).get("enabled") or [])

    def test_hermes_config_already_broken_is_not_reported_as_connected(self):
        p = self.project("p")
        for before in ("plugins:\n  enabled: null\n  - rulestop\n", "plugins:\n  enabled: ~\n  - a\n"):
            path = self.config(before)
            r = self.run_py("connect.py", "hermes", "--project", p)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("Nothing was changed", r.stdout)
            self.assertEqual(self.read(path), before)

    def test_hermes_config_with_an_empty_scalar_list_is_not_broken(self):
        p = self.project("p")
        path = os.path.join(self.env["HERMES_HOME"], "config.yaml")
        for empty in ("null", "~"):
            with open(path, "w", encoding="utf-8") as f:
                f.write("plugins:\n  enabled: %s\n" % empty)
            self.run_py("connect.py", "hermes", "--project", p)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            # a key cannot hold both a scalar and list items: that is not YAML
            self.assertNotIn("enabled: %s\n  - " % empty, text)

    def test_forget_says_when_openclaw_lines_could_not_be_taken_out(self):
        p = self.project("p")
        r = self.run_py("connect.py", "openclaw", "--project", p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        path = os.path.join(self.home, ".openclaw", "openclaw.json")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("{\n", "{\n// my note\n", 1))
        shutil.rmtree(os.path.join(p, ".rulestop"))
        r = self.run_py("setup.py", "--forget", cwd=p)
        self.assertIn("openclaw.json", r.stdout, r.stdout + r.stderr)

    def connected_claw(self, name="p"):
        p = self.project(name)
        r = self.run_py("connect.py", "openclaw", "--project", p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return p, os.path.join(self.home, ".openclaw", "openclaw.json")

    def commented(self, path):
        with open(path, encoding="utf-8") as f:
            text = f.read().replace("{\n", "{\n// my note\n", 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return text

    def test_forget_names_this_folder_and_leaves_the_unreadable_file(self):
        a, path = self.connected_claw("a")
        self.connected_claw("b")
        text = self.commented(path)
        r = self.run_py("setup.py", "--forget", cwd=a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("OpenClaw:"))
        self.assertIn(a, line)
        self.assertIn("other folders", line)
        self.assertNotIn(os.path.join(self.top, "b"), line)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), text)

    def test_forget_says_when_hermes_settings_cannot_be_read(self):
        for n, broken in enumerate(("{ // note", "[]", '{"projects": "x"}', "")):
            with self.subTest(broken=broken):
                p = self.project("p%d" % n)
                self.env["HERMES_HOME"] = self.folder("h%d" % n)
                self.assertEqual(self.run_py("connect.py", "hermes", "--project", p).returncode, 0)
                path = os.path.join(self.env["HERMES_HOME"], "plugins", "rulestop", "settings.json")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(broken)
                r = self.run_py("setup.py", "--forget", cwd=p)
                line = next((l for l in r.stdout.splitlines() if l.startswith("Hermes:")), "")
                self.assertIn(path, line, r.stdout + r.stderr)
                self.assertIn(p, line)

    def test_forget_is_quiet_about_tools_in_ordinary_cases(self):
        claw = os.path.join(self.home, ".openclaw", "openclaw.json")

        def forget(name, content=None):
            p = self.project(name)
            if content is not None:
                os.makedirs(os.path.dirname(claw), exist_ok=True)
                with open(claw, "w", encoding="utf-8") as f:
                    f.write(content)
            r = self.run_py("setup.py", "--forget", cwd=p)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout

        for name, content in (("none", None), ("empty", "{}"), ("theirs", '{"plugins": {}}'),
                              ("unreadable-theirs", "{ // mine\n}"), ("not-ours", '{"a": 1}'), ("list", "[]")):
            with self.subTest(name=name):
                out = forget(name, content)
                self.assertNotIn("OpenClaw", out)
                self.assertNotIn("Hermes", out)
        # connected and readable: taken out, with no warning
        with open(claw, "w", encoding="utf-8") as f:
            f.write("{}")
        a, path = self.connected_claw("a")
        out = self.run_py("setup.py", "--forget", cwd=a).stdout
        self.assertIn("OpenClaw: removed", out)
        self.assertNotIn("cannot be read", out)
        b = self.project("b")
        self.run_py("connect.py", "hermes", "--project", b)
        out = self.run_py("setup.py", "--forget", cwd=b).stdout
        self.assertIn("Hermes: took Rulestop out of", out)
        self.assertNotIn("cannot be read", out)
        # another project is in Hermes: readable settings, not this folder, no word
        self.run_py("connect.py", "hermes", "--project", b)
        out = forget("c")
        self.assertNotIn("Hermes", out)

    def test_removing_git_hooks_keeps_those_another_project_shares(self):
        shared = self.folder("shared-hooks")
        subprocess.run(["git", "config", "--global", "core.hooksPath", shared], env=self.env, check=True)
        a, b = self.project("a"), self.project("b")
        for p in (a, b):
            self.run_py("setup.py", "--git-hooks", cwd=p)
        self.assertTrue(os.path.isfile(os.path.join(shared, "pre-push")))
        self.run_py("setup.py", "--remove-git-hooks", cwd=a)
        self.assertTrue(os.path.isfile(os.path.join(shared, "pre-push")), "project b lost its hook")

    HOOKS = ("pre-push", "reference-transaction", "pre-commit")

    def shared_pair(self):
        shared = self.folder("shared-hooks")
        subprocess.run(["git", "config", "--global", "core.hooksPath", shared], env=self.env, check=True)
        a, b = self.project("a"), self.project("b")
        self.run_py("setup.py", "--git-hooks", cwd=a)
        return shared, a, b

    def test_a_shared_folder_is_named_and_a_yes_removes(self):
        shared, a, _ = self.shared_pair()
        r = self.run_py("setup.py", "--remove-git-hooks", cwd=a)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(shared, r.stdout)
        self.assertRegex(r.stdout, r"setup\.py'? --remove-git-hooks --yes")
        self.assertNotRegex(r.stdout, r"(?m)^removed ")
        self.assertEqual(sorted(os.listdir(shared)), sorted(self.HOOKS))
        r = self.run_py("setup.py", "--remove-git-hooks", "--yes", cwd=a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.listdir(shared), [])

    def test_git_only_disconnect_keeps_shared_hooks_until_the_yes(self):
        shared = self.folder("shared-hooks")
        subprocess.run(["git", "config", "--global", "core.hooksPath", shared], env=self.env, check=True)
        a = self.project("a")
        self.assertEqual(self.run_py("connect.py", "git", "--project", a).returncode, 0)
        r = self.run_py("connect.py", "git", "--remove", "--project", a)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(shared, r.stdout)
        self.assertIn("git --remove --yes", r.stdout)
        self.assertEqual(sorted(os.listdir(shared)), sorted(self.HOOKS))
        self.assertTrue(os.path.exists(os.path.join(a, "AGENTS.md")))    # nothing at all is taken out yet
        r = self.run_py("connect.py", "git", "--remove", "--yes", "--project", a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.listdir(shared), [])
        self.assertIn("no git-only connection",
                      self.run_py("connect.py", "git", "--remove", "--project", a).stdout)

    def test_git_hooks_come_out_as_before_in_ordinary_cases(self):
        def mine(folder, name):
            path = os.path.join(folder, name)
            with open(path, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nexit 0\n")
            os.chmod(path, 0o755)

        def check(label, setting=None, theirs=(), connect=False):
            with self.subTest(label):
                p = self.project(label)
                if setting:
                    subprocess.run(["git", "-C", p, "config", "core.hooksPath", setting], env=self.env, check=True)
                hooks = os.path.join(p, setting or os.path.join(".git", "hooks"))
                os.makedirs(hooks, exist_ok=True)
                for name in theirs:
                    mine(hooks, name)
                add = ("connect.py", "git", "--project", p) if connect else ("setup.py", "--git-hooks")
                drop = ("connect.py", "git", "--remove", "--project", p) if connect else ("setup.py", "--remove-git-hooks")
                self.run_py(*add, cwd=p)
                r = self.run_py(*drop, cwd=p)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertNotIn("--yes", r.stdout)
                left = sorted(n for n in os.listdir(hooks) if not n.endswith(".sample"))
                self.assertEqual(left, sorted(theirs))

        check("plain")
        check("inside", setting=".githooks")
        check("inside-git", setting=".git/my-hooks")
        check("own-push", theirs=("pre-push",))
        check("own-commit", theirs=("pre-commit",))
        check("own-both", theirs=("pre-push", "pre-commit"))
        check("git-only", connect=True)
        check("git-only-own", theirs=("pre-commit",), connect=True)
        # a shared folder with nothing of ours in it: no question, their hook stays
        shared = self.folder("shared-hooks")
        mine(shared, "pre-push")
        subprocess.run(["git", "config", "--global", "core.hooksPath", shared], env=self.env, check=True)
        for label, folder in (("shared-theirs", shared),):
            with self.subTest(label):
                p = self.project(label)
                r = self.run_py("setup.py", "--remove-git-hooks", cwd=p)
                self.assertIn("kept your own pre-push hook", r.stdout)
                self.assertNotIn("--yes", r.stdout)
                self.assertEqual(os.listdir(folder), ["pre-push"])

    def test_a_yes_goes_with_removal_only(self):
        p = self.project("p")
        for args in (("--yes",), ("--git-hooks", "--yes"), ("--forget", "--yes")):
            r = self.run_py("setup.py", *args, cwd=p)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("Nothing was changed", r.stdout)
        r = self.run_py("connect.py", "codex", "--remove", "--yes", "--project", p)
        self.assertEqual(r.returncode, 2, r.stdout)


if __name__ == "__main__":
    unittest.main()
