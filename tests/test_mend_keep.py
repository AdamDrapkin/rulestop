"""Writes over kept files by remote name, switches that change them, and deletes on another computer made by
a script fed to ssh. The commands are only handed to the check; none is run."""
import json, unittest

from test_claims import Base


class Kept(Base):
    def setUp(self):
        super().setUp()
        self.sh("mkdir -p kept drafts code && echo one > kept/a.md && echo same > kept/s.md && echo c > code/c.py"
                " && git add -A && git commit -qm files"
                " && git switch -qc other && echo two > kept/a.md && git rm -q kept/s.md && git commit -qam other"
                " && git switch -q main && git switch -qc codeonly && echo d > code/c.py && echo n > kept/new.md"
                " && git add -A && git commit -qm code && git switch -q main")

    def check(self, never):
        self.put(".rulestop/checks.json", json.dumps(
            [{"name": "k", "files": "kept/", "never": never, "reason": "r", "fix": "f", "mode": "block"}]))

    REMOTE_NAMED = ["curl -O https://example.com/a.md", "curl -sLO https://example.com/x/a.md?v=1",
                    "curl --remote-name https://example.com/a.md", "curl --remote-name-all https://example.com/a.md",
                    "curl --output-dir . -O https://example.com/a.md"]

    ORDINARY = ["curl -O https://example.com/new.tar.gz", "curl -sO https://example.com/other.md",
                "curl https://example.com/a.md", "curl -I https://example.com/a.md", "curl -o page.html https://example.com/a.md",
                "wget https://example.com/a.md", "cat a.md", "ls -l", "echo x >> log.txt", "echo x > fresh.md",
                "git status", "git diff other", "git log other -- a.md", "git switch -c topic", "git checkout -b topic2",
                "git switch --help", "git fetch origin", "git show other:kept/a.md", "git branch -a", "grep -r one .",
                "head -5 a.md", "wc -l a.md", "curl -sO https://example.com/", "cp a.md ../drafts/copy.md",
                "git add -A", "python3 -m unittest -q"]

    def test_curl_over_a_kept_file_by_its_remote_name(self):
        for never in ("delete", "edit"):
            self.check(never)
            for c in self.REMOTE_NAMED:
                self.assertRefused(self.bash("cd kept && " + c), "own check k")
            self.assertRefused(self.bash("curl --output-dir kept -O https://example.com/a.md"), "own check k")

    def test_switch_that_changes_kept_files(self):
        self.check("delete")                       # s.md is not on "other": it would be taken away
        for c in ("git switch other", "git checkout other", "git switch -q other"):
            self.assertRefused(self.bash(c), "own check k")
        self.check("edit")
        for c in ("git switch other", "git checkout other"):
            self.assertRefused(self.bash(c), "own check k")
        for c in ("git switch codeonly", "git checkout codeonly", "git switch main", "git checkout main"):
            self.assertAllowed(self.bash(c))       # a new kept file and other code: nothing kept changes

    def test_switch_with_content_changed_only(self):
        self.sh("git switch -qc changed && echo three > kept/a.md && git commit -qam three && git switch -q main")
        self.check("delete")                       # content may change, as with the Write tool
        self.assertAllowed(self.bash("git switch changed"))
        self.check("edit")
        self.assertRefused(self.bash("git switch changed"), "own check k")

    def test_ordinary_lines(self):
        for never in ("delete", "edit"):
            self.check(never)
            for c in self.ORDINARY:
                self.assertAllowed(self.bash("cd drafts && " + c))


class Far(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--pack", "safety").returncode, 0)
        path = ".rulestop/packs.json"
        import os
        d = json.loads(self.get(os.path.join(self.p, path)))
        d.setdefault("safety", {})["mode"] = "block"
        self.put(path, json.dumps(d))
        self.put("s.sh", "#!/bin/sh\ncd /srv/app\nrm -rf old\n")
        self.put("ok.sh", "#!/bin/sh\ncd /srv/app\nls\n")

    def asked(self, c):
        r = self.bash(c)
        self.assertEqual(r.returncode, 3, c + " | " + r.stdout + r.stderr)
        self.assertIn("another computer", r.stderr)

    def test_a_script_fed_to_ssh(self):
        for c in ("ssh host.example bash -s < s.sh", "ssh host.example < s.sh", "ssh u@h 'sh -s' <s.sh",
                  "ssh h sudo bash -s -- prod < s.sh", "cat s.sh | ssh h", "cat s.sh | ssh h bash -s",
                  "printf 'rm -rf /srv/x\\n' | ssh h", "printf 'cd /srv\\nrm -rf x\\n' | ssh h bash",
                  "printf '%s\\n' 'cd /srv' 'rm -rf x' | ssh h sh"):
            self.asked(c)

    def test_ordinary_lines(self):
        for c in ("scp s.sh host:/tmp/",
                  "ssh host uptime", "ssh host bash -s < ok.sh", "ssh host < ok.sh", "cat ok.sh | ssh host",
                  "cat s.sh", "cat s.sh | wc -l", "cat s.sh | ssh host 'cat > /tmp/s.sh'", "ssh host 'cat > s.sh' < s.sh",
                  "ssh host 'bash /srv/run.sh' < s.sh", "printf 'ls\\n' | ssh host", "printf 'rm x\\n' > note.txt",
                  "echo hello | ssh host", "ssh host", "ssh -i key.pem host df -h", "cat s.sh && ssh host",
                  "ssh host psql < dump.sql", "bash -n s.sh", "ssh host bash -s < missing.sh",
                  "ssh host 'tail -n 50 /var/log/app.log'", "cat ok.sh | ssh host sh", "printf '%s\\n' ls pwd | ssh host"):
            self.assertAllowed(self.bash(c))


if __name__ == "__main__":
    unittest.main()
