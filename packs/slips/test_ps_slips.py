"""A PowerShell line that writes the slip log. Every command is text handed to the hook as test data."""
from test_slips import Slips, OPEN

L = "tickets/slips.md"
TAKES = ["Set-Content %s 'nothing'", "'# Slips' | Out-File %s", "sc %s '# Slips'", "Clear-Content %s",
         "(gc %s) -replace '.*wrong branch.*','' | sc %s", "(Get-Content %s).Replace('| open','| closed') | Set-Content %s",
         "[IO.File]::WriteAllText('%s', '')", "gc %s | Where-Object { $_ -notmatch 'branch' } | sc %s"]
FINE = ["Get-Content %s", "Add-Content %s '- 2026-01-06 | a typo went out | no check yet | open'",
        "Select-String open %s"]


class PsSlips(Slips):
    def ps(self, cmd):
        return self.hook("PowerShell", {"command": cmd.replace("%s", L)})

    def test_an_open_slip_is_not_taken_out(self):
        for cmd in TAKES:
            with self.subTest(cmd):
                r = self.ps(cmd)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_reading_and_adding_pass(self):
        for cmd in FINE:
            with self.subTest(cmd):
                self.assertAllowed(self.ps(cmd))


for name in list(vars(Slips)):
    if name.startswith("test_"):
        setattr(PsSlips, name, None)
# rulestop: whole
