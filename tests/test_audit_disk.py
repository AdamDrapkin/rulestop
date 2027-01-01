"""Audit: what is written to disk and who can read it. Each test asserts the safe behaviour. Fake secrets only."""
import json, os, shutil, stat, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAKE = "Zq7Fake9Secret"


class AuditDisk(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.top, True)
        self.project = os.path.join(self.top, "p")
        os.makedirs(self.project)
        os.makedirs(os.path.join(self.top, "home"))
        self.env = dict(os.environ, HOME=os.path.join(self.top, "home"), CLAUDE_PROJECT_DIR=self.project,
                        CLAUDE_CONFIG_DIR=os.path.join(self.top, "home", ".claude"),
                        RULESTOP_MEMORY=os.path.join(self.top, "mem"), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run(["git", "init", "-q", "."], cwd=self.project, check=True)
        self.run_script("setup.py")

    def run_script(self, name, stdin=""):
        old = os.umask(0o022)
        try:
            return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", name)], cwd=self.project,
                                  env=self.env, input=stdin, capture_output=True, text=True, timeout=30, check=True)
        finally:
            os.umask(old)

    def refused(self, command):
        self.run_script("guard.py", json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                                "tool_input": {"command": command}, "session_id": "s", "cwd": "."}))
        folder = os.path.join(self.project, ".rulestop", "log")
        files = [os.path.join(folder, n) for n in os.listdir(folder)]
        with open(files[0], encoding="utf-8") as f:
            return files[0], f.read()

    def test_what_a_heredoc_writes_is_left_out_whatever_its_form(self):
        for command in ("cat > n <<EOF\nsalary\nEOF\ngit push", "cat > n <<-EOF\n\tsalary\n\tEOF\ngit push",
                        "cat > n <<'E-1'\nsalary\nE-1\ngit push", 'cat > n << "END OF"\nsalary\nEND OF\ngit push',
                        "cat <<\\EOF | tee n\nsalary\nEOF\ngit push", "cat <<A <<B > n\nsalary\nA\nsalary\nB\ngit push",
                        'bash -c "cat > f <<EOF\nsalary\nEOF"\ngit push', "ssh h 'cat > f <<EOF\nsalary\nEOF'\ngit push",
                        'bash -lc "cat > f <<\\"EOF\\"\nsalary\nEOF\ngit push"', 'cat > f <<E"OF"\nsalary\nEOF\ngit push',
                        "cat > f <<EOF\r\nsalary\r\nEOF\r\ngit push", "python3 gen.py <<EOF\nsalary\nEOF\ngit push",
                        "git commit -m \"$(cat <<'EOF'\nsalary\nEOF\n)\" && git push",
                        "bash <<A\ncat > n <<B\nsalary\nB\ngit push\nA", "bash deploy.sh <<EOF\nsalary\nEOF\ngit push",
                        "bash -c 'cat > n' <<EOF\nsalary\nEOF\ngit push", "cat > x.sh <<EOF; bash x.sh\nsalary\nEOF\ngit push",
                        "x=$(cat <<EOF\nsalary\nEOF)\ngit push"):
            kept = self.unwritten(command)
            self.assertIn("git push", kept, command)
            self.assertNotIn("salary", kept, command)

    def test_commands_that_write_nothing_by_heredoc_are_kept_whole(self):
        for command in ('grep "<<EOF" notes\ngit push', "grep '<<EOF' notes\ngit push", 'echo "a\n<<EOF"\ngit push',
                        "echo $((1<<n))\ngit push", "(( mask = 1<<n ))\ngit push", "echo $[1<<n]\ngit push",
                        "let x=1<<n\ngit push", "cat <<<word\ngit push", "ls # as in <<EOF\ngit push",
                        "echo \\<<EOF\ngit push", "git push origin main", "cat < in > out\ngit push",
                        "bash <<EOF\ngit push\nEOF", "sudo bash -s -- a <<'X'\ngit push\nX",
                        "cat <<EOF | sh\ngit push\nEOF", "ssh host <<EOF\ngit push\nEOF",
                        "cd a && sh 2>&1 <<EOF\ngit push\nEOF", "env A=1 /bin/zsh -e <<-EOF\n\tgit push\n\tEOF",
                        "sudo -u bob bash <<EOF\ngit push\nEOF", "cat <<EOF | sudo -u bob bash\ngit push\nEOF",
                        "cat <<EOF | ssh h\ngit push\nEOF", "psql db <<EOF\nDROP TABLE t;\nEOF",
                        "python3 - <<EOF\nprint()\nEOF", "git push\ncat > n <<EOF\nkept, never closed",
                        "cat > n <<EOF\nx\ngit push --force", 'bash -c "$(cat <<EOF\ngit push\nEOF\n)"'):
            self.assertEqual(self.unwritten(command), command)

    def unwritten(self, command):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import guard
        return guard.unwritten(command)

    def test_log_does_not_copy_what_a_heredoc_writes(self):
        _, log = self.refused("cat > n.txt <<EOF\nthe private salary line\nEOF\ngit push origin main")
        self.assertIn("git push", log)
        self.assertNotIn("private salary line", log)

    def test_a_long_token_as_the_user_of_an_address_is_hidden_and_names_are_not(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import lib, record
        address = "git clone https://%s@git.example.test/a/b" % FAKE
        for said in (lib.mask(address), lib.shown(address), record.clean(address)):
            self.assertNotIn(FAKE, said)
        for command in ("ssh://git@host.test/a.git", "git@github.com:a/b.git", "https://deploy@host.test/x",
                        "https://deploymentuser@host.test/x", "postgres://user1@db.test:5432/app",
                        "https://$GITHUB_TOKEN@github.com/a/b", "https://unpkg.com/react@18.2.0/index.js",
                        "https://host.test?q=abcdef123456@x", "https://host.test#abcdef123456@x",
                        "mail someone123456@example.test", "curl https://host.test/users/abcdef123456@x",
                        "https://firstname.lastname@dev.example.test/org"):
            self.assertEqual(lib.mask(command), command)

    def test_log_hides_a_token_given_as_the_user_of_an_address(self):
        _, log = self.refused("git push https://%s@git.example.test/a/b main" % FAKE)
        self.assertNotIn(FAKE, log)

    def test_older_logs_and_tsv_files_are_tightened_and_kept(self):
        folder = os.path.join(self.project, ".rulestop")
        os.makedirs(os.path.join(folder, "log"), exist_ok=True)
        old = [os.path.join(folder, *n) for n in (("log", "2000-01-01.jsonl"), ("gate-log.tsv",),
                                                  ("outreach-log.tsv",), ("state.tsv",))]
        for path in old:
            with open(path, "w") as f:
                f.write("kept\n")
            os.chmod(path, 0o644)
        self.refused("git push origin main")
        for path in old:
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600, path)
            with open(path) as f:
                self.assertEqual(f.read(), "kept\n")

    def test_new_and_loose_files_of_every_writer_are_the_owner_s(self):
        folder = os.path.join(self.project, ".rulestop")
        old = os.umask(0o022)
        self.addCleanup(os.umask, old)
        with open(os.path.join(self.project, "RULES.md"), "a") as f:
            f.write("\n| D-001 | a rule | all | said | none | prose | none |\n")
        for script, args, name in (("gate.py", ["push", "the person asked for it"], "gate-log.tsv"),
                                   ("rules.py", ["set", "D-001", "paused"], "state.tsv")):
            path = os.path.join(folder, name)
            for _ in range(2):
                if script == "rules.py":          # the person's yes, through the hook, as in a session
                    cmd = 'python3 "%s/scripts/rules.py" set D-001 paused' % ROOT.replace("\\", "/")
                    self.hook = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "guard.py")], env=self.env,
                                               cwd=self.project, capture_output=True, text=True, timeout=30,
                                               input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                                                 "tool_input": {"command": cmd}, "cwd": self.project,
                                                                 "session_id": "yes", "permission_mode": "default"}))
                run = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", script), *args], cwd=self.project,
                                     env=self.env, capture_output=True, text=True, timeout=30)
                self.assertTrue(os.path.isfile(path), run.stdout + run.stderr)
                self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600, name)
                os.chmod(path, 0o644)

    def test_log_is_readable_by_its_owner_only(self):
        path, _ = self.refused("git push origin main")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode) & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
