"""Grok Build: its events, its names, its answers and its settings."""
import os, re, sys

import lib
from .common import Unread, call, hook_calls, mcp_name, seen_after, session_of, home_of, off_reason, own_files, refusal

NAME = "grok"
LIMIT = 24                                       # seconds until we answer ourselves: its hook gets 30
UNSEEN = ("Grok Build skips a project's hooks, saying nothing, until you trust the folder (/hooks-trust, or --trust), "
          "which cannot be read here.")
FILE = ".grok/hooks/rulestop.json"
AFTER = ("Grok Build runs project hooks after you trust the folder: run /hooks-trust in it, or start it with --trust. Look in the /hooks tab.")

READERS = ("Read", "Grep", "Glob")
SEEN = {"read": "Read", "view": "Read", "grep": "Grep", "glob": "Glob", "skill": "Skill"}
# its own reading tools, with the fields its live try showed: name -> (Claude's name, field of the path)
READS = {"read_file": ("Read", "target_file"), "list_dir": ("Glob", "target_directory")}
READ_FIELDS = {"limit", "pattern"}
HELPERS = ("spawn_subagent", "Task")             # a helper start, by the names its hook sends
DOOR = "CallMcpTool"                             # the one tool its model calls a server's tool through


def connected(name, a):
    """A server's tool: the hook names it server__tool and puts the arguments under tool_input. None for any other."""
    if name == DOOR:
        server, tool, args = (a.get(k) for k in ("server", "toolName", "arguments")) if isinstance(a, dict) else (0, 0, 0)
        if not (isinstance(server, str) and server and isinstance(tool, str) and tool):
            raise Unread()
        args = {} if args is None else args
    elif "__" in name and not name.startswith("mcp__") and isinstance(a, dict) and "tool_input" in a:
        server, _, tool = name.partition("__")
        args = a["tool_input"]
    else:
        return None
    if not isinstance(args, dict):
        raise Unread()
    return [call(mcp_name(server, tool), args)]


def shell_name():
    return "Bash"


def early_call(name, a, cwd):
    """The calls of this tool's own names, or None for any other. Raises Unread for a shape not seen."""
    if name in READERS:
        return []
    if name in READS:
        claude, key = READS[name]
        if not isinstance(a, dict) or not a.get(key) or not isinstance(a[key], str) or set(a) - READ_FIELDS - {key}:
            raise Unread()
        ti = {k: v for k, v in a.items() if k != key}
        ti["file_path" if claude == "Read" else "path"] = os.path.join(cwd, a[key])
        return [call(claude, ti)]
    if name in HELPERS:
        if not isinstance(a, dict) or not isinstance(a.get("prompt"), str):
            raise Unread()
        return [call("Task", a)]
    return connected(name, a)


def shaped(d):
    """Grok Build's own input. It reads Cursor's hooks file too, and sends this there."""
    return "toolName" in d and "toolInput" in d and "tool_name" not in d


def calls(event, d, cwd):
    name = str(d.get("toolName") or d.get("tool_name") or "")
    if d.get("toolInputTruncated") is True and (name in HELPERS or name == DOOR or "__" in name):
        lib.log(NAME, "unread", "could not read it: the input of a helper start or connected tool came cut short")
        raise Unread()                           # a mail or an order judged by its first half is not judged
    return hook_calls(THIS, d, cwd)


def after_calls(d, cwd):
    return seen_after(THIS, d, cwd)


ROOM = 256                                           # what it shows of a reason; the rest is cut off


def cut(text, room):
    if len(text) <= room:
        return text
    return text[:max(0, room - 3)].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def fit(why, room=ROOM):
    """What to do comes first; after it what was stopped and why, in the room that is left. Of several refusals the
    first is shown, after how many there are."""
    many = re.match(r"(\d+) [^\n]*refused this call\.\n1\. ([^\n]*)", why)
    if many:
        count = len(re.findall(r"(?m)^\d+\. ", why))
        head = "%d refusals. First: " % count if count > 1 else ""
        return head + fit(many.group(2), room - len(head))
    said, found, todo = why.partition(" What to do: ")
    if not found:
        return cut(why, room)
    stopped, _, reason = said.partition(": ")
    command = re.match(r'Run: \w+ "?[^"]*gate\.(?:sh|py)"? \w+ "<what and why>"', todo)
    if command:
        todo = command.group(0)
        path = re.search(r'"([^"]*gate\.sh)"', todo)
        home = os.path.expanduser("~")
        if path and os.name != "nt" and path.group(1).startswith(home + "/") and re.fullmatch(r"[\w./-]+", path.group(1)[len(home):]):
            todo = todo.replace('"%s"' % path.group(1), "~" + path.group(1)[len(home):])
        todo += ", then do it again."
    else:                                            # whole sentences, as many as leave room for the why
        sentences = re.split(r"(?<=\.) (?=[A-Z])", todo)
        todo = sentences[0]
        for more in sentences[1:]:
            if len(todo) + len(more) > 140:
                break
            todo += " " + more
        todo = cut(todo, 150)
    head = "What to do: %s %s: " % (todo, stopped)
    if len(head) + 20 > room:                        # a command too long for both: what was stopped is still said
        return "%s. What to do: %s" % (stopped, todo)
    return head + cut(reason, room - len(head))


def answer(why):
    if not why:
        return None
    plain = lib.without_tell(why)
    short = fit(plain)                              # the request to tell the person has no room: a short one, if any
    if plain != why and len(short) + len(" Tell the person.") <= ROOM:
        short += " Tell the person."
    return {"decision": "deny", "reason": short}


def ask(question, event, calls, cwd):
    question = question.replace("Rulestop asks you: ", "")
    return {"decision": "ask", "reason": cut("Say yes only if you want it. " + question, ROOM)}

# its settings outside the project, where it can be told to run no hook
OFF = off_reason("Grok Build", "its config.toml, trusted_folders.toml or disabled-hooks")
SWITCHES = ()
HELD, ABOVE = own_files(lambda: [os.path.join(home_of("GROK_HOME", ".grok"), n) for n in ("config.toml", "trusted_folders.toml", "disabled-hooks")])


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    return refusal(calls, cwd, OFF, SWITCHES, HELD, ABOVE, {})


def off():
    return []


def hooks(command):
    def entry(event, seconds, **more):
        return dict(more, type="command", command=command(event), timeout=seconds)
    # its own limit is 5 seconds, and without failClosed a failure passes
    return {"PreToolUse": {"hooks": [entry("pre", 30, failClosed=True)]},
            "PostToolUse": {"hooks": [entry("post", 10)]}, "PostToolUseFailure": {"hooks": [entry("post-fail", 10)]},
            "Stop": {"hooks": [entry("stop", 30)]}}


def reply(event, d):
    if d.get("reason", "end_turn") != "end_turn":      # the session is closing: nothing can be sent back
        return None, None
    payload = {"session_id": session_of(d), "cwd": d.get("cwd"), "stop_hook_active": d.get("stopHookActive"),
               "last_assistant_message": d.get("lastAssistantMessage")}
    return payload, lambda out: out


def start(text):
    return {}


THIS = sys.modules[__name__]
# rulestop: whole
