"""A broken, slow or switched-off entry of checks.json never takes away what the other entries hold.
Commands are test data handed to the check: none of them is run."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S

PAY = {"name": "payroll", "tool": "Read", "match": r"payroll\.csv", "reason": "no payroll", "fix": "ask", "mode": "block"}
TOUCH = {"name": "no-rm", "match": r"rm -rf records", "reason": "keep records", "fix": "ask", "mode": "block"}
SLOW = {"name": "slow", "tool": "Read", "match": r"(a+a+)+b", "reason": "r", "fix": "f"}
AAAA = "payroll.csv." + "a" * 40


def bad(mode):
    return {"name": "bad-one", "match": "[", "reason": "r", "fix": "f", "mode": mode}


class Holds(Base):
    def entries(self, *entries, at=None):
        self.put(os.path.join(at or self.p, ".rulestop", "checks.json"), json.dumps(list(entries)))

    def hook(self, tool, ti, cwd=None, **env):
        cwd = cwd or self.p
        event = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": cwd, "tool_name": tool, "tool_input": ti,
                 "permission_mode": "default"}
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "guard.py")], cwd=cwd,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=cwd, **env), capture_output=True, text=True,
                           input=json.dumps(event))
        out = r.stdout + r.stderr
        if r.returncode == 2 or '"deny"' in out:
            return "stop", out
        return ("ask" if '"ask"' in out else "pass"), out

    def read(self, name="payroll.csv", **kw):
        return self.hook("Read", {"file_path": os.path.join(self.p, name)}, **kw)

    def test_1_an_off_check_is_not_run(self):
        for mode in ("off", "watch"):
            with self.subTest(mode):
                self.entries(PAY, dict(SLOW, mode=mode))
                self.assertEqual(self.read(AAAA)[0], "stop")

    def test_1_a_slow_blocking_check_does_not_take_the_next_one(self):
        self.entries(dict(SLOW, mode="block"), PAY)
        said, out = self.read(AAAA)
        self.assertEqual(said, "stop")
        self.assertIn("payroll", out)

    def test_1_a_slow_check_is_named(self):
        self.entries(dict(SLOW, mode="watch"))
        said, out = self.read(AAAA)
        self.assertEqual(said, "pass")
        self.assertIn('\\"slow\\"', out)

    def test_2_a_bad_entry_takes_no_other_away(self):
        for mode in ("watch", "block", "off"):
            with self.subTest(mode):
                self.entries(bad(mode), PAY)
                said, out = self.read()
                self.assertEqual(said, "stop")

    def test_2_the_person_is_told_which_entry(self):
        self.entries(bad("block"), PAY)
        said, out = self.read("other.txt")
        self.assertEqual(said, "pass")
        self.assertIn("bad-one", out)

    def test_3_a_linked_worktree_without_checks_goes_by_the_main_folders(self):
        self.entries(TOUCH)
        work = os.path.join(self.top, "work")
        r = self.sh('git add -f .rulestop/enforcement.json && git commit -qm s && git worktree add -q "%s" -b w' % work)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(work, ".rulestop", "enforcement.json")))
        self.assertFalse(os.path.isfile(os.path.join(work, ".rulestop", "checks.json")))
        self.assertEqual(self.hook("Bash", {"command": "rm -rf records"})[0], "stop")
        self.assertEqual(self.hook("Bash", {"command": "rm -rf records"}, cwd=work)[0], "stop")

    def test_4_a_broken_file_lets_no_send_out(self):
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), "[")
        tool = "mcp__slack__post_message"
        self.assertNotEqual(self.hook(tool, {"text": "hello"})[0], "pass")
        path = os.path.join(self.p, ".rulestop", "enforcement.json")
        with open(path) as f:
            c = json.load(f)
        self.put(path, json.dumps(dict(c, outbound_tools="outbox")))
        self.assertNotEqual(self.hook("mcp__mail__outbox_add", {"text": "hello"})[0], "pass")
        self.assertEqual(self.read("other.txt")[0], "pass")

    def test_13_a_broken_warning_entry_stops_and_asks_nothing(self):
        self.entries(bad("watch"), PAY)
        for tool, ti in (("Bash", {"command": "touch new.txt"}),
                         ("Write", {"file_path": os.path.join(self.p, "new.txt"), "content": "x"})):
            said, out = self.hook(tool, ti)
            self.assertEqual(said, "pass", out)
            self.assertIn("bad-one", out)

    def test_14_a_check_on_words_reads_no_file_name(self):
        self.entries({"name": "no-todo", "tool": "Write|Edit", "match": "TODO", "reason": "r", "fix": "f", "mode": "block"})
        write = lambda name, text: self.hook("Write", {"file_path": os.path.join(self.p, name), "content": text})[0]
        self.assertEqual(write("TODO-history.txt", "all done"), "pass")
        self.assertEqual(write("notes.txt", "TODO later"), "stop")
        self.entries({"name": "orders", "tool": "Write|Edit", "match": r"orders\.csv", "reason": "r", "fix": "f",
                      "mode": "block"})
        self.assertEqual(write("orders.csv", "x"), "stop")

    def test_10_a_reason_from_one_codex_session_opens_nothing_in_another(self):
        self.env.pop("CLAUDE_CODE_SESSION_ID", None)
        gate = os.path.join(S, "gate.py")
        r = subprocess.run([sys.executable, gate, "push", "the tests passed and the person asked"], cwd=self.p,
                           env=dict(self.env, CODEX_THREAD_ID="s-other"), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        push = {"command": "git push origin main"}
        self.assertEqual(self.hook("Bash", push, RULESTOP_DOOR="codex")[0], "stop")
        self.assertEqual(self.hook("Bash", push, RULESTOP_DOOR="codex", CODEX_THREAD_ID="s-other",
                                   CLAUDE_CODE_SESSION_ID="")[0], "stop")
        r = subprocess.run([sys.executable, gate, "push", "the tests passed and the person asked"], cwd=self.p,
                           env=dict(self.env, CODEX_THREAD_ID="s1"), capture_output=True, text=True)
        self.assertEqual(self.hook("Bash", push, RULESTOP_DOOR="codex")[0], "pass")

    def test_11_refused_words_do_not_land_in_the_log(self):
        self.entries({"name": "private", "tool": "Write|Edit|Bash", "match": "PRIVATE_", "reason": "r", "fix": "f",
                      "mode": "block"})
        for cmd in ("echo PRIVATE_MEETING_NOTES > notes.txt", "printf '%s' PRIVATE_MEETING_NOTES >> notes.txt",
                    "echo PRIVATE_MEETING_NOTES | tee notes.txt"):
            self.assertEqual(self.hook("Bash", {"command": cmd})[0], "stop")
        folder = os.path.join(self.p, ".rulestop", "log")
        logged = "".join(open(os.path.join(folder, n)).read() for n in os.listdir(folder))
        self.assertIn('"result": "block"', logged)
        self.assertNotIn("MEETING", logged)

    def reason(self, kind):
        self.env.pop("CLAUDE_CODE_SESSION_ID", None)
        r = self.run_py("gate.py", kind, "the tests passed and the person asked")
        self.assertEqual(r.returncode, 0, r.stderr)

    def run_line(self, cmd, use="one", event="PreToolUse"):
        event = {"hook_event_name": event, "session_id": "s1", "cwd": self.p, "tool_name": "Bash", "tool_use_id": use,
                 "tool_input": {"command": cmd}, "permission_mode": "default",
                 "transcript_path": os.path.join(self.top, "record.jsonl")}
        r = self.run_py("guard.py", stdin=json.dumps(event))
        if r.returncode == 2 or '"deny"' in r.stdout:
            return "stop"
        return "ask" if '"ask"' in r.stdout else "pass"

    LINES = (("push", "git push --set-upstream origin main", "git push origin main"),
             ("deploy", "vercel deploy --prod --set-upstream", "vercel deploy --prod"))

    def test_15_a_refused_command_spends_no_reason(self):
        self.entries({"name": "no-upstream", "match": "--set-upstream", "reason": "r", "fix": "f", "mode": "block"})
        for kind, refused, plain in self.LINES:
            with self.subTest(kind):
                self.reason(kind)
                self.assertEqual(self.run_line(refused), "stop")
                self.assertEqual(self.run_line(plain, "two"), "pass")
                self.assertEqual(self.run_line(plain, "three"), "stop")      # one reason, one act

    def test_15_an_act_asked_about_spends_only_when_it_runs(self):
        self.entries({"name": "ask-upstream", "match": "--set-upstream", "reason": "r", "fix": "f", "mode": "block",
                      "ask": True})
        for kind, asked, plain in self.LINES:
            with self.subTest(kind):
                self.reason(kind)
                self.assertEqual(self.run_line(asked, kind + "1"), "ask")    # the person says no: nothing runs
                with open(os.path.join(self.top, "record.jsonl"), "a") as f:          # as Claude Code writes it down
                    f.write(json.dumps({"message": {"content": [
                        {"type": "tool_result", "tool_use_id": kind + "1", "is_error": True}]}}) + "\n")
                self.assertEqual(self.run_line(asked, kind + "2"), "ask")    # and now yes
                self.run_line(asked, kind + "2", "PostToolUse")
                self.assertEqual(self.run_line(plain, kind + "3"), "stop")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
