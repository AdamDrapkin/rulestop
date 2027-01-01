"""The files the person named to be kept current: sent back once when work changed and they did not."""
import json, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base


class Kept(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "handover", "--mode", "stop")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.put("PROGRESS.md", "start\n")
        self.put("notes.md", "start\n")
        self.put(".gitignore", "build/\n")
        self.sh("git add PROGRESS.md notes.md .gitignore && git commit -q -m base")
        for name in ("PROGRESS.md", "notes.md"):
            os.utime(os.path.join(self.p, name), (1_700_000_000,) * 2)
        self.name(["PROGRESS.md", "notes.md"])

    def name(self, files):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        d["handover"].update(kept_current=files, window_tokens=0)
        self.put(path, json.dumps(d))

    def act(self, tool, ti, session="s"):
        """One action of the session, as the hook sees it before it happens."""
        r = self.run_py("guard.py", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "cwd": self.p,
                                                      "tool_name": tool, "tool_input": ti}))
        self.assertEqual(r.returncode, 0, r.stderr)

    def edit(self, name, session="s"):
        """A file changed by the file tool."""
        ti = {"file_path": os.path.join(self.p, name), "old_string": "a", "new_string": "b"}
        self.act("Edit", ti, session)
        os.makedirs(os.path.dirname(ti["file_path"]), exist_ok=True)
        self.put(name, "changed\n")
        with open(os.path.join(self.top, session + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"message": {"content": [{"type": "tool_use", "id": "t", "name": "Edit", "input": ti}]}}) + "\n")

    def end(self, text="It is in place.", session="s", **more):
        d = dict({"hook_event_name": "Stop", "session_id": session, "cwd": self.p, "last_assistant_message": text,
                  "transcript_path": os.path.join(self.top, session + ".jsonl")}, **more)
        r = self.run_py("reply_check.py", stdin=json.dumps(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return out.get("reason", "") if out.get("decision") == "block" else ""

    def test_work_changed_and_no_named_file(self):
        self.edit("src/page.html")
        said = self.end()
        for word in ("handover/kept", "PROGRESS.md", "notes.md"):
            self.assertIn(word, said)
        self.assertEqual(self.end("Again.", stop_hook_active=True), "")
        self.edit("src/menu.html")
        self.assertEqual(self.end(), "")                        # once in a session

    def test_a_commit_of_work_counts(self):
        self.act("Bash", {"command": "git commit -m x"}, "c")
        self.put("a.py", "x\n")
        self.sh("git add a.py && git commit -q -m work")
        self.assertIn("handover/kept", self.end(session="c"))

    def test_off_unless_the_person_names_files(self):
        self.name([])
        self.edit("src/page.html")
        self.assertEqual(self.end(), "")

    def test_ordinary_answers_pass(self):
        """Each in a session of its own: (name, what happens in it, the answer, what else the tool says)."""
        def nothing(s):
            self.act("Bash", {"command": "ls"}, s)

        def files(*names):
            return lambda s: [self.edit(n, s) for n in names]

        def shell(command):
            def run(s):
                self.act("Bash", {"command": command}, s)
                self.sh(command)
            return run

        work = files("src/a.html")
        both = ("It is in place.", {})
        cases = [("no action at all", lambda s: None, *both), ("looked only", nothing, *both),
                 ("a read", lambda s: self.act("Read", {"file_path": os.path.join(self.p, "notes.md")}, s), *both),
                 ("one named file too", files("src/a.html", "PROGRESS.md"), *both),
                 ("the other named file", files("src/b.html", "notes.md"), *both),
                 ("only a named file", files("notes.md"), *both), ("named first", files("PROGRESS.md", "src/c.py"), *both),
                 ("a question ends it", work, "Which colour do you want?", {}),
                 ("a question ends a list", work, "Two ways.\\n\\nShall I take the first?", {}),
                 ("something still runs", work, "The build runs.", {"background_tasks": [{"id": "1"}]}),
                 ("outside the project", files("../scratch.txt"), *both), ("an ignored file", files("build/out.js"), *both),
                 ("two looks", nothing, "Read twice.", {}), ("the handover itself", files("HANDOVER.md"), *both),
                 ("a named handover", files("handovers/signs.md"), *both), ("the questions", files("QUESTIONS.md"), *both),
                 ("a named file by the shell", shell("echo more >> PROGRESS.md"), *both),
                 ("a shell command that writes nothing", shell("git status"), *both),
                 ("a helper", work, "It is in place.", {"hook_event_name": "SubagentStop"}),
                 ("already sent back", work, "It is in place.", {"stop_hook_active": True}),
                 ("a commit of a named file", shell("echo x >> notes.md && git commit -qm n notes.md"), *both)]
        stopped = []
        for k, (name, happens, text, more) in enumerate(cases):
            session = "o%d" % k
            os.utime(os.path.join(self.p, "PROGRESS.md"), (1_700_000_000,) * 2)
            os.utime(os.path.join(self.p, "notes.md"), (1_700_000_000,) * 2)
            happens(session)
            if self.end(text, session, **more):
                stopped.append(name)
        self.assertGreaterEqual(len(cases), 20)
        self.assertEqual(stopped, [])


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
