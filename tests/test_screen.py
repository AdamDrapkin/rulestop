"""The picture setup prints at the end of a first set-up, to a person at a terminal and to nobody else."""
import hashlib
import json, os, re, struct, subprocess, sys, unittest, zlib

from test_claims import ROOT, S, STAND_IN, Base, typed_at_a_stand_in

sys.path.insert(0, S)
import adapters, connect, doctor, packs, screen  # noqa: E402

WORDS = ("Turns the rules your agents forget into checks that can stop them.", '"Never delete my customer list."',
         "rm customers.csv", "refused before it could run", "12 packs of ready-made checks. Switch on what you need.",
         '"tests passed" when none ran', "Is it on?", "python3 scripts/doctor.py")


class Drawn(unittest.TestCase):
    def test_the_packs_are_the_packs_there_are(self):
        self.assertEqual(sorted(name for name, _ in screen.PACKS), packs.names())

    def test_the_words_and_the_version(self):
        out = screen.text(80, colour=False)
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            self.assertIn("v" + json.load(f)["version"], out)
        for words in WORDS:
            self.assertIn(words, out)
        for name, what in screen.PACKS:
            self.assertRegex(out, "(?m)^  %s +%s$" % (name, re.escape(what)))
        self.assertIn("\u2588", out)
        self.assertNotIn("\x1b", out)
        self.assertLessEqual(max(map(len, out.split("\n"))), 80)

    def test_under_80_columns_it_is_narrow(self):
        out = screen.text(44, colour=False)
        self.assertIn("R  U  L  E", out)
        self.assertLessEqual(max(map(len, out.split("\n"))), 44)
        self.assertIn("R  U  L  E", screen.text(79, colour=False))
        self.assertNotIn("R  U  L  E", screen.text(80, colour=False))

    def test_without_block_characters(self):
        screen.text(80, colour=False, plain=True).encode("ascii")

    def test_colour(self):
        self.assertIn("\x1b[31;1m", screen.text(80, colour=True))


class Shown(Base):
    setup_rules = False

    def person(self, script, *args, words="\n\n\n", **extra):
        env = dict(self.env, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"), **extra)
        r = typed_at_a_stand_in([os.path.join(S, script)] + list(args), words, self.p, env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_a_person_sees_it_on_the_first_set_up_only(self):
        self.assertIn(WORDS[4], self.person("setup.py"))
        self.assertNotIn(WORDS[4], self.person("setup.py"))

    def test_no_colour_when_asked(self):
        self.assertNotIn("\x1b", self.person("setup.py", NO_COLOR="1"))

    def test_a_program_never_sees_it(self):
        r = self.run_py("setup.py")
        self.assertNotIn(WORDS[4], r.stdout)

    def test_connect_shows_it_once_at_the_end(self):
        out = self.person("connect.py", "codex")
        self.assertEqual(out.count(WORDS[4]), 1, out)
        self.assertGreater(out.index(WORDS[4]), out.index("connect.py codex --remove"))
        self.assertNotIn(WORDS[4], self.person("connect.py", "codex"))


class Asked(Base):
    """Set-up asks what the agents do, names the packs that fit, and switches on what gets a yes."""
    setup_rules = False
    person = Shown.person
    QUESTION = "What do your agents do here?"

    def on(self):
        os.environ["CLAUDE_PROJECT_DIR"] = self.p
        return packs.on()

    def setUp(self):
        super().setUp()
        self.addCleanup(os.environ.pop, "CLAUDE_PROJECT_DIR", None) if "CLAUDE_PROJECT_DIR" not in os.environ else \
            self.addCleanup(os.environ.__setitem__, "CLAUDE_PROJECT_DIR", os.environ["CLAUDE_PROJECT_DIR"])

    def test_the_packs_that_fit_and_one_yes(self):
        out = self.person("setup.py", words="2, 3\nyes\n")
        self.assertIn(self.QUESTION, out)
        asked = out.split(self.QUESTION, 1)[1].split("Switch these on?")[0]
        for name, what in screen.PACKS:
            if name in ("safety", "web-pages", "outreach"):
                self.assertRegex(asked, "%s +%s" % (name, re.escape(what)))
            else:
                self.assertNotIn("  %s " % name, asked)
        self.assertIn('"facts"', asked)
        self.assertEqual(self.on(), ["outreach", "safety", "web-pages"])
        self.assertNotIn("No delete is stopped", out)

    def test_packs_that_need_a_file_name_say_so(self):
        out = self.person("setup.py", words="1 5\nno\n")
        for words in ('"handover_file"', '"files"'):
            self.assertIn(words, out)
        self.assertEqual(self.on(), [])
        self.assertIn("No delete is stopped", out)

    def test_safety_is_offered_to_everyone(self):
        self.person("setup.py", words="\ny\n")
        self.assertEqual(self.on(), ["safety"])

    def test_a_flag_or_no_person_and_nothing_is_asked(self):
        for out in (self.run_py("setup.py").stdout, self.person("setup.py", "--ask"),
                    self.run_py("setup.py", "--here").stdout):
            self.assertNotIn(self.QUESTION, out)
            self.assertIn("--packs", out)
        self.assertEqual(self.on(), [])

    def test_connect_asks_too(self):
        self.person("connect.py", "codex", words="4\nyes\n")
        self.assertEqual(self.on(), ["money", "safety"])

    def test_the_skill_asks_in_the_chat(self):
        with open(os.path.join(ROOT, "skills", "setup-rules", "SKILL.md"), encoding="utf-8") as f:
            skill = f.read()
        for words in ("code", "websites", "messages to people", "paid tools", "long jobs with handovers", "one yes"):
            self.assertIn(words, skill)


class NobodyElse(Base):
    """A file, a program that holds a terminal and a tool's hook get none of the large letters."""
    setup_rules = False
    BLOCK = "\u2588"

    def held_by(self, script, *args, **extra):
        """Run with a terminal on both sides, with these variables set by whatever holds it."""
        env = {k: v for k, v in self.env.items() if k not in ("CLAUDECODE", "GEMINI_CLI")}
        env.update(extra, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"), PYTHONIOENCODING="utf-8")
        plugins = os.path.join(env["CLAUDE_CONFIG_DIR"], "plugins")     # setup says "on" only for an installed plugin
        os.makedirs(plugins, exist_ok=True)
        with open(os.path.join(plugins, "installed_plugins.json"), "w") as f:
            f.write('{"version": 2, "plugins": {"rulestop@rulestop": [{"scope": "user"}]}}')
        r = subprocess.run([sys.executable, "-B", "-c", STAND_IN, "\n\n\n", os.path.join(S, script)] + list(args),
                           cwd=self.p, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("The checks are ", r.stdout) if script == "setup.py" else None
        return r.stdout

    def test_a_person_at_a_terminal_gets_the_letters(self):
        self.assertIn(self.BLOCK, self.held_by("setup.py", TERM="xterm-256color"))

    def test_claude_code_holding_a_terminal(self):
        self.assertNotIn(self.BLOCK, self.held_by("setup.py", CLAUDECODE="1"))

    def test_gemini_cli_holding_a_terminal(self):
        self.assertNotIn(self.BLOCK, self.held_by("setup.py", GEMINI_CLI="1"))

    def test_a_terminal_that_says_it_cannot_draw(self):
        self.assertNotIn(self.BLOCK, self.held_by("setup.py", TERM="dumb"))

    def test_connect_run_by_an_agent(self):
        self.assertNotIn(self.BLOCK, self.held_by("connect.py", "codex", GEMINI_CLI="1"))

    def test_a_file(self):
        for script, args in (("setup.py", ()), ("connect.py", ("codex",))):
            path = os.path.join(self.top, script + ".out")
            env = dict(self.env, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"), PYTHONIOENCODING="utf-8")
            with open(path, "wb") as f:
                subprocess.run([sys.executable, "-B", os.path.join(S, script)] + list(args), cwd=self.p, env=env,
                               stdin=subprocess.DEVNULL, stdout=f, check=True, timeout=30)
            with open(path, encoding="utf-8") as f:
                out = f.read()
            self.assertIn("Doctor:", out)
            self.assertNotIn(self.BLOCK, out)

    def test_no_hook_of_the_plugin_draws_it(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            events = json.load(f)["hooks"]
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=ROOT, CLAUDE_CONFIG_DIR=os.path.join(self.top, "userclaude"),
                   PYTHONIOENCODING="utf-8")
        ran = 0
        for set_up in (False, True):
            if set_up:
                self.assertEqual(self.run_py("setup.py").returncode, 0)
            for event, groups in events.items():
                said = json.dumps({"hook_event_name": event, "cwd": self.p, "session_id": "s", "source": "startup",
                                   "tool_name": "Bash", "tool_input": {"command": "ls"}})
                for hook in (h for g in groups for h in g["hooks"]):
                    r = subprocess.run(["bash", "-c", hook["command"]], cwd=self.p, env=env, input=said,
                                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
                    self.assertNotIn(self.BLOCK, r.stdout + r.stderr, "%s: %s" % (event, hook["command"]))
                    ran += 1
        self.assertGreater(ran, 2)


def png(path):
    """(width, height, rows of bytes, text chunks) of an 8 bit RGB or RGBA picture that is not interlaced."""
    with open(path, "rb") as f:
        data = f.read()
    at, packed, words = 8, b"", {}
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b"IHDR":
            width, height, depth, colour, _, _, laced = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            packed += body
        elif kind == b"tEXt":
            key, _, value = body.partition(b"\0")
            words[key.decode("latin-1")] = value.decode("latin-1")
        at += 12 + size
    assert depth == 8 and colour in (2, 6) and not laced, "the test reads 8 bit RGB or RGBA only"
    step = 3 if colour == 2 else 4
    raw, long = zlib.decompress(packed), width * step
    rows, above = [], bytearray(long)
    for y in range(height):
        start = y * (long + 1)
        how, row = raw[start], bytearray(raw[start + 1:start + 1 + long])
        for i in range(long if how else 0):
            left, up = row[i - step] if i >= step else 0, above[i]
            corner = above[i - step] if i >= step else 0
            if how == 1:
                add = left
            elif how == 2:
                add = up
            elif how == 3:
                add = (left + up) // 2
            else:
                guess = left + up - corner
                add = min((left, up, corner), key=lambda v: abs(guess - v))
            row[i] = (row[i] + add) & 255
        rows.append(row)
        above = row
    return width, height, rows, words, step


class Picture(unittest.TestCase):
    PATH = os.path.join(ROOT, "docs", "hero.png")

    def test_it_names_every_tool_that_is_supported(self):
        shown = {None: "Claude Code", "codex": "Codex", "cursor": "Grok Build", "gemini": "Gemini CLI",
                 "grok": "Grok Build", "copilot": "Copilot CLI", "antigravity": "Antigravity", "openclaw": "OpenClaw",
                 "opencode": "OpenCode", "hermes": "Hermes Agent"}
        self.assertEqual(set(shown), {None, *connect.FILES, *adapters.PLUGINS})
        self.assertEqual(sorted(screen.TOOLS), sorted(set(shown.values()) - {"Gemini CLI"}))      # its connector stays, unnamed

    def test_made_from_the_program_that_draws_it_now_and_without_a_white_border(self):
        source = hashlib.sha256()
        for parts in (("scripts", "hero.mjs"), ("docs", "hero-man.png")):
            with open(os.path.join(ROOT, *parts), "rb") as f:
                data = f.read()
            source.update(data.replace(b"\r\n", b"\n") if parts[1].endswith(".mjs") else data)
        for path in (self.PATH, self.PATH.replace(".png", "-narrow.png")):     # wide, and tall for a phone
            width, height, rows, words, step = png(path)
            self.assertEqual(words.get("Rulestop-Source"), source.hexdigest(),
                             "%s is older than what draws it: run scripts/hero.mjs again" % os.path.basename(path))
            edge = [rows[0][x * step:x * step + 3] for x in range(width)]
            edge += [rows[-1][x * step:x * step + 3] for x in range(width)]
            edge += [row[x:x + 3] for row in rows for x in (0, (width - 1) * step)]
            self.assertEqual({bytes(p) for p in edge}, {bytes((0x0f, 0x10, 0x11))})


class AskedEverywhere(Base):
    """The one question is the program's: at a terminal it asks, and to a program it says what to ask and run."""
    setup_rules = False
    person = Shown.person
    held_by = NobodyElse.held_by
    on = Asked.on
    QUESTION = Asked.QUESTION
    ASK = "what do the agents do here: code, websites, messages to people, paid tools, long jobs?"

    def setUp(self):
        super().setUp()
        was = os.environ.get("CLAUDE_PROJECT_DIR")      # on() sets it: put back as it was
        self.addCleanup(lambda: os.environ.pop("CLAUDE_PROJECT_DIR", None) if was is None else
                        os.environ.__setitem__("CLAUDE_PROJECT_DIR", was))

    def test_a_person_who_names_a_test_command_or_git_hooks_is_asked_too(self):
        for flags in (("--test-command", "true"), ("--git-hooks",), ("--here",)):
            out = self.person("setup.py", *flags, words="\nno\n")
            self.assertIn(self.QUESTION, out, flags)

    def test_run_by_a_program_it_says_what_to_ask_and_what_to_run(self):
        for out in (self.run_py("setup.py").stdout, self.run_py("setup.py", "--test-command", "true").stdout):
            self.assertIn(self.ASK, out)
            self.assertIn("--work", out)
            self.assertNotIn(self.QUESTION, out)
        self.assertEqual(self.on(), [])

    def test_the_same_from_connect_for_every_tool(self):
        for tool in (*connect.FILES, "git"):
            out = self.run_py("connect.py", tool).stdout
            self.assertEqual(out.count(self.ASK), 1, tool + out)
            self.assertLess(out.index(self.ASK), out.index("Doctor:"), tool)
        self.assertEqual(self.on(), [])

    def test_gemini_holding_a_terminal_is_told_not_prompted(self):
        for script, args in (("setup.py", ()), ("connect.py", ("codex",))):
            out = self.held_by(script, *args, GEMINI_CLI="1")
            self.assertNotIn(self.QUESTION, out)
            self.assertIn(self.ASK, out)
        self.assertEqual(self.on(), [])

    def test_the_answer_names_the_packs_and_switches_nothing_without_a_yes(self):
        self.run_py("setup.py")
        r = self.run_py("setup.py", "--work", "2", "3")
        self.assertEqual(r.returncode, 0, r.stdout)
        for name in ("safety", "web-pages", "outreach"):
            self.assertRegex(r.stdout, "(?m)^  %s +" % name)
        self.assertNotRegex(r.stdout, "(?m)^  money ")
        for words in ('"facts"', "one yes", "--work 2 3 --yes"):
            self.assertIn(words, r.stdout)
        self.assertEqual(self.on(), [])

    def test_with_the_yes_only_those_go_on_and_the_doctor_answers_last(self):
        self.run_py("setup.py")
        r = self.run_py("setup.py", "--work", "4", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.on(), ["money", "safety"])
        self.assertIn("Packs on: money (", r.stdout[r.stdout.index("Doctor:"):])
        self.assertNotIn(self.ASK, self.run_py("setup.py").stdout)

    def test_the_checks_let_an_agent_run_both_lines(self):
        self.run_py("setup.py", "--pack", "safety")
        script = os.path.join(S, "setup.py").replace("\\", "/")
        for words in ("--work 1 3", "--work 1 3 --yes", "--work 1,3 --yes", "--work none --yes", "--work 5"):
            r = self.bash('python3 "%s" %s' % (script, words))
            self.assertEqual(r.returncode, 0, words + r.stdout + r.stderr)

    def test_none_of_the_work_is_still_offered_safety(self):
        self.run_py("setup.py")
        self.assertEqual(self.run_py("setup.py", "--work", "none", "--yes").returncode, 0)
        self.assertEqual(self.on(), ["safety"])

    def test_a_wrong_answer_or_no_set_up_changes_nothing(self):
        for args in (("--work", "1", "--yes"), ("--work",), ("--work", "9"), ("--work", "code"),
                     ("--work", "none", "1")):
            r = self.run_py("setup.py", *args)
            self.assertNotEqual(r.returncode, 0, "%s %s" % (args, r.stdout))
            self.assertIn("Nothing was changed", r.stdout, args)
        self.assertFalse(os.path.exists(os.path.join(self.p, ".rulestop")))

    def test_an_order_for_one_thing_asks_nothing(self):
        self.run_py("setup.py")
        for flags in (("--packs",), ("--roles",), ("--ask",), ("--pack", "money"), ("--remove-git-hooks",)):
            out = self.person("setup.py", *flags)
            self.assertNotIn(self.QUESTION, out, flags)
            self.assertNotIn(self.ASK, out, flags)


class DoctorAtTheEnd(Base):
    setup_rules = False
    REFUSED = "A made-up harmful call (a change to the check settings) was refused by the check."

    def test_setup_ends_with_what_is_on_and_what_is_left(self):
        out = self.run_py("setup.py", "--pack", "safety").stdout
        answer = out[out.index("Doctor:"):]
        for words in ("Packs on: safety (stops).", self.REFUSED, "start a new session", "doctor.py"):
            self.assertIn(words, answer)
        self.assertIn("not as a Claude Code plugin", answer)

    def test_connect_ends_with_what_is_left_in_that_tool(self):
        out = self.run_py("connect.py", "codex").stdout
        self.assertEqual(out.count("Doctor:"), 1, out)
        answer = out[out.index("Doctor:"):]
        for words in ("Packs on: none.", self.REFUSED, "does not show that Codex runs it", "Trust the folder", "/hooks"):
            self.assertIn(words, answer)

    def test_every_tool_has_its_own_words(self):
        self.assertEqual(set(doctor.LEFT), {None, "git", *connect.FILES, *adapters.PLUGINS})
        for tool, words in (("openclaw", "gateway"), ("opencode", "Restart OpenCode"), ("hermes", "Start Hermes again")):
            self.assertIn(words, doctor.LEFT[tool][1])


class Example(Base):
    def setUp(self):
        super().setUp()                       # the person's own terminal, wherever the tests are run from
        for name in ("CLAUDECODE", "GEMINI_CLI"):
            self.env.pop(name, None)

    def test_the_example_on_the_screen_is_true(self):
        said, command = "Never delete my customer list", "rm customers.csv"
        out = screen.text(80, colour=False)
        self.assertIn('"%s."' % said, out)
        self.assertIn(command, out)
        self.put("customers.csv", "a\n")
        entry = {"name": "keep-customers", "files": "customers.csv", "never": "delete", "reason": said + ".",
                 "fix": "Leave it.", "mode": "block"}
        r = self.run_py("setup.py", "--add-check", json.dumps(entry), "--add-rule", said,
                        "--stop", command, "--pass", "cat customers.csv")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRefused(self.bash(command), "keep-customers")


if __name__ == "__main__":
    unittest.main()
