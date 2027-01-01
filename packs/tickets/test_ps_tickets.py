"""A PowerShell line that writes into a ticket. Every command is text handed to the hook as test data."""
import re

from test_tickets import Tickets

T = "tickets/01-sign.md"
SET_DONE = [
    "(Get-Content T) -replace 'Status: claimed','Status: resolved' | Set-Content T",
    "(gc T).Replace('Status: claimed','Status: resolved') | sc T",
    "Get-Content T | % { $_ -replace 'claimed','resolved' } | Out-File T",
    "Add-Content T 'Status: resolved'", "ac -Path T -Value 'Status: done'",
    "Set-Content -Path T -Value 'Status: resolved'", "'Status: resolved' | Out-File -FilePath T -Append",
    "'Status: resolved' | Tee-Object -FilePath T", "'Status: resolved' >> T", "'Status: resolved' > T",
    "[IO.File]::WriteAllText('T', 'Status: resolved')", "[System.IO.File]::AppendAllText(\"T\", \"Status: closed\")",
    "Set-Location tickets; (gc 01-sign.md) -replace 'claimed','resolved' | sc 01-sign.md",
    "$f = 'T'; (gc $f) -replace 'claimed','resolved' | sc $f",
    "(gc tickets\\01-sign.md) -replace 'claimed','resolved' | sc tickets\\01-sign.md",
    "Set-Content T @'\n# A sign\nStatus: resolved\n'@",
    "powershell -c \"(gc T) -replace 'claimed','resolved' | sc T\"", "pwsh -Command \"Set-Content T 'Status: resolved'\"",
    "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command 'Add-Content T ''Status: resolved'''",
]
FINE = [
    "(Get-Content T) -replace 'Status: claimed','Status: open' | Set-Content T",
    "(gc T).Replace('Status: claimed','Status: claimed') | sc T", "Add-Content T 'Status: claimed'",
    "Get-Content T", "Select-String resolved T", "Add-Content T 'The flicker is resolved now.'",
    "(Get-Content src/a.txt) -replace 'claimed','resolved' | Set-Content src/a.txt",
    "Set-Content src/a.txt 'Status: resolved'", "Get-Content T | Set-Content build/copy.txt; 'resolved' > build/n.txt",
    "iex 'npm test'", "powershell -c \"Get-Content T\"", "pwsh -Command \"npm test\"", "Start-Process node server.js",
    "[IO.File]::WriteAllText('build/n.txt', 'Status: resolved')", "Write-Host \"Set-Content T 'Status: resolved'\"",
]


class PsTickets(Tickets):
    def ps(self, cmd):
        return self.hook("PowerShell", {"command": self.line(cmd)})

    @staticmethod
    def line(cmd):
        return re.sub(r"(?<![\w$.-])T(?![\w-])", T, cmd)

    def setUp(self):
        super().setUp()
        self.ticket()

    def test_a_ticket_set_finished_without_proof_is_refused(self):
        for cmd in SET_DONE:
            with self.subTest(cmd):
                self.assertRefused(self.ps(cmd), "tickets/proof")

    def test_the_twins_pass(self):
        for cmd in FINE:
            with self.subTest(cmd):
                self.assertAllowed(self.ps(cmd))

    def test_with_proof_it_passes(self):
        self.ticket(proof="Looked at the sign on the door.")
        self.assertAllowed(self.ps(SET_DONE[0]))


if __name__ == "__main__":
    import unittest
    unittest.main()
# rulestop: whole
