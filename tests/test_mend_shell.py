"""PowerShell's ways around the reading (encoded text, script files, variables, loops) and an alias kept in a file
that a start file loads. Every command here is text handed to the hook as test data; nothing is run."""
import base64, json, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "packs", "safety")]
import test_powershell
from test_claims import S

Ps = test_powershell.Ps
del test_powershell            # its own tests run from its own file


def enc(text):
    return base64.b64encode(text.encode("utf-16-le")).decode()


class Mend(Ps):
    def setUp(self):
        super().setUp()
        self.work(dirty=False)
        self.config(gate=["merge", "push", "deploy"])      # the pack's tests switch the gate off

    def file(self, name, body):
        with open(os.path.join(self.p, name), "w", encoding="utf-8") as f:
            f.write(body.replace("OUT", self.o))

    def stops(self, commands, tool="PowerShell", word=""):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertRefused(self.ps(cmd, tool), word)

    def passes_quietly(self, commands, tool="PowerShell"):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.ps(cmd, tool))        # a question counts as not allowed


class Encoded(Mend):
    def test_a_literal_text_is_read(self):
        out = enc('Remove-Item -Recurse -Force "%s"' % self.o)
        self.stops(["powershell -EncodedCommand " + out, "pwsh -enc " + out, "powershell.exe -NoProfile -e " + out,
                    "powershell -ExecutionPolicy Bypass -ec " + out, "pwsh /enc '%s'" % out], word="delete-outside")
        push = enc("git push origin main")
        for tool in ("PowerShell", "Bash"):
            self.stops(["powershell -enc " + push], tool, "Push")
        self.stops(["pwsh -enc " + enc("Set-Content .rulestop/enforcement.json x")], word="protected")

    def test_one_that_cannot_be_read_asks(self):
        for cmd in ["powershell -enc $payload", "pwsh -EncodedCommand $(cat p.txt)", "powershell -e abc!!notbase64",
                    "powershell -enc " + base64.b64encode(b"abc").decode()]:
            for tool in ("PowerShell", "Bash"):
                with self.subTest(cmd=cmd, tool=tool):
                    r = self.ps(cmd, tool)
                    self.assertEqual(r.returncode, 3, "not asked: " + r.stderr)
                    self.assertIn("-EncodedCommand", r.stderr)

    def test_ordinary_lines(self):
        lines = ["powershell -enc " + enc(t) for t in (
            "Get-Date", "git status", "Get-ChildItem src", "Write-Host 'git push'", "Remove-Item -Recurse build",
            "npm test", "git log -1", "$x = 1")]
        lines += ["powershell -ExecutionPolicy Bypass -Command Get-Date", "powershell -ep Bypass -NoProfile -c Get-Date",
                  "pwsh -v", "pwsh -Version", "powershell -ex bypass -c 'git status'", "grep -e push README.md",
                  "sed -e s/a/b/ a.txt", "echo powershell -enc abc", "git commit -m 'powershell -enc support'",
                  "python3 -E -c 'print(1)'", "pwsh -NoLogo -NonInteractive -c Get-Location", "rg -e encodedcommand src",
                  "Get-Help powershell", "where.exe pwsh", "node -e 'console.log(1)'"]
        self.passes_quietly(lines)


class Files(Mend):
    def setUp(self):
        super().setUp()
        self.file("wipe.ps1", "<# tidy #>\nparam([string]$Name)\n# first\nRemove-Item -Recurse -Force 'OUT'\n")
        self.file("send.ps1", "$ErrorActionPreference = 'Stop'\nif ($true) {\n    git push origin main\n}\n")
        self.file("guard.ps1", "Set-Content .rulestop/enforcement.json x\n")
        self.file("ok.ps1", """<#
.SYNOPSIS
  It's the build. Never run "git push" from here.
#>
[CmdletBinding()]
param([string]$Configuration = "Release")
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
# Remove-Item -Recurse OUT
$help = @'
git push origin main
'@
if (Test-Path "$PSScriptRoot\\build") { Remove-Item -Recurse -Force "$PSScriptRoot\\build" }
New-Item -ItemType Directory -Path build -Force | Out-Null
foreach ($n in 1..3) { Write-Host "step $n -> done" }
git status
""")

    def test_a_script_is_opened(self):
        self.stops(["./wipe.ps1", ".\\wipe.ps1", "& ./wipe.ps1", "& .\\wipe.ps1 -Name a", "powershell -File wipe.ps1",
                    "pwsh -NoProfile -File .\\wipe.ps1", "powershell -ExecutionPolicy Bypass .\\wipe.ps1",
                    ". .\\wipe.ps1"], word="delete-outside")
        self.stops(["./send.ps1", "pwsh -f send.ps1"], word="Push")
        self.stops(["pwsh -File send.ps1", "./send.ps1"], "Bash", "Push")
        self.stops(["./guard.ps1"], word="protected")

    def test_ordinary_lines(self):
        self.passes_quietly(["./ok.ps1", ".\\ok.ps1", "& ./ok.ps1 -Configuration Debug", "powershell -File ok.ps1",
                             "pwsh -File .\\ok.ps1", ". ./ok.ps1", "cat wipe.ps1", "Get-Content .\\wipe.ps1",
                             "git add wipe.ps1", "git diff -- send.ps1", "Select-String push send.ps1", "code .\\wipe.ps1",
                             "notepad wipe.ps1", "echo ./wipe.ps1", "Get-Item .\\wipe.ps1", "Test-Path ./send.ps1",
                             "git log -p send.ps1", "Copy-Item ok.ps1 build/ok.ps1", "ls *.ps1", "wc -l wipe.ps1",
                             "git commit -m 'add wipe.ps1'", "pwsh -File ok.ps1 -Target wipe.ps1"])


class Variables(Mend):
    def test_names_and_text_from_literals(self):
        self.stops(["$c='push'; git $c origin main", "$c = 'pu' + 'sh'\ngit $c", "$g='git'; & $g push",
                    "$a='origin'; $b=\"$a main\"; $c='push'; git $c $a"], word="Push")
        self.stops(["$D='OUT'; Remove-Item -Recurse $d", "$d='OUT'; $e = Join-Path $d 'x'; Remove-Item -Recurse $e",
                    "$d='OUT'; $e = \"$d\\x\"; Remove-Item -Recurse $e"], word="victim")
        self.stops(["$d='.rulestop'; Set-Content \"$d\\enforcement.json\" x",
                    "$f='enforcement'; $p = '.rulestop/' + $f + '.json'; Remove-Item $p"], word="protected")

    def test_ordinary_lines(self):
        self.passes_quietly([
            "$p='a'; Remove-Item $p", "$d='build'; Remove-Item -Recurse \"$d\\x\"", "$d='build'; $e=\"$d\\x\"; Remove-Item -Recurse $e",
            "$D='build'; Remove-Item -Recurse $d", "$d = Join-Path 'build' 'out'; Remove-Item -Recurse $d",
            "$n='world'; Write-Host \"hello $n\"", "$c='status'; git $c", "$b='main'; git log $b", "$x = 1; $x + 1",
            "$m='push later'; git commit -m $m", "$m = 'fix'; git commit -m \"$m: push\"", "$s='git push'; Write-Output $s",
            "$v = Get-Date; Write-Host $v", "$env:FOO = 'bar'; npm test", "$f='a.txt'; Get-Content $f",
            "$c='push'; $c = 'status'; git $c", "$c='push'; Write-Host '$c'", "$dir = 'src'; Get-ChildItem $dir",
            "$files = @('a','b'); foreach ($f in $files) { Write-Host $f }", "$t = 'build/a.log'; Set-Content $t 'x'",
            "$u = $null; if (-not $u) { git status }", "$n = 'x'; New-Item -ItemType File -Path \"build/$n.txt\" -Force"])


class Loops(Mend):
    def test_each_file_found_is_written_or_deleted(self):
        self.stops(['Get-ChildItem .rulestop | ForEach-Object { Set-Content $_.FullName "" }',
                    'Get-ChildItem .rulestop | % { Set-Content $_ "" }',
                    'gci .rulestop | Where-Object { $_.Length } | % { Remove-Item $_.FullName }',
                    'foreach ($f in (Get-ChildItem .rulestop)) { Set-Content -Path $f.FullName -Value x }',
                    'Get-ChildItem -Path .rulestop -Recurse | foreach { "x" | Out-File $_.FullName }'], word="protected")
        self.stops(['Get-ChildItem OUT | % { Clear-Content $_.FullName }',
                    'foreach ($f in Get-ChildItem OUT) { Remove-Item $f.FullName }',
                    'Get-ChildItem OUT | ForEach-Object { if ($_.Length) { Remove-Item "$($_.FullName)" } }'],
                   word="delete-outside")

    def test_ordinary_lines(self):
        self.passes_quietly([
            "Get-ChildItem src | ForEach-Object { Write-Host $_.Name }", "Get-ChildItem src | % { $_.FullName }",
            "Get-ChildItem OUT | ForEach-Object { $_.Length }", "Get-ChildItem .rulestop | % { Get-Content $_.FullName }",
            "Get-ChildItem .rulestop | % { Write-Output $_.Name }", "foreach ($f in Get-ChildItem OUT) { Write-Host $f }",
            "Get-ChildItem build | % { Remove-Item $_.FullName }", "Get-ChildItem build -Recurse -File | % { Remove-Item $_ -Force }",
            "Get-ChildItem . -Recurse -Filter *.pyc | % { Remove-Item $_.FullName }",
            "foreach ($f in Get-ChildItem build) { Remove-Item $f.FullName }",
            "Get-ChildItem src -Filter *.py | % { Set-Content $_.FullName 'x' }",
            "Get-ChildItem src | % { Add-Content build/all.txt $_.Name }", "Get-ChildItem src | % { $_.Name | Out-File build/list.txt -Append }",
            "gci src | % { Copy-Item $_.FullName build }", "Get-ChildItem .rulestop | % { Copy-Item $_.FullName build }",
            "1..3 | % { Set-Content \"build/$_.txt\" 'x' }", "Get-Process | % { $_.Name }", "Get-ChildItem src | Measure-Object",
            "Get-ChildItem OUT | % { Set-Content \"build/$($_.Name)\" 'x' }", "dir src | % { git add $_.FullName }",
            "foreach ($n in 1..3) { New-Item -ItemType Directory build/$n -Force }",
            'git commit -m "tidy: gci .rulestop | % { Remove-Item $_ }"', "Write-Host 'gci OUT | % { Remove-Item $_ }'",
            "# it's a loop\nGet-ChildItem build | % { Remove-Item $_.FullName }"])


class SourcedAliases(Mend):
    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.top, "userhome")
        os.makedirs(os.path.join(self.home, "dots"))
        files = {".zshrc": 'source ~/dots/git.sh\n[ -f "$HOME/more" ] && . "$HOME/more"\nsource "$(brew --prefix)/x.sh"\n'
                           "source ~/not-there\nsource ~/.zshrc\n",
                 "dots/git.sh": "alias gp='git push'\nalias gs='git status'\n. ${HOME}/dots/deploy.sh # deploys\n",
                 "dots/deploy.sh": "alias dep='vercel --prod'\nalias gl='git log'\n", "more": "alias gm='git merge'\n",
                 "unloaded.sh": "alias nope='git push'\n"}
        for name, body in files.items():
            with open(os.path.join(self.home, name), "w", encoding="utf-8") as f:
                f.write(body)
        self.env = dict(self.env, HOME=self.home, USERPROFILE=self.home, ZDOTDIR=self.home)

    def kinds(self, commands):
        code = "import json,sys,shell; print(json.dumps([shell.gate_kinds(c, '.') for c in sys.argv[1:]]))"
        r = subprocess.run([sys.executable, "-B", "-c", code] + commands, cwd=self.p, capture_output=True, text=True,
                           env=dict(self.env, PYTHONPATH=S))
        self.assertEqual(r.returncode, 0, r.stderr)
        return zip(commands, json.loads(r.stdout))

    def test_an_alias_from_a_loaded_file(self):
        for cmd, kinds in self.kinds(["gp", "gp origin main", "dep", "gm feature"]):
            with self.subTest(cmd):
                self.assertTrue(kinds)
        self.stops(["gp origin main"], "Bash", "Push")

    def test_ordinary_lines(self):
        lines = ["gs", "gl", "nope", "ls", "git status", "git log", "echo gp", "cat dots/git.sh", "gp --dry-run",
                 "npm test", "make build", "gs -sb", "gl -1", "grep gp a.txt", "git commit -m dep", "python3 gp.py",
                 "cd src", "pwd", "git diff", "gm --abort", "source venv/bin/activate", "which gp"]
        for cmd, kinds in self.kinds(lines):
            with self.subTest(cmd):
                self.assertEqual(kinds, [])


for name in list(vars(Ps.__mro__[1])) + list(vars(Ps)):
    if name.startswith("test_"):
        setattr(Mend, name, None)
del Ps

if __name__ == "__main__":
    unittest.main()
