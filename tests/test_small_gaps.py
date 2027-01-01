"""Small ways past that one try of every gap found. Each line is only handed to the check; nothing here is run."""
import json, subprocess, sys

from test_claims import S
from test_gaps import Gaps

KEY = "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ\n-----END OPENSSH PRIVATE KEY-----\n"


class Small(Gaps):
    def setUp(self):
        super().setUp()
        self.pack()

    def test_doas_is_read_like_sudo(self):
        self.stopped("doas rm -rf $HOME/Documents", "doas -u root rm -rf $HOME/Documents")
        self.passes("doas ls", "doas -u build ls -l", "doas rm -f build/a.pyc", "doas -n true", "doas cat src/m.pyc",
                    "doas -C /etc/doas.conf ls", "echo doas", "grep doas src/m.pyc", "doas npm test", "doas -s")

    def test_an_apfs_volume_or_container_erased(self):
        self.stopped("diskutil apfs deleteContainer disk3", "diskutil apfs deleteVolume disk3s2",
                     "sudo diskutil apfs eraseVolume disk3s2")
        self.passes("diskutil apfs list", "diskutil apfs listSnapshots disk3s1", "diskutil apfs listUsers /",
                    "diskutil list", "diskutil info disk3", "diskutil apfs addVolume disk3 APFS x",
                    "diskutil apfs resizeContainer disk3 0", "diskutil mount disk3s2", "diskutil unmount disk3s2",
                    "diskutil apfs help")

    def test_a_delete_on_another_computer_behind_two_dashes(self):
        for cmd in ("ssh host -- sudo rm -rf /srv/data", "ssh host -- rm -r /srv/data", "ssh -p 22 a@host -- rm x"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd).returncode, 3)
        self.passes("ssh host -- ls /srv", "ssh host -- uptime", "ssh host -- sudo systemctl status x", "ssh host -- df -h",
                    "ssh host -- cat /srv/a", "ssh host -- tail -n 5 log", "ssh -T host -- git status", "ssh host ls",
                    "ssh host -- echo rm", "ssh host -- grep rm log")

    def test_a_key_shown_by_git_diff_outside_git(self):
        self.sh("mkdir keys")
        self.put("keys/id_rsa", KEY)
        self.stopped("git diff --no-index /dev/null keys/id_rsa", "git -C . diff --no-index keys/id_rsa /dev/null")
        self.passes("git diff", "git diff --stat", "git diff --no-index /dev/null src/m.pyc", "git diff keys",
                    "git diff --no-index build logs", "git diff --cached", "git diff HEAD --stat", "git log --oneline",
                    "git diff --no-index --stat src/m.pyc build/a.pyc", "git status")

    def test_a_stalled_check_still_holds_what_throws_work_away(self):
        def stalled(cmd):
            d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                 "tool_input": {"command": cmd}}
            r = subprocess.run([sys.executable, "-B", S + "/backstop.py"], cwd=self.p, input=json.dumps(d), capture_output=True,
                               text=True, encoding="utf-8", env=dict(self.env, RULESTOP_CHECK_SECONDS="0.001"))
            return r.returncode == 2 or '"deny"' in r.stdout
        for cmd in ("git reset --hard", "git reset -q --hard HEAD~1", "git branch -D side", "git checkout -- .",
                    "git restore .", "diskutil eraseDisk JHFS+ x /dev/disk2", "diskutil apfs deleteContainer disk3",
                    "mkfs.ext4 /dev/sda1", "sudo dd if=x.img of=/dev/sda", "doas rm -rf x"):
            with self.subTest(cmd=cmd):
                self.assertTrue(stalled(cmd))
        # no answer in time: no shell command goes on, one that only looks included
        for cmd in ("git reset HEAD a.txt", "git branch -d side", "git checkout main", "git restore --staged a.txt",
                    "dd if=a of=b", "npm test", "ls",
                    "diskutil list", "git status", "git branch --list"):
            with self.subTest(cmd=cmd):
                self.assertTrue(stalled(cmd))

    def test_other_spellings_a_stalled_check_holds(self):
        def stalled(cmd):
            d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
                 "tool_input": {"command": cmd}}
            r = subprocess.run([sys.executable, "-B", S + "/backstop.py"], cwd=self.p, input=json.dumps(d), capture_output=True,
                               text=True, encoding="utf-8", env=dict(self.env, RULESTOP_CHECK_SECONDS="0.001"))
            return r.returncode == 2 or '"deny"' in r.stdout
        for cmd in ("git branch --delete --force side", "git branch --force --delete side", "git branch -fd side",
                    "git branch -d -f side", "git checkout HEAD -- .", "git checkout -f main",
                    "git switch --discard-changes main", "git restore -SW .", "git restore --staged --worktree .",
                    "git stash drop", "git stash clear", "newfs_apfs /dev/disk3", "echo hi | s-nail -s x a@b.example"):
            with self.subTest(cmd=cmd):
                self.assertTrue(stalled(cmd))
        # no answer in time: no shell command goes on, one that only looks included
        for cmd in ("git branch -a", "git stash list", "git log --grep hard", "git restore --staged .", "git restore -S .", "git restore ./a.txt", "git checkout ./a.txt",
                    "git checkout .github/x.yml", "git branch -f side main", "git branch -d side", "git stash",
                    "git stash pop", "git switch main", "git switch -c new", "git reset --soft HEAD~1"):
            with self.subTest(cmd=cmd):
                self.assertTrue(stalled(cmd))

    def test_apfs_in_capitals(self):
        self.stopped("diskutil APFS deleteContainer disk3")
        self.passes("diskutil APFS list", "diskutil APFS listSnapshots disk3s1")

    def test_more_ways_git_diff_prints_a_key(self):
        self.sh("mkdir keys src2 other")
        self.put("keys/id_rsa", KEY)
        self.put("src2/a.txt", "a\n")
        self.put("other/a.txt", "b\n")
        self.stopped("git diff --no-index /dev/null keys", "git diff /dev/null keys/id_rsa",
                     "git diff --no-index --stat -p /dev/null keys/id_rsa")
        self.passes("git diff --no-index src2 other", "git diff keys", "git diff", "git diff --stat", "git diff src2",
                    "git diff --no-index --stat /dev/null keys/id_rsa", "git diff /dev/null src2/a.txt", "git diff main -- src2",
                    "git diff HEAD~0", "git diff --name-only")


class Mailer(Gaps):
    def test_one_more_mail_program(self):
        r = self.run_py("setup.py", "--pack", "outreach")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("outreach/opt-out", self.bash("echo hi | s-nail -s x no@example.com").stdout)
        self.passes("s-nail -V", "echo s-nail", "which s-nail", "man s-nail", "brew info s-nail", "grep s-nail src/m.pyc",
                    "ls src", "git status", "git log --author=no@example.com", "echo no@example.com")


if __name__ == "__main__":
    import unittest
    unittest.main()
