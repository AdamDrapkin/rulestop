#!/usr/bin/env python3
"""Codex, Cursor's file, Antigravity, the gemini command, Grok Build and Copilot CLI. Puts one tool's hook input into the form the checks read, runs the same
checks (guard.py, reply_check.py), and answers in the form that tool documents for a refusal.
  adapt.py codex pre|stop|start --project DIR
  adapt.py cursor pre-shell|pre-mcp|pre-tool|reply|stop|start --project DIR
  adapt.py antigravity pre|stop|start --project DIR
  adapt.py gemini pre|stop|start --project DIR
  adapt.py grok pre|stop --project DIR
  adapt.py copilot pre|stop|start --project DIR
  adapt.py openclaw pre|post|stop --project DIR       (asked by the plugin in openclaw/)
  adapt.py hermes pre|post|stop --project DIR         (asked by the plugin in hermes/)
  adapt.py opencode pre|post --project DIR            (asked by the plugin in opencode/)
  adapt.py TOOL post|post-fail --project DIR     after an action: one line in the session's record (record.py)
connect.py writes these commands into a project, and hooks/codex.json holds Codex's plugin form of them
(--plugin); nobody types them. A person types one other line, the one a Codex refusal names:
  adapt.py ask NUMBER --project DIR"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, hashlib, io, json, os, re, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib, adapters  # noqa: E402
from adapters.common import CANNOT_ASK, NO_RUN, folder_of, raw_input, session_of  # noqa: E402

UNREAD = "Action stopped: the check could not read it. What to do: tell the person."
LATE = "Action stopped: the check did not answer in time. What to do: try it once more, then tell the person."
SPOKE = threading.Lock()                             # one answer is written: ours in time, or the one for being late


def give_up(tool):
    """A stalled check, or an input that never ends: most tools let the action run when a hook is late."""
    if SPOKE.acquire(blocking=False):
        sys.__stdout__.write(json.dumps(adapters.ALL[tool].answer(LATE)) + "\n")
        sys.__stdout__.flush()
        os._exit(0)


def speak(text):
    if SPOKE.acquire(timeout=5):
        sys.stdout.write(text)
        sys.stdout.flush()


def captured(make):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        make()
    return said.getvalue()


def run(script, payload, door="alone"):
    """door names the hook that asks. Grok Build and Copilot CLI run other tools' hook files beside their own,
    so one of theirs and Claude Code's may share one logged reason for one action; the others stand alone."""
    env = dict(os.environ, RULESTOP_DOOR=door)
    return subprocess.run([sys.executable, "-BEsS", os.path.join(HERE, script)], input=json.dumps(payload),
                          capture_output=True, text=True, timeout=12, env=env, encoding="utf-8", errors="replace")


def verdict(r):
    """("deny", why), ("ask", question), or None. Only silence or a plain note lets an action through."""
    if r.returncode:
        return "deny", (r.stderr.strip() if r.returncode == 2 else "") or NO_RUN
    if not r.stdout.strip():
        return None
    try:
        out = json.loads(r.stdout)
        if not out or set(out) - {"systemMessage", "hookSpecificOutput"}:
            return "deny", UNREAD
        answer = out.get("hookSpecificOutput", {})
        decision = answer.get("permissionDecision")
        if decision is None:
            return None
        reason = str(answer.get("permissionDecisionReason") or "")
        if decision == "ask":
            return "ask", reason or CANNOT_ASK
        return "deny", (reason if decision == "deny" else "") or UNREAD
    except (ValueError, TypeError, AttributeError):
        return "deny", UNREAD


# the line a Codex refusal names answers its question: it is the person's, so no agent may start it
ANSWERS = re.compile(r"adapt(\.py)?\b[^;&|\n]*\sask\b")
PERSON_ONLY = ("Action stopped: that line answers Rulestop's own question, which is only the person's to do. "
               "What to do: ask the person to run it in their own terminal.")


def kind_of(calls):
    names = {name for name, _ in calls}
    if names & {"Write", "Edit", "MultiEdit"}:
        return "file"
    return "shell" if names & {"Bash", "PowerShell"} else "other"


def refusal(tool, event, d, door="alone"):
    """(None or ("deny"|"ask", words), the calls, the folder). What was checked is written down for try_result.py."""
    mod = adapters.ALL[tool]
    cwd = getattr(mod, "folder", folder_of)(d)
    calls, said = mod.calls(event, d, cwd), None
    held = getattr(mod, "refuse", None)          # what only this tool's own layout lets be seen
    held = held(calls, cwd) if held else None
    if held:
        said = "deny", held
    for name, ti in [] if held else calls:
        if name in ("Bash", "PowerShell") and ANSWERS.search(re.sub("[\"'\\\\`^]", "", str(ti.get("command")))):
            said = "deny", PERSON_ONLY
            break
        found = verdict(run("backstop.py", {"hook_event_name": "PreToolUse", "session_id": session_of(d),
                                            "cwd": cwd, "tool_name": name, "tool_input": ti}, door))
        if found and (found[0] == "deny" or not said):     # a refusal of any call wins over a question
            said = found
        if said and said[0] == "deny":
            break
    passed = getattr(mod, "passed", None)        # a tool whose action may be part of a line: what went through
    if passed and not (said and said[0] == "deny"):
        passed(d)
    lib.log("adapter", {None: "allowed", "deny": "refused", "ask": "asked"}[said and said[0]],
            "%s | %s" % (tool, kind_of(calls)))
    ran(tool)
    return said, calls, cwd


def check(tool, event, d, door="alone"):
    """The whole answer before an action, in the tool's form."""
    said, calls, cwd = refusal(tool, event, d, door)
    if said and said[0] == "ask":
        return say(adapters.ALL[tool].ask(said[1], event, calls, cwd))
    answer(tool, said and said[1])


# ---------- after an action: what goes into the session's record ----------
def after_calls(tool, d, cwd):
    """The calls of an action that has run, in the form the checks read. A shape not known here is written under
    the tool's own name: the record says what was seen, and nothing is refused."""
    try:
        return adapters.ALL[tool].after_calls(d, cwd)
    except (KeyError, TypeError, ValueError, AttributeError):
        name = (d.get("toolCall") or {}).get("name") if tool == "antigravity" else d.get("toolName", d.get("tool_name"))
        a = raw_input(d)
        return [adapters.common.call(str(name), a if isinstance(a, dict) else {})] if name else []


EXIT_SAID = re.compile(r"(?im)^\W{0,3}(?:exit code:|process exited with code|<?exited with exit code)\s*(\d+)")


def exit_code(value, deep=True):
    """The exit status a result states, or None."""
    if isinstance(value, str) and value.startswith("{"):
        try:
            value = json.loads(value)
        except ValueError:
            pass
    if isinstance(value, str):
        found = EXIT_SAID.findall(value)
        return int(found[-1]) if found else None
    if not isinstance(value, dict):
        return None
    for key in ("exit_code", "exitCode"):
        if type(value.get(key)) is int:
            return value[key]
    for key in ("metadata", "data", "llmContent", "text_result_for_llm", "textResultForLlm", "output"):
        found = exit_code(value.get(key), False) if deep else None
        if found is not None:
            return found
    return None


def failed(tool, event, d, shell):
    """True, False, or None when the tool does not say. What each sends is by its maker's page (record in the
    handoff what was not confirmed)."""
    if event == "post-fail" or (tool == "antigravity" and d.get("error")):
        return True
    said = next((d[k] for k in ("tool_response", "toolResult", "tool_result", "tool_output", "result") if k in d), None)
    if isinstance(said, dict) and (said.get("is_error") or said.get("isError") or said.get("error")
                                   or said.get("success") is False):
        return True
    if not shell:
        return False
    code = exit_code(said)
    if code is not None:
        return code != 0
    # the gemini command writes an "Exit Code" line only when it is not 0 (its shell tool's source)
    return False if tool == "gemini" and said is not None else None


def note(tool, event, d):
    import record
    mod = adapters.ALL[tool]
    cwd = getattr(mod, "folder", folder_of)(d)
    paid = record.cost(next((d[k] for k in ("tool_response", "toolResult", "tool_result", "tool_output", "result")
                             if k in d), None))
    calls = after_calls(tool, d, cwd)
    said = getattr(mod, "failed", None)          # a tool whose result has a shape of its own says it itself
    record.add(tool, session_of(d), [(name, ti, said(d, name in ("Bash", "PowerShell")) if said else
                                      failed(tool, event, d, name in ("Bash", "PowerShell")), paid)
                                     for name, ti in calls])


def ran(tool):
    """When a check last ran for a tool, for doctor.py: a hooks file alone does not say the tool starts it."""
    with lib.State("tools-ran") as st:
        mod = adapters.ALL[tool]
        st[tool] = {"at": time.time(), "lines": getattr(mod, "mark", lambda: adapters.common.lines_mark(mod))()}


def say(out):
    if out is not None:
        print(json.dumps(out))


def answer(tool, why):
    # a refusal of the adapter's own asks for it too; one that already says to tell the person stays as it is
    say(adapters.ALL[tool].answer(lib.ask_to_tell(why) if why and "tell the person" not in why.lower() else why))


def reply(tool, event, d):
    """The check on a finished reply. The tool's own record of its calls is not passed on: the checks read Claude
    Code's form of it only, and would call every true report false in another form. They read our own record."""
    payload, out_form = adapters.ALL[tool].reply(event, d)
    if payload is None:
        return
    keep = ("session_id", "cwd", "stop_hook_active", "last_assistant_message", "usage_record", "window_held")
    payload = {k: payload.get(k) for k in keep if k != "usage_record" or k in payload}
    payload["record_tool"] = tool
    r = run("reply_check.py", payload)
    ran(tool)
    say(out_form(json.loads(r.stdout or "{}")))


def start(tool, d):
    """The next step and what was refused here before, at the start of a session (and after a summary where the
    tool asks then), in the form the tool's hook page gives for it."""
    import handover, pins, seen
    source = d.get("source")
    text = "\n\n".join(filter(None, [handover.at_start(source), "" if source == "resume" else seen.at_start(),
                                     pins.given(lib.role(d))]))
    say(adapters.TOOLS[tool].start(text) if text else {})


def once(door, raw, make):
    """Codex can have the project's hooks (connect.py) and the plugin's on at once, and starts both for one event.
    The second one asked waits for the first and gives its answer, so the checks run once. The same event asked
    again by the same one is a new event."""
    key = hashlib.sha256(raw.encode()).hexdigest()
    with lib.State("codex-once") as seen:
        for k in [k for k, v in seen.items() if time.time() - v["at"] > 30]:
            del seen[k]
        old = seen.pop(key, None)
        if old and old["door"] != door:
            return old["said"]
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            make()
        seen[key] = {"at": time.time(), "door": door, "said": said.getvalue()}
        return said.getvalue()


def main(argv):
    tool, event = argv[0], argv[1]
    if "--project" in argv:
        os.environ["CLAUDE_PROJECT_DIR"] = argv[argv.index("--project") + 1]     # how the checks are told the folder
    if tool == "ask":                                # the person's answer to a question Codex could not ask
        return adapters.codex.person(event)
    if "--plugin" in argv:                           # Codex's plugin: the folder is the one the session is in
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
    before = event.startswith("pre")
    if before and tool in adapters.ALL:
        late = threading.Timer(adapters.ALL[tool].LIMIT, give_up, [tool])
        late.daemon = True
        late.start()
    try:
        if not lib.is_set_up():
            if before:
                answer(tool, None)
            return 0
        raw = lib.hook_text(sys.stdin.buffer.read())
        d = json.loads(raw)

        def handle():
            if event.startswith("post"):
                seen_as = "grok" if tool == "cursor" and adapters.grok.shaped(d) else tool
                note(seen_as, event, d)
                if tool in ("antigravity", "gemini", "cursor", "openclaw", "hermes", "opencode"):
                    print("{}")
                return
            if not before:
                return start(tool, d) if event == "start" else reply(tool, event, d)
            door = tool if tool in ("grok", "copilot") else "alone"
            seen_as = tool
            if tool == "cursor" and adapters.grok.shaped(d):      # Grok Build reads Cursor's hooks file too
                seen_as, door = "grok", "grok-cursor:" + event
            check(seen_as, event, d, door)
        speak(once("plugin" if "--plugin" in argv else "project", event + raw, handle) if tool == "codex"
              else captured(handle))
    except Exception as e:
        lib.log(tool, "error", "%s: %s" % (type(e).__name__, e))
        if before:
            speak(captured(lambda: answer(tool, UNREAD)))
        elif not event.startswith("post") or tool in ("antigravity", "gemini", "cursor"):
            print('{"decision": "allow"}' if (tool, event) == ("antigravity", "stop") else "{}")                              # a finished reply is never held up by an error
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
