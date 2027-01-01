"""A check of the person's own that ends in an error is put to them by name, and the others still run.
Commands are test data handed to the check: none of them is run."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S

# the guard with the check named "first-check" (or "second-check"), or one step before them all, made to fail on purpose
FAILING = """import sys
sys.path.insert(0, %(s)r)
import guard
def boom(*a, **k): raise RuntimeError("planted")
real = guard.own_hit
def own_hit(c, *a):
    return boom() if c["name"] in %(names)r else real(c, *a)
guard.own_hit = own_hit
if %(outside)r: guard.told_no_mode = boom
sys.argv = [%(guard)r]
sys.exit(guard.main())
"""
CHECKS = [{"name": "first-check", "files": r"photo\.jpg$", "never": "delete", "reason": "never delete the photo", "fix": "ask",
           "mode": "block"},
          {"name": "second-check", "files": r"records/", "never": "delete", "reason": "never delete records", "fix": "ask",
           "mode": "block"}]
BASH = lambda cmd: ("Bash", {"command": cmd})


class OwnFails(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.p, "records"))
        self.put(os.path.join(self.p, "records", "a.csv"), "x\n")
        self.entries(CHECKS)

    def entries(self, entries):
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), json.dumps(entries))

    def failing(self, call, names=("first-check",), mode="default", outside=False):
        code = FAILING % {"s": S, "names": names, "outside": outside, "guard": os.path.join(S, "guard.py")}
        tool, ti = call
        event = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool,
                 "tool_input": ti, "permission_mode": mode}
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, env=self.env, capture_output=True, text=True,
                           input=json.dumps(event))
        if r.returncode == 2 or '"deny"' in r.stdout:
            return "stop", r.stdout + r.stderr
        if '"ask"' in r.stdout:
            return "ask", r.stdout + r.stderr
        return "pass", r.stdout + r.stderr

    def test_the_next_check_still_refuses(self):
        said, out = self.failing(BASH("rm records/a.csv"))
        self.assertEqual(said, "stop", out)
        self.assertIn("second-check says: never delete records", out)

    def test_a_change_is_a_question_with_the_checks_name_every_time(self):
        for command in ("rm build/tmp.log", "rm photo.jpg", "touch new.txt"):
            for _ in range(2):
                with self.subTest(command):
                    said, out = self.failing(BASH(command))
                    self.assertEqual(said, "ask", out)
                    self.assertIn('Your check \\"first-check\\" could not run (RuntimeError)', out)

    def test_refused_where_nobody_can_answer(self):
        said, out = self.failing(BASH("rm build/tmp.log"), mode="bypassPermissions")
        self.assertEqual(said, "stop", out)
        self.assertIn('Your check \\"first-check\\" could not run', out)

    def test_a_read_passes_without_a_word(self):
        for call in (BASH("ls"), BASH("cat records/a.csv"), ("Read", {"file_path": "records/a.csv"})):
            with self.subTest(call):
                self.assertEqual(self.failing(call), ("pass", ""))

    def test_two_that_fail_make_one_question(self):
        said, out = self.failing(BASH("touch new.txt"), names=("first-check", "second-check"))
        self.assertEqual(said, "ask", out)
        self.assertIn('Your check \\"first-check\\" and your check \\"second-check\\" could not run', out)

    def test_a_check_on_warn_or_off_keeps_its_setting(self):
        for mode in ("watch", "off"):
            with self.subTest(mode):
                self.entries([dict(CHECKS[0], mode=mode), CHECKS[1]])
                said, out = self.failing(BASH("rm build/tmp.log"), mode="bypassPermissions")
                self.assertEqual(said, "pass", out)
                self.assertNotIn("could not run", out)

    def test_an_error_before_the_first_check_is_not_silence(self):
        said, out = self.failing(BASH("touch new.txt"), names=(), outside=True)
        self.assertEqual(said, "ask", out)
        self.assertIn("Your own checks could not run", out)
        self.assertEqual(self.failing(BASH("ls"), names=(), outside=True), ("pass", ""))

    def test_with_no_failing_check_nothing_changes(self):
        self.assertEqual(self.failing(BASH("rm build/tmp.log"), names=()), ("pass", ""))
        self.assertEqual(self.failing(BASH("rm records/a.csv"), names=())[0], "stop")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
