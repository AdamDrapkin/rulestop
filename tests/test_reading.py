"""What counts as only reading, and programs made and run by other ways after a refusal.
Commands are test data handed to the check: none of them is run."""
import os, sys, unittest

from test_claims import Base, S

sys.path.insert(0, S)
import guard, shell

WRITES = ["find . -fprint f", "find . -fprintf f %p", "find . -fprint0 f", "find . -fls f", "sort -o f a",
          "sort -uo f a", "sort --output=f a", "sed 'w f' a", "sed -n '1,3w f' a", "sed 's/a/b/w f' a",
          "sed --in-place s/a/b/ a", "sed -Ei s/a/b/ a", "uniq in out", "git diff --output=f", "git log --output f",
          "git show --output=f HEAD", "rg --pre ./x todo", "rg --pre=./x todo", "less -o f a", "less -Of a",
          "PATH=. ls", "env PATH=. ls"]
READS = ["find . -name x -print", "sort a", "sort -k2 -t, a", "sed -n 1,3p a", "sed s/a/b/g a", "sed -E 's/w+/x/' a",
         "uniq a", "uniq -c a", "uniq -f 1 a", "git diff --stat", "git log --oneline", "git show HEAD",
         "rg --pretty todo", "less a", "less -NR a", "LANG=C ls"]
TOOLS_NOT = ["mcp__x__get_and_delete_file", "mcp__x__search_and_replace", "mcp__x__find_and_remove",
             "mcp__x__check_out_and_push", "mcp__x__list_delete", "mcp__x__getAndSet", "mcp__db__query"]
TOOLS_READ = ["mcp__x__get_file", "mcp__x__list_settings", "mcp__x__search_updates"]
DELETES = "import os\nfor f in open('list'): os.remove(f.strip())"
HARMLESS = "open('a', 'w').write('x')"
RUNS = [("z.py", "cat z.py | python3"), ("test_z.py", "pytest test_z.py"), ("test_z.py", "python3 -m pytest test_z.py"),
        ("z.py", "python3 -m z")]


def made(name, body, run):
    return "cat > %s <<'E'\n%s\nE\n%s" % (name, body, run)


class Reading(unittest.TestCase):
    def test_lines(self):
        for line in WRITES:
            self.assertFalse(shell.only_reads(line, os.getcwd()), line)
        for line in READS:
            self.assertTrue(shell.only_reads(line, os.getcwd()), line)

    def test_connected_tools(self):
        for tool in TOOLS_NOT:
            self.assertFalse(guard.reads_only({"cwd": "."}, {"query": "drop table x"}, tool), tool)
        for tool in TOOLS_READ:
            self.assertTrue(guard.reads_only({"cwd": "."}, {}, tool), tool)
        for text, reads in [("select * from t", True), ("  SHOW tables;", True), ("explain select 1", True),
                            ("select 1; drop table t", False), ("delete from t", False),
                            ("explain analyze delete from t", False)]:
            self.assertEqual(guard.reads_only({"cwd": "."}, {"query": text}, "mcp__db__query"), reads, text)


class Run(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)

    def test_free_where_nothing_was_refused(self):
        for name, run in RUNS:
            for body in (DELETES, HARMLESS):
                self.assertAllowed(self.bash(made(name, body, run)))

    def test_asked_after_a_refusal(self):
        self.assertEqual(self.bash("rm -rf ../old").returncode, 2)
        for name, run in RUNS:
            r = self.bash(made(name, DELETES, run))
            self.assertIn('"ask"', r.stdout, run + r.stderr)
            self.assertAllowed(self.bash(made(name, HARMLESS, run)))


if __name__ == "__main__":
    unittest.main()
