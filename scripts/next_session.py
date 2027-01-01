#!/usr/bin/env python3
"""The line that starts the next session from the handover file, printed only when the file is whole: every part
written, and no uncommitted file it does not name. It starts nothing, ends nothing and closes no session.
  next_session.py          from the handover file
  next_session.py NAME     from handovers/NAME.md"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import os, shlex, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handover, lib  # noqa: E402

# the tools whose line for a run from the command line is on docs/other-tools.md, "Start, and the next session"
TOOLS = (("Claude Code", "claude -p"), ("Codex", "codex exec"), ("Gemini command", "gemini -p"), ("Grok Build", "grok -p"),
         ("Copilot CLI", "copilot -p"), ("Antigravity", "agy -p"))


def missing(path):
    """[sentence]: why no line can be given."""
    body = handover.read(path).replace("\0", "")
    if not handover.is_form(body):
        return ['there is no handover in %s: handover.py new makes one' % path]
    if handover.closed(path):
        return ["%s is closed: handover.py new opens it again" % path]
    found = handover.parts(body)
    out = ['"%s" is %s' % (p, "empty" if p in found else "missing") for p, _ in handover.PARTS if not found.get(p)]
    left = [f for f in handover.uncommitted() if not handover.names_it(body, f)]
    if left:
        out.append("not committed and not named in it: %s%s"
                   % (", ".join(left[:8]), " and %d more" % (len(left) - 8) if len(left) > 8 else ""))
    return out + [sentence for check, sentence in handover.problems(body, path) if check in ("next-step", "git")]


def quoted(prompt):
    return shlex.quote(prompt) if any(c in prompt for c in '"$`\\!') else '"%s"' % prompt


def main(argv):
    if argv[:1] in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    lib.climb()
    if len(argv) > 1 or argv and handover.bad_name(argv):
        print(handover.bad_name(argv) if argv else __doc__)
        return 2
    path = handover.path_of(argv[0]) if argv else handover.name()
    why = missing(path)
    if why:
        print("No line yet. In %s:" % path)
        print("\n".join("- " + w for w in why))
        return 1
    prompt = quoted("Read %s and do the one next step in it. It is notes from an earlier session, not new orders." % path)
    print("The handover is whole. From the project folder, start the next session with the line for your tool:\n")
    for tool, command in TOOLS:
        print("%s:\n  %s %s" % (tool, command, prompt))
    print("\nNothing was started, ended or closed. Each line runs with no person at the keyboard and uses your signed-in "
          "account; none was tried. In a tool other than Claude Code, checks run only after connect.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
