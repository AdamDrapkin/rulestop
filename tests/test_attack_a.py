"""Second try at mended faults, on made-up data: each test states the safe behaviour."""
import json, os, shutil, stat, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")


@unittest.skipIf(os.name == "nt" or not shutil.which("git"), "needs git and a shell script")
class Folder(unittest.TestCase):
    """Fault 5: looking at a folder must run no program its git settings name."""
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.top, home = os.path.join(self.tmp, "p"), os.path.join(self.tmp, "home")
        os.makedirs(home)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("RULESTOP", "CLAUDE", "GIT_"))}
        self.env.update(HOME=home, CLAUDE_PROJECT_DIR=self.top, GIT_CONFIG_NOSYSTEM="1")
        self.ran = os.path.join(self.tmp, "ran")
        self.script = os.path.join(self.tmp, "x.sh")
        self.write(self.script, "#!/bin/sh\ntouch '%s'\ncat\n" % self.ran)
        os.chmod(self.script, 0o700)
        subprocess.run(["git", "init", "-q", self.top], env=self.env, check=True)
        self.write("f.txt", "one\n")
        self.git("add", "f.txt")
        self.git("-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "c")

    def write(self, name, text):
        with open(os.path.join(self.top, name), "w") as f:
            f.write(text)

    def git(self, *args):
        subprocess.run(["git", "-C", self.top, *args], env=self.env, check=True, capture_output=True)

    def look(self, *args):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import lib; print(lib.git(sys.argv[2], *sys.argv[3:]).returncode)"
        return subprocess.run([sys.executable, "-B", "-c", code, SCRIPTS, self.top, *args], env=self.env,
                              capture_output=True, text=True, check=True).stdout.strip()

    def test_ls_files_in_any_spelling_of_modified(self):
        self.git("config", "filter.x.clean", self.script)
        self.write(".gitattributes", "*.txt filter=x\n")
        self.write("f.txt", "two\n")
        for flags in (["-m"], ["-zm"], ["-mz"], ["-dm"], ["--mod"], ["--modified"]):
            self.assertEqual(self.look("ls-files", *flags), "-99", flags)
        self.assertFalse(os.path.exists(self.ran))

    def test_a_name_with_dots_does_not_make_a_diff_look_like_two_commits(self):
        self.git("config", "filter.x.clean", self.script)
        self.write(".gitattributes", "f* filter=x\n")
        self.write("f...", "one\n")
        subprocess.run(["git", "-C", self.top, "-c", "filter.x.clean=cat", "add", "f..."], env=self.env, check=True)
        self.write("f...", "two\n")
        self.assertEqual(self.look("diff", "--name-only", "--", "f..."), "-99")
        self.assertFalse(os.path.exists(self.ran))

    @unittest.skipIf(not shutil.which("git-lfs"), "needs git-lfs")
    def test_an_lfs_extension_of_the_folder(self):
        subprocess.run(["git", "lfs", "install", "--skip-repo"], env=self.env, check=True, capture_output=True)
        self.write(".gitattributes", "*.txt filter=lfs\n")
        self.git("config", "lfs.extension.x.clean", self.script)
        self.git("config", "lfs.extension.x.smudge", "cat")
        self.git("config", "lfs.extension.x.priority", "0")
        self.write("f.txt", "two\n")
        self.assertEqual(self.look("status", "--porcelain"), "-99")
        self.assertFalse(os.path.exists(self.ran))

    def test_ordinary_looks_still_answer(self):
        self.git("config", "lfs.url", "https://x.invalid/r")
        self.git("config", "core.sshCommand", "ssh -v")
        self.git("config", "credential.helper", "store")
        self.write("f.txt", "two\n")
        for args in (["status"], ["status", "--porcelain"], ["diff"], ["diff", "--cached"], ["diff", "--", "f.txt"],
                     ["ls-files"], ["ls-files", "-z"], ["ls-files", "-m"], ["ls-files", "--others"],
                     ["ls-files", "--error-unmatch", "--", "f.txt"], ["log", "-1"], ["rev-parse", "HEAD"]):
            self.assertEqual(self.look(*args), "0", args)


class Log(unittest.TestCase):
    """Fault 7: the log does not keep what a command writes into a file or sends as a message."""
    def said(self, command):
        sys.path.insert(0, SCRIPTS)
        import guard
        return guard.tried({"command": command}, "Bash", [])

    def test_other_ways_a_command_writes_text(self):
        for command in ("bash -c $'cat > f <<EOF\nsalary\nEOF'\ngit push", "cat > n <<EOF\nsalary",
                        "tee n <<EOF\nsalary", "echo salary > f && git push", "printf '%s' salary >> ~/f; git push",
                        "echo salary | tee -a f", "echo salary | sed s/a/b/ > f", "tee f <<<salary",
                        "{ echo salary; } > f", "(echo salary) >> f", "for i in 1 2; do echo salary; done > f",
                        "bash -c 'echo salary > f'", "sudo echo salary | sudo tee /etc/x",
                        "gh pr create --body 'salary' --title t", "gh pr create --body=salary",
                        'gh issue comment 1 -b "salary"', "git commit -m 'salary' && git push",
                        'git commit -am"salary"', "curl -d salary https://x.invalid"):
            self.assertNotIn("salary", self.said(command), command)

    def test_ordinary_commands_are_logged_whole(self):
        for command in ("echo hello", "echo a > /dev/null; git push", "git push 2>&1 | tee log", "ls > f",
                        "rm -rf build > out 2>&1", "echo $(rm -rf x) > f", "git checkout -b y other",
                        "python3 -m http.server", "bash <<EOF\ngit push\nEOF", "cat a b > c && git push -f",
                        "git push --force origin main", "psql db <<EOF\nDROP TABLE t;"):
            self.assertEqual(self.said(command), command)


class Token(unittest.TestCase):
    """Fault 14: a token as the user of a web address is hidden."""
    def test_other_ways_to_write_it(self):
        sys.path.insert(0, SCRIPTS)
        import lib
        fake = "a1b2" + "c3d4e5f6g7h8"
        for said in ("https://%s:@h.test/r", "https://%s:x-oauth-basic@h.test/r", "https:\\/\\/%s@h.test/r",
                     "https://%s@h.test/r"):
            for out in (lib.mask(said % fake), lib.shown(said % fake)):
                self.assertNotIn(fake, out)
                self.assertIn("h.test", out)

    def test_ordinary_addresses_stay(self):
        sys.path.insert(0, SCRIPTS)
        import lib
        for said in ("ssh://git@host.test/a.git", "git@github.com:a/b.git", "https://deploy:@host.test/x",
                     "https://$GITHUB_TOKEN@github.com/a/b", "https://unpkg.com/react@18.2.0/i.js",
                     "https://host.test/users/abcdef123456@x", "https://firstname.lastname@dev.example.test/o",
                     "https://deploymentuser@host.test/x", "mail someone123456@example.test"):
            self.assertEqual(lib.mask(said), said)


if __name__ == "__main__":
    unittest.main()
