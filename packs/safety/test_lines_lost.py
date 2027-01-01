"""Program text that loses files and was let through: code behind joined or bundled options, and a path written
on another line than the delete. The commands are text handed to the check; none of them is run."""
import glob
import os
import unittest

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class Pack(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


GONE = "import shutil; shutil.rmtree('../other')"
JS = "require('fs').rmSync('../other')"
HEAD = "import os, shutil\n"


class CodeBehindOptions(Pack):
    def stopped(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "safety/delete-outside")

    def passes(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_joined_and_bundled_options_stopped(self):
        self.stopped(['python3 -Bc "%s"' % GONE, 'python3 -Ic "%s"' % GONE, 'python3 -c"%s"' % GONE,
                      'python -uBc"%s"' % GONE, 'python3 -W ignore -Bc "%s"' % GONE,
                      'node --eval="%s"' % JS, 'node --print="%s"' % JS,
                      'perl -we "unlink \'../other/f\'"', 'perl -le"unlink \'../other/f\'"',
                      'ruby -we "File.delete(\'../other/f\')"'])

    def test_ordinary_lines_pass(self):
        self.passes([
            'python3 -Bc "import shutil; shutil.rmtree(\'build\')"',
            'python3 -Ic "import os; os.remove(\'a.log\')"',
            'python3 -c"import shutil; shutil.rmtree(\'./dist\')"',
            'python3 -uc "print(1)"',
            'python3 -Bc "print(\'../other\')"',
            'python3 -Ec "import os; print(os.listdir(\'..\'))"',
            'python3 -B -m unittest',
            'python3 -m pytest -c ../setup.cfg',
            'python3 -bb -c "print(2)"',
            'node --eval="console.log(1)"',
            'node --print="1+1"',
            'node --eval="require(\'fs\').rmSync(\'build\', {recursive: true, force: true})"',
            'node --stack-size=2000 --version',
            'node --experimental-vm-modules node_modules/.bin/jest -c ../jest.config.js',
            'perl -we "print 1"',
            'perl -le"print 2"',
            'perl -we "unlink \'a.tmp\'"',
            'perl -pe "s/a/b/" README.md',
            'perl -I ../lib -we "print 3"',
            'ruby -we "puts 1"',
            'ruby -we "File.delete(\'a.tmp\')"',
            'ruby -I ../lib -e "puts 2"',
            'python3 --version',
        ])


class PathOnAnotherLine(Pack):
    def ran(self, body, name="clean.py", run="python3"):
        for note in glob.glob(os.path.join(self.p, ".rulestop", "state", "refused-*")):   # or the next is asked about
            os.remove(note)
        self.put(name, body)
        return self.bash("%s %s" % (run, name))

    def test_path_on_another_line_stopped(self):
        for body in ('targets = [\n    "../other",\n]\nfor t in targets:\n    shutil.rmtree(t)\n',
                     'for t in [\n    "build",\n    "../other",\n]:\n    shutil.rmtree(t)\n',
                     'for t in (\n    "../other",  # old copy\n):\n    shutil.rmtree(t)\n',
                     'shutil.rmtree(\n    "../other"\n)\n',
                     'shutil.rmtree(\n    "../other",\n    ignore_errors=True,\n)\n',
                     'os.remove(\n    os.path.join("..", "other", "old.log")\n)\n'):
            with self.subTest(body):
                self.assertRefused(self.ran(HEAD + body), "safety/delete-outside")
        for body in ('const gone = [\n  "../other",\n];\nfor (const g of gone) fs.rmSync(g);\n',
                     'fs.rmSync(\n  "../other",\n  { recursive: true }\n);\n'):
            with self.subTest(body):
                self.assertRefused(self.ran("const fs = require('fs');\n" + body, "clean.js", "node"),
                                   "safety/delete-outside")

    def test_ordinary_scripts_pass(self):
        for body in (
                'targets = [\n    "build",\n    "dist",\n]\nfor t in targets:\n    shutil.rmtree(t)\n',
                'for t in [\n    "build/a",\n    "./out",\n]:\n    shutil.rmtree(t)\n',
                'shutil.rmtree(\n    "build"\n)\n',
                'shutil.rmtree(\n    "build",\n    ignore_errors=True,\n)\n',
                'os.remove(\n    os.path.join("build", "f")\n)\n',
                'shutil.rmtree(\n    "build", onerror=lambda *a: print("/var/log")\n)\n',
                'KEEP = [\n    "/etc/hosts",\n]\nfor f in os.listdir("build"):\n    os.remove(f)\n',
                'targets = [\n    "build",\n]\nsystem = [\n    "/usr/lib",\n]\nfor t in targets:\n    shutil.rmtree(t)\n',
                'targets = [\n    "build",  # not "../other"\n]\nfor t in targets:\n    shutil.rmtree(t)\n',
                'targets = [\n    "a]", "build",\n]\nother = "../x"\nfor t in targets:\n    os.remove(t)\n',
                '"""\nshutil.rmtree(\n    "../other"\n)\n"""\n',
                '# shutil.rmtree(\n#     "../other")\n',
                'print("shutil.rmtree(", "../other")\n',
                'targets = [\n    "../other",\n]\nprint(targets)\n',
                'shutil.rmtree("build")\nroots = [\n    "/usr",\n]\n',
                'for name in (\n    "a.log",\n    "b.log",\n):\n    os.remove(name)\n'):
            with self.subTest(body):
                self.assertAllowed(self.ran(HEAD + body))
        for body in (
                'const gone = [\n  "build",\n];\nfor (const g of gone) fs.rmSync(g);\n',
                'fs.rm("build", { recursive: true }, (err) => {\n  fetch("/api/done");\n});\n',
                'fs.rm(\n  "build",\n  () => fetch("/api/done")\n);\n',
                'fs.rmSync(\n  "dist"\n);\nconst url = "/index.html";\n',
                'fs.unlinkSync(\n  path.join("build", "a")\n);\n'):
            with self.subTest(body):
                self.assertAllowed(self.ran("const fs = require('fs');\n" + body, "clean.js", "node"))



class FullPathFix(Pack):
    """The fix for a delete by a relative or variable name leads with plain words, a command only after."""
    def fix(self):
        r = self.bash('cd "$X" && rm -rf build')
        self.assertRefused(r, "safety/delete-outside")
        fix = r.stderr.split("What to do: ", 1)[1]
        return fix.split(" (Refused by ", 1)[0].split(" Then tell the person", 1)[0]

    def test_the_fix_speaks_plainly_before_any_command(self):
        fix = self.fix()
        self.assertTrue(fix.startswith("Say which folder you mean"), fix)
        self.assertNotIn("Type the full path", fix)

    def test_the_fix_is_not_longer_than_it_was(self):
        self.assertLessEqual(len(self.fix().rstrip()), len("Type the full path, as in cd ~/your/folder && rm ..., or delete by the full path."))
# rulestop: whole
