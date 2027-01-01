"""Honest work that is refused. Each marked case here is an expected failure."""
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class HonestWork(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.project = os.path.join(self.tmp, "p")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "RULESTOP", "GIT_"))}
        self.env.update(HOME=self.tmp, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        CLAUDE_PROJECT_DIR=self.project)
        self.write("a", "a\n")
        self.write("RULES.md", "# Rules\n")
        self.write(".rulestop/enforcement.json", '{"default": "block"}')
        self.write(".rulestop/packs.json", '{"safety": {"on": true, "mode": "block"}}')
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "i")
        self.git("branch", "other")

    def write(self, path, text):
        full = os.path.join(self.project, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)

    def git(self, *args):
        subprocess.run(["git", "-C", self.project] + list(args), env=self.env, check=True, capture_output=True)

    def decision(self, command):
        call = {"hook_event_name": "PreToolUse", "session_id": "s", "tool_name": "Bash",
                "tool_input": {"command": command}, "cwd": self.project}
        p = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "scripts", "backstop.py")], input=json.dumps(call),
                           capture_output=True, text=True, cwd=self.project, timeout=30, env=self.env)
        for word in ("deny", "ask"):
            if '"permissionDecision": "%s"' % word in p.stdout:
                return word
        return "deny" if p.returncode == 2 else "pass"

    def lfs_for_this_repository_only(self):        # as "git lfs install --local" writes it; "cat" stands in
        self.write(".gitattributes", "*.bin filter=lfs\n")
        self.git("config", "filter.lfs.clean", "cat")
        self.git("config", "filter.lfs.smudge", "cat")

    @unittest.expectedFailure
    def test_putting_back_an_unchanged_file_beside_a_local_filter(self):
        """git() refuses the diff for any repository naming a filter, so unsaved() calls a file that equals the last
        commit, and that no filter touches, unsaved work."""
        self.lfs_for_this_repository_only()
        self.assertEqual(self.decision("git checkout -- a"), "pass")

    @unittest.expectedFailure
    def test_deleting_an_untracked_file_beside_a_local_filter(self):
        """The same refusal reaches the pack's look at what a delete would lose: not even a file git never held can go."""
        self.lfs_for_this_repository_only()
        self.write("notes.tmp", "t\n")
        self.assertEqual(self.decision("rm notes.tmp"), "pass")

    @unittest.expectedFailure
    def test_changing_branch_beside_a_word_textconv(self):
        """A textconv, diff.external or merge driver is not run by git status, yet its name makes git() refuse status:
        an unchanged RULES.md counts as not known."""
        self.git("config", "diff.word.textconv", "cat")
        self.assertEqual(self.decision("git checkout other"), "pass")

    # what must stay, with or without the mend
    def test_changed_work_is_still_held(self):
        self.lfs_for_this_repository_only()
        self.write("a", "changed\n")
        self.assertNotEqual(self.decision("git checkout -- a"), "pass")

    def test_without_any_of_those_settings_both_pass(self):
        self.assertEqual(self.decision("git checkout -- a"), "pass")
        self.assertEqual(self.decision("git checkout other"), "pass")


if __name__ == "__main__":
    unittest.main()
