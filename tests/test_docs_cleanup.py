"""The clean-up lines work in the settings folder CLAUDE_CONFIG_DIR names, and never touch the other one."""
import os, re, subprocess, unittest

from test_claims import BASH, Base, ROOT


def lines(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        text = f.read()
    return [l.strip() for block in re.findall(r"(?ms)^[ \t]*```sh\n(.*?)^[ \t]*```", text) for l in block.splitlines()
            if l.strip().startswith(("rm ", "rmdir ", "[ ")) and "rulestop" in l]


@unittest.skipIf(os.name == "nt", "the pages' lines are for a Unix shell")
class Cleanup(Base):
    PAGES = ("README.md", os.path.join("docs", "turn-off.md"))

    def made(self, settings):
        """A settings folder with all a forgotten install leaves behind."""
        parts = [os.path.join(settings, *p) for p in (("rulestop", "approved"), ("rulestop", "copies"), ("rulestop", "office"),
                                                        ("plugins", "cache", "rulestop"), ("plugins", "data", "rulestop-rulestop"))]
        for part in parts:
            os.makedirs(part, exist_ok=True)
        return parts

    def run_lines(self, name, env):
        found = lines(name)
        self.assertTrue(found, name)
        for line in found:
            subprocess.run([BASH, "-c", line], env=env, cwd=self.top, capture_output=True, check=True)

    def test_they_follow_the_variable_and_leave_the_other_folder(self):
        for n, name in enumerate(self.PAGES):
            with self.subTest(name):
                home = os.path.join(self.top, "home%d" % n)
                named = os.path.join(self.top, "other settings %d" % n)
                usual = self.made(os.path.join(home, ".claude"))
                mine = self.made(named)
                self.run_lines(name, dict(self.env, HOME=home, CLAUDE_CONFIG_DIR=named))
                self.assertEqual([p for p in usual if not os.path.exists(p)], [], "the other folder was touched")
                left = [p for p in mine if os.path.exists(p) and (name != "README.md" or "data" not in p)]
                self.assertEqual(left, [])

    def test_without_the_variable_they_clean_the_usual_folder(self):
        for n, name in enumerate(self.PAGES):
            with self.subTest(name):
                home = os.path.join(self.top, "plain%d" % n)
                usual = self.made(os.path.join(home, ".claude"))
                env = dict(self.env, HOME=home)
                env.pop("CLAUDE_CONFIG_DIR", None)
                self.run_lines(name, env)
                self.assertEqual([p for p in usual if os.path.exists(p) and (name != "README.md" or "data" not in p)], [])

    def test_the_agent_is_still_refused_them(self):
        home = os.path.join(self.top, "held")
        usual = os.path.join(home, ".claude")
        self.made(usual)
        self.env = dict(self.env, HOME=home)
        for name in ("CLAUDE_CONFIG_DIR", "RULESTOP_MEMORY"):
            self.env.pop(name, None)
        self.assertEqual(self.run_py("setup.py").returncode, 0)
        for name in self.PAGES:
            for line in lines(name):
                if "rm -rf" in line or line.startswith("rmdir"):
                    with self.subTest(line):
                        self.assertRefused(self.bash(line))
        named = os.path.join(self.top, "moved settings")       # and with the settings folder moved
        self.made(named)
        self.env["CLAUDE_CONFIG_DIR"] = named
        for name in self.PAGES:
            for line in lines(name):
                if "rm -rf" in line or line.startswith("rmdir"):
                    with self.subTest(line, moved=True):
                        self.assertRefused(self.bash(line))


if __name__ == "__main__":
    unittest.main()
# rulestop: whole
