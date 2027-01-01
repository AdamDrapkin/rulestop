#!/usr/bin/env python3
"""The session's own record: after each action one line in .rulestop/state/session-record.jsonl, in one form for every
tool. The packs read this, so that nothing hangs on one maker's transcript. It holds when, which tool, which session,
what was called, with what (shortened; no key and no file content), and whether it failed. Only the owner reads it,
git does not take it, and the checks keep the agent from writing it (it is inside .rulestop/).
As a program it is Claude Code's hook after an action: it prints nothing and always ends 0."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

NAME = "session-record.jsonl"
DAYS, BYTES = 30, 5 * 1024 * 1024        # both assumed
KEEP = 4 * 1024 * 1024                   # what is left after a cut for size, so that it is not cut at every line
UNKNOWN = "result not given"
SHELLS = ("Bash", "PowerShell", "Monitor")
PATHS = ("file_path", "notebook_path", "path", "filePath", "file")
COST = re.compile(r'"(total_cost_usd|cost_usd)\\*"\s*:\s*(\d+(?:\.\d+)?)')
HEREDOC = re.compile(r"<<[-~]?[ \t]*\\?[\"']?([A-Za-z_]\w*)")
QUOTED = re.compile(r"(-[a-z]*c\s+)?('[^']*'|\"(?:\\.|[^\"\\])*\")", re.S)
SECRETS = (re.compile(r"(?i)\b(\w*(?:key|token|secret|passw(?:or)?d|pwd)\w*=)[^\s;&|]+"),
           re.compile(r"(\w+://)[^/\s:@]+:[^/\s@]+@"),
           re.compile(r"()(?<![A-Za-z0-9_/.-])(?=[A-Za-z0-9_+=-]*\d)(?=[A-Za-z0-9_+=-]*[A-Za-z])[A-Za-z0-9_+=-]{32,}"))


def path():
    return lib.shared("state", NAME)


def clean(command):
    """A command without what it writes: no heredoc body, no long quoted text (a "-c" script stays), no secret."""
    out, until = [], []
    for line in str(command)[:20000].split("\n"):
        if until:
            if line.strip() == until[0]:
                until.pop(0)
            continue
        out.append(line)
        until = HEREDOC.findall(line)
    text = QUOTED.sub(lambda m: m.group(0) if m.group(1) or len(m.group(2)) <= 42 else m.group(2)[0] + "…" + m.group(2)[0],
                      "\n".join(out))
    text = text[:4000]
    for pattern in SECRETS:
        text = pattern.sub(r"\1…", text)
    text = " ; ".join(line.strip() for line in lib.mask(text).split("\n") if line.strip())
    return text if len(text) <= 600 else text[:400] + " … " + text[-190:]


def short(name, ti):
    """What a call was made with. A command and a path are kept; of any other value only that there was one."""
    if not isinstance(ti, dict):
        return {}
    if name in SHELLS:
        out = {"command": clean(ti.get("command") or "")}
        return dict(out, run_in_background=True) if ti.get("run_in_background") else out
    out = {}
    for key, value in list(ti.items())[:20]:
        if value and re.fullmatch(r"[A-Za-z_]\w{0,39}", str(key)):
            out[key] = lib.mask(value)[:300] if key in PATHS and isinstance(value, str) else "…"
    return out


def cost(response):
    """The cost a result states, as a number. Nothing else of a result is looked at or kept."""
    if response is None:
        return None
    return stated(response if isinstance(response, str) else json.dumps(response))


def stated(text):
    """What the costs written in one result add up to, or None. A command can run several paid programs; one run can
    say its cost under both names, so the second name is read only where the first is not there."""
    found = COST.findall(text)
    for name in ("total_cost_usd", "cost_usd"):
        values = [float(value) for key, value in found if key == name]
        if values:
            return sum(values)
    return None


def cut(target):
    """Lines older than DAYS go; past BYTES the oldest go."""
    with open(target, "rb") as f:
        lines = f.read().splitlines(True)
    oldest, kept, size = time.time() - DAYS * 86400, [], 0
    for line in reversed(lines):
        m = re.match(rb'\{"t": (\d+)', line)
        size += len(line)
        if not m or int(m.group(1)) < oldest or size > KEEP:
            break
        kept.append(line)
    lib.write_whole(target, b"".join(reversed(kept)), 0o600)


def idle_checks():
    """The person's checks the guard is not running now ("kill", or off): what is done meanwhile is no use of them."""
    try:
        cfg = lib.config()
        if not (cfg.get("kill") or "off" in (cfg.get("groups") or {}).values()
                or '"off"' in lib.read(lib.home("checks.json"))):
            return []
        import guard
        return [c["name"] for c in guard.load_checks() if cfg.get("kill") or guard.standing(c) == "off"]
    except Exception:
        return []


def add(tool, session, calls):
    """calls: [(name, input, failed: True, False or None for not known, cost or None)]. Never raises."""
    try:
        if not calls or not os.path.isdir(lib.home()) or lib.bad_link(path()):
            return
        import outside                  # marks the session when the call brought in outside text
        outside.ran(session, calls)
        now, lines, idle = int(time.time()), [], idle_checks()
        for name, ti, failed, paid in calls:
            entry = {"t": now, "tool": tool, "session": str(session or "none")[:100], "name": str(name)[:120],
                     "what": short(str(name), ti), "failed": UNKNOWN if failed is None else bool(failed)}
            if paid is not None:
                entry["cost"] = paid
            if idle:
                entry["idle"] = idle
            lines.append(json.dumps(entry, ensure_ascii=False) + "\n")
        with lib.locked("session-record", lib.shared):
            flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
            handle = os.open(path(), flags, 0o600)
            try:
                os.write(handle, "".join(lines).encode("utf-8", "replace"))
                size = os.fstat(handle).st_size
            finally:
                os.close(handle)
            with open(path(), "rb") as f:
                first = re.match(rb'\{"t": (\d+)', f.read(30))
            if size > BYTES or not first or int(first.group(1)) < now - (DAYS + 1) * 86400:
                cut(path())
    except Exception as e:
        lib.log("record", "error", "%s: %s" % (type(e).__name__, e))


def entries(session=None):
    """The record's lines, oldest first; of one session when one is named."""
    wanted = None if session is None else json.dumps(str(session)[:100], ensure_ascii=False)
    out = []
    for line in lib.read(path()).split("\n"):
        if wanted and wanted not in line:
            continue
        try:
            e = json.loads(line)
            if session is None or e["session"] == str(session)[:100]:
                out.append(e)
        except (ValueError, KeyError, TypeError):
            continue
    return out


def calls(session):
    """[(name, input, failed)] of one session, the form the packs read a transcript into. A result that was not
    given is not a failure."""
    return [(e.get("name") or "", e.get("what") or {}, e.get("failed") is True) for e in entries(session)]


def fed(tool):
    """True when this tool's after-action event has ever written here. Without that, silence proves nothing."""
    return '"tool": %s,' % json.dumps(tool) in lib.read(path())


def main():
    try:
        lib.climb()
        if lib.is_set_up():
            d = json.loads(lib.hook_text(sys.stdin.buffer.read()))
            failed = d.get("hook_event_name") == "PostToolUseFailure"
            add("claude-code", d.get("session_id"),
                [(d["tool_name"], d.get("tool_input"), failed, cost(d.get("tool_response")))])
    except Exception as e:
        if lib.is_set_up():
            lib.log("record", "error", "%s: %s" % (type(e).__name__, e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
