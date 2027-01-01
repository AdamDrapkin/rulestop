""""Never delete or overwrite" lets a line be added. The person's words choose the form. Made-up projects."""
import json, os, sys, unittest

from test_claims import ROOT, S, Base

sys.path.insert(0, S)
import seen, start  # noqa: E402

ORDERS = {"name": "orders-kept", "files": "orders/", "never": "rewrite", "reason": "Orders are never deleted or overwritten.",
          "fix": "Add a new line; to take one out, ask the person.", "mode": "block"}


class AddALine(Base):
    def setUp(self):
        super().setUp()
        self.env.pop("CLAUDECODE", None)      # the person's own terminal, where a test stands in for them
        os.mkdir(os.path.join(self.p, "orders"))
        self.put("orders/dec.csv", "1,sage\n2,yew\n")

    def test_the_words_choose_a_form_that_lets_a_line_in(self):
        for said in ("never delete or overwrite orders/", "never delete or shorten orders/"):
            with self.subTest(said):
                self.assertEqual([e.get("never") for e in start.hold(said)[0]], ["rewrite"])
        self.assertEqual([e.get("never") for e in start.hold("never delete orders/")[0]], ["delete"])

    def test_adding_an_order_passes_and_changing_one_does_not(self):
        r = self.run_py("setup.py", "--add-check", json.dumps(ORDERS), "--pass", "printf '3,mint\\n' >> orders/dec.csv",
                        "--stop", "sed -i '' 1d orders/dec.csv")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertAllowed(self.bash("printf '3,mint\\n' >> orders/dec.csv"))
        self.assertRefused(self.bash("echo 9 > orders/dec.csv"))

    def test_the_skills_say_which_form_fits_which_words(self):
        for name in ("add-check", "setup-rules"):
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
                text = " ".join(f.read().split())
            with self.subTest(name):
                for word in ('"never": "rewrite"', "delete or overwrite", "also refuse", "ordinary act", "--pass"):
                    self.assertIn(word, text)

    def test_later_sessions_are_not_told_to_move_the_files(self):
        entry = dict(ORDERS, never="edit", fix="Move the old file, as it is, to orders/archive/")
        self.put(".rulestop/checks.json", json.dumps([entry]))
        os.environ["CLAUDE_PROJECT_DIR"], old = self.p, os.environ.get("CLAUDE_PROJECT_DIR")
        try:
            self.assertIsNone(seen.way("orders-kept"))
            self.put(".rulestop/checks.json", json.dumps([ORDERS]))
            self.assertEqual(seen.way("orders-kept"), ORDERS["fix"])
        finally:
            os.environ.pop("CLAUDE_PROJECT_DIR") if old is None else os.environ.__setitem__("CLAUDE_PROJECT_DIR", old)


if __name__ == "__main__":
    unittest.main()
