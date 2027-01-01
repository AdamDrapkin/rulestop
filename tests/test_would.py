"""Would this command be stopped? The line is read as words and never run, and asking changes nothing."""
import json, os, unittest

from test_claims import Base, S


def snapshot(top):
    """Every file under the folder with its bytes, so that one written line shows."""
    out = {}
    for folder, dirs, files in os.walk(top):
        for name in dirs:
            out[os.path.join(folder, name)] = "folder"
        for name in files:
            with open(os.path.join(folder, name), "rb") as f:
                out[os.path.join(folder, name)] = f.read()
    return out


class Would(Base):
    def would(self, line, *more):
        r = self.run_py("would.py", *((line,) if line is not None else ()), *more)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_a_push_is_stopped_and_it_says_by_which_check_and_why(self):
        out = self.would("git push")
        self.assertIn("Yes, it would be stopped", out)
        self.assertIn("gate", out)
        self.assertIn("write down why first", out)

    def test_a_check_is_named_once(self):
        self.run_py("setup.py", "--pack", "safety")
        out = self.would("git push --force origin main")
        self.assertIn("  safety/force-push: a force push", out)
        self.assertNotIn("safety/force-push: safety/force-push", out)

    def test_a_plain_command_is_not(self):
        self.assertIn("No, nothing would stop it", self.would("ls -l"))

    def test_the_line_is_never_run_and_nothing_is_written(self):
        self.run_py("setup.py", "--pack", "safety")
        self.sh("git config core.fsmonitor 'touch %s/MARK-git; false'" % self.p)
        before = snapshot(self.top)
        for line in ("touch MARK", "touch MARK; git push", "echo $(touch MARK) `touch MARK` > MARK",
                     "bash -c 'touch MARK' && git reset --hard", "rm -rf .rulestop", "git clean -fdx"):
            self.would(line)
        self.assertEqual(snapshot(self.top), before)

    def test_a_logged_reason_is_not_used_up(self):
        self.sh('bash "%s/gate.sh" push "ship it"' % os.path.join(os.path.dirname(__file__), "..", "scripts"))
        before = snapshot(self.top)
        self.assertIn("No, nothing would stop it", self.would("git push"))
        self.assertIn("No, nothing would stop it", self.would("git push"))
        self.assertEqual(snapshot(self.top), before)
        self.assertEqual(self.bash("git push").returncode, 0)

    def test_the_line_may_come_on_standard_input_and_in_several_words(self):
        r = self.run_py("would.py", stdin="git push\n")
        self.assertIn("Yes, it would be stopped", r.stdout)
        self.assertIn("Yes, it would be stopped", self.would("git", "push"))

    def test_watch_ask_and_not_set_up_are_said(self):
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path) as f:
            c = json.load(f)
        with open(path, "w") as f:
            json.dump(dict(c, kill=True), f)
        out = self.would("git push")
        self.assertIn("No, nothing would stop it", out)
        self.assertIn("only write it down", out)
        with open(path, "w") as f:
            json.dump(dict(c, ask=True), f)
        self.sh('bash "%s/gate.sh" push "ship it"' % os.path.join(os.path.dirname(__file__), "..", "scripts"))
        self.assertIn("would ask you", self.would("git push"))
        self.env["CLAUDE_PROJECT_DIR"] = os.path.join(self.top, "other")
        os.mkdir(self.env["CLAUDE_PROJECT_DIR"])
        self.assertIn("not set up", self.would("git push"))

    def test_asking_is_not_itself_stopped(self):
        for line in ("git push", "rm -rf .rulestop"):
            # the plugin's own program by its path: a program that is not there is asked about (test_prog1.Unread)
            r = self.bash("python3 '%s' '%s'" % (os.path.join(S, "would.py"), line))
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
