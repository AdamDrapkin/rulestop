"""Which files would this find take away, empty or move? Its words are read as find reads them. A test that cannot
be answered from here counts as "may be true", either way. A word that is not known, or too much to look through,
and the answer is the folders find starts in."""
import fnmatch, glob, os, re, shlex, stat, time

import shell

RUNS = ("-exec", "-execdir", "-ok", "-okdir")
NAMES = ("-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename")
UNSEEN = ("-size", "-mtime", "-mmin", "-atime", "-amin", "-ctime", "-cmin", "-anewer", "-cnewer", "-perm", "-user",
          "-group", "-uid", "-gid", "-regex", "-iregex", "-links", "-inum", "-samefile", "-lname", "-ilname", "-fstype",
          "-flags", "-used", "-xtype", "-Bmin", "-Btime", "-Bnewer")
UNSEEN_ALONE = ("-nouser", "-nogroup", "-readable", "-writable", "-executable")
PLAIN = ("-true", "-print", "-print0", "-ls", "-xdev", "-mount", "-noleaf", "-daystart", "-follow", "-depth")
YES, NO = 1, 2                     # what a test can come to; both when it cannot be told
MOST, SECONDS, ONE_BY_ONE = 50000, 0.7, 2000
FOUND = "__FOUND__"
_read = {}                         # each check asks about the same find; look once


class GiveUp(Exception):
    pass


def split(args):
    """(follows links, deepest first, the starting words, the expression)"""
    k, follow, deep = 0, False, False
    while k < len(args) and re.fullmatch(r"-[LHPExXsd]+|--", args[k]):
        follow, deep, k = follow or "L" in args[k], deep or "d" in args[k], k + 1
    end = next((n for n in range(k, len(args)) if args[n].startswith("-") or args[n] in ("(", ")", "!", ",")), len(args))
    return follow, deep, args[k:end], args[end:]


def commands_in(words):
    """[(the flag, the command's words, "+" or ";")] for every -exec and its like."""
    out, k = [], 0
    while k < len(words):
        if words[k] in RUNS:
            end = next((n for n in range(k + 1, len(words))
                        if words[n] == ";" or words[n] == "+" and words[n - 1] == "{}"), len(words))
            out.append((words[k], words[k + 1:end], words[end:end + 1] == ["+"] and "+" or ";"))
            k = end
        k += 1
    return out


def starts(words, cwd):
    """(as find would print it, the full path) for each starting path, expanded as the shell does."""
    out = []
    for word in words or ["."]:
        for w in shell.braces(word):
            w = os.path.expanduser(shell.PWD.sub(lambda m: str(cwd), w))
            found = []
            if re.search(r"[*?\[]", w):
                found = sorted(glob.glob(os.path.join(cwd, w)))
                if not os.path.isabs(w):
                    found = [os.path.relpath(f, cwd) + ("/" if w.endswith("/") else "") for f in found]
            out += [(f, shell.abspath(f, cwd)) for f in found or [w]]
    return out


def parse(words):
    """The expression as a tree, the tests it holds, and whether it takes anything out."""
    k, seen = 0, {"tests": False, "delete": False, "run": 0, "min": 0, "max": 10 ** 6, "deep": False}

    def peek():
        return words[k] if k < len(words) else None

    def take():
        nonlocal k
        if k >= len(words):
            raise GiveUp
        k += 1
        return words[k - 1]

    def either():
        node = both()
        while peek() in ("-o", "-or"):
            take()
            node = ("or", node, both())
        return node

    def both():
        node = one()
        while peek() not in (None, "-o", "-or", ")"):
            if peek() in ("-a", "-and"):
                take()
            node = ("and", node, one())
        return node

    def one():
        nonlocal k
        w = take()
        if w in ("!", "-not"):
            return ("not", one())
        if w == "(":
            node = either()
            if take() != ")":
                raise GiveUp
            return node
        if w in NAMES:
            seen["tests"] = True
            return ("name", w, take())
        if w == "-type":
            seen["tests"] = True
            return ("type", take().split(","))
        if w == "-empty":
            seen["tests"] = True
            return ("empty",)
        if w in UNSEEN or w.startswith("-newer"):
            seen["tests"] = True
            take()
            return ("maybe",)
        if w in UNSEEN_ALONE:
            seen["tests"] = True
            return ("maybe",)
        if w == "-false":
            return ("false",)
        if w in ("-maxdepth", "-mindepth"):
            n = take()
            if not n.isdigit():
                raise GiveUp
            seen[w[1:4]] = int(n)
            return ("true",)
        if w in PLAIN:
            seen["deep"] = seen["deep"] or w == "-depth"
            return ("true",)
        if w == "-prune":
            return ("prune",)
        if w == "-delete":
            seen["delete"] = True
            return ("delete",)
        if w in RUNS:
            end = next((n for n in range(k, len(words)) if words[n] == ";" or words[n] == "+" and words[n - 1] == "{}"), None)
            if end is None:
                raise GiveUp
            k = end + 1
            seen["run"] += 1
            return ("run", seen["run"] - 1, w, words[end])
        raise GiveUp

    tree = either() if words else ("true",)
    if k < len(words):
        raise GiveUp
    return tree, seen


def walk(tree, seen, tops, follow, deep, only=None):
    """(what -delete would take, [what each -exec would be given])"""
    deleted, given = {}, [{} for _ in range(seen["run"])]
    changing = seen["delete"] or seen["run"]
    deep = deep or seen["deep"] or seen["delete"]
    began, count = time.monotonic(), 0

    def look(node, item, sure):
        typed, full, info, under_slash = item[:4]
        kind = node[0]
        if kind == "and":
            left = look(node[1], item, sure)
            right = look(node[2], item, sure and left == YES) if left & YES else 0
            return (left & NO) | right
        if kind == "or":
            left = look(node[1], item, sure)
            right = look(node[2], item, sure and left == NO) if left & NO else 0
            return (left & YES) | right
        if kind == "not":
            value = look(node[1], item, sure)
            return (value & YES and NO) | (value & NO and YES)
        folder_ = info is not None and stat.S_ISDIR(info.st_mode)
        if kind == "name":
            flag, pattern = node[1], node[2]
            whole = flag not in ("-name", "-iname")
            if re.search(r"\\|\$|\[\^|\[\[", pattern) or whole and under_slash:      # read differently here
                return YES | NO
            said = typed if whole else os.path.basename(typed.rstrip("/")) or typed
            if flag.startswith("-i"):
                said, pattern = said.lower(), pattern.lower()
            return YES if fnmatch.fnmatchcase(said, pattern) else NO
        if kind == "type":
            letter = "d" if folder_ else "l" if stat.S_ISLNK(info.st_mode) else "f" if stat.S_ISREG(info.st_mode) else "?"
            return YES if letter in node[1] or letter == "?" else NO
        if kind == "empty":
            if not folder_:
                return YES if stat.S_ISREG(info.st_mode) and not info.st_size else NO
            with os.scandir(full) as inside:
                if not any(True for _ in inside):
                    return YES
            return YES | NO if changing else NO      # it can be empty once what is in it has gone
        if kind == "delete":
            if not folder_:                          # a folder goes only when nothing is left in it
                deleted[full] = 1
            return YES | NO
        if kind == "run":
            given[node[1]][full] = 1
            return YES if node[3] == "+" else YES | NO
        if kind == "prune":
            if sure and not deep:
                item[4] = True
            return YES
        return {"true": YES, "false": NO, "maybe": YES | NO}[kind]

    if only:                                         # one file, as it will be once it has been moved there
        look(tree, only, True)
        return list(deleted), [list(f) for f in given]
    for typed, full in tops:
        if not os.path.lexists(full):                # not there yet: what it will hold is not known
            deleted[full] = 1
            for found in given:
                found[full] = 1
            continue
        todo = [(typed, full, 0)]
        while todo:
            said, path, depth = todo.pop()
            count += 1
            if count > MOST or not count % 256 and time.monotonic() - began > SECONDS:
                raise GiveUp
            try:
                info = os.stat(path) if follow else os.lstat(path)
            except OSError:
                continue
            item = [said, path, info, typed.endswith("/") and typed != "/", False]
            if depth >= seen["min"]:
                look(tree, item, True)
            if stat.S_ISDIR(info.st_mode) and not item[4] and depth < seen["max"]:
                try:
                    names = os.listdir(path)
                except OSError:
                    continue
                for n in names:
                    inner = os.path.join(path, n)
                    if follow and os.path.islink(inner):
                        inner = os.path.realpath(inner)
                    todo.append((said.rstrip("/") + "/" + n, inner, depth + 1))
    return list(deleted), [list(f) for f in given]


def read(args, cwd):
    """(the starting folders, what -delete takes, [(flag, words, sign, found)], whether it was read through)"""
    key = (tuple(args), str(cwd))
    if key not in _read:
        _read[key] = read_now(args, cwd)
    return _read[key]


def read_now(args, cwd):
    follow, deep, first, words = split(args)
    tops = starts(first, cwd)
    folders = [full for _, full in tops]
    try:
        tree, seen = parse(words)
        deleted, given = walk(tree, seen, tops, follow or "-follow" in words, deep)
    except (GiveUp, RecursionError, OSError):
        return folders, folders, [(f, w, s, folders) for f, w, s in commands_in(words)], False
    runs = [(f, w, s, found) for (f, w, s), found in zip(commands_in(words), given)]
    if not seen["tests"]:                            # nothing is picked: the folders themselves are the answer
        deleted = folders
        runs = [(f, w, s, folders if set(map(os.path.basename, w)) & set(shell.REMOVERS + ("truncate", "mv")) else found)
                for f, w, s, found in runs]
    return folders, deleted, runs, True


def fill(word, path):
    return glob.escape(path) if word == FOUND else word.replace(FOUND, glob.escape(path))


def judged(flag, words, sign, found, cwd, judge):
    """What the command of one -exec does with what was found, by the same reading as a typed command."""
    if words and os.path.basename(words[0]) in shell.WRAPPERS:        # /usr/bin/env is env
        words = [os.path.basename(words[0])] + words[1:]
    line = " ".join(shlex.quote(w.replace("{}", FOUND)) for w in words)
    passed = FOUND in line
    seen = list(shell.commands(line, cwd))
    folders = list(dict.fromkeys(os.path.dirname(f) for f in found[:ONE_BY_ONE])) if flag.endswith("dir") else []
    removes = None
    for verb, args, targets, where, here, xargs, _ in seen:
        if verb in shell.REMOVERS + ("mv",):
            removes = removes or "removes"
        elif verb == "truncate" or any(not appends for _, appends in targets):
            removes = removes or "wipes"
        has = any(FOUND in w for w in args + [t for t, _ in targets])
        plain = [a for a in args if FOUND not in a], [(t, a) for t, a in targets if FOUND not in t]
        if not has:
            for folder_ in [where] + folders:        # what is written out in the command is judged always
                yield from judge(verb, args, targets, folder_, here, xargs)
            continue
        yield from judge(verb, *plain, where, here, xargs)
        if verb in shell.REMOVERS:
            for a in args:
                if FOUND in a:
                    for path in found:
                        yield "removes", path if a == FOUND else shell.abspath(a.replace(FOUND, path), where), None
        elif verb in shell.CHANGERS + ("git", "find") + shell.INTERPRETERS or targets:
            if sign == "+" or len(found) > ONE_BY_ONE:
                rounds = [found] if found else []
            else:
                rounds = [[path] for path in found]
            for some in rounds:
                put = [x for a in args for x in ([fill(a, p) for p in some] if FOUND in a else [a])]
                to = [(t.replace(FOUND, some[0]), a) for t, a in targets]
                yield from judge(verb, put, to, where, here, xargs)
    # a word that removes, run by a program not known here (busybox rm): what was found is taken
    takers = shell.REMOVERS + ("truncate",)
    if set(takers) & set(words) and not any(v in takers + shell.READERS + ("git",) for v, *_ in seen):
        for path in found:
            yield "removes", path, None
    # a shell given what was found as $1 and the like: its script is read, and what it removes there is taken
    text = " ".join(words)
    if passed and removes and any(os.path.basename(w) in shell.SHELLS for w in words) and re.search(r"\$\{?[0-9@*]|\bfor\s+\w+\s*(;|\bdo\b)", text):
        for path in found:
            yield removes, path, None


def takes_away(words):
    """The command of an -exec removes, moves or empties: by its own words or by a shell's script."""
    names = {shell.GNU.get(n, n) for n in map(os.path.basename, words)}
    if names & set(shell.REMOVERS + ("mv", "truncate")) or "cp" in names and "/dev/null" in words:
        return True
    return bool(names & set(shell.SHELLS)) and bool(re.search(r"\b(rm|mv|truncate|unlink|shred)\b|(^|[^0-9&>])>(?![>&])", " ".join(words[1:])))


def changes(args, cwd, judge, moved):
    """(how, path, where to) for a find, as shell.changes gives them. `moved` is where the same line moved things."""
    folders, deleted, runs, _ = read(args, cwd)
    takes = "-delete" in args
    if takes:
        for path in deleted:
            yield "removes", path, None
    for flag, words, sign, found in runs:
        takes = takes or takes_away(words)
        yield from judged(flag, words, sign, found, cwd, judge)
    if takes:                                        # what this line has just moved in is not there to be seen yet
        for source, path, unseen in moved:        # unseen: no earlier step has said where it went
            if any(shell.under(path, top) for top in folders) and may_take(args, source, path, cwd):
                yield "removes", source if unseen else path, None


def may_reach(args, source, dest, cwd):
    """False when the find, read on the file as it will lie at dest, cannot take it. True when it can or
    that cannot be told."""
    try:
        follow, deep, words, expr = split(args)
        tree, seen = parse(expr)
        for _, run, _ in commands_in(expr):          # a folder over the file taken whole, or a program not read
            if not run or os.path.basename(run[0]) not in ("rm", "unlink", "shred", "truncate") \
                    or any(re.match(r"-[a-zA-Z]*[rR]|--recursive", a) for a in run[1:]):
                return True
        info = os.lstat(source)
        if not stat.S_ISREG(info.st_mode):
            return True
        for typed, top in starts(words, cwd):
            if shell.under(dest, top):
                rel = os.path.relpath(dest, top).replace(os.sep, "/")
                said = typed.rstrip("/") + "/" + rel
                if seen["min"] <= rel.count("/") + 1 <= seen["max"]:
                    deleted, given = walk(tree, seen, [], follow, deep, [said, source, info, False, False])
                    if deleted or any(given):
                        return True
        return False
    except (GiveUp, OSError, ValueError):
        return True


def may_take(args, source, dest, cwd):
    """False when the find cannot take what was moved: by its names, or by the whole of it read on the file."""
    if os.path.isfile(source) and not may_reach(args, source, dest, cwd):
        return False
    if {"-o", "-or", "!", "-not", ",", "-path", "-ipath", "-wholename", "-iwholename", "-regex", "-iregex"} & set(args):
        return True
    asked = [(a == "-iname", args[k + 1]) for k, a in enumerate(args[:-1]) if a in ("-name", "-iname")]
    if not asked:
        return True
    names = [os.path.basename(dest.rstrip(os.sep))]
    if os.path.isdir(source):
        for _, folders_, files in os.walk(source):
            names += folders_ + files
            if len(names) > ONE_BY_ONE:
                return True
    return any(all(fnmatch.fnmatchcase(n.lower() if loose else n, p.lower() if loose else p) for loose, p in asked)
               for n in names)
# rulestop: whole
