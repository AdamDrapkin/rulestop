"""CDPATH, "~+", "~-" and xargs inside a group: which folder a delete stands in. The commands are only asked of the
check; nothing here is run."""
import unittest

from test_claims import Base


class Words(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        self.sh("mkdir -p sub/old build/inner ../outside/old && echo x > ../outside/old/f && echo 1 > a && git add a && git commit -qm a")

    def stopped(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertRefused(self.bash(cmd))

    def passes(self, *commands):
        for cmd in commands:
            with self.subTest(cmd=cmd):
                self.assertAllowed(self.bash(cmd))

    def test_cdpath(self):
        self.stopped("CDPATH=.. cd outside && rm -rf old", "CDPATH=%s/.. cd outside && rm -rf old" % self.p,
                     "export CDPATH=..; cd outside && rm -rf old", "CDPATH=nowhere:..; cd outside; rm -rf old")
        self.passes("CDPATH=. cd build && rm -rf inner", "CDPATH=sub cd old && rm -rf ../old",
                    "CDPATH=.. cd ./build && rm -rf inner", "export CDPATH=..; cd build && rm -rf inner")

    def test_cdpath_ends_with_its_subshell_and_with_unset(self):
        self.sh("mkdir -p src ../else/src && echo x > app.py && git add app.py && git commit -qm b && echo y >> app.py")
        self.stopped("(CDPATH=../else); cd src; git checkout -- ../app.py",
                     "(export CDPATH=../else; true); cd src && git checkout -- ../app.py",
                     "CDPATH=../else; unset CDPATH; cd src; git checkout -- ../app.py",
                     "export CDPATH=..; unset -v CDPATH; cd outside; rm -rf ../build ../../outside/old")
        self.stopped("(export CDPATH=..; cd outside && rm -rf old)", "export CDPATH=..; (true); cd outside; rm -rf old")

    def test_the_tilde_signs(self):
        self.stopped("rm -rf ~+/../outside/old", "cd ..; cd -; rm -rf ~-/outside/old", "cd ~+/.. && rm -rf outside")
        self.passes("rm -rf ~+/build", "cd build; rm -rf ~-/build/inner", "cd build && rm -rf ~+/inner")

    def test_xargs_in_a_group(self):
        self.stopped("echo old | (cd ../outside && xargs rm -rf)",
                     "echo old | (cd .. && cd outside && xargs rm -r)")
        self.passes("echo inner | (cd build && xargs rm -rf)", "echo old | (cd sub && xargs rm -rf)")


if __name__ == "__main__":
    unittest.main()
