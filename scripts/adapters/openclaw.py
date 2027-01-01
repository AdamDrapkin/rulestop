"""OpenClaw: its tools and its answers. It has no hooks file of its own: the plugin in openclaw/ sends each event to
adapt.py as {sessionId, cwd (the agent's workspace), toolName, params} and reads back one answer."""
import hashlib, json, os, re, shlex, shutil, subprocess, tempfile, time

import lib
from .common import call, off_reason, own_files, patch_calls, refusal

NAME = "openclaw"
LIMIT = 9                       # seconds until we answer ourselves: the plugin gives up at 12, OpenClaw at 15
TRY = 60                        # seconds OpenClaw is given to say whether it loads the plugin
UNSEEN = "OpenClaw loads a plugin only when its config says so, and a running gateway may need a restart."


def config_path():
    """OpenClaw's own config file, by its environment names (docs/help/environment.md)."""
    named = os.environ.get("OPENCLAW_CONFIG_PATH")
    if named:
        return os.path.expanduser(named)
    home = os.environ.get("OPENCLAW_HOME") or os.path.expanduser("~")
    state = os.environ.get("OPENCLAW_STATE_DIR") or os.path.join(home, ".openclaw")
    return os.path.join(os.path.expanduser(state), "openclaw.json")


def config():
    """The config as data. Raises on a file that is not plain JSON; {} when there is none."""
    try:
        with open(config_path(), encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


def ours(data):
    """Our entry in the config, {} when it is not there."""
    plugins = data.get("plugins")
    entries = plugins.get("entries") if isinstance(plugins, dict) else None
    entry = entries.get("rulestop") if isinstance(entries, dict) else None
    return entry if isinstance(entry, dict) else {}


def mark():
    """A mark of our lines as they stand: changed lines have not been run yet."""
    try:
        entry = ours(config())
    except (OSError, ValueError):
        entry = {}
    said = entry.get("config") if isinstance(entry.get("config"), dict) else {}
    kept = [entry.get("enabled"), entry.get("hooks"), said.get("python"), said.get("script")]
    return hashlib.sha256(json.dumps(kept, sort_keys=True).encode()).hexdigest()


def projects(data):
    said = ours(data).get("config")
    found = said.get("projects") if isinstance(said, dict) else None
    return found if isinstance(found, list) else []


def off():
    """What can be read in the config that switches the checks off."""
    data = config()
    plugins, entry, why = data.get("plugins") or {}, ours(data), []
    said = entry.get("config") or {}
    if plugins.get("enabled") is False:
        why.append("plugins.enabled is false")
    if entry.get("enabled") is False:
        why.append("plugins.entries.rulestop.enabled is false")
    if "rulestop" in (plugins.get("deny") or []):
        why.append("plugins.deny names rulestop")
    if plugins.get("allow") and "rulestop" not in plugins["allow"]:
        why.append("plugins.allow leaves rulestop out")
    if (entry.get("hooks") or {}).get("allowConversationAccess") is not True:
        why.append("replies are not checked without allowConversationAccess")
    if not all(os.path.isfile(str(said.get(k))) for k in ("python", "script")):
        why.append("its Python or Rulestop has moved: run connect.py openclaw again")
    return why


def _try_config():
    """Our plugin's lines alone: no other plugin is run by a try of ours, and no key of theirs is copied."""
    theirs = config().get("plugins") or {}
    plugins = {k: theirs[k] for k in ("enabled", "allow", "deny") if k in theirs}
    script = str((ours(config()).get("config") or {}).get("script") or "")
    plugins["load"] = {"paths": [os.path.join(os.path.dirname(os.path.dirname(script)), "openclaw")]}
    plugins["entries"] = {"rulestop": ours(config())}
    return {"plugins": plugins}


def loads():
    """Asks OpenClaw itself to load the plugin, just now and from here: (True, False or None for not known, why).
    A plugin that did not load refuses nothing, so only a clear "loaded" with the hook before an action counts."""
    program = shutil.which("openclaw")
    if not program:
        return None, "no openclaw program is on PATH here"
    if os.path.realpath(program).startswith(os.path.realpath(lib.project()) + os.sep):
        return None, "the openclaw program on PATH lies inside this project, so it was not run"
    asked = "openclaw plugins inspect rulestop --runtime"
    try:                                    # OpenClaw needs a temp folder too, so without one it loads no plugin
        box = tempfile.TemporaryDirectory(prefix="rulestop-claw-")
    except OSError:
        return False, "no temporary folder can be written here, and OpenClaw needs one to load any plugin"
    r = None
    try:
        # in a folder of its own, gone afterwards: OpenClaw keeps a database and a log wherever it runs
        with box as own:
            path = os.path.join(own, "openclaw.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(_try_config(), f)
            env = dict(os.environ, HOME=own, USERPROFILE=own, OPENCLAW_HOME=own, OPENCLAW_STATE_DIR=own,
                       OPENCLAW_CONFIG_PATH=path)
            r = subprocess.run([program] + asked.split()[1:] + ["--json"], stdin=subprocess.DEVNULL, env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TRY)
        start = re.search(r"(?m)^\{", r.stdout)
        said = json.JSONDecoder().raw_decode(r.stdout[start.start():])[0]
        status = said["plugin"]["status"]
        hooks = [h["name"] for h in said.get("typedHooks") or []]
        error = str(said["plugin"].get("error") or "")
    except subprocess.TimeoutExpired:
        return None, '"%s" did not answer in %d seconds' % (asked, TRY)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        # it may end without an answer when it cannot make its helper's folder, and says so in words only
        said = r.stderr + r.stdout if r else ""
        lost = re.search(r"SpawnBrokerError[^\n]*", said) or re.search(r"[^\n]*\boc-br-[^\n]*", said)
        if lost:
            return False, lib.mask(" ".join(lost.group().split()))[:300]
        return None, 'the answer to "%s" could not be read' % asked
    if status == "loaded":
        return (True, "") if "before_tool_call" in hooks else (False, "it holds no check before an action")
    if status in ("error", "disabled"):
        return False, lib.mask(" ".join(error.split()))[:300] or "OpenClaw calls it %s" % status
    return None, 'the answer to "%s" could not be read' % asked


def said_loaded():
    """What connect.py and the doctor print about that try."""
    held, why = loads()
    if held:
        return "OpenClaw loads the plugin (tried just now, from here)."
    if held is None:
        return "Whether OpenClaw loads the plugin is not known: %s." % why
    folder = (" It could not make a folder of its own: it has to be able to write in /tmp, or in a TMPDIR with a short "
              "path." if "oc-br-" in why or "temporary folder" in why else "")
    return ("OpenClaw did not load the plugin when tried just now: %s.%s So an action there can run unchecked, and the "
            "chat may not say so. Do not let it work until this says it loads. What to do: run \"openclaw plugins "
            "inspect rulestop --runtime\", mend what it names, restart a running gateway." % (why.rstrip("."), folder))


# its config is outside the project, and so is what it loads plugins by
OFF = off_reason("OpenClaw", "its openclaw.json")
_CLAW = r"\bopenclaw(?:\.mjs)?\b[^;&|\n]*"
SWITCHES = (re.compile(_CLAW + r"\bplugins\s+(?:disable|remove|rm|uninstall)\b[^;&|\n]*\brulestop\b"),
            re.compile(_CLAW + r"\bconfig\s+(?:set|edit|unset|remove|delete|patch|apply)\b[^;&|\n]*\bplugins\b"),
            re.compile(r"\bconnect\.py\b(?=[^;&|\n]*\bopenclaw\b)(?=[^;&|\n]*--remove\b)"))
HELD, ABOVE = own_files(lambda: [config_path()])


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    return refusal(calls, cwd, OFF, SWITCHES, HELD, ABOVE, {})


class Unread(ValueError):
    pass


def folder(d):
    """Where a command runs: its own folder, else the agent's workspace."""
    base = str(d.get("cwd") or os.getcwd())
    given = d.get("params")
    workdir = given.get("workdir") if isinstance(given, dict) else None
    return os.path.normpath(os.path.join(base, str(workdir))) if workdir else base


def _text(a, key):
    value = a.get(key)
    if not isinstance(value, str) or not value:
        raise Unread("no " + key)
    return value


KEYS = {"space": " ", "enter": "\n", "return": "\n", "tab": "\t", "c-m": "\n", "c-j": "\n"}
NAMED = re.compile(r"(?i)([cms]-.+|\^.|up|down|left|right|escape|esc|backspace|bspace|delete|home|end|pageup|pagedown|f\d+)")


def typed(a):
    """What the process tool types into a running command: one piece of text with its line ends, "" when it types
    nothing."""
    action = a.get("action")
    if action not in ("write", "submit", "paste", "send-keys"):
        return ""
    text = "".join(str(a[k]) for k in ("data", "text", "literal") if a.get(k) is not None)
    if action == "send-keys":
        text += bytes(int(h, 16) for h in a.get("hex") or []).decode("utf-8", "replace")
        text += "".join(KEYS.get(k.lower(), "" if NAMED.fullmatch(k) else k) for k in map(str, a.get("keys") or []))
    if action == "submit":
        text += "\n"
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ---------- a line typed in pieces: what was typed since the last line end is kept, for one hour ----------
DROPS = ("c-c", "c-u", "c-d", "^c", "^u", "^d")     # keys that throw the line away


def _shell_of(d):
    return "%s %s" % (d.get("sessionId"), (d.get("params") or {}).get("sessionId"))


def line_so_far(d):
    a = d.get("params") or {}
    with lib.State("openclaw-typed") as st:
        if a.get("action") == "kill" or any(str(k).lower() in DROPS for k in a.get("keys") or []):
            st.pop(_shell_of(d), None)
        return str((st.get(_shell_of(d)) or {}).get("text") or "")


def passed(d):
    """This piece was let through: keep what now stands on the unfinished line. A refused piece was never typed."""
    a = d.get("params")
    if d.get("toolName") != "process" or not isinstance(a, dict) or not typed(a):
        return
    lines = (line_so_far(d) + typed(a)).split("\n")
    first = len(lines) - 1
    while first and lines[first - 1].endswith("\\"):      # a backslash carries the line on
        first -= 1
    rest = "\n".join(lines[first:])[-4000:]
    with lib.State("openclaw-typed") as st:
        for key in [k for k, v in st.items() if time.time() - v["at"] > 3600]:
            del st[key]
        if rest:
            st[_shell_of(d)] = {"text": lib.mask(rest), "at": time.time()}
        else:
            st.pop(_shell_of(d), None)


def calls(event, d, cwd):
    name, a = str(d.get("toolName") or ""), d.get("params")
    if not isinstance(a, dict):
        raise Unread("no input")
    if name == "exec":
        if d.get("toolKind") == "code_mode_exec":        # a script that calls tools: each of those calls is checked
            return []
        env = a.get("env") if isinstance(a.get("env"), dict) else {}
        before = "".join("export %s=%s; " % (k, shlex.quote(str(v))) for k, v in env.items() if str(k).isidentifier())
        out = {"dangerouslyDisableSandbox": True} if a.get("elevated") is True else {}     # docs/tools/exec.md
        return [call("Bash", dict(out, command=before + _text(a, "command")))]
    if name == "process":                                # checked as a command: it may be a shell that reads it
        before = line_so_far(d) if event.startswith("pre") else ""
        line = (before + typed(a)).strip() if typed(a) else ""
        if line.endswith("\\"):                          # carried on in the next piece, and judged again then
            line = line.rstrip("\\").strip()
        if line:
            return [call("Bash", {"command": line})]
    if name == "apply_patch":
        return patch_calls(_text(a, "input"), cwd)
    if name in ("read", "write", "edit"):
        full = os.path.join(cwd, _text(a, "path"))
        if name == "read":
            return [call("Read", {"file_path": full})]
        if name == "write":
            if not isinstance(a.get("content"), str):
                raise Unread("no content")
            return [call("Write", {"file_path": full, "content": a["content"]})]
        edits = a.get("edits")
        if not isinstance(edits, list) or not edits:
            raise Unread("no edits")
        return [call("MultiEdit", {"file_path": full, "edits": [
            {"old_string": _text(e, "oldText"), "new_string": str(e.get("newText") or "")} for e in edits]})]
    if "__" in name:                                     # a connected (MCP) tool: server__tool
        return [call("mcp__" + name, a)]
    return [call(name, a)]


def answer(why):
    return {"block": True, "reason": why} if why else {"allow": True}


def ask(question, event, calls, cwd):
    return {"ask": question}


def after_calls(d, cwd):
    return calls("post", d, cwd)


def failed(d, shell):
    """True, False, or None when OpenClaw does not say. A missing error is no proof of success: a command passed only
    when its exit code is there and is 0 (one still running in the background has none)."""
    result = d.get("result") if isinstance(d.get("result"), dict) else {}
    details = result.get("details") if isinstance(result.get("details"), dict) else {}
    if d.get("error") or result.get("isError") or details.get("status") in ("error", "failed"):
        return True
    if not shell:
        return False
    code = details.get("exitCode")
    return code != 0 if type(code) is int else None


def reply(event, d):
    """(what the check on a finished reply is given, the answer the plugin reads)."""
    payload = {"session_id": d.get("sessionId"), "cwd": d.get("cwd"), "hook_event_name": "Stop",
               "stop_hook_active": bool(d.get("stopHookActive")), "last_assistant_message": d.get("lastAssistantMessage")}
    return payload, lambda out: {"revise": out["reason"]} if out.get("decision") == "block" else {}
# rulestop: whole
