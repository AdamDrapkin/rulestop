"""connect.py and setup.py with no person there: they ask nothing, say what they did and end. All made up."""
import os, select, subprocess, sys, time, unittest

from test_claims import Base, S

LONG = 200          # seconds: far past any slow start; only a program that never ends reaches it


@unittest.skipIf(os.name == "nt", "needs a Unix way to start a program with its input closed")
class NoPerson(Base):
    setup_rules = False

    def start(self, script, *args, **stdin):
        env = {k: v for k, v in self.env.items() if k not in ("CLAUDECODE", "GEMINI_CLI")}
        env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")
        return subprocess.run([sys.executable, "-B", os.path.join(S, script)] + list(args), cwd=self.p, env=env,
                              capture_output=True, text=True, timeout=LONG, **stdin)

    def check(self, r):
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("What do your agents do here?", r.stdout)

    def test_input_closed(self):
        for script, args in (("connect.py", ("codex",)), ("connect.py", ("codex", "--remove")),
                             ("setup.py", ()), ("setup.py", ("--pack", "safety"))):
            with self.subTest(script=script, args=args):
                self.check(self.start(script, *args, preexec_fn=lambda: os.close(0)))

    def test_input_a_pipe_left_open(self):
        read, write = os.pipe()                 # nothing is written and nothing closed: a wait would never end
        try:
            self.check(self.start("connect.py", "codex", stdin=read))
        finally:
            os.close(read), os.close(write)

    def test_a_terminal_where_nobody_types(self):
        """An agent can hold a terminal and not say that it is one. The question must end by itself."""
        import pty
        env = {k: v for k, v in self.env.items() if k not in ("CLAUDECODE", "GEMINI_CLI")}
        env["CLAUDE_CONFIG_DIR"] = os.path.join(self.top, "userclaude")
        master, slave = pty.openpty()
        p = subprocess.Popen([sys.executable, "-B", os.path.join(S, "connect.py"), "codex"], cwd=self.p, env=env,
                             stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        said, end = b"", time.time() + LONG
        try:
            while time.time() < end:
                if select.select([master], [], [], 0.2)[0]:
                    try:
                        more = os.read(master, 4096)
                    except OSError:
                        more = b""
                    if not more:
                        break
                    said += more
                elif p.poll() is not None:
                    break
            self.assertEqual(p.wait(max(0.1, end - time.time())), 0, said)     # TimeoutExpired: it never ended
        finally:
            if p.poll() is None:
                p.kill()          # our own child only
                p.wait()
            os.close(master)
        self.assertIn(b"No answer in ", said)
        self.assertIn(b"No pack was switched on.", said)


if __name__ == "__main__":
    unittest.main()
