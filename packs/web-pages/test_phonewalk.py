"""phonewalk.mjs against made-up pages: every planted fault reported, and nothing else.

A browser is used only where RULESTOP_BROWSER_MODULES names a node_modules folder, as in tests/test_look.py."""
import os, unittest

import phonewalk_count as count

MODULES = os.environ.get("RULESTOP_BROWSER_MODULES", "")


@unittest.skipUnless(MODULES, "skipped, no browser here")
class Phonewalk(unittest.TestCase):
    pass


def one(case, wanted):
    def test(self):
        _, missed, wrong = count.compare(wanted, count.run(case))
        self.assertEqual(([(w["kind"], w["id"]) for w in missed],
                          [(g.get("kind"), g.get("width"), g.get("where")) for g in wrong]), ([], []))
    return test


for _case, _wanted in count.expected().items():
    setattr(Phonewalk, "test_" + _case, one(_case, _wanted))

if __name__ == "__main__":
    unittest.main()
# rulestop: whole
