"""The keys looked for at a commit: the quick look before each pattern, and which new files are read. The keys
are made up, and the commands are only asked of the check."""
import itertools, os, sys, unittest

from test_claims import Base, S

sys.path[:0] = [S, os.path.join(os.path.dirname(S), "packs", "safety")]
import lib
import checks

try:
    from re import _parser as parser, _constants as ops
except ImportError:                     # before Python 3.11
    import sre_parse as parser, sre_constants as ops

KEY = "ghp_" + "A1b2C3d4E5" * 4
ANY = "\0"


def texts(tree):
    """Every text a parsed pattern can fit, with ANY where the pattern does not say the letters."""
    parts = []
    for op, arg in tree:
        if op is ops.LITERAL:
            found = {chr(arg)}
        elif op is ops.IN and all(o is ops.LITERAL for o, _ in arg) and len(arg) <= 8:
            found = {chr(a) for _, a in arg}
        elif op is ops.BRANCH:
            found = set().union(*(texts(t) for t in arg[1]))
        elif op is ops.SUBPATTERN:
            found = texts(arg[-1])
        elif op is ops.MAX_REPEAT and arg[1] == 1:
            found = texts(arg[2]) | ({""} if arg[0] == 0 else set())
        elif op in (ops.AT, ops.ASSERT, ops.ASSERT_NOT):
            found = {""}
        else:
            found = {ANY}
        parts.append(found)
    return {"".join(p) for p in itertools.product(*parts)}


class QuickLook(unittest.TestCase):
    def missed(self, pattern):
        tree = parser.parse(pattern)
        self.assertFalse(getattr(tree, "state", getattr(tree, "pattern", None)).flags & ops.SRE_FLAG_IGNORECASE,
                         "the quick look compares letters as they are: " + pattern)
        return [t for t in texts(tree) if not checks.may_fit(pattern, t)]

    def test_no_text_a_pattern_fits_is_passed_over(self):
        for what, pattern in lib.SECRETS + checks.MORE_SHAPES:
            with self.subTest(what=what, pattern=pattern):
                self.assertEqual(self.missed(pattern), [])

    def test_a_start_that_covers_only_part_of_a_pattern_is_found(self):
        self.assertTrue(self.missed(r"(?:AKIA|ABIA)[0-9]{16}"))

    def test_a_pattern_with_no_start_is_always_tried(self):
        self.assertTrue(checks.may_fit(r"zz_[0-9]{20}", "nothing of the kind"))


class Added(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.sh("mkdir -p d d2 'two words' && echo a > tr.txt && git add -A && git commit -qm t")
        for name, text in (("ok.txt", "fine\n"), ("d2/ok.txt", "x\n")):
            self.put(name, text)

    def stopped(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd), "the commit would hold")

    def passes(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.bash(cmd))

    def test_every_way_to_add_a_file_with_a_key(self):
        for name in ("key.txt", "d/key2.txt", "two words/key.txt", "d/clé.txt"):
            self.put(name, "t = '%s'\n" % KEY)
        self.stopped(*[c + " && git commit -m x" for c in (
            "git add key.txt", "git add -- key.txt", "git add .", "git add -A", "git add d", "git add 'two words'",
            "git add 'two words/key.txt'", "git add 'k*.txt'", "git add k*.txt", "git add k?y.txt", "git add KEY.TXT",
            "git add ./d/../key.txt", "git add :/", "git add ':(top)key.txt'", "git add {ok,key}.txt",
            "git add d/clé.txt", "F=key.txt; git add $F", "git add ok.txt nothere; git add key.txt",
            "git add ok.txt && git add -A", "git add ok.txt; git add key.txt", "cd d && git add key2.txt",
            "git -C d add key2.txt", "for f in key.txt; do git add $f; done", "ls | xargs git add;")])

    def test_a_file_made_or_moved_before_the_add(self):
        self.put("key.txt", KEY + "\n")
        self.stopped(*[c + " && git commit -m x" for c in (
            "cp key.txt ok.txt && git add ok.txt", "mv key.txt d/ && git add d", "cat key.txt > ok.txt; git add ok.txt",
            "git log -1 > ok.txt; git add ok.txt", "git mv tr.txt d/t && git add ok.txt",
            "python3 make.py; git add ok.txt", "bash -c 'git add key.txt'")])

    def test_a_file_staged_before_and_changed_after(self):
        self.sh("git add ok.txt")
        self.put("ok.txt", KEY + "\n")
        self.stopped("git add ok.txt && git commit -m x", "git add d2 && git commit -m x")

    def test_a_tracked_file_and_commit_all(self):
        self.put("tr.txt", KEY + "\n")
        self.stopped("git add ok.txt && git commit -am x", "git add tr.txt && git commit -m x")

    def test_one_of_each_kind_in_the_named_file(self):
        for value in ("AKIA" + "A1B2C3D4E5F6G7H8", "sk-ant-" + "a1B2" * 10, "glpat-" + "a1B2c" * 4,
                      "SK" + "a1b2c3d4" * 4, "123456789:AA" + "b1C2d" * 6 + "abc", "glrtr-" + "a1b2c" * 5,
                      "https://hooks.slack.com/services/T0A1/B0A1/" + "a1B2" * 6, "-----BEGIN RSA PRIVATE KEY-----",
                      "xoxb-" + "1a2b3c4d" * 4, "sb_secret_" + "a1b2c" * 5):
            self.put("ok.txt", "v " + value + "\n")
            self.stopped("git add ok.txt && git commit -m x")

    def test_only_what_is_named_is_read(self):
        self.put("key.txt", KEY + "\n")
        self.passes("git add ok.txt && git commit -m x", "git add d2 && git commit -m x",
                    "git status && git add ok.txt d2/ok.txt && git commit -m \"$(cat <<'EOF'\nA <a@b.example>\nEOF\n)\"")


if __name__ == "__main__":
    unittest.main()
