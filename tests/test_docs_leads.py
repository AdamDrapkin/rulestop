"""docs/leads.md against what the relay does. A stand-in program takes the place of the tool: no real tool is opened."""
import os, re, subprocess, unittest

from test_claims import ROOT, S
import test_relay

with open(os.path.join(ROOT, "docs", "leads.md"), encoding="utf-8") as f:
    PAGE = f.read()
FLAT = " ".join(PAGE.split())


class Leads(test_relay.Relays):
    def test_the_commands_of_the_page_run_in_their_order(self):
        blocks = [b.strip() for b in re.findall(r"```sh\n(.*?)```", PAGE, re.S)]
        setup, new, start, stop, status, other = blocks
        for line in (setup, new):
            r = subprocess.run(["sh", "-c", line], cwd=self.p, env=dict(self.env, R=ROOT), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.p, "handovers", "shop-signs.md")))
        self.assertIn("relay.py\" start shop-signs", start)
        self.assertIn("relay.py\" stop", stop)
        self.assertIn("relay.py\" status", status)
        self.assertIn("--tool 'codex exec {prompt}'", other)

    def test_setup_alone_installs_no_hooks_and_step_1_says_what_does(self):
        r = self.run_py("setup.py", "--pack", "handover", "--mode", "stop")
        self.assertIn("not as a Claude Code plugin", r.stdout)
        step = PAGE.split("\n1. ")[1].split("\n2. ")[0]
        self.assertIn("](install.md)", step)

    def test_a_lead_that_cannot_save_its_handover_stops_and_the_page_says_to_allow_it(self):
        self.lead("shop-signs", "nothing")          # as a tool that refuses the write: the handover stays as it was
        r = self.start("shop-signs")
        self.assertIn("two failures in a row", r.stdout)
        part = " ".join(PAGE.split("### Permission questions")[1].split("###")[0].split())
        self.assertIn("write its handover", part)
        self.assertIn("handover.py", part)

    def test_each_command_can_be_typed_as_written(self):
        self.assertNotIn("`relay.py status`", PAGE)
        self.assertNotIn("`relay.py stop`", FLAT.split("To stop all of it")[0])
        self.assertIn('python3 "$R/scripts/relay.py" status', PAGE)

    def test_new_words_are_explained_where_they_first_stand(self):
        for words in ("A handover is", "A builder is", "A pack is", "A head lead is", "An agent file is"):
            self.assertIn(words, FLAT)


if __name__ == "__main__":
    unittest.main()
