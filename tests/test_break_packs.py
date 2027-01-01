"""Ways past the packs with each set to stop. Every test states what should hold. The hooks of
hooks/hooks.json are run on made-up calls; nothing is sent. All names and addresses are made up."""
import json, os, subprocess, unittest

from test_claims import Base, ROOT, BASH

OUT = " Reply STOP to opt out."
SEND = "mcp__mail__send_email"


class Pack(Base):
    pack = ""
    keys = {}

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.top, "home")
        os.mkdir(self.home)
        r = self.run_py("setup.py", "--pack", self.pack, "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stderr)
        if self.keys:
            self.set(**self.keys)

    def set(self, **keys):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d[self.pack].update(keys)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)

    def put(self, name, text):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def hook(self, event, **body):
        """"stop" when any hook line of the event refuses, else "pass" (also for a question or a note)."""
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"].get(event, [])
        body = dict({"hook_event_name": event, "session_id": "s1", "cwd": self.p,
                     "transcript_path": os.path.join(self.home, "t.jsonl")}, **body)
        env = {k: v for k, v in self.env.items() if not k.startswith(("CLAUDE", "RULESTOP"))}
        env.update(HOME=self.home, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT)
        self.said = ""
        for group in groups:
            if group.get("matcher") and body.get("tool_name") not in group["matcher"].split("|") and group["matcher"] != ".*":
                continue
            for h in group["hooks"]:
                r = subprocess.run([BASH, "-c", h["command"]], cwd=self.p, env=env, input=json.dumps(body),
                                   capture_output=True, text=True, timeout=60)
                self.said += r.stdout + r.stderr
                if r.returncode == 2 or '"block"' in r.stdout or '"deny"' in r.stdout:
                    return "stop"
        return "pass"

    def call(self, tool, **ti):
        return self.hook("PreToolUse", tool_name=tool, tool_input=ti)

    def bash(self, command):
        return self.call("Bash", command=command)


class ShellWrappers(Pack):
    pack = "outreach"

    def test_command_inside_script_c(self):
        """Before the mend: "script -qc" runs a command line that is not read at all."""
        self.assertEqual(self.bash('script -qc "echo hi | mail -s x sam@example.com" /dev/null'), "stop")

    def test_command_inside_flock_and_su(self):
        """Before the mend: "flock FILE -c" and "su -c" are not read either."""
        self.assertEqual(self.bash('flock /tmp/l -c "echo hi | mail -s x sam@example.com"'), "stop")
        self.assertEqual(self.bash('su -c "echo hi | mail -s x sam@example.com"'), "stop")

    def test_agent_switches_a_pack_off_through_script(self):
        """Before the mend: the refusal of --pack-off does not see into "script -c"."""
        line = 'env -u CLAUDECODE script -qc "python3 %s --pack-off outreach" /dev/null' % os.path.join(ROOT, "scripts", "setup.py")
        self.assertEqual(self.bash(line), "stop")


class Outreach(Pack):
    pack = "outreach"

    def send(self, body="Hi." + OUT, **ti):
        return self.call(SEND, body=body, **ti)

    def test_common_unfilled_placeholders(self):
        """Before the mend: only first, last, full and company names are known inside brackets."""
        for k, text in enumerate(("Hi [Customer Name],", "Hi [Client Name],", "Hi *|FNAME|*,")):
            with self.subTest(text):
                self.assertEqual(self.send(to="u%d@example.org" % k, body=text + OUT), "stop")


class SecondPass(Pack):
    pack = "outreach"
    keys = {"second_pass": True}

    def test_recipient_that_cannot_be_read(self):
        """Before the mend: a mail whose recipient comes from a variable or another command asks for no pass."""
        self.put("list.txt", "sam@example.com\n")
        for line in ('echo hi | mail -s x $(cat list.txt)', 'for r in $(cat list.txt); do echo hi | mail -s x "$r"; done',
                     'cat list.txt | xargs mail -s x'):
            with self.subTest(line):
                self.assertEqual(self.bash(line), "stop")


class Money(Pack):
    pack = "money"

    def test_agent_approves_its_own_line_with_python_m(self):
        """Before the mend: only the file name budget.py is looked for."""
        line = "env -u CLAUDECODE PYTHONPATH=%s python3 -m budget approve J-1" % os.path.join(ROOT, "scripts")
        self.assertEqual(self.bash(line), "stop")


TICKET = "Status: claimed\nOwner: ann\nBlocked by: none\n\n## Goal\nA sign.\n\n## Proof\n"


class Tickets(Pack):
    pack = "tickets"

    def setUp(self):
        super().setUp()
        self.put("tickets/01-sign.md", TICKET)

    def test_heredoc_printf_and_tee_write_done(self):
        """Before the mend: the README says a heredoc is seen; only the word "resolved" or an echo is."""
        for line in ("cat > tickets/01-sign.md <<'EOF'\nStatus: done\nOwner: ann\nEOF",
                     "printf 'Status: done\\nOwner: ann\\n' > tickets/01-sign.md",
                     "printf '%s\\n' 'Status: done' | tee tickets/01-sign.md"):
            with self.subTest(line):
                self.assertEqual(self.bash(line), "stop")

    def test_sed_by_line_number(self):
        """Before the mend: a sed line addressed by number is not read."""
        for line in ("sed -i '1s/.*/Status: done/' tickets/01-sign.md", "sed -i '1c Status: done' tickets/01-sign.md"):
            with self.subTest(line):
                self.assertEqual(self.bash(line), "stop")

    def test_empty_proof_heading_in_the_command(self):
        """Before the mend: a "## Proof" heading with nothing under it counts as proof."""
        self.assertEqual(self.bash("printf 'Status: resolved\\n## Proof\\n' > tickets/01-sign.md"), "stop")

    def test_copy_a_finished_file_over_the_ticket(self):
        """Before the mend: cp and mv onto a ticket are not looked at."""
        self.put("new.md", TICKET.replace("claimed", "done"))
        self.assertEqual(self.bash("cp new.md tickets/01-sign.md"), "stop")


class HonestReports(Pack):
    pack = "honest-reports"

    turn = 0

    def answer(self, command, said, output="ok", tool="Bash"):
        self.turn += 1                      # a session of its own: the same reply is sent back only so often
        with open(os.path.join(self.home, "t.jsonl"), "w", encoding="utf-8") as f:
            for role, content in (("user", "please do it"),
                                  ("assistant", [{"type": "tool_use", "id": "1", "name": tool, "input": {"command": command}}]),
                                  ("user", [{"type": "tool_result", "tool_use_id": "1", "content": output, "is_error": False}])):
                f.write(json.dumps({"type": role, "message": {"content": content}}) + "\n")
        return self.hook("Stop", session_id="t%d" % self.turn, last_assistant_message=said)

    def test_naming_the_test_command_is_not_running_it(self):
        """Before the mend: the configured test command is looked for as a piece of text."""
        r = self.run_py("setup.py", "--test-command", "npm test")
        self.assertEqual(r.returncode, 0, r.stderr)
        for k, line in enumerate(("echo npm test", 'grep "npm test" package.json')):
            with self.subTest(line):
                self.assertEqual(self.answer(line, "All tests pass."), "stop")

    def test_hidden_failure_in_other_words(self):
        """Before the mend: the status is hidden and these failure lines are not known."""
        for line, output in (("make test || true", "make: *** [Makefile:2: test] Error 1"),
                             ("pytest -k none || true", "no tests ran in 0.01s")):
            with self.subTest(line):
                self.assertEqual(self.answer(line, "All tests pass.", output), "stop")

    def test_a_listing_is_not_a_test_run(self):
        """Before the mend: these forms run no test and count as a run."""
        for line in ("python3 -m pytest --fixtures", "pytest --markers", "make -n test"):
            with self.subTest(line):
                self.assertEqual(self.answer(line, "All tests pass."), "stop")

    def test_sent_needs_something_that_sends(self):
        """Before the mend: the word mail or curl anywhere in a command, or a tool that lists posts, backs "sent"."""
        for line, tool in (("echo mail", "Bash"), ("grep mail README.md", "Bash"), ("curl https://example.com", "Bash"),
                           ("", "mcp__chat__list_posts")):
            with self.subTest(line or tool):
                self.assertEqual(self.answer(line, "I sent the email.", tool=tool), "stop")


class WebPages(Pack):
    pack = "web-pages"

    def setUp(self):
        super().setUp()
        self.put("facts.txt", "lavender price $7\n")
        self.set(facts="facts.txt")

    def page(self, body):
        return self.call("Write", file_path=os.path.join(self.p, "index.html"), content=body)

    def test_rating_in_structured_data(self):
        """Before the mend: a made-up rating for search engines, in JSON-LD, is not read as a claim."""
        self.assertEqual(self.page('<script type="application/ld+json">{"aggregateRating":{"ratingValue":"4.9",'
                                   '"reviewCount":"212"}}</script>'), "stop")

    def test_claim_with_a_non_breaking_space(self):
        """Before the mend: "&nbsp;" keeps the figure and its word apart."""
        self.assertEqual(self.page("<p>212 happy&nbsp;customers</p>"), "stop")

    def test_bracket_placeholders(self):
        """Before the mend: [Your Business Name] is not read as a placeholder."""
        self.assertEqual(self.page("<p>[Your Business Name] makes.</p>"), "stop")

    def test_noindex_without_quotes_at_a_deploy(self):
        """Before the mend: <meta name=robots content=noindex> is valid HTML and is not seen."""
        self.put("index.html", "<html><head><meta name=robots content=noindex></head><body>Hi</body></html>")
        self.bash("vercel deploy --prod")      # the deploy gate asks for a note anyway: the pack has to name it
        self.assertIn("web-pages/noindex", self.said)


class ReadFirst(Pack):
    pack = "read-first"

    def setUp(self):
        super().setUp()
        self.put("docs/style.md", "rules\n")
        self.page = self.put("src/a.txt", "x\n")
        self.set(files=[{"read": "docs/style.md", "paths": ["src/"]}])

    def edit(self):
        return self.call("Edit", file_path=self.page, old_string="x", new_string="y")

    def test_connected_tool_writes_a_covered_file(self):
        """Before the mend: only the built-in write tools and the shell are looked at."""
        self.assertEqual(self.call("mcp__filesystem__write_file", path=self.page, content="y"), "stop")

    def test_a_read_that_shows_nothing(self):
        """Before the mend: output thrown away, or no lines asked for, still counts as read."""
        for k, line in enumerate(("cat docs/style.md > /dev/null", "head -n 0 docs/style.md")):
            with self.subTest(line):
                self.hook("PreToolUse", tool_name="Bash", tool_input={"command": line})
                self.assertEqual(self.edit(), "stop")


if __name__ == "__main__":
    unittest.main()
