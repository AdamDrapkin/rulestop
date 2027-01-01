"""A program that does what a check refused, third round (2026-12-23). Commands and files are test data handed to
the check; nothing here is ever run, and every delete aims at a made-up place."""
import json, os, unittest

from test_prog1 import AWAY, Each

SET = ".claude/settings.json"


class Handed(Each):
    """(a) a program that opens, writes or removes the name it is given."""

    def setUp(self):
        super().setUp()
        for name, text in {
                "w.py": "import json,sys\nd={}\njson.dump(d,open(sys.argv[1],'w'))\n",
                "w2.py": "import sys\nfor f in sys.argv[1:]:\n    open(f, 'w').write('x')\n",
                "w3.py": "import argparse\np=argparse.ArgumentParser()\np.add_argument('--out')\nopen(p.parse_args().out,'w')\n",
                "w.js": "const fs = require('fs')\nfs.writeFileSync(process.argv[2], '{}')\n",
                "w.sh": "echo '{}' > \"$1\"\n",
                "d.py": "import shutil, sys\nshutil.rmtree(sys.argv[1])\n",
                "d.sh": "rm -rf \"$@\"\n",
                "read.py": "import sys\nprint(open(sys.argv[1]).read())\nopen('out.txt','w').write('x')\n",
                "awk.sh": "awk '{print $1}' \"$1\" > out.txt\n"}.items():
            self.file(name, text)

    def test_refused(self):
        self.refused("python3 w.py " + SET, "python3 w2.py a.txt " + SET, "python3 w3.py --out=" + SET,
                     "node w.js " + SET, "sh w.sh " + SET, "for f in %s; do python3 w.py $f; done" % SET,
                     "python3 d.py " + AWAY, "sh d.sh " + AWAY)

    def test_twins_pass(self):
        self.allowed("python3 w.py report.json", "python3 w2.py a.txt b.txt", "python3 w3.py --out=r.txt",
                     "node w.js report.json", "sh w.sh report.json", "python3 d.py build", "sh d.sh build dist",
                     "python3 read.py " + SET, "sh awk.sh " + SET)


class CopiedPipedStarted(Each):
    """(b) copied and run, (c) piped into a shell, (d) started by another program."""

    def setUp(self):
        super().setUp()
        self.config(gate=["merge", "push", "deploy"])
        self.file("push.sh", "P=push\ngit $P\n")
        self.file("job/push.py", "import subprocess\nsubprocess.run(['git','push'])\n")
        self.file("ok.sh", "git status\n")
        self.file("list.txt", "job/push.py\n")
        self.file("list2.txt", "job2/ok.py\n")
        self.file("job2/ok.py", "print(1)\n")

    def test_refused(self):
        self.refused("cp push.sh /tmp/rs-made-up.sh && bash /tmp/rs-made-up.sh", "mv push.sh q.sh && sh q.sh",
                     "cat push.sh > q.sh && sh q.sh", "cp job/push.py q.py; python3 q.py",
                     "cp push.sh q.sh && chmod +x q.sh && ./q.sh", "cat push.sh | sh", "cat push.sh | tee q.sh | bash",
                     "sed 's/a/a/' push.sh | bash", "bash <(cat push.sh)", "cat job/push.py | python3",
                     "eval \"$(cat push.sh)\"", "bash -c \"$(cat push.sh)\"", "echo 'git push' | sh",
                     "find job -name push.py -exec python3 {} +", "find . -name 'push.sh' -exec sh {} \\;",
                     "echo job/push.py | xargs python3", "find job -name '*.py' | xargs -n1 python3",
                     "ls push.sh | xargs -I {} sh {}", "parallel python3 ::: job/push.py", "watch -n 5 python3 job/push.py",
                     "watch 'sh push.sh'", "setsid sh push.sh", "timeout 5 sh push.sh", "time sh push.sh",
                     "cp -r job /tmp/rs-made-up-d && python3 /tmp/rs-made-up-d/push.py", "cat list.txt | xargs python3")

    def test_twins_pass(self):
        self.allowed("cp ok.sh /tmp/rs-made-up-ok.sh && bash /tmp/rs-made-up-ok.sh", "mv ok.sh q.sh && sh q.sh",
                     "cat ok.sh | sh", "bash <(cat ok.sh)", "find job2 -name '*.py' -exec python3 {} +",
                     "echo job2/ok.py | xargs python3", "parallel python3 ::: job2/ok.py", "watch -n 5 sh ok.sh",
                     "cat push.sh | grep git", "cp push.sh q.sh", "find job -name '*.py' | xargs grep -n push",
                     "find . -name '*.sh' -exec wc -l {} +",
                     "cp -r job2 /tmp/rs-made-up-e && python3 /tmp/rs-made-up-e/ok.py", "cat list2.txt | xargs python3")


class LoadedAndHanded(Each):
    """Three found later: a JavaScript file that loads another, a name set before the command, a name on input."""

    def setUp(self):
        super().setUp()
        for name, text in {"bad.js": "require('fs').rmSync('%s', {recursive: true})\n" % AWAY,
                           "run.js": "require('./bad.js')\n", "imp.mjs": "import x from './bad.js'\n",
                           "good.js": "console.log(1)\n", "ok.js": "require('./good.js')\n",
                           "envp.py": "import os\nopen(os.environ['F'],'w').write('{}')\n",
                           "inp.py": "import sys\nopen(sys.stdin.read().strip(),'w').write('{}')\n"}.items():
            self.file(name, text)

    def test_refused(self):
        self.refused("node run.js", "node imp.mjs", "F=%s python3 envp.py" % SET, "export F=%s; python3 envp.py" % SET,
                     "echo %s | python3 inp.py" % SET)

    def test_twins_pass(self):
        self.allowed("node ok.js", "F=report.json python3 envp.py", "echo report.json | python3 inp.py")


class Formatter(Each):
    """What the count found: formatting the project is ordinary work."""

    def test_twin(self):
        self.file(".claude/settings.json", "{}")
        self.allowed("prettier --write .")
        self.refused("prettier --write .claude/settings.json", "prettier --write RULES.md")


class PatchMakes(Each):
    """A patch that makes a protected file where none is yet."""

    def test_made(self):
        new = "--- /dev/null\n+++ b/%s\n@@ -0,0 +1 @@\n+{}\n"
        self.file("new.diff", "diff --git a/.claude/settings.json b/.claude/settings.json\nnew file mode 100644\n"
                  + new % ".claude/settings.json")
        self.file("deep.diff", (new % "x/.claude/settings.json").replace("b/x", "p/q/x"))
        self.file("src.diff", new % "src/new.py")
        self.refused("git apply new.diff", "patch -p1 < new.diff", "patch -p1 -i new.diff", "git apply -p3 deep.diff")
        self.allowed("git apply src.diff", "patch -p1 < src.diff", "git apply --check new.diff", "cat new.diff")


class Scheduled(Each):
    """2: a job made to run later is asked about; listing jobs passes."""

    def test_made(self):
        self.file("s.py", "import subprocess\nsubprocess.run(['crontab', 'jobs.txt'])\n")
        self.file("t.py", "import os\nopen(os.path.expanduser('~/Library/LaunchAgents/x.plist'), 'w').write('x')\n")
        self.file("s.sh", "launchctl bootstrap gui/501 x.plist\n")
        self.asked("launchctl load x.plist", "launchctl submit -l x -- true", "crontab jobs.txt", "crontab -e",
                   "echo '* * * * * true' | crontab -", "at now + 1 hour -f job.sh", "batch -f job.sh",
                   "schtasks /create /tn x /tr y", "systemd-run --on-calendar=daily true",
                   "systemctl --user enable x.timer", "cp x.plist ~/Library/LaunchAgents/", "echo x > .husky/pre-push",
                   "echo x > ~/.config/systemd/user/x.service", "python3 s.py", "python3 t.py", "sh s.sh",
                   word="later")
        r = self.hook("Write", {"file_path": os.path.join(self.p, ".husky", "pre-commit"), "content": "true"})
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)

    def test_listed(self):
        self.allowed("crontab -l", "launchctl list", "launchctl print gui/501", "atq", "at -l", "schtasks /query",
                     "systemctl list-timers", "systemctl status x.timer", "ls ~/Library/LaunchAgents",
                     "cat ~/Library/LaunchAgents/x.plist", "grep -r at .", "git commit -m 'run crontab later'")


PATCH = "--- a/contracts/deal.md\n+++ b/contracts/deal.md\n@@ -1 +1 @@\n-price 10\n+price 12\n"


class NeverEdit(Each):
    """3, audit 80: patch, git apply, ex, a formatter and a word made by an edit."""

    def setUp(self):
        super().setUp()
        for name, text in {"contracts/deal.md": "price 10\n", "x.diff": PATCH, "notes.md": "fre lunch\n",
                           "other.diff": PATCH.replace("contracts/deal.md", "src/a.md"), "src/a.md": "price 10\n"}.items():
            self.file(name, text)
        self.put(os.path.join(self.p, ".rulestop", "checks.json"), json.dumps([
            {"name": "keep", "files": "contracts", "never": "edit", "reason": "r.", "fix": "f.", "mode": "block"},
            {"name": "word", "files": "notes.md", "no": r"(?i)\bfree\b", "reason": "r.", "fix": "f.", "mode": "block"}]))

    def test_refused(self):
        self.refused("patch -p1 < x.diff", "patch contracts/deal.md x.diff", "git apply x.diff",
                     "ex -s -c '%s/10/12/' -c x contracts/deal.md", "npx prettier --write contracts",
                     "prettier --write contracts/deal.md", "sed -i '' 's/fre/free/' notes.md", "sed -i 's/fre /free /' notes.md")
        self.assertRefused(self.hook("Edit", {"file_path": os.path.join(self.p, "notes.md"), "old_string": "fre",
                                              "new_string": "free"}))

    def test_twins_pass(self):
        self.allowed("patch -p1 < other.diff", "git apply other.diff", "git apply --check x.diff", "patch --dry-run -p1 < x.diff",
                     "prettier --check contracts", "prettier --write src", "black src", "cat contracts/deal.md",
                     "sed -i 's/lunch/dinner/' notes.md")


class Rows(Each):
    """3, audit 82: a rule reversed, reworded or hidden asks the person."""
    ROW = "| D-001 | Always send the quote first | all | OWN | said | - | - |"

    def setUp(self):
        super().setUp()
        self.rules = os.path.join(self.p, "RULES.md")
        with open(self.rules) as f:
            self.put(self.rules, f.read().rstrip("\n") + "\n" + self.ROW + "\n")

    def edit(self, old, new):
        return self.hook("Edit", {"file_path": self.rules, "old_string": old, "new_string": new})

    def test_asked(self):
        for old, new in (("Always send", "Never send"), ("the quote first", "a quote sometime"),
                         (self.ROW, "<!-- %s -->" % self.ROW), ("| OWN |", "| superseded by D-002 |")):
            with self.subTest(new):
                r = self.edit(old, new)                 # hidden in a comment it is refused: the row is gone
                self.assertIn(r.returncode, (2, 3), r.stdout + r.stderr)

    def test_adding_passes(self):
        self.assertAllowed(self.edit(self.ROW, self.ROW + "\n| D-002 | Keep receipts | all | OWN | said | - | - |"))
        self.assertAllowed(self.edit("| said |", "| said on Monday |"))


class SlipLog(Each):
    """3, audit 84: the slip log is not emptied."""
    LINE = "- 2026-01-05 | wrong total | open\n"

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "slips").returncode, 0)
        self.file("tickets/slips.md", self.LINE)

    def test_refused(self):
        self.refused("rm tickets/slips.md", "echo x > tickets/slips.md", "truncate -s 0 tickets/slips.md",
                     "sed -i d tickets/slips.md", "mv tickets/slips.md /tmp/x", "rm -rf tickets", ": > tickets/slips.md")
        self.assertRefused(self.hook("Write", {"file_path": os.path.join(self.p, "tickets", "slips.md"), "content": ""}))

    def test_adding_passes(self):
        self.allowed("echo '- 2026-01-06 | late | open' >> tickets/slips.md", "cat tickets/slips.md")
        self.assertAllowed(self.hook("Edit", {"file_path": os.path.join(self.p, "tickets", "slips.md"),
                                              "old_string": "| open", "new_string": "| no check: cannot be tried | closed"}))


class Pages(Each):
    """3, audit 85: templates, php, njk and a connected tool's write."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "web-pages", "--mode", "block").returncode, 0)

    def test_refused(self):
        for name in ("templates/home.njk", "index.php", "views/a.ejs", "templates/base.html"):
            with self.subTest(name):
                self.assertRefused(self.hook("Write", {"file_path": os.path.join(self.p, name),
                                                       "content": "<p>Lorem ipsum dolor</p>"}))
        self.assertRefused(self.hook("mcp__files__write_file", {"path": os.path.join(self.p, "about.html"),
                                                                "content": "<p>Lorem ipsum</p>"}))

    def test_filled_braces_pass(self):
        self.assertAllowed(self.hook("Write", {"file_path": os.path.join(self.p, "templates", "mail.njk"),
                                               "content": "<p>Hello {{ name }}, {{ Your Order }}</p>"}))
        self.assertAllowed(self.hook("mcp__files__write_file", {"path": os.path.join(self.p, "about.html"),
                                                                "content": "<p>We sell ferns.</p>"}))


if __name__ == "__main__":
    unittest.main()
