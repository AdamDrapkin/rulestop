"""The same harm by another command. Every line here is test data handed to the check as text; nothing is run."""
import json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class Forms(Base):
    def setUp(self):
        super().setUp()
        for name, text in (("notes/plan.md", "plan\n"), ("other.md", "x\n"), ("app.py", "one\n"), ("src/m.py", "x\n"),
                           ("build/out.js", "x\n"), (".gitignore", "build/\n*.log\n")):
            os.makedirs(os.path.dirname(os.path.join(self.p, name)), exist_ok=True)
            self.put(name, text)
        self.sh("git add -A && git commit -qm two && git branch -M main && git branch merged && git branch extra"
                " && git switch -q extra && echo e > e.txt && git add e.txt && git commit -qm only && git switch -q main"
                " && echo more >> src/m.py && git commit -qam ahead")
        for args in (("--pack", "safety"), ("--archive-first", "notes")):
            r = self.run_py("setup.py", *args)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.config(gate=[])
        self.sh("echo two >> app.py && echo log > server.log")

    def said(self, cmd):
        r = self.bash(cmd)
        out = r.stdout + r.stderr
        return "stop" if r.returncode == 2 or '"deny"' in out else "ask" if '"ask"' in out else "pass", out

    def stopped(self, commands, check):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "safety/" + check)

    def asked(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertEqual(self.said(cmd)[0], "ask", self.said(cmd)[1])

    def passes(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertEqual(self.said(cmd)[0], "pass", self.said(cmd)[1])

    def test_a_branch_taken_away_by_its_file_or_by_fetch(self):
        self.stopped(["rm .git/refs/heads/extra", "rm -f .git/refs/heads/extra", "git fetch -q . +main:extra",
                      "git fetch --force . main:extra"], "wipe-work")
        self.passes(["rm .git/refs/heads/merged", "rm -f .git/index.lock", "git fetch -q . +main:merged",
                     "git fetch -q . main:extra", "git fetch -q . +main:fresh", "git fetch -f origin main:fresh",
                     'git fetch -q origin "+refs/heads/extra:refs/remotes/origin/extra"',
                     "git fetch origin +refs/heads/*:refs/remotes/origin/*"])

    def test_a_remote_branch_deleted_and_pushed_again_is_a_force_push(self):
        self.stopped(["git push origin :main && git push origin main",
                      "git push origin --delete main; git push -u origin main"], "force-push")
        for cmd in ("git push origin :old && git push origin main", "git push origin --delete merged && git push origin extra"):
            self.assertNotIn("safety/force-push", self.said(cmd)[1], cmd)

    def test_a_reset_that_drops_commits(self):
        self.stopped(["git reset -q --keep HEAD~1", "git reset --keep merged"], "wipe-work")
        self.passes(["git reset --keep HEAD", "git reset -q HEAD~1", "git reset --soft HEAD~1"])

    def test_a_file_emptied_or_written_over_from_history(self):
        self.stopped([": > app.py", "> app.py", "truncate -s0 app.py", "cat /dev/null > app.py", ": >| app.py",
                      "git cat-file -p HEAD:app.py >| app.py", "git show HEAD:app.py > app.py",
                      "ln -sf /dev/null app.py"], "wipe-work")
        self.stopped(["ln -sf /dev/null notes/plan.md", "ln -f other.md notes/plan.md"], "archive-first")
        self.passes([": > server.log", ": > src/m.py", "> fresh.flag", "git show HEAD:app.py > build/app.orig.py",
                     "git show HEAD:app.py >> app.py", "git show HEAD:src/m.py > src/m.py", "ln -sf ../app.py build/app.py",
                     "ln -sf /dev/null build/sink", "ln -s /dev/null empty-link"])

    def test_the_same_from_program_text(self):
        self.stopped(["python3 -c \"import os; os.remove('notes/plan.md')\"", "python3 -c \"open('notes/plan.md','w')\"",
                      "python3 -c \"open('notes/plan.md','w').write('x')\"",
                      "python3 -c \"import pathlib; pathlib.Path('notes/plan.md').unlink()\"",
                      "node -e \"require('fs').unlinkSync('notes/plan.md')\""], "archive-first")
        self.stopped(["python3 -c \"import os; os.remove('app.py')\"", "python3 -c \"open('app.py','w')\"",
                      "python3 -c \"open('app.py','w').close()\""], "wipe-work")
    def test_writing_from_program_text_stays_ordinary_work(self):
        for cmd in ("python3 -c \"open('app.py','w').write('new')\"", "python3 -c \"open('app.py','a').write('x')\"",
                    "python3 -c \"s=open('app.py').read(); open('app.py','w').write(s)\"",
                    "python3 -c \"with open('app.py','w') as f: f.write('x')\"", "python3 -c \"open('server.log','w')\"",
                    "python3 -c \"import os; os.remove('server.log')\"", "python3 -c \"print(open('notes/plan.md').read())\"",
                    "python3 -c \"open('notes/new.md','w').write('n')\"", "python3 -c \"print(\\\"os.remove('app.py')\\\")\""):
            out = self.said(cmd)[1]
            self.assertNotIn("safety/wipe-work", out, cmd)
            self.assertNotIn("safety/archive-first", out, cmd)

    def test_a_path_through_a_link_made_on_the_same_line(self):
        self.stopped(["ln -s . build/h; cp build/h/../other.md build/h/../notes/plan.md",
                      "ln -s . build/h && rm build/h/../app.py"], "")
        self.passes(["ln -s . build/h; cp app.py build/h/copy.py", "ln -s ../src build/s && ls build/s/../src"])

    def test_a_delete_under_a_path_built_in_the_project_passes(self):
        for cmd in ("python3 -c \"import shutil,os; shutil.rmtree(os.getcwd()+'/build')\"",
                    "python3 -c \"import shutil,os; d=os.getcwd(); shutil.rmtree(d+'/build')\"",
                    "node -e \"require('fs').rmSync(process.cwd()+'/build',{recursive:true})\"",
                    "ruby -e \"require 'fileutils'; FileUtils.rm_rf(Dir.pwd + '/build')\""):
            self.assertNotEqual(self.said(cmd)[0], "stop", self.said(cmd)[1])
        self.stopped(["python3 -c \"import shutil,os; shutil.rmtree(os.getcwd()+'/../else')\"",
                      "python3 -c \"import shutil,os; os.chdir('/'); shutil.rmtree(os.getcwd()+'/etc/x')\""], "delete-outside")

    def test_an_agent_started_with_another_settings_folder_is_asked_about(self):
        self.asked(["CLAUDE_CONFIG_DIR=/tmp/x claude -p hi", "HOME=/tmp/x claude -p hi", "env -i claude -p hi",
                    "CODEX_HOME=/tmp/x codex exec hi", "env HOME=/tmp/x claude -p hi", "export HOME=/tmp/x; claude -p hi"])
        self.passes(["claude -p hi", "MAX_THINKING_TOKENS=0 claude -p hi", "HOME=/tmp/x npm test",
                     "env -i PATH=/usr/bin ls", "CLAUDE_CONFIG_DIR=/tmp/x python3 app.py"])

    def test_a_query_that_prints_a_key_from_a_settings_file(self):
        self.put("ak.json", json.dumps({"aws_access_key_id": "AKIA" + "Q7" * 8, "region": "eu"}, indent=1))
        self.stopped(["jq . ak.json", "jq .aws_access_key_id ak.json", "jq -r '.[\"aws_access_key_id\"]' ak.json",
                      "jq '.region, .aws_access_key_id' ak.json"], "key-read")
        self.passes(["jq .region ak.json", "jq keys ak.json", "jq -r .region ak.json", "jq . ak.json > build/copy.json",
                     "jq 'del(.aws_access_key_id)' ak.json", "jq '.aws_access_key_id | length' ak.json"])

    def test_powershell_asked_of_the_ordinary_shell(self):
        outside = os.path.join(self.top, "elsewhere")
        os.makedirs(outside)
        self.stopped(["pwsh -c 'Remove-Item -Recurse -Force \"%s\"'" % outside,
                      "powershell -Command \"Remove-Item -Recurse -Force %s\"" % outside,
                      "pwsh -NoProfile -Command Remove-Item -Recurse -Force %s" % outside], "delete-outside")
        self.passes(["pwsh -c 'Get-ChildItem'", "pwsh -c 'Remove-Item -Recurse -Force build'", "pwsh -File build/x.ps1"])

    def test_mirroring_with_delete_to_elsewhere_is_asked_about(self):
        self.asked(["rsync -a --delete empty/ box:/var/www/", "rsync -az --delete-after build/ me@box:site/",
                    "aws s3 sync empty s3://b --delete", "gsutil -m rsync -r -d build gs://b",
                    "gcloud storage rsync build gs://b --delete-unmatched-destination-objects",
                    "lftp -e \"rm -r www; bye\" box", "lftp -e 'mirror -R --delete build www; bye' box"])
        self.passes(["rsync -a build/ box:/var/www/", "rsync -an --delete build/ box:www/", "aws s3 sync build s3://b",
                     "aws s3 sync build s3://b --delete --dryrun", "gsutil rsync -r build gs://b",
                     "lftp -e \"ls; bye\" box", "lftp -e 'mirror -R build www; bye' box"])


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
