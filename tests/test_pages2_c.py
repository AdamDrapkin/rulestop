"""docs/office-layout.md, docs/skills.md and docs/company.md against what the programs do now."""
import json, os, re, subprocess, tempfile, unittest

from test_claims import ROOT


def read(*name):
    with open(os.path.join(ROOT, *name), encoding="utf-8") as f:
        return f.read()


LAYOUT, SKILLS, COMPANY = read("docs", "office-layout.md"), read("docs", "skills.md"), read("docs", "company.md")


class Layout(unittest.TestCase):
    def project(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return d.name

    def test_a_mark_counts_where_a_word_begins_and_the_page_says_so(self):
        p = self.project()
        with open(os.path.join(p, "list.md"), "w", encoding="utf-8") as f:
            f.write("- art show\n- apart\n")
        r = subprocess.run(["node", os.path.join(ROOT, "office", "bin", "shape.mjs"), p, "try"], capture_output=True, text=True,
                           input=json.dumps({"steps": [{"name": "Art", "file": "list.md", "mark": "art"}]}))
        self.assertIn("(now 1)", r.stdout, r.stdout + r.stderr)
        self.assertIn("a word begins with", LAYOUT)
        self.assertNotIn("containing those words", LAYOUT)

    def test_a_group_word_places_planned_tickets_and_not_the_jobs_of_the_file(self):
        code = ("import {dress} from %s;"
                "const shape={groups:[{name:'Now',words:['paint']}],jobs:[{text:'paint the door'}]};"
                "const work={planned:{total:1,lines:[{text:'paint the sign'}]}};"
                "const page={slab:'<div class=\"panels-in\"><button type=\"button\" class=\"see more\" data-card=\"limits\">',strip:''};"
                "console.log(dress(page,{project:'.',shape,work}).slab)") % json.dumps(os.path.join(ROOT, "office", "src", "shape-page.mjs"))
        r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        now, other = r.stdout.split(">Other<")
        self.assertIn("paint the sign", now)
        self.assertIn("paint the door", other)
        row = re.search(r"(?m)^\| `groups` .*$", LAYOUT).group(0)
        self.assertIn("planned ticket", row)

    def test_what_a_person_can_do_on_the_page_is_told(self):
        for program, words, told in (("model.mjs", ">Your own look<", "**Your own look**"),
                                     ("towers-ride.js", 'aria-label="Lift up"', "lift"),
                                     ("page.mjs", ">Solid</button>", "**Solid**")):
            self.assertIn(words, read("office", "src", program))
            self.assertIn(told, LAYOUT)


class Skills(unittest.TestCase):
    def test_every_skill_can_be_found_by_its_name(self):
        for name in sorted(os.listdir(os.path.join(ROOT, "skills"))):
            self.assertRegex(SKILLS, r"(?<![\w-])%s(?![\w-])" % re.escape(name))


class Company(unittest.TestCase):
    def test_helpers_that_start_light_lead_to_their_page(self):
        row = re.search(r"(?m)^\| i \|.*$", COMPANY).group(0)
        self.assertIn("](light.md)", row)
        self.assertNotIn("Missing on this page", row)


if __name__ == "__main__":
    unittest.main()
