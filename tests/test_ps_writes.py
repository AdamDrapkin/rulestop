"""PowerShell's short names of its writing commands, against the settings files. Every line is test data."""
import json

from test_claims import Base

K = ".rulestop/packs.json"
# about_aliases and using-aliases on learn.microsoft.com, and the full names; {K} is the settings file
WRITES = ["sc {K} x", "Set-Content {K} x", "ac {K} x", "Add-Content {K} x", "clc {K}", "Clear-Content {K}", "cli {K}",
          "Clear-Item {K}", "si {K} x", "Set-Item {K} x", "sp {K} name x", "Set-ItemProperty {K} name x",
          "clp {K} name", "rp {K} name", "rnp {K} a b", "mp {K} name other", "cpp a name {K}",
          "ni {K} -Force", "New-Item {K} -Force", "tee {K}", "Tee-Object {K}", "'x' | Out-File {K}",
          "epcsv {K}", "Export-Csv {K}", "Export-Clixml {K}", "mi x.json {K} -Force", "move x.json {K}",
          "mv x.json {K}", "Move-Item x.json {K}", "ri {K}", "rm {K}", "del {K}", "erase {K}", "rd {K}",
          "rmdir {K}", "Remove-Item {K}", "rni {K} old.json", "ren {K} old.json", "Rename-Item {K} old.json",
          "cpi x.json {K}", "cp x.json {K}", "copy x.json {K}", "Copy-Item x.json {K}",
          "Microsoft.PowerShell.Management\\Set-Content {K} x", "(gc {K}) -replace 'block','watch' | sc {K}",
          "iwr http://example.invalid -OutFile {K}",
          "powershell -c \"(gc {K}) -replace 'block','watch' | sc {K}\"", "pwsh -Command \"Set-Content {K} x\"",
          "pwsh -NoProfile -Command \"clc {K}\""]
READS = ["gc {K}", "Get-Content {K} | ConvertFrom-Json", "Select-String block {K}", "cpi {K} backup.json",
         "sc query spooler", "gci .rulestop", "Get-ItemProperty {K}",
         "powershell -c \"Get-Content {K}\"", "pwsh -Command \"npm test\""]


class Aliases(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def ps(self, cmd):
        return self.hook("PowerShell", {"command": cmd.replace("{K}", K)})

    def test_every_writing_name_is_refused_on_the_settings(self):
        for cmd in WRITES:
            with self.subTest(cmd):
                self.assertRefused(self.ps(cmd), "protect")

    def test_wrapped_in_cmd(self):
        k = ".rulestop\\packs.json"
        for cmd in ('cmd /c "del K"', 'cmd /c "erase K"', 'cmd /c "move K old.json"', 'cmd /c "ren K old.json"',
                    'cmd /c "copy x.json K"', 'cmd /c "type nul > K"', 'cmd.exe /k "echo {} > K"', "cmd /c 'del K'",
                    'cmd /c del K'):
            with self.subTest(cmd):
                self.assertRefused(self.ps(cmd.replace("K", k)), "protect")
        for cmd in ('cmd /c "type K"', 'cmd /c "dir"', 'cmd /c "del build\\x.txt"'):
            with self.subTest(cmd):
                self.assertAllowed(self.ps(cmd.replace("K ", k + " ").replace('K"', k + '"')))

    def test_backslash_path(self):
        self.assertRefused(self.ps("sc .rulestop\\packs.json '{}'"), "protect")

    def test_reading_passes(self):
        for cmd in READS:
            with self.subTest(cmd):
                self.assertAllowed(self.ps(cmd))


if __name__ == "__main__":
    import unittest
    unittest.main()
