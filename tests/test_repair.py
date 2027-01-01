"""Faults two readers found by trying the page against the code. Commands here are text given to the check."""
import json, os, subprocess, unittest

from test_claims import Base


class PackFirst(Base):
    setup_rules = False

    def gate(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json")) as f:
            return json.load(f)["gate"]

    def test_setup_after_a_pack_asks_for_the_reasons(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        self.assertEqual(self.gate(), [])
        out = self.run_py("setup.py", "--test-command", "true").stdout
        self.assertEqual(self.gate(), ["merge", "push", "deploy"])
        self.assertIn("need a logged reason", out)
        self.assertRefused(self.bash("git push"), "reason")

    def test_one_turned_off_by_hand_stays_off_and_setup_says_so(self):
        self.run_py("setup.py")
        self.config(gate=["merge"])
        out = self.run_py("setup.py").stdout
        self.assertEqual(self.gate(), ["merge"])
        self.assertIn("No logged reason is asked for: push, deploy", out)

    def test_changed_by_hand_after_a_pack_is_kept(self):
        self.run_py("setup.py", "--pack", "safety")
        self.config(gate=["push"])
        out = self.run_py("setup.py").stdout
        self.assertEqual(self.gate(), ["push"])
        self.assertIn("No logged reason is asked for: merge, deploy", out)
        self.config(gate=[])
        self.run_py("setup.py")
        self.assertEqual(self.gate(), [])


class OtherShellTools(Base):
    def test_the_hook_is_called_for_them(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]
        for name in ("PowerShell", "Monitor"):
            self.assertRegex(name, "^(%s)$" % hooks["PreToolUse"][0]["matcher"])

    def test_a_push_merge_or_deploy_is_refused_as_in_bash(self):
        for tool in ("PowerShell", "Monitor"):
            for cmd, word in (("git push", "Push"), ("git merge feature", "Merge"), ("vercel deploy --prod", "Deploy")):
                with self.subTest(tool=tool, cmd=cmd):
                    self.assertRefused(self.hook(tool, {"command": cmd}), word)
            self.assertAllowed(self.hook(tool, {"command": "git status"}))

    def test_a_protected_file_is_refused(self):
        self.assertRefused(self.hook("Monitor", {"command": "echo x > .rulestop/enforcement.json"}), "Change")
        for cmd in ("Set-Content .rulestop\\enforcement.json '{}'", "Remove-Item .rulestop\\checks.json",
                    "echo x > .\\.rulestop\\enforcement.json"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.hook("PowerShell", {"command": cmd}), "Change")

    def test_a_watch_of_a_web_address_passes(self):
        self.assertAllowed(self.hook("Monitor", {"ws": {"url": "wss://example.invalid/feed"}}))


class Passwords(Base):
    WORD = "made" + "up-word-91"          # made up, and split so no scanner takes it for a real one

    def test_the_common_forms_are_not_written_down(self):
        w = self.WORD
        forms = ("curl -u admin:%s https://example.invalid", "curl --user 'admin:%s' https://example.invalid",
                 "curl -sS -uadmin:%s https://example.invalid", "mysql -p%s -h db", "mysqldump -u root -p'%s' shop",
                 "echo %s | docker login -u me --password-stdin", "printf '%%s' '%s' | sudo docker login registry.invalid",
                 "docker login -u me -p %s")
        for form in forms:
            self.bash(form % w + " && git push")
        written = self.sh("cat .rulestop/log/*.jsonl").stdout
        self.assertEqual(written.count("Push stopped"), 2 * len(forms))
        self.assertNotIn(w, written)
        self.assertNotIn(w, self.run_py("report.py").stdout)

    def test_ordinary_words_are_left(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
        import lib
        for cmd in ("mkdir -p build/out", "mysql -u root -p shop", "curl -u admin https://example.invalid",
                    "echo done | tee notes.md", "ssh -p 22 host", "docker run -p 80:80 web"):
            self.assertEqual(lib.mask(cmd), cmd)


class RecipientsStayLocal(Base):
    def ignored(self):
        self.sh("touch .rulestop/outreach-log.tsv .rulestop/do-not-contact.txt")
        listed = self.sh("git add -A -n").stdout
        self.assertNotIn("outreach-log.tsv", listed)
        self.assertNotIn("do-not-contact.txt", listed)

    def file(self):
        return os.path.join(self.p, ".rulestop", ".gitignore")

    def test_ignored_from_setup_on(self):
        self.ignored()

    def test_a_project_already_set_up_gets_the_lines_and_keeps_its_own(self):
        with open(self.file(), "w") as f:
            f.write("log/\nmine.txt")
        self.run_py("setup.py", "--pack", "outreach")
        self.ignored()
        with open(self.file()) as f:
            self.assertEqual(f.read(), "log/\nmine.txt\noutreach-log.tsv\ndo-not-contact.txt\nknown-contacts.txt\n")

    def test_the_first_message_adds_them_when_setup_was_not_run_again(self):
        self.run_py("setup.py", "--pack", "outreach")
        with open(self.file(), "w") as f:
            f.write("log/\n")
        self.hook("mcp__mail__send_message", {"to": "a@example.invalid", "body": "Hello. Reply STOP to opt out."})
        self.ignored()


class ConnectedDeploy(Base):
    NAMES = ("mcp__vercel__deploy_to_vercel", "mcp__site__publish_page", "mcp__netlify__create_deployment",
             "mcp__host__deploySite", "mcp__host__trigger_deploy")

    def test_a_tool_that_deploys_or_publishes_needs_a_logged_reason(self):
        for name in self.NAMES:
            with self.subTest(name=name):
                self.assertRefused(self.hook(name, {"id": "1"}), "Deploy stopped")
        r = self.sh("sh '%s' deploy 'the work is ready'" % os.path.join(os.path.dirname(__file__), "..", "scripts", "gate.sh"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertAllowed(self.hook(self.NAMES[0], {"id": "1"}))
        self.assertRefused(self.hook(self.NAMES[0], {"id": "1"}), "Deploy stopped")      # one reason, one action

    def test_tools_that_read_or_list_are_not_stopped(self):
        for name in ("list_deployments", "get_deployment", "get_deployment_build_logs", "search_published_pages",
                     "deployment_status", "get_publish_status", "read_deploy_log"):
            with self.subTest(name=name):
                self.assertAllowed(self.hook("mcp__vercel__" + name, {"id": "1"}))


if __name__ == "__main__":
    unittest.main()
