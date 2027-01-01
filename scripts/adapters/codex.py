"""Codex: its events, its names, its answers and its settings."""
import hashlib, json, os, re, shutil, sys, time

import lib
from .common import user_file, call, patch_calls, home_of, off_reason, own_files, refusal

YES_FOR = 600
NAME = "codex"
LIMIT = 15                                       # seconds until we answer ourselves: its hook gets 20
UNSEEN = ("Codex skips a hook until you approve it in /hooks, and loads none in a folder you have not trusted; neither "
          "can be read here.")
FILE = ".codex/hooks.json"
AFTER = ("Codex skips a new hook until you trust it: trust this folder, then open /hooks in Codex and approve these.")


def calls(event, d, cwd):
    name, ti = d["tool_name"], d.get("tool_input")
    if name == "apply_patch":
        return patch_calls(str(ti.get("command") or ti.get("input") or ""), cwd)
    return [call(name, ti)]


def after_calls(d, cwd):
    return calls("post", d, cwd)


def answer(why):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": why}} if why else None


def asked_key(calls, cwd):
    said = [[name, ti.get("command", ti) if isinstance(ti, dict) else ti] for name, ti in calls]
    return hashlib.sha256(json.dumps([os.path.realpath(cwd), said], sort_keys=True, default=str).encode()).hexdigest()


def ask(question, event, calls, cwd):
    """It cannot ask from a hook: the person answers in their own terminal, and that yes counts once."""
    key, now = asked_key(calls, cwd), time.time()
    with lib.State("codex-asked") as st:
        for k in [k for k, v in st.items() if now - v["at"] > YES_FOR]:
            del st[k]
        if st.get(key[:10], {}).get("yes") == key:
            del st[key[:10]]
            return None
        st[key[:10]] = {"at": now, "key": key, "question": question}
    line = '%s "%s" ask %s --project "%s"' % (("py -3" if shutil.which("py") else "python") if os.name == "nt" else "python3", os.path.join(
        lib.PLUGIN, "scripts", "adapt.py").replace("\\", "/"), key[:10], lib.project().replace("\\", "/"))
    return answer("Action stopped: the settings say to ask the person first, and Codex cannot ask from a hook. What to do: "
                  "the person runs this in their own terminal: %s . After their yes, do the same thing again." % line)


def person(number):
    """The line a refusal names. Only a person at a terminal is heard."""
    with lib.State("codex-asked") as st:
        found = st.get(number)
    if not found or time.time() - found["at"] > YES_FOR:
        print("No question waits under %s. Ask the agent to try the action again." % number)
        return 1
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Nothing was answered: run this yourself, in your own terminal.")
        return 1
    print(found["question"])
    try:
        said = input("Type yes to allow it once: ")
    except (EOFError, KeyboardInterrupt):
        said = ""
    with lib.State("codex-asked") as st:
        if said.strip().lower() != "yes" or number not in st:
            st.pop(number, None)
            print("Not allowed.")
            return 1
        st[number] = dict(st[number], yes=st[number]["key"], at=time.time())
    print("Allowed once, for %d minutes. Tell the agent to do it again." % (YES_FOR // 60))
    return 0

# its settings outside the project, where it can be told to run no hook
OFF = off_reason("Codex", "its config.toml")
SWITCHES = (re.compile(r"\bcodex\b[^;&|\n]*\bfeatures\s+disable\s+(?:codex_)?hooks\b"),
            re.compile(r"\bcodex\b[^;&|\n]*\s(?:--disable[\s=]+(?:codex_)?hooks\b|"
                       r"(?:-c|--config)[\s=]+features\.(?:codex_)?hooks\s*=\s*false\b)"))
HELD, ABOVE = own_files(lambda: [os.path.join(home_of("CODEX_HOME", ".codex"), "config.toml")])


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    return refusal(calls, cwd, OFF, SWITCHES, HELD, ABOVE, {})


def off():
    """What can be read here that switches the checks off."""
    text = user_file(".codex", "config.toml")
    section = re.search(r"(?ms)^\s*\[features\]\s*$(.*?)(?=^\s*\[|\Z)", text)
    if section and re.search(r"(?m)^\s*(codex_)?hooks\s*=\s*false\b", section.group(1)):
        return ['"hooks = false" is set under [features] in ~/.codex/config.toml']
    return []


def hooks(command):
    def entry(event, seconds):
        line = command(event)
        more = {"commandWindows": line}      # its shell is cmd.exe or PowerShell: one line both read
        if event == "pre":             # its own limit gives up on a stalled check: the action stops all the same
            more["onFailure"] = "block"
        return dict(more, type="command", command=line, timeout=seconds)
    return {"SessionStart": {"matcher": "startup|clear|compact", "hooks": [entry("start", 20)]},
            "PreToolUse": {"hooks": [entry("pre", 20)]}, "PostToolUse": {"hooks": [entry("post", 10)]},
            "Stop": {"hooks": [entry("stop", 20)]},
            "SubagentStop": {"hooks": [entry("stop", 20)]}}


def reply(event, d):
    """(what the check on a finished reply is given, the answer in this tool's form). The transcript is read for its
    token counts only."""
    payload = dict(d, usage_record=d.get("transcript_path"))
    return payload, lambda out: out


def start(text):
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
# rulestop: whole
