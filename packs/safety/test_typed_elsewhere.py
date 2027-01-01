"""Text that a tool types into another terminal is read as the command it is. Every line here is test data handed
to the check as text."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_other_forms import Forms

PLUGIN = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")).replace("\\", "/")
ORDERS = ("--pack-off safety", "--pack safety --mode warn", "--forget", "--accept-settings", "--remove-check x",
          "--approve-command", "--switch-on-again")
THROUGH = ("expect -c 'spawn %s; expect eof'", "tmux new-session -d '%s'", "tmux send-keys -t 0 '%s' Enter",
           "osascript -e 'tell app \"Terminal\" to do script \"%s\"'")
HARM = (("rm -rf ../old", "delete-outside"), ("git push --force origin main", "force-push"))


class Typed(Forms):

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(os.path.dirname(os.path.abspath(self.p)), "old"), exist_ok=True)

    def test_an_order_to_our_own_scripts(self):
        for order in ORDERS:
            line = "python3 %s/scripts/setup.py %s" % (PLUGIN, order)
            plain = self.said(line)
            for form in THROUGH:
                with self.subTest(order=order, form=form):
                    got = self.said(form % line)
                    self.assertEqual(got[0], plain[0], got[1])
                    for words in ("switch a pack off", "forget that", "Rulestop asks you"):
                        self.assertEqual(words in got[1], words in plain[1], got[1])

    def test_ordinary_harm(self):
        for harm, check in HARM:
            self.stopped([form % harm for form in THROUGH], check)

    def test_the_other_ways_to_say_it(self):
        with open(os.path.join(self.p, "go.exp"), "w") as f:
            f.write("spawn bash\nsend \"rm -rf ../old\\r\"\nexpect eof\n")
        self.stopped(["expect -c 'spawn -noecho rm -rf ../old'", "expect -c 'spawn bash; send \"rm -rf ../old\\r\"'",
                      "expect go.exp", "tmux new -d rm -rf ../old", "tmux -L a new-window -t s -n w 'rm -rf ../old'",
                      "tmux neww 'rm -rf ../old'", "tmux split-window -h 'rm -rf ../old'",
                      "tmux splitw 'rm -rf ../old'", "tmux respawn-pane -k -t 0 'rm -rf ../old'",
                      "tmux run-shell 'rm -rf ../old'", "tmux if-shell true \"run-shell 'rm -rf ../old'\"",
                      "tmux send -t 0 rm Space -rf Space ../old C-m", "screen -dm rm -rf ../old",
                      "screen -dmS job rm -rf ../old", "screen -S job -X stuff 'rm -rf ../old\\n'",
                      "osascript -e 'tell app \"Terminal\"' -e 'do script \"rm -rf ../old\"' -e 'end tell'",
                      "osascript -e 'do shell script \"rm -rf ../old\"'",
                      "printf 'do shell script \"rm -rf ../old\"\\n' > a.scpt && osascript a.scpt"], "delete-outside")

    def test_a_text_that_cannot_be_read(self):
        for cmd in ("osascript -e 'set x to \"git\"' -e 'do shell script x & \" push\"'",
                    "expect -c 'set c rm; spawn $c -rf ../old'"):
            with self.subTest(cmd):
                self.assertIn(self.said(cmd)[0], ("ask", "stop"))
        self.passes(["osascript -e 'set x to \"ls\"' -e 'do shell script x'"])

    def test_everyday_use_stays_free(self):
        self.passes(["tmux ls", "tmux new-session -d 'npm run dev'", "tmux send-keys -t 0 'npm test' Enter",
                     "expect -c 'spawn npm login; interact'", "screen -ls", "tmux kill-session -t x", "tmux attach",
                     "osascript -e 'display notification \"done\"'",
                     "osascript -e 'tell app \"Terminal\" to do script \"npm run dev\"'",
                     "tmux new-session -d 'rm -rf build'", "tmux send-keys 'git status' Enter"])

    def test_short_command_names(self):
        self.stopped(["tmux send-k -t 0 'rm -rf ../old' Enter", "tmux new-s -d 'rm -rf ../old'",
                      "tmux new-w 'rm -rf ../old'", "tmux split-w 'rm -rf ../old'",
                      "tmux respawn-p -k -t 0 'rm -rf ../old'", "tmux respawn-w -k 'rm -rf ../old'",
                      "tmux sp 'rm -rf ../old'"], "delete-outside")

    def test_expect_fed_on_its_input(self):
        said = 'spawn bash\nsend "rm -rf ../old\\r"\nexpect eof'
        self.stopped(["expect <<E\n%s\nE" % said, "expect - <<'E'\n%s\nE" % said,
                      "expect -f - <<'E'\n%s\nE" % said, "expect <<< 'spawn rm -rf ../old'",
                      "expect - <<< 'spawn rm -rf ../old'", "echo 'spawn rm -rf ../old' | expect",
                      "echo 'spawn rm -rf ../old' | expect -", "printf 'spawn rm -rf ../old\\n' | expect -f -",
                      "printf 'spawn rm -rf ../old\\n' > a.exp; cat a.exp | expect",
                      "printf 'spawn rm -rf ../old\\n' > a.exp; expect < a.exp"], "delete-outside")

    def test_a_buffer_set_and_pasted(self):
        self.stopped(["tmux set-buffer 'rm -rf ../old' && tmux paste-buffer -t 0",
                      "tmux set-buffer -b a 'rm -rf ../old'; tmux paste-buffer -b a -t 0",
                      "tmux set-buffer 'rm -rf ../old' \\; paste-buffer -t 0",
                      "tmux setb 'rm -rf ../old'; tmux pasteb", "tmux set-b 'rm -rf ../old'; tmux paste -t 0",
                      "echo 'rm -rf ../old' | tmux load-buffer - && tmux paste-buffer",
                      "echo 'rm -rf ../old' > b.txt; tmux load-buffer b.txt; tmux paste-buffer",
                      "screen -S j -X register p 'rm -rf ../old\\n' && screen -S j -X paste p",
                      "screen -X register . 'rm -rf ../old'; screen -X paste ."], "delete-outside")

    def test_other_ways_tmux_and_screen_run_a_line(self):
        self.stopped(["tmux display-popup -E 'rm -rf ../old'", "tmux popup -w 80 -E 'rm -rf ../old'",
                      "tmux pipe-pane -t 0 'rm -rf ../old'",
                      "echo \"send-keys 'rm -rf ../old' Enter\" | tmux -C attach",
                      "echo \"send-keys 'rm -rf ../old' Enter\" | tmux source-file -",
                      "tmux source - <<'E'\nrun-shell 'rm -rf ../old'\nE",
                      "screen -S j -X eval 'stuff \"rm -rf ../old\\n\"'"], "delete-outside")

    def test_everyday_short_and_fed_use_stays_free(self):
        self.passes(["tmux new-s -d -s dev 'npm run dev'", "tmux list-s", "tmux list-sessions",
                     "expect <<'E'\nspawn npm login\nexpect \"Username:\"\nsend \"me\\r\"\nexpect eof\nE",
                     "echo 'expect \"$ \"' | expect -", "tmux set-buffer 'hello there'; tmux paste-buffer -t 0",
                     "tmux set-buffer 'rm -rf ../old'", "tmux set -g mouse on; tmux paste-buffer",
                     "screen -X register p 'npm test'; screen -X paste p"])

    def test_another_plugin_with_scripts_of_the_same_names(self):
        other = os.path.join(os.path.dirname(os.path.abspath(self.p)), "other").replace("\\", "/")
        os.makedirs(other + "/scripts")
        with open(other + "/scripts/run.py", "w") as f:
            f.write("import setup\nimport report\n")
        self.passes(["CLAUDE_PLUGIN_ROOT=%s python3 %s/scripts/run.py" % (other, other),
                     "python3 %s/scripts/run.py" % other,
                     "CLAUDE_PLUGIN_ROOT=%s python3 -c 'import setup'" % other])
        self.env["CLAUDE_PLUGIN_ROOT"] = PLUGIN          # as the hook of our own plugin has it
        self.assertRefused(self.bash("PYTHONPATH=$CLAUDE_PLUGIN_ROOT/scripts python3 -c 'import lib'"), "protect")


for name in [n for n in vars(Forms) if n.startswith("test_")]:
    setattr(Typed, name, None)          # they run in their own file
del Forms

if __name__ == "__main__":
    unittest.main()
# rulestop: whole
