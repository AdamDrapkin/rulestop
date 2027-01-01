"""Copilot CLI: its events, its names, its answers and its settings."""
import glob, os, re, sys

import lib
from .common import held_json, call, hook_calls, last_reply, mcp_name, patch_calls, powershell, seen_after, session_of, settings_json, tail_rows, Unread, home_of, off_reason, own_files, refusal

NAME = "copilot"
LIMIT = 30                                       # seconds until we answer ourselves: its hook gets 60; a time-out there lets the action run
UNSEEN = "Copilot CLI skips these checks in a folder you have not trusted."
FILE = ".github/hooks/rulestop.json"
AFTER = ("Copilot CLI skips these checks, with only a warning, until you trust this folder: start copilot in it and say yes when it asks, "
         "or add the folder to \"trustedFolders\" in ~/.copilot/config.json.")

# tools that write no file, by their Claude names; its page lists these for its own tools
READERS = ("Read", "Grep", "Glob", "WebFetch", "WebSearch", "AskUserQuestion", "TodoWrite")
# it sends some of its tools by Claude's names and some by its own ("skill" was seen)
SEEN = {"read": "Read", "view": "Read", "grep": "Grep", "glob": "Glob", "skill": "Skill"}
# Copilot CLI's own connected servers, by its command reference ("Built-in MCP servers")
BUILT_IN = ("github-mcp-server", "computer-use", "WorkIQ", "browser-use", "github-copilot-browser")


# where an installed plugin may list its servers, by its page "cli-plugin-reference"
LISTS = (".mcp.json", os.path.join(".github", "mcp.json"), "mcp.json")
MANIFESTS = ("plugin.json", os.path.join(".plugin", "plugin.json"), os.path.join(".github", "plugin", "plugin.json"),
             os.path.join(".claude-plugin", "plugin.json"))


def plugin_servers(home):
    """The server names of every installed plugin: installed-plugins/MARKETPLACE/PLUGIN and _direct/SOURCE."""
    found = set()

    def read(path, top, again=True):
        try:
            value = settings_json(lib.read(path))["mcpServers"]
            if isinstance(value, dict):
                found.update(value)
            elif again:                              # plugin.json may point at a file of its own
                for one in [value] if isinstance(value, str) else value:
                    read(os.path.join(top, one), top, False)
        except (ValueError, KeyError, TypeError):
            pass                                     # as below: its tools stay unread, and refused
    for top in glob.glob(os.path.join(glob.escape(home), "installed-plugins", "*", "*")):
        for name in LISTS + MANIFESTS:
            read(os.path.join(top, name), top)
    return found


def servers(cwd):
    """The names of the connected servers: the person's list, and each project list from the folder upward to the
    top of the repository, and what installed plugins list. A server given for one session is in none of them."""
    home = os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot")
    files, here = [os.path.join(home, "mcp-config.json")], os.path.realpath(cwd)
    while True:
        files += [os.path.join(here, ".mcp.json"), os.path.join(here, ".github", "mcp.json")]
        if os.path.exists(os.path.join(here, ".git")) or os.path.dirname(here) == here:
            break
        here = os.path.dirname(here)
    found = set(BUILT_IN) | plugin_servers(home)
    for path in files:
        try:
            found.update(settings_json(lib.read(path))["mcpServers"])
        except (ValueError, KeyError, TypeError):
            pass                                     # no list there: a tool of its servers stays unread, and refused
    return found


def connected(name, cwd):
    """mcp__server__tool for "server-tool", or None. The longest server that fits is the one meant."""
    best = None
    for server in servers(cwd):
        for said in (server, re.sub(r"[^A-Za-z0-9_-]", "-", server)):    # as written, and as it goes to the model
            if name.startswith(said + "-") and len(name) > len(said) + 1 and (not best or len(said) > len(best[0])):
                best = (said, server)
    if not best:
        return None
    return mcp_name(re.sub(r"[^A-Za-z0-9_-]|_(?=_)", "-", best[1]), name[len(best[0]) + 1:])


def shell_name():
    return "PowerShell" if os.name == "nt" else "Bash"


def early_call(name, a, cwd):
    """The calls of this tool's own names, or None for any other. Raises Unread for a shape not seen."""
    if name.lower() in SEEN:                         # a check of the person's own on reading or on a skill holds here too
        claude, ti = SEEN[name.lower()], dict(a) if isinstance(a, dict) else {}
        if claude == "Read" and isinstance(ti.get("path", ti.get("file_path")), str):
            ti["file_path"] = os.path.join(cwd, ti.pop("path", ti.get("file_path")))
        return [call(claude, ti)]
    if name in READERS:
        return []
    if name == "Agent" and isinstance(a, dict):
        return [call(name, a)]                       # a helper's start: the packs look at its order
    if name == "Edit" and isinstance(a, str) and a.startswith("*** Begin Patch"):
        return patch_calls(a, cwd)                   # its edit tool hands over a patch as plain text
    if name == "session_artifacts":
        # its own notes, in the session's storage and never in the project; the text is still checked
        if not isinstance(a, dict) or set(a) != {"operation", "path", "content"} or a["operation"] != "write" \
                or not all(isinstance(v, str) for v in a.values()):
            raise Unread()
        path = a["path"].replace("\\", "/")
        if not path or path.startswith("/") or ":" in path or ".." in path.split("/"):
            raise Unread()
        held = os.path.join(os.path.expanduser("~"), ".copilot-session-notes", path)
        return [call("Write", {"file_path": held, "content": a["content"]})]
    if "-" in name and not name.startswith("mcp__") and (a is None or isinstance(a, dict)):
        server = connected(name, cwd)
        if server:
            return [call(server, a or {})]
    return None


def calls(event, d, cwd):
    return hook_calls(THIS, d, cwd)


def after_calls(d, cwd):
    return seen_after(THIS, d, cwd)


def answer(why):
    return {"permissionDecision": "deny", "permissionDecisionReason": why} if why else None


def ask(question, event, calls, cwd):               # in its autopilot mode this counts as a refusal
    return {"permissionDecision": "ask", "permissionDecisionReason": question}

# its settings outside the project, where it can be told to run no hook
OFF = off_reason("Copilot CLI", "its config.json or settings.json")
SWITCHES = ()
HELD, ABOVE = own_files(lambda: [os.path.join(home_of("COPILOT_HOME", ".copilot"), n) for n in ("config.json", "settings.json")])


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    return refusal(calls, cwd, OFF, SWITCHES, HELD, ABOVE, {})


def off():
    out, top = [], os.path.realpath(lib.project())
    home = os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot")
    trusted = held_json(lib.read(os.path.join(home, "config.json"))).get("trustedFolders")
    if isinstance(trusted, list):
        held = [os.path.normcase(os.path.realpath(t)) for t in trusted if isinstance(t, str)]
        if not any(os.path.normcase(top) == t or os.path.normcase(top).startswith(t.rstrip(os.sep) + os.sep) for t in held):
            out.append('this folder is not in "trustedFolders" of %s' % os.path.join(home, "config.json"))
    for name in (".github/copilot/settings.json", ".github/copilot/settings.local.json", ".claude/settings.json",
                 ".claude/settings.local.json", FILE):
        if held_json(lib.read(os.path.join(top, name))).get("disableAllHooks") is True:
            out.append('"disableAllHooks" is set in %s' % name)
    return out


def hooks(command):
    def both(event, seconds):                        # a time-out lets the action run there, whatever is set
        line = command(event)
        return {"type": "command", "bash": line, "powershell": powershell(line), "timeoutSec": seconds}
    return {"PreToolUse": both("pre", 60), "SessionStart": both("start", 60),
            "PostToolUse": both("post", 10), "PostToolUseFailure": both("post-fail", 10), "Stop": both("stop", 30)}


def reply_line(e, text, settled):
    """Its page does not give the form of these lines: the fields other projects found (not confirmed here)."""
    kind = str(e.get("type"))
    if kind == "user.message":
        return "", False
    if kind == "assistant.message":
        return str(e["data"].get("content") or "") or text, True
    return text, kind == "assistant.turn_end"


def held(path):
    """(tokens the window holds, the most a prompt may hold) from Copilot CLI's own events file, seen at 1.0.129:
    the last answer of the main session. That inputTokens counts what was read from a cache is assumed."""
    for row in reversed(tail_rows(path)):
        data = row.get("data")
        if row.get("type") != "session.usage_record" or not isinstance(data, dict):
            continue
        use = data.get("usage")
        if not isinstance(use, dict) or any(k in x for x in (data, use, row) for k in ("parentToolCallId", "agentId")):
            continue                                 # a helper's answer fills its own window, not this one
        sent, made, most = (use.get(k) for k in ("inputTokens", "outputTokens", "maxPromptTokens"))
        if type(sent) is int and type(made) is int:
            return sent + made, most if type(most) is int else 0
    return 0, 0


def reply(event, d):                                 # it may write its last answer after it starts this hook (reported)
    path = d.get("transcript_path") or d.get("transcriptPath")
    said = last_reply(path, reply_line, True)        # read first: by then the answer's counts are written too
    payload = dict(d, session_id=session_of(d), last_assistant_message=said, window_held=held(path))
    return payload, lambda out: out


def start(text):
    return {"additionalContext": text}


THIS = sys.modules[__name__]
# rulestop: whole
