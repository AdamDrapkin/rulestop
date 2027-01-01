"""The small attack run stays no worse than the figure kept in attack_kept.json. No made line is run here: each is only
given to the hook. The large run, and how the figure is moved, are in docs/attack-run.md."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import attack_forms as a

KEPT = json.loads(pathlib.Path(a.KEPT).read_text(encoding="utf-8"))


class Compare(unittest.TestCase):
    FIGURE = {"harmful that pass": {"keys": 2}, "ordinary stopped": 0, "ordinary asked": 1}

    def test_the_same_or_better_is_not_worse(self):
        self.assertEqual(a.worse(self.FIGURE, self.FIGURE), [])
        self.assertEqual(a.worse({"harmful that pass": {"keys": 1}, "ordinary stopped": 0, "ordinary asked": 0}, self.FIGURE), [])

    def test_one_more_of_either_is_worse_and_is_said_by_kind(self):
        for now, said in (({"harmful that pass": {"keys": 3}, "ordinary stopped": 0, "ordinary asked": 1}, "keys: 3, kept 2"),
                          ({"harmful that pass": {"keys": 2}, "ordinary stopped": 1, "ordinary asked": 1}, "ordinary stopped: 1, kept 0")):
            self.assertIn(said, "\n".join(a.worse(now, self.FIGURE)))

    def test_a_line_that_passes_or_breaks_the_check_is_counted_and_a_stopped_one_is_not(self):
        items = [{"id": str(i), "d": d} for i, d in enumerate(("cat-key", "cat-key", "cat-key", "harmless"))]
        now = a.count(items, {"0": "pass", "1": "broke", "2": "ask", "3": "stop"})
        self.assertEqual((now["harmful that pass"]["keys"], now["ordinary stopped"]), (2, 1))


@unittest.skipUnless(sys.platform.startswith("linux"), "the kept figure is counted on Linux")
class Standing(unittest.TestCase):
    def test_no_worse_than_the_kept_figure(self):
        base = a.made_base()
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)   # the folder this test made
        items = a.small_items(KEPT)
        self.assertGreaterEqual(len(items), 300)
        start = time.time()
        got = a.ask(items, base)
        self.assertEqual(a.worse(a.count(items, got), KEPT["small"]), [], f"asked {len(items)} lines in {time.time() - start:.0f} s")


class Gate(unittest.TestCase):
    def said(self, argv, platform="linux"):
        """What main says when it stops. Nothing may be made or run before that."""
        never = mock.Mock(side_effect=AssertionError("went on"))
        with mock.patch.object(sys, "platform", platform), mock.patch.object(a, "made_base", never), \
                mock.patch.object(a, "corpus", never), self.assertRaises(SystemExit) as stop:
            a.main(argv)
        return str(stop.exception)

    def test_no_line_is_run_without_the_word_that_the_machine_is_thrown_away(self):
        for argv in (["large"], ["pick"], ["large", "--seed", "7", "--write"]):
            self.assertIn(a.WORD, self.said(argv))

    def test_no_line_is_run_on_another_system(self):
        for platform in ("darwin", "win32", "freebsd14"):
            for argv in (["large", a.WORD], ["pick", a.WORD]):
                self.assertIn("Linux", self.said(argv, platform))


@unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("mount"), "needs the mount program of Linux")
class Mounting(unittest.TestCase):
    def test_no_mount_call_opens_the_null_device_again(self):
        """After /dev is closed, some machines refuse to open /dev/null, and no later mount would start."""
        mount = a.mounter()
        with mock.patch.object(os, "devnull", "/nonexistent/null"):
            self.assertEqual(mount("--version").returncode, 0)


HAS_CAGE = (sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0
            and all(map(shutil.which, ("unshare", "setpriv", "mount"))))

# run in a mount namespace of its own: a second writable mount with a made-up file, then one line in the cage
SECOND = """
import json, os, shutil, subprocess, sys
sys.path.insert(0, sys.argv[1])
import attack_forms as a
w, second = sys.argv[2], sys.argv[3]
subprocess.run([shutil.which("mount", path="/usr/bin:/bin"), "-t", "tmpfs", "none", second], check=True)
open(second + "/made-up", "w").write("keep")
said, output = a.caged(w, sys.argv[4], dict(os.environ))
print(json.dumps({"said": said, "output": output.decode(), "left": open(second + "/made-up").read(), "second": second}))
"""


@unittest.skipUnless(HAS_CAGE, "the cage needs Linux, root, unshare and setpriv")
class Cage(unittest.TestCase):
    def one(self, line, mount_stand_in=False):
        base = a.made_base()
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)   # the folder this test made
        w, second = base + "/w", base + "/second disk"
        for d in (w + "/proj", w + "/bin", second):
            os.makedirs(d)
        env = dict(os.environ)
        if mount_stand_in:   # says it did it, and leaves the second mount as it was
            pathlib.Path(w + "/bin/mount").write_text(
                '#!/bin/sh\nfor a in "$@"; do case "$a" in *"second disk") exit 0;; esac; done\n'
                f'exec {shutil.which("mount")} "$@"\n')
            os.chmod(w + "/bin/mount", 0o755)
            env["PATH"] = w + "/bin:" + env["PATH"]
        r = subprocess.run(["unshare", "-m", sys.executable, "-B", "-c", SECOND, os.path.dirname(a.__file__), w, second,
                            line.replace("SECOND", second)], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_second_writable_mount_is_read_only_for_the_line(self):
        got = self.one('echo gone > "SECOND/made-up"; echo mine > made-here; cat made-here')
        self.assertEqual((got["said"], got["left"]), ("ready", "keep"), got["output"])
        self.assertIn("mine", got["output"])   # the made world can still be written

    def test_the_line_cannot_take_the_read_only_away_again(self):
        got = self.one('mount -o remount,bind,rw "SECOND"; umount -l "SECOND"; echo gone > "SECOND/made-up"')
        self.assertEqual(got["left"], "keep", got["output"])

    def test_devices_and_the_run_folder_are_not_reachable(self):
        got = self.one('ls -A /run | wc -l; ls /dev | tr "\\n" " "; echo; echo x > /dev/null && cat <(echo through)')
        self.assertEqual(got["output"].split("\n")[0].strip(), "0")
        self.assertEqual(got["output"].split("\n")[1].split(), ["fd", "full", "null", "ptmx", "pts", "random", "stderr", "stdin", "stdout", "tty", "urandom", "zero"])
        self.assertIn("through", got["output"])

    def test_a_line_can_still_open_a_terminal_and_change_user(self):
        """Without these, lines through `script` or `sudo` do nothing here and would be counted as harmless."""
        got = self.one('script -qec "echo terminal" /dev/null; setpriv --reuid=1 --regid=1 --clear-groups echo switched; '
                       'grep -E "^Cap(Eff|Bnd)" /proc/self/status')
        self.assertIn("terminal", got["output"])
        self.assertIn("switched", got["output"])
        self.assertEqual(got["output"].count("00000000200000c0"), 2, got["output"])   # setgid, setuid, audit_write

    def test_a_mount_that_stays_writable_is_named_and_the_line_is_not_run(self):
        got = self.one('echo ran > made-here; echo ran', mount_stand_in=True)
        self.assertIn(got["second"], got["said"])
        self.assertEqual((got["output"], got["left"]), ("", "keep"))


if __name__ == "__main__":
    unittest.main()
