"""scrollwalk.mjs, the place for the programs that check pages moving with the scroll. All made up.

The way through is tested with a stand-in program that gives a made-up result. The real programs are tested on the
made-up pages in scrollwalk_pages/ once they are in; a browser is used only where RULESTOP_BROWSER_MODULES names one."""
import json, os, re, shutil, subprocess, tempfile, unittest

import scrollwalk_count as walk

HERE = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node")
MODULES = os.environ.get("RULESTOP_BROWSER_MODULES", "")
NAMES = ("steps", "flick", "bar", "bands", "film")
HAVE = all(os.path.isfile(os.path.join(HERE, "scrollwalk", n + ".mjs")) for n in NAMES)
FOUND = {"kind": "shake", "page": "index.html", "browser": "chromium", "width": 390, "where": "div#card",
         "words": "made up", "picture": "shake-1.png"}


class Pages(unittest.TestCase):
    def test_six_faults_and_three_sound_pages_with_their_answers(self):
        want = walk.expected()
        self.assertEqual(sorted(want), sorted(n for n in os.listdir(walk.PAGES) if n != "expected.json"))
        self.assertGreaterEqual(sum(1 for c, w in want.items() if c.startswith("fault_") and len(w) == 1), 6)
        self.assertEqual([want[c] for c in want if c.startswith("sound_")], [[], [], []])
        for case, wanted in want.items():
            with open(os.path.join(walk.PAGES, case, "index.html"), encoding="utf-8") as f:
                body = f.read()
            for w in wanted:
                self.assertTrue(not w["id"] or 'id="%s"' % w["id"] in body, (case, w))
            self.assertNotRegex(body, r"(?:src|href)=[\"']https?://", case)


@unittest.skipUnless(NODE, "skipped, no node here")
class WayThrough(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = d.name
        self.site = os.path.join(self.d, "site")
        os.makedirs(os.path.join(self.d, "scrollwalk"))
        os.makedirs(self.site)
        shutil.copy(os.path.join(HERE, "scrollwalk.mjs"), self.d)

    def run_with(self, results, address=None):
        """Each program that has a made-up result is the stand-in; the others are not there."""
        for name in results:
            shutil.copy(os.path.join(HERE, "scrollwalk", "standin.mjs"), os.path.join(self.d, "scrollwalk", name + ".mjs"))
        with open(os.path.join(self.site, "standin.json"), "w", encoding="utf-8") as f:
            json.dump(results, f)
        done = subprocess.run([NODE, os.path.join(self.d, "scrollwalk.mjs"), address or self.site,
                               "--out", os.path.join(self.d, "out"), "--json"], cwd=self.d,
                              capture_output=True, text=True, timeout=120)
        return done.returncode, json.loads(done.stdout)

    def clean(self, **change):
        results = {n: {"exit": 0, "report": {"checked": True, "findings": []}} for n in NAMES}
        results.update(change)
        return results

    def test_all_five_look_and_find_nothing(self):
        code, report = self.run_with(self.clean())
        self.assertEqual((code, report["checked"], report["findings"]), (0, True, []), report)

    def test_no_program_is_in(self):
        code, report = self.run_with({})
        self.assertEqual((code, report["checked"]), (2, False), report)
        self.assertEqual([n for n in NAMES if n not in report["why"]], [])

    def test_one_program_missing_is_not_a_pass(self):
        results = self.clean()
        del results["bands"]
        code, report = self.run_with(results)
        self.assertEqual(code, 2, report)
        self.assertIn("bands", report["why"])

    def test_no_browser_or_no_safari_engine_is_not_checked(self):
        why = "NOT CHECKED: WebKit is not there"
        code, report = self.run_with(self.clean(bands={"exit": 2, "report": {"checked": False, "findings": [], "why": why}}))
        self.assertEqual((code, report["checked"]), (2, False), report)
        self.assertIn("WebKit is not there", report["why"])

    def test_a_finding_and_a_picture_come_through_also_when_another_could_not_look(self):
        results = self.clean(steps={"exit": 1, "report": {"checked": True, "findings": [FOUND]}},
                             film={"exit": 0, "report": {"checked": True, "findings": [], "pictures": ["strip.png"]}})
        del results["bar"]
        code, report = self.run_with(results)
        self.assertEqual(code, 1, report)
        self.assertEqual(report["findings"], [dict(FOUND, picture="steps/shake-1.png")])
        self.assertEqual(report["pictures"], ["film/strip.png"])
        self.assertIn("bar", report["why"])

    def test_answers_that_do_not_hold_are_never_a_pass(self):
        for bad in ({"exit": 0, "report": None}, {"exit": 7, "report": {"checked": True, "findings": []}},
                    {"exit": 0, "report": {"checked": False, "findings": []}},
                    {"exit": 0, "report": {"checked": True, "findings": [FOUND]}},
                    {"exit": 1, "report": {"checked": True, "findings": []}},
                    {"exit": 0, "report": {"checked": True}}):
            code, report = self.run_with(self.clean(flick=bad))
            # a finding is kept even from an answer that cannot be taken as a look: then it ends 1, never 0
            found = bool(bad["report"] and bad["report"].get("findings"))
            self.assertEqual((code, report["checked"]), (1 if found else 2, False), (bad, report))
            self.assertIn("flick", report["why"])

    def test_only_a_folder_or_a_local_address(self):
        for address in ("http://example.com/", "http://localhost:x@example.com/", os.path.join(self.d, "nothing")):
            code, report = self.run_with(self.clean(), address)
            self.assertEqual((code, report["checked"]), (2, False), address)


@unittest.skipUnless(MODULES and HAVE, "skipped, no browser here or the scroll programs are not in yet")
class Scrollwalk(unittest.TestCase):
    pass


def one(case, wanted):
    def test(self):
        _, missed, wrong = walk.compare(wanted, walk.run(case))
        self.assertEqual(([(w["kind"], w["id"]) for w in missed], [(g.get("kind"), g.get("where")) for g in wrong]), ([], []))
    return test


for _case, _wanted in walk.expected().items():
    setattr(Scrollwalk, "test_" + _case, one(_case, _wanted))

if __name__ == "__main__":
    unittest.main()
# rulestop: whole
