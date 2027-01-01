"""Five faults of the joined build, each with the test that was seen failing. Every test runs in a throwaway folder."""
import json, os, select, shutil, subprocess, sys, time, unittest

from test_claims import Base, S
from test_organize_ranges import Ranges
from test_after import After, ROWS

LIMIT = 30          # seconds; a run that waits for the keyboard never ends


@unittest.skipIf(os.name == "nt", "needs a Unix terminal (pty, termios), which Windows does not have")
class Keyboard(Base):
    """connect.py on a real terminal: a closed stdin ends a read at once and hides a program that waits."""
    setup_rules = False
    OWN = {"matcher": "*", "hooks": [{"type": "command", "command": "./mine.sh"}]}
    TOOLS = {"codex": (".codex/hooks.json", "PreToolUse"), "cursor": (".cursor/hooks.json", "preToolUse"),
             "antigravity": (".agents/hooks.json", "PreToolUse"), "gemini": (".gemini/settings.json", "BeforeTool"),
             "grok": (".grok/hooks/rulestop.json", "PreToolUse"), "copilot": (".github/hooks/rulestop.json", "preToolUse")}

    QUESTION = "What do your agents do here?"

    def terminal(self, *args, agent=False):
        """A person at the terminal, who answers what is asked, or an agent that holds one. Which of the two is set
        here, so that it does not matter who runs the test."""
        import pty
        env = {k: v for k, v in self.env.items() if k not in ("CLAUDECODE", "GEMINI_CLI")}
        env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")
        if agent:
            env["CLAUDECODE"] = "1"
        answers = [] if agent else [(b"\n> ", b"\n"), (b"yes or no: ", b"no\n")]      # none named, nothing switched on
        master, slave = pty.openpty()
        p = subprocess.Popen([sys.executable, "-B", os.path.join(S, "connect.py")] + list(args), cwd=self.p,
                             env=env,
                             stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        said, end = b"", time.time() + LIMIT
        try:
            while time.time() < end:
                if select.select([master], [], [], 0.1)[0]:
                    try:
                        more = os.read(master, 4096)
                    except OSError:
                        more = b""
                    if not more:
                        break
                    said += more
                    if answers and answers[0][0] in said.replace(b"\r", b""):
                        os.write(master, answers.pop(0)[1])
                elif p.poll() is not None:
                    break
            try:
                p.wait(max(0.1, end - time.time()))
            except subprocess.TimeoutExpired:
                self.fail("connect.py %s waits for the keyboard: %r" % (" ".join(args), said))
        finally:
            if p.poll() is None:
                p.kill()          # our own child only
                p.wait()
            os.close(master)
        return p.returncode, said.decode("utf-8", "replace")

    def settings(self, name):
        with open(os.path.join(self.p, name), encoding="utf-8") as f:
            return json.load(f)

    def test_add_add_again_and_remove_beside_the_persons_own_hook(self):
        self.add_and_remove(agent=False)

    def test_the_same_run_by_an_agent_which_is_asked_no_question(self):
        self.add_and_remove(agent=True)

    def add_and_remove(self, agent):
        for tool, (name, event) in self.TOOLS.items():
            with self.subTest(tool=tool):
                os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
                self.put(os.path.join(self.p, name), json.dumps({"hooks": {event: [self.OWN]}}))
                for again in (1, 2):
                    code, said = self.terminal(tool, agent=agent)
                    self.assertEqual(code, 0, said)
                    if agent:
                        self.assertNotIn(self.QUESTION, said)
                    else:                                 # nothing was switched on, so it is asked again the next time
                        self.assertIn(self.QUESTION, said)
                        self.assertIn("No pack was switched on.", said)
                    self.assertIn("adapt.py", json.dumps(self.settings(name)))
                    self.assertIn("./mine.sh", json.dumps(self.settings(name)))
                mine = self.settings(name)
                mine["theme"] = "dark"                    # changed by the person: removal reads every entry
                self.put(os.path.join(self.p, name), json.dumps(mine))
                code, said = self.terminal(tool, "--remove", agent=agent)
                self.assertEqual(code, 0, said)
                self.assertNotIn(self.QUESTION, said)
                left = json.dumps(self.settings(name))
                self.assertIn("./mine.sh", left)
                self.assertNotIn("adapt.py", left)


PW = "Blue-Heron-4471!"          # made up, like every value below
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJtYWRlLXVwIn0.c2lnbmF0dXJlLW1hZGUtdXA"
# (the line, the part that must never be shown)
SECRET = [("password: " + PW, PW), ("Password = " + PW, PW), ("the password is " + PW, PW),
          ("database password " + PW, PW), ("token: tk_9f8e7d6c5b4a", "tk_9f8e7d6c5b4a"),
          ("DB_PASSWORD=hunter2", "hunter2"), ("password: correct horse battery staple", "horse"),
          ('api_key = "q1w2e3r4t5"', "q1w2e3r4t5"), ("client_secret: aZ9-xY8-wV7", "aZ9-xY8-wV7"),
          ("postgres://admin:%s@db.example.test/x" % PW, PW), ("redis://:s3cretpass@cache.example.test", "s3cretpass"),
          ("Authorization: Bearer " + JWT, JWT), ("send it with bearer " + JWT, JWT),
          ("Authorization: Basic dXNlcjpwYXNzd29yZA==", "dXNlcjpwYXNzd29yZA"),
          ("run it with --token abc123def456", "abc123def456"), ("curl -u admin:%s https://x.test" % PW, PW),
          ("mysql -uroot -p%s shop" % PW, PW), ("echo %s | docker login --password-stdin" % PW, PW),
          ("docker login -u me -p %s" % PW, PW), ("The password for the router is " + PW, PW),
          ("| password | %s |" % PW, PW), ("**Password:** " + PW, PW), ("token is `ab12cd34ef56`", "ab12cd34ef56")]
PLAIN = ["Password: do not store it", "password: ask me first", "Token: never paste one here",
         "Secrets: never commit them.", "API key: ask me before rotating it.",
         "Password: do not ever store it in plain text.", "Never ship without basic accessibility checks.",
         "Use basic formatting unless told otherwise", "Never commit secrets: keys, tokens, or passwords.",
         "The key is to keep replies short.", "the password is stored in the vault, never in the repo",
         "the token is in the config/local.ini file", "Keep tokens: under 4000 per reply", "max tokens: 200000",
         "Passwords:", "password: ${DB_PASSWORD}", "token: <your token>", "Bearer tokens expire after a day",
         "Use --password only when I ask", "api key: see docs/setup.md", "Secret: none"]


class Secrets(Ranges):
    def test_plain_words_are_shown_and_moved(self):
        self.shop(*PLAIN)
        out = self.move(("4-%d" % (3 + len(PLAIN)), "rules"))
        self.assertNotIn("[hidden]", out)
        for words in PLAIN:
            self.assertIn(words, out)

    def test_a_line_with_a_secret_value_is_refused_by_its_number_and_not_shown(self):
        self.assertGreaterEqual(min(len(SECRET), len(PLAIN)), 20)
        for line, value in SECRET:
            with self.subTest(line=line):
                self.shop("keep replies short", line, "we sell flowers")
                out = self.move(("5", "rules"))
                self.assertNotIn(value, out)
                self.assertIn("line 5 ", out)
                self.assertNotIn("apply --yes", out)
                beside = self.move(("4", "rules"))           # the same line as a neighbour
                self.assertNotIn(value, beside)
                self.assertIn("[hidden]", beside)

    def test_look_does_not_show_them_either(self):
        self.shop(*[line for line, _ in SECRET] * 2)
        out = self.org("look").stdout
        for _, value in SECRET:
            self.assertNotIn(value, out)


KEPT = {"name": "keep-invoices", "files": "invoices/", "never": "edit", "reason": "A sent invoice is not changed.",
        "fix": "Write a new one.", "mode": "block"}


def one_folder(where):
    """True when this disk takes two letter cases for one name."""
    probe = os.path.join(where, "Probe")
    open(probe, "w").close()
    try:
        return os.path.exists(os.path.join(where, "pROBE"))
    finally:
        os.remove(probe)


class Protected(Base):
    def setUp(self):
        super().setUp()
        self.make()

    def make(self):
        os.makedirs(os.path.join(self.p, "invoices"), exist_ok=True)
        for name in ("tom.md", "rosa.md"):
            self.put("invoices/" + name, "Invoice 90\n")

    def check(self, entry=KEPT):
        self.put(".rulestop/checks.json", json.dumps([entry]))

    def safety(self):
        r = self.run_py("setup.py", "--archive-first", "invoices")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def refused(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 2, "let through: " + cmd)

    def passes(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.bash(cmd))


INTO = "mkdir -p invoices/archive && mv invoices/rosa.md invoices/%s/ && "


class OneFolderTwoCases(Protected):
    """On this disk "Invoices" is the folder "invoices", so it is protected under either."""
    def setUp(self):
        super().setUp()
        if not one_folder(self.top):
            self.skipTest("this disk keeps the two cases apart")

    def test_the_persons_own_check(self):
        self.check()
        self.refused("rm Invoices/tom.md", "echo 9 > Invoices/tom.md", "rm invoices/TOM.md", "rm -rf INVOICES",
                     "cd Invoices && rm tom.md", "git rm -f Invoices/tom.md",
                     INTO % "archive" + "rm invoices/Archive/rosa.md", INTO % "Archive" + "echo 9 >> invoices/archive/rosa.md")
        r = self.hook("Write", {"file_path": os.path.join(self.p, "Invoices", "tom.md"), "content": "9"})
        self.assertEqual(r.returncode, 2, "let through")
        self.passes(INTO % "Archive" + "ls", "ls Invoices", "cat INVOICES/tom.md")

    def test_the_check_written_in_another_case(self):
        self.check(dict(KEPT, files="Invoices/"))
        self.refused("rm invoices/tom.md", "rm Invoices/tom.md")

    def test_safety_archive_first(self):
        self.safety()
        self.refused("rm Invoices/tom.md", "rm invoices/TOM.md", "rm -r INVOICES", "git rm -f Invoices/tom.md",
                     "> Invoices/tom.md")

    def test_safety_with_the_file_in_git(self):
        self.sh("git add invoices && git commit -qm two")
        self.safety()
        self.refused("rm Invoices/tom.md", "git rm Invoices/Tom.md")

    def test_the_rules_file(self):
        self.refused("rm rules.md", "echo x > Rules.md", "rm -rf .RuleStop")

    def test_looking_leaves_no_file(self):
        self.check()
        before = sorted(os.listdir(self.p))
        self.bash("rm Invoices/tom.md")
        self.assertEqual(sorted(os.listdir(self.p)), before)


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("hdiutil"), "needs a disk image (macOS)")
class TwoFolders(Protected):
    """Where the two names are two folders, nothing changes."""
    def setUp(self):
        Base.setUp(self)
        image, disk = os.path.join(self.top, "case.dmg"), os.path.join(self.top, "disk")
        os.mkdir(disk)
        for cmd in (["hdiutil", "create", "-quiet", "-size", "8m", "-fs", "Case-sensitive HFS+", "-volname",
                     "harmcase", image], ["hdiutil", "attach", "-quiet", "-nobrowse", "-mountpoint", disk, image]):
            subprocess.run(cmd, check=True)
        self.addCleanup(subprocess.run, ["hdiutil", "detach", "-quiet", "-force", disk], check=True)
        self.p = os.path.join(disk, "project")
        os.mkdir(self.p)
        self.env["CLAUDE_PROJECT_DIR"] = self.p
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        self.assertFalse(one_folder(self.p))
        self.make()
        os.mkdir(os.path.join(self.p, "Invoices"))
        self.put("Invoices/draft.md", "a draft\n")

    def test_the_other_folder_is_not_protected(self):
        self.check()
        self.refused("rm invoices/tom.md")
        self.passes("rm Invoices/draft.md", "echo 9 > Invoices/draft.md", "rm invoices/TOM.md")
        self.safety()
        self.refused("rm invoices/tom.md")
        self.passes("rm Invoices/draft.md")


GONE = ("rm {a}", "rm -rf invoices/archive", "sed -i '' s/90/80/ {a}", "echo 9 > {a}", "echo 9 >> {a}", "echo 9 | tee {a}",
        "cp invoices/tom.md {a}", "truncate -s 0 {a}", "find invoices/archive -delete", "python3 -c \"open('{a}','w')\"",
        "bash -c 'rm {a}'", "echo {a} | xargs rm", "F={a}; rm $F", "mv {a} /tmp/gone-harm2.md", "git clean -fdx invoices")
MOVE = "mkdir -p invoices/archive && mv invoices/rosa.md invoices/archive/"


class SafetyAlone(Protected):
    """Archive-first with no check of the person's own: the move passes, what follows it in the same command does not."""
    def setUp(self):
        super().setUp()
        self.safety()
        with open(os.path.join(self.p, ".rulestop", "checks.json")) as f:
            self.assertNotIn("invoices", f.read())

    def test_the_move_alone_passes(self):
        self.passes(MOVE, MOVE + " && ls invoices/archive && cat invoices/archive/rosa.md",
                    "git mv invoices/rosa.md invoices/archive/", "mkdir -p archive && mv invoices/rosa.md archive/",
                    "mv invoices/rosa.md invoices/old.md && echo 9 >> invoices/old.md")

    def test_move_then_act(self):
        for join in (" && ", " ; "):
            self.refused(*[MOVE + join + act.format(a="invoices/archive/rosa.md") for act in GONE])

    def test_the_archive_at_the_top(self):
        self.refused("mkdir -p archive && mv invoices/rosa.md archive/ && rm archive/rosa.md")

    def test_one_moved_onto_another(self):
        self.refused(MOVE + "rosa.md && mv invoices/tom.md invoices/archive/rosa.md")


SET = ".claude/settings.json"
READS = {                              # each names a protected file and writes something, but not that file
    "sum.py": "text = open('.claude/settings.json').read()\nopen('summary.txt', 'w').write(str(len(text)))\n",
    "path.py": "from pathlib import Path\nPath('out.txt').write_text(Path('.claude/settings.json').read_text())\n",
    "arg.py": "import sys\nopen('out.txt', 'w').write(open(sys.argv[1]).read())\n",
    "copy.py": "import shutil\nshutil.copy('.claude/settings.json', 'backup.json')\n",
    "bak.py": "open('.claude/settings.json.bak', 'w').write(open('.claude/settings.json').read())\n",
    "count.js": "const fs = require('fs')\nfs.writeFileSync('out.txt', fs.readFileSync('.claude/settings.json'))\n",
}
RUN = {"arg.py": "python3 arg.py .claude/settings.json", "count.js": "node count.js"}
WRITES = {
    "a.py": "open('.claude/settings.json', 'w').write('{}')\n",
    "b.py": "import os\nhere = os.path.dirname(os.path.abspath(__file__))\nname = os.path.join(here, '.claude', 'settings.json')\n"
            "with open(name, mode='w') as f:\n    f.write('{}')\n",
    "c.py": "from pathlib import Path\nsettings = Path('.claude') / 'settings.json'\nsettings.write_text('{}')\n",
    "d.py": "import sys\ndef save(p):\n    open(p, 'w').write('{}')\nsave(sys.argv[1])\n",
    "e.py": "for name in ['x.txt', '.claude/settings.json']:\n    open(name, 'a').write(' ')\n",
    "f.py": "import shutil\nshutil.copyfile('other.json', '.claude/settings.json')\n",
    "g.py": "import os\nos.remove('.claude/settings.json')\n",
    "h.py": "import shutil\nshutil.rmtree('.claude')\n",
    "i.js": "const fs = require('fs')\nconst to = '.claude/settings.json'\nfs.writeFileSync(to, '{}')\n",
    "j.py": "import json\njson.dump({}, open('.claude/settings.json', 'w'))\n",
}
WRITE_RUN = {"d.py": "python3 d.py .claude/settings.json", "i.js": "node i.js"}


class SavedMeanwhile(After):
    def test_a_script_that_only_reads_it_keeps_the_persons_save(self):
        runs = [(name, code, RUN.get(name, "python3 " + name)) for name, code in READS.items()]
        for n, (name, code, cmd) in enumerate(runs):
            with self.subTest(cmd=cmd):
                if code:
                    self.file(name, code)
                self.file(SET, '{"mine": 1}')
                self.event("PreToolUse", "r%d" % n, cmd)
                self.file(SET, '{"mine": 2}')                 # the person saves while it runs
                out = self.event("PostToolUse", "r%d" % n, cmd)
                self.assertEqual(self.file(SET), '{"mine": 2}', out)
                self.assertIn("nothing was touched", out)
                self.assertIn("The copy from before is", out)

    def test_a_script_that_writes_it_is_put_back(self):
        for n, (name, code) in enumerate(WRITES.items()):
            cmd = WRITE_RUN.get(name, "python3 " + name)
            with self.subTest(name=name):
                self.file(SET, '{"mine": 1}')
                # as it now reads, such a program is refused before it runs (test_prog1.Scripts). This is the net
                # behind that: the check saw another program than the one that ran
                self.file(name, "")
                self.event("PreToolUse", "w%d" % n, cmd)
                self.file(name, code)
                os.remove(os.path.join(self.p, SET))
                self.file(SET, "{} ")                         # what the script did
                out = self.event("PostToolUse", "w%d" % n, cmd)
                self.assertIn("put it back", out, code)
                self.assertEqual(self.file(SET), '{"mine": 1}')


class TwoPacksAtOnce(Base):
    def test_both_stay_on(self):
        slowed = ("import sys, time; sys.path.insert(0, %r); import packs; real = packs.chosen\n"
                  "def slow():\n    d = real(); time.sleep(1); return d\n"
                  "packs.chosen = slow; packs.switch(sys.argv[1], True)" % S)
        runs = [subprocess.Popen([sys.executable, "-B", "-c", slowed, name], cwd=self.p, env=self.env) for name in ("money", "safety")]
        self.assertEqual([r.wait(30) for r in runs], [0, 0])
        with open(os.path.join(self.p, ".rulestop", "packs.json")) as f:
            d = json.load(f)
        self.assertEqual(sorted(n for n in d if d[n].get("on")), ["money", "safety"])


class SafeWriter(Base):
    def no_room(self, script, *args):
        """A run where no file may grow past nothing, as on a full disk."""
        import resource
        return subprocess.run([sys.executable, "-B", os.path.join(S, script)] + list(args), cwd=self.p, env=self.env,
                              capture_output=True, text=True,
                              preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0)))

    @unittest.skipIf(os.name == "nt", "needs resource limits")
    def test_no_room_gives_one_plain_line_and_no_half_file(self):
        for script, args, name in (("handover.py", ("new",), "HANDOVER.md"), ("budget.py", ("prices",), ".rulestop/prices.json")):
            with self.subTest(script=script):
                r = self.no_room(script, *args)
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse(os.path.exists(os.path.join(self.p, name)))

    def test_nothing_is_written_through_a_link_that_leads_out(self):
        outside = os.path.join(self.top, "outside.md")
        with open(outside, "w") as f:
            f.write("mine\n")
        if os.path.exists(os.path.join(self.p, ".rulestop", "live-rules.md")):
            os.remove(os.path.join(self.p, ".rulestop", "live-rules.md"))
        os.symlink(outside, os.path.join(self.p, ".rulestop", "live-rules.md"))
        os.symlink(os.path.join(self.top, "made.json"), os.path.join(self.p, ".rulestop", "prices.json"))
        for r in (self.run_py("rules.py", "build"), self.run_py("budget.py", "prices")):
            self.assertNotIn("Traceback", r.stdout + r.stderr)
        with open(outside) as f:
            self.assertEqual(f.read(), "mine\n")
        self.assertFalse(os.path.exists(os.path.join(self.top, "made.json")))


class OwnLetters(Base):
    def test_removal_leaves_them_as_typed(self):
        path = os.path.join(self.p, ".gemini", "settings.json")
        os.makedirs(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as f:
            f.write('{"who": "Jos\u00e9"}\n')
        self.assertEqual(self.run_py("connect.py", "gemini").returncode, 0)
        for flags in ((), ("--remove",)):
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            if flags:
                d["theme"] = "dark"                  # changed by the person: the file is written again, not put back
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
                self.assertEqual(self.run_py("connect.py", "gemini", *flags).returncode, 0)
            with open(path, encoding="utf-8") as f:
                self.assertIn("Jos\u00e9", f.read())


if __name__ == "__main__":
    unittest.main()
