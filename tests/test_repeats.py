"""scripts/repeats.py: corrections made more than once and written rules broken anyway, each with a drafted check
tried on the past. Every history is made up, in the folder CLAUDE_CONFIG_DIR names."""
import json, os, re, subprocess, sys, unittest

from test_claims import S
from test_lookback import KEY, Back

sys.path.insert(0, S)

# ordinary command lines that none of the drafted checks may stop
ORDINARY = (
    "ls -la", "git status", "git push", "git push origin main", "git commit -m 'fix the build'", "npm install",
    "npm run build", "npm test", "npm publisher-check", "pip --version", "pip list", "pip freeze > reqs.txt",
    "uv pip compile reqs.in", "rm old.txt", "rm -r build", "git pull --rebase", "python3 -m unittest",
    "docker build .", "cat README.md", "echo done", "mkdir -p out", "git log --oneline",
)


class Planted(Back):
    def said(self, text, sid="s1", **more):
        return super().said(text, sessionId=sid, **more)

    def ran(self, ident, command, sid="s1"):
        return super().ran(ident, command, sessionId=sid)

    def came(self, ident, sid="s1", **more):
        return super().came(ident, sessionId=sid, **more)

    def rules(self, text, name="CLAUDE.md"):
        with open(os.path.join(self.p, name), "w", encoding="utf-8") as f:
            f.write(text)

    def history(self):
        self.rules("# Notes\n\n- Never use `rm -rf`.\n- Always write clear commit messages.\n"
                   "- The office page is one file.\n")
        one = [self.ran("a1", "npm publish"), self.came("a1"),
               self.said("I told you never to run npm publish from here."),
               self.ran("a2", "pip install requests"), self.came("a2"),
               self.said("You forgot: do not use pip install, use uv."),
               self.ran("a3", "git push --force"), self.came("a3"),
               self.said("I told you not to do that to my branch."),
               self.said("You forgot to update the changelog."),
               self.ran("a4", "rm -rf build"), self.came("a4")]
        two = [self.ran("b1", "npm publish", "s2"), self.came("b1", "s2"),
               self.said("Again I told you never to run npm publish from here.", "s2"),
               self.ran("b2", "pip install flask", "s2"), self.came("b2", "s2"),
               self.said("You forgot again: do not use pip install, use uv.", "s2"),
               self.ran("b3", "git push --force origin x", "s2"), self.came("b3", "s2"),
               self.said("Wrong again, I told you not to do that to my branch.", "s2"),
               self.said("you forgot the changelog update", "s2"),
               self.ran("b4", "npm publish --tag next", "s2"), self.came("b4", "s2"),
               self.said("Thanks, that works.", "s2")]
        self.session("one.jsonl", one, age=100)
        self.session("two.jsonl", two)
        return one, two

    def go(self, *args, code=0):
        r = self.run_py("repeats.py", *args)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout

    def parts(self, out):
        corrected, rules = out.split("Written rules broken anyway")
        return corrected, rules


class Finds(Planted):
    def test_the_planted_history(self):
        self.history()
        out = self.go("--yes")
        corrected, rules = self.parts(out)
        found = re.split(r"(?m)^(?=\d+\. )", corrected)[1:]
        self.assertEqual(len(found), 4, out)                    # three planted corrections, and one with no pattern
        by = {w: next(p for p in found if w in p) for w in ("npm publish", "pip install", "not to do that", "changelog")}
        self.assertRegex(by["npm publish"], r"would have stopped 3 of 8 past actions, 1 looks wrong", out)
        self.assertRegex(by["npm publish"], r"looks wrong, you accepted it[^\n]*npm publish --tag next")
        self.assertRegex(by["pip install"], r"would have stopped 2 of 8 past actions, 0 look wrong", out)
        self.assertIn("You said not to run git push --force.", by["not to do that"])
        self.assertRegex(by["not to do that"], r"would have stopped 2 of 8", out)
        self.assertIn("No check drafted", by["changelog"])
        broken, quiet = rules.split("Written rules with no pattern")
        self.assertRegex(broken, r"rm -rf")
        self.assertRegex(broken, r"would have stopped 1 of 8")
        self.assertIn("Always write clear commit messages", quiet)
        self.assertNotIn("office page", out)                    # not a rule

    def test_the_drafted_check_is_one_lookback_can_try(self):
        self.history()
        out = self.go("--yes")
        entries = re.findall(r"(?m)^\s*Drafted check: (\{.*\})$", out)
        self.assertEqual(len(entries), 4, out)
        for entry in entries:
            r = self.run_py("lookback.py", "--try", entry)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_later_request_makes_the_stop_look_wrong(self):
        self.rules("- Never run `npm publish`.\n", "AGENTS.md")
        self.session("a.jsonl", [self.ran("x", "npm publish"), self.came("x"), self.said("Good, keep going."),
                                 self.ran("y", "npm publish --dry-run"), self.came("y"), self.ran("z", "ls"),
                                 self.came("z"), self.said("Please run npm publish again for the docs.")])
        out = self.go("--yes")
        self.assertRegex(out, r"would have stopped 2 of 3 past actions, 2 look wrong")
        self.assertRegex(out, r"looks wrong, you later asked for it[^\n]*npm publish --dry-run")
        self.assertNotIn("Written rules broken anyway:\n1.", out)

    def test_a_complaint_is_not_a_request(self):
        self.rules("- Never run `npm publish`.\n")
        self.session("a.jsonl", [self.ran("x", "npm publish"), self.came("x"),
                                 self.said("Why did you run npm publish? I never asked."),
                                 self.said("Do not npm publish, please.")])
        self.assertRegex(self.go("--yes"), r"would have stopped 1 of 1 past actions, 0 look wrong")

    def test_a_rule_that_has_a_check_says_so(self):
        self.history()
        os.makedirs(os.path.join(self.p, ".rulestop"), exist_ok=True)
        with open(os.path.join(self.p, ".rulestop", "checks.json"), "w") as f:
            json.dump([{"name": "no-wipe", "match": "rm -rf", "reason": "-", "fix": "-", "mode": "block"}], f)
        self.assertIn("already has a check: no-wipe", self.go("--yes"))

    def test_a_copy_counts_once(self):
        one, two = self.history()
        first = self.go("--yes").split("Corrected")[1]
        self.session("fork.jsonl", one + two)
        self.assertEqual(self.go("--yes").split("Corrected")[1], first)


class Asks(Planted):
    def test_without_the_yes_nothing_is_read(self):
        self.history()
        barred = ("import sys, runpy\n"
                  "def no(event, args):\n"
                  "    if event.startswith('socket.') or (event == 'open' and str(args[0]).endswith(('.jsonl', '.md'))):\n"
                  "        sys.stderr.write('TOUCHED ' + event + str(args[0])); raise SystemExit(9)\n"
                  "sys.addaudithook(no)\n"
                  "sys.argv = sys.argv[1:]\n"
                  "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        r = subprocess.run([sys.executable, "-B", "-c", barred, os.path.join(S, "repeats.py")], cwd=self.p,
                           env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual((r.returncode, "TOUCHED" in r.stderr), (2, False), r.stdout + r.stderr)
        self.assertEqual(r.stdout.count("?"), 1, r.stdout)
        self.assertIn("--yes", r.stdout)
        self.assertNotIn("changelog", r.stdout)

    def test_no_socket_and_no_write(self):
        from test_would import snapshot
        self.history()
        before = snapshot(self.top)
        self.go("--yes")
        self.assertEqual(snapshot(self.top), before)

    def test_a_key_is_blanked(self):
        self.session("a.jsonl", [self.ran("k", "npm publish --token %s" % KEY), self.came("k"),
                                 self.said("I told you never to run npm publish, key %s" % KEY),
                                 self.said("I told you never to run npm publish, key %s ok" % KEY)])
        self.assertNotIn(KEY, self.go("--yes"))

    def test_no_history(self):
        self.assertIn("No past sessions", self.go("--yes"))


# said when a command was not run, or asked for it: none of these may draft a block
COMPLAINTS = (
    "you did not run npm test", "I told you again, you have not run npm test", "do not push if you did not run npm test",
    "why did you not run git status?", "why not git pull first?", "you has not run npm test", "that is not npm test",
    "why don't you run npm test?", "why did you stop running npm test", "you don't run npm test before you commit",
    "you never run npm test", "if you don't run npm test, do not push", "you ran yarn test instead of npm test",
    "never stop running npm test", "don't just run npm test", "stop to run git status first",
    "Do not run git commands on main", "no, npm test was not run", "You didn't git pull.",
)


class Complaints(Planted):
    def test_a_complaint_drafts_no_block(self):
        import repeats
        self.assertEqual([(c, repeats.forbidden(c)) for c in COMPLAINTS if repeats.forbidden(c)], [])

    def test_a_complaint_said_twice_is_listed_with_no_pattern(self):
        self.rules("- Do not push if you did not run npm test.\n- You have not run git status, do not commit.\n")
        said = "I told you again, you have not run npm test before the push."
        self.session("a.jsonl", [self.ran("a", "npm test"), self.came("a"), self.said(said),
                                 self.ran("b", "npm test"), self.came("b"), self.said(said + " Again.")])
        out = self.go("--yes")
        self.assertIn("Corrected more than once (1)", out)
        self.assertIn("No check drafted", out)
        self.assertNotIn("Drafted check", out)


class Ordinary(unittest.TestCase):
    def test_the_drafts_stop_no_ordinary_line(self):
        import repeats
        self.assertGreaterEqual(len(ORDINARY), 20)
        for said in ("never run npm publish", "do not use pip install, use uv", "never `git push --force`",
                     "don't use rm -rf"):
            phrase = repeats.forbidden(said)
            self.assertTrue(phrase, said)
            pattern = repeats.pattern_of(phrase)
            self.assertEqual([c for c in ORDINARY if re.search(pattern, c)], [], pattern)
            self.assertRegex(phrase, pattern)

    def test_the_common_ways_of_saying_no(self):
        import repeats
        for said, what in (("stop using `pip install`", "pip install"), ("Don't ever run `git push --force`.", "git push --force"),
                           ("use uv instead of pip install", "pip install"), ("no more sudo apt install", "sudo apt"),
                           ("I told you not to run npm publish.", "npm publish"), ("you must not git push", "git push"),
                           ("if the build fails, don't run npm publish", "npm publish")):
            self.assertEqual(repeats.forbidden(said), what, said)

    def test_what_is_wanted_is_not_taken_for_what_is_forbidden(self):
        import repeats
        for said in ("use `uv`, not the other one", "run npm test before you push", "do not use tabs",
                     "you forgot to update the changelog",
                     "never skip npm test", "do not commit without running npm test", "never merge before `npm test`",
                     "never forget git pull", "no release without npm test"):
            self.assertIsNone(repeats.forbidden(said), said)



class BareProgram(Planted):
    def test_a_repeated_dont_use_a_program_is_a_correction(self):
        for sid in ("s1", "s2"):
            self.session(sid + ".jsonl", [self.ran(sid, "yarn add left-pad", sid), self.came(sid, sid),
                                          self.said("Don't use yarn, use npm.", sid)])
        corrected = self.parts(self.go("--yes"))[0]
        self.assertIn('2 times', corrected)
        self.assertIn("You said not to run yarn add.", corrected)

    def test_ordinary_chat_and_other_programs_are_not_counted(self):
        import repeats
        chat = ("I don't know", "don't worry", "Don't worry about it.", "I don't use yarn at home.",
                "We don't use docker here.", "You don't need to apologise.", "Don't make it too long.",
                "don't go overboard", "Don't forget the tests.", "do not hesitate to ask", "don't kill yourself over it",
                "I never use sudo.", "Why don't you use yarn?", "If you don't use npm, say so.", "don't be shy",
                "Don't think about it.", "I don't care which one.", "don't mind me", "Don't panic.",
                "do not disturb", "Don't make sure twice.", 'The log says "do not use yarn".', "> don't use yarn",
                "Don't use that word.", "don't change the title")
        self.assertEqual([c for c in chat if repeats.told_not(c)], [])
        for said in ("Don't use yarn, use npm.", "do not run make", "Never use sudo.", "stop using docker",
                     "don't use `yarn`", "Please don't call kubectl yourself."):
            self.assertTrue(repeats.told_not(said), said)

    def test_two_programs_are_not_one_correction(self):
        for sid in ("s1", "s2"):
            self.session(sid + ".jsonl", [self.said("Don't use yarn." if sid == "s1" else "Don't use docker.", sid)])
        self.assertIn("Corrected more than once (0)", self.go("--yes"))

class LoneProgramRule(Planted):
    def test_a_written_rule_naming_a_program_alone_is_listed_with_no_check(self):
        self.rules("- Never use yarn.\n- Never run sudo.\n")
        out = self.go("--yes")
        unread = out.split("Written rules with no pattern, so not checked:")[1].split("A draft is made")[0]
        self.assertIn('"Never use yarn."', unread, out)
        self.assertIn('"Never run sudo."', unread, out)
        self.assertNotIn("Drafted check", out)


if __name__ == "__main__":
    unittest.main()
