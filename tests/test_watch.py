"""scripts/watch.py: a note when the session has done nothing for a while and tickets are left that wait for nobody."""
import json, os, subprocess, sys, time, unittest

from test_claims import ROOT, S, Base

NOTIFY = "import sys\nopen(sys.argv[1], 'a', encoding='utf-8').write(repr(sys.argv[2:]) + '\\n')\n"
TICKET = "Status: %s\nOwner: ann\nBlocked by: %s\nWaiting for: %s\n\n## Goal\nA sign.\n"


class Watch(Base):
    def setUp(self):
        super().setUp()
        r = self.run_py("setup.py", "--pack", "door")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.out = os.path.join(self.top, "told.txt")
        self.put(os.path.join(self.top, "notify.py"), NOTIFY)
        self.command()
        os.makedirs(os.path.join(self.p, "tickets"), exist_ok=True)
        self.ticket(1)
        self.did(3600)

    def command(self, approve=True, **values):
        path = os.path.join(self.p, ".rulestop", "packs.json")
        with open(path) as f:
            d = json.load(f)
        d["door"].update(dict({"command": '"%s" "%s" "%s"' % tuple(x.replace("\\", "/") for x in (
            sys.executable, os.path.join(self.top, "notify.py"), self.out))}, **values))
        self.put(path, json.dumps(d))
        if approve:
            self.approve()

    def ticket(self, n, status="claimed", blocked="none", waiting=""):
        self.put(os.path.join(self.p, "tickets", "%02d-sign.md" % n), TICKET % (status, blocked, waiting))

    def did(self, ago):
        """The plugin's own record: the last action so many seconds back."""
        path = os.path.join(self.p, ".rulestop", "state", "session-record.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.put(path, json.dumps({"t": int(time.time()) - ago, "tool": "claude-code", "session": "s", "name": "Read",
                                   "what": {}, "failed": False}) + "\n", "a")

    def once(self, *args):
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"}      # as a scheduler has it
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "watch.py"), "--once", "--project", self.p] + list(args),
                           cwd=self.top, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def told(self):
        if not os.path.exists(self.out):
            return []
        with open(self.out, encoding="utf-8") as f:
            return f.read().splitlines()

    def test_told_once_and_again_only_after_something_moved(self):
        self.once()
        self.once()
        self.assertEqual(len(self.told()), 1, self.told())
        self.assertIn("1 ticket", self.told()[0])
        self.did(2400)                       # it did something, then stood still again
        self.once()
        self.assertEqual(len(self.told()), 2)

    def test_quiet_when_nothing_is_wrong(self):
        def quiet(why):
            self.once()
            self.assertEqual(self.told(), [], why)
        for status, blocked, waiting in (("resolved", "none", ""), ("done", "none", ""), ("claimed", "none", "person"),
                                         ("open", "none", "person: a yes"), ("done by ann", "none", ""),
                                         ("closed", "none", ""), ("finished", "none", ""), ("claimed", "none", "the person")):
            self.ticket(1, status, blocked, waiting)
            quiet((status, waiting))
        self.ticket(1, waiting="person")
        self.ticket(2, "open", "1")
        quiet("blocked by one that waits for the person")
        os.remove(os.path.join(self.p, "tickets", "01-sign.md"))
        os.remove(os.path.join(self.p, "tickets", "02-sign.md"))
        quiet("no ticket")
        self.put(os.path.join(self.p, "tickets", "notes.md"), "Status: open\n")
        quiet("not a ticket")
        self.ticket(1)
        for ago in (0, 1, 60, 600, 1200, 1700, 1790):
            os.remove(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"))
            self.did(ago)
            quiet(ago)
        os.remove(os.path.join(self.p, ".rulestop", "state", "session-record.jsonl"))
        quiet("no record")

    def test_the_minutes_are_a_setting(self):
        self.command(idle_minutes=120)
        self.once()
        self.assertEqual(self.told(), [])
        self.command(idle_minutes=10)
        self.once()
        self.assertEqual(len(self.told()), 1)

    def test_no_command_and_no_yes(self):
        self.command(command="")
        self.assertIn("no command", self.once())
        self.command(approve=False, command='"%s" -c "1"' % sys.executable.replace("\\", "/"))
        self.assertIn("approve", self.once())
        self.assertEqual(self.told(), [])

    def test_the_door_pack_off_and_a_folder_not_set_up(self):
        self.run_py("setup.py", "--pack-off", "door")
        self.assertIn("off", self.once())
        other = os.path.join(self.top, "bare")
        os.mkdir(other)
        self.assertIn("not set up", self.once("--project", other))
        self.assertEqual(self.told(), [])

    def test_it_writes_only_its_own_note(self):
        def all_files():
            return {os.path.join(d, n): os.path.getsize(os.path.join(d, n)) for d, _, names in os.walk(self.p)
                    if ".git" not in d.split(os.sep) for n in names}
        was = all_files()
        self.once()
        changed = {os.path.basename(p) for p, size in all_files().items() if was.get(p) != size}
        self.assertLessEqual(changed, {"watch.json"})


if __name__ == "__main__":
    unittest.main()
