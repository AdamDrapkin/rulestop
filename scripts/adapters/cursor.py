"""Cursor: its events, its names, its answers and its settings."""
import json, os

import lib
from .common import CANNOT_ASK, call, mcp_name, raw_input, shell_call

NAME = "cursor"
LIMIT = 15                                       # seconds until we answer ourselves: its hook gets 20
UNSEEN = "Cursor runs a project's hooks only in a workspace you trust, which cannot be read here."
FILE = ".cursor/hooks.json"
EARLIER = ("Shell",)                              # its page's other tool type with an event of its own
READS = ("Read", "Grep")                         # judged for what they would show, a private key above all
AFTER = ("Cursor runs project hooks in a trusted folder: trust this folder when it asks.")


def calls(event, d, cwd):
    if event == "pre-shell":
        return [call("Bash", {"command": str(d["command"])})]
    if event == "pre-mcp":
        ti = d.get("tool_input")
        ti = json.loads(ti) if isinstance(ti, str) else ti
        return [call(mcp_name(d.get("mcp_server_name") or "server", d["tool_name"]), ti or {})]
    name, ti = d["tool_name"], d.get("tool_input") or {}
    # shell and connected tools have their own events
    if name in EARLIER or name.startswith("MCP:"):
        return []
    if name in READS:                                # under the names Claude Code's tools give these
        path = ti.get("file_path") or ti.get("path") or ti.get("target_file")
        if not path:
            return [call(name, ti)]
        path = os.path.join(cwd, os.path.expanduser(path))
        return [call(name, dict(ti, file_path=path) if name == "Read" else dict(ti, path=path))]
    if name not in ("Write", "Delete"):              # a new or renamed tool is judged by what it was handed
        return [call(name, ti)]
    path = ti.get("file_path") or ti.get("path") or ti.get("target_file")
    if not path:
        raise ValueError("no file named")
    path = os.path.join(cwd, os.path.expanduser(path))
    if name == "Delete":
        return [shell_call("rm", "--", path)]
    text = ti.get("content", ti.get("contents"))
    if text is not None:
        return [call("Write", {"file_path": path, "content": text})]
    edits = ti.get("edits") or ([ti] if ti.get("old_string") else [])
    return [call("MultiEdit", {"file_path": path, "edits": edits})]


def after_calls(d, cwd):
    name, ti = d["tool_name"], raw_input(d) or {}
    if name == "Shell":
        return [call("Bash", {"command": str(ti.get("command") or "")})]
    if name.startswith("MCP:"):                      # its server is not named here
        return [call(mcp_name(d.get("mcp_server_name") or "server", name[4:]), ti)]
    if name in ("Write", "Delete"):
        return calls("pre-tool", d, cwd)
    path = ti.get("file_path") or ti.get("path") or ti.get("target_file")
    return [call(name, {"file_path": os.path.join(cwd, os.path.expanduser(path))} if path else ti)]


def answer(why):
    return {"permission": "deny", "user_message": lib.without_tell(why), "agent_message": why} if why else {"permission": "allow"}


def ask(question, event, calls, cwd):
    if event not in ("pre-shell", "pre-mcp"):        # on preToolUse its page says "ask" is not enforced
        return answer(CANNOT_ASK)
    return {"permission": "ask", "user_message": question, "agent_message": question}


def off():
    return []


def hooks(command):
    def entry(event, seconds, **more):
        return dict(more, type="command", command=command(event), timeout=seconds)
    return {"sessionStart": entry("start", 20),
            "beforeShellExecution": entry("pre-shell", 20, failClosed=True),
            "beforeMCPExecution": entry("pre-mcp", 20, failClosed=True),
            "preToolUse": entry("pre-tool", 20, failClosed=True),
            "postToolUse": entry("post", 10), "postToolUseFailure": entry("post-fail", 10),
            "afterAgentResponse": entry("reply", 20), "stop": entry("stop", 20)}


def reply(event, d):
    """The text comes in one event, the chance to answer in the next."""
    who = str(d.get("conversation_id") or "none")
    with lib.State("cursor-reply-" + who) as st:
        if event == "reply":
            st["text"] = str(d.get("text") or "")
            return None, None
        text = st.pop("text", "")
    payload = {"session_id": who, "stop_hook_active": bool(d.get("loop_count")), "last_assistant_message": text,
               "cwd": (d.get("workspace_roots") or [None])[0]}
    return payload, lambda out: {"followup_message": out["reason"]} if out.get("decision") == "block" else {}


def start(text):
    return {"additional_context": text}
# rulestop: whole
