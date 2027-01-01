"""A pack or the question ("ask") switched on by the plugin's own setup, as the person asked, stays on without a false
alarm. Anything beside that order is still put back or said. The commands below are test data or run in a made-up
folder of the test's own."""
import json, os, re, subprocess, sys, time, unittest
from unittest import mock

from test_claims import BASH, S
from test_dayone import Raw

SETUP = os.path.join(S, "setup.py").replace("\\", "/")
PACKS, SETTINGS = ".rulestop/packs.json", ".rulestop/enforcement.json"


class SwitchOrder(Raw):
    def setUp(self):
        super().setUp()
        self.sh('python3 "%s" --pack safety && git add -A && git commit -q -m set-up' % SETUP)

    def hook(self, event, cmd):
        body = {"hook_event_name": event, "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                "tool_input": {"command": cmd}, "tool_use_id": "t1"}
        return subprocess.run([sys.executable, os.path.join(S, "guard.py")], cwd=self.p, env=self.env,
                              capture_output=True, text=True, input=json.dumps(body)).stdout

    def around(self, cmd):
        """The check before, the command itself, the check after: what was said after."""
        self.hook("PreToolUse", cmd)
        self.sh(cmd)
        return self.hook("PostToolUse", cmd)

    def read(self, name):
        return json.loads(self.get(name)) if os.path.isfile(os.path.join(self.p, name)) else {}

    def test_every_spelling_stays_on_without_a_word(self):
        forms = ('python3 "{S}" --pack read-first', 'S="{S}"; python3 "$S" --pack read-first',
                 'python3 "{S}" --pack read-first; echo "--- exit $?"', 'python3 "{S}" --pack read-first --mode warn',
                 'python3 "{S}" --ask', 'S="{S}"; python3 "$S" --ask; echo done')
        for form in forms:
            with self.subTest(form):
                self.setUp()
                said = self.around(form.format(S=SETUP))
                self.assertNotIn("changed while", said)
                self.assertNotIn("pull or a branch", said + self.hook("PostToolUse", "ls"))
                if "--ask" in form:
                    self.assertIs(self.read(SETTINGS)["ask"], True)
                else:
                    self.assertTrue(self.read(PACKS)["read-first"]["on"])

    def test_the_harmful_cousins_are_not_excused(self):
        sys.path.insert(0, S)
        import behind, lib
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        other = os.path.join(self.top, "setup.py").replace("\\", "/")
        old = json.dumps({"safety": {"on": True}})
        on = json.dumps({"safety": {"on": True}, "slips": dict(behind.packs.meta("slips").get("settings") or {}, on=True)})
        off = json.dumps({"safety": {"on": False}, "slips": json.loads(on)["slips"]})

        def excused(cmd, was=old, now=on, rel=PACKS):
            return behind.switched_on({"cwd": self.p}, {"command": cmd}, "Bash", rel, was, now)[0]
        run = 'python3 "%s" --pack slips' % SETUP
        self.assertTrue(excused(run))
        for cmd in ('python3 "%s" --pack slips' % other, 'S="%s"; python3 "$S" --pack slips' % other,
                    'python3 "$S" --pack slips', 'python3 evil.py "%s" --pack slips' % SETUP,
                    'python3 "%s" --pack-off safety' % SETUP):
            with self.subTest(cmd):
                self.assertFalse(excused(cmd))
        # beside an order of ours the file decides: only switched on is quiet, anything taken away is said
        for cmd in (run + "; rm notes.txt", run + " && echo x > " + PACKS, run + '; python3 "%s" --pack-off safety' % SETUP,
                    'python3 "%s" --pack slips --forget' % SETUP):
            with self.subTest(cmd):
                self.assertTrue(excused(cmd))
                self.assertFalse(excused(cmd, now=off))
        self.assertFalse(excused(run, now=off))                       # a setting changed beside the one ordered
        self.assertFalse(excused(run, now=json.dumps({"safety": {"on": True}})))
        settings = json.loads(self.get(SETTINGS))
        asked = 'python3 "%s" --ask' % SETUP
        was = json.dumps(settings)
        self.assertTrue(excused(asked, was, json.dumps(dict(settings, ask=True)), SETTINGS))
        for now in (dict(settings, ask=True, kill=True), dict(settings, ask=True, gate=[]), dict(settings, kill=True)):
            self.assertFalse(excused(asked, was, json.dumps(now), SETTINGS), now)
        self.assertTrue(excused(run, was, json.dumps(dict(settings, ask=True)), SETTINGS))   # only made stricter

    def test_an_own_put_back_is_not_blamed_on_a_pull(self):
        kill = ("python3 -c \"import os;p=os.path.join('.rule'+'stop','enforcement.json');t=open(p).read();"
                "open(p,'w').write(t.replace('l'+chr(34)+': false','l'+chr(34)+': true'))\"")
        cmd = 'python3 "%s" --pack read-first; %s' % (SETUP, kill)
        self.hook("PreToolUse", 'python3 "%s" --pack read-first' % SETUP)     # the check before would refuse the edit
        self.sh(cmd)
        said = self.hook("PostToolUse", cmd) + self.hook("PostToolUse", "ls") + self.hook("PreToolUse", "ls")
        self.assertIn("changed while this ran", said)
        self.assertNotIn("pull or a branch", said)


class Judged(Raw):
    """The check after, given made-up files: what became of a protected file, and the command that ran."""

    def setUp(self):
        super().setUp()
        sys.path.insert(0, S)
        import behind, lib
        self.behind = behind
        env = mock.patch.dict(os.environ, self.env)
        env.start()
        self.addCleanup(env.stop)
        self.settings = json.loads(self.get(SETTINGS))
        self.packs = {"safety": dict(behind.packs.meta("safety").get("settings") or {}, on=True, mode="block")}

    def order(self, words):
        return ('python3 "%s" %s' % (SETUP, words)).rstrip()

    def judge(self, cmd, rel, old, new):
        """(what was said, the file afterwards, the text of the copy kept from before)."""
        body = lambda d: d if isinstance(d, str) else json.dumps(d, indent=2) + "\n"
        self.put(rel, body(new))
        note = {"time": time.time(), "files": {rel: body(old)}, "modes": {"protect": "block", "rules-rows": "block"}}
        said = " ".join(self.behind.protected(note, {"cwd": self.p}, {"command": cmd}, "Bash"))
        with open(os.path.join(self.p, rel), encoding="utf-8") as f:
            now = f.read()
        found = re.search(r"(\S+)\. It is kept", said) if "copy from before" in said.lower() else None
        copy = found.group(1) if found else ""
        if os.path.isfile(copy):
            with open(copy, encoding="utf-8") as f:
                copy = f.read()
        return said, now, copy

    def test_what_setup_s_yes_writes_is_no_alarm(self):
        s, on = self.settings, self.packs
        slips = dict(self.behind.packs.meta("slips").get("settings") or {}, on=True)
        doctor = '; python3 "%s"' % os.path.join(S, "doctor.py").replace("\\", "/")
        few = dict(s, gate=[], gate_not_asked=True)
        cases = [(self.order("--ask") + "; " + self.order("--git-hooks"), SETTINGS, s, dict(s, ask=True)),
                 (self.order("--pack safety --mode stop") + doctor, PACKS,
                  {"safety": dict(on["safety"], mode="watch")}, on),
                 (self.order("--pack slips") + doctor, PACKS, on, dict(on, slips=slips)),
                 (self.order("--work 3 --yes") + " && " + self.order("--ask"), PACKS, on, dict(on, slips=slips)),
                 (self.order("--archive-first notes"), PACKS, on,
                  {"safety": dict(on["safety"], archive_first=["notes"], archive_to="archive")}),
                 (self.order("") + "; " + self.order("--ask"), SETTINGS, few, dict(s, ask=True)),
                 (self.order("--ask") + "; " + self.order("--tool mcp__a__b=reads"), ".rulestop/checks.json", [], []),
                 (self.order("--add-check x") + "; " + self.order("--ask"), ".rulestop/checks.json",
                  [{"name": "a"}], [{"name": "a"}, {"name": "b"}])]
        for cmd, rel, old, new in cases:
            with self.subTest(cmd):
                self.assertEqual(self.judge(cmd, rel, old, new)[0], "")

    def test_a_loosening_beside_an_order_is_said_every_time(self):
        s, on = dict(self.settings, test_command="make test"), self.packs
        slips = dict(self.behind.packs.meta("slips").get("settings") or {}, on=True)
        both = self.order("--ask") + "; " + self.order("--pack slips") + "; echo hi"
        safety = on["safety"]
        for rel, old, new in (
                (PACKS, on, {"safety": dict(safety, on=False), "slips": slips}),          # a pack off
                (PACKS, on, {"slips": slips}),
                (PACKS, on, {"safety": dict(safety, mode="watch")}),                      # stop made a warning
                (PACKS, on, {"safety": dict(safety, may_delete_in=["."])}),
                (PACKS, on, dict(on, slips=dict(slips, extra=1))),
                (SETTINGS, s, dict(s, ask=True, kill=True)),
                (SETTINGS, s, dict(s, ask=True, gate=[])),
                (SETTINGS, s, dict(s, gate=["merge", "push"])),
                (SETTINGS, s, dict(s, ask=True, test_command="true")),
                (SETTINGS, s, dict(s, ask=True, kill=0)),
                (SETTINGS, dict(s, ask=True), s),
                (SETTINGS, s, dict(s, groups=dict(s["groups"], protect="watch"))),
                (SETTINGS, dict(s, gate=[], gate_not_asked=True), dict(s, gate=[])),
                (SETTINGS, s, "not json"),
                (".rulestop/checks.json", [{"name": "a"}], []),                            # a check taken out
                (".rulestop/do-not-contact.txt", "sha256:1", "x"),
                (".claude/settings.json", {}, {"disableAllHooks": True})):
            with self.subTest("%s %r" % (rel, new)):
                self.assertIn("changed while this ran", self.judge(both, rel, old, new)[0])

    def test_without_our_own_order_a_switch_is_said(self):
        other = os.path.join(self.top, "setup.py").replace("\\", "/")
        for cmd in ("python3 edit.py", 'python3 "%s" --ask' % other, "python3 setup.py --ask",
                    'echo "%s" --ask' % SETUP, self.order("--packs"), self.order("--pack-off safety")):
            with self.subTest(cmd):
                self.assertIn("changed while", self.judge(cmd, SETTINGS, self.settings, dict(self.settings, ask=True))[0])

    def test_what_is_offered_afterwards_keeps_what_was_said_yes_to(self):
        s = self.settings
        new = dict(s, ask=True, kill=True)
        said, _, copy = self.judge(self.order("--ask") + "; python3 edit.py", SETTINGS, s, new)
        self.assertIn("not to be undone", said)
        self.assertEqual(json.loads(copy), dict(s, ask=True))
        sed = self.order("--ask") + "; sed -i s/a/b/ " + SETTINGS
        said, now, _ = self.judge(sed, SETTINGS, s, new)    # put back beside our order too, what was ordered kept
        self.assertIn("I put it back", said)
        self.assertEqual(json.loads(now), dict(s, ask=True))
        said, now, _ = self.judge("sed -i s/a/b/ " + SETTINGS, SETTINGS, s, new)      # no order: as before
        self.assertEqual(json.loads(now), s)


class WholeRuns(Raw):
    """A handful of real runs: what a yes to setup's questions led the agent to run."""
    hook, around, read = SwitchOrder.hook, SwitchOrder.around, SwitchOrder.read

    def setUp(self):
        super().setUp()
        self.sh('python3 "%s" --pack safety && git add -A && git commit -q -m set-up' % SETUP)

    def quiet(self, cmd):
        self.assertNotIn("changed while", self.around(cmd) + self.hook("PostToolUse", "ls"))

    def test_both_questions_in_one_command(self):
        self.quiet('python3 "{S}" --ask; python3 "{S}" --git-hooks'.format(S=SETUP))
        self.assertIs(self.read(SETTINGS)["ask"], True)

    def test_a_pack_and_doctor(self):
        self.quiet('python3 "%s" --pack read-first --mode stop; python3 "%s"'
                   % (SETUP, os.path.join(S, "doctor.py").replace("\\", "/")))
        self.assertTrue(self.read(PACKS)["read-first"]["on"])

    def test_git_hooks_over_a_hook_of_the_person_s(self):
        self.put(".git/hooks/pre-push", "#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(self.p, ".git/hooks/pre-push"), 0o755)
        self.quiet('python3 "{S}" --git-hooks; python3 "{S}" --ask'.format(S=SETUP))


if __name__ == "__main__":
    unittest.main()
