"""A pack, check or stop that was on and is now off or gone, by no script of ours, is said once at the next call."""
import json, os, shutil, sys, unittest

from test_claims import S, Base

TOLD = "No Rulestop script did this"
CHECK = {"name": "no-publish", "match": r"(^|[;&|\n]\s*)npm\s+publish(?=\s|$)", "reason": "r", "fix": "f", "mode": "block"}


class Told(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)
        self.assertEqual(self.run_py("setup.py", "--pack", "safety", "--mode", "stop").returncode, 0)
        r = self.run_py("setup.py", "--add-check", json.dumps(CHECK), "--stop", "npm publish", "--pass", "npm install")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.said()

    def path(self, name="packs.json"):
        return os.path.join(self.p, ".rulestop", name)

    def now(self, name="packs.json"):
        with open(self.path(name), encoding="utf-8") as f:
            return json.load(f)

    def by_hand(self, value, name="packs.json"):
        """A person's editor or a program: the two look the same."""
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(value if isinstance(value, str) else json.dumps(value))

    def outside(self):
        """2 while the Safety pack refuses a delete outside the project."""
        return self.bash("rm -rf " + os.path.join(self.top, "elsewhere")).returncode

    def said(self):
        r = self.bash("ls")
        return r.stdout + r.stderr

    def back(self):
        return self.typed("--switch-on-again")

    def settings_now(self):
        out = {}
        for name in ("packs.json", "checks.json", "enforcement.json"):
            with open(self.path(name), encoding="utf-8") as f:
                out[name] = f.read()
        return out

    def test_with_no_terminal_the_list_is_shown_and_nothing_changes(self):
        self.by_hand("{}")
        self.said()
        before = self.settings_now()
        for env in ({}, {"CLAUDECODE": "1"}):
            self.env.pop("CLAUDECODE", None)
            self.env.update(env)
            r = self.run_py("setup.py", "--switch-on-again", stdin="yes\n")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('the pack "safety"', r.stdout)
            self.assertIn("Nothing was changed", r.stdout)
            self.assertEqual(self.settings_now(), before)

    def test_only_yes_brings_back_and_only_what_was_listed(self):
        self.by_hand("{}")
        self.said()
        before = self.settings_now()
        for reply in ("no", "y", ""):
            out = self.typed("--switch-on-again", reply=reply)
            self.assertIn('the pack "safety"', out)
            self.assertIn("Nothing was changed", out)
            self.assertEqual(self.settings_now(), before)
        self.typed("--switch-on-again", reply="yes")
        after = self.settings_now()
        self.assertEqual(self.on(), ["safety"])
        self.assertEqual([after[n] for n in ("checks.json", "enforcement.json")],
                         [before[n] for n in ("checks.json", "enforcement.json")])

    def test_a_later_edit_by_hand_is_left_out_of_the_list(self):
        for later in ({"safety": {"on": False}}, {"safety": {"on": True, "mode": "warn"}}):
            for seen in (True, False):
                with self.subTest(later=later, a_call_saw_it=seen):
                    self.run_py("setup.py", "--pack", "safety", "--mode", "stop")
                    self.by_hand("{}")
                    self.said()
                    self.by_hand(later)
                    if seen:
                        self.said()
                    self.assertNotIn("safety", self.back())
                    self.assertEqual(self.now(), later)

    def test_a_pack_emptied_off_or_removed_is_said_once_with_since_when_and_the_line(self):
        for how in ("{}", '{"safety": {"on": false}}', '{"safety": {"on": true, "mode": "warn"}}'):
            with self.subTest(how):
                self.by_hand(how)
                said = self.said()
                for word in ('pack \\"safety\\"', TOLD, "UTC", "--switch-on-again"):
                    self.assertIn(word, said)
                self.assertNotIn(TOLD, self.said())
                self.assertEqual(self.outside(), 0)             # the person's own edit counts
                self.assertIn('"safety"', self.back())
                self.assertEqual(self.outside(), 2)

    def test_a_removed_file_that_was_never_committed_stays_in_force_as_before(self):
        os.remove(self.path())
        self.assertEqual(self.outside(), 2)

    def test_a_check_and_a_stop_taken_away_and_put_back(self):
        self.by_hand([], "checks.json")
        self.by_hand(dict(self.now("enforcement.json"), kill=True), "enforcement.json")
        said = self.said()                                  # both before the person has heard of either
        self.assertIn('your check \\"no-publish\\"', said)
        self.assertIn("kill", said)
        self.back()
        self.assertEqual(self.outside(), 2)
        self.assertEqual(self.bash("npm publish").returncode, 2)

    def test_what_is_stricter_or_only_looser_rings_nowhere(self):
        for name, value in (("packs.json", dict(self.now(), money={"on": True})),
                            ("checks.json", [CHECK, dict(CHECK, name="more")]),
                            ("enforcement.json", dict(self.now("enforcement.json"), ask=True)),
                            ("packs.json", {"safety": {"on": True, "mode": "stop", "may_delete_in": ["~/x"]}, "money": {"on": True}})):
            with self.subTest(name, value=value):
                self.by_hand(value, name)
                self.assertNotIn(TOLD, self.said())

    def test_the_persons_own_scripts_ring_nowhere(self):
        for args in (("--pack-off", "safety"), ("--pack", "safety", "--mode", "stop"),
                     ("--pack", "safety", "--mode", "warn"), ("--pack", "money")):
            with self.subTest(args):
                self.assertEqual(self.run_py("setup.py", *args).returncode, 0)
                self.assertNotIn(TOLD, self.said())

    def test_a_script_in_between_does_not_swallow_it(self):
        self.by_hand("{}")
        self.run_py("setup.py", "--pack", "money")
        self.assertIn(TOLD, self.said())

    def test_the_hook_after_a_command_does_not_use_it_up(self):
        self.by_hand("{}")
        self.run_py("guard.py", "--event", "post", stdin=json.dumps(
            {"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": "ls"}, "tool_response": {}}))
        self.assertIn(TOLD, self.said())

    def on(self):
        return sorted(k for k, v in self.now().items() if v.get("on"))

    def test_a_later_choice_by_our_script_wins(self):
        for later, want in (((("--pack", "safety"), ("--pack-off", "safety")), []),
                            ((("--pack-off", "safety"),), []),
                            ((("--pack", "safety", "--mode", "warn"),), ["safety"])):
            with self.subTest(later):
                self.run_py("setup.py", "--pack", "safety", "--mode", "stop")
                self.by_hand("{}")
                self.said()
                for args in later:
                    self.assertEqual(self.run_py("setup.py", *args).returncode, 0)
                self.back()
                self.assertEqual(self.on(), want)
                self.assertNotEqual(self.now().get("safety", {}).get("mode"), "block" if want else None)

    def test_what_was_told_and_left_off_stays_off(self):
        self.run_py("setup.py", "--pack", "money")
        self.by_hand(dict(self.now(), safety={"on": False}))
        self.assertIn(TOLD, self.said())                      # and the person lets it be
        self.by_hand(dict(self.now(), money={"on": False}))
        self.assertIn(TOLD, self.said())
        self.back()
        self.assertEqual(self.on(), ["money"])

    def test_the_agent_is_refused_switching_on_again(self):
        script = os.path.join(S, "setup.py")
        self.assertRefused(self.bash('python3 "%s" --switch-on-again' % script), "switch")

    def test_our_own_orders_are_not_told_also_inside_claude_code(self):
        self.env["CLAUDECODE"] = "1"                          # typed with ! in Claude Code
        for args in (("--pack-off", "safety"), ("--pack", "safety", "--mode", "warn")):
            self.assertEqual(self.run_py("setup.py", *args).returncode, 0)
            self.assertNotIn(TOLD, self.said())

    def test_our_own_changes_to_a_check_are_not_told(self):
        import pty
        for args in (("--change-check", json.dumps(dict(CHECK, mode="watch"))), ("--remove-check", "no-publish")):
            with self.subTest(args):
                out = self.typed(*args)
                self.assertNotIn(TOLD, self.said(), out)
                self.assertNotIn("no-publish" if args[0] == "--remove-check" else '"block"',
                                 open(self.path("checks.json")).read(), out)

    def typed(self, *args, reply="yes"):
        """As the person does it: in a terminal, with their yes."""
        import pty
        pid, fd = pty.fork()
        if not pid:
            os.chdir(self.p)
            os.execvpe(sys.executable, [sys.executable, os.path.join(S, "setup.py"), *args], self.env)
        out, answered = b"", False             # an empty reply is a bare return
        while True:
            try:
                got = os.read(fd, 1024)
            except OSError:
                break
            if not got:
                break
            out += got
            if not answered and b"yes" in out.lower() and out.rstrip().endswith(b":"):
                os.write(fd, reply.encode() + b"\n")
                answered = True
        os.waitpid(pid, 0)
        return out.decode("utf-8", "replace")

    def test_the_whole_folder_gone_is_told_once_and_said_truly(self):
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        said = self.said()
        self.assertIn("is gone", said)
        self.assertNotIn("is gone", self.said())
        self.assertEqual(self.outside(), 2)
        self.assertIn("still in force", self.back())

    def test_a_broken_packs_file_is_said_once_and_does_not_replace_what_was_seen(self):
        self.by_hand("{ broken")
        self.assertIn("cannot be read", self.said())
        self.assertNotIn(TOLD, self.said())
        self.by_hand("{}")
        self.assertIn('pack \\"safety\\"', self.said())

    def test_two_sessions_a_new_computer_and_a_branch_with_more(self):
        self.sh("git add -A && git commit -qm set && git switch -qc other")
        self.by_hand(dict(self.now(), money={"on": True}))
        self.sh("git commit -qam more")
        for session in ("s2", "s1"):
            r = self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
                {"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p, "tool_name": "Bash",
                 "tool_input": {"command": "ls"}}))
            self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.env["RULESTOP_MEMORY"] = os.path.join(self.top, "other-computer")
        self.assertNotIn(TOLD, self.said())


if __name__ == "__main__":
    unittest.main()
