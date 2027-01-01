"""claims.py run by hand, as its help says: python3 claims.py < draft.md, ends with 1 when it finds something."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_claims as t  # noqa: E402


class Claims(t.Base):
    setup_rules = False

    def test_help_is_printed(self):
        r = self.run_py("claims.py", "--help", stdin="")
        self.assertEqual(r.returncode, 0)
        self.assertIn("claims.py < draft.md", r.stdout)

    def test_a_file_name_as_a_word_is_not_taken_for_a_clean_check(self):
        with open(os.path.join(self.p, "draft.md"), "w") as f:
            f.write("I have attached the report.\n")
        r = self.run_py("claims.py", "draft.md", stdin="")
        self.assertEqual(r.returncode, 2)
        self.assertIn("claims.py < draft.md", r.stdout + r.stderr)

    def test_nothing_found_is_said(self):
        r = self.run_py("claims.py", stdin="All is well.\n")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Nothing found", r.stdout + r.stderr)

    def test_no_text_is_not_a_clean_check(self):
        r = self.run_py("claims.py", stdin="")
        self.assertEqual(r.returncode, 2)

    def test_bytes_that_are_not_utf8_do_not_break_it(self):
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(t.S, "claims.py")], input=b"caf\xe9 is here\n", cwd=self.p,
                           env=dict(self.env, PYTHONIOENCODING="utf-8"), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
