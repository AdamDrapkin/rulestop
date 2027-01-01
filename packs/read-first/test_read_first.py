"""The Read first pack. Every file and project here is made up."""
import json, os, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base, S


class ReadFirst(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "read-first", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for folder in ("docs", "src", "notes"):
            os.makedirs(os.path.join(self.p, folder))
        self.put("docs/style.md", "Use tabs.\n")
        self.put("src/a.py", "x = 1\n")

    def files(self, *entries):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        d = json.loads(self.get(path))
        d["read-first"]["files"] = list(entries)
        self.put(path, json.dumps(d))

    def call(self, tool, ti, session="s1", **more):
        return self.run_py("guard.py", stdin=json.dumps(dict(
            {"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p, "tool_name": tool, "tool_input": ti}, **more)))

    def edit(self, path="src/a.py", **more):
        return self.call("Edit", {"file_path": os.path.join(self.p, path), "old_string": "x", "new_string": "y"}, **more)

    def read(self, path="docs/style.md", **more):
        return self.call("Read", {"file_path": os.path.join(self.p, path)}, **more)

    STYLE = {"read": "docs/style.md", "paths": ["src/"]}

    def test_empty_at_the_start(self):
        self.assertAllowed(self.edit())
        self.assertAllowed(self.bash("sed -i s/x/y/ src/a.py"))

    def test_a_change_waits_for_the_read(self):
        self.files(self.STYLE)
        for tool, ti in (("Edit", {"file_path": os.path.join(self.p, "src/a.py"), "old_string": "x", "new_string": "y"}),
                         ("Write", {"file_path": os.path.join(self.p, "src/new.py"), "content": "1"})):
            self.assertRefused(self.call(tool, ti), "docs/style.md")
        for cmd in ("sed -i s/x/y/ src/a.py", "echo 2 > src/a.py", "rm src/a.py", "cp docs/style.md src/b.md",
                    "cat docs/style.md && echo 2 >> src/a.py"):
            self.assertRefused(self.bash(cmd), "read-first/not-read")

    def test_reading_opens_the_way_for_the_session(self):
        self.files(self.STYLE)
        self.assertAllowed(self.read())
        self.assertAllowed(self.edit())
        self.assertAllowed(self.bash("sed -i s/x/y/ src/a.py"))
        self.assertRefused(self.edit(session="other"), "docs/style.md")
        self.assertRefused(self.edit(agent_id="helper-1"), "docs/style.md")

    def test_reading_it_in_the_shell_counts(self):
        self.files(self.STYLE)
        self.assertAllowed(self.bash("cat docs/style.md"))
        self.assertAllowed(self.edit())

    def test_a_tool_can_be_named(self):
        self.files({"read": "docs/style.md", "tools": "^mcp__mail__"})
        self.assertRefused(self.call("mcp__mail__send_message", {"to": "a@example.com", "body": "Hi"}), "docs/style.md")
        self.assertAllowed(self.edit())
        self.read()
        self.assertAllowed(self.call("mcp__mail__send_message", {"to": "a@example.com", "body": "Hi"}))

    def test_a_missing_file_is_said_once_and_never_blocks(self):
        self.files({"read": "docs/gone.md", "paths": ["src/"]})
        first = self.edit()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("docs/gone.md", first.stdout)
        self.assertEqual(self.edit().stdout.strip(), "")

    def test_ordinary_work_passes(self):
        self.files(self.STYLE)
        lines = ["ls", "ls src", "cat src/a.py", "grep -rn x src", "git status", "git diff", "git log --oneline", "head src/a.py",
                 "wc -l src/a.py", "find . -name '*.py'", "python3 -V", "echo hello", "echo note > notes/n.txt",
                 "touch notes/t.txt", "mkdir notes/sub", "cp src/a.py notes/a.py", "rm notes/t.txt", "sed -n 1p src/a.py",
                 "cat src/a.py > notes/copy.py", "diff src/a.py notes/a.py", "pwd", "du -sh src", "echo src/a.py",
                 "git add -A", "git commit -m 'change src/a.py'"]
        stopped = [c for c in lines if self.bash(c).returncode]
        self.assertEqual(stopped, [])
        for tool, ti in (("Grep", {"pattern": "x", "path": "src"}), ("Read", {"file_path": os.path.join(self.p, "src/a.py")}),
                         ("Write", {"file_path": os.path.join(self.p, "notes/x.md"), "content": "1"}),
                         ("Edit", {"file_path": os.path.join(self.p, "docs/other.md"), "old_string": "a", "new_string": "b"})):
            self.assertAllowed(self.call(tool, ti))

    def test_the_named_file_is_not_changed_or_taken_away_unread(self):
        self.files(self.STYLE)
        for cmd in ("mv docs/style.md docs/old.md", "rm docs/style.md", "mv docs d2", "rm -r docs", "git rm docs/style.md",
                    "git mv docs/style.md docs/old.md", "echo x > docs/style.md",
                    "rm docs/*.md", "rm -r doc*", "mv docs/st?le.md notes/"):
            self.assertRefused(self.bash(cmd), "docs/style.md")
        self.assertRefused(self.call("Write", {"file_path": os.path.join(self.p, "docs/style.md"), "content": "1"}), "docs/style.md")
        self.assertAllowed(self.bash("cp notes.txt docs/new.md"))
        self.read()
        self.assertAllowed(self.bash("mv docs/style.md docs/old.md"))

    def test_a_path_written_another_way_still_covers(self):
        for paths in (["./src/"], [os.path.join(self.p, "src")], ["src/../src"], ["."], ["./src/*.py"]):
            self.files({"read": "docs/style.md", "paths": paths})
            with self.subTest(paths=paths):
                self.assertRefused(self.edit(), "docs/style.md")

    def test_a_path_that_covers_nothing_is_said(self):
        for i, path in enumerate(("srcc/", "/src/", "../elsewhere", "src/*.rs")):
            self.files({"read": "docs/style.md", "paths": [path]})
            with self.subTest(path=path):
                first = self.edit(session=str(i))
                self.assertIn("covers nothing", first.stdout)
                self.assertIn(path, first.stdout)
                self.assertEqual(self.edit(session=str(i)).stdout.strip(), "")

    def test_only_a_line_that_just_shows_the_file_counts(self):
        self.files(self.STYLE)
        for i, cmd in enumerate(("cat docs/style.md; git push --force origin main", "false && cat docs/style.md",
                                 "true || cat docs/style.md", "cat docs/style.md | wc -c", "x=$(cat docs/style.md)",
                                 "head -n 00 docs/style.md", "head --bytes 0 docs/style.md", "tail -n0 docs/style.md")):
            self.call("Bash", {"command": cmd}, session=str(i))
            with self.subTest(cmd=cmd):
                self.assertRefused(self.edit(session=str(i)), "docs/style.md")
        self.call("Read", {"file_path": os.path.join(self.p, "docs/style.md"), "offset": 999999, "limit": 1}, session="far")
        self.assertRefused(self.edit(session="far"), "docs/style.md")

    def test_plain_ways_of_showing_it_count(self):
        self.files(self.STYLE)
        self.put("README.md", "made up\n")
        for i, cmd in enumerate(("cat -n docs/style.md", "head -n 50 docs/style.md", "head -50 docs/style.md",
                                 "cd docs && cat style.md", "cat docs/style.md 2>/dev/null", "cat docs/st*.md",
                                 "cat README.md docs/style.md", "tail -n +1 docs/style.md")):
            self.call("Bash", {"command": cmd}, session=str(i))
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.edit(session=str(i)))

    def test_writes_through_an_output_option_are_seen(self):
        self.files(self.STYLE)
        for cmd in ("cp -t src/ notes/n.txt", "cp --target-directory=src notes/n.txt", "dd if=notes/n.txt of=src/a.py",
                    "sort -o src/a.py notes/n.txt", "curl -o src/a.py http://example.com/x",
                    "wget -O src/a.py http://example.com/x", "git rm src/a.py"):
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd), "read-first/not-read")

    def test_a_file_changed_since_is_read_again(self):
        self.files(self.STYLE)
        self.read()
        self.put("docs/style.md", "Use spaces.\n")
        self.assertRefused(self.edit(), "docs/style.md")
        self.read()
        self.assertAllowed(self.edit())

    def test_a_folder_named_as_the_file_is_said(self):
        self.files({"read": "docs", "paths": ["src/"]})
        self.assertIn("is a folder", self.edit().stdout)

    # the list the page shows is a right setting: nothing is reported, and a merge is not held for it
    RIGHT = ({"read": "docs/style.md", "paths": ["src/"]}, {"read": "docs/style.md", "paths": "src/"},
             {"read": "docs/style.md", "tools": "^mcp__.*send"}, {"read": "docs/style.md"})
    WRONG = ("docs/style.md", {}, {"read": ""}, {"read": 3}, {"paths": ["src/"]}, {"read": "docs/style.md", "path": ["src/"]},
             {"read": "docs/style.md", "paths": [1]}, {"read": "docs/style.md", "paths": {}}, {"read": "docs/style.md", "tools": "("})

    def problem(self):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import lib; print(lib.config_problem())"
        r = subprocess.run([sys.executable, "-B", "-c", code, S], cwd=self.p, env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_a_right_list_is_not_reported(self):
        for entry in self.RIGHT:
            self.files(entry)
            self.assertEqual(self.problem(), "", entry)
        self.files(*self.RIGHT)
        self.assertEqual(self.problem(), "")

    def test_a_wrong_entry_is_still_reported(self):
        for entry in self.WRONG:
            self.files(self.STYLE, entry)
            self.assertIn('"read-first" "files" is wrong', self.problem(), entry)
# rulestop: whole
