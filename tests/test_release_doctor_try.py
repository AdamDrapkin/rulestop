"""The doctor sends one made-up call through the hook itself and shows the answer."""
import json, os, re, shutil, subprocess, sys, unittest

from test_claims import Base, ROOT
from test_would import snapshot


class Try(Base):
    def doctor(self, script=None):
        r = subprocess.run([sys.executable, "-B", script or os.path.join(ROOT, "scripts", "doctor.py")], cwd=self.p,
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def tried(self, out):
        return "".join(line for line in out.split("\n") if line.startswith("Tried:"))

    def without_hooks(self):
        copy = os.path.join(self.top, "no-hooks")
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "hooks", "docs", "office", "tests"))
        return os.path.join(copy, "scripts", "doctor.py")

    def test_with_and_without_the_hooks_the_answers_differ(self):
        on, off = self.tried(self.doctor()), self.tried(self.doctor(self.without_hooks()))
        self.assertIn("refused", on)
        self.assertIn("no answer", off)
        self.assertNotIn("refused", off)

    def test_a_folder_that_is_not_set_up_gets_no_answer(self):
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        self.env["RULESTOP_MEMORY"] = os.path.join(self.top, "no-memory")
        self.assertIn("no answer", self.tried(self.doctor()))

    def test_the_setup_hint_works_as_printed_from_the_project(self):
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        self.env.update(RULESTOP_MEMORY=os.path.join(self.top, "no-memory"),
                        CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"))
        out = self.doctor()
        command = re.search(r"Run, in your project: (python3 .*setup\.py\")", out).group(1)
        r = self.sh(command)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Project: set up", self.doctor())

    def test_the_tried_line_does_not_end_on_an_empty_heading(self):
        line = self.tried(self.doctor())
        self.assertIn("refused", line)
        self.assertNotIn("What to do", line)

    def test_the_project_s_own_settings_are_what_is_tried(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            json.dump({"kill": True}, f)
        self.assertIn("no answer", self.tried(self.doctor()))

    def test_it_writes_nothing_and_says_what_it_cannot_see(self):
        before = snapshot(self.top)
        out = self.doctor()
        self.assertEqual(snapshot(self.top), before)
        self.assertIn("cannot see whether the Claude Code session you have open loaded the hooks", out)


if __name__ == "__main__":
    unittest.main()
