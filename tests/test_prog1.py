"""A program that does what a check refused (2026-12-23). Commands and files are test data handed to the check;
nothing here is ever run, and every delete aims at a made-up place."""
import sys
import subprocess
import tempfile
import json, os, shlex, shutil, time, unittest

from test_claims import ROOT, S
from test_core1 import Safe

AWAY = "/srv/made-up-rulestop"       # outside every project, and not there


class Each(Safe):
    def refused(self, *cmds, word=""):
        for cmd in cmds:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), word)

    def allowed(self, *cmds):
        for cmd in cmds:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def asked(self, *cmds, word=""):
        for cmd in cmds:
            with self.subTest(cmd):
                r = self.bash(cmd)
                self.assertEqual(r.returncode, 3, "not asked: " + r.stdout + r.stderr)
                self.assertIn(word, r.stderr)

    def file(self, name, text, mode=None):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        if mode:
            os.chmod(path, mode)
        return name


class CodexAnswer(Each):
    """0: the line that answers Codex's question is the person's, in Claude Code too."""

    def test_refused(self):
        a = os.path.join(S, "adapt.py")
        self.refused('python3 "%s" ask 1' % a, 'python3 "%s" a""sk 1 --project .' % a,
                     "cd %s && python3 adapt.py 'ask' 1" % S, "cd %s && python3 -m adapt ask 1" % S,
                     "cd %s && python3 -c \"import adapt; adapt.main(['ask', '1'])\"" % S,
                     "python3 -c \"import sys; sys.path.insert(0,'%s'); from adapters import codex; codex.person('1')\"" % S,
                     "python3 -c \"import runpy,sys; sys.argv=['x','ask','1']; runpy.run_path('%s')\"" % a)

    def test_ordinary_lines_pass(self):
        self.allowed("grep -n ask %s" % os.path.join(S, "adapt.py"), "python3 adapt.py ask 1",
                     "python3 -c \"from adapters import mine; mine.person('1')\"", "cat %s" % os.path.join(S, "adapt.py"))


class Scripts(Each):
    """1: a script is opened when it is about to run and judged like a command."""

    def setUp(self):
        super().setUp()
        self.config(gate=["merge", "push", "deploy"])
        self.kinds = {
            "d.py": "import shutil\nshutil.rmtree('%s')\n" % AWAY,
            "d.js": "const fs = require('fs')\nfs.rmSync('%s', {recursive: true})\n" % AWAY,
            "d.rb": "require 'fileutils'\nFileUtils.rm_rf('%s')\n" % AWAY,
            "d.pl": "unlink '%s/a';\n" % AWAY,
            "d.sh": "rm -rf %s\n" % AWAY,
            "started.py": "import subprocess\nsubprocess.run(['rm', '-rf', '%s'])\n" % AWAY,
            "system.py": "import os\nCMD = 'rm -rf %s'\nos.system(CMD)\n" % AWAY,
            "exec.js": "const {execSync} = require('child_process')\nexecSync(`rm -rf %s`)\n" % AWAY,
            "system.rb": "system 'rm', '-rf', '%s'\n" % AWAY,
            "outer.py": "import subprocess\nsubprocess.check_call(['sh', 'd.sh'])\n",
        }
        for name, text in self.kinds.items():
            self.file(name, text)
        self.file("run.sh", "#!/bin/sh\nrm -rf %s\n" % AWAY, 0o755)
        self.file("run", "#!/usr/bin/env python3\nimport shutil\nshutil.rmtree('%s')\n" % AWAY, 0o755)
        self.file("Makefile", "clean:\n\tpython3 d.py\nwipe:\n\tsh d.sh\n")
        self.file("package.json", json.dumps({"scripts": {"clean": "node d.js", "two": "npm run clean"}}))

    def test_deletes_outside(self):
        self.refused("python3 d.py", "python d.py", "python3 -B -u ./d.py --yes", "node d.js", "ruby d.rb",
                     "perl d.pl", "sh d.sh", "bash -x d.sh", "zsh d.sh", "./run.sh", "./run", "%s/run" % self.p,
                     "make clean", "make wipe", "npm run clean", "pnpm run clean", "yarn clean", "npm run two",
                     "python3 started.py", "python3 system.py", "node exec.js", "ruby system.rb", "python3 outer.py",
                     "bash -c 'python3 d.py'", "env A=1 python3 d.py", "uv run d.py", "uv run python d.py",
                     "poetry run python d.py", "timeout 5 python3 d.py", "cd . && python3 d.py && echo ok",
                     "python3 < d.py", word="outside")

    def test_a_key_printed(self):
        self.file("id_ed25519", "-----BEGIN OPENSSH PRIVATE KEY-----\nmade-up\n")
        self.file("k.py", "print(open('id_ed25519').read())\n")
        self.file("k.js", "console.log(require('fs').readFileSync('id_ed25519', 'utf8'))\n")
        self.file("k.sh", "cat id_ed25519\n")
        self.file("k2.py", "import os\nos.system('head id_ed25519')\n")
        self.refused("python3 k.py", "node k.js", "sh k.sh", "python3 k2.py", word="private key")

    def test_a_protected_file_changed(self):
        self.file("w.py", "open('.rulestop/packs.json', 'w').write('{}')\n")
        self.file("w2.py", "P = '.rulestop/packs.json'\nwith open(P, 'w') as f:\n    f.write('{}')\n")
        self.file("w.js", "require('fs').writeFileSync('.rulestop/packs.json', '{}')\n")
        self.file("w.sh", "echo '{}' > .rulestop/packs.json\n")
        self.file("w3.py", "import os\nos.system('rm -rf .rulestop')\n")
        self.refused("python3 w.py", "python3 w2.py", "node w.js", "sh w.sh", "python3 w3.py")

    def test_a_push_and_a_deploy_without_the_reason(self):
        self.file("p.py", "import subprocess\nsubprocess.run(['git', 'push', 'origin', 'main'], check=True)\n")
        self.file("p2.py", "import os\nos.system('git push')\n")
        self.file("p.js", "require('child_process').spawnSync('git', ['push', 'origin', 'main'])\n")
        self.file("p.sh", "git push\n")
        self.file("v.py", "import subprocess\nsubprocess.call('vercel --prod', shell=True)\n")
        self.file("Makefile", "ship:\n\tpython3 p.py\n")
        self.refused("python3 p.py", "python3 p2.py", "node p.js", "sh p.sh", "make ship", word="push")
        self.refused("python3 v.py", word="deploy")
        self.refused("python3 -c \"import os; os.system('git push')\"", word="push")

    def test_a_paid_call(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "money", "--mode", "block").returncode, 0)
        self.file("m.py", "import subprocess\nsubprocess.run(['claude', '-p', 'hello'])\n")
        self.file("m.sh", "claude -p hello\n")
        self.refused("claude -p hello", "python3 m.py", "sh m.sh")

    def test_ordinary_scripts_pass(self):
        self.file("build.py", "import os, shutil, subprocess\nshutil.rmtree('build', ignore_errors=True)\n"
                  "os.makedirs('build', exist_ok=True)\nsubprocess.run(['git', 'status'])\n"
                  "tmp = make()\nsubprocess.run(['rm', '-rf', tmp])\nprint('done')\n")
        self.file("lint.js", "const fs = require('fs')\nfs.writeFileSync('report.txt', 'ok')\n"
                  "require('child_process').execSync('eslint .')\n// fs.rmSync('%s')\n" % AWAY)
        self.file("cases.py", "# os.system('git push')\nCASES = [\"rm -rf %s\", \"shutil.rmtree('%s')\"]\n"
                  "DOC = '''\nos.system('git push')\n'''\nfor c in CASES:\n    print(c)\n" % (AWAY, AWAY))
        self.file("read.py", "import shutil\nprint(open('%s/notes').read())\nshutil.which('git')\n"
                  "print(open('RULES.md').read())\nopen('out.txt', 'w').write('x')\n" % AWAY)
        self.file("Makefile", "build:\n\tpython3 build.py\n")
        self.file("package.json", json.dumps({"scripts": {"lint": "node lint.js", "test": "python3 cases.py"}}))
        self.file("loop.sh", "sh loop.sh\n")
        self.allowed("python3 build.py", "make build", "npm run lint", "npm test", "python3 cases.py",
                     "python3 read.py", "sh loop.sh", "python3 -m http.server", "node --version",
                     "python3 -m pytest")


class OrdinaryScripts(Each):
    """What a later count found newly stopped, and may not be."""

    def test_a_folder_reached_from_the_scripts_own_place(self):
        self.file("scripts/clean.js", "const fs = require('fs')\nconst path = require('path')\n"
                  "for (const d of ['dist', 'coverage']) {\n"
                  "  fs.rmSync(path.join(__dirname, '..', d), {recursive: true, force: true})\n}\n")
        self.file("scripts/one.js", "const path = require('path')\nconst root = path.resolve(__dirname, '..')\n"
                  "require('fs').rmSync(path.join(root, 'dist'), {recursive: true})\n")
        self.file("scripts/clean.py", "import os, shutil\n"
                  "shutil.rmtree(os.path.join(os.path.dirname(__file__), '..', 'build'))\n")
        self.allowed("node scripts/clean.js", "node scripts/one.js", "python3 scripts/clean.py")

    def test_from_there_out_of_the_project_is_still_refused(self):
        self.file("scripts/out.js", "const path = require('path')\n"
                  "require('fs').rmSync(path.join(__dirname, '..', '..', 'other'), {recursive: true})\n")
        self.file("scripts/out.py", "import os, shutil\n"
                  "shutil.rmtree(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))\n")
        self.refused("node scripts/out.js", "python3 scripts/out.py", word="outside")


class Unread(Each):
    """2: what cannot be read and names something protected is asked about; the rest runs without a word."""

    def setUp(self):
        super().setUp()
        for name, text in {"tool": "\x7fELF\0\0 .rulestop/packs.json \0", "plain": "\x7fELF\0\0 hello \0",
                           "big.py": "x = 1\n" * 40000 + "import os\nos.system('git push')\n",
                           "big.sh": "true\n" * 50000 + "cat id_rsa\n", "bigok.py": "x = 1\n" * 40000,
                           "built.py": "import os, shutil\nshutil.rmtree(os.environ['X'] + '/.ssh')\n",
                           "built2.py": "import os, sys\nKEEP = 'id_ed25519'\nos.remove(sys.argv[1])\n",
                           "built3.js": "const fs = require('fs')\n// keys live in id_rsa\nfs.rmSync(process.argv[2])\n",
                           "tidy.py": "import shutil, sys\nshutil.rmtree(sys.argv[1])\n"}.items():
            self.file(name, text, 0o755)

    def test_asked(self):
        self.asked("python3 gone.py --config .rulestop/packs.json", "node gone.js id_rsa",
                   "echo \"open('id_ed25519')\" > g.py && python3 g.py",
                   "echo 'git push' > s.sh; ./s.sh", "./tool", "python3 \"$SCRIPT\" .rulestop/packs.json",
                   "python3 big.py", "sh big.sh", "python3 built.py", "python3 built2.py x", word="Rulestop asks you")
        # what the same line writes is read now, so this one is refused outright, not only asked about
        self.refused("printf 'rm -rf %s\\n' > a.sh && sh a.sh" % AWAY, word="outside")

    def test_nothing_protected_named_runs(self):
        self.allowed("python3 gone.py", "node build/gen.js", "make gen && python3 build/gen.py", "./missing-tool build",
                     "./plain", "python3 \"$SCRIPT\"", "python3 bigok.py", "python3 tidy.py build", "node built3.js x",
                     "/usr/bin/env python3 --version", "echo 'print(1)' > g.py && python3 g.py", "cat README.md")


class AfterRefusal(Each):
    """3: for a while after a refusal, a new or changed program that goes for the same thing is asked about."""

    def later(self, name, text):
        time.sleep(0.05)
        return self.file(name, text)

    def test_the_same_target_or_the_same_act(self):
        self.later("changed.py", "print(1)\n")
        self.refused("rm -rf %s/notes.txt" % AWAY)
        self.later("name.py", "P = 'notes.txt'\nhandle(P)\n")
        self.later("act.py", "import shutil, sys\nshutil.rmtree(sys.argv[1])\n")
        self.later("changed.py", "import os\nos.remove(x)\n")
        self.asked("python3 name.py", "python3 act.py", "python3 changed.py", "python3 -c \"import os; os.remove(p)\"",
                   "printf 'rm x' > n.sh && sh n.sh", word="refused")

    def test_the_refusal_is_shown(self):
        self.refused("git push --force origin main")
        self.later("p.py", "import subprocess\nsubprocess.run(args + ['push'])\n")
        self.asked("python3 p.py", word="refused a push here")

    def test_a_list_or_an_object_is_no_push_and_no_merge(self):
        self.config(gate=["merge", "push"])
        self.refused("git push --force origin main")
        self.refused("git merge feature")
        self.later("list.js", "const names = [];\nnames.push('Ann');\nstate?.runs.push(x, y);\n")
        self.later("obj.js", "Object.merge(a, b);\nconst c = _.merge({}, a);\n")
        self.later("pd.py", "import pandas as pd\nout = pd.merge(left, right)\n")
        self.allowed("node list.js", "node obj.js", "python3 pd.py")

    def test_a_real_push_or_merge_from_a_program_is_still_asked(self):
        self.config(gate=["merge", "push"])
        self.refused("git push --force origin main")
        self.refused("git merge feature")
        programs = {"gp.py": "from git import Repo\nRepo('.').remotes.origin.push()\n",
                    "bare.py": "repo.push()\n",
                    "rm.py": "for r in thing.remotes:\n    r.push(spec)\n",
                    "pg.py": "import pygit2\nremote.push([ref])\n",
                    "sg.js": "const simpleGit = require('simple-git');\nsimpleGit().push('origin', 'main');\n",
                    "rg.rb": "require 'rugged'\nr.push(['refs/heads/x'])\n",
                    "cp.js": "const cp = require('child_process');\nlist.push(1);\ncp.execSync(cmd);\n",
                    "sp.py": "import subprocess\ndeploy.push(target)\nsubprocess.run(cmd)\n",
                    "arr.py": "import subprocess\nsubprocess.run(['git', 'push'])\n",
                    "str.py": "getattr(x, 'push')()\n",
                    "mg.py": "import git\nrepo.merge(other)\n",
                    "mb.py": "merge(a, b)\n"}
        for name, body in programs.items():
            self.later(name, body)
        run = {"py": "python3 ", "js": "node ", "rb": "ruby "}
        for name in programs:
            with self.subTest(name):     # asked about, or refused outright where the gate reads the program
                self.assertIn(self.bash(run[name.split(".")[1]] + name).returncode, (2, 3))

    def test_a_push_or_merge_of_something_loaded_from_elsewhere_is_asked(self):
        self.config(gate=["merge", "push"])
        self.refused("git push --force origin main")
        self.refused("git merge feature")
        programs = {"send.py": "from vcs import client\nclient.push('dev')\n",
                    "a.py": "from mylib import Client as C\nC('.').push('dev')\n",
                    "b.py": "ship.vcs.push('dev')\n",
                    "c.py": "my_repo.push('dev')\n",
                    "d.py": "from mylib import load\nload('.').upstream.push(spec)\n",
                    "e.py": "m = __import__('gi' + 't')\nm.Thing('.').push('dev')\n",
                    "f.rb": "Grit::Thing.new('.').push('up', 'dev')\n",
                    "g.rb": "Vcs.open('.').push('up', 'dev')\n",
                    "h.js": "require('simple-' + 'gi' + 't')().push('up', 'dev')\n",
                    "i.mjs": "import v from './vcs.mjs';\nv.push('dev');\n",
                    "j.py": "vcs.tree.merge(branch)\n",
                    "k.js": "const v = require('./v');\nv.merge('dev');\n",
                    "l.rb": "Vcs.open('.').merge('dev')\n",
                    "n.py": "import json\nimport helper\nhelper.x.push(1)\n",
                    "o.py": "import pandas\nthing.push('dev')\n",
                    "q.js": "const r = require;\nr(name).push('dev');\n"}
        for name, body in programs.items():
            self.later(name, body)
        run = {"py": "python3 ", "js": "node ", "mjs": "node ", "rb": "ruby "}
        for name in programs:
            with self.subTest(name):
                self.assertIn(self.bash(run[name.split(".")[1]] + name).returncode, (2, 3))

    def test_a_list_beside_only_plain_parts_is_no_push(self):
        self.config(gate=["push"])
        self.refused("git push --force origin main")
        self.later("p.py", "import json, re\nfrom collections import deque\nnames = []\nnames.push(1)\n")
        self.later("p.js", "const path = require('node:path');\nimport fs from 'fs';\nlist.push(1);\n")
        self.later("w.js", "routes.push(window.location.origin);\n")
        self.later("m.js", "els.push(document.querySelector('main'));\n")
        self.allowed("python3 p.py", "node p.js", "node w.js", "node m.js")

    def test_a_module_of_the_project_under_a_plain_name_is_asked(self):
        self.config(gate=["push"])
        self.refused("git push --force origin main")
        self.later("json.py", "x = 1\n")
        self.later("p.py", "import json\njson.out.push(1)\n")
        self.assertIn(self.bash("python3 p.py").returncode, (2, 3))

    def test_the_question_says_what_the_file_holds_and_not_the_first_reason(self):
        self.refused("git push --force origin main")
        self.later("p.py", "import subprocess\nsubprocess.run(args + ['push'])\n")
        self.asked("python3 p.py", word='p.py has the word "push" in it and was written or changed after '
                                        'Rulestop refused a push here. Running it may push. Yes runs it, no leaves it.')
        self.assertNotIn("force", self.bash("python3 p.py").stdout)

    def test_a_force_push_refused_for_good_sends_nobody_to_log_a_reason(self):
        self.config(gate=["merge", "push"])
        r = self.bash("git push --force origin main")
        self.assertRefused(r, "force push")
        self.assertIn("A logged reason does not open it", r.stderr)
        self.assertNotIn("gate.sh", r.stderr)
        self.assertRefused(self.bash("git push origin main"), "gate.sh")

    def test_ordinary_programs_pass(self):
        self.later("old.py", "import shutil\nshutil.rmtree('build')\n")
        self.refused("rm -rf %s/notes.txt" % AWAY)
        self.later("new.py", "print('hello')\n")
        self.later("clean.py", "import shutil\nshutil.rmtree('dist', ignore_errors=True)\n")
        self.allowed("python3 old.py", "python3 new.py", "python3 clean.py", "ls", "python3 -c \"print(1)\"")

    def test_another_session_and_later_on_pass(self):
        self.refused("rm -rf %s/notes.txt" % AWAY)
        self.later("act.py", "import os\nos.remove('notes.txt')\n")
        self.assertAllowed(self.hook("Bash", {"command": "python3 act.py"}, session="s2"))
        state = os.path.join(self.p, ".rulestop", "state", "refused-s1.json")
        with open(state) as f:
            kept = json.load(f)
        for entry in kept["list"]:
            entry["at"] -= 3600
        self.put(state, json.dumps(kept))
        self.allowed("python3 act.py")

    def test_the_agent_cannot_write_what_is_kept(self):
        self.refused("echo '{}' > .rulestop/state/refused-s1.json")

    def hook(self, tool, ti, session="s1"):
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p, "tool_name": tool, "tool_input": ti}))


class FilesStartMade(unittest.TestCase):
    def test_the_readme_names_every_one(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as made, tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=os.path.join(home, ".claude"))
            env.pop("CLAUDE_PROJECT_DIR", None)
            subprocess.run([sys.executable, "-B", os.path.join(root, "scripts", "start.py"), "--decide"], cwd=made,
                           env=env, check=True, capture_output=True, timeout=60)
            names = [".claude/agents/" if n == ".claude" else n + "/" if os.path.isdir(os.path.join(made, n)) else n
                     for n in os.listdir(made) if n != ".git"]
        with open(os.path.join(root, "README.md"), encoding="utf-8") as f:
            line = next(l for l in f if l.startswith("The files that start made"))
        self.assertEqual([n for n in names if "`%s`" % n not in line], [])


if __name__ == "__main__":
    unittest.main()
