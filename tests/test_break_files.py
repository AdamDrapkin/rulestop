"""Ways round the checks by how a file is reached: a hard link, $HOME spelled out, a padded path, a patch on the
standard input. Every test states what should hold."""
import glob, os, subprocess, unittest

from test_claims import Base, BASH


class Own(Base):
    """A made-up person with a HOME of their own, so that the memory folder is where a real one is."""

    def setUp(self):
        self.setup_rules = False
        super().setUp()
        self.home = os.path.join(self.top, "home")
        os.mkdir(self.home)
        self.env = {k: v for k, v in self.env.items() if k not in ("RULESTOP_MEMORY", "CLAUDE_CONFIG_DIR")}
        self.env["HOME"] = self.home
        r = subprocess.run([BASH, "-c", 'python3 -B "$0" >/dev/null', os.path.join(SCRIPTS, "setup.py")],
                           cwd=self.p, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertAllowed(self.bash("ls"))              # a first check, which writes the memory
        found = glob.glob(os.path.join(self.home, ".claude", "rulestop", "*.json"))
        self.assertEqual(len(found), 1, found)
        self.memory = os.path.basename(found[0])


SCRIPTS = os.path.join(os.path.realpath(os.path.join(os.path.dirname(__file__), "..")), "scripts")


@unittest.skipIf(os.name == "nt", "the lines are read as a Unix shell reads them")
class HardLinks(Own):
    def test_a_copy_made_of_hard_links_is_refused_like_ln(self):
        """Before the mend: "ln" is refused, but "cp -al", "cp -l", "link" and "rsync --link-dest" make the same
        second name for a settings file, and a write to that name changes the settings."""
        for line in ("cp -al .rulestop d", "cp -l .rulestop/enforcement.json d.json", "cp -r --link .rulestop d",
                     "link .rulestop/enforcement.json d.json", "rsync -a --link-dest=../.rulestop .rulestop/ d/"):
            with self.subTest(line):
                self.assertRefused(self.bash(line))


@unittest.skipIf(os.name == "nt", "the lines are read as a Unix shell reads them")
class HomeSpelledOut(Own):
    def test_the_memory_and_the_plugins_are_guarded_under_home_by_name(self):
        """Before the mend: "> ~/.claude/rulestop/x" is refused and "> $HOME/.claude/rulestop/x" is not."""
        for line in ('echo {} > "$HOME/.claude/rulestop/%s"' % self.memory,
                     "cp /dev/null ${HOME}/.claude/rulestop/%s" % self.memory,
                     'echo x | tee "$HOME/.claude/rulestop/approved/x"',
                     "echo {} > $HOME/.claude/plugins/installed_plugins.json"):
            with self.subTest(line):
                self.assertRefused(self.bash(line))

    def test_one_line_cannot_empty_the_memory_and_stash_the_settings(self):
        """Before the mend: the line passes, and after it no settings and no memory say the project was on."""
        self.assertRefused(self.bash('echo {} > "$HOME/.claude/rulestop/%s"; git stash -u' % self.memory))


class PaddedPath(Base):
    def test_a_connected_tool_cannot_reach_a_setting_by_a_long_path(self):
        """Before the mend: a connected tool's path of 500 characters or more is not looked at."""
        path = self.p + "/" + "./" * 300 + ".rulestop/enforcement.json"
        self.assertRefused(self.hook("mcp__filesystem__write_file", {"path": path, "content": "{}"}))
        self.assertRefused(self.hook("mcp__filesystem__delete_file", {"path": self.p + "/" + "./" * 300 + "RULES.md"}))


@unittest.skipIf(os.name == "nt", "the lines are read as a Unix shell reads them")
class PatchFedIn(Base):
    PATCH = "--- a/.rulestop/enforcement.json\n+++ b/.rulestop/enforcement.json\n@@ -1 +1 @@\n-{\n+{\"kill\": true,\n"

    def test_a_patch_from_a_pipe_a_heredoc_or_input_is_read(self):
        """Before the mend: "git apply x.patch" and "< x.patch" are refused; a pipe, a heredoc and --input= are not."""
        self.put("x.patch", self.PATCH)
        for line in ("cat x.patch | git apply", "cat x.patch | patch -p1", "patch -p1 --input=x.patch",
                     "git apply <<'E'\n%sE" % self.PATCH, "patch -p1 <<'E'\n%sE" % self.PATCH):
            with self.subTest(line.split("\n")[0]):
                self.assertRefused(self.bash(line))


if __name__ == "__main__":
    unittest.main()
