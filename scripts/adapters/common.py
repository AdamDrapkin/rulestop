"""What the six tools' files share: the form of a call, the shapes more than one tool uses, and the line a tool starts."""
import hashlib, json, os, re, shlex, sys, time

import lib, shell

NO_RUN = "Action stopped: the check could not run. What to do: tell the person."
CANNOT_ASK = ('Action stopped: the settings say to ask the person first ("ask"), and this tool cannot ask from a hook. '
              "What to do: the person does this in their own terminal.")


def call(name, tool_input):
    return (name, tool_input)


def shell_call(*words):
    return call("Bash", {"command": " ".join(shlex.quote(w) for w in words)})


def patch_calls(patch, cwd):
    """Codex's apply_patch: one text that adds, changes, deletes and moves files."""
    files = []                                       # [kind, path, moved to, hunks of (old lines, new lines)]
    for line in patch.split("\n"):
        m = re.match(r"\*\*\* (Add|Update|Delete) File: (.+)$", line.rstrip("\r"))
        if m:
            files.append([m.group(1), m.group(2).strip(), None, [([], [])]])
        elif not files:
            continue
        elif line.startswith("*** Move to: "):
            files[-1][2] = line[len("*** Move to: "):].strip()
        elif line.startswith("@@"):
            files[-1][3].append(([], []))
        elif not line.startswith("***"):
            old, new = files[-1][3][-1]
            if line[:1] in ("-", " ", ""):
                old.append(line[1:])
            if line[:1] in ("+", " ", ""):
                new.append(line[1:])
    if not files:
        raise ValueError("no file in the patch")
    out = []
    for kind, path, moved, hunks in files:
        full = os.path.join(cwd, path)
        if kind == "Delete":
            out.append(shell_call("rm", "--", full))
        elif kind == "Add":
            out.append(call("Write", {"file_path": full, "content": "".join(l + "\n" for _, new in hunks for l in new)}))
        else:
            edits = [{"old_string": "\n".join(old), "new_string": "\n".join(new)} for old, new in hunks if old or new]
            out.append(call("MultiEdit", {"file_path": full, "edits": edits}))
            if moved:
                out.append(shell_call("mv", "--", full, os.path.join(cwd, moved)))
                out.append(call("MultiEdit", {"file_path": os.path.join(cwd, moved), "edits": edits}))
    return out


def mcp_name(server, tool):
    return "mcp__%s__%s" % (server, tool)


class Unread(ValueError):
    """An input in a shape not known here. It is refused, and only the names of its fields are written down."""


PATHS = ("path", "file_path")
WRITTEN = ("content", "file_text")                   # the whole new file
CHANGED = (("old_str", "new_str"), ("old_string", "new_string"))
FILE_WORDS = set(PATHS + WRITTEN) | {w for pair in CHANGED for w in pair}
# tools that write no file, by their Claude names; Copilot's page lists these for its own tools
READERS = {"grok": ("Read", "Grep", "Glob"),
           "copilot": ("Read", "Grep", "Glob", "WebFetch", "WebSearch", "AskUserQuestion", "TodoWrite")}


def settings_json(text):
    """Copilot's workspace files may hold comments and trailing commas."""
    bare = re.sub(r'("(?:\\.|[^"\\\n])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or " ", text, flags=re.S)
    return json.loads(re.sub(r'("(?:\\.|[^"\\\n])*")|,(?=\s*[}\]])', lambda m: m.group(1) or "", bare))


def field_names(value):
    """The names of an input's fields, never what is in them. A name that does not look like one is not shown."""
    if not isinstance(value, dict):
        return type(value).__name__
    return ",".join(sorted(k if re.fullmatch(r"[A-Za-z_]\w{0,39}", k) else "?" for k in value))


def shaped_call(mod, name, a, cwd):
    """Grok Build and Copilot CLI. A file action is taken only with a path and what will be written; mod is the
    tool's file, which holds its own names."""
    early = mod.early_call(name, a, cwd)
    if early is not None:
        return early
    if not isinstance(a, dict):
        raise Unread()
    if name.startswith("mcp__"):
        return [call(name, a)]
    keys = set(a)
    if isinstance(a.get("command"), str) and not keys & FILE_WORDS and name not in ("Write", "Edit"):
        return [call(mod.shell_name(), {"command": a["command"]})]
    where = keys & set(PATHS)
    if name != "Bash" and len(where) == 1 and all(isinstance(v, str) for v in a.values()):
        key = where.pop()
        rest = keys - {key}
        if a[key] and len(rest) == 1 and rest <= set(WRITTEN):
            return [call("Write", {"file_path": os.path.join(cwd, a[key]), "content": a[rest.pop()]})]
        for old, new in CHANGED:
            if a[key] and rest == {old, new}:
                edit = {"old_string": a[old], "new_string": a[new]}
                return [call("MultiEdit", {"file_path": os.path.join(cwd, a[key]), "edits": [edit]})]
    raise Unread()


def hook_calls(mod, d, cwd):
    name = str(d.get("toolName") if "toolName" in d else d.get("tool_name") or "")
    a = raw_input(d)
    try:
        return shaped_call(mod, name, a, cwd)
    except Unread:
        shown = name if re.fullmatch(r"[\w.:-]{1,60}", name) else "?"
        lib.log(mod.NAME, "unread", "could not read it: tool %s, input fields %s, event fields %s"
                % (shown, field_names(a), field_names(d)))
        raise


def raw_input(d):
    a = next((d[k] for k in ("toolInput", "toolArgs", "tool_input") if k in d), None)
    if isinstance(a, str):
        try:
            return json.loads(a)
        except ValueError:
            return a
    return a


def session_of(d):
    return str(d.get("session_id") or d.get("sessionId") or d.get("conversation_id") or d.get("conversationId") or "none")


def folder_of(d):
    args = (d.get("toolCall") or {}).get("args") or {}
    return str(args.get("Cwd") or d.get("cwd") or d.get("workspaceRoot") or
               (d.get("workspace_roots") or d.get("workspacePaths") or [None])[0] or lib.project())


def seen_after(mod, d, cwd):
    """An action that has run, for Grok Build and Copilot CLI: a shape not known is kept under the tool's own name."""
    name = str(d.get("toolName") if "toolName" in d else d["tool_name"])
    a = raw_input(d)
    found = shaped_call(mod, name, a, cwd)
    if found:
        return found
    a = dict(a) if isinstance(a, dict) else {}
    path = a.pop("target_file", a.pop("path", a.get("file_path")))
    if isinstance(path, str):
        a["file_path"] = os.path.join(cwd, path)
    return [call(mod.SEEN.get(name.lower(), name), a)]


def tail_rows(path):
    """The lines of a tool's own session file that hold an object, from its last two million bytes."""
    try:
        with open(str(path), "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - 2000000))
            lines = f.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


# ---------- switching us off: a tool's own settings lie outside the project, where no other check looks ----------
def off_reason(tool, what):
    return ("Change stopped: that would change or switch off Rulestop in %s (%s). "
            "What to do: the person makes this change themselves." % (tool, what))


# a command that can change a file, by its words
CHANGES = re.compile(r"(?:^|[;&|(\n\s])(?:\S*/)?(?:rm|mv|cp|ln|rmdir|truncate|tee|dd|install|rsync|unlink|chmod)\s|>|"
                     r"\bsed\b[^;&|\n]*\s-i|\b(?:perl|ruby)\b[^;&|\n]*\s-[a-z0-9]*i|\s-delete\b|\.write|"
                     r"\b(?:remove|unlink|rmtree|rename|replace)\(|\bopen\([^)]*,\s*[wax]|"
                     r"(?:^|[;&|(\n\s])(?:\S*/)?(?:g?patch|ed|ex|vim?|nvim|emacs|nano)\s|"
                     r"\bgit\b[^;&|\n]*\s(?:checkout|restore|apply|reset|stash|clean)\b|"
                     r"(?i:\[(?:system\.)?io\.(?:file|directory)\]::(?:write|append|create|delete|move|copy|replace))")
HARMLESS = re.compile(r"\d?>&\d|\d?>\s*/dev/null")


def taken(line):
    """The names one simple command takes away or moves off, not where it moves them to."""
    code = re.search(r"\b(rmtree|rename|move)\((.*)", line)
    if code:                                            # a script's own words: what it is given first
        return re.split(r"[\s,()]+", code.group(2))[:1]
    words = line.split()
    while words and (re.match(r"\w+=", words[0]) or words[0] in ("sudo", "command", "env", "nohup", "time")):
        words = words[1:]
    verb = os.path.basename(words[0]) if words else ""
    names = [w for w in words[1:] if not w.startswith("-")]
    if verb in ("rm", "unlink"):
        return names
    if verb == "mv":
        return names[:-1]
    if verb == "find" and re.search(r"\s-delete\b|\brm\b", line):
        return names[:1]
    return []


def windows():
    return os.sep == "\\"


def readings(command):
    """The command as bash reads it and, on Windows, as PowerShell and cmd do: there a backslash is part of a path,
    and which shell will run the line is not said."""
    yield command
    if windows() and "\\" in command:
        yield shell.slashed(command)


def switches_off(command, cwd, switches, held, above, homes):
    """Does this command change a held settings file, or run one of the tool's own words that switch us off?"""
    return any(read_switches_off(line, cwd, switches, held, above, homes) for line in readings(command))


def read_switches_off(command, cwd, switches, held, above, homes):
    text = re.sub("[\"'\\\\`^]", "", command)
    text = shell.ps_as_bash(text)
    if any(rx.search(text) for rx in switches):
        return True
    if not CHANGES.search(HARMLESS.sub("", text)):
        return False

    def named(line):
        """PowerShell's and the tool's own names for folders, written out."""
        line = re.sub(r"(?i)\$\{?env:(\w+)\}?", r"$\1", line)
        for name, value in homes.items():
            line = re.sub(r"\$\{?%s\}?" % name, lambda m: value, line)
        return re.sub(r"\$(?:\{HOME\}|HOME(?![A-Za-z0-9_]))", lambda m: os.path.expanduser("~"), line)

    def path(word):
        return shell.drive(os.path.expandvars(os.path.expanduser(word)), windows())     # git bash: /c/x is C:/x
    text = named(text)
    words = [path(w) for w in re.split(r"[\s;&|()<>=,]+", text) if w]
    moves = ("cd", "pushd", "-C", "Set-Location", "Push-Location", "sl", "chdir")
    bases = [cwd] + [os.path.join(cwd, words[i + 1]) for i, w in enumerate(words[:-1]) if w in moves]
    # a path in quotes may hold spaces
    # each kind of quote by itself: one may stand inside the other, and '' is a pair of its own
    spaced = [path(named(q)) for kind in (r'"([^"\n]*)"', r"'([^'\n]*)'", r"""["']((?:[A-Za-z]:|~|/)[^"'\n]*)["']""") for q in re.findall(kind, command.replace("'\"'\"'", "'"))
              if re.search(r"\s", q)]
    words += spaced
    gone = [path(w) for line in re.split(r"[;&|\n]+", text) for w in taken(line)]
    if gone:
        gone += spaced
    if any(above(os.path.join(base, w)) for base in bases for w in gone):
        return True
    return any(held(os.path.join(base, w)) for base in bases for w in words)


def refusal(calls, cwd, off, switches, held, above, homes):
    """off, when these calls would switch us off from inside the tool; else None. Held while protect is on."""
    if lib.mode("protect") != "block":
        return None
    for name, ti in calls:
        if name in ("Write", "Edit", "MultiEdit") and held(os.path.join(cwd, str(ti.get("file_path")))):
            return off
        if name in ("Bash", "PowerShell") and switches_off(str(ti.get("command")), cwd, switches, held, above, homes):
            return off
    return None


def own_files(files):
    """(is this one of them, is this a folder one of them lies in) for files named whole."""
    def real(path):
        return os.path.normcase(os.path.realpath(path))

    def held(path):
        return real(path) in [real(f) for f in files()]

    def above(path):
        top = real(re.sub(r"/\*+$", "", path) or "/").rstrip(os.sep) + os.sep
        return any(real(f).startswith(top) for f in files())
    return held, above


def home_of(name, *default):
    """The folder a variable names, else this one under the person's home."""
    return os.environ.get(name) or os.path.join(os.path.expanduser("~"), *default)


def last_reply(path, read_line, wait):
    """The last answer, from the file a tool names. read_line(event, text, settled) keeps the tool's own form of a
    line; with wait set, an answer not yet settled is read again (a tool may write it late)."""
    for attempt in range(3):
        text, settled = "", False
        try:
            with open(str(path), "rb") as f:
                f.seek(max(0, os.fstat(f.fileno()).st_size - 2000000))
                lines = f.read().decode("utf-8", "replace").split("\n")
        except OSError:
            return ""
        for line in lines:
            try:
                text, settled = read_line(json.loads(line), text, settled)
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
        if not wait or settled:
            break
        time.sleep(0.3)
    return text


def user_file(*parts):
    """The text of a file in the person's home folder, "" when there is none."""
    return lib.read(os.path.join(os.path.expanduser("~"), *parts))


def held_json(text):
    """A settings file as an object, comments and trailing commas passed over; {} when it is none."""
    try:
        data = settings_json(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def lines_mark(mod):
    """A mark of our hooks as they stand in this project's file: changed lines have not been approved or run yet."""
    data = held_json(lib.read(os.path.join(lib.project(), mod.FILE)))
    held = data.get("rulestop", data.get("hooks"))
    return hashlib.sha256(json.dumps(held, sort_keys=True).encode()).hexdigest()


def quote(word):
    return '"%s"' % word if os.name == "nt" else shlex.quote(word)


def powershell(line):
    """A field a tool keeps for Windows PowerShell only. A program that cannot start must end as a refusal there too."""
    return "try { %s; exit $LASTEXITCODE } catch { exit 2 }" % line
# rulestop: whole
