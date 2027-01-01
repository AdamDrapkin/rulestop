"""ports.py: before the person's own test command, a server that already holds a port they listed is named.
It never stops one. The one server here is this test's own."""
import os, shutil, socket, subprocess, sys, unittest
from unittest import mock

from test_claims import ROOT, Base

sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ports  # noqa: E402

SERVER = ("import socket, sys\ns = socket.socket()\ns.bind(('127.0.0.1', 0))\ns.listen()\n"
          "print(s.getsockname()[1], flush=True)\nsys.stdin.read()\n")


class Ports(Base):
    def server(self):
        where = os.path.join(self.top, "othersite")
        os.mkdir(where)
        p = subprocess.Popen([sys.executable, "-c", SERVER], cwd=where, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             text=True)

        def end():                                  # our own, by its handle: closing its input ends it
            p.stdin.close()
            p.wait(timeout=20)
            p.stdout.close()
        self.addCleanup(end)
        return p, int(p.stdout.readline()), where

    def free(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def test_names_the_holder_and_leaves_it_running(self):
        p, port, where = self.server()
        r = self.run_py("ports.py", str(port))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Port %d is held" % port, r.stdout)
        if os.name != "nt" and (shutil.which("lsof") or os.path.isdir("/proc/self/fd")):
            self.assertRegex(r.stdout, r"(?i)python[\w.]*, process %d" % p.pid)
            self.assertIn(where, r.stdout)
        self.assertIn("stops nothing", r.stdout)
        self.assertIsNone(p.poll())

    def test_free_ports_let_the_test_command_run(self):
        r = self.sh('"%s" "%s" %d && echo tests ran' % (
            sys.executable.replace("\\", "/"), os.path.join(ROOT, "scripts", "ports.py").replace("\\", "/"), self.free()))
        self.assertIn("tests ran", r.stdout, r.stderr)
        self.assertIn("free", r.stdout)

    def test_a_holder_that_cannot_be_seen_is_said_so(self):
        _, port, _ = self.server()
        with mock.patch.object(ports, "holders", return_value=[]):
            self.assertEqual(ports.held(port), ["Port %d is held by a program that cannot be seen from here." % port])

    def test_no_port_or_a_wrong_one(self):
        for args, code in (((), 2), (("abc",), 2), (("0",), 2), (("70000",), 2), (("--help",), 0)):
            r = self.run_py("ports.py", *args)
            self.assertEqual(r.returncode, code, args)
            self.assertIn("ports.py", r.stdout)

    def test_the_program_has_no_way_to_stop_one(self):
        with open(os.path.join(ROOT, "scripts", "ports.py"), encoding="utf-8") as f:
            source = f.read()
        for word in ("os.kill", "taskkill", "terminate(", ".kill(", "signal"):
            self.assertNotIn(word, source)


class Windows(unittest.TestCase):
    def test_reads_netstat_and_tasklist(self):
        said = {"netstat": "  TCP    0.0.0.0:3000    0.0.0.0:0    LISTENING    4321\n"
                           "  TCP    [::]:3000       [::]:0       LISTENING    4321\n"
                           "  TCP    127.0.0.1:30000 0.0.0.0:0    LISTENING    9\n",
                "tasklist": '"node.exe","4321","Console","1","50,000 K"\n'}
        with mock.patch.object(ports, "out", side_effect=lambda cmd: said[cmd[0]]):
            self.assertEqual(ports.windows(3000), [(4321, "node.exe", "")])


if __name__ == "__main__":
    unittest.main()
