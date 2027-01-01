#!/usr/bin/env python3
"""Rules the person marks in RULES.md as always with the agent. In a row, "[always]" is for every session and helper,
"[always: checker, builder]" only for those roles. Given at a session's start, again after a summary, and to each
helper at its start. No mark, nothing is said."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

WORDS = 200                                     # assumed: more than this is not kept in mind
MARK = re.compile(r"(?i)\[always(?::([^\]]*))?\]")


def marked(role):
    """[(id, text)] of the live rules marked for everyone or for this role."""
    out = []
    for rid, cells in lib.live_rules():
        found = list(MARK.finditer(" | ".join(cells)))
        if found and len(cells) > 1 and any(m.group(1) is None or role and role in map(lib.short_role, m.group(1).split(","))
                                           for m in found):
            out.append((rid, " ".join(lib.mask(MARK.sub("", cells[1])).split())))
    return out


def given(role):
    lines, left, words = [], [], 0
    for rid, text in marked(role):
        n = len(text.split())
        if words + n > WORDS:
            left.append(rid)
        else:
            words += n
            lines.append("- %s: %s" % (rid, text))
    if not lines and not left:
        return ""
    if left:
        lines.append("Left out, over %d words: %s%s. Read them in RULES.md." % (
            WORDS, ", ".join(left[:10]), " and %d more" % (len(left) - 10) if len(left) > 10 else ""))
    return "\n".join(["Rules of the person that always hold here (RULES.md):"] + lines)


def main():
    try:                                        # nothing here may get in the way of a start
        lib.climb()
        d = json.loads(lib.hook_text(sys.stdin.buffer.read()) or "{}")
        text = given(lib.role(d)) if lib.is_set_up() else ""
        event = d.get("hook_event_name") or "SessionStart"
        # a mistake in the settings is said here, once, and after this only where it holds an action
        problem = lib.config_problem() if event == "SessionStart" and lib.is_set_up() else ""
        if text or problem:
            out = {"hookSpecificOutput": {"hookEventName": event,
                                          "additionalContext": "\n\n".join(x for x in (problem, text) if x)}}
            if problem:
                out["systemMessage"] = "rulestop: " + problem
            print(json.dumps(out))
    except Exception as e:
        sys.stderr.write("rulestop: the marked rules were not given: %s\n" % type(e).__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
