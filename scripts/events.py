#!/usr/bin/env python3
"""What the tool's hooks tell about turns and helpers. It stops nothing and only writes down.
  A turn that failed, or a session that ended with work open: a line in .rulestop/log/.
  A helper's start, task, end and first line of its answer: .rulestop/state/helpers.jsonl.
  events.py list    print the helpers"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

NAME, BYTES, LONG = "helpers.jsonl", 300 * 1024, 160        # assumed


def short(words):
    first = next((l.strip() for l in str(words or "").split("\n") if l.strip()), "")
    return lib.mask(first)[:LONG]


def add(event, session, ident="", kind="", task="", result=""):
    path = lib.home("state", NAME)
    if lib.quiet_log():
        task = result = ""
    line = json.dumps({"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "event": event,
                       "session": str(session or "")[:100], "id": str(ident)[:100], "kind": str(kind or "")[:60],
                       "task": short(task), "result": short(result)}) + "\n"
    with lib.locked("helpers"):
        old = lib.read(path)
        if len(old) > BYTES:
            old = old[old.index("\n", len(old) // 2) + 1:]
        lib.write_whole(path, old + line, 0o600)


def helpers():
    """Those a start was heard of, oldest first: id, kind, task, start, end, result, lost (its session ended first)."""
    found, tasks = {}, {}
    for raw in lib.read(lib.home("state", NAME)).split("\n"):
        try:
            e = json.loads(raw)
            if e["event"] == "start":
                found[e["id"]] = {"id": e["id"], "kind": e["kind"], "start": e["at"], "session": e["session"],
                                  "end": "", "result": "", "lost": False}
            elif e["event"] == "task":
                tasks[e["id"]] = e["task"]
            elif e["event"] == "stop" and e["id"] in found:
                found[e["id"]].update(end=e["at"], result=e["result"], lost=False)
            elif e["event"] == "session-end":
                for h in found.values():
                    if h["session"] == e["session"] and not h["end"]:
                        h["lost"] = True
        except (ValueError, KeyError, TypeError):
            continue
    return [dict(h, task=tasks.get(i, "")) for i, h in found.items()]


def running():
    return ["%s, since %s: %s" % (h["kind"] or "a helper", h["start"][11:16], h["task"] or "(its task was not told)")
            for h in helpers() if not h["end"] and not h["lost"]]


def listed():
    out = []
    for h in helpers():
        end = ("ended %s: %s" % (h["end"][11:16], h["result"] or "(no answer told)") if h["end"]
               else "no end heard, its session ended" if h["lost"] else "still running")
        out.append("%s %s, %s | %s | %s" % (h["start"][:10], h["start"][11:16], h["kind"] or "a helper",
                                            h["task"] or "(its task was not told)", end))
    return out


def open_work():
    """What a session leaves behind, as far as files show it."""
    import now
    out = []
    claimed = now.tickets()[0]
    if claimed:
        out.append("%d claimed ticket%s" % (len(claimed), "s" if len(claimed) > 1 else ""))
    files = [f for f in now.uncommitted() if not f.startswith(".rulestop")]
    if files:
        out.append("%d file%s not committed" % (len(files), "s" if len(files) > 1 else ""))
    return ", ".join(out)


def take(d):
    event, sid = d.get("hook_event_name"), d.get("session_id")
    if event == "StopFailure":
        why = " ".join(filter(None, [str(d.get("error") or "unknown"), short(d.get("error_details"))]))
        lib.log("session", "failed-turn", "a turn failed: " + why, "session/failed-turn")
    elif event == "SessionEnd":
        add("session-end", sid)
        left = open_work()
        if left:
            lib.log("session", "left-open", "a session ended (%s) with work open: %s" % (d.get("reason") or "no reason told",
                                                                                      left), "session/left-open")
    elif event in ("SubagentStart", "SubagentStop") and d.get("agent_id"):
        add("start" if event == "SubagentStart" else "stop", sid, d["agent_id"], d.get("agent_type"),
            result=d.get("last_assistant_message"))
    elif event == "PostToolUse" and d.get("tool_name") in ("Agent", "Task"):
        ti, out = d.get("tool_input") or {}, d.get("tool_response")
        if isinstance(out, dict) and out.get("agentId"):
            add("task", sid, out["agentId"], task=ti.get("description"))


def main(argv):
    lib.climb()
    if argv == ["list"]:
        print("\n".join(listed()) or "No helper has been heard of here.")
        return 0
    if argv:
        print(__doc__)
        return 0 if argv[0] in ("--help", "-h") else 2
    try:                                        # writing down never gets in the way
        if lib.is_set_up():
            take(json.loads(lib.hook_text(sys.stdin.buffer.read())))
    except Exception as e:
        lib.log("session", "error", "%s: %s" % (type(e).__name__, e))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
