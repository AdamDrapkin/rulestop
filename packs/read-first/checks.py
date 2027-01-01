"""The Read first pack. The person names files and what they count for; a change they cover, or a change to a named
file itself, waits until that file has been opened in this session. Opened counts only when it is sure: a Read call,
or a line made of nothing but show commands (cat, head, tail, less, more, bat, nl) and cd. It is kept per session and
per helper in .rulestop/state/, with what the file held, so a changed file is read again."""
import fnmatch, glob, hashlib, os, re, shlex

import beside, lib, packs, shell

WRITERS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
SHOW = ("cat", "head", "tail", "less", "more", "bat", "nl")
ALL = ("rm", "mv", "touch", "truncate", "unlink", "tee", "rmdir")     # every plain word is changed
LAST = ("cp", "ln", "install", "rsync")                               # the last one is written


def entries():
    """The person's list, each with the full path of the file; a broken entry is left out."""
    out = []
    for e in packs.settings("read-first").get("files") or []:
        if isinstance(e, dict) and isinstance(e.get("read"), str) and e["read"].strip():
            out.append((e, os.path.realpath(os.path.join(lib.project(), e["read"].strip()))))
    return out


def option(args, letter, long):
    """The value given to an option such as -o FILE, -oFILE or --output=FILE; "" without it."""
    for i, a in enumerate(args):
        name, eq, value = a.partition("=")
        if name == long:
            return value if eq else "".join(args[i + 1:i + 2])
        if re.match("-[A-Za-z]*" + letter, a):
            return a[a.index(letter) + 1:] or "".join(args[i + 1:i + 2])
    return ""


OUTPUT = {"sort": ("o", "--output"), "curl": ("o", "--output"), "wget": ("O", "--output-document")}


def shell_changes(cmd, cwd):
    """(files the line changes, files and folders it moves or removes)."""
    changed, removed = [], []
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return changed, removed
    for verb, args, targets, where, *_ in found:
        here = where or cwd
        if verb == "git":
            sub, rest = shell.git_parts(args)
            if sub in ("rm", "mv"):
                verb, args, here = sub, rest, shell.git_where(args, here)
        words = [a for a in args if not a.startswith("-")]
        new = [t for t, _ in targets if t != "/dev/null" and not t.isdigit()]
        gone = []
        into = option(args, "t", "--target-directory") if verb in ("cp", "mv", "ln", "install") else ""
        if verb in ALL:
            new += words + ([into] if into else [])
            if verb == "mv":
                gone = [w for w in words if w != into] if into else words[:-1]
            elif verb in ("rm", "rmdir", "unlink"):
                gone = words
        elif verb in LAST and (into or len(words) > 1):
            new.append(into or words[-1])
        elif verb in ("sed", "perl") and any(re.match(r"-[a-hj-z]*i|--in-place", a) for a in args):
            new += words[1:]
        elif verb == "dd":
            new += [a[3:] for a in args if a.startswith("of=")]
        elif verb in OUTPUT:
            new.append(option(args, *OUTPUT[verb]))
        else:
            changed += shell.edited(verb, args, here, False)
        changed += [shell.abspath(t, here) for t in new if t not in ("", "-", "/dev/null")]
        removed += [shell.abspath(t, here) for t in gone]
    return changed, removed


def meant(paths):
    """Each path as the shell takes it: a wildcard stands for the files and folders it matches now."""
    for p in paths:
        yield from (glob.glob(p) or [p]) if re.search(r"[*?\[]", p) else [p]


def shell_shown(cmd, cwd):
    """The files a line shows, for certain. Only show commands and cd count, joined by ";", "&&" or a new line: in any
    other line the command may not run, may fail, or may send the text somewhere else."""
    cmd = re.sub(r"\s2>\s*/dev/null(?![^\s;&])", " ", cmd)
    if re.search(r"[|<>`()#]", cmd):
        return []
    shown = []
    for part in re.split(r"&&|;|\n", cmd):
        try:
            words = shlex.split(part)
        except ValueError:
            return []
        if not words:
            continue
        verb, args = words[0], words[1:]
        if verb == "cd" and len(args) == 1 and os.path.isdir(shell.abspath(args[0], cwd)):
            cwd = shell.abspath(args[0], cwd)
            continue
        if verb not in SHOW or "&" in part or {"--help", "--version"} & set(args):
            return []
        files, rest = [], iter(args)
        for a in rest:
            if not a.startswith("-") or a == "--":
                files += [] if a == "--" else [a]
            elif verb in ("head", "tail"):              # a count that shows something, and no other option
                m = re.match(r"(?:-[nc]|--lines|--bytes|-(?=\d))=?(.*)$", a)
                if not m or not re.match(r"(0*[1-9]\d*|\+1)$", m.group(1) or next(rest, "")):
                    return []
        for f in files:
            path = shell.abspath(f, cwd)
            found = [path] if os.path.isfile(path) else sorted(glob.glob(path)) if re.search(r"[*?\[]", f) else []
            if not found or not all(os.path.isfile(p) for p in found):
                return []
            shown += found
    return shown


def from_project(path):
    """A "paths" entry, however it is written ("./src/", the full path, "a/../src"), as a path from the project folder."""
    full = os.path.realpath(os.path.join(lib.project(), os.path.expanduser(path.strip())))
    return os.path.relpath(full, lib.project()).replace("\\", "/")


def outside(rel):
    return rel == ".." or rel.startswith("../")


def paths_of(entry):
    paths = entry.get("paths")
    paths = [paths] if isinstance(paths, str) else paths if isinstance(paths, list) else []
    return [p for p in paths if isinstance(p, str)]


def covered(entry, path):
    """True when the entry's "paths" hold this file: a folder, a file or a pattern, from the project folder."""
    rel = os.path.relpath(path, lib.project()).replace("\\", "/")
    if outside(rel):
        return False
    if not entry.get("paths"):
        return not entry.get("tools")               # nothing named at all: every change in the project
    return any(q == "." or rel == q or rel.startswith(q + "/") or fnmatch.fnmatch(rel, q)
               for q in (from_project(p) for p in paths_of(entry) if p.strip()))


def covers_nothing(path):
    """True when no file or folder of the project is held by this "paths" entry now."""
    if not path.strip() or outside(from_project(path)):
        return True
    q = from_project(path)
    wild = re.search(r"[*?\[]", q)
    if not wild:
        return not os.path.exists(os.path.join(lib.project(), q))
    start = os.path.join(lib.project(), os.path.dirname(q[:wild.start()]))
    looked = 0
    for folder, _, names in os.walk(start):
        for name in names:
            looked += 1
            rel = os.path.relpath(os.path.join(folder, name), lib.project()).replace("\\", "/")
            if fnmatch.fnmatch(rel, q) or looked > 20000:       # a very large tree is not called empty
                return False
    return True


def held(path):
    """What the file holds now, as a short mark: a changed file is not the one that was read."""
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()
    except OSError:
        return None


def past_the_end(path, offset):
    try:
        with open(path, "rb") as f:
            return int(offset) > max(1, sum(1 for _ in f))
    except (OSError, TypeError, ValueError):
        return False


def named_tool(entry, tool):
    try:
        return bool(entry.get("tools")) and bool(re.search(str(entry["tools"]), tool))
    except re.error:
        return False


def pre(d, tool, ti):
    listed = entries()
    if not listed:
        return []
    shown, changed, removed, only_reads = [], [], [], False
    if tool == "Read":
        path = shell.abspath(str(ti.get("file_path") or ""), d["cwd"])
        shown = [] if ti.get("offset") and past_the_end(path, ti["offset"]) else [path]
    elif tool == "Bash":
        cmd = str(ti.get("command") or "")
        shown = shell_shown(cmd, d["cwd"])
        changed, removed = shell_changes(cmd, d["cwd"])
        only_reads = shell.only_reads(cmd, d["cwd"]) and not changed
    elif tool in WRITERS:
        path = ti.get("file_path") or ti.get("notebook_path")
        changed = [shell.abspath(str(path), d["cwd"])] if path else []
    elif tool.startswith("mcp__") and beside.sort(tool) != "reads":     # a connected tool's write names its file
        changed = [shell.abspath(ti[k], d["cwd"]) for k in ("path", "file_path", "filePath", "destination")
                   if isinstance(ti.get(k), str) and ti[k]]
    name = "read-first-%s-%s" % (d.get("session_id") or "none", d.get("agent_id") or "main")
    out = []
    with lib.State(name) as st:
        read, told = st.get("read", {}), st.get("told", [])
        for entry, full in listed:
            said = entry["read"].strip()
            here, me = os.path.isfile(full), lib.same(full)
            if not only_reads and tool != "Read":
                for p in paths_of(entry):
                    key = "path %s %s" % (said, p)
                    if key not in told and covers_nothing(p):
                        told = st["told"] = told + [key]
                        lib.SAID.append('rulestop: the path "%s" for %s on your read-first list covers nothing now. '
                                        "Paths are from the project folder; put it right in .rulestop/packs.json." % (p, said))
            if here and full in told:
                told = st["told"] = [t for t in told if t != full]       # gone again later is said again
            itself = (any(lib.same(p) == me for p in meant(changed))
                      or any(me.startswith(os.path.join(lib.same(p), "")) for p in meant(removed)))
            wanted = not only_reads and tool != "Read" and (
                itself or named_tool(entry, tool) or any(covered(entry, p) for p in changed))
            if wanted and not here:
                if full not in told:
                    told = st["told"] = told + [full]
                    what = "is a folder: name a file" if os.path.isdir(full) else "is not there"
                    lib.SAID.append("rulestop: %s is on your read-first list and %s. It is not read, and nothing waits for it. "
                                    "Put the line right in .rulestop/packs.json, or bring the file back." % (said, what))
            elif wanted and read.get(full) != held(full):
                how = "has changed since it was read" if full in read else "has not been opened in this session"
                out.append(("not-read", "Action", "%s %s." % (said, how),
                            "Read %s, then make the change again, as a call of its own." % said))
        if not out:                 # a read counts from the next call on: not inside a line that is refused
            new = {full: held(full) for _, full in listed if os.path.isfile(full)
                   and any(lib.same(full) == lib.same(os.path.realpath(p)) for p in shown)}
            if new:
                st["read"] = dict(read, **new)
    return out
# rulestop: whole
