"""The plugin never loses or undoes a person's own files. Every test runs in a throwaway folder."""
import glob, json, os, shutil, stat, subprocess, sys, time, unittest, unittest.mock

from test_claims import Base, ROOT
from test_after import After, CONF, ROWS

SETTINGS = ".claude/settings.json"


class Files(Base):
    def path(self, name):
        return os.path.join(self.p, name)

    def raw(self, name, data=None):
        if data is None:
            with open(self.path(name), "rb") as f:
                return f.read()
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("hdiutil"), "needs a disk image (macOS)")
class FullDisk(Files):
    setup_rules = False

    def setUp(self):
        super().setUp()
        image, disk = os.path.join(self.top, "small.dmg"), os.path.join(self.top, "disk")
        os.mkdir(disk)
        for cmd in (["hdiutil", "create", "-quiet", "-size", "6m", "-fs", "HFS+", "-volname", "harmfull", image],
                    ["hdiutil", "attach", "-quiet", "-nobrowse", "-mountpoint", disk, image]):
            subprocess.run(cmd, check=True)
        self.addCleanup(subprocess.run, ["hdiutil", "detach", "-quiet", "-force", disk], check=True)
        self.p = os.path.join(disk, "project")
        os.mkdir(self.p)
        self.env["CLAUDE_PROJECT_DIR"] = self.p
        self.disk = disk
        self.assertEqual(self.run_py("setup.py").returncode, 0)

    def fill(self):
        with open(os.path.join(self.disk, "filler"), "wb", buffering=0) as f:
            for size in (65536, 4096, 512, 1):
                try:
                    while True:
                        if not f.write(b"x" * size):
                            break
                except OSError:
                    pass

    def stays_whole(self, name, was, r):
        self.assertEqual(self.raw(name), was)
        self.assertNotIn("Traceback", r.stderr + r.stdout)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(glob.glob(os.path.join(os.path.dirname(self.path(name)), "*.tmp")), [])

    def test_no_tool_settings_file_is_emptied(self):
        big = json.dumps({"theme": "x" * 9000}).encode()
        for tool, name in (("gemini", ".gemini/settings.json"), ("codex", ".codex/hooks.json"),
                           ("cursor", ".cursor/hooks.json"), ("antigravity", ".agents/hooks.json"),
                           ("grok", ".grok/hooks/rulestop.json"), ("copilot", ".github/hooks/rulestop.json")):
            self.raw(name, big)
        self.fill()
        for tool, name in (("gemini", ".gemini/settings.json"), ("codex", ".codex/hooks.json"),
                           ("cursor", ".cursor/hooks.json"), ("antigravity", ".agents/hooks.json"),
                           ("grok", ".grok/hooks/rulestop.json"), ("copilot", ".github/hooks/rulestop.json")):
            self.stays_whole(name, big, self.run_py("connect.py", tool))

    def test_the_rules_settings_are_not_emptied(self):
        was = self.raw(".rulestop/enforcement.json")
        packs = b'{"safety": {"on": false, "note": "' + b"y" * 9000 + b'"}}\n'
        self.raw(".rulestop/packs.json", packs)
        self.fill()
        self.stays_whole(".rulestop/enforcement.json", was, self.run_py("setup.py", "--test-command", "npm test " + "z" * 9000))
        self.stays_whole(".rulestop/packs.json", packs, self.run_py("setup.py", "--pack", "money"))


class OwnEdits(After):
    """A command runs, the person saves a file meanwhile: it stays."""

    def saved_meanwhile(self, cmd, name=SETTINGS, was='{"mine": 1}', now='{"mine": 2}', use="u1"):
        self.file(name, was)
        self.event("PreToolUse", use, cmd)
        self.file(name, now)
        out = self.event("PostToolUse", use, cmd)
        self.assertEqual(self.file(name), now, cmd + " " + out)
        self.assertIn("nothing was touched", out, cmd)

    def test_a_wildcard_elsewhere_does_not_reach_the_settings(self):
        self.saved_meanwhile("cp data/*.json build/")

    def test_a_search_does_not_reach_the_rules(self):
        self.saved_meanwhile("find . -name '*.md' > filelist.txt", "RULES.md", ROWS, ROWS.replace("two", "reworded"))

    def test_reading_the_file_is_not_writing_it(self):
        self.saved_meanwhile("cat .claude/settings.json > copy.txt")
        self.saved_meanwhile("grep mine .claude/settings.json | tee found.txt", use="u2")
        self.saved_meanwhile("cp .claude/settings.json backup.json", use="u3")

    def test_a_command_that_writes_it_is_still_caught(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import behind
        env = {k: self.env[k] for k in ("CLAUDE_PROJECT_DIR", "RULESTOP_MEMORY")}
        for n, cmd in enumerate(("sed -i.bak s/1/2/ .claude/*.json", "cp other.json .claude/settings.json",
                                 "rm -r .claude", "echo x | tee .claude/settings.json", "bash fix.sh")):
            self.file("fix.sh", "printf '{}' > .claude/settings.json\n")
            self.file(SETTINGS, '{"mine": 1}')
            with unittest.mock.patch.dict(os.environ, env):
                d = {"cwd": self.p, "tool_use_id": "w%d" % n}
                behind.before(d, {"command": cmd}, "Bash")
                self.file(SETTINGS, "{}")
                self.assertIn("put it back", " ".join(behind.behind(d, {"command": cmd}, "Bash")), cmd)
            self.assertEqual(self.file(SETTINGS), '{"mine": 1}')

    def test_forget_names_the_replaced_text_and_keeps_it(self):
        was = self.file(CONF)
        out = self.ran("python3 t.py .rulestop/enforcement.json", "echo mine > " + CONF,
                       program=("t.py", "import sys\nopen(sys.argv[1], 'w')\n"))
        self.assertIn("30 days", out)
        r = self.run_py("setup.py", "--forget")
        kept = [f for f in glob.glob(os.path.join(self.env["RULESTOP_MEMORY"], "kept", "*", "*", "*"))]
        self.assertEqual([open(f).read() for f in kept], ["mine\n"])
        self.assertIn(kept[0], r.stdout)

    def test_an_earlier_copy_is_not_removed_by_the_next(self):
        for n, now in enumerate(("one", "two")):
            self.file(CONF, '{"a": "%s"}' % now)
            self.event("PreToolUse", "c%d" % n, "npm test")
            self.file(CONF, "{}")
            self.event("PostToolUse", "c%d" % n, "npm test")
        top = os.path.join(self.env["RULESTOP_MEMORY"], "copies", "*", "replaced", "before-*")
        self.assertEqual(len(glob.glob(top)), 2)


class OwnEntries(Files):
    THEIRS = "python3 scripts/data_adapt.py --guard-my-prod-db"

    def test_their_hook_survives_adding_twice_and_removing(self):
        mine = {"type": "command", "command": self.THEIRS}
        also = {"type": "command", "command": "python3 tools/scripts/adapt.py gemini pre --project . && ./mine.sh"}
        self.raw(".gemini/settings.json", json.dumps({"hooks": {"BeforeTool": [{"matcher": "*", "hooks": [mine, also]}]}}))
        for flags in ((), (), ("--remove",)):
            self.assertEqual(self.run_py("connect.py", "gemini", *flags).returncode, 0)
            now = self.raw(".gemini/settings.json").decode()
            self.assertIn("data_adapt.py --guard-my-prod-db", now, flags)
            self.assertIn("./mine.sh", now, flags)
            self.assertEqual(now.count("rulestop-before-tool"), 0 if flags else 1)

    def test_their_line_inside_our_group_stays(self):
        self.run_py("connect.py", "gemini")
        d = json.loads(self.raw(".gemini/settings.json"))
        d["hooks"]["BeforeTool"][0]["hooks"].append({"type": "command", "command": self.THEIRS})
        self.raw(".gemini/settings.json", json.dumps(d))
        self.run_py("connect.py", "gemini", "--remove")
        now = self.raw(".gemini/settings.json").decode()
        self.assertIn(self.THEIRS, now)
        self.assertNotIn("rulestop-before-tool", now)

    def test_an_entry_of_an_older_install_is_still_ours(self):
        old = "/usr/bin/python3 -B /home/x/plugins/cache/m/rulestop/0.1/scripts/adapt.py gemini pre --project /p || exit 2"
        self.raw(".gemini/settings.json", json.dumps({"hooks": {"BeforeTool": [{"hooks": [{"command": old}]}]}}))
        self.run_py("connect.py", "gemini")
        self.assertNotIn("cache/m/rulestop", self.raw(".gemini/settings.json").decode())


class Hooks(Files):
    PRE, TX = ".git/hooks/pre-push", ".git/hooks/reference-transaction"

    def remove(self):
        r = self.run_py("setup.py", "--remove-git-hooks")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_theirs_that_mentions_our_mark_is_untouched(self):
        theirs = b"#!/bin/sh\n# unlike rulestop-git-hook, mine only prints\necho hi\n"
        self.raw(self.PRE, theirs)
        self.run_py("setup.py", "--git-hooks")
        self.assertIn("kept your own pre-push", self.remove())
        self.assertEqual(self.raw(self.PRE), theirs)

    def test_their_lines_under_ours_stay(self):
        self.run_py("setup.py", "--git-hooks")
        self.raw(self.PRE, self.raw(self.PRE) + b"\n# my own\nprint('mine')\n")
        said = self.remove()
        now = self.raw(self.PRE)
        self.assertEqual(now, b"#!/usr/bin/env python3\n\n# my own\nprint('mine')\n")
        self.assertIn("kept your lines", said)
        self.assertTrue(os.access(self.path(self.PRE), os.X_OK))
        self.assertFalse(os.path.exists(self.path(self.TX)))          # byte for byte ours: gone

    def test_ours_changed_inside_is_left_whole(self):
        self.run_py("setup.py", "--git-hooks")
        changed = self.raw(self.PRE).replace(b"WINDOW = 600", b"WINDOW = 6000")
        self.raw(self.PRE, changed)
        self.assertIn("left as it is", self.remove())
        self.assertEqual(self.raw(self.PRE), changed)


class Removal(Files):
    def around(self, tool, name, was):
        """Add, add again, remove: the file and its folder are as they were."""
        folder = os.path.dirname(self.path(name))
        had = os.path.isdir(folder)
        if was is not None:
            self.raw(name, was)
            had = True
        for flags in ((), (), ("--remove",)):
            r = self.run_py("connect.py", tool, *flags)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        if was is None:
            self.assertFalse(os.path.exists(self.path(name)), name)
        else:
            self.assertEqual(self.raw(name), was, name)
        self.assertEqual(os.path.isdir(folder), had, name)
        self.assertEqual(glob.glob(os.path.join(self.p, ".rulestop", "state", "connect", "*")), [])

    def test_files_come_back_byte_for_byte(self):
        self.around("codex", ".codex/hooks.json", b"{}")
        self.around("cursor", ".cursor/hooks.json", b"{}\n")
        self.around("gemini", ".gemini/settings.json", '{"who":"Jos\u00e9",\n\t"a": 1}'.encode("utf-8"))
        os.makedirs(self.path(".grok/hooks"))
        self.around("grok", ".grok/hooks/rulestop.json", None)
        self.around("copilot", ".github/hooks/rulestop.json", None)

    def test_after_their_edit_only_our_entries_go(self):
        self.raw(".codex/hooks.json", b"{}")
        self.run_py("connect.py", "codex")
        d = json.loads(self.raw(".codex/hooks.json"))
        d["mine"] = True
        self.raw(".codex/hooks.json", json.dumps(d))
        self.run_py("connect.py", "codex", "--remove")
        self.assertEqual(json.loads(self.raw(".codex/hooks.json")), {"mine": True})


class Unreadable(Files):
    def refused(self, name, data, *args, script="connect.py", word=""):
        self.raw(name, data)
        r = self.run_py(script, *args)
        self.assertEqual(self.raw(name), data, r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn(word, r.stdout)

    def test_a_byte_that_is_not_utf8(self):
        self.refused(".gemini/settings.json", b'{"who": "Jos\xe9"}', "gemini", word="UTF-8")
        self.assertEqual(self.run_py("connect.py", "gemini", "--remove").returncode, 1)

    def test_a_key_written_twice(self):
        self.refused(".codex/hooks.json", b'{"a": 1, "a": 2}', "codex", word='"a" twice')
        self.refused(".rulestop/enforcement.json", b'{"test_command": "", "gate": [], "gate": ["push"]}',
                     "--test-command", "npm test", script="setup.py", word='"gate" twice')
        self.raw(".rulestop/enforcement.json", "{}")
        self.refused(".rulestop/packs.json", b'{"door": {"on": false}, "door": {"on": true}}',
                     "--pack", "money", script="setup.py", word='"door" twice')


class Links(Files):
    def outside(self, name, text="{}"):
        path = os.path.join(self.top, name)
        with open(path, "w") as f:
            f.write(text)
        return path

    def link(self, name, target):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        if os.path.lexists(self.path(name)):
            os.remove(self.path(name))
        os.symlink(target, self.path(name))

    def test_no_write_through_a_link_that_leads_outside(self):
        real = self.outside("their.json", '{"x": 1}')
        self.link(".gemini/settings.json", real)
        r = self.run_py("connect.py", "gemini")
        self.assertEqual(r.returncode, 1)
        self.assertIn("link", r.stdout)
        with open(real) as f:
            self.assertEqual(f.read(), '{"x": 1}')

    def test_a_linked_folder_leading_outside(self):
        os.mkdir(os.path.join(self.top, "elsewhere"))
        os.symlink(os.path.join(self.top, "elsewhere"), self.path(".codex"))
        r = self.run_py("connect.py", "codex")
        self.assertIn("link", r.stdout)
        self.assertEqual(os.listdir(os.path.join(self.top, "elsewhere")), [])

    def test_a_dangling_link_makes_no_file(self):
        os.remove(self.path("RULES.md"))
        gone = os.path.join(self.top, "nothing-here")
        self.link("RULES.md", gone)
        r = self.run_py("setup.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("RULES.md is a link", r.stdout)
        self.assertFalse(os.path.exists(gone))
        self.link(".git/hooks/pre-push", gone)
        self.run_py("setup.py", "--git-hooks")
        self.assertFalse(os.path.exists(gone))

    def test_a_link_that_stays_inside_is_written_to_its_target(self):
        self.raw("conf/g.json", "{}")
        self.link(".gemini/settings.json", os.path.join("..", "conf", "g.json"))    # Windows follows no / here
        self.assertEqual(self.run_py("connect.py", "gemini").returncode, 0)
        self.assertTrue(os.path.islink(self.path(".gemini/settings.json")))
        self.assertIn(b"adapt.py", self.raw("conf/g.json"))


class Kept(After):
    def mine(self):
        top = self.env["RULESTOP_MEMORY"]
        for folder, dirs, files in os.walk(top):
            yield folder, 0o700
            for n in files:
                yield os.path.join(folder, n), 0o600

    def open_to_others(self):
        return [(p, oct(stat.S_IMODE(os.stat(p).st_mode))) for p, want in self.mine() if stat.S_IMODE(os.stat(p).st_mode) != want]

    @unittest.skipIf(os.name == "nt", "Windows has no owner-only file mode; see docs/limits.md")
    def test_only_the_owner_can_read_a_copy(self):
        self.file(SETTINGS, '{"env": {"KEY": "fake"}}')
        os.chmod(os.path.join(self.p, SETTINGS), 0o600)
        self.event("PreToolUse", "u1", "npm test")
        self.assertEqual(self.open_to_others(), [])
        self.file(SETTINGS, "{}")
        self.event("PostToolUse", "u1", "npm test")
        self.assertEqual(self.open_to_others(), [])

    def test_a_check_after_that_never_ran_leaves_no_copy(self):
        self.event("PreToolUse", "u1", "npm test")
        notes = lambda: glob.glob(os.path.join(self.env["RULESTOP_MEMORY"], "copies", "*", "*.json"))
        first = notes()
        self.assertEqual(len(first), 1)
        os.utime(first[0], (time.time() - 1200,) * 2)
        self.event("PreToolUse", "u2", "ls")
        self.event("PostToolUse", "u2", "ls")
        self.assertEqual(notes(), [])


if __name__ == "__main__":
    unittest.main()
