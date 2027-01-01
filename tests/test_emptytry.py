"""Three faults a person met who came from an empty machine: the first rule's number, the long answer when a pack is
switched on, and a log report that did not begin with what was stopped."""
import json, re, unittest

from test_claims import Base


class FirstRule(Base):
    def test_the_first_rule_gets_a_number_no_example_row_holds(self):
        examples = set(re.findall(r"(?m)^\s*Example: \| (D-\d+) \|", self.get("RULES.md")))
        self.assertTrue(examples, "the file shows no example row")
        self.assertEqual(self.run_py("setup.py", "--add-rule", "Be kind to customers.").returncode, 0)
        mine = re.findall(r"(?m)^\| (D-\d+) \| Be kind", self.get("RULES.md"))
        self.assertEqual(mine, ["D-001"])
        self.assertNotIn(mine[0], examples)


class PackSwitchedOn(Base):
    def on(self, *args):
        r = self.run_py("setup.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout, [l for l in r.stdout.split("\n") if l.strip()][-1]

    def test_it_ends_with_the_one_line_and_leaves_out_the_long_list(self):
        out, last = self.on("--pack", "safety")
        self.assertNotIn("- force-push:", out)
        for word in ("ON: safety, stops.", "force pushes", "--pack-off safety", "--packs"):
            self.assertIn(word, last)
        self.assertIn("Off: disk-care, door, ", out)          # what is off is still named

    def test_a_pack_that_only_warns_is_not_said_to_stop(self):
        _, last = self.on("--pack", "money")
        self.assertIn("ON: money, warns only and holds nothing.", last)

    def test_a_pack_turned_off_in_the_settings_is_not_said_to_be_on(self):
        self.config(groups={"safety": "off"})
        _, last = self.on("--pack", "safety")
        self.assertIn("NOT on: safety", last)

    def test_a_folder_that_could_not_be_switched_on_is_still_said(self):
        self.sh("mkdir kept")
        out, last = self.on("--archive-first", "kept", "nothere")
        self.assertIn("Not switched on: there is no folder nothere", out)
        self.assertIn("ON: safety", last)

    def test_the_long_list_comes_when_asked_for(self):
        self.assertIn("- force-push:", self.run_py("setup.py", "--packs").stdout)


class StoppedFirst(Base):
    def test_the_report_begins_with_what_was_stopped(self):
        self.bash("git push origin main")
        out = self.run_py("report.py").stdout
        self.assertTrue(out.startswith("Stopped actions, each listed once"), out)
        self.assertLess(out.index("git push origin main"), out.index("Per day"))


if __name__ == "__main__":
    unittest.main()
