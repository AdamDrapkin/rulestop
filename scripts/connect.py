#!/usr/bin/env python3
"""Switch the checks on for another coding tool, in this project. It writes inside the project only.
  connect.py codex|cursor|antigravity|grok|copilot            set the project up if needed, and add the tool's hooks
  connect.py codex|cursor|antigravity|grok|copilot --remove   take the hooks out again (your rules and settings stay)
  connect.py openclaw [--remove]     OpenClaw: its own config file gets the lines for the plugin in openclaw/
  connect.py hermes [--remove]       Hermes Agent: its plugins folder gets the plugin in hermes/, its config.yaml enables it
  connect.py git [--remove]          a tool with no adapter: git's own hooks only, and a few lines in AGENTS.md
  connect.py git --remove --yes      also take the hooks out of a hooks folder outside the repository
  connect.py opencode [--remove]     OpenCode: its global plugins folder gets the plugin in opencode/
  --project DIR   another folder than the one you are in"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import base64, hashlib, itertools, json, os, re, shlex, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adapters, behind, lib, screen, setup  # noqa: E402
from adapters.common import NO_RUN, quote  # noqa: E402

FILES = {name: mod.FILE for name, mod in adapters.TOOLS.items()}


# What goes into a file git keeps names no path of anyone's computer. git runs the alias from the top of the
# working copy the session is in, with the shell that comes with git, so one line works after a move, in a clone
# and in a worktree. Where Rulestop and Python are on this computer is written beside it, in a file git ignores.
# The line must stay the same from one version to the next: Codex and Hermes ask again when it changes.
# "adapt.py" stays in its name: the checks know our hooks files by it.
START = ".rulestop/adapt.py.sh"
ENDS = ".rulestop/.gitattributes"
HERE_FILE = ("state", "connect-here")
STARTER = """#!/bin/sh
# Rulestop: starts the checks for another coding tool. connect.py wrote this; it names no computer's paths.
tool=$1; event=$2
unset GIT_DIR GIT_WORK_TREE GIT_PREFIX GIT_CONFIG_PARAMETERS
top=$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd -P; })
py= script=
here="$top/.rulestop/state/connect-here"
if [ -f "$here" ]; then { IFS= read -r py; IFS= read -r script; } < "$here"; fi
[ -f "$script" ] || { [ -n "$RULESTOP_HOME" ] && script="$RULESTOP_HOME/scripts/adapt.py"; }
[ -f "$script" ] || script=$(ls -t "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/rulestop/*/scripts/adapt.py 2>/dev/null | head -n 1)
ok() { [ -n "$1" ] && "$1" -BEsS -c '' >/dev/null 2>&1; }
ok "$py" || for c in python3 python py; do ok "$c" && { py=$c; break; }; done
# Cursor asks before every tool: what has its own event is let by before Python starts
if [ "$tool" = cursor ] && [ "$event" = pre-tool ]; then
I=$(cat); H=$(printf %s "$I" | head -c 4000); H=${H%%'"tool_input"'*}
case $H in *'"tool_name"'*) T=${H#*'"tool_name"'}; T=${T#*'"'}
  case ${T%%'"'*} in Shell|MCP:*) echo '{"permission": "allow"}'; exit 0 ;; esac ;; esac
if [ -f "$script" ] && ok "$py"; then printf %s "$I" | "$py" -BEsS "$script" "$tool" "$event" --project "$top"; exit $?; fi
fi
if [ -f "$script" ] && ok "$py"; then exec "$py" -BEsS "$script" "$tool" "$event" --project "$top"; fi
# nothing here can check: an action is refused, anything else goes on
case "$event" in pre*) ;; *) [ "$tool" = antigravity ] && echo '{}'; exit 0 ;; esac
why="Action stopped: Rulestop is not connected on this computer, so this was not checked. What to do: the person runs connect.py $tool in this project."
# refused by an answer with exit 0: a shell on the way can change an exit status
case "$tool" in
codex) printf '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "%s"}}\\n' "$why" ;;
copilot) printf '{"permissionDecision": "deny", "permissionDecisionReason": "%s"}\\n' "$why" ;;
cursor) printf '{"permission": "deny", "user_message": "%s", "agent_message": "%s"}\\n' "$why" "$why" ;;
*) printf '{"decision": "deny", "reason": "%s"}\\n' "$why" ;;
esac
exit 0
"""


def start_path(folder):
    """Where the starter lies, seen from the top of the working copy."""
    r = subprocess.run(["git", "-C", folder, "rev-parse", "--show-prefix"], capture_output=True, text=True,
                       encoding="utf-8") if shutil.which("git") else None
    return (r.stdout.strip() if r and not r.returncode else "") + START


# `cursor` writes this word into the lines it puts in Grok Build's file, and no other command does. So who made that
# file goes wherever the file goes: a worktree, a clone. The starter reads no third word, so nothing else changes.
MARK = "from-cursor"


def command(tool, event, path, mark=False):
    if " " in path:
        path = "'%s'" % path
    line = "!sh %s %s %s%s" % (path, tool, event, " " + MARK if mark else "")
    if event.startswith("pre"):      # if the program cannot even start, the action is refused, by an answer and
        said = adapters.TOOLS[tool].answer(NO_RUN)       # exit 0: PowerShell and Grok both change an exit status
        line += " || printf '%s'" % json.dumps(said).replace('"', "\\042")
    else:                            # nothing that is not an action is ever held up
        line += " || exit 0"
    return 'git -c "alias.rulestop-hook=%s" rulestop-hook' % line


def hooks_for(tool, path, mark=False):
    """{event name: entry} in the tool's own form."""
    return adapters.TOOLS[tool].hooks(lambda event: command(tool, event, path, mark))


EVENTS = ("start", "pre", "stop", "pre-shell", "pre-mcp", "pre-tool", "reply", "post", "post-fail")
OURS = re.compile(r'''git -c "alias\.rulestop-hook=!sh ('[\w ./-]*\.rulestop/adapt\.py\.sh'|[\w./-]*\.rulestop/adapt\.py\.sh) '''
                  r'''(%s) (%s)( %s)?( \|\| [^"]*)?" rulestop-hook(; exit \$LASTEXITCODE)?'''
                  % ("|".join(FILES), "|".join(EVENTS), MARK))


def our_command(line):
    """True only for a whole command line as this script writes it, never for a line that just holds its name."""
    if not isinstance(line, str):      # a hook group holds none, and before 3.12 shlex.split(None) reads the keyboard
        return False
    if OURS.fullmatch(line):
        return True
    try:
        w = shlex.split(line)
    except ValueError:
        return False
    if len(w) < 7 or w[1] not in ("-B", "-BEsS") or w[3] not in FILES or w[4] not in EVENTS or w[5] != "--project":
        return False
    if not (w[7:] in ([], ["||", "exit", "2"]) or (w[7:9] == ["||", "echo"] and len(w) == 10 and '"deny"' in w[9])):
        return False
    script = w[2].replace("\\", "/")
    return script.endswith("/scripts/adapt.py") and (
        script == os.path.join(lib.PLUGIN, "scripts", "adapt.py").replace("\\", "/")
        or "rulestop" in script.lower() or not os.path.exists(script))      # an install that moved or was updated


def strip(entry):
    """The entry without our commands; None when nothing of the person's is left in it."""
    if not isinstance(entry, dict):
        return entry
    if our_command(entry.get("command", entry.get("bash"))):
        return None
    inner = entry.get("hooks")
    if isinstance(inner, list):
        left = [e for e in map(strip, inner) if e is not None]
        if left != inner:
            return dict(entry, hooks=left) if left else None
    return entry


def without_ours(events):
    """{event: entries} with our entries taken out; an event that held only ours goes too."""
    out = {}
    for name, entries in events.items():
        if not isinstance(entries, list):          # settings files hold other things too
            out[name] = entries
            continue
        left = [e for e in map(strip, entries) if e is not None]
        if left or not entries:
            out[name] = left
    return out


def strip_all(tool, data):
    """The settings as they are without any entry of ours."""
    key = "rulestop" if tool == "antigravity" else "hooks"
    if not isinstance(data.get(key), dict):
        return data
    return dict(data, **{key: without_ours(data[key])})


def keep(path, text):
    """Writes a file git keeps, unless what is there differs in line ends alone: git for Windows checks files out
    with CRLF, and rewriting one shows it as changed to everyone on the project."""
    data = text.encode("utf-8", "surrogateescape")
    if (raw_of(path) or b"").replace(b"\r\n", b"\n") != data:
        lib.write_whole(path, data)


def lay_start(folder):
    """The starter git keeps, and beside it, where git does not, this computer's Python and Rulestop."""
    lib.write_whole(os.path.join(folder, START), STARTER.encode("utf-8"))
    keep(os.path.join(folder, ENDS), "adapt.py.sh text eol=lf\ngate.sh text eol=lf\n")   # sh cannot read a CRLF script
    here = lib.home(*HERE_FILE)
    os.makedirs(os.path.dirname(here), mode=0o700, exist_ok=True)
    words = [sys.executable, os.path.join(lib.PLUGIN, "scripts", "adapt.py")]
    lib.write_whole(here, "".join(w.replace("\\", "/") + "\n" for w in words).encode("utf-8"), 0o600)


def drop_start(folder):
    """With the last tool gone the starter goes too."""
    if any(START.split("/")[1].encode() in (raw_of(os.path.join(folder, f)) or b"") for f in FILES.values()):
        return
    kept = (os.path.join(folder, ENDS), lib.home(*HERE_FILE)) if record("git") else ()    # git's starter reads these
    for target in (t for t in (os.path.join(folder, START), os.path.join(folder, ENDS), lib.home(*HERE_FILE)) if t not in kept):
        if os.path.exists(target):
            os.remove(target)


def raw_of(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except (FileNotFoundError, NotADirectoryError):   # a plain file where a folder would be: there is no such file
        return None


def record_path(tool):
    """What the file was before the first add. In .rulestop/state/, which git ignores; only the owner reads it."""
    return lib.home("state", "connect", tool + ".json")


def record(tool):
    try:
        with open(record_path(tool), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def keep_record(tool, before, path, held_ours, made, keys, bare):
    old = record(tool)
    digest = lambda b: None if b is None else hashlib.sha256(b).hexdigest()
    if old and digest(before) == old.get("wrote"):     # adding again: what was there first still counts
        entry = old
    else:
        first = old.get("existed") if old else before is not None and not bare
        clean = not held_ours and before is not None
        entry = {"existed": first, "made": old.get("made", made) if old else made,
                 "was": base64.b64encode(before).decode("ascii") if clean else None,
                 "exact": before is None or clean, "keys": old.get("keys") if old else keys}
    entry["wrote"] = digest(raw_of(path))
    os.makedirs(os.path.dirname(record_path(tool)), mode=0o700, exist_ok=True)
    lib.write_whole(record_path(tool), json.dumps(entry), 0o600)


def drop_record(tool):
    for target in (record_path(tool),):
        if os.path.exists(target):
            os.remove(target)
    try:
        os.rmdir(os.path.dirname(record_path(tool)))
    except OSError:
        pass


def delete(path, made):
    """A file that was not there before, and the folders that were made for it."""
    os.remove(path)
    folder = os.path.dirname(path)
    for _ in range(made):
        if os.listdir(folder):
            break
        os.rmdir(folder)
        folder = os.path.dirname(folder)


def edit(tool, folder, remove, mark=False):
    """Put our entries into the tool's hooks file, or take them out. Other entries are not touched."""
    path = os.path.join(folder, FILES[tool])
    before, was, made = raw_of(path), record(tool), 0
    parent = os.path.dirname(path)
    while not os.path.isdir(parent):
        made, parent = made + 1, os.path.dirname(parent)
    if remove and was and before is not None and was.get("exact") and hashlib.sha256(before).hexdigest() == was.get("wrote"):
        if was.get("was") is None:                     # nothing of theirs was there
            delete(path, was.get("made", 0))
        else:
            lib.write_whole(path, base64.b64decode(was["was"]))
        drop_record(tool)
        return "put %s back as it was before" % FILES[tool]
    data = lib.strict_json(path) if before is not None else {}
    if remove and (before is None or data == strip_all(tool, data)):    # nothing of ours: the file is left as it is
        drop_record(tool)
        return "%s is not connected here: %s holds no hook of Rulestop's, so it was not changed" % (tool, FILES[tool])
    held_ours = before is not None and b"adapt.py" in before and data != strip_all(tool, data)
    keys = sorted(data)
    # a file holding our lines and nothing else (a clone, a worktree) was ours: taking them out takes the file
    rest = strip_all(tool, data)
    bare = held_ours and not any(v for k, v in rest.items() if k != "version")
    if tool == "antigravity":                       # named hooks at the top level
        named = without_ours(data.pop("rulestop", None) or {})
        if not remove:
            for name, entries in hooks_for(tool, start_path(folder)).items():
                named[name] = named.get(name, []) + entries
        if named:
            data["rulestop"] = named
        empty = not data
    else:
        events = without_ours(data.get("hooks") or {})
        if not remove:
            for name, e in hooks_for(tool, start_path(folder), mark).items():
                events.setdefault(name, []).append(e)
            if tool in ("cursor", "copilot"):
                data.setdefault("version", 1)
        data["hooks"] = events
        if tool == "gemini" and not events:
            del data["hooks"]
        empty = not events and not set(data) - {"hooks", "version"}
    if remove:
        theirs = (was or {}).get("keys") or []
        if not data.get("hooks", True) and "hooks" not in theirs:
            del data["hooks"]
        if "version" not in theirs and "version" in data and (was or {}).get("keys") is not None:
            del data["version"]
        drop_record(tool)
    if empty and not (was and was.get("existed")):
        if before is not None:
            delete(path, was.get("made", 0) if was else 1)
        return "removed " + FILES[tool]
    keep(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if not remove:
        keep_record(tool, before, path, held_ours, made, keys, bare)
    return ("took Rulestop out of " if remove else "wrote   ") + FILES[tool]


# ---------- a tool with no adapter: git's part only ----------
# The reason is logged through a starter beside the settings, so that AGENTS.md names no path of anyone's computer.
GIT_START = ".rulestop/gate.sh"
BEGIN, END = b"<!-- rulestop:git -->", b"<!-- /rulestop:git -->"
WHY = """#!/bin/sh
# Rulestop: log why, before a push or a merge. connect.py wrote this; it names no computer's paths.
unset GIT_DIR GIT_WORK_TREE GIT_PREFIX GIT_CONFIG_PARAMETERS
top=$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd -P; })
py= script=
here="$top/.rulestop/state/connect-here"        # a linked worktree has none: the main folder's
[ -f "$here" ] || here="$(git -C "$top" rev-parse --path-format=absolute --git-common-dir)/../$(git -C "$top" rev-parse --show-prefix).rulestop/state/connect-here"
if [ -f "$here" ]; then { IFS= read -r py; IFS= read -r script; } < "$here"; fi
[ -f "$script" ] || { [ -n "$RULESTOP_HOME" ] && script="$RULESTOP_HOME/scripts/adapt.py"; }
ok() { [ -n "$1" ] && "$1" -BEsS -c '' >/dev/null 2>&1; }
ok "$py" || for c in python3 python py; do ok "$c" && { py=$c; break; }; done
if [ ! -f "$script" ] || ! ok "$py"; then
  echo "Rulestop is not connected on this computer: the person runs connect.py git in this project." >&2
  exit 1
fi
cd "$top" && CLAUDE_PROJECT_DIR="$top" exec "$py" -BEsS "$(dirname "$script")/gate.py" "$@"
"""
SAYS = b"""<!-- rulestop:git -->
## Rulestop

git here refuses a push, or a merge into main or master, that has no logged reason.
Before either one run: `sh .rulestop/gate.sh push "<what and why>"` (or `merge` in place of `push`).
One reason covers one action for ten minutes. A refusal that names a line for the person is theirs to run, not yours.
<!-- /rulestop:git -->
"""


def git_record():
    return record("git")


def git_connect(folder):
    path = os.path.join(folder, "AGENTS.md")
    if lib.bad_link(path):
        print("Nothing was changed: AGENTS.md %s. Put a real file there and run this again." % lib.bad_link(path))
        return 1
    if not setup.hooks_folder():            # before anything is set up: there is nothing to connect here
        print("Nothing was changed: %s is not in a git repository." % folder)
        return 1
    if not set_up():
        return 1
    old = git_record() or {}
    hooks = sorted(set(old.get("hooks") or []) | set(setup.git_hooks()))
    lay_start(folder)
    lib.write_whole(os.path.join(folder, GIT_START), WHY.encode("utf-8"))
    before = raw_of(path)
    made, sep = old.get("made", before is None), old.get("sep", "")
    if BEGIN not in (before or b""):
        sep = "" if not before else "\n" if before.endswith(b"\n") else "\n\n"
        made = before is None
        lib.write_whole(path, (before or b"") + sep.encode() + SAYS)
    os.makedirs(os.path.dirname(record_path("git")), mode=0o700, exist_ok=True)
    lib.write_whole(record_path("git"), json.dumps({"hooks": hooks, "made": made, "sep": sep}), 0o600)
    print("wrote   AGENTS.md (how to log a reason) and " + GIT_START)
    print("Only git's part holds in such a tool: a push, a merge, and a commit that changes a rule or adds a key file; a delete, a send and a key read are not checked.")
    setup.host_lines()
    print("To take it out: %s" % behind.line("connect.py", "git", "--remove"))
    return 0


def git_remove(folder, yes=False):
    """Only what git_connect put: hooks that were there before it stay."""
    said = git_record()
    if said is None:
        print("This project has no git-only connection. Nothing was changed.")
        return 0
    if not setup.remove_git_hooks(said.get("hooks") or [], yes,
                                  behind.line("connect.py", "git", "--remove", "--yes")):
        return 1                        # nothing else either: the hooks still ask for a reason, logged as AGENTS.md says
    path = os.path.join(folder, "AGENTS.md")
    now = raw_of(path)
    if now and BEGIN in now and END in now and not lib.bad_link(path):
        head, rest = now.split(BEGIN, 1)
        tail = rest.split(END, 1)[1]
        tail = tail[1:] if tail.startswith(b"\n") else tail
        sep = str(said.get("sep") or "").encode()
        left = (head[:-len(sep)] if sep and head.endswith(sep) else head) + tail
        if left or not said.get("made"):
            lib.write_whole(path, left)
        else:
            os.remove(path)
        print("took Rulestop's lines out of AGENTS.md")
    if os.path.exists(os.path.join(folder, GIT_START)):
        os.remove(os.path.join(folder, GIT_START))
    drop_record("git")
    drop_start(folder)
    print("RULES.md and .rulestop/ are still here.")
    return 0


CLAW_PLUGIN = os.path.join(lib.PLUGIN, "openclaw")


def claw_lines(data, folder, remove):
    """OpenClaw's config with our lines put in or taken out; nothing of the person's is changed. "made" holds what
    was not there before, so that taking out leaves no empty shell behind."""
    for key in ("plugins",):
        if not isinstance(data.get(key, {}), dict):
            raise ValueError('"%s" is not an object' % key)
    old = adapters.openclaw.ours(data).get("config") or {}
    made, held = list(old.get("made") or []), [p for p in adapters.openclaw.projects(data) if p != folder]
    had = "plugins" in data
    plugins = data.setdefault("plugins", {})
    for key in ("load", "entries"):
        if not isinstance(plugins.get(key, {}), dict):
            raise ValueError('"plugins.%s" is not an object' % key)
    paths = (plugins.get("load") or {}).get("paths", [])
    if not isinstance(paths, list) or not isinstance(plugins.get("allow", []), list):
        raise ValueError('"plugins.load.paths" or "plugins.allow" is not a list')
    before = [CLAW_PLUGIN]
    if old.get("script"):                            # where Rulestop was when the lines were written
        before.append(os.path.join(os.path.dirname(os.path.dirname(str(old["script"]))), "openclaw"))
    paths = [p for p in paths if p not in before]
    if not remove or held:
        if not old:
            made = [name for name, there in (("plugins", had), ("load", "load" in plugins),
                    ("paths", "paths" in plugins.get("load", {})), ("entries", "entries" in plugins)) if not there]
        plugins.setdefault("load", {})["paths"] = paths + [CLAW_PLUGIN]
        if plugins.get("allow") and "rulestop" not in plugins["allow"]:
            plugins["allow"].append("rulestop")
            made.append("allow")
        plugins.setdefault("entries", {})["rulestop"] = {
            "enabled": True, "hooks": {"allowConversationAccess": True},
            "config": {"python": sys.executable, "script": os.path.join(lib.PLUGIN, "scripts", "adapt.py"),
                       "projects": held + ([] if remove else [folder]), "made": made}}
        return data
    plugins.get("entries", {}).pop("rulestop", None)
    if "load" in plugins:
        plugins["load"]["paths"] = paths
        if not paths and "paths" in made:
            del plugins["load"]["paths"]
    if "allow" in made and "rulestop" in plugins.get("allow", []):
        plugins["allow"].remove("rulestop")
    for key in ("load", "entries"):
        if key in made and not plugins.get(key):
            plugins.pop(key, None)
    if "plugins" in made and not plugins:
        del data["plugins"]
    return data


def claw_text(data, layout=(2, False, False, "\n", True)):
    """OpenClaw's config as text. layout is (indent, no space after , and :, non-ASCII escaped, line end, a last line
    end); the first one here is how this program writes it."""
    indent, tight, escaped, eol, last = layout
    marks = (",", ":") if tight else ((",", ": ") if indent is not None else (", ", ": "))
    text = json.dumps(data, indent=indent, separators=marks, ensure_ascii=bool(escaped))
    return (text + ("\n" if last else "")).replace("\n", eol)


def claw_layout(raw, data):
    """The layout that gives the person's file from its data, byte for byte, or None. Only the layout is kept: a copy
    of the file would keep a key the person later takes out of it."""
    for layout in itertools.product((2, 4, "\t", None), (False, True), (False, True), ("\n", "\r\n"), (True, False)):
        if claw_text(data, layout).encode("utf-8", "replace") == raw:
            return list(layout)
    return None


def claw(folder, remove):
    """OpenClaw keeps one config in the person's home, not in the project: (what to tell the person, it was done)."""
    path = adapters.openclaw.config_path()
    try:
        if os.path.islink(path):
            raise ValueError("it is a link")
        there = os.path.exists(path)
        data = adapters.openclaw.config()
        if not isinstance(data.get("plugins", {}), dict):
            raise ValueError('"plugins" is not an object')
        if remove and folder not in adapters.openclaw.projects(data):
            return "this project is not connected in %s" % path, True
        raw = raw_of(path) if there else None
        old = adapters.openclaw.ours(data).get("config") or {}
        ours_still = raw == claw_text(data).encode("utf-8")        # nobody has written the file since we did
        layout = old.get("layout") if old else None if raw is None else claw_layout(raw, data)
        data = claw_lines(data, folder, remove)
        entry = adapters.openclaw.ours(data)
        if entry and layout:
            entry["config"]["layout"] = layout
        back = claw_text(data, layout) if not entry and layout and ours_still else None
    except (OSError, ValueError, TypeError, AttributeError) as e:
        return ("Nothing was changed: %s cannot be read as plain JSON (%s). Change it yourself, or make it plain JSON "
                "and run this again." % (path, e)), False
    if not data:
        if there:
            os.remove(path)
        return "removed " + path, True
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    lib.write_whole(path, back or claw_text(data),
                    os.stat(path).st_mode & 0o777 if there else 0o600)
    return ("took Rulestop out of " if remove else "wrote   ") + path, True


HERMES_UNASKED = ("Hermes loads it at its next start, in the terminal, one-shot runs, cron and the gateway: a plugin needs no "
                  "approval of its own. Where nobody can be asked (cron, a one-shot run, --yolo, approvals off), a "
                  "question is not asked and the action is held.")


def hermes(folder, remove):
    """Hermes keeps its plugins and config.yaml in its own home folder: (what to tell the person, it was done)."""
    mod = adapters.hermes
    path, into = mod.config_path(), mod.installed()
    try:
        for target in (path, into, os.path.dirname(into)):
            if os.path.islink(target):
                raise ValueError("%s is a link" % target)
        if not os.path.isdir(mod.home()):
            raise ValueError("Hermes has no folder at %s: start Hermes once, or set HERMES_HOME" % mod.home())
        said, held = mod.settings(), [p for p in mod.projects() if p != folder]
        if not said and os.path.isdir(into) and set(os.listdir(into)) - {"__pycache__"}:
            raise ValueError("%s holds a plugin that connect.py did not write" % into)
        if remove and folder not in mod.projects():
            return "this project is not connected in %s" % into, True
        before = mod.read_config()
        made = list(said.get("made") or [])
        if remove and not held:
            after = mod.without_ours(before, made) if before is not None else None
        else:
            after, new = mod.with_ours(before)
            if not said:
                made = new + ([] if before is not None else ["file"]) + (
                    [] if os.path.isdir(os.path.dirname(into)) else ["plugins-dir"])
    except (OSError, ValueError, TypeError, AttributeError) as e:
        return ("Nothing was changed: %s cannot be read or written as it is (%s). Change it yourself, then run this "
                "again." % (path, e)), False

    def write_config():
        if after == before:
            return
        if "file" in made and remove and not after.strip():
            os.remove(path)
            return
        lib.write_whole(path, after.encode("utf-8"),
                        os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o600)

    if remove and not held:
        write_config()                  # first off the list, then the files
        for name in mod.FILES + ("settings.json",):
            if os.path.exists(os.path.join(into, name)):
                os.remove(os.path.join(into, name))
        shutil.rmtree(os.path.join(into, "__pycache__"), ignore_errors=True)
        for empty in [into] + ([os.path.dirname(into)] if "plugins-dir" in made else []):
            if os.path.isdir(empty) and not os.listdir(empty):
                os.rmdir(empty)
        return "took Rulestop out of " + mod.home(), True
    os.makedirs(into, mode=0o700, exist_ok=True)
    for name in mod.FILES:
        with open(os.path.join(mod.SOURCE, name), "rb") as f:
            lib.write_whole(os.path.join(into, name), f.read())
    lib.write_whole(os.path.join(into, "settings.json"), json.dumps(
        {"python": sys.executable, "script": os.path.join(lib.PLUGIN, "scripts", "adapt.py"),
         "projects": held + ([] if remove else [folder]), "made": made}, indent=2) + "\n", 0o600)
    write_config()                      # enabled only once its files are there
    return ("took this project out of " if remove else "wrote   ") + into + (
        "" if remove else " and enabled it in " + path), True


def opencode(folder, remove):
    """OpenCode loads every plugin in its global plugins folder, so no config file of the person's is touched:
    (what to tell the person, it was done)."""
    mod = adapters.opencode
    into, said = mod.installed(), mod.settings()
    plugins, ours = os.path.dirname(into), set(mod.FILES) | {"settings.json"}
    try:
        for target in (mod.config_dir(), plugins, into) + tuple(os.path.join(into, n) for n in sorted(ours)):
            if os.path.islink(target):
                raise ValueError("%s is a link" % target)
        if os.path.isdir(into) and os.listdir(into) and (not said or set(os.listdir(into)) - ours):
            raise ValueError("%s holds something connect.py did not write" % into)
    except (OSError, ValueError) as e:
        return "Nothing was changed: %s. Change it yourself, then run this again." % e, False
    if remove and folder not in mod.projects():
        return "this project is not connected in %s" % into, True
    held = [p for p in mod.projects() if p != folder]
    made = list(said.get("made") or [])
    if remove and not held:
        for name in ours:
            if os.path.exists(os.path.join(into, name)):
                os.remove(os.path.join(into, name))
        for path, key in ((into, None), (plugins, "plugins"), (mod.config_dir(), "config")):
            if os.path.isdir(path) and not os.listdir(path) and (key is None or key in made):
                os.rmdir(path)
        return "took Rulestop out of " + plugins, True
    if not said:
        made = [key for key, path in (("plugins", plugins), ("config", mod.config_dir())) if not os.path.isdir(path)]
    os.makedirs(into, mode=0o700, exist_ok=True)
    lib.write_whole(os.path.join(into, "settings.json"), json.dumps(
        {"python": sys.executable, "script": os.path.join(lib.PLUGIN, "scripts", "adapt.py"),
         "projects": held + ([] if remove else [folder]), "made": made}, indent=2) + "\n", 0o600)
    for name in mod.FILES:              # the settings first: a plugin without them would refuse every action
        with open(os.path.join(mod.SOURCE, name), "rb") as f:
            lib.write_whole(os.path.join(into, name), f.read())
    return ("took this project out of " if remove else "wrote   ") + into, True


def remove_all(folder, left=None):
    """Every tool's hooks of ours out of this project, for setup.py --forget: left behind, they would refuse every
    action once .rulestop/ or Rulestop itself is gone. Returns what to tell the person. `left` gets one entry for
    each tool where this folder may still be connected."""
    said, left = [], [] if left is None else left

    def take(name, how):
        words, done = how(folder, True)
        said.append("%s: %s" % (name, words))
        if not done:
            left.append(name)
    for tool, name in FILES.items():
        path = os.path.join(folder, name)
        try:
            if b"adapt.py" not in (raw_of(path) or b""):
                continue
            if lib.bad_link(path):
                raise ValueError(lib.bad_link(path))
            data = lib.strict_json(path)
            if data != strip_all(tool, data):
                said.append(edit(tool, folder, True))
        except (OSError, ValueError, AttributeError, TypeError):
            said.append("%s still holds Rulestop's hooks and cannot be read. Take them out yourself." % name)
            left.append(name)
    drop_start(folder)
    try:
        held = folder in adapters.openclaw.projects(adapters.openclaw.config())
    except (OSError, ValueError, AttributeError):
        held, where = False, adapters.openclaw.config_path()
        try:
            holds = b"rulestop" in (raw_of(where) or b"")
        except OSError:
            holds = True                    # it is there and cannot be opened
        if holds:
            left.append("OpenClaw")
            said.append("OpenClaw: %s cannot be read and may still hold Rulestop's lines. If its list of projects names %s, "
                        "take that folder out yourself; leave other folders, which are other projects'." % (where, folder))
    if held:
        take("OpenClaw", claw)
    for name, tool, how in (("Hermes", adapters.hermes, hermes), ("OpenCode", adapters.opencode, opencode)):
        where = os.path.join(tool.installed(), "settings.json")
        if os.path.lexists(where) and not isinstance(tool.settings().get("projects"), list):
            said.append("%s: %s cannot be read, so whether %s is still connected there is not known. If it lists that folder, "
                        "take it out yourself; leave other folders, which are other projects'." % (name, where, folder))
            left.append(name)
        ours = [os.path.join(tool.installed(), n) for n in tool.FILES]
        try:
            lost = not os.path.lexists(where) and any(b"rulestop" in (raw_of(p) or b"").lower() for p in ours)
        except OSError:
            lost = True                     # it is there and cannot be opened
        if lost:
            said.append("%s: %s holds Rulestop's plugin without its settings.json, so it can refuse every action, and "
                        "whether %s was connected is not known. Delete that plugin folder yourself, then run connect.py "
                        "again in any other project that used it." % (name, tool.installed(), folder))
            left.append(name)
        if folder in tool.projects():
            take(name, how)
    return said


def set_up():
    """The project is set up if it was not; setup writes inside the project only."""
    if os.path.isfile(lib.home("enforcement.json")):
        return True
    keep, lib.remember = lib.remember, lambda: None
    try:
        return not setup.main(["--no-look"])
    finally:
        lib.remember = keep


def main(argv):
    try:
        return run(argv)
    except OSError as e:
        print(lib.not_written(e))
        return 1


def run(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    words, project, named = list(argv), None, []
    for flag in ("--in", "--of"):
        if flag in words:
            k = words.index(flag)
            named += words[k:k + 2]
            del words[k:k + 2]
    if "--project" in words:
        k = words.index("--project")
        if not words[k + 1:] or words[k + 1].startswith("--"):
            print("Nothing was changed: --project needs a folder after it.\n\n%s" % __doc__)
            return 2
        project = words[k + 1]
        del words[k:k + 2]
    tool = words[0] if words else ""
    if tool not in FILES and tool not in adapters.PLUGINS and tool != "git":
        if tool:
            print("Nothing was changed: %r is not a tool connect.py knows. Use one of the names below.\n" % tool)
        print(__doc__)
        return 1
    rest = words[1:]
    known = ("--remove", "--yes") if tool == "git" and "--remove" in rest else ("--remove",)
    unknown = [w for w in rest if w not in known]
    if unknown:
        print("Nothing was changed: %r is not an option of connect.py.\n\n%s" % (unknown[0], __doc__))
        return 2
    folder = os.path.realpath(project if project is not None else os.getcwd())
    if not os.path.isdir(folder):
        print("Nothing was changed: there is no folder at %s." % folder)
        return 1
    os.environ["CLAUDE_PROJECT_DIR"] = folder
    elsewhere = behind.only_here(named, folder)[1]
    if elsewhere:
        print(elsewhere)
        return 2
    if "--remove" in argv:
        return connect(tool, folder, argv)
    fresh = not os.path.isfile(lib.home("enforcement.json"))
    code = connect(tool, folder, argv)
    if fresh and not code:
        screen.show()
    if not code:
        if not rest and setup.at_terminal() and not setup.packs.on():
            setup.ask_packs()
        else:
            if not setup.at_terminal() and not setup.packs.on():
                setup.ask_through_the_agent()
            setup.see_packs()
        import doctor                       # here: doctor imports this file
        print(doctor.short(tool))
    return code


def holds_ours(tool, folder):
    path = os.path.join(folder, FILES[tool])
    if not os.path.exists(path):
        return False
    data = lib.strict_json(path)
    return data != strip_all(tool, data)


def our_lines(found):
    """Every command line of ours anywhere in a hooks file."""
    if isinstance(found, dict):
        line = found.get("command", found.get("bash"))
        if our_command(line):
            yield line
        found = list(found.values())
    if isinstance(found, list):
        for one in found:
            yield from our_lines(one)


def from_cursor(folder):
    """True where `cursor` wrote every line of ours in the Grok file. A line without the mark was put there by
    `grok`, or by an older Rulestop: the file is the person's own, and `cursor` never takes it out."""
    path = os.path.join(folder, FILES["grok"])
    lines = list(our_lines(lib.strict_json(path))) if os.path.exists(path) else []
    matched = [OURS.fullmatch(line) for line in lines]
    return bool(lines) and all(m and m.group(4) for m in matched)


def readable(tool, folder):
    """None, or why the tool's hooks file cannot be read and changed as it is."""
    path = os.path.join(folder, FILES[tool])
    if lib.bad_link(path):
        return "%s %s. Put a real file or folder there and run this again." % (FILES[tool], lib.bad_link(path))
    try:
        if not os.path.exists(path):
            return None
        data = lib.strict_json(path)
        if not isinstance(data, dict):
            raise ValueError("not an object")
        held = data.get("rulestop" if tool == "antigravity" else "hooks")
        if held and not (isinstance(held, dict) and all(
                isinstance(held.get(name, []), list) for name in hooks_for(tool, START))):
            raise ValueError('its "hooks" is not in the form this tool reads')
    except (OSError, ValueError) as e:
        return "%s cannot be read (%s)." % (FILES[tool], e)
    return None


def writable(tool, folder):
    """None, or why the tool's hooks file, or the folder it lies in, cannot be written."""
    path = os.path.join(folder, FILES[tool])
    if os.path.lexists(path) and (not os.path.isfile(path) or not os.access(path, os.W_OK)):
        return "%s cannot be written: it is read-only, or is not a file." % FILES[tool]
    parent = os.path.dirname(path)
    while not os.path.lexists(parent):
        parent = os.path.dirname(parent)
    if not os.path.isdir(parent) or not os.access(parent, os.W_OK | os.X_OK):
        return "%s cannot be written: %s is read-only, or is not a folder." % (FILES[tool], os.path.relpath(parent, folder))
    return None


def not_ours_to_read(folder):
    """True for a Grok file that cannot be read and holds nothing of ours: removing `cursor` has no business with it."""
    raw = raw_of(os.path.join(folder, FILES["grok"]))
    return raw is not None and b"adapt.py" not in raw


def grok_removed(folder):
    """There after the person took Grok's hooks out by name, so the doctor does not ask for them back. A note of
    this computer's, one for each folder."""
    key = hashlib.sha256(os.path.realpath(folder).encode("utf-8", "surrogateescape")).hexdigest()[:12]
    return lib.home("state", "grok-removed-" + key)


def note_grok(folder, removed):
    path = grok_removed(folder)
    if removed and os.path.isdir(os.path.dirname(os.path.dirname(path))):
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        lib.write_whole(path, "", 0o600)
    elif not removed and os.path.exists(path):
        os.remove(path)


def connect(tool, folder, argv):
    """Put the hooks of one tool in, or take them out."""
    if tool == "git":
        return git_remove(folder, "--yes" in argv) if "--remove" in argv else git_connect(folder)
    if tool == "openclaw":
        if "--remove" in argv:
            said, done = claw(folder, True)
            print(said)
            if done:
                lib.mark_connected_elsewhere("openclaw", False)
            return 0 if done else 1
        try:                                        # a config that cannot be read: nothing at all is changed
            claw_lines(adapters.openclaw.config(), folder, False)
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print("Nothing was changed: %s cannot be read as plain JSON (%s)." % (adapters.openclaw.config_path(), e))
            return 1
        new = not os.path.isfile(lib.home("enforcement.json"))
        setup.SAY_ON = False                        # "on" is said below, and only if OpenClaw loads the plugin
        try:
            if not set_up():
                return 1
        finally:
            setup.SAY_ON = True
        said, done = claw(folder, False)
        print(said)
        if done:
            print("OpenClaw's config is yours alone and holds paths of this computer. Restart a running gateway.")
            tried = adapters.openclaw.said_loaded()
            print(tried)
            print("To take it out: %s" % behind.line("connect.py", "openclaw", "--remove"))
            done = not tried.startswith("OpenClaw did not load")   # a plugin that did not load stops nothing
            if done and new:
                import doctor
                print(doctor.on_line(claude=False))
        if done:
            lib.mark_connected_elsewhere("openclaw", True)
        return 0 if done else 1
    if tool == "hermes":
        if "--remove" in argv:
            said, done = hermes(folder, True)
            print(said)
            if done:
                lib.mark_connected_elsewhere("hermes", False)
            return 0 if done else 1
        if not os.path.isdir(adapters.hermes.home()):
            print(hermes(folder, False)[0])
            return 1
        try:                                        # a config that cannot be read: nothing at all is changed
            adapters.hermes.with_ours(adapters.hermes.read_config())
        except (OSError, ValueError) as e:
            print("Nothing was changed: %s cannot be read (%s)." % (adapters.hermes.config_path(), e))
            return 1
        if not set_up():
            return 1
        said, done = hermes(folder, False)
        print(said)
        if done:
            print(HERMES_UNASKED)
            print("To take it out: %s" % behind.line("connect.py", "hermes", "--remove"))
            lib.mark_connected_elsewhere("hermes", True)
        return 0 if done else 1
    if tool == "opencode":
        if "--remove" in argv:
            said, done = opencode(folder, True)
            print(said)
            if done:
                lib.mark_connected_elsewhere("opencode", False)
            return 0 if done else 1
        if not set_up():
            return 1
        said, done = opencode(folder, False)
        print(said)
        if done:
            print("No config file of OpenCode's was changed. %s." % adapters.opencode.UNSEEN)
            print("Where OpenCode would ask you, the action is stopped: it can answer its own question (--auto).")
            for why in adapters.opencode.off():
                print("Checks are off there: %s." % why)
            print("To take it out: %s" % behind.line("connect.py", "opencode", "--remove"))
            lib.mark_connected_elsewhere("opencode", True)
        return 0 if done else 1
    # Cursor is now Grok Build: its desktop app reads Cursor's file, its terminal only Grok's, so `cursor` sees to both.
    # Both are looked at before either is written.
    removing = "--remove" in argv
    files = [tool] + (["grok"] if tool == "cursor" else [])
    try:
        if removing and tool == "cursor" and not_ours_to_read(folder) and readable("grok", folder):
            files = [tool]
    except OSError as e:
        print("Nothing was changed: %s cannot be read (%s)." % (FILES["grok"], e.strerror))
        return 1
    for why in filter(None, (readable(t, folder) for t in files)):
        print("Nothing was changed: %s" % why)
        return 1
    if removing and files[1:] and not from_cursor(folder):
        files = [tool]
    for why in filter(None, (writable(t, folder) for t in files
                             if not removing or holds_ours(t, folder))):
        print("Nothing was changed: %s Put that right and run this again." % why)
        return 1
    if removing:
        done = []
        for t in files:
            try:
                print(edit(t, folder, True))
            except OSError as e:
                print(lib.not_written(e))
                if done:
                    print("Half done. Taken out: %s. STILL connected: %s. Put that right and run this again."
                          % (", ".join(FILES[d] for d in done), FILES[t]))
                return 1
            done.append(t)
        if tool == "grok":
            note_grok(folder, True)
        if tool == "cursor" and not not_ours_to_read(folder) and holds_ours("grok", folder):
            print("%s still holds Rulestop's hooks: Grok Build's terminal was connected by itself (with `grok`, or by an "
                  "older Rulestop), so it stays connected. To take it out: %s"
                  % (FILES["grok"], behind.line("connect.py", "grok", "--remove")))
        drop_start(folder)
        if os.path.isdir(os.path.join(folder, ".rulestop")):
            print("RULES.md and .rulestop/ are still here.")
        return 0
    if not set_up():
        return 1
    where = start_path(folder)
    if not re.fullmatch(r"[\w ./-]+", where):
        print("Nothing was changed: the folder's name inside the repository has a character the hook line cannot carry: %s" % where)
        return 1
    lay_start(folder)
    # a Grok connection made by itself stays unmarked: theirs
    mark = tool == "cursor" and (not holds_ours("grok", folder) or from_cursor(folder))
    print(edit(tool, folder, False))
    if tool == "cursor":
        try:
            edit("grok", folder, False, mark)
        except OSError as e:
            print(lib.not_written(e))
            print("Half done. Connected now: %s (Cursor's old command line, and the desktop app, which has not been tried). NOT connected: %s, so "
                  "Grok Build's terminal (the command grok) runs no check. Put that right and run this again."
                  % (FILES["cursor"], FILES["grok"]))
            print(adapters.TOOLS[tool].AFTER)
            return 1
        print("Grok Build's terminal reads only %s, so that was written too: run /hooks-trust there." % FILES["grok"])
    if tool in ("cursor", "grok"):
        note_grok(folder, False)
    print("Commit the files it wrote: they name no path of yours. Each person runs connect.py once on their own computer.")
    print(adapters.TOOLS[tool].AFTER)
    print("To take it out: %s" % behind.line("connect.py", tool, "--remove"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
