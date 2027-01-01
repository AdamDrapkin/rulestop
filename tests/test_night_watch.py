"""The Night watch pack: watch.py proves itself, keeps proving, and says when it has died."""
import tempfile, json, os, shutil, signal, subprocess, sys, time, unittest

from test_claims import ROOT, S
from test_watch import Watch as Set

SLOW = "import time\ntime.sleep(60)\n"
FLAKY = ("import os, sys\nif os.path.exists(sys.argv[2]):\n    sys.exit(3)\n"
         "open(sys.argv[1], 'a', encoding='utf-8').write(repr(sys.argv[3:]) + '\\n')\n")


class Night(Set):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "night-watch")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.command()

    def environment(self):
        return {k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"}

    def watch(self, *args, scripts=S):
        return subprocess.run([sys.executable, "-B", os.path.join(scripts, "watch.py"), "--project", self.p] + list(args),
                              cwd=self.top, env=self.environment(), capture_output=True, text=True, encoding="utf-8",
                              timeout=90)

    def prove(self, scripts=S):
        r = self.watch("--prove", scripts=scripts)
        return r.returncode, r.stdout + r.stderr

    def files(self):
        out = {}
        for top in (self.p, self.env.get("RULESTOP_MEMORY") or self.p):
            for d, _, names in os.walk(top):
                if ".git" not in d.split(os.sep):
                    for n in names:
                        with open(os.path.join(d, n), "rb") as f:
                            out[os.path.join(d, n)] = f.read()
        return out

    def broken(self, old, new):
        """A copy of the plugin with one line of the watch changed."""
        copy = os.path.join(self.top, "broken")
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "office", "docs", "tests", "__pycache__"))
        path = os.path.join(copy, "packs", "night-watch", "checks.py")
        with open(path, encoding="utf-8") as f:
            body = f.read()
        self.assertEqual(body.count(old), 1, old)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body.replace(old, new))
        return os.path.join(copy, "scripts")

    def test_whole_it_passes_sends_one_test_sentence_and_changes_nothing(self):
        was = self.files()
        code, said = self.prove()
        self.assertEqual(code, 0, said)
        self.assertIn("Test passed.", said)
        self.assertNotIn("Did not hold", said)
        self.assertEqual(len(self.told()), 1, self.told())
        self.assertIn("'Test from the watch: Work stands still", self.told()[0])
        self.assertEqual(self.files(), was)

    def test_with_no_open_ticket_of_the_project_the_planted_one_is_found(self):
        os.remove(os.path.join(self.p, "tickets", "01-sign.md"))
        code, said = self.prove()
        self.assertEqual(code, 0, said)

    def fails(self, words, scripts=S):
        code, said = self.prove(scripts)
        self.assertEqual(code, 1, said)
        self.assertIn("Did not hold", said)
        self.assertIn("Do: ", said)
        self.assertNotIn("Test passed", said)
        self.assertIn(words, said)

    def test_broken_the_look_returns_nothing(self):
        self.fails("did not find the stillness", self.broken("    said = judge(", "    said = None and judge("))
        self.assertEqual(self.told(), [])

    def test_broken_the_idle_limit_is_ignored(self):
        self.fails("before the idle limit", self.broken("if idle < minutes or not left:", "if not left:"))

    def test_broken_a_line_of_the_record_cannot_be_read(self):
        self.put(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"), "{half a line\n", "a")
        self.fails("1 line of the record cannot be read")

    def test_broken_the_command_fails(self):
        self.command(command='"%s" -c "raise SystemExit(3)"' % sys.executable.replace("\\", "/"))
        self.fails("ended with code 3")

    def test_the_command_does_not_end_is_missing_has_no_yes_or_is_not_there(self):
        slow = os.path.join(self.top, "slow.py")
        self.put(slow, SLOW)
        self.command(command='"%s" "%s"' % (sys.executable.replace("\\", "/"), slow.replace("\\", "/")))
        self.fails("20 seconds")
        self.command(command=os.path.join(self.top, "no-such-program").replace("\\", "/"))
        self.fails("could not be started")
        self.command(command="")
        self.fails("no command")
        self.command(approve=False, command='"%s" -c "1" ' % sys.executable.replace("\\", "/"))
        self.fails("no yes")
        self.assertEqual(self.told(), [])

    def test_no_record_yet_is_a_failure(self):
        os.remove(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"))
        self.fails("no action of a session")

    # ---------- a message that did not go out ----------
    def flaky(self):
        """The person's command ends with 3 while the file "down" is there."""
        self.down = os.path.join(self.top, "down")
        self.put(os.path.join(self.top, "flaky.py"), FLAKY)
        self.command(command='"%s" "%s" "%s" "%s"' % tuple(x.replace("\\", "/") for x in (
            sys.executable, os.path.join(self.top, "flaky.py"), self.out, self.down)))
        self.put(self.down, "")

    def looks(self, body):
        """Looks with a clock and a command of the test's own, on the real memory of what was told."""
        code = ("import json, sys, time\nsys.path.insert(0, %r)\nimport packs\nw = packs.module('night-watch')\n"
                "base, at, clock = time.time(), [], [0]\n" % S) + body + "\nprint(json.dumps(at))\n"
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=dict(self.env, CLAUDE_PROJECT_DIR=self.p),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout.splitlines()[-1])

    def test_a_command_that_fails_once_and_then_works_tells(self):
        self.flaky()
        r = self.watch("--once")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("will be tried again", r.stdout)
        os.remove(self.down)
        self.assertEqual(self.told(), [])
        got = self.looks("w.look(now=base + 61)")
        self.assertEqual(got, [])
        self.assertEqual(len(self.told()), 1, self.told())
        self.assertIn("Told already", self.watch("--once").stdout)
        self.assertEqual(len(self.told()), 1, self.told())

    def test_a_command_that_keeps_failing_is_tried_at_1_5_15_and_15_minutes(self):
        got = self.looks("for s in (0, 30, 59, 60, 61, 359, 360, 1259, 1260, 2159, 2160, 3059, 3060):\n"
                         "    w.look(now=base + s, tell=lambda argv, words: at.append(s) or 3)")
        self.assertEqual(got, [0, 60, 360, 1260, 2160, 3060])

    def test_a_command_that_cannot_start_is_tried_again_too(self):
        got = self.looks("def tell(argv, words):\n    at.append(clock[0])\n    raise OSError('gone')\n"
                         "for s in (0, 30, 60):\n    clock[0] = s\n    w.look(now=base + s, tell=tell)")
        self.assertEqual(got, [0, 60])

    def test_a_success_is_not_repeated(self):
        got = self.looks("for s in (0, 60, 360, 1260, 90000):\n"
                         "    w.look(now=base + s, tell=lambda argv, words: at.append(s) or 0)")
        self.assertEqual(got, [0])

    def test_a_second_watch_does_not_send_while_the_first_is_sending(self):
        got = self.looks("def tell(argv, words):\n    at.append(1)\n    w.look(now=base + 20, tell=tell) if len(at) < 3 "
                         "else None\n    return 0\nw.look(now=base, tell=tell)")
        self.assertEqual(got, [1])

    def test_a_clock_put_back_does_not_hold_the_next_try(self):
        got = self.looks("for s in (90000, 0):\n    w.look(now=base + s, tell=lambda argv, words: at.append(s) or 3)")
        self.assertEqual(got, [90000, 0])

    def test_a_failed_proof_whose_message_did_not_go_out_is_told_at_the_next_proof(self):
        self.flaky()
        self.put(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"), "{half\n", "a")
        self.looks("w.self_proof()")
        self.assertEqual(self.told(), [])
        os.remove(self.down)
        self.looks("w.self_proof()")
        self.looks("w.self_proof()")
        self.assertEqual(len([t for t in self.told() if "its own proof failed" in t]), 1, self.told())

    # ---------- a time ahead of the clock ----------
    def ahead(self, alone=False):
        path = os.path.join(self.p, ".rulestop", "state", "session-record.jsonl")
        self.put(path, json.dumps({"t": int(time.time()) + 86400}) + "\n", "w" if alone else "a")

    def test_a_line_from_the_future_beside_a_true_one_does_not_silence_the_watch(self):
        self.ahead()
        r = self.watch("--once")
        self.assertIn("Told: Work stands still", r.stdout, r.stdout + r.stderr)
        self.assertEqual(len(self.told()), 1, self.told())
        code, said = self.prove()
        self.assertEqual(code, 0, said)
        self.assertIn("Held: 1 line of the record carries a time more than 5 minutes ahead of the clock", said)
        self.assertIn("works without", said)

    def test_the_daily_proof_names_a_line_from_the_future_and_sends_nothing(self):
        self.ahead()
        got = self.looks("at.extend(w.self_proof())")
        self.assertEqual(len(got), 1, got)
        self.assertIn("ahead of the clock", got[0])
        self.assertEqual(self.told(), [])

    def test_only_lines_from_the_future_do_not_hold(self):
        self.ahead(alone=True)
        self.fails("ahead of the clock")
        said = self.watch("--once").stdout
        self.assertIn("no last action", said)
        self.assertEqual(self.told(), [])

    # ---------- a look that threw ----------
    def throwing(self):
        return self.broken("    said = judge(", "    said = 1 / 0 and judge(")

    def test_a_look_that_throws_leaves_no_beat(self):
        r = self.watch("--once", scripts=self.throwing())
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Could not look (ZeroDivisionError).", r.stdout)
        try:
            self.assertNotIn("last_look", self.state())
        except FileNotFoundError:
            pass

    @unittest.skipIf(os.name == "nt", "sends Ctrl+C and a kill as Linux and macOS do")
    def test_a_watch_whose_looks_throw_is_named_by_the_doctor(self):
        scripts = self.throwing()
        for old in (False, True):                       # never looked at all, then stopped once before
            if old:
                self.old_look(False)
            was = self.state().get("last_look") if old else None
            p = subprocess.Popen([sys.executable, "-B", "-u", os.path.join(scripts, "watch.py"), "--project", self.p],
                                 cwd=self.top, env=self.environment(), stdout=subprocess.PIPE, text=True,
                                 stderr=subprocess.STDOUT)
            self.assertIn("Could not look", p.stdout.readline())
            time.sleep(1)
            p.kill()
            p.communicate(timeout=30)
            state = self.state()
            self.assertTrue(state["running"])
            self.assertEqual(state.get("last_look"), was)
            if not old:                                 # ten minutes on
                state["since"] -= 600
                self.put(os.path.join(self.p, ".rulestop", "state", "watch.json"), json.dumps(state))
            self.assertIn("Watch: not running", self.report())

    # ---------- the running watch ----------
    def state(self):
        with open(os.path.join(self.p, ".rulestop", "state", "watch.json"), encoding="utf-8") as f:
            return json.load(f)

    def run_a_moment(self, end=signal.SIGINT, until=None):
        """until: words to be printed before the watch is stopped, or a time is up."""
        out = tempfile.TemporaryFile("w+")
        self.addCleanup(out.close)
        p = subprocess.Popen([sys.executable, "-B", os.path.join(S, "watch.py"), "--project", self.p], cwd=self.top,
                             env=self.environment(), stdout=out, stderr=subprocess.STDOUT, text=True,
                             # started with "&" from a script, SIGINT comes down ignored: the watch gets it back
                             preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        self.addCleanup(lambda: p.poll() is None and (p.kill(), p.communicate()))     # no watch is left running
        for _ in range(100):
            time.sleep(0.2)
            try:
                if self.state().get("running"):     # "last_look" may still be the one of the run before
                    break
            except (OSError, ValueError):
                pass
        for _ in range(150 if until else 0):
            out.seek(0)
            if until in out.read():
                break
            time.sleep(0.2)
        p.send_signal(end)
        p.communicate(timeout=30)
        out.seek(0)
        return out.read()

    @unittest.skipIf(os.name == "nt", "sends Ctrl+C and a kill as Linux and macOS do")
    def test_the_running_watch_proves_itself_without_the_test_sentence(self):
        said = self.run_a_moment()
        self.assertNotIn("Did not hold", said)
        self.assertFalse([t for t in self.told() if "Test from the watch" in t], self.told())
        self.assertFalse(self.state()["running"])

    def during_a_look(self, does):
        """A running watch whose look loads a pack that first does `does`, after saying by a file that it is there.
        The pack's code runs under packs.guarded, which makes Broken of whatever ends it, Ctrl+C too."""
        inside = os.path.join(self.top, "inside-the-look")
        copy = os.path.dirname(self.broken("def look(", "def look("))
        path = os.path.join(copy, "packs", "door", "checks.py")
        with open(path, encoding="utf-8") as f:
            body = f.read()
        mark = "# rulestop: whole"
        self.assertTrue(body.rstrip().endswith(mark))
        with open(path, "w", encoding="utf-8") as f:
            f.write("%s\nopen(%r, 'w').close()\n%s\n%s\n" % (body.rstrip()[:-len(mark)], inside, does, mark))
        scripts = os.path.join(copy, "scripts")
        out = tempfile.TemporaryFile("w+")
        self.addCleanup(out.close)
        p = subprocess.Popen([sys.executable, "-B", os.path.join(scripts, "watch.py"), "--project", self.p],
                             cwd=self.top, env=self.environment(), stdout=out, stderr=subprocess.STDOUT, text=True,
                             preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        self.addCleanup(lambda: p.poll() is None and (p.kill(), p.communicate()))
        for _ in range(150):
            if os.path.exists(inside):
                break
            time.sleep(0.2)
        self.assertTrue(os.path.exists(inside), "the watch never came to its look")

        def said():
            out.seek(0)
            return out.read()
        return p, said

    @unittest.skipIf(os.name == "nt", "sends Ctrl+C as Linux and macOS do")
    def test_ctrl_c_in_the_middle_of_a_look_ends_the_watch(self):
        p, said = self.during_a_look("__import__('time').sleep(20)")
        p.send_signal(signal.SIGINT)
        try:
            code = p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("Ctrl+C did not stop the watch: " + said())
        self.assertEqual(code, 0, said())
        self.assertNotIn("Could not", said())
        self.assertFalse(self.state()["running"])

    @unittest.skipIf(os.name == "nt", "sends Ctrl+C as Linux and macOS do")
    def test_a_pack_that_raises_the_same_thing_itself_is_not_taken_for_ctrl_c(self):
        p, said = self.during_a_look("raise KeyboardInterrupt")
        for _ in range(100):
            if "(Broken)." in said():
                break
            time.sleep(0.2)
        self.assertIn("(Broken).", said())
        time.sleep(1)
        self.assertIsNone(p.poll(), said())                          # it goes on watching

    @unittest.skipIf(os.name == "nt", "sends Ctrl+C and a kill as Linux and macOS do")
    def test_a_failed_proof_is_printed_and_told_once(self):
        self.put(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"), "{half\n", "a")
        for _ in range(2):
            self.assertIn("cannot be read", self.run_a_moment(until="cannot be read"))
        self.assertEqual(len([t for t in self.told() if "its own proof failed" in t]), 1, self.told())

    def report(self):
        return self.run_py("doctor.py").stdout

    def start(self):
        return self.run_py("handover.py", "start", stdin=json.dumps({"source": "startup"})).stdout

    def old_look(self, running):
        path = os.path.join(self.p, ".rulestop", "state", "watch.json")
        self.put(path, json.dumps({"last_look": int(time.time()) - 600, "running": running}))

    # ---------- what the watch cannot read or understand is told, never taken for quiet ----------
    def note(self, text):
        self.put(os.path.join(self.p, ".rulestop", "state", "watch.json"), text)

    def test_only_a_field_that_begins_with_person_waits_for_you(self):
        self.did(3600)
        for words, told in (("the personal access token step", True), ("nothing; the salesperson export", True),
                            ("persona research", True), ("person-days to be counted", True), ("person", False),
                            ("`person`, to sign", False), ("The person: the price", False)):
            self.note("{}")
            self.ticket(1, waiting=words)
            said = self.watch("--once").stdout
            self.assertEqual(said.startswith("Told:"), told, words + " -> " + said)

    def test_a_ticket_only_in_a_worktree_is_seen_and_a_copy_of_a_resolved_one_is_not(self):
        other = os.path.join(self.top, "wt")
        self.sh('git worktree add -q "%s" -b w' % other)
        self.ticket(1, "resolved")
        self.did(3600)
        copy = os.path.join(other, "tickets", "01-sign.md")
        os.makedirs(os.path.dirname(copy), exist_ok=True)
        self.put(copy, "Status: claimed\nBlocked by: none\nWaiting for:\n")
        self.assertIn("Nothing to tell", self.watch("--once").stdout)
        self.put(os.path.join(other, "tickets", "02-new.md"), "Status: claimed\nBlocked by: 01\nWaiting for:\n")
        said = self.watch("--once").stdout
        self.assertIn("Told: Work stands still: 1 ticket open", said)

    # ---------- a "Blocked by" holds only when it leads to a ticket that is told or waits for the person ----------
    def told_of(self, *tickets):
        """What one look says with just these tickets: (name, blocked by[, status[, waiting for]])."""
        folder = os.path.join(self.p, "tickets")
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        for one in tickets:
            name, blocked, status, waiting = tuple(one) + ("claimed", "")[len(one) - 2:]
            self.put(os.path.join("tickets", name + ".md"),
                     "Status: %s\nBlocked by: %s\nWaiting for: %s\n" % (status, blocked, waiting))
        self.note("{}")
        self.did(3600)
        return self.watch("--once").stdout

    def assertTold(self, count, *tickets):
        said = self.told_of(*tickets)
        self.assertIn("stands still: %d ticket%s open" % (count, "" if count == 1 else "s"), said, said)

    def test_a_date_under_blocked_by_is_no_ticket_number(self):
        self.assertTold(1, ("01-a", "none (decided 2026-12-01)"), ("12-b", "none", "claimed", "person"))

    def test_a_blocker_that_does_not_exist_holds_nothing(self):
        self.assertTold(1, ("01-a", "7"))

    def test_a_sentence_under_blocked_by_holds_nothing(self):
        self.assertTold(1, ("01-a", "step 3 of the deploy"))

    def test_a_ticket_does_not_block_itself(self):
        self.assertTold(1, ("01-a", "1"))

    def test_a_cancelled_blocker_holds_nothing(self):
        self.assertTold(2, ("01-a", "2"), ("02-b", "none", "cancelled"))

    def test_two_that_block_each_other_are_told(self):
        self.assertTold(2, ("01-a", "2"), ("02-b", "1"))

    def test_a_circle_of_three_is_told(self):
        self.assertTold(3, ("01-a", "2"), ("02-b", "3"), ("03-c", "1"))

    def test_ten_ordinary_waiting_tickets_stay_quiet(self):
        you = ("09-you", "none", "claimed", "person")
        for tickets in ([you], [("01-a", "none", "claimed", "the person, to pick a colour")],
                        [("01-a", "none", "claimed", "**Person**: sign-off")], [("01-a", "9"), you],
                        [("01-a", "#9"), you], [("01-a", "9 (since 2026-12-01)"), you],
                        [("01-a", "2"), ("02-b", "9"), you], [("01-a", "2, 9"), ("02-b", "none", "resolved"), you],
                        [("01-a", "7, 9"), you], [("01-a", "2, 9"), ("02-b", "1"), you]):
            said = self.told_of(*tickets)
            self.assertIn("Nothing to tell", said, "%r -> %s" % (tickets, said))

    @unittest.skipIf(os.name == "nt", "kills as Linux and macOS do")
    def test_a_watch_killed_before_its_first_proof_ended_counts_as_running(self):
        self.put(os.path.join(self.top, "notify.py"), "import time\ntime.sleep(15)\n")
        self.put(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"), "broken\n", "a")
        self.did(10)
        p = subprocess.Popen([sys.executable, "-B", os.path.join(S, "watch.py"), "--project", self.p], cwd=self.top,
                             env=self.environment(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        try:
            time.sleep(6)
        finally:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(timeout=30)
        self.assertIs(self.state().get("running"), True)

    def test_a_last_look_ahead_of_the_clock_does_not_hide_a_dead_watch(self):
        self.note(json.dumps({"last_look": int(time.time()) + 86400, "running": True}))
        self.assertIn("Watch: not running", self.start())

    def test_a_number_in_other_words_holds_nothing(self):
        you = ("02-b", "none", "claimed", "person")
        for line in ("none, see PR #2", "2 days of CI", "nothing now (was 2)", "api repo issue 2"):
            said = self.told_of(("01-a", line), you)
            self.assertIn("stands still: 1 ticket open", said, "%r -> %s" % (line, said))
        for line in ("2 (since 2026-12-01)", "2 (the sign)", "2", "02.", "#2 (since 2026-12-01)", "ticket 2", "waits for #2", "3, 2", "3 and 2"):
            said = self.told_of(("01-a", line), you, ("03-c", "none", "claimed", "person"))
            self.assertIn("Nothing to tell", said, "%r -> %s" % (line, said))

    def test_of_two_tickets_with_one_number_a_finished_one_holds_nothing(self):
        you = ("02-b", "none", "claimed", "person")
        self.assertTold(1, ("01-a", "2"), you, ("02-z", "none", "resolved"))
        self.assertTold(1, ("01-a", "2"), ("02-a", "none", "resolved"), you)

    def test_a_record_or_settings_that_cannot_be_read_are_said_to_be_so(self):
        record = os.path.join(self.p, ".rulestop", "state", "session-record.jsonl")
        if os.path.exists(record):
            os.remove(record)
        os.makedirs(record)
        said = self.watch("--once").stdout
        self.assertIn("The record cannot be read", said)
        os.rmdir(record)
        self.did(3600)
        self.put(os.path.join(self.p, ".rulestop", "packs.json"), "{broken")
        said = self.watch("--once").stdout
        self.assertIn("packs.json cannot be read", said)
        self.fails("packs.json cannot be read")

    def test_the_page_says_where_idle_minutes_go_and_what_is_not_looked_at(self):
        with open(os.path.join(ROOT, "packs", "night-watch", "README.md"), encoding="utf-8") as f:
            page = " ".join(f.read().split())
        for words in ('`"idle_minutes"` (30) goes under `"door"`, beside `"command"`.',
                      "is not looked at, and nothing says so", "`done except tests` is not told"):
            self.assertIn(words, page)

    def test_a_note_that_cannot_be_read_is_said(self):
        for text in ("", '{"running": true, "last_lo', "[]", '{"running": true, "last_look": "x"}'):
            self.note(text)
            self.assertIn("cannot be read", self.start(), text)
            self.assertIn("cannot be read", self.report(), text)

    def test_idle_minutes_that_are_no_number_are_said(self):
        self.command(idle_minutes="10")
        self.fails("idle_minutes")

    def test_never_started_hears_nothing(self):
        self.assertNotIn("Watch:", self.report())
        self.assertNotIn("Watch: not running", self.start())

    def test_dead_is_said_and_stopped_is_not(self):
        self.old_look(True)
        self.assertIn("Watch: not running", self.report())
        self.assertIn("Watch: not running", self.start())
        self.old_look(False)
        self.assertIn("Watch: last looked", self.report())
        self.assertNotIn("Watch: not running", self.start())

    @unittest.skipIf(os.name == "nt", "sends Ctrl+C and a kill as Linux and macOS do")
    def test_a_killed_watch_still_counts_as_running(self):
        self.run_a_moment(signal.SIGKILL)
        self.assertTrue(self.state()["running"])

    def test_with_the_pack_off_nothing_new_is_written_or_said(self):
        self.run_py("setup.py", "--pack-off", "night-watch")
        self.old_look(True)
        self.assertNotIn("Watch:", self.report())
        self.assertNotIn("Watch: not running", self.start())


del Set

if __name__ == "__main__":
    unittest.main()
