"""docs/turn-off.md: removal as it really goes, the trial folder and what is left behind included."""
import os, re, subprocess, unittest

from test_claims import BASH, Base, ROOT


# the settings folder as the page's lines name it: the one CLAUDE_CONFIG_DIR names, else ~/.claude
SETTINGS = '"${CLAUDE_CONFIG_DIR:-$HOME/.claude}"'


def page():
    with open(os.path.join(ROOT, "docs", "turn-off.md"), encoding="utf-8") as f:
        return f.read()


def removal():
    return page().split("## Remove it")[1].split("\n## ")[0]


class TurnOff(Base):
    def test_it_names_the_trial_folder_and_what_uninstall_leaves(self):
        part = removal()
        for words in ("~/rulestop", "claude plugin marketplace remove rulestop", "rm -rf %s/plugins/cache/rulestop" % SETTINGS,
                      "rmdir %s/rulestop" % SETTINGS, "~/.claude.json"):
            self.assertIn(words, part)

    @unittest.skipIf(os.name == "nt", "the page's lines are for a Unix shell")
    def test_its_lines_empty_the_memory_folder_after_forget(self):
        memory = os.path.join(self.top, "home", ".claude", "rulestop")
        self.env = dict(self.env, HOME=os.path.join(self.top, "home"), RULESTOP_MEMORY=memory)
        r = self.run_py("setup.py", "--test-command", "npm test")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.listdir(memory))
        self.assertEqual(self.run_py("setup.py", "--forget").returncode, 0)
        for name in ("copies", "office"):                   # both stay after --forget on a computer that ran the office
            os.makedirs(os.path.join(memory, name), exist_ok=True)
        lines = re.findall(r"(?m)^((?:.*\|\| )?rm(?:dir| -rf) %s/rulestop\S*)$" % re.escape(SETTINGS), removal())
        self.assertEqual(len(lines), 4)
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        for line in lines:
            subprocess.run([BASH, "-c", line], env=self.env, check=True, capture_output=True)
        self.assertFalse(os.path.exists(memory), "left after: %s" % lines)

    @unittest.skipIf(os.name == "nt", "the page's lines are for a Unix shell")
    def test_its_lines_also_end_well_with_a_kept_folder_the_person_emptied(self):
        memory = os.path.join(self.top, "home", ".claude", "rulestop")
        env = dict(self.env, HOME=os.path.join(self.top, "home"))
        lines = re.findall(r"(?m)^((?:\[ ! -d |rm -rf |rmdir )[^\n]*%s/rulestop[^\n]*)$" % re.escape(SETTINGS), removal())
        self.assertEqual(len(lines), 2)
        env.pop("CLAUDE_CONFIG_DIR", None)
        for emptied in (True, False):               # with kept text the person deleted by hand, and with none
            os.makedirs(os.path.join(memory, "kept", "a1") if emptied else memory)
            for line in lines:
                r = subprocess.run([BASH, "-c", line], env=env, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, "%s: %s" % (line, r.stderr))
            self.assertFalse(os.path.exists(memory), "left after: %s" % lines)
        os.makedirs(os.path.join(memory, "kept", "a1"))     # text the person has not looked at is never removed
        mine = os.path.join(memory, "kept", "a1", "before-packs.json")
        open(mine, "w").close()
        for line in lines:
            subprocess.run([BASH, "-c", line], env=env, capture_output=True)
        self.assertTrue(os.path.exists(mine))

    def test_it_names_all_that_stays_and_when_step_one_is_needed(self):
        part = removal()
        for words in ("`kept/`", "plugins/data/rulestop-rulestop", "as it was, run step 1"):
            self.assertIn(words, part)

    @unittest.skipIf(os.name == "nt", "the page's lines are for a Unix shell")
    def test_its_numbered_steps_leave_no_entry_and_no_copy(self):
        """A stand-in for claude that does as uninstall does: the marketplace entry and the cached copy stay."""
        home = os.path.join(self.top, "home")
        plugins = os.path.join(home, ".claude", "plugins")
        cache, market = os.path.join(plugins, "cache", "rulestop"), os.path.join(plugins, "marketplaces", "rulestop")
        os.makedirs(os.path.join(cache, "rulestop", "0.1.0"))
        os.makedirs(market)
        reminders = os.path.join(plugins, "data", "rulestop-rulestop")
        os.makedirs(reminders)
        bin_ = os.path.join(self.top, "bin")
        os.mkdir(bin_)
        with open(os.path.join(bin_, "claude"), "w") as f:
            f.write('#!/bin/sh\ncase "$*" in\n"plugin uninstall rulestop@rulestop") ;;\n'
                    '"plugin marketplace remove rulestop") rmdir "$HOME/.claude/plugins/marketplaces/rulestop" ;;\n'
                    '*) exit 1 ;;\nesac\n')
        os.chmod(os.path.join(bin_, "claude"), 0o755)
        steps = removal().split("### What is left")[0]
        lines = [a or b for a, b in re.findall(r'`((?:claude plugin|rm -rf "\$)[^`\n]*)`|(?m:^\s*((?:claude plugin|rm -rf "\$).*)$)', steps)]
        self.assertEqual(len(lines), 4)
        env = dict(self.env, HOME=home, PATH=bin_ + os.pathsep + self.env["PATH"])
        env.pop("CLAUDE_CONFIG_DIR", None)
        for line in lines:
            subprocess.run([BASH, "-c", line], env=env, check=True, capture_output=True)
        self.assertEqual([p for p in (market, cache, reminders) if os.path.exists(p)], [], "left after: %s" % lines)

    def test_it_says_when_the_agent_is_no_longer_refused(self):
        self.assertIn("the agent is no longer refused", page())


if __name__ == "__main__":
    unittest.main()
