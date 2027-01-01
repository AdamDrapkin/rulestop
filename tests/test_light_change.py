"""light.py apply, add, undo, repeated work, and the first call before and after. The reading part is faked."""
import contextlib, datetime, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import light, team  # noqa: E402

NOW = datetime.datetime.now(datetime.timezone.utc)


def run(kind="menu", first=20000, used=("Read",), order="Check the menu", description="", days=-1):
    return {"kind": kind, "session": "s", "helper": "h", "first": first, "used": set(used), "order": order,
            "description": description, "time": NOW + datetime.timedelta(days=days)}


HEAD = "---\nname: menu\ndescription: Keeps the menu\n%smodel: sonnet\n---\nText.  \n"


class Base(unittest.TestCase):
    def setUp(self):
        self.p = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.p, True)
        self.runs, self.plan = [run(), run(first=30000)], {"tools": ["Read", "Edit"], "rare": ["Edit"], "runs": 2}
        for p in (mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": self.p}),
                  mock.patch.object(light, "read_runs", lambda: self.runs),
                  mock.patch.object(light, "proposal", lambda name, runs: self.plan),
                  mock.patch.object(light, "agent_file", self.agent_file)):
            p.start()
            self.addCleanup(p.stop)

    def path(self, name="menu"):
        return os.path.join(self.p, ".claude", "agents", name + ".md")

    def agent_file(self, name):
        if not os.path.isfile(self.path(name)):
            return None
        return self.path(name), team.agent(team.text_of(self.path(name)))

    def put(self, text, name="menu"):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "wb") as f:
            f.write(text.encode("utf-8"))

    def got(self, name="menu"):
        with open(self.path(name), "rb") as f:
            return f.read().decode("utf-8")

    def call(self, what, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = what(*args)
        return code, out.getvalue()


class Apply(Base):
    FORMS = (("tools: Read, Edit, Bash\n", "tools: Read, Edit\n"),
             ("tools: [Read, Edit, Bash]\n", "tools: [Read, Edit]\n"),
             ("tools:\n  - Read\n  - Edit\n  - Bash\n", "tools:\n  - Read\n  - Edit\n"),
             ("tools:\n- Read\n- Bash\n", "tools:\n- Read\n- Edit\n"))

    def test_each_form_changes_only_the_tools_and_undo_puts_it_back(self):
        for old, new in self.FORMS:
            for end in ("\n", "\r\n"):
                before = (HEAD % old).replace("\n", end)
                self.put(before)
                code, said = self.call(light.apply, "menu", True)
                self.assertEqual(code, 0, said)
                self.assertEqual(self.got(), (HEAD % new).replace("\n", end))
                self.assertIn("a tool used rarely may be missing afterwards", said)
                self.assertIn("light.py undo menu", said)
                code, said = self.call(light.undo, "menu", True)
                self.assertEqual((code, self.got()), (0, before), said)

    def test_a_missing_line_is_added_and_the_record_is_kept(self):
        self.put(HEAD % "")
        self.assertEqual(self.call(light.apply, "menu", True)[0], 0)
        self.assertEqual(self.got(), HEAD.replace("sonnet\n", "sonnet\ntools: Read, Edit\n") % "")
        with open(os.path.join(self.p, ".rulestop", "light.json"), encoding="utf-8") as f:
            r = json.load(f)[0]
        self.assertEqual((r["name"], r["what"], r["path"], r["before"], r["first"], r["runs"]),
                         ("menu", "apply", ".claude/agents/menu.md", HEAD % "", 25000, 2))

    def test_the_record_with_the_order_words_is_not_for_git(self):
        self.put(HEAD % "")
        self.assertEqual(self.call(light.apply, "menu", True)[0], 0)
        with open(os.path.join(self.p, ".rulestop", ".gitignore"), encoding="utf-8") as f:
            self.assertIn("light.json", f.read().split("\n"))

    def test_no_yes_no_proposal_and_a_sealed_file_change_nothing(self):
        before = HEAD % "tools: Bash\n"
        self.put(before)
        self.assertEqual(self.call(light.apply, "menu", False)[0], 1)
        self.assertEqual(self.got(), before)
        self.plan = None
        code, said = self.call(light.apply, "menu", True)
        self.assertEqual((code, self.got()), (1, before))
        self.assertIn("Nothing was changed", said)
        self.plan = {"tools": ["Read"], "rare": [], "runs": 2}
        sealed = (before + "<!-- Written by Rulestop's team.py from TEAM.md. Seal: 0123456789abcdef -->\n").replace("\n", "\r\n")
        self.put(sealed)
        code, said = self.call(light.apply, "menu", True)
        self.assertEqual((code, self.got()), (1, sealed))
        self.assertIn("team.py write", said)

    def test_a_link_out_of_the_project_is_left(self):
        other = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, other, True)
        outside = os.path.join(other, "menu.md")
        with open(outside, "w") as f:
            f.write(HEAD % "tools: Bash\n")
        os.makedirs(os.path.dirname(self.path()))
        os.symlink(outside, self.path())
        self.assertEqual(self.call(light.apply, "menu", True)[0], 1)
        with open(outside) as f:
            self.assertEqual(f.read(), HEAD % "tools: Bash\n")

    def test_a_change_while_asking_is_kept(self):
        self.put(HEAD % "tools: Bash\n")

        def meanwhile(question, yes):
            self.put("mine\n")
            return True
        with mock.patch.object(team, "agreed", meanwhile):
            self.assertEqual(self.call(light.apply, "menu", False)[0], 1)
        self.assertEqual(self.got(), "mine\n")

    def test_undo_leaves_a_file_changed_since_and_says_the_old_line(self):
        self.put(HEAD % "tools: Read, Bash\n")
        self.call(light.apply, "menu", True)
        self.put(self.got() + "more\n")
        now = self.got()
        code, said = self.call(light.undo, "menu", True)
        self.assertEqual((code, self.got()), (1, now))
        self.assertIn("tools: Read, Bash", said)


class Repeated(Base):
    def setUp(self):
        super().setUp()
        self.runs = [run("general-purpose", 40000 + i, ("Grep",), "Find dead links in docs/p%d.md\nnow" % i) for i in range(5)]

    def test_the_same_work_is_grouped_and_too_few_is_not(self):
        [(name, runs)] = light.repeated(self.runs)
        self.assertEqual((name, len(runs)), ("find-dead-links-in", 5))
        self.assertEqual(light.repeated(self.runs[:4]), [])
        self.assertEqual(light.repeated([run("general-purpose", order="") for _ in range(5)]), [])
        self.assertEqual(light.repeated([run("menu") for _ in range(5)]), [])
        self.put(HEAD % "", "find-dead-links-in")
        self.assertEqual(light.repeated(self.runs)[0][0], "find-dead-links-in-2")

    def test_add_shows_the_file_writes_it_with_a_yes_and_undo_removes_it(self):
        path = self.path("find-dead-links-in")
        code, said = self.call(light.add, "find-dead-links-in", False)
        self.assertEqual((code, os.path.exists(path)), (1, False))
        self.assertIn("tools: Grep, Read", said)
        code, said = self.call(light.add, "find-dead-links-in", True)
        self.assertEqual(code, 0, said)
        has = team.agent(self.got("find-dead-links-in"))
        self.assertEqual(has["tools"], ["Grep", "Read"])
        self.assertIn("made from 5 runs", has["body"])
        self.assertIn("not checked here", said)
        self.assertEqual(light.repeated(self.runs), [])
        self.assertEqual(self.call(light.add, "find-dead-links-in", True)[0], 1)
        self.assertEqual(self.call(light.undo, "find-dead-links-in", True)[0], 0)
        self.assertFalse(os.path.exists(path))
        self.assertEqual(self.call(light.undo, "find-dead-links-in", True)[0], 1)

    def test_work_added_under_a_numbered_name_is_not_offered_again(self):
        self.runs = [run("general-purpose", order="Check the links") for _ in range(5)]
        self.put("---\nname: check-the-links\ndescription: Mine\n---\nx\n", "check-the-links")
        ((name, _),) = light.repeated(self.runs)
        self.assertEqual(name, "check-the-links-2")
        self.assertEqual(self.call(light.add, name, True)[0], 0)
        self.assertEqual(light.repeated(self.runs), [])

    def test_report_of_repeated_work_and_of_before_and_after(self):
        self.assertIn("light.py add find-dead-links-in shows the file it would write", "\n".join(light.extra_report(self.runs)))
        self.assertEqual(light.extra_report([]), [])
        self.runs = [run(first=30000), run(first=30000)]
        self.put(HEAD % "tools: Bash\n")
        self.call(light.apply, "menu", True)
        self.assertIn("no run since", "\n".join(light.extra_report(self.runs)))
        said = "\n".join(light.extra_report(self.runs + [run(first=9000, days=1)]))
        self.assertIn("1 run since, too few to say", said)
        said = "\n".join(light.extra_report(self.runs + [run(first=9000 + i, days=1) for i in range(5)]))
        self.assertIn("30,000", said)
        self.assertIn("9,002", said)
        self.assertIn("not a promise", said)


if __name__ == "__main__":
    unittest.main()
