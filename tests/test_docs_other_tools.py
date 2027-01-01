"""docs/other-tools.md held to what the programs do."""
import glob, json, os, re, subprocess, sys, unittest

from test_claims import ROOT, S, Base
from test_adapters import Tools
from test_connect1 import call

with open(os.path.join(ROOT, "docs", "other-tools.md"), encoding="utf-8") as f:
    PAGE = f.read()


def section(title):
    return PAGE.split("\n## %s\n" % title, 1)[1].split("\n## ", 1)[0]


class Followed(Tools, Base):
    """What someone who follows the page gets."""

    def refused(self, cmd):
        r = subprocess.run([sys.executable, "-B", os.path.join(S, "adapt.py"), "codex", "pre-tool", "--project", self.p],
                           input=json.dumps(call("codex", self.p, cmd)), env=self.env, capture_output=True, text=True)
        return '"deny"' in r.stdout

    def test_connect_alone_stops_no_delete_and_the_page_says_how_to(self):
        self.assertEqual(self.connect("codex").returncode, 0)
        self.assertFalse(self.refused("rm -rf ../elsewhere"))
        said = section("What was tried")
        self.assertIn("setup.py --pack safety", said)
        r = subprocess.run([sys.executable, os.path.join(S, "setup.py"), "--pack", "safety"], cwd=self.p, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.refused("rm -rf ../elsewhere"))

    def test_hermes_needs_its_folder_first_and_the_page_says_so(self):
        self.env = dict(self.env, HERMES_HOME=os.path.join(self.top, "no-hermes-yet"))
        r = self.connect("hermes")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("start Hermes once", r.stdout + r.stderr)
        self.assertIn("Start Hermes once", section("Hermes Agent"))

    def test_opencode_folder_follows_xdg(self):
        self.env = dict(self.env, XDG_CONFIG_HOME=os.path.join(self.top, "xdg"))
        self.assertEqual(self.connect("opencode").returncode, 0)
        self.assertTrue(os.path.isdir(os.path.join(self.top, "xdg", "opencode", "plugins", "rulestop")))
        self.assertIn("XDG_CONFIG_HOME", section("OpenCode"))

    def test_start_names_every_top_file_it_writes(self):
        new = os.path.join(self.top, "new")
        os.makedirs(new)
        r = subprocess.run([sys.executable, os.path.join(S, "start.py"), "--decide"], cwd=new, capture_output=True, text=True,
                           env={k: v for k, v in self.env.items() if k != "CLAUDE_PROJECT_DIR"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        said = section("What start does")
        self.assertTrue(glob.glob(os.path.join(new, "*.md")))
        for name in (os.path.basename(p) for p in glob.glob(os.path.join(new, "*.md"))):
            self.assertIn("a work log" if name == "PROGRESS.md" else name, said)

    def test_the_logged_reason_is_in_the_table_of_logs(self):
        self.assertEqual(self.connect("codex").returncode, 0)
        r = self.sh('bash "%s" push "a reason"' % os.path.join(S, "gate.sh").replace("\\", "/"))
        self.assertTrue(os.path.isfile(os.path.join(self.p, ".rulestop", "gate-log.tsv")), r.stdout + r.stderr)
        self.assertIn("`.rulestop/gate-log.tsv`", section("The logs"))


class Read(unittest.TestCase):
    def test_below_and_above_point_the_right_way(self):
        for way, anchor, at in ((m.group(1), m.group(2), m.start()) for m in
                                re.finditer(r"\[(below|above)\]\(#([\w-]+)\)", PAGE)):
            head = PAGE.index("\n## %s\n" % next(h for h in re.findall(r"^## (.*)$", PAGE, re.M)
                                                 if re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") == anchor))
            self.assertEqual(way, "below" if head > at else "above", anchor)

    def test_what_is_about_every_tool_does_not_sit_under_one_tool(self):
        for words in ("try-other-tools.md", "The skills and their session reminders"):
            self.assertNotIn(words, section("Hermes Agent"))

    def test_words_are_said_where_first_used(self):
        first = section("What was tried")
        for said in ("A hook is", "An adapter is", "A pack is", "A stand-in is"):
            self.assertIn(said, first)
        self.assertIn(".rulestop/enforcement.json", section("A question, a stalled check, a refusal"))
        self.assertIn("`protect` setting", section("Switching it off from inside a tool"))


if __name__ == "__main__":
    unittest.main()
