"""What CHECK-SETUPMEND2 and the live try found. Made-up projects and calls; nothing is sent."""
import json, os, sys, unittest

from test_claims import ROOT, Base
from test_switch_order import Judged, SETUP

DOCTOR = os.path.join(ROOT, "scripts", "doctor.py")


class Layout(Judged):
    def test_a_yes_that_changes_only_the_layout_is_no_alarm(self):
        for rel, data, words in ((".rulestop/packs.json", self.packs, "--pack safety"),
                                 (".rulestop/enforcement.json", dict(self.settings, ask=True), "--ask")):
            for layout in (json.dumps(data), json.dumps(data, indent=4)):
                self.assertEqual(self.judge(self.order(words), rel, layout, data)[0], "", (rel, layout[:40]))


class Beside(Judged):
    def only_ours(self, other):
        cmd = self.order("--add-check '{}'") + "; " + other
        return self.behind.check_order({"cwd": self.p}, {"command": cmd}, "Bash")

    def test_a_program_that_is_only_handed_our_script_is_not_a_reading_one(self):
        for other in ('./anyprogram "%s"' % DOCTOR, 'mv "%s" .rulestop/checks.json' % DOCTOR,
                      'cp "%s" .rulestop/checks.json' % SETUP, 'sh ./x.sh "%s"' % DOCTOR):
            self.assertFalse(self.only_ours(other), other)

    def test_our_scripts_run_as_scripts_still_stand_beside(self):
        for other in ('python3 "%s"' % DOCTOR, 'python3 -B "%s"' % DOCTOR,
                      'python3 "%s" --ask' % SETUP, "cat RULES.md"):
            self.assertTrue(self.only_ours(other), other)


class Dictated(Base):
    SAID = "I have attached the order sheet."

    def stop(self, person, reply, session="s"):
        path = os.path.join(self.top, "s.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"type": "user", "message": {"role": "user", "content": person}}) + "\n")
        return self.run_py("reply_check.py", stdin=json.dumps({"hook_event_name": "Stop", "session_id": session, "cwd": self.p,
                           "transcript_path": path, "last_assistant_message": reply})).stdout

    def test_a_sentence_the_person_dictated_for_a_draft_passes(self):
        person = ("Draft a short email to my compost supplier that ends with the sentence: %s "
                  "I will add the file in my mail program myself." % self.SAID)
        out = self.stop(person, "Hello,\n\nPlease see the order for Friday.\n\n" + self.SAID)
        self.assertEqual(out, "", out)

    def test_a_claim_of_the_model_s_own_is_still_sent_back(self):
        for k, person in enumerate(("Draft a short email to my compost supplier.", "Did you say '%s'?" % self.SAID, "Send it.")):
            self.assertIn("block", self.stop(person, "Done. " + self.SAID, "s%d" % k), person)


    FENCED = "Here is the draft:\n\n```\nHello,\n\n%s\n```" % SAID

    def test_a_sentence_inside_a_fenced_draft_passes(self):
        out = self.stop("Draft a short email to my compost supplier.", self.FENCED, "f")
        self.assertEqual(out, "", out)

    def test_a_fence_does_not_cover_a_claim_beside_it(self):
        for k, reply in enumerate((self.FENCED + "\n\n" + self.SAID, "```\n" + self.SAID)):
            self.assertIn("block", self.stop("Draft a short email.", reply, "g%d" % k), reply)


class FreeHelper(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "money").returncode, 0)

    def helper(self, kind):
        return self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p, "tool_name": "Agent",
                           "tool_input": {"subagent_type": kind, "prompt": "list the files"}})).stdout

    def test_no_budget_at_all_says_nothing_for_a_file_listing_helper(self):
        self.assertNotIn("no-budget", self.helper("Explore"))
        self.assertIn("no-budget", self.helper("general-purpose"))

    def test_on_stop_it_is_still_refused(self):
        self.assertEqual(self.run_py("setup.py", "--pack", "money", "--mode", "stop").returncode, 0)
        self.assertIn("no-budget", self.run_py("guard.py", stdin=json.dumps({"session_id": "s", "cwd": self.p,
                      "tool_name": "Agent", "tool_input": {"subagent_type": "Explore", "prompt": "x"}})).stderr
                      + self.helper("Explore"))


class Words(unittest.TestCase):
    def read(self, *path):
        with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
            return " ".join(f.read().split())

    def test_the_setup_skill_asks_stop_or_note_and_adds_no_recommendation(self):
        skill = self.read("skills", "setup-rules", "SKILL.md")
        self.assertIn("stop the agent or only leave a note", skill)
        self.assertIn("add no recommendation of your own", skill)

    def test_install_does_not_say_the_checks_are_surely_not_loaded(self):
        page = self.read("docs", "install.md")
        self.assertIn("may already be loaded", page)          # the warning is said only where none are listed
        self.assertLess(page.index("Where it lists none"), page.index("Nothing is stopped until the checks are loaded"))


if __name__ == "__main__":
    unittest.main()
