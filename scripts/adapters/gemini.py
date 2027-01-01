"""the gemini command: its events, its names, its answers and its settings."""
import os

import lib
from .common import held_json, user_file, call, folder_of, mcp_name, tail_rows, off_reason, own_files, refusal

NAME = "gemini"
LIMIT = 15                                       # seconds until we answer ourselves: its hook gets 20
UNSEEN = ("With folder trust on it ignores this file in a folder you have not trusted, and started with --skip-trust it "
          "was seen to load no hooks; neither can be read here.")
FILE = ".gemini/settings.json"
AFTER = ("the gemini command warns before it runs a new or changed project hook. With folder trust on, it ignores this file in an untrusted folder. Look with /hooks panel.")


# Gemini's reading tools by Claude's names, so that a check on reading holds: name -> (Claude's name, field of the path)
GEMINI_READS = {"read_file": ("Read", "file_path"), "grep_search": ("Grep", "dir_path"), "glob": ("Glob", "dir_path"),
                "list_directory": ("Glob", "dir_path")}


def read_calls(name, a, cwd):
    if name == "read_many_files":                    # one Read for each file or pattern it was given
        named = a.get("include") or a.get("paths")
        if isinstance(named, list) and named:
            return [call("Read", {"file_path": os.path.join(cwd, str(p))}) for p in named]
        return [call("Read", dict(a))]
    claude, key = GEMINI_READS[name]
    ti = dict(a)
    where = ti.pop(key, None) or ti.pop("path", None)
    if where:
        ti["file_path" if claude == "Read" else "path"] = os.path.join(cwd, str(where))
    return [call(claude, ti)]


def calls(event, d, cwd):
    name, a = d["tool_name"], d.get("tool_input") or {}
    if name in GEMINI_READS or name == "read_many_files":
        return read_calls(name, a, cwd)
    if name == "run_shell_command":
        return [call("Bash", {"command": str(a["command"])})]
    if name == "write_file":
        return [call("Write", {"file_path": os.path.join(cwd, a["file_path"]), "content": str(a["content"])})]
    if name == "replace":
        edit = {"old_string": str(a["old_string"]), "new_string": str(a["new_string"]),
                "replace_all": bool(a.get("allow_multiple"))}
        return [call("MultiEdit", {"file_path": os.path.join(cwd, a["file_path"]), "edits": [edit]})]
    if name.startswith("mcp_") and not name.startswith("mcp__"):
        return [call("mcp__" + name[4:], a)]
    return [call(name, a)]


def folder(d):
    cwd = folder_of(d)
    if d.get("tool_name") == "run_shell_command":    # it can name the folder it runs in
        cwd = os.path.join(cwd, str((d.get("tool_input") or {}).get("dir_path") or ""))
    return cwd


def after_calls(d, cwd):
    return calls("post", d, cwd)


def answer(why):
    return {"decision": "deny", "reason": why} if why else {}


def ask(question, event, calls, cwd):
    """Seen in its source at 0.74.1 (scheduler.ts); not in its hook page, and not tried."""
    return {"decision": "ask", "reason": question, "systemMessage": question}

# its settings outside the project, where it can be told to run no hook
OFF = off_reason("the gemini command", "its settings.json or trustedFolders.json in ~/.gemini")
SWITCHES = ()
HELD, ABOVE = own_files(lambda: [os.path.join(os.path.expanduser("~"), ".gemini", n) for n in ("settings.json", "trustedFolders.json")])


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    return refusal(calls, cwd, OFF, SWITCHES, HELD, ABOVE, {})


def off():
    out = []
    for where, text in (("~/.gemini/settings.json", user_file(".gemini", "settings.json")),
                        (FILE, lib.read(os.path.join(lib.project(), FILE)))):
        said = held_json(text).get("hooksConfig")
        if not isinstance(said, dict):
            continue
        if said.get("enabled") is False:
            out.append('"hooksConfig.enabled" is false in %s' % where)
        if "rulestop-before-tool" in (said.get("disabled") or []):
            out.append('"hooksConfig.disabled" names our check in %s' % where)
    return out


def hooks(command):
    def entry(event, seconds, **more):               # its time limit is in milliseconds
        return dict(more, type="command", command=command(event), timeout=seconds)
    return {"SessionStart": {"hooks": [entry("start", 20000, name="rulestop-start")]},
            "BeforeTool": {"matcher": "*", "hooks": [entry("pre", 20000, name="rulestop-before-tool")]},
            "AfterTool": {"matcher": "*", "hooks": [entry("post", 10000, name="rulestop-after-tool")]},
            "AfterAgent": {"hooks": [entry("stop", 20000, name="rulestop-reply")]}}


def held(path):
    """(tokens the window holds, 0: the model's size is not in it) from the gemini command's own session file: the counts of
    its last answer. Seen at 0.74.1."""
    for row in reversed(tail_rows(path)):
        if row.get("type") == "gemini" and isinstance(row.get("tokens"), dict):
            total = row["tokens"].get("total")
            if type(total) is int:
                return total, 0
    return 0, 0


def reply(event, d):
    payload = dict(d, last_assistant_message=d.get("prompt_response"), window_held=held(d.get("transcript_path")))
    return payload, lambda out: {"decision": "deny", "reason": out["reason"]} if out.get("decision") == "block" else out


def start(text):
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
# rulestop: whole
