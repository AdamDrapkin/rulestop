"""The faults the checks found: no refusal is switched on from words."""
import json, os, sys, unittest

from test_claims import S
from test_comeback import Comeback

COMPLAINTS = (
    "Way too long. Don't do that again.", "I told you, don't do that again, keep it short.",
    "That's wrong, do not do that again: no emojis.", "You did it again, no emojis please.",
    "I told you, don't commit with messages that long.", "That is wrong, never commit it like that again.",
    "Stop committing such cheerful titles. I told you.", "You committed it again with that long message.",
    "No, I said don't push with such an ugly title.", "That's wrong. Don't push it looking like that.",
    "You pushed it again with the capitals, that is wrong.", "I told you not to delete the comments so neatly.",
    "That is wrong, don't delete it in that tone.", "Not what I asked: the list is too wide, don't do that again.",
    "Same mistake, the table looks bad.", "You forgot the blank line again, that's wrong.",
    "I already told you, the colours are wrong. Stop using bold.", "Why did you push such a long answer again? That's wrong.",
    "Great, you pushed it again, thanks!", "That was wrong, you never commit short messages. Keep the tone plain.",
)


class NoComplaintRefusesAnything(Comeback):
    def twenty(self, command):
        sys.path.insert(0, S)
        import packs
        slips, words = packs.module("slips"), packs.meta("slips")["settings"]["correction_words"]
        for n, text in enumerate(COMPLAINTS):
            self.assertTrue(slips.correction(text, words), text)
            self.did("s%d" % n, command)
            self.say("s%d" % n, text)
            self.assertEqual(self.added(), [], text)

    def added(self):
        try:
            with open(os.path.join(self.p, ".rulestop", "checks.json"), encoding="utf-8") as f:
                return [c["name"] for c in json.load(f)]
        except OSError:
            return []

    def test_after_a_commit(self):
        self.twenty("git commit -m x")

    def test_after_a_push(self):
        self.twenty("git push")

    def test_after_a_delete(self):
        self.twenty("rm -rf build")


if __name__ == "__main__":
    unittest.main()
