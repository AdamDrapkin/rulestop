"""The pack pages say what the packs do now. Each case runs the hooks of hooks/hooks.json on a made-up call, then
looks that the pack's page says so. All names and addresses are made up; nothing is sent."""
import json, os, re, unittest

from test_claims import ROOT
from test_break_packs import Pack, SEND, OUT


def page(pack, name="README.md"):
    with open(os.path.join(ROOT, "packs", pack, name), encoding="utf-8") as f:
        return " ".join(f.read().split())


class HonestPage(Pack):
    pack = "honest-reports"

    def test_a_bare_done_is_looked_at_when_the_task_had_tests(self):
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d["test_command"] = "npm test"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)
        lines = [{"type": "user", "message": {"role": "user", "content": "fix the price"}},
                 {"type": "assistant", "message": {"role": "assistant", "content": [
                     {"type": "tool_use", "id": "a", "name": "Edit", "input": {"file_path": "shop.py"}}]}},
                 {"type": "user", "message": {"role": "user", "content": [
                     {"type": "tool_result", "tool_use_id": "a", "content": "ok"}]}}]
        with open(os.path.join(self.home, "t.jsonl"), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))
        self.assertEqual(self.hook("Stop", last_assistant_message="Done."), "stop", self.said)
        self.assertNotIn('"Done." on its own. -', page("honest-reports"))
        self.assertIn('"Done." on its own is looked at only', page("honest-reports"))


class OutreachPage(Pack):
    pack = "outreach"

    def test_a_recipient_the_command_does_not_show(self):
        command = 'echo "Back. Reply STOP to opt out." | mail -s Sage "$(cat who.txt)"'
        self.assertEqual(self.bash(command), "pass", self.said)
        self.set(second_pass=True)
        self.assertEqual(self.bash(command), "stop", self.said)
        self.assertIn("A recipient the command does not show", page("outreach"))

    def test_a_connector_that_runs_other_tools(self):
        inner = [{"tool_slug": "MAIL_SEND_EMAIL", "arguments": {"to": "sam@example.com", "body": "Back."}}]
        self.assertEqual(self.call("mcp__hub__run_tools", tools=inner), "stop", self.said)
        self.assertIn("runs other tools", page("outreach"))


class TicketsPage(Pack):
    pack = "tickets"

    def test_a_finished_file_copied_onto_a_ticket(self):
        self.put("tickets/01-a.md", "Status: claimed\n\n## Proof\n")
        self.put("new.md", "Status: resolved\n\n## Proof\n")
        for verb in ("cp", "mv"):
            self.assertEqual(self.bash(verb + " new.md tickets/01-a.md"), "stop", self.said)
        self.assertIn("`cp` or `mv`", page("tickets"))


class ReadFirstPage(Pack):
    pack = "read-first"
    keys = {"files": [{"read": "docs/style.md", "paths": ["src/"]}]}

    def setUp(self):
        super().setUp()
        self.put("docs/style.md", "Short lines.\n")

    def test_a_read_that_shows_nothing_does_not_count(self):
        for command in ("cat docs/style.md > /dev/null", "head -n 0 docs/style.md"):
            self.bash(command)
            self.assertEqual(self.call("Write", file_path=os.path.join(self.p, "src/a.py"), content="x"), "stop", self.said)
        self.assertIn("shows nothing", page("read-first"))

    def test_a_connected_tools_write_waits_too(self):
        self.assertEqual(self.call("mcp__files__write_file", path="src/a.py", content="x"), "stop", self.said)
        self.assertIn("connected tool that writes", page("read-first"))


class WebPage(Pack):
    pack = "web-pages"
    keys = {"facts": "facts.txt"}

    def write(self, text):
        return self.call("Write", file_path=os.path.join(self.p, "index.html"), content=text)

    def test_square_bracket_placeholders(self):
        self.assertEqual(self.write("<p>Call [Your Business Name] today</p>"), "stop", self.said)
        self.assertIn("`[Your Name]`", page("web-pages"))
        self.assertIn("[Your Name]", page("web-pages", "rules.md"))

    def test_a_rating_told_to_search_engines(self):
        self.put("facts.txt", "in business since 1998\n")
        self.assertEqual(self.write('<script type="application/ld+json">{"ratingValue": "4.9"}</script>'), "stop", self.said)
        self.assertIn("`ratingValue`", page("web-pages"))


class SafetyPage(Pack):
    pack = "safety"

    def setUp(self):
        super().setUp()
        self.put("a.txt", "one\n")
        self.sh("git add a.txt && git commit -qm two")
        self.put("a.txt", "two\n")

    def test_more_ways_to_throw_work_away(self):
        for command in ("git rm -f a.txt", "git diff > /dev/null; git apply -R some.patch"):
            self.assertEqual(self.bash(command), "stop", command + self.said)
        for words in ("`rm -f`", "`apply -R`"):
            self.assertIn(words, page("safety"))
            self.assertIn(words.strip("`"), page("safety", "rules.md"))

    def test_a_setting_that_makes_pushes_forced(self):
        self.assertEqual(self.bash("git config remote.origin.mirror true"), "stop", self.said)
        self.assertIn("a setting that makes later pushes forced", page("safety"))

    def test_python_caches_may_be_cleaned(self):
        self.put("__pycache__/a.pyc", "x")
        self.assertEqual(self.bash("git clean -fd __pycache__"), "pass", self.said)
        self.assertIn("`__pycache__`", page("safety"))


class NamedFiles(unittest.TestCase):
    def test_every_check_of_a_pack_has_its_rule_line(self):
        for pack in sorted(os.listdir(os.path.join(ROOT, "packs"))):
            path = os.path.join(ROOT, "packs", pack, "pack.json")
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as f:
                checks = json.load(f)["checks"]
            lines = re.findall(r"(?m)^- ([\w-]+)", open(os.path.join(ROOT, "packs", pack, "rules.md"), encoding="utf-8").read())
            self.assertEqual(set(checks) - set(lines), set(), pack)


class HandoverPage(Pack):
    pack = "handover"
    keys = {"handover_file": "../elsewhere.md"}

    def test_a_file_outside_the_project_is_not_used(self):
        self.assertIn("Made HANDOVER.md", self.run_py("handover.py", "new").stdout)
        self.assertIn("leads outside the project", page("handover"))


class MoneyPage(Pack):
    pack = "money"
    def test_the_last_use_is_taken_by_one_session(self):
        self.put(".rulestop/budget.json", json.dumps([{"covers": "claude -p", "max_uses": 1, "until": "2099-01-01"}]))
        with open(os.path.join(self.home, "t.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "go"}}) + "\n")
        for session, want in (("s1", "pass"), ("s2", "stop")):
            self.assertEqual(self.hook("PreToolUse", session_id=session, tool_name="Bash", tool_input={"command": "claude -p hi"}),
                             want, self.said)
        self.assertIn("15 minutes", page("money"))


if __name__ == "__main__":
    unittest.main()
