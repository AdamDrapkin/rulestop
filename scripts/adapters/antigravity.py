"""Antigravity: its events, its names, its answers and its settings."""
import json, os

import lib
from .common import held_json, Unread, call, field_names, folder_of, last_reply, mcp_name, session_of

NAME = "antigravity"
LIMIT = 15                                       # seconds until we answer ourselves: its hook gets 20
UNSEEN = "In Restricted Mode it skips a project's hooks until you trust the folder, which cannot be read here."
FILE = ".agents/hooks.json"
AFTER = ("Antigravity runs project hooks in a trusted folder: trust this folder when it asks. Look with /hooks.")


# Antigravity's reading tools by Claude's names. Its hook page gives read_file {Path}; the others are in the list of
# tools a session of it named, with their fields not given, so a path is looked for among what they were handed
ANTIGRAVITY_READS = {"read_file": "Read", "view_file": "Read", "grep_search": "Grep", "find_by_name": "Glob",
                     "list_dir": "Glob"}


def read_calls(name, a, cwd):
    claude, ti = ANTIGRAVITY_READS[name], dict(a)
    path = a.get("Path") or next((v for v in a.values() if isinstance(v, str) and 0 < len(v) < 500 and "\n" not in v
                                  and os.path.exists(os.path.join(cwd, v))), None)
    if isinstance(path, str):
        ti.pop("Path", None)
        ti["file_path" if claude == "Read" else "path"] = os.path.join(cwd, path)
    elif claude == "Read":                           # which file it reads cannot be told
        raise Unread("%s, fields %s" % (name, field_names(a)))
    return [call(claude, ti)]


def calls(event, d, cwd):
    name, a = d["toolCall"]["name"], d["toolCall"].get("args") or {}
    if name in ANTIGRAVITY_READS:
        return read_calls(name, a, cwd)
    path = a.get("Path") or a.get("TargetFile")
    if name == "run_command":
        out = str(a.get("BypassSandbox")).lower() == "true"     # said by the field Claude Code uses
        return [call("Bash", dict({"command": str(a["CommandLine"])}, **({"dangerouslyDisableSandbox": True} if out else {})))]
    if name == "manage_task":                        # text typed into a command that is already running
        return [call("Bash", {"command": str(a.get("Input") or "")})] if a.get("Action") == "send_input" else []
    if name in ("write_file", "write_to_file"):
        text = str(a.get("Content", a.get("CodeContent")) or "")
        if a.get("Append"):
            return [call("Edit", {"file_path": os.path.join(cwd, path), "old_string": "", "new_string": text})]
        return [call("Write", {"file_path": os.path.join(cwd, path), "content": text})]
    if name in ("edit_file", "replace_file_content", "multi_replace_file_content"):
        chunks = a.get("ReplacementChunks") or [a]
        edits = [{"old_string": c.get("Target", c.get("TargetContent")) or "",
                  "new_string": c.get("Replacement", c.get("ReplacementContent")) or "",
                  "replace_all": bool(c.get("AllowMultiple"))} for c in chunks]
        return [call("MultiEdit", {"file_path": os.path.join(cwd, path), "edits": edits})]
    if name == "invoke_subagent":                    # one start for each entry of its list
        helpers = [h for h in a.get("Subagents") or [] if isinstance(h, dict)]
        if helpers:
            return [call("Task", {"prompt": str(h.get("Prompt") or ""), "subagent_type": str(h.get("TypeName") or ""),
                                  "description": str(h.get("Role") or "")}) for h in helpers]
    if name == "call_mcp_tool":
        args = a.get("Arguments")
        args = json.loads(args) if isinstance(args, str) else args
        return [call(mcp_name(a["ServerName"], a["ToolName"]), args or {})]
    if name.startswith("mcp_") and not name.startswith("mcp__"):
        return [call("mcp__" + name[4:], a)]
    return [call(name, a)]


def after_calls(d, cwd):
    return calls("post", d, cwd)


def answer(why):
    return {"decision": "deny", "reason": why} if why else {}


def ask(question, event, calls, cwd):
    return {"decision": "force_ask", "reason": question}      # plain "ask" is passed over after an "Always Allow"


def off():
    named = held_json(lib.read(os.path.join(lib.project(), FILE))).get("rulestop")
    if isinstance(named, dict) and named.get("enabled") is False:
        return ['"enabled": false is set on "rulestop" in %s' % FILE]
    return []


def hooks(command):
    def entry(event, seconds):
        return {"type": "command", "command": command(event), "timeout": seconds}
    return {"SessionStart": [entry("start", 20)], "PreToolUse": [{"matcher": "*", "hooks": [entry("pre", 20)]}],
            "PostToolUse": [{"matcher": "*", "hooks": [entry("post", 10)]}], "Stop": [entry("stop", 20)]}


def reply_line(e, text, settled):
    """Its page does not give the form of these lines: the fields other projects found (not confirmed here)."""
    if str(e.get("source")).startswith("USER"):
        return "", False
    if e.get("source") == "MODEL" and str(e.get("type")) == "PLANNER_RESPONSE" and e.get("content"):
        return str(e["content"]), True
    return text, settled


def reply(event, d):
    text = "" if d.get("terminationReason") == "USER_CANCELED" else last_reply(d.get("transcriptPath"), reply_line, False)
    # its "continuationActive" is reported to stay false, so the count of send-backs is not started over by it
    payload = {"session_id": session_of(d), "cwd": folder_of(d), "last_assistant_message": text}
    return payload, lambda out: ({"decision": "continue", "reason": out["reason"]} if out.get("decision") == "block"
                                 else {"decision": "allow"})


def start(text):
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}
# rulestop: whole
