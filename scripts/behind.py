"""What can still be seen after an action has run.

Before the action a copy of each protected file is kept outside the project. After it they are compared.
A change made between two actions is the person's: the next "before" simply copies it. A change made while
an action ran is put back only when the action's own words reach the file and could write it. In any other
case it is said and nothing is touched: it may be the person's edit. What is replaced is always kept."""
import contextlib, fnmatch, hashlib, json, os, re, shlex, stat, subprocess, sys, time, shutil
import secrets

import lib, packs, shell, targets, written
from backstop import later

NAMES = ("RULES.md", ".rulestop/enforcement.json", ".rulestop/packs.json", ".rulestop/checks.json",
         ".rulestop/do-not-contact.txt", ".rulestop/known-contacts.txt",
         ".rulestop/gate.md", ".claude/settings.json", ".claude/settings.local.json")
EXEMPTS = ".rulestop/known-contacts.txt"      # outreach reads this list, so a new file is said too
PRINT_ONLY = (".rulestop/do-not-contact.txt", EXEMPTS)
KEEP_DAYS = 30
WRITERS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
LIMIT, SLOW = 1000000, 60          # a file larger than this is not copied; a slower action is only reported
WRITES = later(r">|\b(tee|sed|cp|mv|rm|dd|truncate|ln|install|rsync|perl|python[\d.]*|node|ruby|sh|bash|zsh|make|npm)\b|\./")
GIT_MOVES = later(r"\bgit\b[^;&|\n]*\b(switch|checkout|restore|stash|reset|merge|pull|rebase|cherry-pick|revert|am|apply)\b")
LOOKS = frozenset(shell.READERS) - {"sed", "find"} | {"egrep", "fgrep", "cmp", "md5", "md5sum", "shasum", "sha256sum",
                                                  "tr", "false", "type", "[", "[["}
OWN = ("setup.py", "connect.py", "rules.py", "organize.py", "adapt.py")


def store(*parts):
    key = hashlib.sha256(os.path.normcase(lib.project()).encode()).hexdigest()[:24]
    return os.path.join(lib.memory_folder(), "copies", key, *parts)


def names():
    out = list(NAMES)
    out += [r.replace("\\", "/") for r in (os.path.relpath(f, lib.project()) for f in lib.held()) if not r.startswith("..")]
    with contextlib.suppress(OSError):
        out += [".git/hooks/" + n for n in sorted(os.listdir(os.path.join(lib.project(), ".git", "hooks")))
                if not n.endswith(".sample")]
    return out


def content(rel):
    """The file's text exactly, None when there is none, False when it is not one to copy."""
    path = os.path.join(lib.project(), rel)
    try:
        s = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError:
        return False
    if not stat.S_ISREG(s.st_mode) or s.st_size > LIMIT:
        return False
    try:
        with open(path, "rb") as f:
            raw = f.read()
        if rel in PRINT_ONLY:            # people's addresses: keep only what shows a change
            return "sha256:" + hashlib.sha256(raw).hexdigest()
        return raw.decode("utf-8", "surrogateescape")
    except OSError:
        return False


write_whole = lib.write_whole
STALE = 900          # longer than a command may run: after this no check after is coming for a copy


def keep(path, text):
    """A copy only its owner can read."""
    lib.private_folder(os.path.dirname(path))
    write_whole(path, text, 0o600)


def note_path(use):
    return store(hashlib.sha256(str(use).encode()).hexdigest()[:24] + ".json")


def before(d, ti, tool):
    use = d.get("tool_use_id")
    if not use:
        return
    note = {"time": time.time(), "files": {n: content(n) for n in names()},
            "modes": {g: lib.mode(g) for g in ("protect", "rules-rows")}}
    for part in PARTS:
        part.look(note, d, ti, tool)
    keep(note_path(use), json.dumps(note))
    prune(note_path(use))
    with contextlib.suppress(OSError):               # what was replaced is not kept for good
        for e in os.scandir(store("replaced")):
            if e.is_file() and time.time() - e.stat().st_mtime > KEEP_DAYS * 86400:
                os.remove(e.path)


def prune(mine=""):
    """Copies of refused or abandoned calls."""
    with contextlib.suppress(OSError):
        for e in os.scandir(store()):
            if e.is_file() and e.path != mine and time.time() - e.stat().st_mtime > STALE:
                os.remove(e.path)


def behind(d, ti, tool):
    """[lines] about what this action left behind."""
    path = note_path(d.get("tool_use_id"))
    prune(path)
    try:
        with open(path, encoding="utf-8") as f:
            note = json.load(f)
        os.remove(path)
    except (OSError, ValueError):
        return []
    said = protected(note, d, ti, tool)
    for part in PARTS:
        try:
            said += part.say(note, d, ti, tool)
        except Exception as e:
            lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
    return said


ID = re.compile(r"[0-9a-f]{16}")


def said_in(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().split()
    except (OSError, ValueError):
        return []


def known_id():
    """This project's random id, or "". It is kept in the project (.rulestop/state/, which git leaves alone); with
    .rulestop/ already deleted, the one noted for this path on this computer."""
    found = said_in(lib.home("state", "id"))
    if not found and not os.path.isdir(lib.home()):
        found = said_in(store("id"))
    return found[-1] if found and ID.fullmatch(found[-1]) else ""


def new_run(owner):
    """Move the replaced text of this path into a folder of its own that no line printed before can name."""
    import datetime                     # not loaded for an ordinary command
    old = store("replaced")
    if not os.path.isdir(old) or not os.listdir(old):
        return ""
    to = os.path.join(lib.memory_folder(), "kept", owner, "%s-%s" % (
        datetime.datetime.now().strftime("%Y%m%d-%H%M%S"), secrets.token_hex(4)))
    lib.private_folder(to)
    for name in sorted(os.listdir(old)):
        os.replace(os.path.join(old, name), os.path.join(to, name))
    return to


def project_id(outside=True):
    """The id, made where there is none. Another project stood at this path: its text is moved out of the way first.
    outside=False: written in the project only, for one that this computer remembers nothing about yet."""
    me = known_id() or secrets.token_hex(8)
    if outside:
        noted = [i for i in said_in(store("id")) if ID.fullmatch(i)]
        if noted and noted[-1] != me:
            new_run(noted[-1])
        lib.private_folder(store())
        ids = [i for i in noted if i != me] + [me]
        if ids != said_in(store("id")):
            with open(store("id"), "w", encoding="utf-8") as f:
                os.chmod(f.name, 0o600)
                f.write("\n".join(ids))
    if os.path.isdir(lib.home()) and said_in(lib.home("state", "id")) != [me]:     # a line made again writes nothing
        os.makedirs(lib.home("state"), exist_ok=True)
        with open(lib.home("state", "id"), "w", encoding="utf-8") as f:
            f.write(me)
    return me


def forget():
    """Remove every copy kept for this project. Text that was replaced, or that stood before a change, is the
    person's: it is moved aside and not deleted. Returns (what this call moved, what was kept before for this path),
    so that the line that is printed names only what this call moved."""
    me = project_id()
    noted = said_in(store("id"))
    new = new_run(me)
    owners = noted + [os.path.basename(store())]            # the last one: how it was laid out before ids
    shutil.rmtree(store(), ignore_errors=True)
    kept = os.path.join(lib.memory_folder(), "kept")
    earlier = sorted(os.path.join(at, n) for owner in set(owners) for at, _, found in os.walk(os.path.join(kept, owner))
                     for n in found if at != new)
    return [os.path.join(new, n) for n in sorted(os.listdir(new))] if new else [], earlier


# ---------- a printed line that changes or removes something ----------
def mark():
    """What says which project stands at this path now: its id, and the folder itself, which a project that was
    moved away takes with it. Writes nothing."""
    try:
        folder = os.stat(lib.project()).st_ino
    except OSError:
        folder = 0
    return "%s.%x" % (known_id() or "none", folder)


@contextlib.contextmanager
def _in(folder):
    before = os.environ.get("CLAUDE_PROJECT_DIR")
    if folder is not None:
        os.environ["CLAUDE_PROJECT_DIR"] = folder
    try:
        yield
    finally:
        if folder is not None and before is None:
            del os.environ["CLAUDE_PROJECT_DIR"]
        elif folder is not None:
            os.environ["CLAUDE_PROJECT_DIR"] = before


def line(script, *args, folder=None, nr=None):
    """The one maker of a printed line that changes or removes something: it names the folder, the project that
    stands there and, for a script with backups, the one backup (nr). only_here holds a line to all of it."""
    word = lambda a: a if re.fullmatch(r"[\w.:=-]+", a) else lib.quoted(a)
    with _in(folder):
        if os.path.isfile(lib.home("enforcement.json")):      # not set up: nothing is noted
            try:
                project_id(outside=os.path.isfile(lib.memory_file(lib.project())))
            except OSError:
                pass                       # a sandbox: the line goes by what is there
        words = [word(a) for a in args] + ["--in", lib.quoted(lib.project()), "--of", mark()]
    words += ["--nr", word(nr)] if nr is not None else []
    return "python3 %s %s" % (lib.quoted(os.path.join(lib.PLUGIN, "scripts", script).replace("\\", "/")), " ".join(words))


def delete_line(run, empty):
    """The line that deletes one folder of kept text, whose name no other run has: then the folders above it that
    are given, each only while it is empty."""
    if os.name == "nt":
        named = lambda path: "'%s'" % path.replace("'", "''")
        out = "Remove-Item -Recurse -Force -LiteralPath %s" % named(run)
        for path in empty:
            out += ("; if (-not (Get-ChildItem -Force -LiteralPath {0})) {{ Remove-Item -LiteralPath {0} }}"
                    .format(named(path)))
        return out
    return " && ".join(["rm -r %s" % shlex.quote(run)] + ["rmdir %s" % shlex.quote(p) for p in empty])


def only_here(argv, folder, nr=None):
    """(argv without --in, --of and --nr, why the line is refused here or None). nr: from the rest of the words,
    the backup that such a line would name now."""
    argv, named = list(argv), {}
    for flag in ("--in", "--of", "--nr"):
        if flag in argv:
            k = argv.index(flag)
            named[flag] = (argv[k + 1:] or [""])[0]
            del argv[k:k + 2]
    if not named:
        return argv, None
    same = os.path.normcase(os.path.realpath(named.get("--in", ""))) == os.path.normcase(os.path.realpath(folder))
    if "--in" in named and same and named.get("--of") == mark() and named.get("--nr") == (nr(argv) if nr else None):
        return argv, None
    return argv, ("Nothing was changed: this line is for %s%s, and you are in %s. For a line that fits, run the command "
                  "that printed it again." % (named.get("--in", "another folder"),
                                              " as it was when the line was printed" if same else "", folder))


# ---------- the protected files ----------
def words(cmd):
    try:
        return shlex.split(cmd, comments=True)
    except ValueError:
        return cmd.split()


def set_on(cmd, cwd):
    """The names this line sets itself, worked out as far as its words tell. One set some other way is "$?"."""
    names = {}
    for name, value in re.findall(r"""(?:^|(?<=[\s;&|(]))([A-Za-z_]\w*)=("[^"]*"|'[^']*'|[^\s;&|()<>]*)""", cmd):
        names[name] = worked_out(value.strip("\"'"), cwd, names)
    names.update((name, "$?") for name in re.findall(r"\b(?:for|read(?:\s+-r)?)\s+([A-Za-z_]\w*)", cmd))
    return names


def worked_out(word, where, names):
    """A word with $PWD and the names set on the line put in; any other name stays."""
    known = dict(names, PWD=where)
    return re.sub(r"\$(\{)?([A-Za-z_]\w*)(?(1)\})", lambda m: known.get(m[2], m[0]), word)


def ours_word(word, where, names):
    """True when a word names one of the plugin's own scripts that change settings."""
    if os.path.basename(word) not in OWN:
        return False
    word = worked_out(word, where, names)
    if re.match(r"\$(R|CLAUDE_PLUGIN_ROOT|\{(R|CLAUDE_PLUGIN_ROOT)\})[/\\]", word):
        return True                        # the names our pages say to use, set nowhere on this line
    # in the folder, not merely with its path in theirs: "<ours>-copy/setup.py" is somebody else's file
    return "$" not in word and shell.under(os.path.realpath(os.path.join(where, os.path.expanduser(word))), lib.PLUGIN)


def our_script(verb, args, where, cmd):
    """The name of the plugin's own script that this call runs, else "": by a Python, by its own path, through a
    name, or after cd into the plugin."""
    run = run_as(verb, args)[:1]
    name = os.path.basename(run[0]) if run else ""
    if name not in OWN:
        return ""
    if run[0] == verb:                    # the folder before a program's name is dropped: look as typed
        typed = words(cmd)
        typed += [x for w in typed if " " in w for x in words(w)]
        typed = [w.rstrip(";&|)") for w in typed]
        run = [w for w in typed if os.path.basename(w) == name and w != name] or run
    names = set_on(cmd, where)
    return name if all(ours_word(w, where, names) for w in run) else ""


def reach(d, tool, ti):
    """(the text the action is made of, whether it could write). Script files a command names are read. Our own
    calls change settings on purpose: their words and scripts are set aside, and the rest is read as any other."""
    if tool != "Bash":
        return "", False
    cmd = str(ti.get("command") or "")
    found = words(cmd)
    try:
        calls = list(shell.commands(cmd, d["cwd"]))
    except ValueError:
        calls = []
    rest, ours = [], False
    for verb, args, redirects, where, here, *_ in calls:
        own = bool(our_script(verb, args, where, cmd))
        ours = ours or own
        rest.append(" ".join(([] if own else [verb] + args) + ["> " + t for t, _ in redirects]) +
                    ("" if own else "\n" + here))
    text = ["\n".join(rest) if ours else cmd]
    for w in found[:40]:
        names = set_on(cmd, d["cwd"])
        script = "" if ours_word(w, d["cwd"], names) else script_text(worked_out(w, d["cwd"], names), d["cwd"])
        if script:
            text.append(script)
    return "\n".join(text), bool(WRITES.search("\n".join([cmd] + text[1:])))


def script_text(word, where):
    full = os.path.join(where, os.path.expanduser(word))
    if re.search(r"\.(py|sh|bash|js|rb|pl)$", word) and os.path.isfile(full) and os.path.getsize(full) < 100000:
        return lib.read(full)
    return ""


def written_words(cmd, cwd, depth=0):
    """[(word or code, folder)] that this command can be shown to write: where it redirects to, what it copies or
    moves onto, what it removes, what a program it runs is handed. What is only read is left out."""
    out = []
    for verb, args, redirects, where, here, *_ in shell.commands(cmd, cwd):
        if any(isinstance(a, shell.Script) for a in args):
            continue                      # a program file, which is read here in this check's own way
        out += [(t, where) for t, _ in redirects]
        if our_script(verb, args, where, cmd):
            continue
        args = [worked_out(a, where, set_on(cmd, where)) if "$" in a else a for a in args]
        plain = [a for a in args if a and not a.startswith("-")]
        inplace = any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in args)
        if verb in LOOKS or (verb == "sed" and not inplace) or (verb == "find" and not {"-delete", "-exec", "-execdir"} & set(args)):
            out += [(args[k + 1], where) for k, a in enumerate(args[:-1]) if verb == "sort" and a == "-o"]
            continue
        if verb in ("cp", "rsync", "ln", "install", "mv"):
            if len(plain) > 1:
                dest = shell.abspath(plain[-1], where)
                out += [(shell.destination(s, dest), where) for s in plain[:-1]]
            out += [(w, where) for w in (plain if verb == "mv" else plain[-1:] if not os.path.isdir(
                shell.abspath(plain[-1], where)) else [])] if plain else []
            continue
        if verb.startswith(("python", "node", "ruby")) or verb.endswith(".py"):
            found = program(verb, args, here, where)
            if found is not None:                    # its code was read: only what that code writes counts
                out += found
                continue
        out += [(a, where) for a in args]
        inline = here + "\n" + next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-c", "-e")), "")
        if verb in shell.INTERPRETERS and shell.CODE_WRITES.search(inline):
            out.append((inline, where))
        for w in ([verb] if verb.endswith((".sh", ".py")) else []) + args:
            code = script_text(w, where) if depth < 2 else ""
            if code and (verb in shell.SHELLS or w.endswith((".sh", ".bash"))):
                out += written_words(code, where, depth + 1)
            elif code and shell.CODE_WRITES.search(code):
                out.append((code, where))
    return out


def program(verb, args, here, where):
    """[(full path, None)] that a Python or Node program writes, when its code shows every write; else None, so
    that the words of the command and of the script are what is judged."""
    python = not verb.startswith(("node", "ruby"))
    code, argv, script = "", [], None
    if verb.endswith(".py"):
        code, argv, script = script_text(verb, where), [verb] + args, verb
    else:
        for k, a in enumerate(args):
            if a in ("-c", "-e") and k + 1 < len(args):
                code, argv = args[k + 1], ["-c"] + args[k + 2:]
            elif a == "-m":
                return None
            elif not a.startswith("-"):
                script, argv = a, args[k:]
                code = script_text(a, where)
            else:
                continue
            break
        code = code or (here if not script or script == "-" else "")
    if not code or verb.startswith("ruby"):     # Ruby is not read: its words are all there is
        return None
    full = shell.abspath(script, where) if script and script != "-" else None
    names = targets.written(code, argv, full, python, where)
    return None if names is None else [(shell.abspath(name, where), None) for name in names]


def reaches(written, rel):
    """True when one of the words that are written names this file."""
    name = os.path.basename(rel)
    stem = os.path.splitext(name)[0]
    top = rel.split("/")[0]
    real = os.path.normpath(os.path.join(lib.project(), rel)).split(os.sep)   # rel is written with / on Windows too
    for word, where in written:
        if where is None:                             # a full path the code writes: that file, or a folder of it
            if shell.under(os.path.join(lib.project(), rel), word):
                return True
            continue
        if re.search(r"[*?\[]", word) and "\n" not in word:      # a wildcard counts where it points, folder by folder
            full = shell.abspath(word, where).split(os.sep)
            if len(full) == len(real) and all(fnmatch.fnmatchcase(a, b) for a, b in zip(real, full)):
                return True
            continue
        if name in word or (len(stem) >= 5 and re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(stem), word)):
            return True
        if rel.startswith(".git/hooks/") and ".git/hooks" in word:
            return True
        if rel.startswith((".rulestop/", ".claude/")) and re.search(re.escape(top) + r"(?![\w.-])", word):
            return True
    return False


def shown(d, tool, ti, rel):
    """Whether the command can be shown to write this file. An unreadable command shows nothing."""
    text, writes = reach(d, tool, ti)
    if not writes and not re.search(r"(^|[;&|\n])\s*(rm|unlink|truncate)\b", text):
        return False
    try:
        return reaches(written_words(str(ti.get("command") or ""), d["cwd"]), rel)
    except ValueError:
        return False


def row_map(text):
    return {m.group(1): line for line in text.split("\n") for m in [lib.ROW.match(line)] if m}


def rows_lost(old, new):
    now = row_map(new)
    return [i for i, line in row_map(old).items() if now.get(i, "").rstrip("\r") != line.rstrip("\r")]


def rows_back(old, new):
    """The new text with the lost rows as they were, and no second line added for one of them. Every other line stays."""
    was, lost = row_map(old), rows_lost(old, new)
    lines, order = new.split("\n"), list(was)
    before = {l.rstrip("\r") for l in old.split("\n")}
    for rid in lost:
        at = [n for n, l in enumerate(lines) if (lib.ROW.match(l) or [None, None])[1] == rid]
        if at:
            lines[at[0]] = was[rid]
            for n in reversed(at[1:]):          # the last line of a number is the one that counts
                if lines[n].rstrip("\r") not in before:
                    del lines[n]
            continue
        earlier = [n for n, l in enumerate(lines) if (lib.ROW.match(l) or [None, None])[1] in order[:order.index(rid)]]
        where = earlier[-1] + 1 if earlier else len(lines) - (lines[-1] == "")
        lines.insert(where, was[rid])
    return "\n".join(lines)


def put_back(rel, seen, text):
    """Restore one file, only if it still holds what was judged. Returns where the replaced text was kept."""
    import datetime
    path = os.path.join(lib.project(), rel)
    kept = None
    if seen is not None:
        project_id()
        kept = store("replaced", "%s-%s" % (datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"), os.path.basename(rel)))
        keep(kept, seen)          # if this cannot be written, nothing is replaced
    mode = stat.S_IMODE(os.stat(path).st_mode) if seen is not None else (0o755 if rel.startswith(".git/") else None)
    if content(rel) != seen:
        raise OSError("it changed again just now")
    write_whole(path, text, mode)
    return kept or "nothing (the file was gone)"


def broken(rel, text):
    if not rel.endswith(".json"):
        return False
    try:
        json.loads(text)
        return False
    except ValueError:
        return True


def our_orders(d, ti, tool, flags, named, beside=lambda verb, args: False):
    """The words of each call of this plugin's setup.py that carries one of `flags`, when every other part of the
    command only reads: then the change is ours and no other's. Otherwise nothing."""
    if tool != "Bash":
        return []
    try:
        found = list(shell.commands(str(ti.get("command") or ""), d["cwd"]))
    except ValueError:
        return []
    orders = []
    for verb, args, redirects, where, *_ in found:
        ours = bool(flags & set(args)) and verb not in shell.READERS and named(verb, args, where)
        if ours:
            orders.append(args)
        elif any(t != "/dev/null" and not t.isdigit() for t, _ in redirects) or verb and (verb not in shell.READERS or (
                verb == "sed" and any(a.startswith("-i") for a in args)) or (
                verb == "find" and {"-delete", "-exec", "-execdir", "-ok"} & set(args)) or (verb == "sort" and "-o" in args)) and not beside(verb, args):
            return []
    return orders


def this_python(path):
    """True when a path typed to a Python is the one running this check, and not a virtual environment of it."""
    folder = os.path.dirname(path)
    return (os.path.isabs(path) and os.path.realpath(path) == os.path.realpath(sys.executable)
            and not any(os.path.isfile(os.path.join(f, "pyvenv.cfg")) for f in (folder, os.path.dirname(folder))))


def check_order(d, ti, tool):
    """True when the whole command is this plugin's setup.py writing a check of the person's: it changes
    checks.json on purpose, after its own tries, and a change or a removal only after their yes. Our other setup
    orders and doctor.py may stand beside it."""
    ours = [os.path.realpath(os.path.join(lib.PLUGIN, "scripts", n)) for n in ("setup.py", "doctor.py")]
    # a setting of Python's or of where programs are looked for may make "python3" another program. Only the words
    # that set something count: those before a program's name, and what export and its like are given
    typed = str(ti.get("command") or "")
    try:                                  # shell.commands drops the folder before a program's name: look as typed
        words = shlex.split(typed)
        found = list(shell.commands(typed, d["cwd"])) if tool == "Bash" else []
    except ValueError:
        return False
    said = []                             # the values of our own flags: text about a program, which nothing runs
    for verb, args, _, _, _, _, lead in found:
        sets = lead + ([verb] if "=" in verb else []) + (args if verb in ("export", "declare", "typeset", "readonly", "local") else [])
        if any(re.match(r"(PYTHON\w*|PATH)(\+?=|\[)", w) for w in sets):
            return False
        said += [value for flag, value in zip(args, args[1:]) if flag in ("--stop", "--pass", "--said", "--add-rule", "--try-text", "--in", "--of")]
    paths = [w for w in words if re.fullmatch(r".*[/\\](python[\d.]*|py)(\.exe)?", w)]
    for value in said:
        if value in paths:
            paths.remove(value)
    if not all(map(this_python, paths)):
        return False

    def bare(verb):                       # python, python3, this Python's own version name, or the script itself
        return (verb in ("python", "python3", "python%d.%d" % sys.version_info[:2])
                or os.path.basename(verb) in ("setup.py", "doctor.py"))

    return bool(our_orders(d, ti, tool, {"--add-check", "--change-check", "--remove-check"},
        lambda verb, args, where: bare(verb) and our_script(verb, args, where, typed) == "setup.py",
        lambda verb, args: bare(verb) and any(os.path.realpath(os.path.join(d["cwd"], w)) in ours for w in run_as(verb, args)[:1])))


SWITCHES = frozenset(("--pack", "--ask", "--work", "--archive-first", "--git-hooks", "--add-check"))
# plain setup, which switches reasons on. --in and --of: behind.line's words, setup.py holds the line to them
PLAIN = frozenset(("--here", "--no-look", "--no-rules", "--test-command", "--in", "--of"))


def run_as(verb, args):
    """The script that runs and its own words: what follows a Python, else the command itself."""
    if re.fullmatch(r"(.*[/\\])?(python[\d.]*|py)(\.exe)?", verb):
        return [a for a in args if a not in ("-B", "-u", "-I")]
    return [verb] + list(args)


def ordered(d, ti, tool):
    """True when the command runs this plugin's own setup.py, told by its real path and never by its name, in a
    form that can switch something on."""
    if tool != "Bash":
        return False
    cmd = str(ti.get("command") or "")
    try:
        found = list(shell.commands(cmd, d["cwd"]))
    except ValueError:
        return False
    for verb, args, _, where, *_ in found:
        if our_script(verb, args, where, cmd) == "setup.py":
            flags = {w for w in run_as(verb, args)[1:] if w.startswith("--")}
            if flags & SWITCHES or flags <= PLAIN:
                return True
    return False


def tightened(rel, old, new):
    """(`old` as data, `old` with every change of `new` that only switches on or makes stricter). Nothing else of
    `new` is taken, so whatever differs from the second was loosened, taken away or changed in another way."""
    was, now, keeps = json.loads(old), json.loads(new), json.loads(old)
    if rel == ".rulestop/enforcement.json":
        every = ["merge", "push", "deploy"]
        if now.get("ask") is True:
            keeps["ask"] = True
        gate, more = was.get("gate", every), now.get("gate", every)
        if isinstance(gate, list) and isinstance(more, list) and all(k in more for k in gate) \
                and all(k in every for k in more):
            if more != gate:
                keeps["gate"] = more
            if more:                          # the note that reasons were never asked for goes once they are
                if "gate_not_asked" not in now:
                    keeps.pop("gate_not_asked", None)
        return was, keeps
    for name, entry in now.items():
        if name not in packs.names() or not isinstance(entry, dict):
            continue
        had = was.get(name)
        off = had is None or had.get("on", False) is False
        if off and entry.get("on") is not True:
            continue
        kept = dict(packs.meta(name).get("settings") or {} if had is None else had, on=True)
        mode = entry.get("mode")
        if mode in packs.MODES and (off or packs.MODES[mode] == "block"):       # a stop is never made a warning
            kept["mode"] = mode
        folders, held = entry.get("archive_first"), kept.get("archive_first") or []
        if name == "safety" and isinstance(folders, list) and len(folders) > len(held) and folders[:len(held)] == held:
            kept["archive_first"] = folders
            to = entry.get("archive_to")
            if not held and isinstance(to, str) and to and not os.path.isabs(to) and ".." not in to.split("/"):
                kept["archive_to"] = to
        keeps[name] = kept
    return was, keeps


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)       # here 0 is not False


def switched_on(d, ti, tool, rel, old, new):
    """(no alarm, the text to keep as the copy from before). A command that holds an order of ours is judged by what became of the file, not
    by what stands beside the order: only switched on or made stricter is no alarm. Otherwise the copy offered is
    `old` with what was switched on kept, so that it never undoes what the person said yes to."""
    if new is None or not ordered(d, ti, tool):
        return False, old
    if rel.startswith(".git/hooks/"):
        import setup                        # here: setup imports this file
        return (rel[len(".git/hooks/"):] in setup.HOOKS and new == setup.hook_body()
                and content(rel + setup.THEIRS) == old), old      # ours went in; theirs was moved whole and still runs
    if rel not in (".rulestop/packs.json", ".rulestop/enforcement.json"):
        return False, old
    try:
        was, keeps = tightened(rel, old, new)
        if new != old and same(keeps, json.loads(new)):    # rewritten: only the layout changed, or only switched on
            return True, old
        return False, old if same(keeps, was) else json.dumps(keeps, indent=2) + "\n"
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return False, old


def protected(note, d, ti, tool):
    import datetime
    said = []
    own = ""
    if tool in WRITERS:                      # it passed the check before, so it is allowed
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        own = os.path.realpath(os.path.join(d["cwd"], path))
    with lib.State("allowed-writes") as allowed:
        for rel, old in note["files"].items():
            if old is False:
                continue
            if own and own == os.path.realpath(os.path.join(lib.project(), rel)):
                allowed[rel] = time.time()
                continue
            new = content(rel)
            if new is False or new == old or (old is None and rel != EXEMPTS) or allowed.get(rel, 0) >= note["time"]:
                continue
            rows = rel == "RULES.md"
            lost = rows_lost(old, new or "") if rows else []
            if rows and not lost or rel == ".rulestop/checks.json" and check_order(d, ti, tool):
                continue
            excused, earlier = switched_on(d, ti, tool, rel, old, new)
            if excused:
                continue
            what = "the row%s %s in RULES.md" % ("s" if len(lost) > 1 else "", ", ".join(lost[:5])) if rows else rel
            mode = note["modes"]["rules-rows" if rows else "protect"]
            if mode == "off":
                continue
            cmd = str(ti.get("command") or "")
            if rel in PRINT_ONLY:
                said.append("%s changed while this ran; only a fingerprint of it is kept, so nothing was touched. "
                            "Ask the person." % what)
                continue
            if GIT_MOVES.search(cmd):
                why = "a git command changed it, which may be what you want"
            elif not shown(d, tool, ti, rel) or time.time() - note["time"] > SLOW or broken(rel, old):
                why = "I cannot tell whether you or the action did it"
            elif mode != "block":
                why = "this check only notes"
            else:
                try:
                    back = rows_back(old, new or "") if rows and new is not None else earlier
                    kept = put_back(rel, new, back)
                    lib.remember_put_back(os.path.basename(rel), new, back)
                    said.append("%s changed while this ran and nobody allowed it: I put it back. What was there is in %s. "
                                "It is kept for %d days." % (what, kept, KEEP_DAYS))
                    continue
                except OSError as e:
                    why = "it could not be put back (%s)" % (e.strerror or e)
            project_id()
            copy = store("replaced", "before-%s-%s" % (datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"),
                                                       os.path.basename(rel)))
            with contextlib.suppress(OSError):
                keep(copy, earlier)
            name = "The copy from before" if earlier == old else (
                "What setup's order switched on is not to be undone. The copy from before, with that kept in it,")
            said.append("%s changed while this ran; %s, so nothing was touched. Ask the person.%s"
                        % (what, why, " %s is %s. It is kept for %d days." % (name, copy, KEEP_DAYS)
                           if os.path.isfile(copy) else ""))
    for line in said:
        lib.log("protect", "ran-unchecked", line)
    if said:
        lib.remember()
    return said


PARTS = []


# ---------- what main and the remote became ----------
class Refs:
    """A merge or a push the words of the command did not show is seen by what moved."""

    @staticmethod
    def git(*args):
        return lib.git(lib.project(), *args, timeout=2).stdout

    def refs(self):
        out = self.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/remotes")
        return dict(l.rsplit(" ", 1) for l in out.split("\n") if " " in l)

    def look(self, note, d, ti, tool):
        if tool == "Bash":
            note["refs"] = self.refs()

    def say(self, note, d, ti, tool):
        old = note.get("refs")
        if not old:
            return []
        new, cmd, out = self.refs(), str(ti.get("command") or ""), []
        kinds = shell.gate_kinds(cmd, d["cwd"])
        main = lib.config().get("main_branch") or ""
        for name in [main] if main else ["main", "master"]:
            ref = "refs/heads/" + name
            was, now = old.get(ref), new.get(ref)
            if not (was and now) or was == now or "merge" in kinds:
                continue
            added = set(self.git("rev-list", "%s..%s" % (was, now)).split())
            others = {v for k, v in old.items() if k.startswith("refs/heads/") and k != ref}
            merged = len(self.git("rev-list", "--parents", "-n1", now).split()) > 2
            if added & others or merged:
                out.append("%s now holds another branch's work, and the command's words did not show a merge, so no "
                           "reason was asked for and no test run. Check it before anything is pushed." % name)
        if "push" not in kinds and not re.search(r"\b(fetch|pull|clone|remote)\b", cmd):
            heads = {v for k, v in new.items() if k.startswith("refs/heads/")}
            for ref, now in new.items():
                if ref.startswith("refs/remotes/") and not ref.endswith("/HEAD") and old.get(ref) not in (None, now) and now in heads:
                    out.append("%s moved while this ran, and the command's words did not show a push. It looks pushed: "
                               "check the remote." % ref[len("refs/remotes/"):])
        for line in out:
            lib.log("gate", "ran-unchecked", line)
        return out


PARTS.append(Refs())


# ---------- mail sent by a script, and pages written by a command ----------
SENDS = later(r"\bsmtplib\b|\bnodemailer\b|\bsendmail\b|\.send_message\(|api\.(sendgrid|resend|postmarkapp|mailgun)\.(com|net)"
                   r"|\b(sgMail|resend\.emails|messages\(\))\.(send|create)\b|\b(msmtp|mutt)\b\s")
RUNS = later(r"\b(python[\d.]*|node|ruby|perl|sh|bash)\s+\S+\.(py|js|sh|rb|pl)\b|(^|[;&|]\s*)\./\S+|\b(msmtp|mutt|sendmail)\b")


class Mail:
    """A script's mail goes past the outreach checks: it is said after the run, not stopped."""

    def look(self, note, d, ti, tool):
        pass

    def say(self, note, d, ti, tool):
        cmd = str(ti.get("command") or "")
        if tool != "Bash" or "outreach" not in packs.on() or packs.mode("outreach") == "off" or not RUNS.search(cmd):
            return []
        if not SENDS.search(reach(d, tool, ti)[0]):
            return []
        line = ("This command ran something that sends mail. The outreach checks read send tools only: who it went to, "
                "the opt-out line and the daily limit were not checked.")
        lib.log("outreach", "ran-unchecked", line)
        return [line]


READ_PAGES, SECONDS_FOR_PAGES = 100, 3


class Pages:
    """Every kind of page the Web pages pack reads, read after the command that wrote it; only what the command added
    is said. Before it only the plain HTML pages and the pages it names are read, so that a command that changes none
    costs next to nothing."""

    @staticmethod
    def on():
        return "web-pages" in packs.on() and packs.mode("web-pages") != "off"

    def look(self, note, d, ti, tool):
        if tool != "Bash" or not self.on():
            return
        cmd = str(ti.get("command") or "")
        dirs = written.folders(cmd, d["cwd"])
        if not dirs:
            return
        web, settings = packs.module("web-pages"), packs.settings("web-pages")
        files = written.listing(dirs, web.PAGE_TYPES, web.PAGE_LIMIT)
        read = [p for p in written.named(cmd, d["cwd"]) if p in files]
        read += [p for p in files if p.lower().endswith((".html", ".htm"))]
        had, until = {}, time.time() + SECONDS_FOR_PAGES
        for path in read[:READ_PAGES]:
            name = os.path.relpath(path, lib.project()).replace("\\", "/")
            how = web.after_command(name, settings)
            if how and path not in had and time.time() < until:
                had[path] = web.page_problems(path, name, how, settings)
        note["pages"] = [dirs, files, had]

    def say(self, note, d, ti, tool):
        if "pages" not in note:
            return []
        dirs, files, had = note["pages"]
        web, settings = packs.module("web-pages"), packs.settings("web-pages")
        found, until = [], time.time() + SECONDS_FOR_PAGES
        for path in written.changed(dirs, files, web.PAGE_TYPES, web.PAGE_LIMIT)[:READ_PAGES]:
            if time.time() > until:
                break
            name = os.path.relpath(path, lib.project()).replace("\\", "/")
            found += web.added_by_command(path, name, settings, had.get(path))
        out = ["The page this command wrote has a problem: %s %s" % (f[2], f[3]) for f in
               web.findings(sorted(map(tuple, found)), "Change", settings, False)] if found else []
        for line in out:
            lib.log("web-pages", "ran-unchecked", line)
        return out


PARTS.extend([Mail(), Pages()])
# rulestop: whole
