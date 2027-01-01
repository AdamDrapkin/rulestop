"""OpenCode: its tools and its answers. It has no hooks file: the plugin in opencode/, copied into OpenCode's plugins
folder, sends each action to adapt.py as {sessionId, cwd, toolName, params} and reads back one answer."""
import hashlib, json, os, re

import lib
from .common import call, mcp_name, off_reason, own_files, patch_calls, refusal, settings_json

NAME = "opencode"
LIMIT = 9                       # seconds until we answer ourselves: the plugin gives up at 12
UNSEEN = "OpenCode loads it at its next start; its background service may need: opencode service restart"
SOURCE = os.path.join(lib.PLUGIN, "opencode")
FILES = ("index.js",)
# OpenCode can say yes to its own question by itself (--auto), and a plugin is not told: a question is a refusal
NO_ASK = (" Stopped: OpenCode can answer its own question by itself (--auto), so nobody was asked. What to do: the "
          "person does this in their own terminal.")


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "opencode")


def installed():
    return os.path.join(config_dir(), "plugins", "rulestop")


def settings():
    """What connect.py wrote beside the plugin, {} when it is not there."""
    try:
        with open(os.path.join(installed(), "settings.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def projects():
    found = settings().get("projects")
    return found if isinstance(found, list) else []


def config_files(folders):
    """Every file OpenCode reads its settings from: any of them can switch a plugin off."""
    names = ("opencode.json", "opencode.jsonc")
    out = [os.path.join(config_dir(), n) for n in names]
    above = []
    for folder in folders:              # OpenCode reads the settings of every folder above the project too
        while folder not in above:
            above.append(folder)
            folder = os.path.dirname(folder)
    for folder in above:
        out += [os.path.join(folder, sub, n) for sub in ("", ".opencode") for n in names]
    return out


def mark():
    """A mark of the plugin as it stands: a changed one has not been run yet."""
    said = settings()
    kept = [said.get("python"), said.get("script")]
    for name in FILES:
        kept.append(lib.read(os.path.join(installed(), name)))
    return hashlib.sha256(json.dumps(kept).encode()).hexdigest()


def off():
    """What can be read that switches the checks off."""
    said, why = settings(), []
    for path in config_files(projects()):
        text = lib.read(path)
        if not text:
            continue
        try:
            plugins = settings_json(text).get("plugins", [])
            named = [p for p in plugins if isinstance(p, str) and p in ("-rulestop", "-*")]
        except (ValueError, AttributeError, TypeError):
            why.append("%s cannot be read, so it is not known whether it switches the plugin off" % path)
            continue
        if named:
            why.append('%s holds "%s" in plugins' % (path, named[0]))
    if not all(os.path.isfile(str(said.get(k))) for k in ("python", "script")):
        why.append("its Python or Rulestop has moved: run connect.py opencode again")
    if any(lib.read(os.path.join(installed(), n)) != lib.read(os.path.join(SOURCE, n)) for n in FILES):
        why.append("the plugin is not the one this Rulestop ships: run connect.py opencode again")
    return why


PLUGIN = ("Change stopped: a plugin in OpenCode runs at its next start and may change an action after it was checked. "
          "What to do: the person adds or changes it.")


def a_plugin(path):
    """In a plugins folder OpenCode loads by itself."""
    real = os.path.normcase(os.path.realpath(path)).lower().replace("\\", "/") + "/"
    mine = os.path.normcase(os.path.realpath(config_dir())).lower().replace("\\", "/")
    return any("%s/%s/" % (base, sub) in real for base in ("/.opencode", mine) for sub in ("plugin", "plugins"))


OFF = off_reason("OpenCode", "its settings file or our plugin folder")
_CODE = r"\bopencode2?\b[^;&|\n]*"
# a second OpenCode told to read other settings starts without the plugin
_ELSE = r"(?:OPENCODE_CONFIG|OPENCODE_CONFIG_CONTENT|OPENCODE_CLI_CONFIG_CONTENT|OPENCODE_CONFIG_DIR|XDG_CONFIG_HOME|HOME)="
_FIRST = (r"(?:^|[;&|(\n]|\s-l?c\s)\s*(?:(?:export|env|sudo|command|nohup|time|exec|then|do|npx|bunx)\s+(?:-\S+\s+)*|"
          r"\w+=\S*\s+)*")
# what holds for the programs after it: an export, or a setting with no program of its own
_LASTS = (r"(?:^|[;&|(\n]|\s-l?c\s)\s*(?:export\s+(?:-\S+\s+)*(?:\w+=\S*\s+)*" + _ELSE + r"[^;&|\n]*|(?:\w+=\S*\s+)*" +
          _ELSE + r"[^\s;&|]*[ \t]*(?=[;&\n]))")
_RUN = r"(?:[\w./~-]*/)?opencode2?(?=$|[\s;&|)])"
SWITCHES = (re.compile(_FIRST + _ELSE + r"[^;&|\n]*?\s" + _RUN),
            re.compile(_LASTS + r"[\s\S]*?" + _FIRST + _RUN),
            re.compile(_CODE + r"\bplugin\s+(?:disable|remove|rm|uninstall)\b[^;&|\n]*\brulestop\b"),
            re.compile(r"\bconnect\.py\b(?=[^;&|\n]*\bopencode\b)(?=[^;&|\n]*--remove\b)"))


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    if any(name == FETCHES for name, _ in calls):
        return ("Action stopped: in code mode, fetch goes out with no check. What to do: use the webfetch tool, or "
                "write the code without it.")
    folders = list(dict.fromkeys(projects() + [lib.project()]))
    held, above = own_files(lambda: config_files(folders) +
                            [os.path.join(installed(), n) for n in FILES + ("settings.json",)])
    return (refusal(calls, cwd, OFF, SWITCHES, held, above, {})
            or refusal(calls, cwd, PLUGIN, (), a_plugin, lambda path: False, {}))


class Unread(ValueError):
    pass


def servers(cwd):
    """The connected servers the settings files name, as they stand in a tool's name."""
    out = set()
    for path in config_files(list(dict.fromkeys(projects() + [cwd]))):
        try:
            said = settings_json(lib.read(path) or "{}").get("mcp", {})
            out |= {re.sub(r"\W", "_", n) for n in said.get("servers", said)}
        except (ValueError, AttributeError, TypeError):
            continue
    return out


def folder(d):
    """Where a command runs: its own workdir, else the folder of the session."""
    base = str(d.get("cwd") or os.getcwd())
    given = d.get("params")
    workdir = given.get("workdir") if isinstance(given, dict) else None
    return os.path.normpath(os.path.join(base, str(workdir))) if workdir else base


def _text(a, key, empty=False):
    value = a.get(key)
    if not isinstance(value, str) or not (value or empty):
        raise Unread("no " + key)
    return value


# its own tools that change nothing themselves, by their Claude names
PLAIN = {"glob": "Glob", "grep": "Grep", "webfetch": "WebFetch", "websearch": "WebSearch",
         "question": "AskUserQuestion", "skill": "Skill", "subagent": "Agent"}


# Code mode starts no program and reads or writes no file by itself (seen in 2.6.7), but fetch goes out with no hook:
# so the code it is handed is read for the ways out before it runs.
OUT = re.compile(r"(?<![.\w$])(?:fetch|WebSocket|XMLHttpRequest|EventSource)\b|\\u"
                 r"|\bglobalThis\b|(?<![-.\w$])(?:window|global|self|this)(?:(?:\?\.)?\[|\s+\[\s*['\"`(]|\??\.(?=[a-zA-Z_$]))")
FETCHES = "code-mode-fetch"


def calls(event, d, cwd):
    name, a = str(d.get("toolName") or ""), d.get("params")
    if not name or not isinstance(a, dict):
        raise Unread("no input")
    if name.lower() in ("shell", "bash"):
        return [call("Bash", {"command": _text(a, "command")})]
    if name == "execute":                # code that calls tools: each of those calls is checked on its own
        if OUT.search(_text(a, "code")):
            return [call(FETCHES, {})]
        return []
    if name == "patch":
        return patch_calls(_text(a, "patchText"), cwd)
    if name in ("read", "write", "edit"):
        full = os.path.join(cwd, _text(a, "path"))
        if name == "read":
            return [call("Read", {"file_path": full})]
        if name == "write":
            return [call("Write", {"file_path": full, "content": _text(a, "content", True)})]
        return [call("Edit", {"file_path": full, "old_string": _text(a, "oldString", True),
                              "new_string": _text(a, "newString", True), "replace_all": a.get("replaceAll") is True})]
    if name in PLAIN:
        return [call(PLAIN[name], a)]
    if "_" in name:                                      # a connected (MCP) tool: server_tool
        parts = name.split("_")                          # a server's name may hold "_" too
        found = [("_".join(parts[:k]), "_".join(parts[k:])) for k in range(1, len(parts))]
        known = servers(cwd)                             # only the servers the settings name (two may fit), else each split
        return [call(mcp_name(s, t), a) for s, t in [x for x in found if x[0] in known] or found]
    return [call(name, a)]


def answer(why):
    return {"block": True, "reason": why} if why else {"allow": True}


def ask(question, event, calls, cwd):
    return answer(question.rstrip() + NO_ASK)


def after_calls(d, cwd):
    return calls("post", d, cwd)[:1]                    # one line in the record for one action


def failed(d, shell):
    """True, False, or None when OpenCode does not say."""
    result = d.get("result") if isinstance(d.get("result"), dict) else {}
    if result.get("status") == "error":
        return True
    if not shell:
        return False
    code = result.get("exitCode")
    return code != 0 if type(code) is int else None


def reply(event, d):
    """OpenCode gives a plugin no way to send a finished reply back: nothing is asked."""
    return None, None
# rulestop: whole
