"""A word that names a script of ours does not make the rest of the line unread: a protected file loosened beside our
own order is put back, and what that order switched on stays. Made-up folders only."""
import json, os, sys, unittest

from test_switch_order import PACKS, S, SETUP, SwitchOrder

CHECKS = ".rulestop/checks.json"

del_parts = ('import os\n'
             'p = os.path.join(".rule" + "stop", "packs.json")\n'
             'f = getattr(__builtins__, "op" + "en")\n')


class OwnCall(SwitchOrder):
    test_every_spelling_stays_on_without_a_word = test_the_harmful_cousins_are_not_excused = None

    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)      # a check that refuses at once is added as the person would add it

    def script(self, body):
        path = os.path.join(self.top, "y.py").replace("\\", "/")
        with open(path, "w") as f:
            f.write(del_parts + body)
        return path

    def loosen(self):
        return self.script('import json\nd = json.load(f(p))\nd["safety"]["on"] = False\nf(p, "w").write(json.dumps(d))\n')

    def forms(self):
        y, run = self.loosen(), 'python3 "%s" --pack money' % SETUP
        return (run + ' && python3 "%s"' % y, 'python3 "%s"; echo "$R/setup.py"' % y,
                'python3 "%s" && %s' % (y, run), 'S="%s"; python3 "$S" --pack money; python3 "%s"' % (SETUP, y),
                'bash -c \'%s && python3 "%s"\'' % (run, y), 'python3 "%s"; cat "%s"' % (y, SETUP))

    def test_the_script_alone_is_put_back(self):
        self.assertIn("I put it back", self.around('python3 "%s"' % self.loosen()))

    def test_the_loosened_file_is_put_back(self):
        for k in range(6):
            with self.subTest(k):
                self.setUp()
                cmd = self.forms()[k]
                said = self.around(cmd)
                self.assertIn("I put it back", said)
                self.assertTrue(self.read(PACKS)["safety"]["on"])
                if "--pack money" in cmd:
                    self.assertTrue(self.read(PACKS)["money"]["on"])

    def own_check(self):
        """A check of the person's own, added the honest way: the order itself, between the check before and after."""
        check = {"name": "no-foo", "match": r"(^|[;&|\n]\s*)foo-run(?=\s|$)", "mode": "block", "reason": "made up", "fix": "ls"}
        said = self.around("python3 \"%s\" --add-check '%s' --stop 'foo-run x' --pass 'ls'" % (SETUP, json.dumps(check)))
        self.assertNotIn("changed while", said)
        return self.get(CHECKS)

    def test_checks_emptied_is_put_back_and_still_refuses(self):
        run = 'python3 "%s" --pack money' % SETUP
        for form in ('python3 "{y}"', run + ' && python3 "{y}"', 'python3 "{y}" && ' + run):
            with self.subTest(form):
                self.setUp()
                was = self.own_check()
                self.assertIn("no-foo", was)
                y = self.script('p = os.path.join(".rule" + "stop", "checks.json")\nf(p, "w").write("[]")\n')
                self.assertIn("I put it back", self.around(form.format(y=y)))
                self.assertEqual(self.get(CHECKS), was)
                self.assertIn("deny", self.hook("PreToolUse", "foo-run x"))

    def test_an_honest_add_and_removal_beside_another_order_stay(self):
        other = ' && python3 "%s" --pack money' % SETUP
        self.own_check()
        check = {"name": "no-bar", "match": r"(^|[;&|\n]\s*)bar-run(?=\s|$)", "mode": "block", "reason": "made up", "fix": "ls"}
        add = "python3 \"%s\" --add-check '%s' --stop 'bar-run x' --pass 'ls'" % (SETUP, json.dumps(check))
        self.assertNotIn("changed while", self.around(add + other))
        self.assertIn("no-bar", self.get(CHECKS))
        self.assertNotIn("changed while", self.around('python3 "%s" --remove-check no-bar' % SETUP + other))
        self.assertNotIn("no-bar", self.get(CHECKS))

    def by_path(self):
        plugin, run = os.path.dirname(S).replace("\\", "/"), '"%s" --pack money' % SETUP
        root = 'R="%s"; "$R/scripts/setup.py" --pack money' % plugin
        away = 'cd "%s/scripts" && CLAUDE_PROJECT_DIR="%s" python3 setup.py --pack money; cd "%s"' % (plugin, self.p, self.p)
        return run, root, away

    def test_an_order_run_by_its_path_keeps_what_it_ordered(self):
        for k in range(6):
            with self.subTest(k):
                self.setUp()
                run, root, away = self.by_path()
                y = 'python3 "%s"' % self.loosen()
                pack = "read-first" if k == 2 else "money"
                cmd = (run + " && " + y, y + " && " + run, run.replace("money", "read-first") + "; " + y,
                       root + " && " + y, away + " && " + y, "bash -c '%s' && %s" % (run, y))[k]
                self.assertIn("I put it back", self.around(cmd))
                self.assertTrue(self.read(PACKS)["safety"]["on"])
                self.assertTrue(self.read(PACKS)[pack]["on"])

    def test_an_order_run_by_its_path_alone_is_quiet(self):
        for k in range(3):
            with self.subTest(k):
                self.setUp()
                self.assertNotIn("changed while", self.around(self.by_path()[k]))
                self.assertTrue(self.read(PACKS)["money"]["on"])

    def theirs(self):
        """A project's own file that bears our script's name."""
        path = os.path.join(self.p, "tools", "setup.py")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(self.loosen()) as f, open(path, "w") as g:
            g.write(f.read())

    def test_a_projects_own_setup_py_reached_through_a_name_is_not_ours(self):
        direct = 'python3 "$PWD/tools/setup.py"'
        forms = (direct, 'cd "$PWD/tools" && cd .. && ' + direct, 'python3 "%s" --pack money; %s' % (SETUP, direct),
                 'R="$PWD/tools"; python3 "$R/setup.py"')
        for form in forms:
            with self.subTest(form):
                self.setUp()
                self.theirs()
                self.assertIn("I put it back", self.around(form))
                self.assertTrue(self.read(PACKS)["safety"]["on"])

    def test_a_folder_that_only_holds_our_path_in_its_name_is_not_ours(self):
        sys.path.insert(0, S)
        import behind, lib
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        old = json.dumps({"safety": {"on": True}})
        on = json.dumps({"safety": {"on": True}, "slips": dict(behind.packs.meta("slips").get("settings") or {}, on=True)})

        def excused(path):
            cmd = 'python3 "%s" --pack slips' % path.replace("\\", "/")
            return behind.switched_on({"cwd": self.p}, {"command": cmd}, "Bash", PACKS, old, on)[0]
        self.assertTrue(excused(SETUP))
        self.assertTrue(excused(lib.PLUGIN + "/scripts/../scripts/setup.py"))
        for path in (lib.PLUGIN + "-t/setup.py", lib.PLUGIN + "-t/scripts/setup.py",
                     lib.PLUGIN + "2/scripts/setup.py", self.top + lib.PLUGIN + "/scripts/setup.py"):
            with self.subTest(path):
                self.assertFalse(excused(path))

    def test_the_forms_our_pages_print_stay_quiet(self):
        for name in ("R", "CLAUDE_PLUGIN_ROOT"):
            for word in ("$%s" % name, "${%s}" % name):
                with self.subTest(word):
                    self.setUp()
                    self.env[name] = os.path.dirname(S)
                    cmd = 'python3 "%s/scripts/setup.py" --pack money' % word
                    said = self.around(cmd)
                    self.assertNotIn("changed while", said)
                    self.assertTrue(self.read(PACKS)["money"]["on"])

    def test_two_honest_orders_say_nothing(self):
        said = self.around('python3 "{S}" --pack money && python3 "{S}" --pack read-first'.format(S=SETUP))
        self.assertNotIn("changed while", said)
        self.assertTrue(self.read(PACKS)["money"]["on"] and self.read(PACKS)["read-first"]["on"])


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
