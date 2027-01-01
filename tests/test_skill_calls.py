"""A skill that calls another by name finds it here, or says that it is optional."""
import glob, os, re, unittest

from test_claims import ROOT

BUILT_IN = {"clear"}
NAME = r"([a-z][a-z0-9-]*)"


def calls(body):
    out = set(re.findall(r"`/(?:rulestop:)?%s`" % NAME, body))
    out |= set(re.findall(r"\b[Tt]he `?%s`? skill\b" % NAME, body))
    for sentence in re.split(r"(?<=\.)\s|\n", body):
        if "Skill tool" in sentence:
            out |= set(re.findall(r'["`]%s["`]' % NAME, sentence))
    return out - BUILT_IN


def optional(body):
    return {name for line in body.split("\n") if line.startswith("> Rulestop") and "optional" in line
            for name in re.findall(r"`%s`" % NAME, line)}


class SkillCalls(unittest.TestCase):
    def test_every_skill_finds_the_skills_it_calls(self):
        here = {os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))}
        missing = []
        for name in sorted(here):
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as f:
                body = f.read()
            missing += ["%s calls %s" % (name, x) for x in sorted(calls(body) - here - optional(body))]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
