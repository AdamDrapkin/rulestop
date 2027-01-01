"""Disk care: when it cannot tell what is in use it removes nothing and says so."""
import contextlib, io, json, os, time, unittest
from unittest import mock

from test_keep import care, Made, WINDOWS, NOT_TOLD_THERE

NOT_TOLD = mock.patch.object(care, "in_use", side_effect=care.Cannot("made up for this test"))


class Terminal(io.StringIO):
    def isatty(self):
        return True


class Untold(Made):
    def said(self, *argv):
        out = io.StringIO()
        later = time.time() + 25 * 3600
        with contextlib.redirect_stdout(out), mock.patch.object(care.time, "time", lambda: later):
            care.main(list(argv))
        return out.getvalue()

    def test_it_lists_and_offers_no_command(self):
        done = self.copy("done")
        with NOT_TOLD:
            out = self.said()
        self.assertIn(done, out)
        self.assertIn("Cannot tell what is in use (made up for this test), so nothing can be removed", out)
        self.assertNotRegex(out, r" remove [0-9a-f]{10}")

    @unittest.skipIf(WINDOWS, NOT_TOLD_THERE + ", so no list is ever made with a command")
    def test_a_list_made_before_removes_nothing(self):
        self.run_py("setup.py", "--pack", "disk-care")
        done, old = self.copy("done"), self.left("session-1")
        code = self.said().split(" remove ")[-1].split()[0]
        env = mock.patch.dict(os.environ)
        with env, NOT_TOLD, mock.patch.object(care.sys, "stdin", Terminal()):
            os.environ.pop("CLAUDECODE", None)
            out = self.said("remove", code)
        self.assertIn("Cannot tell what is in use", out)
        self.assertTrue(os.path.isdir(done) and os.path.isdir(old), out)

    def test_no_names_from_the_system_is_not_an_empty_answer(self):
        nothing = mock.Mock(returncode=1, stdout="")
        with mock.patch.object(care.subprocess, "run", return_value=nothing):
            with self.assertRaises(care.Cannot):
                care.in_use()

    def test_windows_only_lists(self):
        done, old = self.copy("done"), self.left("session-1")
        with mock.patch.object(care.os, "name", "nt"):
            out = self.said()
            self.assertIn(done, out)
            self.assertNotIn(old, out)                          # the temp folder is not looked in there
            self.assertIn("nothing can be removed", out)
            self.assertNotRegex(out, r" remove [0-9a-f]{10}")
            with self.assertRaises(care.Cannot):
                care.in_use()
            self.assertEqual(care.temp_root(), "")


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
