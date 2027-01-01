#!/usr/bin/env python3
"""Would this command be stopped, by which check, and why. The line is read the way the hook reads it and is never
run or handed to a shell. Asking changes nothing: no reason you logged is used up and nothing goes into the log.

    python3 would.py 'git push'          (single quotes, so your own shell leaves the line alone)
    python3 would.py                     (then type or paste the line)"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import builtins, contextlib, io, json, os, shlex, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ahead, guard, lib  # noqa: E402

BROKE = []


def change_nothing():
    """Every way the checks have of writing is made to write nowhere, for the rest of this run."""
    class Unsaved(lib.State):                     # reads what is there and keeps nothing
        def __enter__(self):
            self.unread = False
            try:
                return json.loads(lib.read(self.path) or "{}")
            except ValueError:
                self.unread = True
                return {}

        def __exit__(self, *_):
            return False
    lib.State = Unsaved
    lib.log = lambda group, result, text, *a, **k: BROKE.append(group) if result == "error" else None
    lib.locked = lambda name, *_: contextlib.nullcontext()
    lib.write_whole = lambda *a, **k: None
    lib.keep_private = lambda: None
    real = builtins.open

    def reading(file, mode="r", *a, **k):
        if set(mode) & set("wax+"):
            return io.BytesIO() if "b" in mode else io.StringIO()
        return real(file, mode, *a, **k)
    builtins.open = reading
    # git is asked about the folders the line names; it must not start a program a folder's settings name
    os.environ.update(GIT_OPTIONAL_LOCKS="0", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.fsmonitor",
                      GIT_CONFIG_VALUE_0="false")


def answer(line):
    if not lib.is_set_up():
        return ["No, nothing would stop it: Rulestop is not set up in this project (%s)." % lib.project()]
    d = {"tool_name": "Bash", "tool_input": {"command": line}, "cwd": os.getcwd()}
    stops, notes = [], []
    for f, ceiling in guard.judge(d, d["tool_input"], "Bash"):
        mode = lib.mode(f["group"], f["mode"])
        if mode == "block" and ceiling == "watch":
            mode = "watch"
        if mode != "off":
            name = f.get("check") or f["group"]
            (stops if mode == "block" else notes).append("  %s: %s\n    What to do: %s"
                                                        % (name, f["reason"].replace(name + ": ", "", 1)
                                                           if f["reason"].startswith(name + ": ") else f["reason"], f["fix"]))
    asked = [q for q in [guard.asks(d, d["tool_input"], "Bash")] + ahead.questions(d, d["tool_input"], "Bash") if q]
    if stops:
        out = ["Yes, it would be stopped:"] + stops
    elif asked:
        out = ["It would not be stopped, but Rulestop would ask you first:"] + ["  " + q for q in asked]
    else:
        out = ["No, nothing would stop it."]
    if notes:
        out += ["These would only write it down in the log, not stop it:"] + notes
    if lib.config_problem():
        out.append(lib.config_problem())
    if BROKE:
        out.append("A check could not run here (%s), so this answer may be wrong." % ", ".join(sorted(set(BROKE))))
    out.append("Nothing was run, no logged reason was used and nothing was written. This judges the line now, in this "
               "folder; limits that count a session's own work are not seen from here.")
    return out


def main(argv):
    if argv in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    if not argv and sys.stdin.isatty():       # without this a newcomer faces a blank line
        print("Type or paste the command line, press Enter, then Ctrl-D (on Windows Ctrl-Z, then Enter):",
              file=sys.stderr)
    line = argv[0] if len(argv) == 1 else " ".join(map(shlex.quote, argv)) if argv else sys.stdin.read().strip()
    if not line:
        print("Give the command line to ask about, in single quotes: python3 would.py 'git push'")
        return 2
    change_nothing()
    print("\n".join(answer(line)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
