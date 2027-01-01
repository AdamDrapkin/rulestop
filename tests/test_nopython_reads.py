"""With Python down, a file with the name of a private key is not read. The shell line judges by name."""
import json, os, subprocess, unittest

from test_claims import BASH, ROOT, Base

ORDINARY = [("Read", {"file_path": p}) for p in (
    "notes.md", "src/app.py", "README.md", "keys.md", "src/keyboard.js", "id_rsa.pub", "/Users/me/.ssh/id_ed25519.pub",
    "docs/private-keys.md", "package.json", "key.py", "monkey.ts", "src/pem.go", ".gitignore", "tsconfig.json",
    "a/b/c.txt", "environment.md", "data.csv", "Makefile")]
ORDINARY += [("Grep", ti) for ti in ({"pattern": "def "}, {"pattern": "PRIVATE KEY", "path": "src"},
    {"pattern": "a\"b", "path": "src/m.py"}, {"pattern": "key", "glob": "*.py"}, {"pattern": "\\.pem", "path": "docs"})]


@unittest.skipIf(os.name == "nt", "the shell line is run by sh")
class Reads(Base):
    def ask(self, tool, ti):
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti}
        return subprocess.run([BASH, os.path.join(ROOT, "hooks", "nopython.sh")], cwd=self.p, env=self.env,
                              input=json.dumps(d), capture_output=True, text=True, timeout=30)

    def test_a_private_key_is_not_read_by_name(self):
        for tool, ti in [("Read", {"file_path": p}) for p in ("id_rsa", "/Users/me/.ssh/id_ed25519", "k/server.pem",
                          "deploy.key", "c/cert.p12", "x.pfx", "putty.ppk", "/Users/me/.netrc",
                          "/Users/me/.git-credentials", "/Users/me/.aws/credentials", "K/SERVER.PEM")] + [
                         ("Read", {}), ("Grep", {"pattern": "x", "path": "k/server.pem"}),
                         ("Grep", {"pattern": "x", "path": "/Users/me/.ssh"}), ("Grep", {"pattern": "x", "glob": "*.pem"})]:
            with self.subTest((tool, ti)):
                r = self.ask(tool, ti)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_ordinary_reads_pass(self):
        stopped = [(t, ti) for t, ti in ORDINARY if self.ask(t, ti).returncode]
        self.assertEqual(stopped, [])

    def through_the_hook(self, tool, ti, python=False):
        folder = os.path.join(self.top, "bin")
        os.makedirs(folder, exist_ok=True)
        os.makedirs(os.path.join(self.p, ".rulestop"), exist_ok=True)
        self.put(".rulestop/packs.json", '{"safety": {}}')
        for name in ("python3", "python"):
            with open(os.path.join(folder, name), "w") as f:
                f.write("#!/bin/sh\nexit 49\n")
            os.chmod(os.path.join(folder, name), 0o755)
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            found = json.load(f)["hooks"]["PreToolUse"]
        line = next(e for e in found if e["matcher"] == tool)["hooks"][0]["command"]
        d = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": tool, "tool_input": ti}
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT, CLAUDE_PROJECT_DIR=self.p)
        if not python:
            env["PATH"] = folder + os.pathsep + self.env["PATH"]
        return subprocess.run([BASH, "-c", line], cwd=self.p, env=env, input=json.dumps(d), capture_output=True,
                              text=True, timeout=30)

    def test_the_read_and_grep_hook_lines_hold_a_key_with_python_down(self):
        for tool, ti in (("Read", {"file_path": os.path.join(self.p, "id_rsa")}), ("Read", {"file_path": "k/server.pem"}),
                         ("Grep", {"pattern": "x", "path": "deploy.key"}), ("Grep", {"pattern": "x", "glob": "*.pem"})):
            with self.subTest((tool, ti)):
                r = self.through_the_hook(tool, ti)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("claude plugin disable", r.stderr)

    def test_ordinary_reads_pass_the_hook_lines(self):
        for tool, ti in ORDINARY:
            with self.subTest((tool, ti)):
                r = self.through_the_hook(tool, ti)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with self.subTest("python there"):
            r = self.through_the_hook("Read", {"file_path": os.path.join(self.p, "notes.md")}, python=True)
            self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_a_public_certificate_passes(self):
        cert = os.path.join(self.p, "server.pem")
        self.put("server.pem", "-----BEGIN CERTIFICATE-----\nbWFkZSB1cA==\n-----END CERTIFICATE-----\n")
        for tool, ti in (("Read", {"file_path": cert}), ("Grep", {"pattern": "x", "path": cert})):
            self.assertEqual(self.ask(tool, ti).returncode, 0, tool)
        self.put("server.pem", "-----BEGIN %s-----\nbWFkZSB1cA==\n" % ("PRIVATE" + " KEY"), mode="a")
        self.assertEqual(self.ask("Read", {"file_path": cert}).returncode, 2, "a key after the certificate")


if __name__ == "__main__":
    unittest.main()
