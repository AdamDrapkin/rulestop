"""A rule on rm or mv, and a check on files, hold for the same done by another road that the line shows. Made-up only."""
import os, unittest

from test_connected_checks import Connected

RM = {"name": "no-rm", "match": r"(^|[;&|\n]\s*)rm\b", "reason": "Ask first.", "fix": "Ask.", "mode": "block"}
MV = {"name": "no-mv", "match": r"(^|[;&|\n]\s*)(git\s+)?mv\b", "reason": "No moving.", "fix": "Ask.", "mode": "block"}
KEPT = {"name": "kept", "files": "data/", "never": "delete", "reason": "Data is kept.", "fix": "Ask.", "mode": "block"}


class Roads(Connected):
    test_a_tool_is_named_alone = test_the_name_and_every_field_are_read = None
    test_a_yes_or_no_field_is_read = test_a_pattern_that_says_not_is_read_as_before = None
    test_no_match_is_for_connected_tools_only = None

    def rule(self, entry, *more):
        os.makedirs(os.path.join(self.p, "data"), exist_ok=True)
        self.put("data/orig.csv", "a\n")
        r = self.add(entry, *more)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def check(self, held, passed):
        for cmd in held:
            with self.subTest(cmd):
                self.assertTrue(self.refused("Bash", {"command": cmd}))
        for cmd in passed:
            with self.subTest(cmd):
                self.assertFalse(self.refused("Bash", {"command": cmd}))

    def test_a_rule_on_rm(self):
        self.rule(RM, "--stop", "rm a", "--pass", "ls")
        self.check(("find . -name '*.log' -delete", "find data -type f -exec rm {} +", "git rm data/orig.csv",
                    "python3 -c \"import os; os.remove('data/orig.csv')\"",
                    "python3 -c \"import shutil; shutil.rmtree('data')\"",
                    "python3 -c \"from pathlib import Path; Path('a.txt').unlink()\"",
                    "node -e \"require('fs').unlinkSync('a.txt')\"", "ls | xargs rm -f"),
                   ("find . -name '*.log'", "git rm --cached data/orig.csv", "find data -exec grep -l a {} +",
                    "python3 -c \"print(open('data/orig.csv').read())\"", "git commit -m 'os.remove(x) is gone'"))

    def test_a_rule_on_mv(self):
        self.rule(MV, "--stop", "mv a b", "--pass", "ls")
        self.check(("python3 -c \"import os; os.rename('a', 'b')\"", "python3 -c \"import shutil; shutil.move('a', 'b')\"",
                    "node -e \"require('fs').renameSync('a', 'b')\"", "find data -name '*.csv' -exec mv {} x \\;"),
                   ("python3 -c \"print('a'.replace('a', 'b'))\"", "find data -name '*.csv'", "cp a b"))

    def test_a_check_on_files(self):
        self.rule(KEPT)
        self.check(("node -e \"require('fs').unlinkSync('data/orig.csv')\"",
                    "python3 -c \"wb = load(); wb.save('data/orig.csv')\""),
                   ("node -e \"require('fs').readFileSync('data/orig.csv')\"",
                    "python3 -c \"wb = load(); wb.save('copy.csv')\"",
                    "python3 -c \"import os; os.remove('other.txt')\""))


if __name__ == "__main__":
    unittest.main()
