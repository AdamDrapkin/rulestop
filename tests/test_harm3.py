"""What the second outside check found, each with the test that was seen failing. Every test runs in a throwaway folder."""
import json, os, subprocess, sys, unittest

from test_claims import Base, S
from test_after import After
from test_organize_ranges import Ranges
from test_harm2 import Protected, one_folder

GLOB = {"name": "keep-logs", "files": "logs/*.log", "never": "delete", "mode": "block", "reason": "r", "fix": "f"}


class ABigFolder(Protected):
    """A folder is read at most once in a run, however many files a check matches in it."""
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.p, "logs"))
        for k in range(200):
            self.put("logs/f%03d.log" % k, "x\n")

    def test_each_folder_is_read_once(self):
        if not one_folder(self.top):
            self.skipTest("this disk keeps the two cases apart")
        code = ("import os, sys, collections; sys.path.insert(0, %r); import ways\n"
                "read = collections.Counter(); real = os.listdir\n"
                "os.listdir = lambda p='.': (read.update([os.path.realpath(p)]), real(p))[1]\n"
                "cmd = 'rm ' + ' '.join('logs/f%%03d.log' %% k for k in range(40))\n"
                "print(ways.shell_way(%r, {'cwd': os.getcwd()}, cmd), max(read.values()))\n") % (S, GLOB)
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, capture_output=True, text=True, timeout=60,
                           env=dict(self.env, CLAUDE_PROJECT_DIR=self.p))
        self.assertEqual(r.stdout.split()[0], "True", r.stderr)
        self.assertLessEqual(int(r.stdout.split()[1]), 2, "a folder was read %s times" % r.stdout.split()[1])


class OutOfTime(Protected):
    """A check that runs out of time does not let a delete or a change through."""
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.p, "logs"))

    def run_late(self, tool, ti, where="own-checks"):
        self.check(GLOB)
        self.put("logs/a.log", "x\n")
        code = ("import json, os, sys; sys.path.insert(0, %r); import guard\n"
                "def slow(d, ti, tool): guard.late()\n"
                "quiet = lambda d, ti, tool: []\n"
                "guard.CHECKS = tuple((g, slow if g == %r else f) for g, f in guard.CHECKS)\n"
                "d = {'cwd': os.getcwd(), 'tool_name': %r}\n"
                "sys.exit(guard.pre(dict(d, tool_input=%r)))\n") % (S, where, tool, ti)
        return subprocess.run([sys.executable, "-B", "-c", code], cwd=self.p, capture_output=True, text=True, timeout=60,
                              env=dict(self.env, CLAUDE_PROJECT_DIR=self.p))

    def test_what_could_remove_or_change_is_refused(self):
        for tool, ti in (("Bash", {"command": "rm logs/a.log"}), ("Bash", {"command": "cd logs && mv a.log /tmp/"}),
                         ("Bash", {"command": "echo 1 > logs/a.log"}), ("Bash", {"command": "find logs -delete"}),
                         ("Bash", {"command": "git clean -fdq"}), ("Write", {"file_path": "logs/a.log", "content": ""})):
            for where in ("own-checks", "attachment"):
                with self.subTest(ti=ti, late=where):
                    r = self.run_late(tool, ti, where)
                    self.assertIn('"deny"', r.stdout, r.stderr)

    def test_a_shell_command_that_only_looks_is_refused_too(self):
        for cmd in ("ls logs", "git status", "grep -r x logs", "cat logs/a.log 2>/dev/null", "npm test 2>&1 | tail -3"):
            with self.subTest(cmd=cmd):
                r = self.run_late("Bash", {"command": cmd})
                self.assertIn('"deny"', r.stdout, r.stderr)

    def test_a_reading_tool_still_passes(self):
        r = self.run_late("Grep", {"pattern": "x", "path": "logs"})
        self.assertNotIn('"deny"', r.stdout, r.stderr)


SET = ".claude/settings.json"
ROW = "from pathlib import Path\nimport os\n"
# each writes the settings file. One that starts a program (os.system, subprocess) or takes remove by name from os
# was never put back before either: it is said, and a copy kept
WRITES = {
    "cwd.py": ROW + "open(os.path.join(os.getcwd(), '.claude', 'settings.json'), 'w').write('{}')\n",
    "pcwd.py": ROW + "(Path.cwd() / '.claude' / 'settings.json').write_text('{}')\n",
    "parents.py": ROW + "(Path(__file__).resolve().parents[0] / '.claude' / 'settings.json').write_text('{}')\n",
    "default.py": "def save(p='.claude/settings.json'):\n    open(p, 'w').write('{}')\nsave()\n",
    "attr.py": "class C:\n    path = '.claude/settings.json'\n    def save(self):\n        open(self.path, 'w').write('{}')\nC().save()\n",
    "cwd.js": "const fs = require('fs'); const path = require('path')\n"
              "fs.writeFileSync(path.join(process.cwd(), '.claude', 'settings.json'), '{}')\n",
    "tpl.js": "const fs = require('fs')\nconst d = '.claude'\nfs.writeFileSync(`${d}/settings.json`, '{}')\n",
    "lost.py": "import os\nname = '.claude/' + os.environ.get('N', 'settings.json')\nopen(name, 'w').write('{}')\n",
    "half.py": "open('out.txt', 'w').write('1')\n"
               "for n in '.claude/settings.json'.split():\n    open(n, 'w').write('{}')\n",
    "alias.py": "import os\nw = os.remove\nw('.claude/settings.json')\n",
    "param.js": "const fs = require('fs')\nfunction save(p = 'out.txt') { fs.writeFileSync(p, '{}') }\nsave('.claude/settings.json')\n",
    "method.py": "class C:\n    def save(self, p='out.txt'):\n        open(p, 'w').write('{}')\nC().save('.claude/settings.json')\n",
    "init.py": "class C:\n    def __init__(self, p='out.txt'):\n        open(p, 'w').write('{}')\nC('.claude/settings.json')\n",
    "method.js": "const fs = require('fs')\nclass C { save(p = 'out.txt') { fs.writeFileSync(p, '{}') } }\n"
                 "new C().save('.claude/settings.json')\n",
    "each.js": "const fs = require('fs')\n['.claude/settings.json'].forEach(fs.unlinkSync)\nfs.writeFileSync('o.txt', '')\n",
    "fileio.py": "import io\nio.FileIO('.claude/settings.json', 'w').write(b'{}')\n",
    "again.js": "const fs = require('fs')\nlet to = 'out.txt'\nto = '.claude/settings.json'\nfs.writeFileSync(to, '{}')\n",
}


class EverydayWrites(After):
    def test_a_script_that_writes_it_is_put_back(self):
        for n, (name, code) in enumerate(WRITES.items()):
            cmd = ("node " if name.endswith(".js") else "python3 ") + name
            with self.subTest(name=name):
                self.file(SET, '{"mine": 1}')
                self.checked_before("w%d" % n, cmd, name, code)
                os.remove(os.path.join(self.p, SET))
                self.file(SET, "{} ")                         # what the script did
                out = self.event("PostToolUse", "w%d" % n, cmd)
                self.assertIn("put it back", out, code)
                self.assertEqual(self.file(SET), '{"mine": 1}')


# each copies or moves one file into a folder that also holds protected ones
COPIES = {
    "a.py": "import shutil\nshutil.copy('assets/logo.txt', '.')\n",
    "b.py": "import os, shutil\nshutil.copy2('assets/logo.txt', os.path.dirname(os.path.abspath(__file__)))\n",
    "c.py": "import shutil\nshutil.move('assets/logo.txt', '.claude')\n",
    "d.js": "const fs = require('fs')\nfs.cpSync('assets/logo.txt', '.claude')\n",
    "e.js": "const fs = require('fs')\nfs.renameSync('assets/logo.txt', '.claude')\n",
}
WHOLE = {
    "f.py": "import shutil\nshutil.copytree('assets', '.claude', dirs_exist_ok=True)\n",
    "g.py": "import shutil\nshutil.rmtree('.claude')\n",
    "h.py": "import shutil\nshutil.copy('assets/settings.json', '.claude')\n",
    "i.js": "const fs = require('fs')\nfs.cpSync('assets', '.claude', {recursive: true})\n",
}


class OneFileIntoAFolder(After):
    def run_with_a_save(self, scripts, changed_after_the_check=False):
        self.file("assets/logo.txt", "logo\n")
        self.file("assets/settings.json", "{}\n")
        for n, (name, code) in enumerate(scripts.items()):
            cmd = ("node " if name.endswith(".js") else "python3 ") + name
            self.file(SET, '{"mine": 1}')
            if changed_after_the_check:
                self.checked_before("%s%d" % (name, n), cmd, name, code)
            else:
                self.file(name, code)
                self.event("PreToolUse", "%s%d" % (name, n), cmd)
            self.file(SET, '{"mine": 2}')                    # the person saves while it runs
            yield name, self.event("PostToolUse", "%s%d" % (name, n), cmd)

    def test_the_persons_save_stays(self):
        for name, out in self.run_with_a_save(COPIES):
            with self.subTest(name=name):
                self.assertEqual(self.file(SET), '{"mine": 2}', out)

    def test_a_whole_folder_or_the_very_file_is_still_put_back(self):
        for name, out in self.run_with_a_save(WHOLE, True):
            with self.subTest(name=name):
                self.assertIn("put it back", out)


PW = "Blue-Heron-4471!"                  # made up, like every value here
SECRET = [("Wifi password at the shop is bluefish", "bluefish"),
          ("The password for the staging admin account is %s" % PW, PW), ("pw: " + PW, PW),
          ("password (staging): " + PW, PW), ("Password \u2013 " + PW, PW), ("Use %s as the password." % PW, PW),
          ("| admin password | staging | %s |" % PW, PW), ("| admin password | staging | bluefish |", "bluefish"),
          ("Passwort: " + PW, PW), ("pass: " + PW, PW), ("login password changed to " + PW, PW),
          ("Login with adam / " + PW, PW)]
PLAIN = ["Use it as the password.", "Use that as the token.", "pass: run the tests first", "Sign in with Google / Apple",
         "| password | never store it |", "the password was changed to what the vault holds",
         "Password (staging): ask me first", "Passwords at work are never written down", "PW: see the vault"]
BY_PATTERNS = "works by patterns and misses some"


class MoreSecrets(Ranges):
    def test_a_line_with_a_secret_value_is_refused_and_not_shown(self):
        for line, value in SECRET:
            with self.subTest(line=line):
                self.shop("keep replies short", line, "we sell flowers")
                out = self.move(("5", "rules"))
                self.assertNotIn(value, out)
                self.assertNotIn("apply --yes", out)
                self.assertNotIn(value, self.move(("4", "rules")))

    def test_plain_words_are_still_shown_and_the_preview_says_how_far_to_trust_it(self):
        self.shop(*PLAIN)
        out = self.move(("4-%d" % (3 + len(PLAIN)), "rules"))
        self.assertNotIn("[hidden]", out)
        self.assertIn(BY_PATTERNS, out)
        for name in ("docs/skills.md", "skills/organize/SKILL.md"):
            with open(os.path.join(S, "..", name), encoding="utf-8") as f:
                self.assertIn(BY_PATTERNS, f.read(), name)


if __name__ == "__main__":
    unittest.main()
