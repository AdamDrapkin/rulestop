#!/usr/bin/env python3
"""The picture setup.py and connect.py print at the end of a first set-up. Run by itself, it prints that picture.
(docs/hero.png is another picture: scripts/hero.mjs draws it.)
  screen.py [--width N] [--color|--no-color] [--ascii]"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

LINE = "Turns the rules your agents forget into checks that can stop them."
TOOLS = ("Claude Code", "Codex", "Grok Build", "Copilot CLI", "Antigravity", "OpenClaw",
         "OpenCode", "Hermes Agent")
# one line a pack, by what a person wants from it; setup's question and the picture both read these
PACKS = (("safety", "lost work, force pushes, leaked keys"), ("honest-reports", '"tests passed" when none ran'),
         ("money", "spending with no approved limit"), ("outreach", "messages with no way to opt out"),
         ("web-pages", "claims your facts file does not hold"), ("handover", '"done" with nothing on what is left'),
         ("door", "questions that wait for you"), ("tickets", "work closed without proof"),
         ("slips", "mistakes with no test yet"), ("disk-care", "old copies that fill your disk"),
         ("read-first", "changes made before reading"),
         ("night-watch", "work that stands still unnoticed"))
# square pixels, six high; each pixel is two cells
PIXEL = {
    "R": ["###.", "#..#", "###.", "#.#.", "#..#", "#..#"], "U": ["#..#", "#..#", "#..#", "#..#", "#..#", ".##."],
    "L": ["#...", "#...", "#...", "#...", "#...", "####"], "E": ["####", "#...", "###.", "#...", "#...", "####"],
    "S": [".###", "#...", ".##.", "...#", "...#", "###."], "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "O": [".##.", "#..#", "#..#", "#..#", "#..#", ".##."], "P": ["###.", "#..#", "#..#", "###.", "#...", "#..."],
}
BOLD, DIM, RED = "1", "2", "31"            # no background: it holds on a dark and on a light terminal


def version():
    with open(os.path.join(lib.PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        return json.load(f)["version"]


def text(width, colour=True, plain=False):
    """The picture for a terminal this wide. plain: no block characters, for one that cannot write them."""
    narrow, solid = width < 80, "#" if plain else "\u2588"

    def paint(words, *codes):
        return "\033[%sm%s\033[0m" % (";".join(codes), words) if colour and codes else words

    def word(letters):
        return [" ".join("".join(solid * 2 if p == "#" else "  " for p in PIXEL[c][r]) for c in letters)
                for r in range(6)]

    out = [""]
    if narrow:                              # only STOP is drawn large; RULE is spelled above it
        out.append("  " + paint("R  U  L  E", BOLD))
        out += ["  " + paint(line.rstrip(), RED, BOLD) for line in word("STOP")]
        out += ["", "  Turns the rules your agents forget", "  into checks that can stop them."]
    else:
        out += ["  " + paint(a, BOLD) + " " + paint(b.rstrip(), RED, BOLD) for a, b in zip(word("RULE"), word("STOP"))]
        out += ["", "  " + LINE]
    out += ["  " + paint("v" + version(), DIM), ""]
    for tag, what, shade in (("You say", '"Never delete my customer list."', (DIM,)), ("Check", "written to stop it", (DIM,)),
                             ("Agent", "rm customers.csv", (DIM,)),
                             ("STOP", "refused before it could run", (RED, BOLD))):
        out.append("  %s%s" % (paint("%-10s" % tag, *shade), what))
    out += ["", "  " + paint("12 packs of ready-made checks" + ("" if narrow else ". Switch on what you need."), BOLD), ""]
    for name, what in PACKS:
        out += ["  " + name, "    " + paint(what, DIM)] if narrow else ["  %-16s%s" % (name, paint(what, DIM))]
    out += ["", "  " + paint("Is it on?", BOLD) + (" " * (2 if narrow else 7)) + "python3 scripts/doctor.py", ""]
    return "\n".join(out)


def cannot_draw():
    try:
        "\u2588".encode(sys.stdout.encoding or "ascii")
        return False
    except (UnicodeError, LookupError):
        return True


def held_by_an_agent():
    """An agent can hold a terminal too: Some say so in the environment."""
    return bool(os.environ.get("CLAUDECODE") or os.environ.get("GEMINI_CLI"))


def read_by_a_person():
    """A terminal a person looks at, and one that can draw: TERM=dumb says it cannot."""
    return sys.stdout.isatty() and not held_by_an_agent() and os.environ.get("TERM") != "dumb"


def show():
    """Print it, to a person's terminal only: a program that reads the output gets none of it."""
    if read_by_a_person():
        print(text(shutil.get_terminal_size((80, 24)).columns, not os.environ.get("NO_COLOR"), cannot_draw()))


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    width, k = None, 0
    while k < len(argv):
        if argv[k] == "--width":
            number = (argv[k + 1:k + 2] or [""])[0]
            if not (number.isascii() and number.isdigit()):
                print("--width needs a number after it, such as --width 60.")
                return 2
            width, k = int(number), k + 2
            continue
        if argv[k] not in ("--color", "--no-color", "--ascii"):
            print("%r is not an option of screen.py.\n\n%s" % (argv[k], __doc__))
            return 2
        k += 1
    if width is None:
        width = shutil.get_terminal_size((80, 24)).columns
    colour = "--color" in argv or (sys.stdout.isatty() and "--no-color" not in argv and not os.environ.get("NO_COLOR"))
    print(text(width, colour, "--ascii" in argv or cannot_draw()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
