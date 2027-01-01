"""A change that arrives with a pull or a branch cannot turn checks down: the kill switch, a group's mode, "default",
the main branch and the tools that count as sending stay as they were until the person accepts. A change that makes
checks stricter is taken, and the person's own edit that is not committed counts at once. The commands below are test
data or run in a made-up folder of the test's own."""
import json, os, sys, unittest

from test_ask_held import SETTINGS, AskStaysOn
from test_dayone import S

sys.path.insert(0, S)


class Pulled(unittest.TestCase):
    def held(self, was, now):
        import lib
        gone, kept = lib.taken("enforcement.json", json.dumps(was), now if isinstance(now, str) else json.dumps(now))
        return gone, kept

    BASE = {"kill": False, "gate": ["merge", "push", "deploy"],
            "groups": {"gate": "block", "protect": "block", "rules-rows": "block", "attachment": "block", "figures": "watch"}}

    def turned(self, **more):
        return dict(self.BASE, **more)

    def groups(self, **more):
        return self.turned(groups=dict(self.BASE["groups"], **more))

    def test_what_turns_checks_down_is_put_back(self):
        import lib
        every = ("gate", "protect", "rules-rows", "attachment")
        cases = [self.turned(kill=True), self.turned(groups={}), {"gate": self.BASE["gate"]},
                 self.turned(groups={g: "watch" for g in self.BASE["groups"]}),
                 self.groups(figures="off"), self.groups(**{"own-checks": "watch"}), self.groups(**{"my-check": "off"}),
                 self.groups(safety="watch"), self.turned(outbound_tools="nothing"), self.turned(main_branch="sandbox")]
        cases += [self.groups(**{g: m}) for g in every for m in ("watch", "off")]
        for now in cases:
            with self.subTest(now=now):
                gone, kept = self.held(self.BASE, now)
                self.assertTrue(gone)
                self.assertIsNot(kept.get("kill"), True)
                for group in every + ("figures", "own-checks"):
                    self.assertEqual(lib.group_mode(kept, group), lib.group_mode(self.BASE, group), group)
                for group in ("my-check", "safety"):
                    self.assertNotIn(group, kept.get("groups") or {})
                self.assertFalse(kept.get("outbound_tools") or kept.get("main_branch"))

    def test_a_named_check_or_default_that_was_set_stays(self):
        was = self.turned(default="block", groups={"my-check": "block"}, main_branch="trunk")
        for now in (self.turned(default="watch", groups={"my-check": "block"}, main_branch="trunk"),
                    self.turned(default="block", groups={}, main_branch="trunk"),
                    self.turned(default="block", groups={"my-check": "block"}, main_branch="sandbox")):
            with self.subTest(now=now):
                self.assertTrue(self.held(was, now)[0])

    def test_a_broken_or_wrong_file_switches_nothing_off(self):
        for now in ("{", "[]", '"x"', self.turned(kill="true"), self.turned(gate="push"), self.turned(groups=[]),
                    self.groups(gate="no"), self.turned(ask=0), self.turned(kil=True)):
            with self.subTest(now=now):
                gone, kept = self.held(self.BASE, now)
                self.assertTrue(gone)
                self.assertEqual(kept, self.BASE)
        import lib
        packs = json.dumps({"safety": {"on": True}})
        for now in ("{", "[]", "7"):
            self.assertEqual(lib.taken("packs.json", packs, now)[1], json.loads(packs), now)

    def test_a_stricter_change_is_taken(self):
        loose = self.turned(kill=True, default="off", groups={"gate": "off", "safety": "watch", "own-checks": "watch"})
        for was, now in ((loose, self.BASE), (self.BASE, self.turned(default="block")),
                         (self.BASE, self.groups(figures="block")), (self.BASE, self.groups(safety="block")),
                         (self.BASE, self.turned(main_branch="main")), (self.BASE, self.turned(log="checks")),
                         (self.BASE, self.turned(gate_not_asked=True, test_seconds=900)),
                         ({"groups": {"gate": "block"}}, {"groups": {"gate": "block", "protect": "block"}})):
            with self.subTest(now=now):
                self.assertEqual(self.held(was, now)[0], [])


class OverGit(AskStaysOn):
    def change(self, **more):
        c = json.loads(self.get(SETTINGS))
        c.update(more)
        self.put(SETTINGS, json.dumps(c, indent=2) + "\n")

    def refused(self):
        return self.decision("Bash", {"command": "git push"}) == "deny"

    def test_no_way_of_arriving_switches_the_gate_off(self):
        down = {"kill": {"kill": True}, "groups": {"groups": {"gate": "watch"}}}
        for what, more in down.items():
            for how in ("merge -q --ff-only other", "pull -q --ff-only . other", "rebase -q other", "checkout -q other"):
                with self.subTest(what=what, how=how):
                    self.setUp()
                    self.seen()
                    self.git("checkout -q -b other")
                    self.change(**more)
                    self.git("commit -q -a -m loosen")
                    self.git("checkout -q main")
                    self.seen()
                    self.git(how)
                    said = json.dumps(self.seen())
                    self.assertIn("--accept-settings", said)
                    self.assertTrue(self.refused())

    def test_a_stash_pop_counts_as_their_own_edit(self):
        self.seen()
        self.change(kill=True)
        self.git("stash -q")
        self.seen()
        self.git("stash pop -q")
        self.assertFalse(self.refused())          # not committed: it is in their tree, as their editor would leave it

    def test_their_own_edit_counts_at_once(self):
        self.seen()
        self.change(kill=True)
        self.assertFalse(self.refused())

    def test_a_worktree_of_a_branch_with_kill_on_is_still_refused(self):
        self.seen()
        self.git("checkout -q -b off")
        self.change(kill=True)
        self.git("commit -q -a -m kill")
        self.git("checkout -q main")
        self.seen()
        tree = os.path.join(self.top, "tree")
        self.git('worktree add -q "%s" off' % tree.replace("\\", "/"))
        self.p = tree
        self.env["CLAUDE_PROJECT_DIR"] = tree
        self.seen()
        self.assertTrue(self.refused())


for name in [n for n in dir(AskStaysOn) if n.startswith("test_")]:
    setattr(OverGit, name, None)          # they run in their own file
del AskStaysOn

if __name__ == "__main__":
    unittest.main()
