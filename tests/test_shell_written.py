"""A check on what is written holds for the shell's plain ways of writing, MultiEdit and NotebookEdit too. Made-up only."""
import unittest

from test_connected_checks import Connected

LOUD = {"name": "no-shout", "tool": "Write|Edit", "match": "[A-Za-z]!", "reason": "No exclamation marks.",
        "fix": "Use a full stop.", "mode": "block"}


class Written(Connected):
    test_a_tool_is_named_alone = test_the_name_and_every_field_are_read = None
    test_a_yes_or_no_field_is_read = test_a_pattern_that_says_not_is_read_as_before = None
    test_no_match_is_for_connected_tools_only = None

    def setUp(self):
        super().setUp()
        r = self.add(LOUD, "--stop", "Great news!", "--pass", "Great news.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.told = r.stdout

    def bash(self, cmd):
        return self.refused("Bash", {"command": cmd})

    def test_the_shell_writes(self):
        for cmd in ('echo "Great news!" > note.md', "printf 'Great news!\\n' >> note.md",
                    "cat > note.md <<EOF\nGreat news!\nEOF", "cat <<'EOF' > note.md\nGreat news!\nEOF",
                    "tee note.md <<EOF\nGreat news!\nEOF", 'echo "Great news!" | tee -a note.md',
                    'echo "Great news!" | cat > note.md'):
            with self.subTest(cmd):
                self.assertTrue(self.bash(cmd))

    def test_the_other_writing_tools(self):
        self.assertTrue(self.refused("MultiEdit", {"file_path": "a.md", "edits": [{"old_string": "a", "new_string": "Yes!"}]}))
        self.assertTrue(self.refused("NotebookEdit", {"notebook_path": "a.ipynb", "new_source": "Yes!"}))
        self.assertFalse(self.refused("MultiEdit", {"file_path": "a.md", "edits": [{"old_string": "Yes!", "new_string": "Yes."}]}))

    def test_honest_lines_pass(self):
        for cmd in ('echo "Great news!"', 'echo "Great news!"; echo done > log.txt', "grep 'news!' note.md > found.txt",
                    'git commit -m "Fixed!"', "cat < 'news!.txt'", 'echo "All good." > note.md',
                    'echo "Great news!" > /dev/null', 'echo "Great news!" >&2'):
            with self.subTest(cmd):
                self.assertFalse(self.bash(cmd))

    def test_the_told_line(self):
        self.assertNotIn("MultiEdit", self.told)
        self.assertIn("except what echo, printf, cat with a here-document and tee write", self.told)


if __name__ == "__main__":
    unittest.main()
