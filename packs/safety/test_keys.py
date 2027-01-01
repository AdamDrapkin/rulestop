"""Reading a private key, and force-deleting a branch. Commands are text handed to the check; the keys are made up."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests"))
from test_claims import Base, ROOT

BODY = "PRIVATE" + " KEY"
KEY = "-----BEGIN OPENSSH %s-----\nmadeupmadeup\n-----END OPENSSH %s-----\n" % (BODY, BODY)
CERT = "-----BEGIN CERTIFICATE-----\nmadeup\n-----END CERTIFICATE-----\n"


class Keys(Base):
    def setUp(self):
        super().setUp()
        self.config(gate=[])
        r = self.run_py("setup.py", "--pack", "safety")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.write("id_rsa", KEY)
        self.write("id_rsa.pub", "ssh-ed25519 madeup o@example.invalid\n")
        self.write("certs/server.key", KEY)
        self.write("certs/bundle.pem", CERT + KEY)
        self.write("certs/ca.pem", CERT)
        self.write("tests/fixtures/id_rsa", KEY)
        self.write("test_key.pem", KEY)
        self.sh("git add tests/fixtures/id_rsa test_key.pem")        # a test key git tracks; one it does not is asked about
        self.write("src/check.py", 'MARK = "-----BEGIN RSA %s-----"\n' % BODY)
        self.write("docs/keys.md", "# Keys\n\nA key starts with:\n\n-----BEGIN RSA %s-----\n" % BODY)

    def write(self, name, body):
        path = os.path.join(self.p, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.put(path, body)

    def read(self, name):
        return self.hook("Read", {"file_path": os.path.join(self.p, name)})

    def test_a_command_that_prints_a_private_key_is_stopped(self):
        for cmd in ["cat id_rsa", "cat ./id_rsa", "head -20 certs/server.key", "tail id_rsa", "less certs/bundle.pem",
                    "base64 id_rsa", "xxd id_rsa", "grep -v x id_rsa", "sed -n 1,5p id_rsa", "cat < id_rsa",
                    "cd certs && cat server.key", "cat certs/*.pem", "echo \"$(cat id_rsa)\"", "bash -c 'cat id_rsa'",
                    "pbcopy < id_rsa", "openssl rsa -in id_rsa -text", "ls && cat id_rsa | head", "sudo cat id_rsa",
                    "awk '{print}' id_rsa", "grep -e x id_rsa", "grep -A 2 x id_rsa", "cat README.md id_rsa"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "safety/key-read")

    def test_the_read_tool_is_stopped(self):
        for name in ("id_rsa", "certs/server.key", "certs/bundle.pem"):
            with self.subTest(name):
                self.assertRefused(self.read(name), "safety/key-read")

    def test_public_keys_certificates_and_test_keys_pass(self):
        for name in ("id_rsa.pub", "certs/ca.pem", "tests/fixtures/id_rsa", "test_key.pem", "src/check.py",
                     "docs/keys.md", "nothing.pem"):
            with self.subTest(name):
                self.assertAllowed(self.read(name))
                self.assertAllowed(self.bash("cat " + name))

    def test_using_or_looking_at_a_key_without_showing_it_passes(self):
        for cmd in ["ls -l id_rsa", "chmod 600 id_rsa", "ssh -i id_rsa host.example.invalid true", "ssh-add id_rsa",
                    "ssh-keygen -y -f id_rsa", "ssh-keygen -lf id_rsa", "wc -l id_rsa", "file id_rsa", "rm id_rsa",
                    "head -1 id_rsa", "head -n 1 id_rsa", "grep -c BEGIN id_rsa", "grep -q PRIVATE id_rsa",
                    "openssl rsa -in id_rsa -pubout", "openssl rsa -in id_rsa -noout -check",
                    "cp id_rsa backup.key", "git check-ignore id_rsa", "grep id_rsa README.md", "grep -A 2 -e id_rsa README.md",
                    "rg -n id_rsa README.md", "grep -r PRIVATE src"]:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_the_hook_is_called_for_the_read_tool(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]["PreToolUse"]
        self.assertTrue(any("Read" in h["matcher"].split("|") and "backstop.py" in h["hooks"][0]["command"] for h in hooks))

    def branches(self):
        self.sh("git add -A && git commit -qm files && git checkout -q -b topic && echo x > t.txt && git add t.txt"
                " && git commit -qm t && git checkout -q main && git branch merged")

    def test_force_deleting_a_branch_that_holds_work_is_stopped(self):
        self.branches()
        for cmd in ["git branch -D topic", "git branch --delete --force topic", "git branch -d -f topic",
                    "git branch -df topic", "git branch -f --delete topic", "git branch -Dq topic",
                    "git branch -D merged topic", "git -C . branch -D topic", 'git branch -D "$B"',
                    "echo topic | xargs git branch -D", "git branch | grep top | xargs git branch -D"]:
            with self.subTest(cmd):
                self.assertRefused(self.bash(cmd), "safety/wipe-work")

    def test_other_branch_commands_pass(self):
        self.branches()
        for cmd in ["git branch", "git branch -d topic", "git branch --delete topic", "git branch -D merged",
                    "git branch -D no-such-branch", "git branch -a", "git branch -f other HEAD", "git branch -m merged kept",
                    "git branch -dr origin/topic", "git branch -D -r origin/topic", "git checkout -b new-one",
                    "git branch --merged | xargs git branch -d"]:
            with self.subTest(cmd):
                self.assertAllowed(self.bash(cmd))

    def test_a_branch_held_elsewhere_can_be_force_deleted(self):
        self.branches()
        self.sh("git branch keep topic")
        self.assertAllowed(self.bash("git branch -D topic"))
        self.assertRefused(self.bash("git branch -D topic keep"), "safety/wipe-work")

    def test_with_safety_off_nothing_changes(self):
        self.run_py("setup.py", "--pack-off", "safety")
        self.assertAllowed(self.bash("cat id_rsa"))
        self.assertAllowed(self.read("id_rsa"))
# rulestop: whole
