"""Beside other plugins and connections.
  sort, gated    what a connected tool does, read from its name
  fingerprint    what an action would do, to compare what ran with what was checked
  look           the other hooks before actions, and the person's connections, by name only"""
import hashlib, json, os, re, sys

import lib, shell
from backstop import later

READS = ("get", "list", "search", "read", "fetch", "find", "view", "query", "describe", "count", "check", "show", "lookup")
DELETES = ("delete", "remove", "trash", "unlink", "destroy", "purge", "erase")
SENDS = ("send", "reply", "forward", "post", "publish", "share", "upload", "comment")
CHANGES = ("create", "write", "edit", "update", "set", "add", "move", "rename", "append", "insert", "modify", "put", "save",
           "archive", "copy", "label", "mark", "merge", "push", "commit", "apply", "draft")
KINDS = ("sends", "deletes", "changes", "reads", "unknown")


def words(tool):
    """The words of a connected tool's own name, without the connection's."""
    last = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", tool.split("__")[-1])
    return [w for w in re.split(r"[^a-z0-9]+", last.lower()) if w]


def plain(word):
    return word[:-1] if word.endswith("s") and word[:-1] in SENDS + DELETES else word


def sort(tool):
    import ahead
    said = ahead.own_tools().get(tool)          # what the person's own list says about this tool
    if said in KINDS:
        return said
    w = [plain(x) for x in words(tool)]
    known = [x for x in w if x in READS + DELETES + SENDS + CHANGES]
    if not known:
        return "unknown"
    if known[0] in READS:
        return "reads"
    if set(w) & set(DELETES):
        return "deletes"
    return "sends" if set(w) & set(SENDS) else "changes"


def sends(tool):
    return tool.startswith("mcp__") and sort(tool) == "sends"


def gated(tool):
    """["merge"] or ["push"] for a connected tool that does that to a repository, ["deploy"] for one whose name says
    it deploys or publishes, else []."""
    if not tool.startswith("mcp__") or sort(tool) == "reads":
        return []
    w = set(words(tool))
    server = tool.split("__")[1].lower() if tool.count("__") > 1 else ""
    hub = re.search(r"(^|[_-])git($|[_-])|github|gitlab|bitbucket", server)
    if "notification" in w:
        return []
    if not w & {"status", "log", "logs"} and (w & {"deploy", "redeploy", "publish", "republish"} or (
            w & {"deployment", "deployments"} and w & {"create", "trigger", "start", "promote", "rollback"})):
        return ["deploy"]
    if "merge" in w and (hub or w & {"pull", "pr", "mr", "branch", "request"}):
        return ["merge"]
    if "push" in w and (hub or w & {"file", "files", "commit", "commits", "branch", "changes", "tags"}):
        return ["push"]
    return []


# ---------- starting a helper: one list of names, for Money, Tickets and the hooks' matchers ----------
# Claude Code's tools reference (code.claude.com/docs/en/tools-reference), Codex's multi_agents_spec.rs, OpenClaw's
# sub-agents page, and what the real tools showed (tests/real/fake_model.py). What a tool's own file renames
# (Grok, Hermes) arrives here as Task. SendMessage is judged by whom it is to.
HELPER = later(r"(?i)^(?:multi_agent_v\d+(?:__|::|\.))?(?:task|agent|workflow|spawn_?agent|spawn_?subagent|subagent|"
                    r"run_?subagent|invoke_agent|delegate|delegate_task|new_task|sessions_spawn|followup_task|send_input|resume_agent)$")
# the other command lines: the switch that makes each run one order and leave (codex has subcommands for it)
ONE_ORDER = {"claude": ("-p", "--print"), "gemini": ("-p", "--prompt"), "copilot": ("-p", "--prompt"),
             "grok": ("-p", "--single"), "cursor-agent": ("-p", "--print"), "agy": ("-p",),
             "codex": ("exec", "e", "review"), "opencode": ("run",), "hermes": ("-q",)}
CODEX_VALUES = ("-m", "-c", "-p", "-s", "-a", "-C", "--model", "--config", "--profile", "--sandbox", "--cd", "--ask-for-approval")


def line_starts_agent(verb, args):
    """True when this command line runs another agent on an order."""
    if verb in ("npx", "bunx", "pnpm", "yarn"):
        for k, a in enumerate(args):
            name = shell.PACKAGES.get(re.sub(r"(?<=.)@[^@/]*$", "", a))
            if name:
                verb, args = name, args[k + 1:]
                break
    words = ONE_ORDER.get(verb)
    if not words:
        return False
    if "--" in args:
        args = args[:args.index("--")]
    if verb in ("codex", "opencode"):                # the subcommand is the first word that is no switch
        skip = False
        for a in args:
            if not skip and not a.startswith("-"):
                return a in words
            skip = a in CODEX_VALUES
        return False
    return any(a.partition("=")[0] in words or "-p" in words and re.fullmatch(r"-[A-Za-z]*p[A-Za-z]*", a) for a in args)


def helpers(path):
    """(the names and ids of the helpers still at work, {name or id of every helper started: its start's order})
    from this session's record, or None when it cannot be read."""
    live, names, asked, orders = set(), {}, {}, {}
    try:
        with open(str(path), encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    content = row["content"] if "content" in row else (row.get("message") or {}).get("content")
                except (ValueError, AttributeError, TypeError):
                    continue
                note = content if isinstance(content, str) else line if row.get("type") == "attachment" else ""
                if "<task-notification>" in note:
                    for part in note.split("<task-notification>")[1:]:
                        found = re.search(r"<task-id>([\w-]+)</task-id>", part)
                        if found and "<status>" in part:
                            live.discard(found.group(1))
                for c in content if isinstance(content, list) else []:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "tool_use" and c.get("name") in ("Agent", "Task"):
                        given = c.get("input") or {}
                        asked[c.get("id")] = str(given.get("name") or ""), str(given.get("prompt") or "")
                    elif c.get("type") == "tool_result":
                        said = json.dumps(c.get("content"))
                        found = re.search(r'resumedAgentId\\*"\s*:\s*\\*"([\w-]+)|Resuming agent ([\w-]+)', said)
                        if found:
                            live.add(found.group(1) or found.group(2))
                            orders.setdefault(found.group(1) or found.group(2), "")
                        elif c.get("tool_use_id") in asked:
                            name, order = asked[c["tool_use_id"]]
                            found = re.search(r"agentId: ([\w-]+)", said)
                            ident = found.group(1) if found else ""
                            for key in (name, ident):
                                if key:
                                    orders[key] = order
                            if ident and "Async agent launched" in said:
                                live.add(ident)
                                names[name] = ident
    except OSError:
        return None
    return live | {name for name, ident in names.items() if name and ident in live}, orders


def starts_helper(tool, ti, transcript=None):
    """True when this call starts a helper, or gives an ended one more to do. A message to a helper still at
    work, to the lead ("main") or to another session of the person's starts none."""
    if HELPER.match(tool):
        return True
    if tool != "SendMessage" or not isinstance(ti, dict):
        return False
    to = str(ti.get("to") or ti.get("recipient") or "")
    if to == "main" or ti.get("recipient_kind") == "session" or to.startswith(("local_", "session_")):
        return False
    found = helpers(transcript)
    if found is None:                                    # nothing tells whom it is to
        return True
    return to not in found[0] and to in found[1]         # one never started here is another session of the person's


def fingerprint(tool, ti):
    """A short mark of what the action would do. A description or a time limit does not count."""
    if tool == "Bash":
        what = str(ti.get("command") or "")
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        what = [os.path.realpath(str(ti.get("file_path") or ti.get("notebook_path") or ""))]
        what += [ti.get(k) or "" for k in ("content", "old_string", "new_string", "new_source")]
        what += [[e.get("old_string"), e.get("new_string")] for e in ti.get("edits") or []]
    elif tool in ("Task", "Agent"):
        what = str(ti.get("prompt") or "")
    else:
        what = ti
    return hashlib.sha256(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()[:24]


# ---------- what else is around: names only, never a command, an address or a key ----------
def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def managed_folder(platform=None):
    """Where an organisation's managed settings file lies, by code.claude.com/docs/en/managed-settings."""
    platform = platform or sys.platform
    if platform == "darwin":
        return "/Library/Application Support/ClaudeCode"
    return r"C:\Program Files\ClaudeCode" if platform == "win32" else "/etc/claude-code"


def settings_files():
    user, project = shell.user_claude(), os.path.join(lib.project(), ".claude")
    managed = managed_folder()
    dropped = os.path.join(managed, "managed-settings.d")
    try:
        parts = sorted(n for n in os.listdir(dropped) if n.endswith(".json"))
    except OSError:
        parts = []
    return (("your settings (settings.json)", os.path.join(user, "settings.json")),
            ("your settings (settings.local.json)", os.path.join(user, "settings.local.json")),
            ("this project (.claude/settings.json)", os.path.join(project, "settings.json")),
            ("this project (.claude/settings.local.json)", os.path.join(project, "settings.local.json")),
            # last, so that what it says about plugins wins
            ("managed settings (managed-settings.json)", os.path.join(managed, "managed-settings.json"))) + tuple(
                ("managed settings (%s)" % n, os.path.join(dropped, n)) for n in parts)


def plugins():
    """[(name@marketplace, folder)] of the installed plugins that are not switched off, without this one."""
    on = {}
    for _, path in settings_files():
        on.update(load(path).get("enabledPlugins") or {})
    listed = load(os.path.join(shell.user_claude(), "plugins", "installed_plugins.json")).get("plugins") or {}
    out = []
    for name, entries in sorted(listed.items()):
        if on.get(name) is False or name.split("@")[0] == "rulestop":
            continue
        for e in entries if isinstance(entries, list) else [entries]:
            folder = e.get("installPath") if isinstance(e, dict) else None
            here = e.get("projectPath") if isinstance(e, dict) else None
            if folder and os.path.isdir(folder) and (not here or os.path.realpath(here) == lib.project()):
                out.append((name, folder))
                break
    return out


def before(data):
    """[(what it acts before, its commands)] for the hooks in one settings or hooks file that could change a command."""
    out = []
    entries = (data.get("hooks") or {}).get("PreToolUse") if isinstance(data.get("hooks"), dict) else None
    for entry in entries or []:
        matcher = str(entry.get("matcher") or "*")

        def fits(tool):
            try:
                return matcher == "*" or bool(re.fullmatch(matcher, tool))
            except re.error:
                return True
        what = ["shell commands"] if fits("Bash") else []
        what += ["connected tools"] if matcher == "*" or "mcp__" in matcher else []
        if what:
            out.append((" and ".join(what), [str(h.get("command") or "") for h in entry.get("hooks") or []]))
    return out


def says_rewrite(commands, folder):
    """True when the hook's own text, or a file it names, speaks of changing what a tool is given."""
    paths = []
    for c in commands:
        if "updatedInput" in c:
            return True
        for word in re.findall(r"[^\s\"';|&]+", c.replace("${CLAUDE_PLUGIN_ROOT}", folder).replace("$CLAUDE_PROJECT_DIR", lib.project())):
            paths.append(os.path.join(folder, os.path.expanduser(word)))
    return any(os.path.isfile(p) and os.path.getsize(p) < 500000 and "updatedInput" in lib.read(p) for p in paths)


def other_hooks():
    out = []

    def add(label, data, folder):
        for what, commands in before(data):
            hint = "; its text speaks of changing what a tool is given" if says_rewrite(commands, folder) else ""
            out.append("  %s: a hook before %s%s%s" % (label, what, hint, " (updatedInput)" if hint else ""))
    for label, path in settings_files():
        add(label, load(path), lib.project())
    for name, folder in plugins():
        add("plugin " + name, load(os.path.join(folder, "hooks", "hooks.json")), folder)
        own = load(os.path.join(folder, ".claude-plugin", "plugin.json")).get("hooks")
        if own:
            add("plugin " + name, load(os.path.join(folder, own)) if isinstance(own, str) else {"hooks": own.get("hooks", own)}, folder)
    return list(dict.fromkeys(out))


def connections():
    """{name: where it is set up}"""
    out = {}

    def add(servers, where):
        for name in servers if isinstance(servers, dict) else []:
            out.setdefault(str(name)[:60], where)
    add(load(os.path.join(lib.project(), ".mcp.json")).get("mcpServers"), "this project")
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    mine = load(os.path.join(folder, ".claude.json") if folder else os.path.expanduser("~/.claude.json"))
    add(mine.get("mcpServers"), "yours")
    add(((mine.get("projects") or {}).get(lib.project()) or {}).get("mcpServers"), "yours, for this project")
    for name, path in plugins():
        data = load(os.path.join(path, ".mcp.json"))
        add(data.get("mcpServers", data), "plugin " + name)
    return out


def known_tools():
    """Connected tool names this computer already mentions: permission lists and this project's log."""
    found = []
    for _, path in settings_files():
        found += re.findall(r"mcp__[\w-]+?__[A-Za-z0-9_-]+", json.dumps(load(path).get("permissions") or {}))
    folder = lib.home("log")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        found += re.findall(r"mcp__[\w-]+?__[A-Za-z0-9_-]+", lib.read(os.path.join(folder, name)))
    return found


CHECKED = ("How each kind is checked: sends: a claim of an attachment is checked, and it is written to the list of what went "
           "out (the Outreach pack looks too when on). deletes: the protected files, and with Safety the same places as a "
           "shell delete; each is written down. changes: the protected files; a push, a merge or a tool named deploy or publish asks for a reason as ours "
           "does; a move out of the project is written down. reads: not checked. unknown: let through and written down as "
           "unknown. Your own checks apply where their \"tool\" pattern names it.")


def connection_lines(tools=()):
    servers = connections()
    by = {}
    for t in dict.fromkeys(list(tools) + known_tools()):
        if t.startswith("mcp__") and t.count("__") > 1:
            by.setdefault(t.split("__")[1], []).append(t.split("__", 2)[2])
    if not servers and not by:
        return []
    out = ["Connections found (names only):"]
    for name in sorted(set(servers) | set(by)):
        out.append("  %s (%s)" % (name, servers.get(name, "a tool name seen here")))
        if name not in by:
            out.append("    no tool names known yet: run setup.py --connections with its tool names")
            continue
        for kind in KINDS:
            found = [t for t in by[name] if sort("mcp__x__" + t) == kind]
            if found:
                out.append("    %s: %s" % (kind, ", ".join(found)))
    return out + [CHECKED, "Connections added in your claude.ai account are not listed in any file here, so they are not named; "
                           "their calls are checked the same way."]


def hook_lines(git_hooks_on=False):
    found = other_hooks()
    if not found:
        return []
    out = ["Other hooks before actions, which could change a command after it was checked:"] + found
    out.append("A command changed that way cannot be stopped by this plugin. It is checked after it ran and reported.")
    if not git_hooks_on:
        out.append("To stop a push or a merge into main whoever wrote the command, add the git hooks: setup.py --git-hooks . "
                   "A command that tells git to skip hooks gets past them, and they do not see deletes.")
    return out
# rulestop: whole
