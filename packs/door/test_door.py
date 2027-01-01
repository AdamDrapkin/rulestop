"""The door keeper: a new question in QUESTIONS.md runs the person's own command once."""
import json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base, ROOT

NOTIFY = "import sys\nopen(sys.argv[1], 'a', encoding='utf-8').write(repr(sys.argv[2:]) + '\\n')\n"


class Door(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "door")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.out = os.path.join(self.top, "told.txt")
        with open(os.path.join(self.top, "notify.py"), "w") as f:
            f.write(NOTIFY)

    def command(self, value=None):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        if value is None:
            value = '"%s" "%s" "%s"' % tuple(x.replace("\\", "/") for x in (
                sys.executable, os.path.join(self.top, "notify.py"), self.out))
        d["door"]["command"] = value
        with open(path, "w") as f:
            json.dump(d, f)
        self.approve()

    def questions(self, *lines):
        with open(os.path.join(self.p, "QUESTIONS.md"), "w", encoding="utf-8") as f:
            f.write("# Questions\n\nExample: \"Holidays?\"\n\n## Open\n" + "".join(l + "\n" for l in lines)
                    + "\n## Answered\n- Old one? yes\n")

    def answer(self, event="Stop"):
        r = self.run_py("reply_check.py", stdin=json.dumps(
            {"hook_event_name": event, "session_id": "s", "cwd": self.p, "last_assistant_message": "Here."}))
        self.assertEqual(r.returncode, 0, r.stderr)

    def told(self):
        if not os.path.exists(self.out):
            return []
        with open(self.out, encoding="utf-8") as f:
            return f.read().splitlines()

    def test_a_new_question_runs_the_command_once_with_its_words_only(self):
        self.command()
        self.questions("- Do we open on holidays? (yes or no)", "- $(touch gone); print the menu?")
        self.answer("SubagentStop")
        self.assertEqual(self.told(), [])
        self.answer()
        self.assertEqual(self.told(), ["['Do we open on holidays? (yes or no)']", "['$(touch gone); print the menu?']"])
        self.questions("- Do we open on holidays? (yes or no) yes", "- $(touch gone); print the menu?")
        self.answer()                                            # an answer written beside it is not a new question
        self.assertEqual(len(self.told()), 2)
        self.assertFalse(os.path.exists(os.path.join(self.p, "gone")))

    def test_without_a_command_nothing_runs_and_the_list_stays(self):
        self.questions("- Holidays?")
        self.answer()
        self.assertEqual(self.told(), [])
        self.command()                                           # set later: what already waits is told then
        self.answer()
        self.assertEqual(self.told(), ["['Holidays?']"])

    def test_the_agent_cannot_change_the_command(self):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        for tool, ti in (("Write", {"file_path": path, "content": "{}"}),
                         ("Bash", {"command": "echo '{}' > .rulestop/packs.json"})):
            r = self.run_py("guard.py", stdin=json.dumps(
                {"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p, "tool_name": tool, "tool_input": ti}))
            self.assertEqual(r.returncode, 2, tool + r.stdout + r.stderr)

    def test_off_unless_chosen(self):
        with open(os.path.join(ROOT, "packs", "door", "pack.json")) as f:
            self.assertEqual(json.load(f)["settings"]["command"], "")


OPENS = ["open -a Safari page.html", "open -a 'Google Chrome' https://example.invalid", "open https://example.invalid",
         "open report.html", "open -b com.apple.Safari", "xdg-open https://example.invalid", "xdg-open notes.txt",
         "npx playwright test --headed", "npx playwright-cli open x.invalid --headed", "start chrome https://example.invalid",
         "cmd /c start msedge", "cmd /c start https://example.invalid", "google-chrome https://example.invalid",
         "firefox page.html", "'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' https://example.invalid",
         "python3 -c 'p.chromium.launch(headless=False)'", "python3 shot.py", "node shot.js", "Start-Process chrome",
         "cd site && open index.html"]
ORDINARY = ["ls -la", "cat open.html", "open notes.pdf", "open .", "open -a TextEdit notes.txt", "open -e a.md",
            "grep -rn headed src", "grep -rn 'headless: false' src", "echo 'use --headed to watch'",
            "git commit -m 'drop --headed and xdg-open'", "npx playwright test", "npx playwright test --headed=false",
            "google-chrome --headless --screenshot page.html", "firefox --headless -screenshot page.html",
            "python3 quiet.py", "node quiet.js", "npm start", "npm run start", "systemctl start nginx",
            "docker start web", "pip show chrome", "which firefox", "brew info google-chrome", "curl https://example.invalid",
            "python3 -c 'launch(headless=True)'", "start notes.txt", "pkill chrome"]


class Window(Base):
    """No window on the person's screen."""

    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "door", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name, body in (("shot.py", "b = p.chromium.launch(headless=False)\n"), ("quiet.py", "b = launch(headless=True)\n"),
                           ("shot.js", "chromium.launch({ headless: false })\n"), ("quiet.js", "// never headed\nlaunch()\n")):
            self.put(os.path.join(self.p, name), body)

    def switch(self, **values):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["door"].update(dict({"no_window": True}, **values))
        self.put(path, json.dumps(d))

    def test_off_unless_the_person_switches_it_on(self):
        for c in OPENS[:6]:
            self.assertAllowed(self.bash(c))

    def test_a_window_is_refused_with_the_way_that_opens_none(self):
        self.switch()
        for c in OPENS:
            with self.subTest(c):
                r = self.bash(c)
                self.assertRefused(r)
                self.assertIn("headless", r.stderr)

    def test_ordinary_commands_pass(self):
        self.switch()
        for c in ORDINARY:
            with self.subTest(c):
                self.assertAllowed(self.bash(c))

    def test_the_person_allows_what_they_ask_for(self):
        self.switch(may_open=["*.html", "*.txt"])
        for c in ("open report.html", "xdg-open notes.txt", "open -a Safari page.html", "cmd /c start page.html"):
            self.assertAllowed(self.bash(c))
        for c in ("open https://example.invalid", "xdg-open other.pdf", "npx playwright test --headed"):
            self.assertRefused(self.bash(c))

    def test_warn_only_notes(self):
        self.run_py("setup.py", "--pack", "door", "--mode", "warn")
        self.switch()
        self.assertAllowed(self.bash("xdg-open x"))



class TheListAndTheCommand(Base):
    """Lines that were silently not sent."""

    def setUp(self):
        super().setUp()
        self.run_py("setup.py", "--pack", "door")
        self.out, self.flag = os.path.join(self.p, "out"), os.path.join(self.p, "fail")
        self.put("n.py", "import os,sys\nif os.path.exists(%r): sys.exit(1)\nopen(%r,'a').write(sys.argv[1]+chr(10))\n"
                 % (self.flag, self.out))
        self.door_set(command="%s n.py" % sys.executable)

    def door_set(self, **door):
        path = os.path.join(".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["door"].update(door)
        self.put(path, json.dumps(d))
        if door.get("command"):
            subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import lib; "
                            "lib.approve(sys.argv[2])", os.path.join(ROOT, "scripts"), door["command"]],
                           cwd=self.p, env=self.env, check=True)

    def answer(self, body=None):
        if body is not None:
            self.put("QUESTIONS.md", body)
        self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": "s", "cwd": self.p,
                                                       "last_assistant_message": "Here."}))

    def sent(self):
        if not os.path.exists(self.out):
            return []
        with open(self.out, encoding="utf-8") as f:
            return f.read().splitlines()

    def said(self, body):
        self.put("QUESTIONS.md", body)
        return self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": "s",
                                                             "cwd": self.p, "last_assistant_message": "Here."})).stdout

    def test_a_new_question_that_begins_like_a_removed_one_is_sent(self):
        self.answer("## Open\n- Refund\n- Pay the rent?\n")
        self.answer("## Open\n")
        self.answer("## Open\n- Refund for May?\n- Pay the rent? And the water?\n")
        self.assertIn("Refund for May?", self.sent())
        self.assertIn("Pay the rent? And the water?", self.sent())

    def test_a_question_changed_in_place_is_sent_and_an_answer_is_not(self):
        self.answer("## Open\n- Refund\n- Pay the rent?\n- Call Ann?\n")
        self.answer("## Open\n- Refund for May?\n- Pay the rent? yes\n- Call Ann? Or write?\n")
        self.answer("## Open\n- Refund for May?\n- Pay the rent? yes on Friday\n- Call Ann? Or write?\n")
        self.assertEqual(["Refund", "Pay the rent?", "Call Ann?", "Refund for May?", "Call Ann? Or write?"], self.sent())

    def test_a_heading_about_open_that_is_not_read_is_said(self):
        for body in ("## Open - money\n- a?\n", "## Open items\n- b?\n", "**Open**\n- c?\n",
                     "## Open\n- d?\n## Open items\n- e?\n", "##Open\n- h?\n", "###Open questions\n- i?\n"):
            self.assertIn("is not read", self.said(body), body)
        self.assertNotIn("is not read", self.said("## Open\n### Open items\n- f?\n## Done\n- g\n"))

    def test_a_failed_notice_is_sent_again(self):
        open(self.flag, "w").close()
        self.answer("## Open\n- Pay the rent?\n")
        os.remove(self.flag)
        self.answer()
        self.answer()
        self.assertEqual(["Pay the rent?"], self.sent())

    def test_headings_that_a_person_writes(self):
        for k, body in enumerate(("## Open:\n- q%d?\n", "## Open (1)\n- q%d?\n", "## Open questions\n- q%d?\n",
                                  "\ufeff## Open\n- q%d?\n", "## Open\n### Money\n- q%d?\n", "## Open\n#12 x\n- q%d?\n",
                                  "## Open\n- q%d?\n## Done\n- not this\n")):
            self.answer(body % k)
            self.assertIn("q%d?" % k, self.sent(), body)
        self.assertNotIn("not this", self.sent())

    def test_a_visible_browser_is_kept_out(self):
        self.door_set(no_window=True)
        for cmd in ("python3 -m webbrowser https://example.invalid", "chromium --headless=false https://example.invalid",
                    "google-chrome --headless=0 https://example.invalid", "open -na 'Google Chrome' --args --incognito",
                    "$BROWSER https://example.invalid", "gnome-open https://example.invalid", "firefox-esr a.html",
                    "powershell -c Start-Process https://example.invalid",
                    "python3 -c 'import webbrowser; webbrowser.open(\"https://example.invalid\")'"):
            r = self.run_py("guard.py", "--event", "pre", stdin=json.dumps({
                "hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p, "tool_name": "Bash",
                "tool_input": {"command": cmd}}))
            self.assertIn("door/window", r.stdout, cmd)

if __name__ == "__main__":
    unittest.main()
# rulestop: whole
