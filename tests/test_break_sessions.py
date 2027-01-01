"""Two sessions at once, a write that fails, and clocks: what should hold. Made-up data only."""
import calendar, json, os, subprocess, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_claims import Base, ROOT, S  # noqa: E402

PUSH = {"command": "git push origin main"}
SEND = "mcp__mail__send_message"
PAID = "mcp__img__generate_image"
# only this hook's time.time is moved; the system clock is left alone
SHIM = ("import os, runpy, sys, time; now = float(sys.argv[1]); time.time = lambda: now; sys.argv = sys.argv[2:]; "
        "sys.path.insert(0, os.path.dirname(sys.argv[0])); runpy.run_path(sys.argv[0], run_name='__main__')")


def mail(to="a@example.invalid", body="Hello there, reply stop to stop"):
    return {"to": to, "body": body}


class Sessions(Base):
    def setUp(self):
        super().setUp()
        for name in ("CLAUDE_CODE_SESSION_ID", "RULESTOP_DOOR", "RULESTOP_ROLE"):
            self.env.pop(name, None)

    def event(self, tool, ti, session, folder=None):
        return json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "cwd": folder or self.p,
                           "tool_name": tool, "tool_input": ti})

    @staticmethod
    def said(out, code):
        assert code in (0, 2), "the hook ended with %s: %s" % (code, out)
        if code == 2:
            return "deny"
        return (json.loads(out).get("hookSpecificOutput") or {}).get("permissionDecision", "allow") if out.strip() else "allow"

    def hook(self, tool, ti, session="s1", folder=None, before="", env=None):
        folder = folder or self.p
        cmd = [sys.executable, "-B", os.path.join(S, "guard.py")]
        if before:
            cmd = ["bash", "-c", before + '; exec "$@"', "x"] + cmd
        r = subprocess.run(cmd, cwd=folder, env=dict(self.env, CLAUDE_PROJECT_DIR=folder, **(env or {})),
                           input=self.event(tool, ti, session, folder), capture_output=True, text=True, timeout=60)
        return self.said(r.stdout, r.returncode)

    def reason(self, folder=None, session=None):
        env = dict(self.env, CLAUDE_PROJECT_DIR=folder or self.p)
        if session:
            env["CLAUDE_CODE_SESSION_ID"] = session
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "gate.py"), "push", "made-up reason"],
                           cwd=folder or self.p, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def pack(self, name, **settings):
        r = self.run_py("setup.py", "--pack", name, "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stderr)
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            chosen = json.load(f)
        chosen[name].update(settings)
        with open(path, "w") as f:
            json.dump(chosen, f)

    def put(self, name, text):
        with open(os.path.join(self.p, ".rulestop", name), "w") as f:
            f.write(text)

    def worktree(self):
        """A second session's folder, the way the README says: .rulestop/ committed, then a linked worktree."""
        r = self.sh("git add -A && git commit -qm rules && git worktree add -q ../side -b side")
        self.assertEqual(r.returncode, 0, r.stderr)
        side = os.path.join(self.top, "side")
        self.assertTrue(os.path.isfile(os.path.join(side, ".rulestop", "enforcement.json")))
        return side

    def one_use_line(self):
        self.pack("money")
        self.put("budget.json", json.dumps([{"id": "B1", "covers": [PAID], "max_uses": 1, "until": "2099-01-01",
                                             "approved_by": "person", "since": "2020-01-01T00:00:00+00:00"}]))

    def ran(self, session):
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "record.py")], cwd=self.p, env=self.env, text=True,
                           capture_output=True, input=json.dumps(
                               {"hook_event_name": "PostToolUse", "session_id": session, "cwd": self.p,
                                "tool_name": PAID, "tool_input": {}, "tool_response": "ok"}))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_worktree_shares_the_day_limit(self):
        """Was: each worktree keeps its own outreach log, so the daily limit starts again."""
        self.pack("outreach", per_day=1)
        side = self.worktree()
        self.assertEqual(self.hook(SEND, mail()), "allow")
        self.assertEqual(self.hook(SEND, mail("b@example.invalid"), "s2", side), "deny")

    def test_worktree_does_not_use_a_reason_again(self):
        """Was: the log of reasons is shared by the worktrees, the record of used ones is not."""
        side = self.worktree()
        self.reason()
        self.assertEqual(self.hook("Bash", PUSH), "allow")
        self.assertEqual(self.hook("Bash", PUSH, "s2", side), "deny")

    def test_worktree_counts_the_uses_of_a_budget_line(self):
        """Was: the record of what ran is per worktree, so max_uses starts again."""
        self.one_use_line()
        side = self.worktree()
        self.ran("s1")
        self.assertEqual(self.hook(PAID, {"prompt": "x"}), "deny")
        self.assertEqual(self.hook(PAID, {"prompt": "x"}, "s2", side), "deny")

    # ---------- at the same time ----------
    def test_sessions_sending_at_once_send_a_message_once(self):
        """Was: the outreach log is read and written with no lock between. It is a race: eight
        processes, up to six rounds, and a long log to widen the gap; it can pass by luck on a slow machine."""
        self.pack("outreach", per_day=1000)
        self.put("outreach-log.tsv", "".join("2020-01-01T10:00:00\tx%d@example.invalid\t%016d\n" % (i, i)
                                             for i in range(20000)))
        for n in range(6):
            running = [subprocess.Popen([sys.executable, "-B", os.path.join(S, "guard.py")], cwd=self.p, env=self.env,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                       for _ in range(8)]
            time.sleep(0.7)
            for k, p in enumerate(running):
                p.stdin.write(self.event(SEND, mail("r%d@example.invalid" % n), "s%d" % k))
                p.stdin.close()
                p.stdin = None
            answers = [self.said(p.communicate(timeout=90)[0], p.returncode) for p in running]
            self.assertLessEqual(answers.count("allow"), 1, "round %d: %s" % (n, answers))

    def test_jobs_asked_at_once_are_all_kept(self):
        """Was: budget.py reads and rewrites budget.json with no lock, so requests are lost and two
        sessions are told the same job number. A race, tried over five rounds."""
        self.pack("money")
        for _ in range(5):
            self.put("budget.json", "[]")
            running = [subprocess.Popen([sys.executable, "-B", os.path.join(S, "budget.py"), "ask", "--for", "job %d" % k,
                                         "--tokens", "1000", "--until", "2099-01-01"], cwd=self.p, env=self.env,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for k in range(8)]
            told = [p.communicate(timeout=90)[0].split()[0] for p in running]
            self.assertEqual(len(set(told)), 8, told)
            with open(os.path.join(self.p, ".rulestop", "budget.json")) as f:
                self.assertEqual(len(json.load(f)), 8)

    def test_one_sessions_reason_does_not_cover_another(self):
        """Was: a logged reason names no session, so whoever pushes first uses it."""
        self.reason(session="s1")
        self.assertEqual(self.hook("Bash", PUSH, "s2"), "deny")
        self.assertEqual(self.hook("Bash", PUSH, "s1"), "allow")

    def test_a_use_still_running_counts(self):
        """Was: a use is counted only after it has run, so a second session starts it meanwhile."""
        self.one_use_line()
        self.assertEqual(self.hook(PAID, {"prompt": "x"}, "s1"), "allow")
        self.assertEqual(self.hook(PAID, {"prompt": "y"}, "s2"), "deny")

    def two_use_line(self):
        self.one_use_line()
        path = os.path.join(self.p, ".rulestop", "budget.json")
        with open(path) as f:
            lines = json.load(f)
        lines[0]["max_uses"] = 2
        self.put("budget.json", json.dumps(lines))

    def test_a_use_that_ran_is_counted_once(self):
        self.two_use_line()
        self.assertEqual(self.hook(PAID, {"prompt": "x"}, "s1"), "allow")
        self.ran("s1")
        self.assertEqual(self.hook(PAID, {"prompt": "y"}, "s2"), "allow")
        self.assertEqual(self.hook(PAID, {"prompt": "z"}, "s3"), "deny")

    def test_a_session_may_try_its_own_call_again(self):
        self.one_use_line()
        self.assertEqual(self.hook(PAID, {"prompt": "x"}, "s1"), "allow")
        self.assertEqual(self.hook(PAID, {"prompt": "x"}, "s1"), "allow")

    def test_a_use_whose_end_never_comes_is_let_go(self):
        self.one_use_line()
        self.assertEqual(self.hook(PAID, {"prompt": "x"}, "s1"), "allow")
        path = os.path.join(self.p, ".rulestop", "state", "money-pending.json")
        with open(path) as f:
            notes = json.load(f)
        with open(path, "w") as f:
            json.dump({k: [[s, t - 3600] for s, t in v] for k, v in notes.items()}, f)
        self.assertEqual(self.hook(PAID, {"prompt": "y"}, "s2"), "allow")

    # ---------- a write that fails ----------
    @unittest.skipIf(os.name == "nt", "the failed write is made with ulimit")
    def test_a_failed_write_does_not_forget_a_used_reason(self):
        """Was: the state file is emptied before it is written, so the used reason counts again.
        ulimit -f 0 makes every write fail here, as a stand-in for no room left."""
        self.reason()
        self.assertEqual(self.hook("Bash", PUSH), "allow")
        self.assertEqual(self.hook("Bash", PUSH, before="ulimit -f 0"), "deny")
        self.assertEqual(self.hook("Bash", PUSH), "deny")

    def test_a_send_is_not_let_through_when_the_pack_breaks(self):
        """Was: the pack's error is logged and the send goes on, with no second pass and no word."""
        self.pack("outreach", second_pass=True)
        self.assertEqual(self.hook(SEND, mail()), "deny")
        waiting = os.path.join(self.p, ".rulestop", "state", "outreach-waiting.json")
        os.remove(waiting)
        os.mkdir(waiting)                                   # a file that cannot be written
        self.assertEqual(self.hook(SEND, mail()), "deny")

    # ---------- clocks ----------
    def test_an_hour_old_reason_written_in_another_zone_is_stale(self):
        """Was: the offset written with the time is not read."""
        self.env["TZ"] = "UTC0"
        an_hour_ago_in_utc_plus_1 = time.strftime("%Y-%m-%dT%H:%M:%S+0100", time.gmtime())
        self.put("gate-log.tsv", an_hour_ago_in_utc_plus_1 + "\tpush\tmade-up reason\t\t\n")
        self.assertEqual(self.hook("Bash", PUSH), "deny")

    @unittest.skipIf(os.name == "nt", "the zone rule is a Unix one")
    def test_a_fresh_reason_counts_when_the_clocks_go_back(self):
        """Was: in the repeated autumn hour a reason two minutes old is read as 62 minutes old."""
        self.put("gate-log.tsv", "2026-11-01T01:05:00-0500\tpush\tmade-up reason\t\t\n")
        now = calendar.timegm((2026, 11, 1, 6, 7, 0))
        r = subprocess.run([sys.executable, "-B", "-c", SHIM, str(now), os.path.join(S, "guard.py")], cwd=self.p,
                           env=dict(self.env, TZ="EST5EDT,M3.2.0,M11.1.0"), input=self.event("Bash", PUSH, "s1"),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(self.said(r.stdout, r.returncode), "allow")


if __name__ == "__main__":
    unittest.main()
