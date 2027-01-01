"""A quoted pattern handed to git is judged as the files git fits to it. Command text only."""
import unittest

from test_claims import Base

# a program that only reads or searches stays free, and so does a pattern that fits no protected file
ORDINARY = ["grep -r x '*.json'", "find . -name '*.json'", "git log -- '*.json'", "git diff '*.md'", "git status '.rule*'",
            "ls '*.json'", "git show HEAD -- '*.md'", "git ls-files '*.json'", "git grep x -- '*.json'", "git add '*.json'",
            "git checkout -- '*.txt'", "git restore '*.py'", "git restore --staged '*.py'", "git checkout -- src",
            "git checkout -- 'src/*.py'", "git restore src", "rg x -g '*.json'", "find . -name '*.py' -delete",
            "F=notes.md; rm $F", "D=build; rm -rf \"$D\"", "D=src; echo x > $D/n.txt", "A=notes; touch $A.md",
            "git checkout -b next", "git switch -c other"]


class Patterns(Base):
    def setUp(self):
        super().setUp()
        self.sh("mkdir -p src && echo x > src/m.py && echo x > a.txt && git add -A && git commit -qm two")

    def test_a_quoted_pattern_that_fits_a_protected_file_is_stopped(self):
        for cmd in ("git checkout -- '*.json'", "git restore '*.json'", "git checkout HEAD -- '.rule*'",
                    "git restore \"*.json\""):
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd))

    def test_ordinary_lines_pass(self):
        stopped = [c for c in ORDINARY if self.bash(c).returncode]
        self.assertEqual(stopped, [])


if __name__ == "__main__":
    unittest.main()
