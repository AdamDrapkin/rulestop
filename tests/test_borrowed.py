"""Matt Pocock's skills are shipped as he wrote them, with his licence; the only lines added are marked as ours.
The ids are the ones git gives the files at his commit 6634aff."""
import hashlib, os, unittest

from test_claims import ROOT

ORIGINAL = {
    "grilling/SKILL.md": "bfbc297f16d840487f8682b91d40cd8004b1f8ce",
    "wayfinder/SKILL.md": "86c3ccac5f012d064e195a169c8d4995c8d8adaf",
    "to-spec/SKILL.md": "3f52599ae2a4347aee5a07432c2707518e691a7f",
    "to-tickets/SKILL.md": "a31c1a46a74faf3c423578f8d5edd529f6be36d6",
    "tdd/SKILL.md": "2b63efb42ec0ed6884b33a2e4e0bf9eb3383a1dd",
    "tdd/mocking.md": "71cbfee674d93244ce81d1830b930ca9a69200bd",
    "tdd/tests.md": "7ab86479f925a1f9e8ba680af33cb3b12e015381",
    "diagnosing-bugs/SKILL.md": "d039541ddd1c46e6ddbd662fe99d49b686fc5e12",
    "diagnosing-bugs/scripts/hitl-loop.template.sh": "243198464a8401a7ba1d63b3708fa43c3d067665",
    "prototype/SKILL.md": "ef68f24204c3062ddf76c6450f7fa0713854f77d",
    "prototype/LOGIC.md": "32be86a0a5d9928db84b3988e55f9debe476ab40",
    "prototype/UI.md": "3977951663490882c2632b40695d9f59a2fe2408",
    "research/SKILL.md": "ffc9eb89849cc4cf74962ce93d786ffd17c6a5dc",
    "retro/SKILL.md": "9b22ff709f52cb435371bf75dfafca6fd4d1220d",
    "writing-for-agents/SKILL.md": "a37608daf6e835e767deecfb498facecaaba82ba",
    "writing-for-agents/SKILL-MECHANICS.md": "9cdbdb22aadc438755392216e75ad9a14cc9832e",
    "domain-modeling/SKILL.md": "310b16e0b7147a1f566921273829574c11e02b39",
    "domain-modeling/ADR-FORMAT.md": "274ca5e7f62aea2d3f08be4b10f2e7ebbd2295d6",
    "domain-modeling/GLOSSARY-FORMAT.md": "09f5f79d9f625304e51ee93a1940167a582360c1",
    "codebase-design/SKILL.md": "3f63c8146dd2604b419c929e9876b90c30d410e9",
    "codebase-design/DEEPENING.md": "cd94075cfd754d147555c5d747a16431ed4c7dd8",
    "codebase-design/DESIGN-IT-TWICE.md": "aebdc9f8c05b40d7832de38e2fd8380e1e5507ac",
}
LICENCE = "f1dd2c09108dde1a5f56097cee8461b3ea834499"
OURS = "> Rulestop"


def blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def read(*parts):
    with open(os.path.join(ROOT, *parts), "rb") as f:
        return f.read().replace(b"\r\n", b"\n")


def without_ours(data):
    """Each added line is one paragraph of its own, starting with the mark."""
    out, skip = [], False
    for line in data.split(b"\n"):
        if line.startswith(OURS.encode()):
            skip = True
            continue
        if not (skip and not line):
            out.append(line)
        skip = False
    return b"\n".join(out)


class Borrowed(unittest.TestCase):
    def test_his_words_are_unchanged(self):
        for name, want in ORIGINAL.items():
            self.assertEqual(blob(without_ours(read("skills", name))), want, name)

    def test_each_skill_says_whose_it_is_and_which_copy(self):
        for name in ORIGINAL:
            if not name.endswith("/SKILL.md"):
                continue
            skill = name.split("/")[0]
            line = [x for x in read("skills", name).decode().split("\n") if x.startswith(OURS)]
            self.assertTrue(line, name)
            for word in ("rulestop:" + skill, "Matt Pocock", "github.com/mattpocock/skills", "6634aff", "MIT"):
                self.assertIn(word, line[0], name)

    def test_where_he_names_a_place_for_tickets_ours_is_given(self):
        for skill in ("wayfinder", "to-spec", "to-tickets"):
            self.assertIn("\n> Rulestop, tickets: ", read("skills", skill, "SKILL.md").decode())

    def test_his_licence_word_for_word(self):
        body = read("THIRD-PARTY.md").decode()
        licence = body.split("```text\n")[1].split("```")[0]
        self.assertEqual(blob(licence.encode()), LICENCE)
        self.assertIn("6634aff", body)
        for skill in ("setup-matt-pocock-skills", "code-review"):
            self.assertRegex(body, r"https://github\.com/mattpocock/skills/blob/6634aff/skills/\w+/%s/SKILL\.md" % skill)



class RolesNameSkills(unittest.TestCase):
    def test_each_role_names_skills_that_are_there(self):
        for name in ("auditor", "builder", "checker", "lead", "money-keeper", "researcher", "writer"):
            lines = [x for x in read("roles", name + ".md").decode().split("\n") if x.startswith("Skills it follows")]
            self.assertEqual(len(lines), 1, name)
            skills = lines[0].split("`")[1::2]
            self.assertTrue(skills, name)
            for skill in skills:
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "skills", skill, "SKILL.md")), name + " " + skill)


if __name__ == "__main__":
    unittest.main()
