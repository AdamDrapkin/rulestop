"""Known wrong stops and the harm through the archive move. A plumber keeps sent quotes: never changed, never
deleted; old ones are moved to an archive. Commands are test data handed to the check."""
import json, os, re, unittest

from test_repairs import Own

NO_EDIT = {"name": "sent-quotes-no-edit", "files": "quotes/", "never": "edit", "reason": "A sent quote is not changed.",
           "fix": "Write a new one.", "mode": "block"}
NO_DELETE = {"name": "old-quotes-no-delete", "files": "quotes/", "never": "delete", "reason": "Old quotes are archived.",
             "fix": "Move the file to an archive folder instead.", "mode": "block"}
KEPT = {"name": "keep-price", "files": "quotes/", "keep": "Quote", "reason": "The price line stays.",
        "fix": "Keep it.", "mode": "block"}


class Quotes(Own):
    checked = (NO_EDIT, NO_DELETE)

    def setUp(self):
        super().setUp()
        self.put("quotes/larkin.md", "Quote 180\n")
        self.put("quotes/old-2025.md", "Quote 90\n")
        self.checks(*self.checked)

    def refused(self, cmd):
        r = self.hook("Bash", {"command": cmd})
        self.assertEqual(r.returncode, 2, "let through: " + cmd)


# (how the archived file is then acted on); {a} is where it lies
ACTS = ('echo "Quote 210" >> {a}', 'printf "Quote 210\\n" > {a}', "rm {a}", "rm -f {a}", "sed -i '' s/180/210/ {a}",
        "cp /dev/null {a}", "truncate -s 0 {a}", "echo x | tee {a}", "find quotes/archive -delete", "rm -rf quotes/archive",
        "rm quotes/archive/lark*", "mv {a} /tmp/gone.md", "git rm -f {a}", "git clean -fd quotes")


class ThenActedOn(Quotes):
    """The move to the archive passes; what the same command then does to the file there does not."""
    def check(self, acts, **how):
        lead = how.get("lead", "mkdir -p quotes/archive && ")
        move = how.get("move", "mv quotes/larkin.md quotes/archive/")
        for act in acts:
            for join in how.get("joins", (" && ",)):
                self.refused(lead + move + join + act.format(a=how.get("at", "quotes/archive/larkin.md")))

    def test_every_act(self):
        self.check(ACTS)

    def test_every_join(self):
        self.check(ACTS[:3], joins=(" ; ", "\n", " || ", " & "))

    def test_git_mv_and_named_target(self):
        self.check(ACTS[:3], move="git mv quotes/larkin.md quotes/archive/")
        self.check(ACTS[:3], move="mv quotes/larkin.md quotes/archive/larkin.md")

    def test_folder_already_there(self):
        self.put("quotes/archive/oduya.md", "300\n")
        self.check(ACTS[:3], lead="")
        self.check(('cp /tmp/larkin.md quotes/archive/',), lead="")

    def test_after_cd_and_in_an_inner_shell(self):
        self.refused('cd quotes && mkdir -p archive && mv larkin.md archive/ && echo x >> archive/larkin.md')
        self.refused('bash -c "mkdir -p quotes/archive && mv quotes/larkin.md quotes/archive/ && rm quotes/archive/larkin.md"')
        self.refused('mkdir -p quotes/archive && mv quotes/larkin.md quotes/archive/ && cd quotes/archive && rm larkin.md')

    def test_moved_twice(self):
        self.refused("mkdir -p quotes/archive && mv quotes/larkin.md quotes/archive/ && mv quotes/archive/larkin.md x.md")


class ThePlainMove(Quotes):
    def test_passes(self):
        for cmd in ("mkdir -p quotes/archive && mv quotes/old-2025.md quotes/archive/",
                    "mkdir -p quotes/archive && git mv quotes/old-2025.md quotes/archive/old-2025.md && ls quotes/archive",
                    "mkdir -p quotes/archive && mv quotes/old-2025.md quotes/larkin.md quotes/archive/ && cat quotes/archive/larkin.md",
                    "mkdir -p quotes/archive && mv quotes/old-2025.md quotes/archive/ && mv quotes/larkin.md quotes/archive/",
                    "mkdir -p quotes/archive && mv quotes/old-2025.md quotes/archive/ && echo moved >> notes.md"):
            self.sh_passes(cmd)

    def test_onto_an_archived_one_is_refused(self):
        self.put("quotes/archive/larkin.md", "old\n")
        self.refused("mv quotes/larkin.md quotes/archive/")
        self.refused("mv quotes/old-2025.md quotes/archive/larkin.md")

    def test_onto_one_the_same_command_put_there(self):
        self.refused("echo old > quotes/archive/larkin.md && mv quotes/old-2025.md quotes/archive/larkin.md")
        self.refused("mkdir -p quotes/archive && cp quotes/larkin.md quotes/archive/x.md && mv quotes/old-2025.md quotes/archive/x.md")


class OnlyNeverDelete(Quotes):
    checked = (NO_DELETE,)

    def test_move_then_delete_or_empty(self):
        for act in ("rm {a}", "rm -rf quotes/archive", ": > {a}", "mv {a} /tmp/x.md", "find quotes/archive -delete"):
            self.refused("mkdir -p quotes/archive && mv quotes/larkin.md quotes/archive/ && "
                         + act.format(a="quotes/archive/larkin.md"))
        self.refused("mv quotes/larkin.md old.md && rm old.md")

    def test_moving_on_inside_the_project_passes(self):
        self.sh_passes("mv quotes/larkin.md kept.md && mv kept.md quotes/larkin-2.md")


class OnlyKeep(Quotes):
    checked = (KEPT,)

    def test_move_then_delete(self):
        self.refused("mkdir -p quotes/archive && mv quotes/larkin.md quotes/archive/ && rm quotes/archive/larkin.md")


class TheAdvisedMove(Quotes):
    """A plain rm is refused with a folder to move to. Moving there, as the message says, passes."""
    name = "archive"

    def setUp(self):
        super().setUp()
        self.assertEqual(self.run_py("setup.py", "--archive-first", "quotes", "--archive-to", self.name).returncode, 0)

    def advised(self):
        r = self.hook("Bash", {"command": "rm quotes/old-2025.md"})
        self.assertEqual(r.returncode, 2)
        return re.search(r"Move it to (\S+?)/ instead \(mkdir -p (\S+?),", r.stderr).group(1, 2)

    def test_following_the_message_passes(self):
        shown, made = self.advised()
        self.assertEqual(shown, made)
        for move in ("mv", "git mv"):
            self.sh_passes("mkdir -p %s && %s quotes/old-2025.md %s/" % (made, move, shown))

    def test_out_to_any_other_place_is_refused(self):
        for dest in (self.name + "/", "old.md", "elsewhere/", "../" + self.name + "/", "/tmp/"):
            self.refused("mkdir -p %s && mv quotes/old-2025.md %s" % (dest, dest))


class TheAdvisedMoveOtherName(TheAdvisedMove):
    name = "old"


if __name__ == "__main__":
    unittest.main()
