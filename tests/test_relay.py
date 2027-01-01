"""The relay of leads. A stand-in program takes the place of the tool: no real tool is opened here."""
import glob, json, os, re, signal, subprocess, sys, time, unittest

from test_claims import Base, S

sys.path.insert(0, S)
import relay  # noqa: E402

# Does what plan-NAME.json says for this conversation, and writes down what it was given.
STANDIN = r'''
import json, os, re, subprocess, sys, time
prompt = sys.argv[-1]
name = re.search(r"You are the lead named (\S+) in", prompt).group(1)
path = re.search(r"Read (\S+): it is your handover", prompt).group(1)
line = re.search(r"<!-- relay .*? -->", prompt).group(0)
plan = json.load(open("../plan-%s.json" % name))
seen = "../seen-%s.json" % name
rounds = json.load(open(seen)) if os.path.exists(seen) else []
rounds.append({"prompt": prompt, "read": open(path).read(), "stdin": sys.stdin.read(), "at": time.time(),
               "env": os.environ.get("RULESTOP_LEAD"), "pid": os.getpid()})
json.dump(rounds, open(seen, "w"))
act = plan[min(len(rounds), len(plan)) - 1]
def write(next_step, waits="Nothing", end=line, gone="", to=path):
    parts = [("Asked", "Signs for " + name), ("Done and how it was checked", "Round %d, looked at" % len(rounds)),
             ("Not done", "Nothing"), ("Waiting on the person", waits), ("Next step", next_step), ("Files", "None")]
    with open(to, "w") as f:
        f.write("<!-- rulestop handover -->\n# Handover\n\n" + "".join("## %s\n%s\n\n" % p for p in parts if p[0] != gone) + end + "\n")
step = "Step %d of %s" % (len(rounds) + 1, name)
print("working", flush=True)
if act == "whole": write(step)
elif act == "no line": write(step, end="")
elif act == "waits": write(step, waits="Which colour?")
elif act == "part gone": write(step, gone="Not done")
elif act == "nothing": sys.exit(3)
elif act == "no step": write(step, gone="Next step")
elif act == "same": open(path, "a").write(line + "\n")
elif act == "stays":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    open("../child-%s" % name, "w").write(str(child.pid))
    write(step); time.sleep(60)
elif act == "goes on":
    write(step, end=""); time.sleep(1.5)
    open("../went-on-%s" % name, "w").write("yes")
    write(step + " more")
elif act == "leaves work": open("new-%s.txt" % name, "w").write("x"); write(step)
elif act == "silent": time.sleep(60)
elif act == "silent then whole": time.sleep(2.5); write(step)
elif act == "as other": write(step, end="<!-- relay other 0123456789ab -->\n" + line)
elif act == "close":
    write(step, end="")
    subprocess.run(re.search(r'run ("[^"]+" "[^"]+" close \S+) in place', prompt).group(1), shell=True)
'''


class Relays(Base):
    def setUp(self):
        super().setUp()
        self.env.update(RULESTOP_RELAY_GRACE="0.6", RULESTOP_RELAY_TICK="0.05")
        for name in ("CLAUDECODE", "RULESTOP_LEAD"):
            self.env.pop(name, None)
        self.tool = os.path.join(self.top, "standin.py")
        self.put(self.tool, STANDIN)
        self.sh("git add -A && git commit -qm start")

    def lead(self, name, *plan):
        self.run_py("handover.py", "new", name)
        path = os.path.join(self.p, "handovers", name + ".md")
        body = self.get(path).replace("## Asked\n", "## Asked\nSigns for %s\n" % name)
        self.put(path, body.replace("## Next step\n", "## Next step\nStep 1 of %s\n" % name))
        self.put(os.path.join(self.top, "plan-%s.json" % name), json.dumps(plan))

    def words(self, *args, tool=None):
        return [sys.executable, os.path.join(S, "relay.py"), "start", "--tool",
                tool or '"%s" "%s"' % (sys.executable, self.tool)] + list(args)

    def start(self, *args, tool=None):
        return subprocess.run(self.words(*args, tool=tool), cwd=self.p, env=self.env, capture_output=True, text=True,
                              encoding="utf-8", timeout=60)

    def behind(self, *args):
        p = subprocess.Popen(self.words(*args), cwd=self.p, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8")
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        self.addCleanup(self.run_py, "relay.py", "stop")
        return p

    def seen(self, name):
        path = os.path.join(self.top, "seen-%s.json" % name)
        return json.loads(self.get(path)) if os.path.exists(path) else []

    def until(self, true, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                if true():
                    return
            except ValueError:                  # a file of the stand-in, read half written
                pass
            time.sleep(0.05)
        self.fail("did not happen in %d seconds" % seconds)

    def written_down(self):
        return any('"born": "' in self.get(f) and '"born": ""' not in self.get(f)
                   for f in glob.glob(os.path.join(self.p, "**", "relay.json"), recursive=True, include_hidden=True))

    def assertGone(self, pid):
        def gone():
            r = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
            return not r.stdout.strip() or r.stdout.strip().startswith("Z")
        self.until(gone, 5)


class One(Relays):
    def test_each_conversation_goes_on_from_the_handover_of_the_last(self):
        self.lead("signs", "whole", "no line", "close")
        r = self.start("signs")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rounds = self.seen("signs")
        self.assertEqual(len(rounds), 3)
        for n, one in enumerate(rounds, 1):
            self.assertIn("Step %d of signs" % n, one["read"])
            self.assertEqual((one["stdin"], one["env"]), ("", "signs"))
        self.assertIn("its work is finished by its own word", r.stdout)
        self.assertIn("The relay has ended", r.stdout)

    def test_a_lead_that_stays_open_is_ended_with_what_it_started(self):
        self.lead("signs", "stays", "close")
        r = self.start("signs")
        self.assertEqual(len(self.seen("signs")), 2, r.stdout + r.stderr)
        self.assertGone(self.seen("signs")[0]["pid"])
        self.assertGone(int(self.get(os.path.join(self.top, "child-signs"))))

    def test_a_handover_brought_up_to_date_in_the_middle_ends_nothing(self):
        self.lead("signs", "goes on", "close")
        self.start("signs")
        self.assertTrue(os.path.exists(os.path.join(self.top, "went-on-signs")))
        self.assertIn("more", self.seen("signs")[1]["read"])

    def test_two_failures_in_a_row_stop_it_and_one_does_not(self):
        self.lead("signs", "nothing", "whole", "part gone", "same", "whole")
        r = self.start("signs", "--count", "9")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(self.seen("signs")), 4, r.stdout)
        self.assertIn("ended without a new handover (the tool ended with 3)", r.stdout)
        self.assertIn("two failures in a row, the last: it ended without a new handover.", r.stdout)
        self.assertIn('"Not done" is missing', r.stdout)
        self.assertIn("two failures in a row", r.stdout)
        self.assertIn("ended badly", self.seen("signs")[1]["prompt"])
        self.assertNotIn("ended badly", self.seen("signs")[2]["prompt"])

    def test_the_count_and_the_time_end_it(self):
        self.lead("signs", "whole")
        r = self.start("signs", "--count", "2")
        self.assertEqual((r.returncode, len(self.seen("signs"))), (0, 2), r.stdout)
        self.assertIn("limit of 2 conversations", r.stdout)
        self.lead("cards", "silent")
        r = self.start("cards", "--hours", "0.0006")
        self.assertIn("the time limit is reached. It was cut off in its work", r.stdout)
        self.assertGone(self.seen("cards")[0]["pid"])
        self.assertEqual(relay.LIMITS, {"--count": 4, "--hours": 4, "--quiet-minutes": 30})

    def test_the_stop_command_ends_everything(self):
        self.lead("signs", "silent")
        p = self.behind("signs")
        self.until(lambda: self.seen("signs"))
        self.assertIn("signs: at work", self.run_py("relay.py", "status").stdout)
        again = self.start("signs")
        self.assertIn("running in this project already", again.stdout)
        r = self.run_py("relay.py", "stop")
        self.assertEqual((r.returncode, r.stdout), (0, "Stopped.\n"))
        self.assertIn("stopped by relay.py stop", p.communicate(timeout=10)[0])
        self.assertGone(self.seen("signs")[0]["pid"])
        self.assertIn("No relay is running", self.run_py("relay.py", "stop").stdout)

    @unittest.skipIf(os.name == "nt", "signals of a closing terminal")
    def test_a_closed_terminal_ends_the_lead(self):
        self.lead("signs", "silent")
        p = self.behind("signs")
        self.until(lambda: self.seen("signs"))
        p.stdout.close()
        p.send_signal(signal.SIGHUP)
        p.wait(15)
        self.assertGone(self.seen("signs")[0]["pid"])

    @unittest.skipIf(os.name == "nt", "ps names the program")
    def test_stop_ends_what_a_killed_relay_left_and_start_waits_for_that(self):
        self.lead("signs", "silent")
        p = self.behind("signs")
        # the lead can be at work before the relay has written it down; a relay cut off in between is not what is
        self.until(lambda: self.seen("signs") and self.written_down())     # tested here: it is one that had written it
        p.kill()
        p.wait()
        self.assertIn("still running: signs", self.start("signs").stdout)
        self.assertIn("left behind: signs", self.run_py("relay.py", "stop").stdout)
        self.assertGone(self.seen("signs")[0]["pid"])

    def test_a_command_line_that_answers_for_the_person_is_refused(self):
        self.lead("signs", "whole")
        for more in ("--dangerously-skip-permissions", "--permission-mode bypassPermissions", "--yolo", "-y",
                     "--dangerously-bypass-approvals-and-sandbox", "--approval-mode yolo", "--allow-all-tools"):
            r = self.start("signs", tool='"%s" x %s' % (sys.executable, more))
            self.assertIn("answers the tool's permission questions", r.stderr, more)
        self.assertEqual(self.seen("signs"), [])

    def test_an_old_conversation_is_refused_and_an_ordinary_command_line_is_not(self):
        self.lead("signs", "whole")
        for more in ("--continue", "--resume", "--resume=abc"):
            self.assertIn("each one fresh", self.start("signs", tool='"%s" x %s' % (sys.executable, more)).stderr, more)
        self.assertEqual(self.seen("signs"), [])
        for line in (relay.TOOL, "claude -p --permission-mode acceptEdits --permission-prompts none", "codex exec -c a=b",
                     "gemini -p", "grok -p", "copilot -p", "agy -p", "codex exec --ask-for-approval never"):
            for word in line.split():
                self.assertIsNone(relay.ANSWERS.search(word) or relay.GOES_ON.search(word), line)

    def test_only_a_person_starts_it(self):
        self.lead("signs", "whole")
        for name in ("CLAUDECODE", "RULESTOP_LEAD"):
            self.env[name] = "1"
            self.assertIn("This is the person's", self.start("signs").stdout)
            del self.env[name]
        self.assertEqual(self.seen("signs"), [])

    def test_what_is_not_ready_opens_nothing(self):
        self.lead("signs", "whole")
        for args, said in (((), "Name a lead"), (("a b",), "will not do as a name"), (("cards",), "needs \"Asked\""),
                           (("signs", "cards"), "No lead was opened"), (("signs", "signs"), "one handover file"),
                           (("signs", "--count", "0"), "above 0"), (("signs", "--hours", "nan"), "above 0"),
                           (("signs", "--counts", "3"), "does not know"), (("signs", "--count"), "missing"),
                           (tuple("abcdefg"), "six at most"), (("signs", "--tell", "no-such-one"), "no program")):
            r = self.start(*args)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertIn(said, r.stdout + r.stderr)
        self.run_py("handover.py", "close", "signs")
        self.assertIn("is closed", self.start("signs").stdout)
        self.assertEqual(self.seen("signs"), [])

    def test_a_tool_that_does_not_start_is_said(self):
        self.lead("signs", "whole")
        bad = os.path.join(self.top, "bad")
        self.put(bad, "\0not a program")
        os.chmod(bad, 0o755)
        if os.name != "nt":
            r = self.start("signs", tool='"%s"' % bad)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(r.stdout.count("could not be opened"), 2, r.stdout + r.stderr)


class Several(Relays):
    def test_two_full_at_the_same_moment_each_go_on_from_their_own(self):
        for name in ("signs", "cards"):
            self.lead(name, "stays", "stays", "close")
        r = self.start("signs", "cards")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name, other in (("signs", "cards"), ("cards", "signs")):
            rounds = self.seen(name)
            self.assertEqual(len(rounds), 3, r.stdout)
            for one in rounds:
                self.assertIn("Signs for " + name, one["read"])
                self.assertNotIn(other, one["read"] + one["prompt"])
        first = [self.seen(n)[0]["at"] for n in ("signs", "cards")]
        self.assertLess(max(first), min(self.seen(n)[1]["at"] for n in ("signs", "cards")))      # side by side

    def test_six_at_once(self):
        names = ["lead-%d" % n for n in range(6)]
        for name in names:
            self.lead(name, "whole", "close")
        r = self.start(*names)
        self.assertEqual((r.returncode, [len(self.seen(n)) for n in names]), (0, [2] * 6), r.stdout)

    def test_one_that_ends_without_a_handover_is_told_and_the_other_goes_on(self):
        self.lead("signs", "nothing")
        self.lead("cards", "whole", "whole", "whole", "close")
        r = self.start("signs", "cards")
        self.assertEqual(r.returncode, 1)
        self.assertEqual((len(self.seen("signs")), len(self.seen("cards"))), (2, 4), r.stdout)
        self.assertEqual(r.stdout.count("signs is over"), 1)
        self.assertIn("cards is over: it closed its handover", r.stdout)

    def test_a_silent_one_is_told_once_and_left_running(self):
        self.lead("signs", "silent then whole", "close")
        self.lead("cards", "whole", "whole", "close")
        r = self.start("signs", "cards", "--quiet-minutes", "0.02")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.count("signs has shown nothing for 0.02 minutes"), 1, r.stdout)
        self.assertEqual((len(self.seen("signs")), len(self.seen("cards"))), (2, 3))

    def test_anothers_handover_is_never_gone_on_from(self):
        self.lead("signs", "as other")
        self.lead("cards", "whole", "close")
        r = self.start("signs", "cards")
        self.assertEqual((r.returncode, len(self.seen("signs")), len(self.seen("cards"))), (1, 1, 2), r.stdout)
        self.assertIn("holds the last line of the lead other", r.stdout)

    def test_one_without_a_next_step_is_not_opened_again(self):
        self.lead("signs", "no step")
        self.lead("cards", "whole", "close")
        r = self.start("signs", "cards")
        self.assertEqual((r.returncode, len(self.seen("signs")), len(self.seen("cards"))), (1, 1, 2), r.stdout)
        self.assertIn("signs is over: handovers/signs.md has no next step", r.stdout)

    def test_files_not_committed_are_held_against_one_lead_and_not_against_several(self):
        self.lead("signs", "leaves work")
        self.sh("git add -A && git commit -qm x")
        self.assertIn("not committed", self.start("signs", "--count", "1").stdout)
        self.lead("cards", "whole")
        r = self.start("signs", "cards", "--count", "1")
        self.assertNotIn("failed", r.stdout)

    def test_the_person_is_told_by_their_own_program(self):
        teller = os.path.join(self.top, "tell.py")
        self.put(teller, "import sys; open(%r, 'a').write(sys.argv[-1] + '\\n')" % os.path.join(self.top, "told"))
        self.lead("signs", "waits", "nothing")
        self.start("signs", "--tell", '"%s" "%s"' % (sys.executable, teller))
        self.until(lambda: self.get(os.path.join(self.top, "told")).count("\n") == 3)
        told = self.get(os.path.join(self.top, "told"))
        for words in ("has something for you", "signs failed", "two failures in a row"):
            self.assertEqual(told.count(words), 1, told)


if __name__ == "__main__":
    unittest.main()
