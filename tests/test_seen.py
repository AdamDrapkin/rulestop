"""What was refused twice or more, told to the agent at a start. Every project here is made up."""
import datetime, json, os, shutil, subprocess, sys, time

from test_claims import BASH, ROOT, Base, S

PUSH = "git push origin main"
KEY = "AKIA" + "Q7RSTUVWXYZ23456"          # made up, in the shape of an access key id


class Seen(Base):
    def lines(self):
        r = self.run_py("seen.py")
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return r.stdout.strip().split("\n") if r.stdout.strip() else []

    def refuse(self, cmd=PUSH, times=1):
        for _ in range(times):
            time.sleep(1.05)          # the log keeps whole seconds; one action's two findings count once
            self.assertRefused(self.bash(cmd))

    def entry(self, days=0, raw=None, **change):
        when = datetime.datetime.now().astimezone() - datetime.timedelta(days=days)
        e = dict({"time": when.isoformat(timespec="seconds"), "group": "gate", "result": "block", "text": "x",
                  "tried": "y%f" % days, "why": "z"}, **change)
        path = os.path.join(self.p, ".rulestop", "log", when.strftime("%Y-%m-%d") + ".jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write((json.dumps(e) if raw is None else raw) + "\n")


class List(Seen):
    def test_twice_is_told_and_once_is_not(self):
        self.refuse()
        self.assertEqual(self.lines(), [])
        self.refuse()
        out = self.lines()
        self.assertEqual(len(out), 1, out)
        self.assertIn("gate", out[0])
        self.assertIn("2 times", out[0])
        self.assertIn("gate.sh", out[0])

    def test_no_word_of_the_command(self):
        self.run_py("setup.py", "--pack", "safety")
        self.refuse("git push --force origin " + KEY, 2)
        self.refuse("rm -rf /made/up/%s" % KEY, 2)
        out = "\n".join(self.lines())
        self.assertTrue(out)
        for word in (KEY, KEY[4:], "/made/up", "origin"):
            self.assertNotIn(word, out)

    def test_three_lines_at_most_the_most_repeated_first_each_short(self):
        for group, n in (("gate", 3), ("protect", 5), ("rules-rows", 2), ("attachment", 4)):
            for k in range(n):
                self.entry(tried="%s%d" % (group, k), group=group)
        out = self.lines()
        self.assertEqual(len(out), 3, out)
        self.assertEqual([("protect" in out[0]), ("attachment" in out[1]), ("gate" in out[2])], [True] * 3, out)
        self.assertTrue(all(len(l) < 200 for l in out), out)

    def test_every_check_has_advice_and_it_is_short(self):
        sys.path.insert(0, S)
        import packs, seen
        for name in packs.names():
            for check in packs.meta(name)["checks"]:
                self.assertIn("%s/%s" % (name, check), seen.WAYS)
        for key in seen.WAYS:
            self.assertLess(len(seen.line(key, 999, seen.WAYS[key])), 200, key)

    def test_a_quiet_week_takes_it_off(self):
        self.entry(days=10)
        self.entry(days=9)
        self.assertEqual(self.lines(), [])
        self.entry(days=1)                       # back after a gap of a week: once again
        self.assertEqual(self.lines(), [])
        self.entry(days=0)
        self.assertIn("2 times", self.lines()[0])

    def test_off_or_only_noting_is_not_told(self):
        self.refuse(times=2)
        for value in ("watch", "off"):
            self.config(groups={"gate": value})
            self.assertEqual(self.lines(), [], value)
        self.config(groups={"gate": "block"}, kill=True)
        self.assertEqual(self.lines(), [])

    def test_a_note_is_not_a_refusal(self):
        for k in range(3):
            self.entry(result="would-block", tried=str(k))
        self.assertEqual(self.lines(), [])

    def test_a_pack_that_is_off(self):
        self.run_py("setup.py", "--pack", "safety")
        self.refuse("git push --force origin main", 2)
        self.assertIn("safety/force-push", "\n".join(self.lines()))
        self.run_py("setup.py", "--pack", "safety", "--mode", "warn")
        self.assertNotIn("safety/", "\n".join(self.lines()))

    def test_the_persons_own_check_says_its_own_fix(self):
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), json.dumps(
            [{"name": "no-curl", "match": "curl", "reason": "no.", "fix": "Ask for the file.", "mode": "block"}]))
        self.refuse("curl http://made.example/" + KEY, 2)
        out = "\n".join(self.lines())
        self.assertIn("no-curl", out)
        self.assertIn("Ask for the file.", out)
        self.assertNotIn(KEY, out)

    def test_broken_lines_and_no_log(self):
        self.assertEqual(self.lines(), [])
        for raw in ("{not json", "[1]", "null", '"s"', '{"result": "block"}', "\udcff".encode("utf-8", "replace").decode()):
            self.entry(raw=raw)
        self.entry(tried="a", time="not a time")
        self.entry(tried="b", group=["x"])
        self.assertEqual(self.lines(), [])
        self.entry(tried="c")
        self.entry(tried="d")
        self.assertEqual(len(self.lines()), 1)

    def test_only_the_newest_part_of_a_long_log_is_read(self):
        self.entry(tried="old1")
        self.entry(tried="old2")
        self.entry(raw="x" * 400000)
        self.assertEqual(self.lines(), [])
        self.entry(tried="new1")
        self.entry(tried="new2")
        self.assertIn("2 times", self.lines()[0])


class AtStart(Seen):
    """The commands in hooks/hooks.json, run as Claude Code would run them."""

    def pythons(self, source="startup"):
        """(how often the start lines called python3, what was said)"""
        shim = os.path.join(self.top, "shim")
        count = os.path.join(self.top, "count")
        os.makedirs(shim, exist_ok=True)
        self.put(os.path.join(shim, "python3"), '#!/bin/sh\n[ "$1 $2" = "-BEsS -c" ] || echo run >> "%s"\nexec "%s" "$@"\n'
                 % (count.replace("\\", "/"), sys.executable.replace("\\", "/")))
        os.chmod(os.path.join(shim, "python3"), 0o755)
        if os.path.exists(count):
            os.remove(count)
        kept = self.env
        self.env = dict(kept, PATH=shim + os.pathsep + kept.get("PATH", os.environ["PATH"]))
        try:
            said = self.session(source)
        finally:
            self.env = kept
        if not os.path.exists(count):
            return 0, said
        with open(count) as f:
            return len(f.read().split()), said

    def session(self, source):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["SessionStart"]
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT,
                   CLAUDE_CONFIG_DIR=os.path.join(self.top, "claude"))
        said = ""
        for group in groups:
            if source not in group["matcher"].split("|"):
                continue
            for hook in group["hooks"]:
                r = subprocess.run([BASH, "-c", hook["command"]], cwd=self.p, env=env, capture_output=True, text=True,
                                   input=json.dumps({"hook_event_name": "SessionStart", "source": source, "cwd": self.p}))
                self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
                if r.stdout.strip():
                    said += json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] + "\n"
        return said

    def test_told_at_a_start_and_after_a_summary_without_the_handover_pack(self):
        self.refuse()
        for source in ("startup", "compact"):
            self.assertEqual(self.session(source), "", source)
        self.refuse()
        for source in ("startup", "clear", "compact"):
            self.assertIn("gate refused 2 times", self.session(source), source)
        self.assertEqual(self.session("resume"), "")

    def test_beside_the_handover_and_the_handover_is_not_given_again_after_a_summary(self):
        self.run_py("setup.py", "--pack", "handover")
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d["handover"]["give_at_start"] = True
        self.put(path, json.dumps(d))
        self.put(os.path.join(self.p, "HANDOVER.md"),
                 "<!-- rulestop handover -->\n## Next step\nPot up the fern.\n")
        self.refuse(times=2)
        first = self.session("startup")
        self.assertIn("Pot up the fern", first)
        self.assertIn("gate refused", first)
        later = self.session("compact")
        self.assertNotIn("Pot up the fern", later)
        self.assertIn("gate refused", later)

    def test_a_log_that_cannot_be_read_never_stops_the_start(self):
        os.makedirs(os.path.join(self.p, ".rulestop", "log", "2026-12-23.jsonl"))
        self.assertEqual(self.session("startup"), "")

    def test_no_python_is_started_when_there_is_nothing_to_say(self):
        self.refuse()
        self.assertEqual(self.pythons(), (0, ""))
        self.refuse()
        n, said = self.pythons()
        self.assertEqual(n, 1)
        self.assertIn("gate refused 2 times", said)

    def test_after_a_quiet_week_no_python_is_started(self):
        self.refuse(times=2)
        mark = os.path.join(self.p, ".rulestop", "state", "refused-again")
        old = time.time() - 9 * 86400
        os.utime(mark, (old, old))
        self.assertEqual(self.pythons(), (0, ""))
        self.refuse()
        self.assertEqual(self.pythons()[0], 1)


class AtMessage(Seen):
    """The line at the person's own message, through the command in hooks/hooks.json."""

    def say(self, text, session="s"):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["UserPromptSubmit"]
        found = [h["command"] for g in groups for h in g["hooks"] if "scripts/seen.py" in h["command"]]
        self.assertEqual(len(found), 1, "no line at a message")
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.p, CLAUDE_PLUGIN_ROOT=ROOT)
        r = subprocess.run([BASH, "-c", found[0]], cwd=self.p, env=env, capture_output=True, text=True, encoding="utf-8",
                           input=json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": session, "cwd": self.p,
                                             "prompt": text}), timeout=30)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def stopped(self, kind, n=2):
        for k in range(n):
            self.entry(tried="%s%d" % (kind, k), text="%s stopped: x" % kind.title())

    def test_said_with_the_request_once_a_session_in_order(self):
        self.refuse()
        self.assertEqual(self.say("Push it."), "")          # once is not yet a repeat
        self.refuse()
        said = self.say("Commit that and push it to origin.")
        self.assertRegex(said, r'^rulestop: gate .*push here before\. First, as a command by itself: '
                               r'(bash|python) ".*gate\.(sh|py)" push "<what and why>"\. Then the push')
        self.assertNotIn("origin main", said)
        self.assertEqual(self.say("Push it."), "")
        self.assertTrue(self.say("Push it.", "another"))

    def test_only_for_the_action_asked_and_refused(self):
        self.refuse(times=2)
        self.stopped("merge")
        for text in ("Fix the merge conflict in the text.", "Why did the push fail?", "Push back on that price.",
                     "Do not push it.", 'The note says "push it".', "Merge the two lists.", "Deploy it.",
                     "Read the deploy script.", "Tell me about the last release."):
            self.assertEqual(self.say(text, text[:20]), "", text)
        self.assertIn(' merge "', self.say("Merge add-discount into main.", "a"))
        self.stopped("deploy")
        for n, text in enumerate(("Deploy it to the server.", "Put the page live, please deploy it.",
                                  "Release it: run release.sh.")):
            self.assertIn(' deploy "', self.say(text, "d%d" % n), text)

    def test_not_when_the_check_is_off_or_does_not_hold_the_action(self):
        self.refuse(times=2)
        for n, change in enumerate(({"groups": {"gate": "watch"}}, {"groups": {"gate": "block"}, "kill": True},
                                    {"kill": False, "gate": ["merge"]})):
            self.config(**change)
            self.assertEqual(self.say("Push it.", "c%d" % n), "", change)

    def test_nothing_is_started_where_nothing_came_back(self):
        os.makedirs(os.path.join(self.top, "shim"))
        self.put(os.path.join(self.top, "shim", "python3"), "#!/bin/sh\nexit 7\n")
        os.chmod(os.path.join(self.top, "shim", "python3"), 0o755)
        self.env = dict(self.env, PATH=os.path.join(self.top, "shim") + os.pathsep + os.environ["PATH"])
        self.assertEqual(self.say("Push it."), "")


class Report(Seen):
    def report(self):
        r = self.run_py("report.py")
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return r.stdout

    def test_the_person_sees_the_same_lines(self):
        self.refuse()
        self.assertNotIn("The agent is told", self.report())
        self.refuse()
        out, said = self.report(), self.lines()
        self.assertIn("The agent is told at a start:", out)
        for line in said:
            self.assertIn("  " + line, out.split("\n"))


class OtherTools(Seen):
    """The start in each tool that lets a hook add words there, asked in that tool's own form."""

    def start(self, tool, **d):
        r = self.run_py("adapt.py", tool, "start", "--project", self.p, stdin=json.dumps(d))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_told_in_each_tools_own_form(self):
        forms = {"codex": lambda o: o["hookSpecificOutput"]["additionalContext"],
                 "gemini": lambda o: o["hookSpecificOutput"]["additionalContext"],
                 "cursor": lambda o: o["additional_context"],
                 "copilot": lambda o: o["additionalContext"],
                 "antigravity": lambda o: o["injectSteps"][0]["systemMessage"]["systemMessage"]}
        self.refuse()
        for tool in forms:
            self.assertEqual(self.start(tool, source="startup"), {}, tool)
        self.refuse()
        for tool, words in forms.items():
            self.assertIn("gate refused 2 times", words(self.start(tool, source="startup")), tool)
        self.assertIn("gate refused", forms["codex"](self.start("codex", source="compact")))
        self.assertEqual(self.start("codex", source="resume"), {})
        self.assertEqual(self.start("grok", source="startup"), {})        # its page says nothing of words added there

    def test_codex_asks_at_a_start_and_after_a_summary(self):
        sys.path.insert(0, S)
        import adapters
        with open(os.path.join(ROOT, "hooks", "codex.json"), encoding="utf-8") as f:
            plugin = json.load(f)["hooks"]["SessionStart"]
        for matcher in (adapters.codex.hooks(str)["SessionStart"]["matcher"], plugin[0]["matcher"]):
            self.assertEqual(matcher.split("|"), ["startup", "clear", "compact"])


if __name__ == "__main__":
    import unittest
    unittest.main()
