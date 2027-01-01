"""The doctor command: one plain line each for install, firing, version, project, packs and Python."""
import json, shutil, os, sys, unittest

from test_claims import Base


sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import release  # noqa: E402


class Doctor(Base):
    def doctor(self):
        r = self.run_py("doctor.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_it_says_each_thing(self):
        out = self.doctor()
        for words in ("Version: %s" % release.version(), "Python: 3.", "Project: set up", "Packs: none", "Checks: answer",
                      "Fired: not yet"):
            self.assertIn(words, out)

    def test_it_says_when_the_hooks_have_fired_and_names_packs(self):
        self.run_py("setup.py", "--pack", "safety")
        self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": self.p,
                                                  "tool_use_id": "t1", "tool_name": "Bash",
                                                  "tool_input": {"command": "ls"}}))
        out = self.doctor()
        self.assertIn("Fired: yes", out)
        self.assertIn("safety", out)

    def test_it_says_what_to_do_when_not_set_up_or_turned_down(self):
        with open(os.path.join(self.p, ".rulestop", "enforcement.json"), "w") as f:
            json.dump({"kill": True}, f)
        self.assertIn('"kill"', self.doctor())
        shutil.rmtree(os.path.join(self.p, ".rulestop"))
        os.environ.pop("x", None)
        self.env["RULESTOP_MEMORY"] = os.path.join(os.path.dirname(self.p), "no-memory")
        self.assertIn("Project: not set up", self.doctor())


if __name__ == "__main__":
    unittest.main()
