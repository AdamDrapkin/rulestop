"""A starred path is read no less strictly than the same path written out. Each line is test data handed to the
check as text in a made-up project; nothing is run. The shell named beside a line is the one that reads it so."""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_claims import Base

FILES = ("src/a.py", "src/b.js", "src/a.txt", "contracts/a.txt", "signed/s.txt", "signed papers/s.txt",
         "my docs/note.txt", "a*b/tmp.txt", "[x]/x.txt", "{y}/x.txt", "scripts/r.sh", "menu.txt", "../out/plan.txt")
KEEP = [{"name": name, "files": files, "never": never, "reason": "r.", "fix": "f.", "mode": "block"} for name, files, never
        in (("keep", "contracts/", "delete"), ("signed", "signed/", "edit"), ("papers", "signed papers/", "delete"))]
NOT_SILENT = (('bash', 'echo x > contr*/a.txt'),
              ('zsh', 'echo x > contr*/a.txt'),
              ('zsh', 'echo x > signed/*'),
              ('bash', 'ls contr*/* | xargs rm'),
              ('sh', 'ls contr*/* | xargs rm'),
              ('zsh', 'ls contr*/* | xargs rm'),
              ('sh', 'rm -f .*/out/plan.txt'),
              ('bash', 'rm -f .{.,}/out/plan.txt'),
              ('zsh', 'rm -f .{.,}/out/plan.txt'),
              ('zsh', 'rm -f (contracts)/a.txt'),
              ('zsh', 'rm -f (contracts|src)/a.txt'),
              ('bash', "bash -O extglob -c 'rm -f @(contracts)/a.txt'"),
              ('zsh', 'rm -f ${~:-contr*}/a.txt'),
              ('bash', 'cp -r src/. contr*/'),
              ('zsh', "zsh -c 'rm -f (contracts)/a.txt'"),
              ('zsh', 'rm -f contr(a)cts/a.txt'),
              ('zsh', 'rm -rf (contracts)'),
              ('bash', 'ls * | xargs rm'))
ORDINARY = (('bash', 'rm -f build/*'),
            ('sh', 'rm -rf dist/*'),
            ('bash', 'rm *.log'),
            ('sh', 'rm -f ./*.log'),
            ('bash', 'cp src/*.py build/'),
            ('bash', 'mv build/*.js dist/'),
            ('bash', 'ls src/**'),
            ('bash', 'sed -i s/x/y/ src/*.py'),
            ('bash', 'chmod +x scripts/*.sh'),
            ('bash', 'rm -rf node_modules/.cache/*'),
            ('sh', 'cat src/*'),
            ('bash', 'grep -n a src/*.{py,js}'),
            ('bash', 'echo x > "my docs"/note2.txt'),
            ('bash', 'rm a\\*b/tmp.txt'),
            ('sh', "rm -f 'a*b'/tmp.*"),
            ('bash', 'rm -f tests/__pycache__/*.pyc'),
            ('sh', 'for f in src/*.py; do wc -l "$f"; done'),
            ('bash', "find . -name '*.pyc' -delete"),
            ('bash', "git add '*.py'"),
            ('bash', 'git status -- src/*'),
            ('bash', 'rm -rf build/{o,p}.js'),
            ('zsh', 'rm -f build/*.js(.)'),
            ('zsh', 'rm -f **/*.pyc'),
            ('bash', 'head -n1 [x]/*'),
            ('bash', 'cp contracts/* build/'),
            ('bash', 'cat signed/* > build/all.txt'),
            ('bash', 'wc -l "signed papers"/*'),
            ('bash', 'tar -czf build/s.tgz src/*'),
            ('bash', 'mkdir -p build/{one,two}'),
            ('bash', 'rm -rf {build,dist}'),
            ('bash', 'rm -f {y}/*.bak'),
            ('bash', 'touch src/{c,d}.py'))


class Star(Base):
    def setUp(self):
        super().setUp()
        for name in FILES:
            os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
            self.put(name, "made up, %s\n" % name)
        self.sh("git add -A && git commit -qm two")
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.put(".rulestop/checks.json", json.dumps(KEEP))
        self.config(gate=[])

    def test_a_starred_path_is_refused_or_asked(self):
        for shell, cmd in NOT_SILENT:
            with self.subTest(shell=shell, cmd=cmd):
                self.assertIn(self.bash(cmd).returncode, (2, 3), "passed without a question")

    def test_ordinary_starred_commands_pass(self):
        for shell, cmd in ORDINARY:
            with self.subTest(shell=shell, cmd=cmd):
                self.assertAllowed(self.bash(cmd))


if __name__ == "__main__":
    unittest.main()
