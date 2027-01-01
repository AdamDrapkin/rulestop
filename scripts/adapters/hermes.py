"""Hermes Agent: its tools and its answers. It is connected by a Python plugin, not by a hooks file: the plugin in
hermes/ sends each event to adapt.py as {sessionId, cwd (where the terminal is), toolName, params} and reads back one
answer. The tool names and their inputs are those of Hermes 1.0.8."""
import ast, hashlib, json, os, re, shlex

import lib
from .common import call, refusal, shell_call

NAME = "hermes"
LIMIT = 9                       # seconds until we answer ourselves: the plugin gives up at 12, Hermes at 30


class Unread(ValueError):
    pass


def folder(d):
    """Where a command runs: its own workdir, else where the terminal is."""
    base = str(d.get("cwd") or os.getcwd())
    given = d.get("params")
    workdir = given.get("workdir") if isinstance(given, dict) else None
    return os.path.normpath(os.path.join(base, os.path.expanduser(str(workdir)))) if workdir else base


def _text(a, key):
    value = a.get(key)
    if not isinstance(value, str) or not value:
        raise Unread("no " + key)
    return value


def _path(a, cwd):
    return os.path.join(cwd, os.path.expandvars(os.path.expanduser(_text(a, "path"))))


# the markers of Hermes' own patch reader (tools/builtin/files/v4a.py): it takes them with or without the spaces
BEGIN = re.compile(r"^\*\*\*\s*Begin\s+Patch\s*$")
END = re.compile(r"^\*\*\*\s*End\s+Patch\s*$")
OPS = tuple((kind, re.compile(r"\*\*\*\s*%s\s+File:\s*%s" % (kind, rest))) for kind, rest in (
    ("Update", "(.+)"), ("Add", "(.+)"), ("Delete", "(.+)"), ("Move", r"(.+?)\s*->\s*(.+)")))


def patch_calls(patch, cwd):
    lines = [l[:-1] if l.endswith("\r") else l for l in patch.split("\n")]
    begin = next((i for i, l in enumerate(lines) if BEGIN.match(l)), -1)
    ops = []                                        # [kind, paths, hunks of (old lines, new lines)]
    for line in lines[begin + 1:]:
        if END.match(line):
            break
        found = next(((kind, m) for kind, rx in OPS if (m := rx.match(line))), None)
        if found:
            ops.append([found[0], [os.path.join(cwd, os.path.expanduser(g.strip())) for g in found[1].groups()],
                        [([], [])]])
        elif ops and line.startswith("@@"):
            ops[-1][2].append(([], []))
        elif ops and line and not line.startswith("\\"):
            old, new = ops[-1][2][-1]
            prefix, text = (line[0], line[1:]) if line[0] in "+- " else (" ", line)
            if prefix != "+":
                old.append(text)
            if prefix != "-":
                new.append(text)
    if not ops:
        raise Unread("no file in the patch")
    out = []
    for kind, paths, hunks in ops:
        if kind == "Delete":
            out.append(shell_call("rm", "--", paths[0]))
        elif kind == "Move":
            out.append(shell_call("mv", "--", *paths))
        elif kind == "Add":
            out.append(call("Write", {"file_path": paths[0], "content": "".join(l + "\n" for _, new in hunks for l in new)}))
        else:
            out.append(call("MultiEdit", {"file_path": paths[0], "edits": [
                {"old_string": "\n".join(old), "new_string": "\n".join(new)} for old, new in hunks if old or new]}))
    return out


STARTS = ("system", "popen", "run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput")


def commands_in(code):
    """The commands a script writes out in full where it starts a program. Hermes starts them without a tool call,
    so they are read from the script before it runs."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return []
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        if getattr(node.func, "attr", getattr(node.func, "id", None)) not in STARTS:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            found.append(first.value)
        elif isinstance(first, (ast.List, ast.Tuple)) and first.elts and all(
                isinstance(e, ast.Constant) and isinstance(e.value, str) for e in first.elts):
            found.append(" ".join(shlex.quote(e.value) for e in first.elts))
    return found


def calls(event, d, cwd):
    name, a = str(d.get("toolName") or ""), d.get("params")
    if not isinstance(a, dict):
        raise Unread("no input")
    if name == "terminal":
        return [call("Bash", {"command": _text(a, "command")})]
    if name == "process_manage":                      # typed into a running command, which may be a shell
        typed = str(a.get("data") or "").strip() if a.get("action") in ("write", "submit") else ""
        return [call("Bash", {"command": typed})] if typed else []
    if name == "execute_code":                        # the script's own file and process calls are no tool calls
        code = _text(a, "code")
        return [call("Bash", {"command": c}) for c in ["python3 -c " + shlex.quote(code)] + commands_in(code)]
    if name == "read_file":
        return [call("Read", {"file_path": _path(a, cwd)})]
    if name == "search_files":                        # it shows what a file holds
        full = _path(a, cwd) if a.get("path") else cwd
        if os.path.isfile(full):
            return [call("Read", {"file_path": full})]
        return [call("Grep", {"pattern": str(a.get("pattern") or ""), "path": full})]
    if name == "write_file":
        if not isinstance(a.get("content"), str):
            raise Unread("no content")
        return [call("Write", {"file_path": _path(a, cwd), "content": a["content"]})]
    if name == "patch":                               # two shapes: one replacement, or a patch text
        if str(a.get("patch") or "").strip():
            found = patch_calls(a["patch"], cwd)
            return found + (calls(event, dict(d, params=dict(a, patch="")), cwd) if a.get("path") else [])
        if not isinstance(a.get("new_string"), str):
            raise Unread("no new_string")
        return [call("MultiEdit", {"file_path": _path(a, cwd), "edits": [
            {"old_string": _text(a, "old_string"), "new_string": a["new_string"]}]})]
    if name == "delegate_task":
        tasks = a.get("tasks")
        if isinstance(tasks, str):
            tasks = json.loads(tasks)
        jobs = [t for t in tasks or [] if isinstance(t, dict)]
        if not jobs and a.get("goal"):                # one job alone is given without the list
            jobs = [a]
        if a.get("action") in ("steer", "continue") or not jobs and a.get("message"):
            jobs = [{"goal": a.get("message")}]
        return [call("Task", {"prompt": str(t.get("goal") or t.get("prompt") or ""), "description": "delegated"})
                for t in jobs]
    return [call(name, a)]                            # connected tools are named mcp__server__tool there too


def answer(why):
    return {"block": True, "reason": why} if why else {"allow": True}


def ask(question, event, calls, cwd):
    return {"ask": question}


def after_calls(d, cwd):
    return calls("post", d, cwd)


def failed(d, shell):
    """True, False, or None when Hermes does not say: a command passed only when its exit code is there and is 0."""
    result = d.get("result") if isinstance(d.get("result"), dict) else {}
    if d.get("error") or result.get("status") in ("error", "timeout", "cancelled"):
        return True
    if not shell:
        return False
    code = result.get("exit_code")
    return code != 0 if type(code) is int else None


def reply(event, d):
    """(what the check on a finished reply is given, the answer the plugin reads)."""
    payload = {"session_id": d.get("sessionId"), "cwd": d.get("cwd"), "hook_event_name": "Stop",
               "stop_hook_active": bool(d.get("stopHookActive")), "last_assistant_message": d.get("lastAssistantMessage")}
    return payload, lambda out: {"revise": out["reason"]} if out.get("decision") == "block" else {}


# ---------- connecting it: Hermes keeps its plugins and its config.yaml in its own home folder ----------
SOURCE = os.path.join(lib.PLUGIN, "hermes")
FILES = ("plugin.yaml", "__init__.py")


def home():
    """HERMES_HOME, else Hermes' own default (hermes_constants.py)."""
    named = os.environ.get("HERMES_HOME", "").strip()
    if named:
        return os.path.expanduser(named)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", "").strip() or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, "hermes")
    return os.path.join(os.path.expanduser("~"), ".hermes")


def config_path():
    return os.path.join(home(), "config.yaml")


def installed():
    return os.path.join(home(), "plugins", "rulestop")


def read_config():
    """config.yaml as it is, None when there is none."""
    try:
        with open(config_path(), "rb") as f:
            return f.read().decode("utf-8")
    except FileNotFoundError:
        return None


# config.yaml is read with the few forms Hermes and a person write for these two lists. Python has no YAML reader of
# its own, so any other form is not guessed at: the file is left as it is
KEY = r"""([A-Za-z_][\w-]*|"[^"]*"|'[^']*')\s*:(?:\s+(.*))?$"""
ITEM = re.compile(r"""^( *)-\s+("[^"#]*"|'[^'#]*'|[^\s"'\[\]{}&*!|>#:]+)\s*(?:#.*)?$""")


def _bare(value):
    """A value without its comment."""
    return re.sub(r"(^|\s)#.*$", "", value or "").strip()


def _meant(line):
    return bool(line.strip()) and not line.lstrip().startswith("#")


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _word(text):
    return text.strip().strip("\"'")


class Yaml:
    """The lines of config.yaml, and where its plugins block and the two lists lie."""

    def __init__(self, text):
        self.newline = "\r\n" if "\r\n" in text else "\n"
        self.lines = text.split(self.newline)
        tops = []
        for i, line in enumerate(self.lines):
            if line.startswith("\t") or line.lstrip(" ").startswith("\t"):
                raise ValueError("a tab at the start of line %d" % (i + 1))
            if not _meant(line) or _indent(line):
                continue
            found = re.match(KEY, line)
            if found:
                tops.append((i, _word(found.group(1))))
            elif line == "---" and not tops:
                continue
            elif not (line.startswith("- ") and tops):
                raise ValueError("line %d is not a form it knows" % (i + 1))
        named = [i for i, key in tops if key == "plugins"]
        if len(named) > 1:
            raise ValueError("plugins is there twice")
        self.at = named[0] if named else None
        self.keys, self.indent, self.end = {}, 2, None
        if self.at is not None:
            self._block()

    def _block(self):
        value = _bare(re.match(KEY, self.lines[self.at]).group(2))
        if value not in ("", "{}"):
            raise ValueError("plugins is not a block")
        end = self.at + 1
        while end < len(self.lines) and not (_meant(self.lines[end]) and not _indent(self.lines[end])):
            end += 1
        if end < len(self.lines) and self.lines[end].startswith("- "):
            raise ValueError("plugins is a list")
        inside = [i for i in range(self.at + 1, end) if _meant(self.lines[i])]
        self.end = inside[-1] + 1 if inside else self.at + 1
        if not inside:
            return
        if value == "{}":
            raise ValueError("plugins is both empty and not")
        self.indent = _indent(self.lines[inside[0]])
        key = None
        for i in inside:
            line = self.lines[i]
            deeper = _indent(line) > self.indent or (_indent(line) == self.indent and line.lstrip().startswith("-"))
            if deeper and key:
                self.keys[key][1].append(i)
                continue
            found = re.match(KEY, line.strip())
            if _indent(line) != self.indent or not found:
                raise ValueError("line %d is not a form it knows" % (i + 1))
            key = _word(found.group(1))
            if key in self.keys:
                raise ValueError("%s is there twice" % key)
            self.keys[key] = (i, [])
        for name in ("enabled", "disabled"):
            self.items(name)

    def flow(self, name):
        """The words of an inline [a, b], None when the list is written as lines."""
        value = _bare(re.match(KEY, self.lines[self.keys[name][0]].strip()).group(2))
        if value in ("null", "~") and self.keys[name][1]:       # lines under a scalar: not YAML
            raise ValueError("plugins.%s is not a list it can read: delete \"%s\" after it" % (name, value))
        if value in ("", "null", "~"):
            return None
        if not re.fullmatch(r"\[[^\[\]{}&*]*\]", value) or self.keys[name][1]:
            raise ValueError("plugins.%s is not a list it can read" % name)
        return [_word(w) for w in value[1:-1].split(",") if w.strip()]

    def items(self, name):
        """{word: line number or None} of one list."""
        if name not in self.keys:
            return {}
        flow = self.flow(name)
        if flow is not None:
            return dict.fromkeys(flow)
        out, depth = {}, None
        for i in self.keys[name][1]:
            found = ITEM.match(self.lines[i])
            if not found or (depth is not None and len(found.group(1)) != depth):
                raise ValueError("plugins.%s is not a list it can read" % name)
            depth = len(found.group(1))
            out[_word(found.group(2))] = i
        return out

    def text(self):
        return self.newline.join(self.lines)

    def set_flow(self, name, words):
        i = self.keys[name][0]
        self.lines[i] = re.sub(r"\[[^\[\]]*\]", lambda m: "[%s]" % ", ".join(words), self.lines[i], count=1)


def lists(text):
    """(plugins.enabled, plugins.disabled) as sets."""
    y = Yaml(text or "")
    return set(y.items("enabled")), set(y.items("disabled"))


def drop(text, name, word):
    """The text with one word out of plugins.<name>."""
    y = Yaml(text)
    found = y.items(name)
    if word not in found:
        return text
    if found[word] is None:
        flow = re.search(r"\[([^\[\]]*)\]", y.lines[y.keys[name][0]]).group(1)
        y.set_flow(name, [w.strip() for w in flow.split(",") if w.strip() and _word(w) != word])
    else:
        del y.lines[found[word]]
    return y.text()


def with_ours(text):
    """(config.yaml with rulestop enabled, what was not there before). Nothing of the person's is changed."""
    made = []
    text = drop(text or "", "disabled", "rulestop")
    y = Yaml(text)
    if "rulestop" in y.items("enabled"):
        return text, made
    if y.at is None:
        last = y.lines[-1] == ""
        if not last:
            made.append("newline")
        at = len(y.lines) - 1 if last else len(y.lines)
        y.lines[at:at] = ["plugins:", "  enabled:", "  - rulestop"]
        if not last:
            y.lines.append("")
        return y.text(), made + ["plugins", "enabled"]
    pad = " " * y.indent
    if _bare(re.match(KEY, y.lines[y.at]).group(2)) == "{}":
        y.lines[y.at] = y.lines[y.at].replace("{}", "", 1).rstrip()
        made.append("braces")
    if "enabled" not in y.keys:
        y.lines[y.at + 1:y.at + 1] = [pad + "enabled:", pad + "- rulestop"]
        made.append("enabled")
    elif y.flow("enabled") is not None:
        inside = re.search(r"\[([^\[\]]*)\]", y.lines[y.keys["enabled"][0]]).group(1)
        y.set_flow("enabled", [w.strip() for w in inside.split(",") if w.strip()] + ["rulestop"])
    else:
        found = y.items("enabled")
        i = y.keys["enabled"][0]
        y.lines[i] = re.sub(r":[ \t]+(?:null|~)(?=[ \t]*(?:#|$))", ":", y.lines[i], count=1)    # no item goes under a scalar
        last = max(found.values()) if found else y.keys["enabled"][0]
        depth = _indent(y.lines[last]) if found else y.indent
        y.lines.insert(last + 1, " " * depth + "- rulestop")
    return y.text(), made


def without_ours(text, made):
    """config.yaml with our word out, and whatever was made for it, when nothing else is in there now."""
    y = Yaml(drop(text, "enabled", "rulestop"))
    if "enabled" in made and "enabled" in y.keys and not y.items("enabled"):
        del y.lines[y.keys["enabled"][0]]
        y = Yaml(y.text())
    if y.at is not None and not y.keys:
        if "plugins" in made:
            del y.lines[y.at]
            if "newline" in made and y.lines[-1] == "":
                y.lines.pop()
        elif "braces" in made:
            y.lines[y.at] = re.sub(r":", ": {}", y.lines[y.at], count=1)
    return y.text()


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


def off():
    """What can be read that switches the checks off. Raises on a config that cannot be read."""
    enabled, disabled = lists(read_config())
    why = []
    if "rulestop" not in enabled:
        why.append("plugins.enabled does not name rulestop")
    if "rulestop" in disabled:
        why.append("plugins.disabled names rulestop")
    if os.environ.get("HERMES_SAFE_MODE"):
        why.append("HERMES_SAFE_MODE is set, which loads no plugin")
    if any(lib.read(os.path.join(installed(), n)) != lib.read(os.path.join(SOURCE, n)) for n in FILES):
        why.append("the plugin's files are gone, changed or older: run connect.py hermes again")
    said = settings()
    if not all(os.path.isfile(str(said.get(k))) for k in ("python", "script")):
        why.append("its Python or Rulestop has moved: run connect.py hermes again")
    return why


def mark():
    """A mark of the plugin as it lies there now: changed files or settings have not been run yet."""
    held = [lib.read(os.path.join(installed(), n)) for n in FILES]
    said = settings()
    try:
        on = "rulestop" in lists(read_config())[0]
    except (OSError, ValueError):
        on = None
    return hashlib.sha256(json.dumps(held + [said.get("python"), said.get("script"), on]).encode()).hexdigest()


# ---------- switching us off: Hermes' plugin and config lie outside the project, where no other check looks ----------
OFF = ("Change stopped: that would change or switch off Rulestop in Hermes (its plugin or its config.yaml). "
       "What to do: the person makes this change themselves.")
SWITCHES = (re.compile(r"\bhermes\b[^;&|\n]*\bplugins\s+(?:disable|remove|rm|uninstall)\b[^;&|\n]*\brulestop\b"),
            re.compile(r"\bhermes\b[^;&|\n]*\bconfig\s+(?:set|edit|unset|remove|delete)\b[^;&|\n]*\bplugins\b"),
            re.compile(r"\bconnect\.py\b(?=[^;&|\n]*\bhermes\b)(?=[^;&|\n]*--remove\b)"),
            # safe mode loads no plugin, so an agent started that way has no checks
            re.compile(r"\bHERMES_SAFE_MODE=\S+\s+(?:\w+=\S*\s+)*(?:\S*/)?hermes\b|\bexport\s+(?:[^;&|\n]*\s)?HERMES_SAFE_MODE=\S"))


def held_path(path):
    """Is this our plugin in Hermes' plugins folder, or a config.yaml of Hermes (a profile has its own)?"""
    real, top = (os.path.normcase(os.path.realpath(p)) for p in (path, home()))     # Windows takes either case
    if not real.startswith(top + os.sep):
        return False
    parts = os.path.relpath(real, top).split(os.sep)
    if parts[0] == "profiles":
        parts = parts[2:]
    return parts == ["config.yaml"] or parts[:2] == ["plugins", "rulestop"]


def above(path):
    """Is this a folder our plugin lies in (Hermes' plugins folder, a profile's, or its whole home)?"""
    real, top = (os.path.normcase(os.path.realpath(p)) for p in (re.sub(r"[\\/]\*+$", "", path) or "/", home()))
    if (top + os.sep).startswith(real.rstrip(os.sep) + os.sep):
        return True
    parts = os.path.relpath(real, top).split(os.sep)
    return parts == ["plugins"] or parts[0] == "profiles" and (len(parts) < 3 or parts[2:] == ["plugins"])


def refuse(calls, cwd):
    """Why these calls are refused before any other check, or None."""
    return refusal(calls, cwd, OFF, SWITCHES, held_path, above, {"HERMES_HOME": home()})
# rulestop: whole
