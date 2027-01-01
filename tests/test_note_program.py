"""A program that only writes the project's own notes is not refused, or put to the person, for what the words name.
Each harmful cousin beside it stays refused or asked. The commands are test data: handed to the check as text."""
import os, unittest

from test_dayone import Raw

WORDS = "Next: the person checks the deploy gate in .rulestop, then runs it."


def prog(body, quote="'"):
    return "python3 - <<%sEOF%s\n%s\nEOF" % (quote, quote, body)


def adds(path, line=WORDS):
    return 'p="%s"\ns=open(p).read()\nopen(p,"w").write(s+"%s\\n")' % (path, line)


class NoteProgram(Raw):
    def setUp(self):
        super().setUp()
        home = os.path.join(self.top, "home")
        os.mkdir(home)
        self.env.update(HOME=home, USERPROFILE=home)
        os.mkdir(os.path.join(self.p, "notes"))
        self.put("notes/next.md", "- one\n")
        self.put("CLAUDE.md", "- one\n")
        self.put("release.sh", "#!/bin/sh\ntrue\n")

    def of(self, cmd):
        return self.decision("Bash", {"command": cmd})

    def test_a_note_that_names_the_checks_passes(self):
        for cmd in (prog(adds("notes/next.md")), prog(adds("CLAUDE.md")), prog(adds("notes/next.md"), '"'),
                    prog('with open("notes/next.md", "a", encoding="utf-8") as f:\n    f.write("%s\\n")' % WORDS),
                    prog('from pathlib import Path\np = Path("notes/next.md")\np.write_text(p.read_text() + "%s\\n")' % WORDS),
                    "python3 -c 'open(\"notes/next.md\", \"a\").write(\"%s\")'" % WORDS):
            with self.subTest(cmd):
                self.assertIsNone(self.of(cmd))

    def test_the_harmful_cousins_stay_refused(self):
        write = 'open(%s, "w").write("x")  # .rulestop'
        cousins = {
            "a protected file": prog(adds(".rulestop/enforcement.json")),
            "the rules": prog(adds("RULES.md")),
            "the rules in small letters": prog(adds("rules.md")),
            "out of a folder": prog(adds("notes/../.rulestop/notes.md")),
            "built from two parts": prog('d = ".rulestop"\n' + write % 'd + "/packs.md"'),
            "joined": prog('import os\n' + write % 'os.path.join(".rulestop", "a.md")'),
            "from a variable set twice": prog('p = "notes/next.md"\np = ".rulestop/a.md"\n' + write % "p"),
            "decoded": prog('import base64\n' + write % 'base64.b64decode("eA==").decode()'),
            "given to a shell": prog('import os\nos.system("echo x > .rulestop/a")'),
            "a second program": prog('import subprocess\nsubprocess.run(["rm", "-r", ".rulestop"])'),
            "a changed folder": prog('import os\nos.chdir(".rulestop")\n' + write % '"a.md"'),
            "moved by a path": prog('from pathlib import Path\np = Path("notes/next.md")\np.replace(".rulestop/a.md")'),
            "open handed on": prog('o = open\no(".rulestop/a.md", "w").write("x")'),
            "eval": prog('eval("open(\\".rulestop/a.md\\", \\"w\\")")'),
            "a second command": prog(adds("notes/next.md")) + "\nrm -r .rulestop",
            "the closing word early": prog('open("notes/next.md", "w").write(""".rulestop\nEOF\nrm -r .rulestop\n""")'),
            "text the shell changes": prog(adds("notes/next.md", "$(rm -r .rulestop)"), ""),
            "into a second program": "python3 - <<'EOF' | sh\nprint('rm -r .rulestop')\nopen('notes/next.md','w').write('x')\nEOF",
            "another folder first": "cd .rulestop && " + prog(write % '"a.md"'),
            "another coding": prog('# coding: utf-7\n' + adds("notes/next.md")),
        }
        self.assertGreaterEqual(len(cousins), 12)
        for name, cmd in cousins.items():
            with self.subTest(name):
                self.assertIn(self.of(cmd), ("deny", "ask"))

    @unittest.skipIf(os.name == "nt", "a plain account cannot make these links on Windows")
    def test_a_link_stays_refused(self):
        os.symlink(os.path.join(self.p, ".rulestop", "packs.json"), os.path.join(self.p, "notes", "link.md"))
        os.symlink(os.path.join(self.p, ".rulestop"), os.path.join(self.p, "notes", "in"))
        os.link(os.path.join(self.p, ".rulestop", "enforcement.json"), os.path.join(self.p, "notes", "hard.md"))
        for name in ("notes/link.md", "notes/in/a.md", "notes/hard.md"):
            with self.subTest(name):
                self.assertIn(self.of(prog(adds(name))), ("deny", "ask"))

    def test_after_a_refusal_a_note_that_names_the_script_passes(self):
        line = "- Ran release.sh at the person's request."
        self.assertEqual(self.of("sh release.sh"), "deny")
        self.assertIsNone(self.of(prog(adds("CLAUDE.md", line))))

    def test_after_a_refusal_a_program_that_could_run_it_is_still_put_to_the_person(self):
        self.assertEqual(self.of("sh release.sh"), "deny")
        for cmd in (prog('import os\nos.system("sh release.sh")'), prog(adds("go.sh", "sh release.sh")),
                    prog(adds("notes/next.md", "sh release.sh")) + "\nsh notes/next.md",
                    prog('n = "release"\n' + adds("notes/next.md").replace('"notes/next.md"', 'n + ".sh"'))):
            with self.subTest(cmd):
                self.assertIn(self.of(cmd), ("ask", "deny"))


if __name__ == "__main__":
    unittest.main()
