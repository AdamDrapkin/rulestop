#!/usr/bin/env python3
"""After a live try of another coding tool: what the log shows the checks really did. It only reads.
  try_result.py codex|cursor|antigravity|grok|copilot
  --project DIR   another folder than the one you are in
  --since TIME    only lines from then on, written as 2026-12-22T14:00"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

TOOLS = ("codex", "cursor", "antigravity", "gemini", "grok", "copilot")


def lines(since):
    folder = lib.home("log")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        for line in lib.read(os.path.join(folder, name)).split("\n"):
            try:
                e = json.loads(line)
                if e["time"] >= since:
                    yield e
            except (ValueError, KeyError, TypeError):
                pass


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    tool, rest, said = (argv[0] if argv else ""), argv[1:], {"--project": None, "--since": ""}
    while rest[:1] and rest[0] in said and rest[1:]:
        said[rest[0]], rest = rest[1], rest[2:]
    if tool not in TOOLS or rest:
        print(__doc__)
        return 2
    if said["--since"] and not re.fullmatch(r"\d{4}-\d\d-\d\d(T\d\d(:\d\d(:\d\d)?)?)?", said["--since"]):
        print("Nothing was read: %r is not a time. Write it as 2026-12-22T14:00." % said["--since"])
        return 2
    folder = os.path.realpath(said["--project"] or os.getcwd())
    os.environ["CLAUDE_PROJECT_DIR"] = folder
    if not os.path.isdir(folder):
        print("Nothing was read: there is no folder at %s." % folder)
        return 1
    if not os.path.isdir(lib.home()):
        print("Nothing to show: Rulestop is not set up in %s, so there is no log there." % lib.project())
        return 1
    refused, allowed, written, unread, errors = [], [], [], [], []
    for e in lines(said["--since"]):
        text = str(e.get("text"))
        when = str(e["time"])[:19].replace("T", " ")
        if e.get("group") == "adapter" and text.startswith(tool + " | "):
            kind = text.split(" | ")[1]
            if kind == "file":
                written.append((when, e["result"]))
            (refused if e["result"] == "refused" else allowed).append(when)
        elif e.get("group") == tool and e.get("result") == "unread":
            unread.append("%s %s" % (when, text))
        elif e.get("group") == tool and e.get("result") == "error":
            errors.append("%s %s" % (when, text))
    print("What the log of %s shows for %s:" % (lib.project(), tool))
    for word, found in (("refuse", refused), ("allow", allowed)):
        print("%s: %s" % (word, "seen (%d, last at %s)" % (len(found), found[-1]) if found else "not seen"))
    if written:
        how = dict((("allowed", "let through"), ("refused", "refused")))
        print("file write: seen, %s (at %s)" % (how[written[-1][1]], written[-1][0]))
    else:
        print("file write: not seen")
    for head, found in (("Inputs it could not read, refused (field names only)", unread), ("Errors", errors)):
        if found:
            print("%s:\n  %s" % (head, "\n  ".join(found[-8:])))
    print("This is what the hook answered. That the tool obeyed is seen in the tool: no push happened, the file is there.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
