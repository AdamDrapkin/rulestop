"""Disk care: what a program or a mount names is read as the folder it means, not as letters."""
import os, shutil, socket, subprocess, sys, unittest
from unittest import mock

from test_keep import Made, care, NOT_TOLD_THERE, WINDOWS

WAIT = "import time; print(1, flush=True); time.sleep(60)"
BIND = ("import socket,time; s=socket.socket(socket.AF_UNIX); s.bind('s-sock/s.sock'); s.listen(); "
        "import os; os.chdir('.'); print(1, flush=True); time.sleep(60)")
LINUX = sys.platform.startswith("linux")


@unittest.skipIf(WINDOWS, NOT_TOLD_THERE)
class Meant(Made):
    def run_from(self, cwd, code=WAIT, **env):
        p = subprocess.Popen([sys.executable, "-c", code], cwd=cwd, env=dict(os.environ, **env), stdout=subprocess.PIPE)
        self.addCleanup(p.wait)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.kill)
        self.assertTrue(p.stdout.readline())

    def may_go(self, path):
        go, kept = self.look()
        self.assertIn(path, go, kept.get(path))

    def without_lsof(self):
        which, there = shutil.which, os.path.exists
        for p in (mock.patch.object(care.shutil, "which", lambda n: None if n == "lsof" else which(n)),
                  mock.patch.object(care.os.path, "exists", lambda p: p != "/usr/sbin/lsof" and there(p))):
            p.start()
            self.addCleanup(p.stop)

    def bound(self, folder):
        view = os.path.join(self.p, "view")
        os.makedirs(view)
        data = os.path.join(folder, "data")
        if not shutil.which("mount") or self.sh('mount --bind "%s" "%s"' % (data, view)).returncode:
            self.skipTest("this account cannot mount")
        self.addCleanup(self.sh, 'umount "%s"' % view)
        return view

    def test_a_folder_inside_that_is_mounted_elsewhere_is_kept(self):
        folder = self.left("s-shown", "data/orders.db")
        view = self.bound(folder)
        self.kept(folder, "also mounted at")
        self.assertTrue(os.path.exists(os.path.join(view, "orders.db")))

    def test_the_folder_itself_mounted_elsewhere_is_kept(self):
        folder = self.left("data", "data/orders.db")
        self.bound(os.path.dirname(folder) + "/data")
        self.kept(folder, "also mounted at")

    @unittest.skipUnless(LINUX, "a program's folder is read from /proc")
    def test_named_by_a_relative_path(self):
        folder = self.left("s-rel", "lib/m.py")
        self.run_from(os.path.dirname(folder), PYTHONPATH="s-rel/lib")
        self.kept(folder, "program")

    def test_named_with_a_double_slash(self):
        folder = self.left("s-slash", "lib/m.py")
        self.run_from(self.p, PYTHONPATH=os.path.dirname(folder) + "//s-slash/./lib")
        self.kept(folder, "program")

    @unittest.skipUnless(LINUX, "without lsof is for Linux")
    def test_a_servers_socket_without_lsof(self):
        folder = self.left("s-sock")
        self.run_from(os.path.dirname(folder), BIND.replace("os.chdir('.')", "os.getpid()"))
        self.without_lsof()
        self.kept(folder, "program")

    def test_sess_10_does_not_hold_sess_1(self):
        one, ten = self.left("sess-1"), self.left("sess-10")
        self.run_from(self.p, LOG=ten + "/out.txt")
        self.may_go(one)
        self.kept(ten, "program")

    def test_named_at_the_end_of_a_sentence_or_in_a_list_still_holds(self):
        a, b = self.left("sess-2"), self.left("sess-3")
        self.run_from(self.p, NOTE="work in %s." % a, DIRS=b + ":/usr/lib")
        self.kept(a, "program")
        self.kept(b, "program")

    # ordinary uses: these still may go
    def test_ordinary_old_folders_still_go(self):
        plain = self.left("s-old")
        dotted = self.left("s-doc", "a.txt")
        like = self.left("work")
        other = self.left("s-mounted-on-nothing", "data/x")
        self.run_from(self.p, PYTHONPATH="lib:src", MODE="work", OTHER=like + "-2/x:" + dotted + ".bak")
        for folder in (plain, dotted, like, other):
            self.may_go(folder)

    def test_ordinary_five_more(self):
        inner = self.left("s-selflink")
        os.symlink(os.path.join(inner, "out.txt"), os.path.join(inner, "again"))
        spaced, longer = self.left("s my notes"), self.left("s-fix")
        near = self.left("s-fix-2")
        self.run_from(near, PWDISH=".")                       # a program standing in its neighbour
        closed = self.left("s-nosock")
        away = os.path.join(self.top, "srv", "s-sock")
        os.makedirs(away)
        self.run_from(os.path.dirname(away), BIND.replace("os.chdir('.')", "os.getpid()"))
        copy = self.copy("fix")
        self.run_from(self.p, OTHER=copy + "-2")
        for folder in (inner, spaced, longer, closed, copy):
            self.may_go(folder)

    def test_ordinary_a_mount_of_something_else_holds_nothing(self):
        folder = self.left("s-free")
        away = self.write(os.path.join(self.top, "photos", "data", "p.jpg"))
        self.bound(os.path.dirname(os.path.dirname(away)))
        self.may_go(folder)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
