"""The two ways the checks differ on Windows, tested as text so they run on every system.
The paths are data handed to the check; nothing is removed."""
import os, sys, tempfile, unittest

from test_claims import Base, S

sys.path.insert(0, S)
import prove, shell  # noqa: E402


class WindowsPaths(Base):
    def test_backslash_paths_are_read_as_paths(self):
        for cmd in ["rm -rf D:\\a\\repo\\project\\.rulestop", "echo x > C:\\work\\.claude\\settings.json",
                    "rm \"C:\\work\\.rulestop\\enforcement.json\""]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "protect")

    def test_settings_files_named_with_backslashes(self):
        for path in ["C:\\work\\.claude\\settings.json", "C:\\work\\.claude\\settings.local.json",
                     "C:\\work\\.rulestop\\checks.json"]:
            self.assertTrue(shell.guarded(path), path)
        self.assertFalse(shell.guarded("C:\\work\\src\\settings.json"))

    def test_git_bash_drive_paths(self):
        self.assertEqual(shell.drive("/d/a/repo", windows=True), "d:/a/repo")
        self.assertEqual(shell.drive("/d/a/repo", windows=False), "/d/a/repo")
        # git bash's /tmp is the person's temporary folder; elsewhere it is what it says
        self.assertEqual(shell.drive("/tmp/x", windows=True), tempfile.gettempdir() + "/x")
        self.assertEqual(shell.drive("/tmpx/x", windows=True), "/tmpx/x")
        self.assertEqual(shell.drive("/tmp/x", windows=False), "/tmp/x")

    def test_the_project_path_is_pointed_at_the_copy_however_it_is_written(self):
        folder, twin = "C:\\Users\\me\\project", "D:\\tmp\\copy"
        for written, pointed in [('py "C:/Users/me/project/check.py"', 'py "D:/tmp/copy/check.py"'),
                                 ('py "C:\\Users\\me\\project\\check.py"', 'py "D:\\tmp\\copy\\check.py"'),
                                 ('py "c:/users/me/Project/check.py"', 'py "D:/tmp/copy/check.py"'),
                                 ("set A=C:\\Users\\me\\project;C:/other", "set A=D:\\tmp\\copy;C:/other")]:
            self.assertEqual(prove.pointed(written, folder, twin, windows=True), pointed, written)
        # elsewhere a backslash is not a separator and the case of a name counts
        for written, pointed in [("py /a/project/check.py", "py /t/copy/check.py"), ("py /a/Project/x", "py /a/Project/x")]:
            self.assertEqual(prove.pointed(written, "/a/project", "/t/copy", windows=False), pointed, written)


if __name__ == "__main__":
    unittest.main()
