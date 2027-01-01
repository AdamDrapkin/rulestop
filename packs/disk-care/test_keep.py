"""Disk care: what is KEPT. Every copy and folder here is made up; nothing outside the made-up folder is judged."""
import importlib.util, os, shutil, subprocess, sys, time, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tests")]

from test_claims import Base

spec = importlib.util.spec_from_file_location("disk_care", os.path.join(HERE, "care.py"))
care = importlib.util.module_from_spec(spec)
spec.loader.exec_module(care)

LATER = 25 * 3600
WINDOWS = os.name == "nt"                # there the temp folder is not looked in, and programs are not told
NO_TEMP = "Claude Code's temp folder is not looked in on Windows: its place there is not known"
NOT_TOLD_THERE = "Windows does not say which folders programs are in"


class Made(Base):
    """A made-up project with work copies beside it, and a made-up temp folder of the agent tool."""

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.top, "home"))
        self.env.update(CLAUDE_CODE_TMPDIR=os.path.join(self.top, "tmp"), GIT_CONFIG_NOSYSTEM="1",
                        HOME=os.path.join(self.top, "home"))
        patch = mock.patch.dict(os.environ, {k: self.env[k] for k in
                                             ("CLAUDE_PROJECT_DIR", "CLAUDE_CODE_TMPDIR", "GIT_CONFIG_GLOBAL",
                                              "GIT_CONFIG_NOSYSTEM", "RULESTOP_MEMORY", "HOME")})
        patch.start()
        self.addCleanup(patch.stop)
        self.temp = care.temp_root()
        if WINDOWS:
            self.assertEqual(self.temp, "")
            self.temp = os.path.join(self.top, "tmp", "claude-0")          # made all the same, and never listed
        self.assertTrue(self.temp.startswith(self.top + os.sep), self.temp)
        os.makedirs(self.temp)
        self.put(".gitignore", ".rulestop/\nnode_modules/\n*.env\n")
        self.put("a.txt", "a\n")
        self.ok("git add -A && git commit -qm a && git commit -q --allow-empty -m b")

    def ok(self, cmd):
        r = self.sh(cmd)
        self.assertEqual(r.returncode, 0, cmd + r.stderr)
        return r.stdout

    def copy(self, name, at="HEAD~1", extra=""):
        path = os.path.join(self.top, "copies", name)
        self.ok('git worktree add -q %s "%s" %s' % (extra or "-b %s" % name, path, at))
        return path.replace("\\", "/") if WINDOWS else path             # as git, and so the list, writes it

    def write(self, path, body="x\n"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(body)
        return path

    def left(self, name, inner="out.txt"):
        folder = os.path.join(self.temp, "-made-up-project", name)
        self.write(os.path.join(folder, inner))
        return folder

    def look(self, later=LATER):
        go, kept = care.listing(now=time.time() + later)
        return [x["path"] for x in go], dict(kept)

    def kept(self, path, word, later=LATER):
        go, kept = self.look(later)
        self.assertNotIn(path, go)
        self.assertIn(word, kept.get(path, "(not said)"))


class Copies(Made):
    def test_a_joined_clean_copy_can_go(self):
        done = self.copy("done")
        self.assertIn(done, self.look()[0])
        self.assertNotIn(self.p, self.look()[0] + list(self.look()[1]))     # the project folder itself

    def test_unsaved_staged_hidden_and_ignored_files(self):
        new, staged, edited, hidden, private = [self.copy(n) for n in ("new", "staged", "edited", "hidden", "private")]
        self.write(os.path.join(new, "draft.txt"))
        self.write(os.path.join(staged, "s.txt"))
        self.ok('git -C "%s" add s.txt' % staged)
        self.write(os.path.join(edited, "a.txt"), "other\n")
        self.ok('git -C "%s" update-index --assume-unchanged a.txt' % hidden)
        self.write(os.path.join(private, "my.env"))
        for path in (new, staged, edited, hidden, private):
            with self.subTest(path):
                self.kept(path, "unsaved")

    def test_installed_packages_alone_do_not_hold_a_copy(self):
        done = self.copy("packages")
        self.write(os.path.join(done, "node_modules", "m", "i.js"))
        self.assertIn(done, self.look()[0])

    def test_stashed_unjoined_and_just_started(self):
        stashed, ahead, fresh_branch = self.copy("stashed"), self.copy("ahead"), self.copy("started", "HEAD")
        self.write(os.path.join(stashed, "a.txt"), "other\n")
        self.ok('git -C "%s" stash -q' % stashed)
        self.ok('git -C "%s" commit -q --allow-empty -m mine' % ahead)
        self.kept(stashed, "stash")
        self.kept(ahead, "not joined")
        self.kept(fresh_branch, "just started")

    def test_unpushed_when_the_project_has_a_remote(self):
        done = self.copy("local-only")
        self.ok('git remote add origin "%s"' % os.path.join(self.top, "nowhere.git"))
        self.kept(done, "no remote")

    def test_locked_detached_and_named_on_purpose(self):
        locked, loose = self.copy("locked"), self.copy("loose", extra="--detach")
        named = self.copy("old-backup")
        self.ok('git worktree lock "%s"' % locked)
        self.kept(locked, "locked")
        self.kept(loose, "detached")
        self.kept(named, "name")

    def test_changed_in_the_last_hour(self):
        done = self.copy("warm")
        self.kept(done, "last hour", later=60)

    @unittest.skipIf(WINDOWS, NOT_TOLD_THERE)
    def test_a_program_is_in_it(self):
        done = self.copy("busy")
        program = subprocess.Popen([sys.executable, "-c", "import time; print(1, flush=True); time.sleep(60)"],
                                   cwd=done, stdout=subprocess.PIPE)
        self.addCleanup(program.wait)
        self.addCleanup(program.kill)
        self.addCleanup(program.stdout.close)
        program.stdout.readline()
        self.kept(done, "program")

    @unittest.skipIf(os.name == "nt", "links need a right Windows does not give by default")
    def test_a_link_out_and_what_it_points_to(self):
        done = self.copy("linked")
        outside = self.write(os.path.join(self.top, "mine", "thesis.txt"))
        os.makedirs(os.path.join(done, "node_modules"))
        os.symlink(os.path.dirname(outside), os.path.join(done, "node_modules", "mine"))
        self.kept(done, "link")


@unittest.skipIf(WINDOWS, NO_TEMP)
class Leftovers(Made):
    def test_an_old_unused_one_can_go_and_a_fresh_one_stays(self):
        old = self.left("session-1")
        self.assertIn(old, self.look()[0])
        self.kept(old, "24 hours", later=23 * 3600)
        self.assertNotIn(os.path.dirname(old), self.look()[0])

    def test_a_fresh_file_that_carries_an_old_date(self):
        folder = self.left("session-7")
        week = time.time() - 7 * 24 * 3600
        os.utime(os.path.join(folder, "out.txt"), (week, week))      # as "cp -p" or unpacking leaves it
        os.utime(folder, (week, week))
        self.kept(folder, "24 hours", later=60)

    def test_an_open_session_that_has_been_quiet_for_a_day(self):
        name = "379e1561-acbf-4e19-83ff-05e14606fe2f"
        folder = self.left(name)
        with mock.patch.object(care, "in_use", lambda: (set(), "claude --resume " + name)):
            self.kept(folder, "program")

    def test_names_project_copies_and_another_users(self):
        named = self.left("session-2", "scratchpad/uncommitted.patch")
        repo = self.left("session-3", "work/x.txt")
        self.ok('git init -q "%s"' % os.path.join(repo, "work"))
        self.kept(named, "name")
        self.kept(repo, "project copy")
        theirs = self.left("session-4")
        other = (os.getuid() if os.name != "nt" else 0) + 1
        with mock.patch.object(care, "uid", lambda: other), mock.patch.object(care, "temp_root", lambda: self.temp):
            self.kept(theirs, "another user")

    @unittest.skipIf(os.name == "nt", "links need a right Windows does not give by default")
    def test_links_are_never_followed(self):
        outside = self.write(os.path.join(self.top, "mine", "thesis.txt"))
        itself = os.path.join(self.temp, "-made-up-project", "a-link")
        os.makedirs(os.path.dirname(itself))
        os.symlink(os.path.dirname(outside), itself)
        holding = self.left("session-5")
        os.symlink(os.path.dirname(outside), os.path.join(holding, "mine"))
        self.kept(itself, "link")
        self.kept(holding, "link")

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "nothing is unreadable there")
    def test_what_cannot_be_read(self):
        folder = self.left("session-6", "shut/x")
        shut = os.path.join(folder, "shut")
        os.chmod(shut, 0)
        self.addCleanup(os.chmod, shut, 0o700)
        self.kept(folder, "cannot be read")


@unittest.skipIf(WINDOWS, NO_TEMP)
class PointedAt(Made):
    """What something outside a folder still points to is kept, and what points there is named."""

    def program(self, args, **how):
        p = subprocess.Popen(args, stdout=subprocess.PIPE, **how)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        self.addCleanup(p.stdout.close)
        p.stdout.readline()

    def test_links_from_the_project_a_work_copy_and_home(self):
        home = os.path.join(self.top, "home")        # the made-up one
        work = self.copy("mine")
        self.write(os.path.join(work, "draft.txt"))
        for name, at in (("s-project", os.path.join(self.p, "results")), ("s-copy", os.path.join(work, ".venv")),
                         ("s-home", os.path.join(home, "notes.md")), ("s-deeper", os.path.join(home, "code", "app", "data"))):
            with self.subTest(name):
                folder = self.left(name)
                os.makedirs(os.path.dirname(at), exist_ok=True)
                os.symlink(os.path.join(folder, "out.txt"), at)
                self.kept(folder, at)

    def test_a_link_from_another_temp_folder_and_one_into_a_work_copy(self):
        aimed, holding, done = self.left("s-aimed"), self.left("s-holding"), self.copy("done")
        os.symlink(aimed, os.path.join(holding, "see"))
        os.symlink(os.path.join(done, "a.txt"), os.path.join(self.p, "see"))
        self.kept(aimed, "points into it")
        self.kept(done, "points into it")

    def test_a_link_inside_a_folder_to_itself_holds_nothing_back(self):
        folder = self.left("s-own")
        os.symlink("out.txt", os.path.join(folder, "again"))
        self.assertIn(folder, self.look()[0])

    def test_a_project_that_cannot_be_read_through(self):
        self.left("s-1")
        shut, real = os.path.join(self.p, "shut"), os.scandir
        os.makedirs(shut)

        def scandir(at="."):
            if os.fspath(at) == shut:
                raise PermissionError(13, "made up for this test", shut)
            return real(at)
        untold = []
        with mock.patch.object(os, "scandir", scandir):
            care.listing(now=time.time() + LATER, untold=untold)
        self.assertIn(shut, " ".join(untold))

    def test_something_mounted_inside(self):
        folder, outside = self.left("s-mount"), self.write(os.path.join(self.top, "photos", "p.jpg"))
        at = os.path.join(folder, "m n t")
        os.makedirs(at)
        if not shutil.which("mount") or self.sh('mount --bind "%s" "%s"' % (os.path.dirname(outside), at)).returncode:
            self.skipTest("this account cannot mount")
        self.addCleanup(self.sh, 'umount "%s"' % at)
        self.kept(folder, "mounted")

    def test_named_only_in_a_programs_environment(self):
        folder = self.left("s-env", "lib/m.py")
        self.program([sys.executable, "-c", "import time; print(1, flush=True); time.sleep(60)"],
                     env=dict(os.environ, PYTHONPATH=os.path.join(folder, "lib")))
        self.kept(folder, "program")

    @unittest.skipUnless(sys.platform.startswith("linux"), "the way without lsof is for Linux")
    def test_without_lsof_a_program_run_from_the_folder(self):
        folder = self.left("s-bin")
        binary = os.path.join(folder, "bin", "made-up-tool")
        os.makedirs(os.path.dirname(binary))
        shutil.copy(shutil.which("cat"), binary)
        os.chmod(binary, 0o755)
        # its name alone on the command line, the same environment, another folder: only what it runs says where
        p = subprocess.Popen(["made-up-tool"], executable=binary, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(p.wait)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.stdin.close)
        self.addCleanup(p.kill)
        p.stdin.write(b"x\n")
        p.stdin.flush()
        p.stdout.readline()
        which, there = shutil.which, os.path.exists
        with mock.patch.object(care.shutil, "which", lambda n: None if n == "lsof" else which(n)), \
                mock.patch.object(care.os.path, "exists", lambda p: p != "/usr/sbin/lsof" and there(p)):
            self.kept(folder, "program")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
