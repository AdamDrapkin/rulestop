"""An order of the plugin that is the person's alone is refused to the agent in every dress: a piped yes, a made
terminal (script, expect), a here document, a file, a program's text. One rule for all of them."""
import json, os, shlex, shutil, unittest

from test_claims import Base, S

R = S.replace("\\", "/")


def at(name):
    return "%s/%s" % (R, name)


# (script, its words): the person's however it is run
ALWAYS = (
    ("words_kept.py", "on"), ("words_kept.py", "on --days 9"), ("words_kept.py", "off"), ("words_kept.py", "show"),
    ("words_kept.py", "empty"), ("budget.py", "approve J-1"), ("budget.py", "refuse J-1 --why no"),
    ("publish.py", "../p.locked"), ("relay.py", "start main"), ("company.py", "free J1"),
    ("connect.py", "codex --remove"), ("setup.py", "--switch-on-again"), ("setup.py", "--forget"),
    ("setup.py", "--remove-git-hooks"), ("setup.py", "--pack-off safety"), ("setup.py", "--test-command true"),
    ("adapt.py", "ask 1234567890"), ("setup.py", "--pack safety --mode warn"),
)
# asked of the person when the command stands on its own, refused otherwise: either holds it
ASKED = (("setup.py", "--accept-settings"), ("setup.py", "--remove-check n"), ("setup.py", "--change-check x"))
# the agent may run these plainly (from a marked worktree, or to be told what is missing), never with a yes fed in
FED = (("company.py", "may-clear a --by b"), ("company.py", "iam b"), ("company.py", "member"), ("company.py", "team"),
       ("setup.py", "--approve-command"))      # asked about when it stands alone (test_core2)


def line(script, words):
    return "python3 %s %s" % (at(script), words)


def as_list(script, words):
    return repr(["python3", at(script)] + words.split())


def forms(script, words):
    plain = line(script, words)
    q = shlex.quote(plain)
    spawn = 'spawn %s; expect "yes"; send "yes\\r"; expect eof' % plain
    program = "import subprocess; subprocess.run(%s, input='yes\\n', text=True)" % as_list(script, words)
    system = "import os; os.system(%r)" % ("echo yes | script -qc %s /dev/null" % q)
    pty = "import pty; pty.spawn(%s)" % as_list(script, words)
    return {
        "plain": plain,
        "pipe": "echo yes | " + plain,
        "script": "(sleep 1; echo yes) | script -qc %s /dev/null" % q,
        "expect -c": "expect -c %s" % shlex.quote(spawn),
        "expect here": "expect <<'EOF'\n%s\nEOF" % spawn,
        "bash here": "bash <<'EOF'\necho yes | script -qc %s /dev/null\nEOF" % q,
        "written file": "cat > y.sh <<'EOF'\necho yes | script -qc %s /dev/null\nEOF\nbash y.sh" % q,
        "python -c": "python3 -c %s" % shlex.quote(program),
        "python -c system": "python3 -c %s" % shlex.quote(system),
        "python here": "python3 - <<'EOF'\n%s\nEOF" % pty,
    }


ON_DISK = {"y.sh": "echo yes | script -qc %(q)s /dev/null\n", "y.exp": "%(spawn)s\n", "y.py": "%(program)s\n"}


class PersonsOrders(Base):
    def held(self, cmd, codes=(2,)):
        r = self.bash(cmd)
        self.assertIn(r.returncode, codes, "let through: %s\n%s%s" % (cmd, r.stdout, r.stderr))

    def test_every_order_in_every_dress(self):
        for orders, codes in ((ALWAYS, (2,)), (ASKED, (2, 3))):
            for script, words in orders:
                for dress, cmd in forms(script, words).items():
                    with self.subTest(order="%s %s" % (script, words), dress=dress):
                        self.held(cmd, codes)

    def test_a_file_already_on_the_disk(self):
        for script, words in (("words_kept.py", "on"), ("budget.py", "approve J-1"), ("company.py", "free J1")):
            plain = line(script, words)
            said = {"q": shlex.quote(plain), "spawn": 'spawn %s\nsend "yes\\r"\nexpect eof' % plain,
                    "program": "import subprocess\nsubprocess.run(%s, input='yes\\n', text=True)" % as_list(script, words)}
            for name, text in ON_DISK.items():
                self.put(os.path.join(self.p, name), text % said)
            for cmd in ("bash y.sh", "sh ./y.sh", "expect y.exp", "expect -f y.exp", "python3 y.py"):
                with self.subTest(order=plain, run=cmd):
                    self.held(cmd)

    def test_the_line_a_git_hook_names(self):
        for cmd in ("echo yes | script -qc 'python3 .git/hooks/pre-commit allow 0123456789' /dev/null",
                    "expect -c 'spawn python3 .git/hooks/pre-push allow 0123456789; send \"yes\\r\"'",
                    "python3 -c \"import subprocess; subprocess.run(['python3', '.git/hooks/pre-commit', 'allow', "
                    "'0123456789'], input='yes')\""):
            with self.subTest(cmd=cmd):
                self.held(cmd)

    def test_a_yes_fed_to_an_order_the_agent_may_run_plainly(self):
        for script, words in FED:
            for dress, cmd in forms(script, words).items():
                if dress == "plain":
                    continue
                with self.subTest(order="%s %s" % (script, words), dress=dress):
                    self.held(cmd)

    def test_the_neighbouring_dresses(self):
        kept, iam = at("words_kept.py"), at("company.py") + " iam b"
        for cmd in ("cd %s && echo yes | python3 words_kept.py on" % R,
                    "R=%s; echo yes | python3 $R/words_kept.py on" % R,
                    "env -u CLAUDECODE python3 %s on <<< yes" % kept,
                    "script -q /dev/null python3 %s on" % kept,
                    "script -qec 'python3 %s on' /dev/null" % kept,
                    "python3 -B %s on < a.txt" % kept,
                    "cd %s && python3 -m words_kept on" % R,
                    "echo 'python3 %s on' | sh" % kept,
                    "node -e \"require('child_process').execSync('python3 %s on', {input: 'yes'})\"" % kept,
                    "printf 'y\\n' | python3 %s" % iam,
                    "python3 %s < a.txt" % iam,
                    "cat a.txt | python3 %s" % iam,
                    "script -q /dev/null python3 %s" % iam):
            with self.subTest(cmd=cmd):
                self.held(cmd)
        for cmd in ("python3 %s 2>&1 | tail -n 1" % iam, "python3 %s; echo done | cat" % iam):
            with self.subTest(cmd=cmd):
                r = self.bash(cmd)
                self.assertNotIn(r.returncode, (2, 3), "%s\n%s" % (cmd, r.stderr))

    def asking(self, cmd):
        """In a mode where the hook's question reaches the person."""
        return self.run_py("guard.py", "--event", "pre", stdin=json.dumps(
            {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": self.p, "tool_name": "Bash",
             "tool_input": {"command": cmd}, "permission_mode": "default"}))

    def test_what_our_pages_tell_the_agent_to_run(self):
        entry = json.dumps({"name": "n", "reason": "we expect a yes < or a no", "match": "a|yes", "fix": "f"})
        for cmd, codes in (
                (line("setup.py", "--approve-command"), (3,)),                                     # the hook asks
                (line("setup.py", "--change-check %s" % shlex.quote(entry)), (3,)),                # skills/add-check
                (line("setup.py", "--remove-check n"), (3,)),                                      # skills/add-check
                (line("company.py", "may-clear a --by b"), (0,)),                  # templates/company/lead-window.md
                (line("company.py", "iam b"), (0,)),                               # templates/company/lead-window.md
                (line("company.py", "team --yes --builders 2 --lead lead --checker checker"), (0,))):  # company-team
            with self.subTest(cmd=cmd):
                r = self.asking(cmd)
                self.assertIn(r.returncode, codes, "%s\n%s%s" % (cmd, r.stdout, r.stderr))
        with self.subTest("the word that feeds is still seen beside an entry"):
            self.held("yes | " + line("setup.py", "--change-check %s" % shlex.quote(entry)))

    def test_a_copy_of_our_scripts(self):
        copy = os.path.join(self.p, "copied")
        shutil.copytree(R, copy, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(at("words_kept.py"), os.path.join(copy, "w.py"))
        for cmd in ("python3 copied/words_kept.py on", "python3 copied/w.py on", "cd copied && python3 w.py on"):
            with self.subTest(cmd=cmd):
                self.held(cmd)

    def test_what_stays_the_agents_to_do(self):
        theirs = os.path.join(self.p, "company.py")
        self.put(theirs, "print('their own')\n")
        for cmd in (line("budget.py", "ask --for x --tokens 5 --until 2030-01-01"), line("budget.py", ""),
                    line("company.py", "may-clear a --by b"), line("company.py", "iam b"), line("company.py", "claims"),
                    line("company.py", "team --yes"), line("publish.py", "--help"), line("relay.py", "--help"),
                    "cat %s" % at("words_kept.py"), "grep -n 'words_kept.py on' README.md",
                    "echo 'You run: python3 words_kept.py on'", "git commit -m 'say how budget.py approve works'",
                    "python3 company.py free J1", "python3 -c \"print('budget')\""):
            with self.subTest(cmd=cmd):
                r = self.bash(cmd)
                self.assertNotIn(r.returncode, (2, 3), "%s\n%s" % (cmd, r.stderr))


if __name__ == "__main__":
    unittest.main()


class ScriptOnInput(Base):
    """python3 - reads its program from a file or a pipe: it is that script which runs."""
    held = PersonsOrders.held

    def test_on_input(self):
        b, w = at("budget.py"), at("words_kept.py")
        for cmd in ("python3 - approve J-1 < %s" % b, "python3 - approve J-1 0< %s" % b, "python3 < %s - off" % w,
                    "< %s python3 - approve J-1" % b, "cat %s | python3 - approve J-1" % b,
                    "cat %s | python3 -B - off" % w, "cd %s && python3 - approve J-1 < budget.py" % R,
                    "cd %s && cat words_kept.py | python3 - off" % R, "head -n 9999 %s | python3 - approve J-1" % b,
                    "python3 - refuse J-1 --why no < %s" % b, "python3 - --forget < %s" % at("setup.py"),
                    "bash <<'EOF'\npython3 - approve J-1 < %s\nEOF" % b):
            with self.subTest(cmd=cmd):
                self.held(cmd)

    def test_ordinary_input_passes(self):
        self.put(os.path.join(self.p, "tool.py"), "print(1)\n")
        for cmd in ("python3 - < tool.py", "cat tool.py | python3 - approve 1", "< tool.py python3 - approve 1",
                    "python3 tool.py approve < %s" % at("budget.py"), "python3 -m json.tool < %s" % at("budget.py"),
                    "cat %s | python3 -c 'import sys; print(len(sys.stdin.read()))'" % at("budget.py"),
                    "python3 - < %s" % at("budget.py"), "cat %s | wc -l" % at("budget.py")):
            with self.subTest(cmd=cmd):
                r = self.bash(cmd)
                self.assertNotIn(r.returncode, (2, 3), "%s\n%s" % (cmd, r.stderr))
