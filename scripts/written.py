"""What a shell command wrote. The folders the command names are listed before it runs and after it, and the
small text files that are new or changed are handed back. Folders inside them, files written by a script the
command only names, and names built from variables are not seen."""
import os, re

import lib, shell
from backstop import later

TYPES = ("", ".md", ".txt", ".eml", ".html")
SKIP = (".git", ".rulestop", ".claude", "node_modules")
LIMIT, FOLDERS, ENTRIES = 100000, 20, 2000
QUOTED = later(r"""(['"])((?:(?!\1)[^\\\n]){1,200})\1""")


def names(verb, args, targets, here):
    """The words of one command that may name what it writes."""
    out = [t for t, _ in targets]
    plain = [a for a in args if a and not a.startswith("-")]
    if verb in ("tee", "cp", "mv", "install", "rsync") or (
            verb in ("sed", "perl") and any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in args)):
        out += plain
    elif verb == "dd":
        out += [a[3:] for a in args if a.startswith("of=")]
    if verb in shell.INTERPRETERS:
        inline = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-c", "-e")), "")
        code = inline + "\n" + here
        if shell.CODE_WRITES.search(code):
            out += [m.group(2) for m in QUOTED.finditer(code) if "/" in m.group(2) or "." in m.group(2)]
            out += [a for a in plain if a != inline and len(a) < 200 and "\n" not in a]
    return out


def named(cmd, cwd):
    """The full paths a command names as something it may write."""
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return []
    paths = [shell.abspath(name, where) for verb, args, targets, where, here, *_ in found
             for name in names(verb, args, targets, here)]
    return paths + list(shell.ps_writes(cmd, cwd)[0])             # PowerShell's own ways of writing


def folders(cmd, cwd):
    """The project folders in which the command names something it may write."""
    out, project = [], lib.project()
    for path in named(cmd, cwd):
        if "$" in path or "\0" in path or len(path) > 1000:
            continue
        folder = path if os.path.isdir(path) else os.path.dirname(path)
        if folder not in out and shell.under(folder, project) \
                and not set(os.path.relpath(folder, project).split(os.sep)) & set(SKIP):
            out.append(folder)
    return out[:FOLDERS]


def listing(dirs, types=TYPES, limit=LIMIT):
    """{path: [time changed, size]} of the small files of a kind: by default one a message is kept in."""
    out = {}
    for folder in dirs:
        try:
            with os.scandir(folder) as found:
                for n, e in enumerate(found):
                    if n >= ENTRIES:
                        break
                    if e.name.startswith(".") or os.path.splitext(e.name)[1].lower() not in types:
                        continue
                    if e.is_file(follow_symlinks=False):
                        s = e.stat(follow_symlinks=False)
                        if s.st_size <= limit:
                            out[e.path] = [s.st_mtime_ns, s.st_size]
        except OSError:
            continue
    return out


def changed(dirs, before, types=TYPES, limit=LIMIT):
    """The files that are new or changed. One that was only moved or renamed is not."""
    after = listing(dirs, types, limit)
    moved = {tuple(v) for k, v in before.items() if k not in after}
    return [k for k, v in sorted(after.items()) if before.get(k) != v and not (k not in before and tuple(v) in moved)]
# rulestop: whole
