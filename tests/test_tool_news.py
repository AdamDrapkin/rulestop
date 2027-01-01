"""news.py: a connected tool on this computer newer than the version Rulestop was tried with. Offline unless asked.
Every answer here is made up: no tool is run and nothing is looked up."""
import contextlib, io, os, socket, sys, unittest
from unittest import mock

from test_claims import ROOT, Base

sys.path.insert(0, os.path.join(ROOT, "scripts"))
import news  # noqa: E402


class News(unittest.TestCase):
    def say(self, installed, *args, latest=None):
        asked, out = [], io.StringIO()

        def fetch(url):
            asked.append((url, out.getvalue()))
            return (latest or {}).get(url)
        with contextlib.redirect_stdout(out), \
                mock.patch.object(socket.socket, "connect", side_effect=AssertionError("went to the network")):
            code = news.main(list(args), installed=installed.get, fetch=fetch)
        return code, out.getvalue(), asked

    def test_the_versions_are_read_from_the_docs(self):
        tried = news.tried()
        for name in ("Claude Code", "Codex", "Cursor's old command line", "Copilot CLI", "OpenClaw", "OpenCode"):
            self.assertRegex(tried[name], r"^\d+\.\d+\.\d+$", name)
        self.assertNotEqual(tried["Grok Build"], tried["Cursor's old command line"])     # a row names one of them

    def test_a_version_only_read_or_asked_for_is_not_a_tried_one(self):
        docs = ("| Tool | Tried |\n| Codex | Yes (1.2.3) |\n| Grok Build | Read only (help of 9.9.9) |\n"
                "Codex 8.0.0 or later is needed. Codex 7.0.0 and later too.\n")
        with mock.patch.object(news, "docs", return_value=docs):
            self.assertEqual(news.tried(), {"Codex": "1.2.3"})

    def test_newer_same_and_older(self):
        tried = news.tried()
        code, said, asked = self.say({"codex": "99.0.0", "copilot": tried["Copilot CLI"], "claude": "0.0.1"})
        self.assertEqual((code, asked), (0, []))
        self.assertRegex(said, r"Codex: 99\.0\.0 here, newer than %s" % tried["Codex"])
        self.assertRegex(said, r"Copilot CLI: %s here, not newer" % tried["Copilot CLI"])
        self.assertRegex(said, r"Claude Code: 0\.0\.1 here, not newer")
        self.assertNotIn("Cursor", said)
        self.assertIn("Nothing was looked up", said)

    def test_no_version_to_compare_is_said(self):
        # made-up docs: the real ones now name a version for every tool
        with mock.patch.object(news, "docs", return_value="| Codex | Yes (1.2.3) |\n"):
            _, said, _ = self.say({"grok": "2.0.0", "codex": ""})
        self.assertRegex(said, r"Grok Build: 2\.0\.0 here; the docs name no version it was tried with")
        self.assertRegex(said, r"Codex: found here, but it did not say its version")

    def test_no_tool_here(self):
        code, said, asked = self.say({}, "--online")
        self.assertEqual((code, asked), (0, []))
        self.assertIn("No connected tool was found on this computer", said)

    def test_online_says_each_address_before_it_goes_there(self):
        url = "https://registry.npmjs.org/@openai/codex/latest"
        _, said, asked = self.say({"codex": "0.0.1", "agy": "1.0.0"}, "--online", latest={url: "99.1.0"})
        self.assertEqual([a[0] for a in asked], [url])
        self.assertIn(url, asked[0][1])                       # printed before the call
        self.assertRegex(said, r"newest published: 99\.1\.0")
        self.assertRegex(said, r"Antigravity.*no address is known")

    def test_online_that_fails_says_so(self):
        _, said, _ = self.say({"codex": "0.0.1"}, "--online")
        self.assertIn("could not be read", said)

    def test_help_and_unknown_option_run_nothing(self):
        for args, code in ((["--help"], 0), (["--onlin"], 2)):
            got, said, asked = self.say({"codex": "1.0.0"}, *args)
            self.assertEqual((got, asked), (code, []))
            self.assertIn("--online", said)


class Installed(Base):
    @unittest.skipIf(os.name == "nt", "a shell script stands in for the tool")
    def test_reads_the_version_and_never_runs_a_program_of_the_project(self):
        out = os.path.join(self.top, "bin")
        mine = os.path.join(self.p, "bin")
        for folder, name, version in ((out, "codex", "codex-cli 5.6.7"), (mine, "gemini", "8.8.8")):
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, name)
            with open(path, "w") as f:
                f.write('#!/bin/sh\necho "%s"\n' % version)
            os.chmod(path, 0o755)
        self.env["PATH"] = os.pathsep.join((mine, out, "/usr/bin", "/bin"))
        r = self.run_py("news.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Codex: 5.6.7 here", r.stdout)
        self.assertNotIn("8.8.8", r.stdout)


if __name__ == "__main__":
    unittest.main()
