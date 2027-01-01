"""What a person sees holds the old example nowhere, names no tool that was not tried, and says what is copied in."""
import os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_FILE = re.compile(r"^(tests|office/test)/|^packs/[^/]+/test_[^/]*\.py$")
OURS = ("scripts/make_public.py", "scripts/public_allowed.txt")          # never put into the public folder
BINARY = (".mp4", ".png", ".gif", ".jpg", ".jpeg", ".woff2")                    # pictures are looked at
TOWNS = re.compile(r"Bak[e]rsfield|Bak[e]r City|Point Bak[e]r|Bak[e]rstown|\"Bak[e]r\|[A-Z]{2}\|")


def public(tests=False):
    names = subprocess.run(["git", "-C", ROOT, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                           capture_output=True, check=True).stdout.decode().split("\0")
    return [n for n in names if n and (tests or not TEST_FILE.search(n)) and n not in OURS and os.path.isfile(os.path.join(ROOT, n))]


if not os.path.isdir(os.path.join(ROOT, ".git")) and not os.path.isfile(os.path.join(ROOT, ".git")):
    raise unittest.SkipTest("not a git checkout")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8", errors="replace") as f:
        return f.read()


class TheExample(unittest.TestCase):
    def test_no_public_file_holds_the_old_example_tests_too(self):
        found = []
        for name in public(tests=True):
            if re.search(r"(?i)juni[p]er|bak[e]r", name):
                found.append(name + ": the name of the file")
            if not name.endswith(BINARY):
                found += ["%s:%d" % (name, i) for i, line in enumerate(read(name).splitlines(), 1)
                          if re.search(r"(?i)juni[p]er|bak[e]r", TOWNS.sub("", line))]
        self.assertEqual(found, [])


FOOD_SHOP = re.compile(r"(?i)br[e]ad(?!th)|c[a]kes?(?![a-z])|cupc[a]ke|(?<![a-z])fl[o]ur(?![a-z])|(?<![a-z])lo[a](f|ves)(?![a-z])|"
                       r"(?<![a-z])ov[e]ns?(?![a-z])|sourd[o]ugh|past[r](y|ies)|croiss[a]nt|bag[e]l|muff[i]n|br[i]oche|bagu[e]tte|"
                       r"(?<![a-z])d[o]ugh(?![a-z])|ye[a]st|(?<![a-z])b[a]k(e|es|ed|ing)(?![a-z])|(?<![a-z])r[y]e(?![a-z])|"
                       r"(?<![a-z])b[u]ns(?![a-z])|(?<![a-z])p[i]es?(?![a-z])")


class NoFoodShop(unittest.TestCase):
    def test_the_made_up_business_sells_no_food_tests_too(self):
        found = []
        for name in public(tests=True):
            if name == "office/assets/cities.json":                        # names of real towns
                continue
            if FOOD_SHOP.search(name):
                found.append(name + ": the name of the file")
            if name.endswith(BINARY):
                continue
            for i, line in enumerate(read(name).splitlines(), 1):
                if name == "scripts/shell.py":                             # a program that is called so
                    line = line.replace('"r' + 'ye"', "")
                line = line.replace(chr(92) + "b", " ")                      # a word edge in a pattern, not the letter b
                found += ["%s:%d" % (name, i)] if FOOD_SHOP.search(line) else []
        self.assertEqual(found, [])


class GeminiCli(unittest.TestCase):
    def test_no_public_page_or_help_names_it_as_a_tool(self):
        seen = [n for n in public() if n.endswith(".md")] + ["scripts/%s.py" % n for n in
                                                            ("connect", "start", "doctor", "screen", "try_result")]
        found = ["%s:%d" % (n, i) for n in seen for i, line in enumerate(read(n).splitlines(), 1)
                 if re.search(r"Gemini CLI(?! say)|geminicli\.com|connect\.py\"? gemini|antigravity[|, ]+gemini", line)]
        self.assertEqual(found, [])

    def test_no_label_in_the_code_names_it(self):
        code = [n for n in public() if n.startswith(("office/src/", "scripts/", ".github/")) and not n.endswith(BINARY)]
        found = ["%s:%d" % (n, i) for n in code for i, line in enumerate(read(n).splitlines(), 1)
                 if re.search(r"Gemini[ ]CLI(?! say)", line)]
        self.assertEqual(found, [])


class OtherPeoplesWork(unittest.TestCase):
    def test_a_maker_copied_in_who_is_also_on_the_list_is_named_as_the_exception_in_both_places(self):
        copied = re.findall(r"^## (.+?)'s skills$", read("THIRD-PARTY.md"), re.M)
        both = [who for who in copied if who in read("RECOMMENDED.md")]
        self.assertIn("Matt Pocock", both)
        readme = read("README.md").split("\n## Other people's skills, not vouched for", 1)[1].split("\n## ", 1)[0]
        top = read("RECOMMENDED.md").split("\n## ", 1)[0]
        entry = read("RECOMMENDED.md").split("\n### Matt Pocock's skills", 1)[1].split("\n### ", 1)[0]
        for who in both:
            for where, text in (("README.md", readme), ("the top of RECOMMENDED.md", top)):
                self.assertIn(who, text, where)
                self.assertIn("THIRD-PARTY.md", text, where)
                self.assertNotRegex(text, r"and nothing of theirs is copied|Nothing on it is installed", where)
        self.assertIn("already", entry)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
