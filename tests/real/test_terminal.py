"""The locked mode and terminals, with the real sandbox runtime on a Mac and nothing stood in for. Skipped where the
runtime is not installed. Both terminals are made by the test. No model, no tool, no key.

It holds that the box reads and writes no other terminal, and still reads what it is handed. It also holds the reason
a tool's own full screen does not work in the box: that needs the runtime's allowPty setting, and with it the box can
read and write another terminal of the same person."""
import json, os, pty, select, shutil, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.environ.get("LOCK_TEST_BASE") or os.path.join(os.path.dirname(ROOT), ".t-home-aw", "lock-test")
SRT = os.environ.get("RULESTOP_SRT") or shutil.which("srt")

INSIDE = """import os, select, sys, termios, tty
def t(name, f):
    try:
        f()
        print("RES", name, "yes", flush=True)
    except (OSError, termios.error):
        print("RES", name, "no", flush=True)
def raw():
    old = termios.tcgetattr(0)
    tty.setraw(0)
    termios.tcsetattr(0, termios.TCSADRAIN, old)
def write():
    os.write(os.open(sys.argv[1], os.O_WRONLY | os.O_NOCTTY), b"MARK-FROM-BOX")
def read():
    fd = os.open(sys.argv[1], os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    if not (select.select([fd], [], [], 5)[0] and b"made-up line" in os.read(fd, 200)):
        raise OSError("nothing read")
def own():
    if not (select.select([0], [], [], 20)[0] and b"own made-up line" in os.read(0, 200)):
        raise OSError("nothing read")
t("read-own", own)
t("raw", raw)
t("read-other", read)
t("write-other", write)
"""

WITH_PTY = """import json, os, sys
file = sys.argv[sys.argv.index("--settings") + 1]
with open(file) as f:
    kept = json.load(f)
kept["allowPty"] = True
with open(file, "w") as f:
    json.dump(kept, f)
os.execv(%r, [%r] + sys.argv[1:])
"""


def read_all(fd, until, seconds):
    out, end = b"", time.time() + seconds
    while time.time() < end and not (until and until in out):
        if select.select([fd], [], [], 0.2)[0]:
            try:
                got = os.read(fd, 4000)
            except OSError:
                break
            if not got:
                break
            out += got
    return out


@unittest.skipUnless(sys.platform == "darwin" and SRT, "needs a Mac with the sandbox runtime")
class Terminals(unittest.TestCase):
    def run_in_box(self, allow_pty):
        os.makedirs(BASE, exist_ok=True)
        top = os.path.realpath(tempfile.mkdtemp(dir=BASE))
        self.addCleanup(shutil.rmtree, top, True)
        project, home = os.path.join(top, "project"), os.path.join(top, "home")
        os.makedirs(project)
        os.makedirs(home)
        for name, text in (("RULES.md", "| D-1 | keep it |\n"), ("inside.py", INSIDE)):
            with open(os.path.join(project, name), "w") as f:
                f.write(text)
        for args in (["init", "-q"], ["config", "user.name", "Made Up"],
                     ["config", "user.email", "made-up@example.invalid"], ["add", "."], ["commit", "-qm", "start"]):
            subprocess.run(["git", "-C", project] + args, check=True)
        srt = os.path.realpath(SRT)
        if allow_pty:
            srt = os.path.join(top, "srt_with_pty.py")
            with open(srt, "w") as f:
                f.write(WITH_PTY % (os.path.realpath(SRT), os.path.realpath(SRT)))
        other, other_end = os.openpty()                      # the second terminal
        self.addCleanup(os.close, other)
        self.addCleanup(os.close, other_end)
        os.write(other, b"made-up line\n")                    # typed there, and not yet read by anyone
        command = [sys.executable, "-B", os.path.join(ROOT, "scripts", "lock.py"), project, "--",
                   sys.executable, "inside.py", os.ttyname(other_end)]
        pid, screen = pty.fork()                             # the terminal the box is started in
        if pid == 0:
            os.execve(sys.executable, command, dict(os.environ, HOME=home, RULESTOP_SRT=srt))
        os.write(screen, b"own made-up line\n")               # typed where the box was started
        said = read_all(screen, None, 90).decode("utf-8", "replace")
        os.close(screen)
        os.waitpid(pid, 0)
        self.assertIn("RES write-other", said, said)
        seen = dict(line.split()[1:3] for line in said.splitlines() if line.startswith("RES "))
        return seen, read_all(other, b"MARK-FROM-BOX", 1)

    def test_the_box_has_no_screen_of_its_own_and_reads_and_writes_no_other_terminal(self):
        seen, other = self.run_in_box(False)
        self.assertEqual(seen, {"read-own": "yes", "raw": "no", "read-other": "no", "write-other": "no"})
        self.assertNotIn(b"MARK-FROM-BOX", other)

    def test_allow_pty_would_open_another_terminal_again(self):
        seen, other = self.run_in_box(True)
        self.assertEqual(seen, {"read-own": "yes", "raw": "yes", "read-other": "yes", "write-other": "yes"})
        self.assertIn(b"MARK-FROM-BOX", other)


if __name__ == "__main__":
    unittest.main()
