"""Disk care: more of what still points at a folder, and two ordinary words that do not."""
import os, shutil, subprocess, sys, unittest

from test_keep import Made, care, NOT_TOLD_THERE, WINDOWS
from test_mend2 import LINUX, WAIT


@unittest.skipIf(WINDOWS, NOT_TOLD_THERE)
class Further(Made):
    def run_from(self, cwd, *args, **env):
        p = subprocess.Popen([sys.executable, "-c", WAIT, *args], cwd=cwd, env=dict(os.environ, **env),
                             stdout=subprocess.PIPE)
        self.addCleanup(p.wait)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.kill)
        self.assertTrue(p.stdout.readline())

    def may_go(self, path):
        go, kept = self.look()
        self.assertIn(path, go, kept.get(path))

    def mounted(self, command, at):
        os.makedirs(at, exist_ok=True)
        if not LINUX or not shutil.which("mount") or self.sh(command).returncode:
            self.skipTest("this account cannot mount so")
        self.addCleanup(self.sh, 'umount "%s"' % at)

    def test_the_transcript_of_a_session_holds_its_folder(self):
        folder = self.left("0f8fad5b-d9cb-469f-a165-70867728950e")
        self.run_from(self.p, NOTE="/x/0f8fad5b-d9cb-469f-a165-70867728950e.jsonl")
        self.kept(folder, "program")

    def test_the_folder_above_mounted_elsewhere(self):
        folder = self.left("s-above", "data/orders.db")
        view = os.path.join(self.p, "view")
        self.mounted('mount --bind "%s" "%s"' % (os.path.dirname(folder), view), view)
        self.kept(folder, "folder above it is also mounted at")
        self.assertTrue(os.path.exists(os.path.join(view, "s-above", "data", "orders.db")))

    def test_a_folder_above_the_temp_folder_mounted_elsewhere_holds_nothing(self):
        folder = self.left("s-wide")
        view = os.path.join(self.p, "view")
        self.mounted('mount --bind "%s" "%s"' % (os.path.join(self.top, "tmp"), view), view)
        self.may_go(folder)

    def test_a_layer_of_an_overlay_mount(self):
        folder = self.left("s-layer", "low/a")
        view, up, work = (os.path.join(self.top, n) for n in ("merged", "up", "work"))
        os.makedirs(up)
        os.makedirs(work)
        self.mounted('mount -t overlay overlay -o "lowerdir=%s/low,upperdir=%s,workdir=%s" "%s"'
                     % (folder, up, work, view), view)
        self.kept(folder, "layer of the overlay mounted at")

    def test_a_disk_image_in_use(self):
        folder = self.left("s-image", "disk.img")
        image = os.path.join(folder, "disk.img")
        with open(image, "r+b") as f:
            f.truncate(4 * 1024 * 1024)
        view = os.path.join(self.top, "image")
        if not shutil.which("mkfs.ext4") or self.sh('mkfs.ext4 -q -F "%s"' % image).returncode:
            self.skipTest("no file system can be made here")
        self.mounted('mount -o loop "%s" "%s"' % (image, view), view)
        self.kept(folder, "disk image")

    @unittest.skipUnless(LINUX, "a program's folder is read from /proc")
    def test_a_relative_path_inside_one_line_of_shell(self):
        folder = self.left("s-sh", "data/x")
        self.run_from(os.path.dirname(folder), "while true; do cat s-sh/data/x; sleep 9; done")
        self.kept(folder, "program")

    @unittest.skipUnless(LINUX, "a program's folder is read from /proc")
    def test_a_relative_path_glued_to_an_option(self):
        a, b = self.left("s-gl", "lib/x.h"), self.left("s-inc", "x.h")
        self.run_from(os.path.dirname(a), "-Is-gl/lib", "-Is-inc")
        self.kept(a, "program")
        self.kept(b, "program")

    @unittest.skipUnless(LINUX, "a program's folder is read from /proc")
    def test_a_setting_that_holds_a_word_does_not_name_a_folder(self):
        lib, info = self.left("lib"), self.left("info")
        self.run_from(os.path.dirname(lib), MODE="lib", APP_LOG_LEVEL="info")
        self.may_go(lib)
        self.may_go(info)

    @unittest.skipUnless(LINUX, "a program's folder is read from /proc")
    def test_any_other_setting_still_names_it(self):
        a, b, c = self.left("lib"), self.left("data"), self.left("modedir")
        self.run_from(os.path.dirname(a), PYTHONPATH="lib", STORE="data", MODE="modedir/out.txt")
        for folder in (a, b, c):
            self.kept(folder, "program")

    @unittest.skipUnless(LINUX, "a program's folder is read from /proc")
    def test_ordinary_words_and_options_still_go(self):
        folders = [self.left(n) for n in ("today", "color", "vf", "s-note", "s-opt")]
        self.run_from(os.path.dirname(folders[0]), "echo work is done today", "--color=never", "-xvf",
                      "-s-opt-other/x", NOTE="see s-note tomorrow")
        for folder in folders:
            self.may_go(folder)


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
