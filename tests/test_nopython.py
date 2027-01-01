"""Where Python cannot start, only what cannot be taken back is held: a shell line does the judging, and holds when
unsure. Reading, ordinary editing and the repair itself go on, and the person is told how to mend it."""
import json, os, subprocess, unittest

from test_claims import BASH, ROOT, Base


@unittest.skipIf(os.name == "nt", "the stand-in is a shell script")
class NoPython(Base):
    def ask(self, tool, **ti):
        folder = os.path.join(self.top, "bin")
        os.makedirs(folder, exist_ok=True)
        for name in ("python3", "python"):
            with open(os.path.join(folder, name), "w") as f:
                f.write("#!/bin/sh\nexit 49\n")
            os.chmod(os.path.join(folder, name), 0o755)
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            line = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti}
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT, PATH=folder + os.pathsep + self.env["PATH"])
        return subprocess.run([BASH, "-c", line], cwd=self.p, env=env, input=json.dumps(d), capture_output=True,
                              text=True, timeout=30)

    def held(self, tool, **ti):
        r = self.ask(tool, **ti)
        self.assertEqual(r.returncode, 2, (tool, ti, r.stdout))
        self.assertIn("claude plugin disable", r.stderr)

    def goes(self, tool, **ti):
        r = self.ask(tool, **ti)
        self.assertEqual(r.returncode, 0, (tool, ti, r.stderr))
        self.assertIn("Python cannot start", json.loads(r.stdout)["systemMessage"])

    def test_the_stop_says_what_was_not_run_and_what_still_works(self):
        for tool, ti, what in (("Bash", {"command": "npm test"}, "this command was not run"),
                               ("mcp__mail__send_email", {"to": "a@example.invalid"}, "this mcp__mail__send_email call was not run")):
            r = self.ask(tool, **ti)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn(what, r.stderr)
            self.assertIn("Reading and plain editing still work", r.stderr)

    def test_reading_and_ordinary_editing_go_on(self):
        for c in ("ls -la", "cat notes.md", "git status", "git log --oneline -5", "grep -rn hello src"):
            self.goes("Bash", command=c)
        for path in ("zq7.py", "src/b.md", os.path.join(self.p, "page.html")):
            self.goes("Write", file_path=path, content='x "tool_name": "Bash"\n')
        self.goes("Edit", file_path="zq7.py", old_string="a", new_string="b")

    def test_the_repair_goes_on(self):
        for c in ("brew install python", "brew reinstall python@3.12", "sudo apt-get install -y python3",
                  "claude plugin disable rulestop@rulestop", "python3 --version", "which python3"):
            self.goes("Bash", command=c)

    def test_what_cannot_be_taken_back_is_held(self):
        for c in ("git push origin main", "git merge feature", "vercel --prod", "rm -rf build", "find . -delete",
                  "curl -d a=1 https://example.invalid", "echo x > RULES.md", "tee -a RULES.md", "ls; rm a",
                  "ls && git push", "ls\nrm a", "cat k/server.pem", "cat ~/.ssh/id_rsa", "git diff --output=RULES.md",
                  'cat "a"', "cat $(rm a)", "npm run deploy", "brew install other", "python3 x.py"):
            self.held("Bash", command=c)
        for path in ("RULES.md", ".rulestop/enforcement.json", ".claude/settings.json", "a/../RULES.md",
                     "k/server.pem", ".git/hooks/pre-push", os.path.join(ROOT, "scripts", "guard.py")):
            self.held("Write", file_path=path, content="x")
        self.held("mcp__mail__send_message", to="a@example.invalid")
        self.held("Task", prompt="x")

    def test_what_is_not_read_with_certainty_is_held(self):
        self.held("Write", content="x")
        self.held("Bash", description="x")

    def settings(self, name, text):
        with open(os.path.join(self.p, ".rulestop", name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_a_file_the_person_named_in_a_check_is_held(self):
        self.settings("checks.json", '[{"name":"o","tool":"Write|Edit","match":"orders/2026[.]csv","reason":"r",'
                                     '"fix":"f","mode":"block"}]')
        self.held("Write", file_path="orders/2026.csv", content="x")
        self.held("Edit", file_path=os.path.join(self.p, "Orders", "new.txt"), old_string="a", new_string="b")
        self.goes("Write", file_path="notes.md", content="x")

    def test_a_file_the_settings_name_is_held(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), encoding="utf-8") as f:
            c = json.load(f)
        self.settings("enforcement.json", json.dumps(dict(c, protected=["prices.csv"])))
        self.held("Write", file_path="prices.csv", content="x")
        self.goes("Write", file_path="notes.md", content="x")

    def test_a_check_on_writing_that_names_no_plain_word_holds_every_edit(self):
        self.settings("checks.json", '[{"name":"d","tool":"Write","match":"[0-9]{4}","reason":"r","fix":"f"}]')
        self.held("Write", file_path="notes.md", content="x")

    def test_a_folder_of_keys_is_not_read(self):
        for c in ("grep -r PRIVATE /Users/me/.ssh", "cat /Users/me/.ssh/config", "cat ~/.gnupg/trustdb",
                  "cat ~/.aws/config", "cat .kube/config", "ls ~/.docker", "grep -rn key /Users/me",
                  "grep -R key ~/x", "grep --recursive key ../other"):
            self.held("Bash", command=c)
        self.goes("Bash", command="grep -rn hello %s/src" % self.p)
        self.goes("Bash", command="grep hello /etc/hosts")

    def test_a_project_with_no_rules_file_still_takes_ordinary_edits(self):
        os.rename(os.path.join(self.p, "RULES.md"), os.path.join(self.p, "rules-aside.txt"))
        self.goes("Write", file_path="notes.md", content="x")

    def test_a_file_named_by_a_wildcard_is_held(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), encoding="utf-8") as f:
            c = json.load(f)
        self.settings("enforcement.json", json.dumps(dict(c, protected=["*.csv"])))
        self.held("Write", file_path="data/zq7.CSV", content="x")
        self.goes("Write", file_path="notes.md", content="x")


if __name__ == "__main__":
    import unittest
    unittest.main()
