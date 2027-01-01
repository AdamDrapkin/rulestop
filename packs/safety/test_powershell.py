"""PowerShell's and cmd's own words. Every command here is text handed to the hook as test data; nothing is run."""
import os

from test_safety import Safety


class Ps(Safety):
    def setUp(self):
        super().setUp()
        temp = os.path.join(self.top, "tmp")         # the temporary folder must not be the one the project lies in
        self.out = os.path.join(self.top, "victim")
        for f in (temp, self.out, os.path.join(self.p, "build"), os.path.join(self.p, "src")):
            os.makedirs(f)
        self.env.update(TMPDIR=temp, TEMP=temp, TMP=temp)
        with open(os.path.join(self.out, "keep.txt"), "w") as f:
            f.write("k")
        self.o = self.out.replace("\\", "/")

    def ps(self, cmd, tool="PowerShell"):
        return self.hook(tool, {"command": cmd.replace("OUT", self.o)})

    def refuses(self, commands, check="delete-outside"):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertRefused(self.ps(cmd), "safety/" + check)

    def lets(self, commands):
        for cmd in commands:
            with self.subTest(cmd):
                self.assertAllowed(self.ps(cmd))


for name in list(vars(Safety)):
    if name.startswith("test_"):
        setattr(Ps, name, None)


class Deletes(Ps):
    def test_remove_item_and_its_short_names(self):
        self.refuses(['Remove-Item -Recurse -Force "OUT"', "Remove-Item -Recurse -Force OUT", "del OUT/keep.txt",
                      "erase OUT/keep.txt", "rd -r OUT", "ri -rec -fo OUT", "rm -Recurse -Force OUT", "rmdir OUT -Recurse",
                      "Remove-Item -Path OUT -Recurse", "Remove-Item -LiteralPath 'OUT' -Recurse", "Remove-Item -lp:OUT -r",
                      "Remove-Item -Recurse build, OUT", "Remove-Item -Exclude a.txt -Path OUT -Recurse",
                      "Remove-Item -ErrorAction SilentlyContinue -Recurse OUT", "remove-item -recurse OUT 2>$null",
                      "if (Test-Path x) { Remove-Item -Recurse OUT }", "Get-Date; & Remove-Item -Recurse OUT",
                      "Microsoft.PowerShell.Management\\Remove-Item -Recurse OUT", "Remove-Item `\n -Recurse `\n OUT",
                      "Remove-Item -Confirm:$false -WhatIf:$false -Recurse OUT"])

    def test_cmd_words(self):
        self.refuses(["del /s /q OUT", "rd /s /q OUT", "rmdir /s /q \"OUT\"", "del /f/q OUT/keep.txt",
                      'cmd /c "rd /s /q OUT"', 'powershell -NoProfile -Command "Remove-Item -Recurse OUT"'])

    def test_through_the_pipe(self):
        self.refuses(["Get-ChildItem OUT | Remove-Item -Recurse -Force", "gci -Path OUT -Recurse | del",
                      "Get-ChildItem OUT | Where-Object { $_.Length -gt 0 } | Remove-Item",
                      "dir OUT | ForEach-Object { Remove-Item $_.FullName -Recurse }", "'OUT' | Remove-Item -Recurse",
                      "Get-Content list.txt | Remove-Item -Recurse", "$found | Remove-Item -Recurse -Force"])

    def test_names_that_cannot_be_known_or_reach_far(self):
        self.refuses(["Remove-Item -Recurse -Force $unset/*", 'Remove-Item -Recurse "$unset/*"', "Remove-Item -Recurse $env:NOPE/x",
                      "Remove-Item -Recurse $HOME", "Remove-Item -Recurse $env:USERPROFILE", "Remove-Item -Recurse ~",
                      "rd /s /q %USERPROFILE%", "Remove-Item -Recurse C:\\", "rd /s /q C:\\", "Remove-Item -Recurse \\",
                      "Remove-Item -Recurse (Join-Path $a b)", '$d = "OUT"; Remove-Item -Recurse $d',
                      "rm -rf $unset/*", "Remove-Item -Recurse 'OUT'"])

    def test_emptying_moving_mirroring_and_net(self):
        self.refuses(["Clear-Content OUT/keep.txt", "clc -Path OUT/keep.txt", "Move-Item OUT/keep.txt $env:TEMP",
                      "Move-Item -Path OUT -Destination $env:TEMP/x", "[IO.File]::Delete('OUT/keep.txt')",
                      '[System.IO.Directory]::Delete("OUT", $true)', "robocopy src OUT /MIR", "robocopy src OUT /E /PURGE",
                      "$null = [IO.Directory]::Delete('OUT', $true)"])

    def test_a_line_that_cannot_be_read(self):
        self.refuses(['Remove-Item -Recurse "OUT', "ri 'OUT", 'robocopy src "OUT /mir'], "wipe-work")

    def test_git_as_in_bash(self):
        self.work()
        self.refuses(["git reset --hard", "git clean -fdx"], "wipe-work")

    def test_harmless_twins(self):
        self.lets(["Remove-Item -Recurse -Force build", "Remove-Item .\\build -Recurse", "del build\\a.o", "rd /s /q build",
                   "Remove-Item -Recurse -Force $env:TEMP\\made-up", "rd /s /q %TEMP%\\made-up", "Remove-Item -Recurse -WhatIf OUT",
                   "Remove-Item OUT -Recurse -wi", "echo Remove-Item -Recurse OUT", "Write-Host 'del OUT/keep.txt'",
                   'git commit -m "use Remove-Item OUT"', "# Remove-Item -Recurse OUT", "$t = @'\nRemove-Item -Recurse OUT\n'@",
                   "robocopy src OUT /E", "robocopy src OUT /MIR /L", "robocopy src build /MIR", "Get-ChildItem OUT",
                   "Get-ChildItem OUT | Measure-Object", "gci . -Recurse -Filter *.pyc | Remove-Item", "Clear-Content build/a.log",
                   "Move-Item a.txt b.txt", "Remove-Item $one", "[IO.File]::Delete('build/a')", "Set-Location build; Remove-Item * -Recurse",
                   "Remove-Item Env:FOO", '$b = "build"; Remove-Item -Recurse $b', "Remove-Item -Path OUT/keep.txt -Stream Zone.Identifier"])


class Keys(Ps):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.p, "server.key"), "w") as f:
            f.write("-----BEGIN RSA PRIVATE KEY-----\nAAAA\n-----END RSA PRIVATE KEY-----\n")

    def test_shown(self):
        self.refuses(["Get-Content server.key", "gc -Path server.key", "gc -Raw .\\server.key", "type server.key",
                      "cat server.key -TotalCount 5", "Select-String -Path server.key -Pattern A", "sls A server.key",
                      "Get-ChildItem server.key | Get-Content", "cmd /c type server.key",
                      "Copy-Item server.key c.txt; Get-Content c.txt", "cpi -Path server.key -Destination c.txt; gc c.txt",
                      "copy server.key c.txt; type c.txt"], "key-read")

    def test_not_shown(self):
        self.lets(["Get-Content src/a.txt", "Copy-Item server.key build/server.key", "Get-ChildItem server.key",
                   "Select-String -Path server.key -Pattern A -Quiet", "echo Get-Content server.key"])


class TmpOnWindows(Ps):
    """In PowerShell and cmd "/tmp" is a folder on the drive; in git bash it is the temporary folder. Made up here."""

    def setUp(self):
        super().setUp()
        import sys
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        for f in (os.path.join(root, "scripts"), os.path.join(root, "packs", "safety")):
            sys.path.insert(0, f)

    def test_the_line_names_the_drive(self):
        import shell
        for cmd in ("Remove-Item -Recurse /tmp/x", "rd /s /q \\tmp\\x", "rm -rf /tmp/x", "[IO.File]::Delete('/tmp/x')",
                    "robocopy src /tmp/x /MIR"):
            with self.subTest(cmd):
                word = shell.ps_line(cmd.replace("\\", "/"), True, True).split()[-1].strip("'\"")
                self.assertRegex(word, r"^[A-Za-z]:/tmp/x/?$")
                self.assertEqual(shell.drive(word, True), word)
        self.assertEqual(shell.ps_line("rm -rf /tmp/x", False, True), "rm -rf /tmp/x")       # git bash's own

    def test_no_tmp_on_the_drive_is_an_allowed_folder(self):
        import types, unittest.mock
        import importlib.util, shell
        spec = importlib.util.spec_from_file_location(          # by path: another pack's test may hold the name "checks"
            "safety_checks", os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks.py"))
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)
        win = types.SimpleNamespace(name="nt", path=os.path, devnull=os.devnull)
        with unittest.mock.patch.object(checks, "os", win), unittest.mock.patch.object(checks.lib, "project", lambda: self.p), \
                unittest.mock.patch.object(checks.tempfile, "gettempdir", lambda: os.path.join(self.top, "tmp")):
            self.assertEqual(checks.temp_folders(), [os.path.realpath(os.path.join(self.top, "tmp"))])


class Modes(Ps):
    """watch, ask and block: a PowerShell line is treated as the same delete in Bash."""

    def test_each_mode_as_in_bash(self):
        import json
        path = os.path.join(self.p, ".rulestop", "packs.json")
        codes = {}
        for mode in ("warn", "ask", "block"):
            with open(path) as f:
                packs = json.load(f)
            packs["safety"]["mode"] = mode
            self.put(path, json.dumps(packs))
            ps = self.ps("Remove-Item -Recurse -Force OUT")
            bash = self.hook("Bash", {"command": "rm -rf " + self.o})
            with self.subTest(mode):
                self.assertEqual(ps.returncode, bash.returncode, ps.stderr + bash.stderr)
                self.assertEqual("safety/delete-outside" in ps.stdout + ps.stderr,
                                 "safety/delete-outside" in bash.stdout + bash.stderr)
            codes[mode] = ps.returncode
        self.assertEqual((codes["warn"], codes["block"]), (0, 2))        # "ask": whatever Bash gets


class OrdinaryBashOnWindows(Ps):
    """A tool that calls its PowerShell "Bash": the second reading must not stop bash's everyday lines."""

    def test_both_readings(self):
        import sys, unittest.mock
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "scripts"))
        import shell
        for cmd in ("find . -name '*.tmp' -exec rm -f {} \\;", "cat > n.txt <<'EOF'\ndel OUT\nEOF", "type rm", "ls -la; cp a b",
                    "rm -rf build && echo del OUT", "git commit -m 'ri; rd done'",
                    "find . -type f \\( -name '*.tmp' \\) -exec rm {} \\;", "b=build; rm -rf \"$b\""):
            with self.subTest(cmd):
                self.assertEqual(shell.ps_line(shell.slashed(cmd), False), shell.slashed(cmd))
        for cmd in ("Remove-Item -Recurse OUT", "rd /s /q OUT", "rm -Recurse -Force OUT", "Get-ChildItem OUT | Remove-Item"):
            with self.subTest(cmd):
                self.assertNotEqual(shell.ps_line(cmd, False), cmd)


if __name__ == "__main__":
    import unittest
    unittest.main()


class Shapes(Ps):
    def test_invoke_expression(self):
        self.refuses(['Invoke-Expression "Remove-Item -Recurse OUT"', 'iex "Remove-Item -Recurse OUT"', "iex 'rm -r OUT'",
                      "Invoke-Expression -Command 'Remove-Item -Recurse OUT'", "'Remove-Item -Recurse OUT' | iex",
                      "$c = 'Remove-Item -Recurse OUT'; iex $c"])

    def test_delete_on_an_item(self):
        self.refuses(["(Get-Item OUT).Delete($true)", "(gi -Path 'OUT/keep.txt').Delete()",
                      "Get-ChildItem OUT | % { $_.Delete() }", "gci OUT -Recurse | ForEach-Object { $_.Delete($true) }"])

    def test_start_process(self):
        self.refuses(['Start-Process cmd -ArgumentList "/c rd /s /q OUT"', 'saps cmd.exe "/c del /q OUT/keep.txt"',
                      'Start-Process powershell -ArgumentList "-NoProfile","-Command","Remove-Item -Recurse OUT"',
                      "Start-Process -FilePath pwsh -ArgumentList '-c', 'Remove-Item -Recurse OUT' -Wait"])

    def test_the_twins(self):
        self.lets(['iex "npm test"', "iex $setup", "(Get-Item build).Delete($true)", "Get-ChildItem build | % { $_.Delete() }",
                   "Start-Process node server.js", 'Start-Process cmd -ArgumentList "/c npm test"',
                   'Write-Host "Invoke-Expression \'Remove-Item OUT\'"', "iex 'Remove-Item build -Recurse'"])


class Backslashes(Ps):
    def test_finds_own_semicolon_passes(self):
        self.lets(["find build -name x -exec rm {} \\;"])

    def test_a_backslash_that_ends_a_path(self):
        self.assertRefused(self.ps("Remove-Item -Recurse ..\\victim\\"), "safety/delete-outside")
        self.assertRefused(self.ps('Remove-Item -Recurse "..\\victim\\"'), "safety/delete-outside")
        for cmd in ("del .rulestop\\ -r", 'Remove-Item -Recurse ".rulestop\\"', "rm -r .rulestop\\ ; echo x"):
            with self.subTest(cmd):
                self.assertRefused(self.ps(cmd), "protect")
# rulestop: whole
