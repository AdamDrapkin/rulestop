"""The lock of the remembered copy goes with --forget, and still lets only one run write at a time."""
import os, subprocess, sys, unittest

from test_claims import Base, ROOT

# holds the lock again and again; "forget" also takes the lock file away, as setup.py --forget does
WORKER = """
import os, sys, time
sys.path.insert(0, sys.argv[1])
import lib
held = sys.argv[2]
for n in range(60):
    if sys.argv[3] == "forget":
        lib.forget()
        continue
    with lib.locked_record():
        try:
            os.close(os.open(held, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            sys.exit(3)
        time.sleep(0.001)
        os.remove(held)
"""

TAKE = """
import sys
sys.path.insert(0, sys.argv[1])
import lib
try:
    with lib.locked_record():
        print("taken")
except OSError:
    print("OSError")
"""


class GoneLock(Base):
    def memory(self):
        memory = os.path.join(self.top, "memory")
        self.env = dict(self.env, RULESTOP_MEMORY=memory)
        return memory

    def files(self, folder):
        return sorted(os.path.relpath(os.path.join(d, n), folder) for d, names_, names in os.walk(folder) for n in names + names_)

    def test_a_second_project_keeps_its_own_and_its_forget_leaves_nothing(self):
        memory = self.memory()
        other, first = os.path.join(self.top, "other"), self.p
        os.mkdir(other)
        for self.p in (first, other):
            self.env = dict(self.env, CLAUDE_PROJECT_DIR=self.p)
            self.assertEqual(self.run_py("setup.py", "--test-command", "npm test").returncode, 0)
        theirs = [n for n in os.listdir(memory) if n.endswith(".json")]
        self.assertEqual(len(theirs), 2)
        self.p, self.env = first, dict(self.env, CLAUDE_PROJECT_DIR=first)
        self.assertEqual(self.run_py("setup.py", "--forget").returncode, 0)
        self.assertEqual(len([n for n in os.listdir(memory) if n.endswith(".json")]), 1)
        self.p, self.env = other, dict(self.env, CLAUDE_PROJECT_DIR=other)
        self.assertEqual(self.run_py("setup.py", "--test-command", "make test").returncode, 0)
        self.assertEqual(self.run_py("setup.py", "--forget").returncode, 0)
        self.assertEqual([n for n in self.files(memory) if n.startswith("locks") or n.endswith(".json")], [])

    @unittest.skipIf(os.name == "nt", "Windows cannot remove a file another run holds open, so it stays there")
    def test_one_at_a_time_while_the_lock_file_is_taken_away(self):
        memory = self.memory()
        held = os.path.join(self.top, "held")
        runs = [subprocess.Popen([sys.executable, "-c", WORKER, os.path.join(ROOT, "scripts"), held, what], env=self.env, cwd=self.p)
                for what in ("write", "write", "write", "forget", "forget")]
        self.assertEqual([r.wait(timeout=120) for r in runs], [0, 0, 0, 0, 0])
        subprocess.run([sys.executable, "-c", WORKER, os.path.join(ROOT, "scripts"), held, "forget"], env=self.env, cwd=self.p, check=True)
        self.assertFalse(os.path.exists(os.path.join(memory, "locks")), self.files(memory))

    @unittest.skipIf(os.name == "nt", "making a link needs a right Windows does not give everyone")
    def test_a_link_that_leads_nowhere_ends_in_an_error_and_not_in_a_loop(self):
        nowhere = os.path.join(self.top, "gone", "away")
        for what, parts in (("the folder", ("locks",)), ("the file", ("locks", "record.lock"))):
            with self.subTest(what):
                memory = os.path.join(self.top, "memory " + what)
                os.makedirs(os.path.join(memory, *parts[:-1]))
                os.symlink(nowhere, os.path.join(memory, *parts))
                env = dict(self.env, RULESTOP_MEMORY=memory)
                r = subprocess.run([sys.executable, "-c", TAKE, os.path.join(ROOT, "scripts")], env=env, cwd=self.p,
                                   capture_output=True, text=True, timeout=30)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, "OSError"), r.stderr)


if __name__ == "__main__":
    unittest.main()
