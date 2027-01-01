"""The Door keeper pack. At the end of an answer it reads the lines under "## Open" in the questions file. Each
line not told yet runs the command the person set, with that line's words as the last argument and nothing else.
No shell reads the words. Without a command nothing runs, and the file is the list.

With "shape": {...} (the person writes it), an answer that breaks their rules for its shape is sent back, once.

With "no_window": true in .rulestop/packs.json (the person writes it), a command that would open a browser window
on their screen is refused."""
import fnmatch, glob, os, re, shlex, subprocess, time

import lib, outside, packs, shell, written
from backstop import later

NAME = "door"
MOST = 5                 # at the end of one answer; the rest follow at the next


def read_list(body):
    """(the lines under "## Open", whether that heading is there, the other headings about "open", which are not read).
    A deeper heading inside the list is part of it; only one of its level or above ends it."""
    out, level, seen, odd = [], 0, False, []
    for line in re.sub(r"(?s)<!--.*?-->", "", body.lstrip("\ufeff")).split("\n"):
        head = re.match(r"(#{1,6})\s+(.*)", line)
        if head:
            name = re.sub(r"\s*(?:\(\d+\))?\s*:?\s*$", "", head.group(2)).strip().lower()
            if name in ("open", "open questions"):
                level, seen = len(head.group(1)), True
                continue
            if len(head.group(1)) <= level:
                level = 0
            if not level and re.search(r"\bopen\b", name):
                odd.append(line.strip())
        elif level:
            text = re.sub(r"^\s*(?:[-*+]|\d+[.)])?\s*(?:\[ ?\]\s*)?", "", line).strip()
            if text and not re.match(r"\[[xX]\]", text):
                out.append(text)
        elif re.match(r"(?i)\s*(?:#{1,6}(?=[^\s#]))?(?:\*\*|__)?open(?: questions| items)?\s*:?\s*(?:\*\*|__)?\s*:?\s*$", line):
            odd.append(line.strip())              # "Open" written without the signs of a heading
    return list(dict.fromkeys(out)), seen, odd


def open_lines(body):
    return read_list(body)[0]


def words(command):
    if os.name == "nt":                              # a backslash is part of a path there
        return [w.strip('"') for w in shlex.split(command, posix=False)]
    return shlex.split(command)


def tell(argv, question, seconds=5):
    if os.name == "nt":                              # a .cmd or .bat file would read these as orders
        question = re.sub(r'["%&|<>^!]', " ", question)
    if question.startswith("-"):
        question = " " + question
    r = subprocess.run(argv + [question[:500]], cwd=lib.project(), stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=seconds)
    return r.returncode


def after_outside(session, path):
    """What to put before a line when the file was written after outside text was read in this session, else ""."""
    state = outside.state(session)
    if not os.path.isfile(state.path):
        return ""
    with state as st:
        at, what = st.get("at"), st.get("what")
    try:
        return "(written after %s was read) " % what if at and os.path.getmtime(path) >= at - 1 else ""
    except OSError:
        return ""


# ---------- no window on the person's screen ----------
BROWSERS = later(r"(?i)^(?:google[ -]chrome(?:[ -](?:stable|beta|canary))?|chrome|chromium(?:-browser)?|firefox|"
                      r"(?:microsoft[ -])?ms?edge|microsoft-edge|brave(?:[ -]browser)?|safari|opera|vivaldi|arc|iexplore)"
                      r"(?:-esr)?(?:\.exe|\.app)?$")
PAGE = later(r"(?i)^(?:https?://|file://|www\.)|\.(?:html?|xhtml)$")
# a script that asks for a browser one can see
SEEN_BROWSER = later(r"(?i)headless[\"']?\s*[:=,]\s*false\b|[\"']--headed[\"']|\bwebbrowser\.open")
# these only look for the words, or pass them on as words
WORDS_ONLY = ("grep", "egrep", "fgrep", "rg", "ag", "ack", "echo", "printf", "git", "sed", "awk", "find", "man", "gh")
NO_WINDOW = ("Open none: run the browser headless (no --headed, headless true, chrome --headless) and look at a "
             "screenshot. To show the person something, give them its path or address; they open it, or they list it "
             "under \"may_open\" for the door pack.")


def opened(verb, args, here):
    """None where no window opens, else the files and addresses it would show ([] for the browser itself)."""
    name = verb.lower()
    plain = [a for a in args if a and not a.startswith(("-", "/c", "/C", "/b"))]
    if name in ("powershell", "powershell.exe", "pwsh"):
        rest = [w for a in args for w in a.split()]
        at = next((k for k, a in enumerate(rest) if a.lower() in ("start", "start-process")), None)
        return opened("start", rest[at + 1:], here) if at is not None else None
    if shell.language(verb) and any(a == "-m" and args[k + 1:k + 2] == ["webbrowser"] for k, a in enumerate(args)):
        return args[-1:]
    if verb in ("$BROWSER", "${BROWSER}"):
        return plain
    if name in ("cmd", "cmd.exe"):
        rest = [a for a in args if a]
        at = next((k for k, a in enumerate(rest) if a.lower() == "start"), None)
        return opened("start", rest[at + 1:], here) if at is not None else None
    if name in ("xdg-open", "sensible-browser", "x-www-browser", "gnome-open", "wslview"):
        return plain or None
    if name == "gio" and args[:1] == ["open"]:
        return plain[1:] or None
    if name == "open":
        for k, a in enumerate(args[:-1]):
            if re.match(r"-[a-z]*[ab]$", a) and (BROWSERS.match(os.path.basename(args[k + 1].rstrip("/")))
                                      or a.endswith("b") and re.search(r"(?i)safari|chrome|firefox|edgemac|brave", args[k + 1])):
                return [x for n, x in enumerate(args) if n not in (k, k + 1) and not x.startswith("-")]
        return [a for a in plain if PAGE.search(a)] or None
    if name in ("start", "start-process", "invoke-item", "ii", "explorer", "explorer.exe"):
        shown = [a for a in plain if BROWSERS.match(a) or PAGE.search(a)]
        return [a for a in shown if not BROWSERS.match(a)] if shown else None
    if BROWSERS.match(verb):
        if any(a.lstrip("-").startswith(("headless", "version", "help")) and not a.lower().endswith(("=false", "=0"))
               for a in args if a.startswith("-")):
            return None
        return plain
    if name not in WORDS_ONLY and any(a in ("--headed", "--headed=true") for a in args):
        return []
    if shell.language(verb):
        code = " ".join([a for k, a in enumerate(args) if k and args[k - 1] in ("-c", "-e", "-p", "--eval")] + [here])
        if SEEN_BROWSER.search(code):
            return []
    return None


def may(targets, allowed):
    """The person listed every one of them. An address is matched only by a pattern that names its kind."""
    return bool(targets) and all(any(fnmatch.fnmatch(t, str(p)) for p in allowed if "://" not in t or "://" in str(p))
                                 for t in targets)


# ---------- a file that only some may write ----------
TAKES = ("rm", "rmdir", "unlink", "shred", "truncate", "touch", "mv", "tee")      # every name given is changed
LAST = ("cp", "install", "rsync", "ln")                                           # only where it puts them


def ranged(inside):
    """What {a..c} or {1..9} stands for; None for a range of another kind or a very long one."""
    letters = re.fullmatch(r"([A-Za-z])\.\.([A-Za-z])", inside)
    numbers = re.fullmatch(r"(-?\d+)\.\.(-?\d+)", inside)
    if not letters and not numbers:
        return None
    first, last = (map(ord, letters.groups()) if letters else map(int, numbers.groups()))
    if abs(last - first) > 200:
        return None
    every = range(first, last + (1 if last >= first else -1), 1 if last >= first else -1)
    return [chr(n) if letters else str(n) for n in every]


def braces(word):
    """The names a word with braces stands for, as a shell writes them out; None where there are too many to read.
"""
    out, todo = [], [word]
    while todo:
        one = todo.pop()
        found = re.search(r"(?<!\$)\{([^{}]*(?:,|\.\.)[^{}]*)\}", one)
        if not found:
            out.append(one)
            continue
        inside = found.group(1)
        parts = inside.split(",") if "," in inside else ranged(inside)
        if parts is None:
            return None
        todo += [one[:found.start()] + p + one[found.end():] for p in parts]
        if len(out) + len(todo) > 200:
            return None
    return out


def shape(word):
    """A word with more names than can be written out, as the marks each place of it may hold: (marks, or None for
    any; whether there may be none or many)."""
    held = []

    def hold(m):
        inside = m.group(1)
        number = re.fullmatch(r"[+-]?\d+\.\.[+-]?\d+(?:\.\.[+-]?\d+)?", inside)
        letter = re.fullmatch(r"([A-Za-z])\.\.([A-Za-z])(?:\.\.-?\d+)?", inside)
        if number:
            digits = frozenset("+-0123456789")
            held.append([(digits, False), (digits, True)])
        elif letter:
            low, high = sorted(map(ord, letter.groups()))
            held.append([(frozenset(lib.same(chr(n)) for n in range(low, high + 1)), False)])
        else:                                        # a list of words, or a form not known here: anything
            held.append([(None, True)])
        return chr(0xE000 + len(held) - 1)

    found = 1
    while found:
        word, found = re.subn(r"(?<!\$)\{([^{}]*(?:,|\.\.)[^{}]*)\}", hold, word)

    def marks(text):
        out = []
        for c in text:
            if 0xE000 <= ord(c) < 0xE000 + len(held):
                part = held[ord(c) - 0xE000]
                out += [(None, True)] if part == [(None, True)] else part
            elif c in "*[]":
                out.append((None, True))
            elif c == "?":
                out.append((None, False))
            else:
                out.append((frozenset(c), False))
        return out

    return word, marks


def meet(a, b):
    """True where one name could be written both ways."""
    todo, seen = [(0, 0)], set()
    while todo:
        i, j = todo.pop()
        if (i, j) in seen:
            continue
        seen.add((i, j))
        if i == len(a) and j == len(b):
            return True
        many_a, many_b = i < len(a) and a[i][1], j < len(b) and b[j][1]
        if many_a:
            todo.append((i + 1, j))
        if many_b:
            todo.append((i, j + 1))
        if i < len(a) and j < len(b) and (a[i][0] is None or b[j][0] is None or a[i][0] & b[j][0]):
            todo.append((i if many_a else i + 1, j if many_b else j + 1))
    return False


def could_spell(words_, lines, role, where, folders):
    """(file, who may) for the first kept name that a word too long to write out could stand for."""
    top = lib.same(os.path.realpath(lib.project()))
    for word in words_:
        word = re.sub(r"^(?:--?[\w-]+=|[\w]+=|-[a-zA-Z](?=[\w./{]))", "", word)
        word, marks = shape(word)
        name = marks(lib.same(shell.abspath(word, where)))
        for one in filter(None, map(read_line_, lines)):
            if role in one[1]:
                continue
            kept = marks_of_line(lib.same(os.path.join(top, one[0].replace("/", os.sep))))
            if meet(name, kept) or folders and meet(name + [(frozenset(os.sep), False), (None, True)], kept):
                return one
    return None


def marks_of_line(pattern):
    """A kept file's pattern as marks, the way fnmatch reads it."""
    return [(None, True) if c == "*" else (None, False) if c == "?" else (frozenset(c), False)
            for c in re.sub(r"\[[^\]]+\]", "?", pattern)]


def spelled(words_):
    return [name for word in words_ for name in braces(word) or [word]]


def changed(verb, args, targets, here, where):
    """The full paths one command writes, moves or removes."""
    args = spelled(args)
    plain = [a for a in args if a and not a.startswith("-")]
    out = spelled(t for t, _ in targets)
    if verb in TAKES:
        out += plain
    elif verb in LAST and len(plain) > 1:
        into = shell.abspath(plain[-1], where)
        out += [os.path.join(into, os.path.basename(a)) for a in plain[:-1]] if os.path.isdir(into) else [into]
    else:
        out += written.names(verb, args, [], here) if verb not in LAST else []
    return [shell.abspath(n, where) for n in out]


class Shut(list):
    """Nobody: the "who" of a line that cannot be read, with the line."""
    def __init__(self, line):
        super().__init__()
        self.line = line


def read_line_(line):
    """(pattern, who may) of one "writers" line, or None where its file cannot be told. Who may is empty (a Shut) where
    only that part cannot be read. A folder stands for what is in it."""
    line = str(line).strip()
    if len(line) > 1 and line[0] in "\"'`" and line[-1] == line[0]:      # the whole line in quote marks
        line = line[1:-1]
    whole = line
    trailing = line.rstrip(": \t") != line.rstrip() and ":" in line.rstrip(": \t")     # "FILE: who :"
    if trailing:
        line = line.rstrip(": \t")
    pattern, _, who = line.rpartition(":")
    pattern = re.sub(r"^(?:\./|/)+", "", pattern.strip().strip("`'\"").strip())
    doubled = pattern.endswith(":") and not os.path.exists(os.path.join(lib.project(), pattern))     # "FILE:: who"
    if doubled:
        pattern = pattern.rstrip(": ")
    if not pattern or re.match(r"-|(?:[*+\u2022]|\d+[.)])\s", pattern):
        return None
    # two names, or a mark no pattern is read with: only a file that is there by that very name is meant
    if re.search(r"[,;{}\"'`\s]", pattern) and not os.path.exists(os.path.join(lib.project(), pattern)):
        return None
    who = [re.sub(r"(?i)^the\s+", "", w.strip(" `'\"."))
           for w in re.split(r",|\band\b|\bor\b|&", re.sub(r"[()\[\]]", " ", who))]
    who = [w.strip() for w in who if w.strip()]
    if doubled or trailing or not who or not all(re.fullmatch(r"[\w.:-]+", w) for w in who):
        who = Shut(whole)                            # the file is clear and who may is not: nobody, until mended
    else:
        who = [lib.short_role(w) for w in who]
    if pattern.endswith("/") or os.path.isdir(os.path.join(lib.project(), pattern)):
        pattern = pattern.rstrip("/") + "/*"
    return pattern, who


def refused_writer(paths, lines, role, folders=True):
    """(file, who may) for the first path a line keeps from this role. Every line that names the path has to name the
    role, so that a line added can only take away."""
    top = lib.same(os.path.realpath(lib.project()))
    # a line that cannot be read is told first: it is the one the person has to mend
    for one in sorted(filter(None, map(read_line_, lines)), key=lambda one: bool(one[1])):
        pattern, who = one
        if role in who:
            continue
        wanted = lib.same(os.path.join(top, pattern.replace("/", os.sep)))
        for path in paths:
            full = lib.same(path)
            # or a folder that holds the named file
            if fnmatch.fnmatchcase(full, wanted) or folders and wanted.startswith(full.rstrip(os.sep) + os.sep):
                return pattern, who
    return None


# A command that names a kept file passes only when all of it is one of these, in its plain form. Anything else is
# asked about, so that a way of writing nobody has thought of is asked about too.
READERS = ("cat", "head", "tail", "grep", "wc", "ls", "nl", "tac", "od", "comm", "column", "sha1sum", "sha224sum",
           "sha256sum", "sha384sum", "sha512sum", "shasum", "cd", "pushd")
# variables that start another program or name an output; a pager set to cat does neither
FEEDS = later(r"(?<![\w$])(?!(?:GIT_)?PAGER=cat(?![\w./-]))(?:GIT_\w+|LESS\w*|PAGER|TAR_OPTIONS|LD_PRELOAD|"
              r"LD_LIBRARY_PATH|PATH|BASH_ENV)=")
# one step of a sed script that only prints, drops or replaces
ADDRESS = r"(?:\d+|\$|/(?:\\.|[^/\\])*/)"
STEP = later(r"\s*(?:%s(?:\s*,\s*\+?%s)?)?\s*!?\s*(?:[pdq=l]|s([/|#,:@_])(?:\\.|(?!\1)[^\\])*\1(?:\\.|(?!\1)[^\\])*\1[gpiI0-9]*)?\s*"
             % (ADDRESS, ADDRESS))


def flag(args, letters="", *longs):
    """One of these short letters, alone or in a cluster, or one of these long flags, written out or cut short."""
    for a in args:
        if a.startswith("--"):
            name = a.split("=")[0]
            if len(name) > 2 and any(long.startswith(name) for long in longs):
                return True
        elif a.startswith("-") and set(a[1:]) & set(letters):
            return True
    return False


def inputs(args, valued):
    """The words that are not flags and not the value of one of the flags in "valued"."""
    out, skip = [], False
    for a in args:
        if not skip and (a == "-" or not a.startswith("-")):
            out.append(a)
        skip = not skip and len(a) == 2 and a[0] == "-" and a[1] in valued
    return out


def plain_sed(args):
    scripts, files, next_ = [], [], False
    for a in args:
        if next_:
            scripts.append(a)
            next_ = False
        elif a in ("-e", "--expression"):
            next_ = True
        elif a.startswith("-") and len(a) > 1:
            if not (re.fullmatch(r"-[nErsz]+e?", a) or a in ("--quiet", "--silent", "--regexp-extended", "--posix")):
                return False
            next_ = a.endswith("e") and not a.startswith("--")
        else:
            files.append(a)
    scripts = scripts or files[:1]
    return all(STEP.fullmatch(step) for one in scripts for step in re.split(r"[;\n]", one))


def plain_read(verb, args):
    """True where this command, in this form, can only read the files it names."""
    if verb == "git":
        rest = list(args)
        while rest and rest[0] in ("-C", "--no-pager"):
            rest = rest[2 if rest[0] == "-C" else 1:]
        sub, rest = (rest[0], rest[1:]) if rest else ("", [])
        if sub == "add":
            return not flag(rest, "eip", "--edit", "--interactive", "--patch")
        return sub in ("status", "diff", "log", "show") and not flag(
            rest, "" if sub == "status" else "O", "--output", "--ext-diff", "--textconv")
    if verb in ("sort", "uniq"):                                  # one file in, and none named to write to
        return not (verb == "sort" and flag(args, "o", "--output", "--compress-program")) and len(
            inputs(args, "ktST" if verb == "sort" else "fsw")) <= 1
    if verb == "sed":
        return plain_sed(args)
    if verb in ("awk", "gawk", "mawk", "nawk"):
        # only where no option but -F and -v is there, and nothing in it can write or start a program
        return all(a[:2] in ("-F", "-v") or a in ("-", "--") or not a.startswith("-") for a in args) and not any(
            re.search(r">|(?<!\|)\|(?!\|)|system|@", a) for k, a in enumerate(args)
            if not (a.startswith("-F") or k and args[k - 1] == "-F"))
    if verb == "less":
        return not flag(args, "oO", "--log-file", "--LOG-FILE")
    if verb == "diff":
        return not flag(args, "l", "--paginate", "--output")
    if verb == "xxd":                                             # a second name is where it writes
        return not any(a.startswith(("-r", "-revert")) for a in args) and len(inputs(args, "lscgo")) <= 1
    return verb in READERS


# these may be handed a folder to change; for any other program a folder above the kept file says nothing
ON_FOLDERS = ("rm", "mv", "cp", "find", "git", "rsync", "chmod", "chown", "ln", "install")


def named(args, where):
    """The full paths a command's words could mean, a pattern as the files it finds."""
    out = []
    for a in args:
        a = re.sub(r"^(?:--?[\w-]+=|[\w]+=|-[a-zA-Z](?=[\w./]))", "", a)
        if not a or a.startswith("-"):
            continue
        full = shell.abspath(a, where)
        out += (glob.glob(full)[:200] if re.search(r"[*?\[]", a) else []) + [full]
    return out


def linked(full, lines, role):
    """(file, who may) where this is a second name of a kept file: a link that points at it, or one and the same file."""
    real = os.path.realpath(full)
    if real != full:
        hit = refused_writer([real], lines, role, folders=False)
        if hit:
            return hit
    try:
        if not os.path.isfile(full) or os.stat(full).st_nlink < 2:
            return None
        top = glob.escape(os.path.realpath(lib.project()))
        for one in filter(None, map(read_line_, lines)):
            if role not in one[1] and any(os.path.samefile(full, f) for f in glob.glob(os.path.join(top, one[0]))[:500]):
                return one
    except OSError:
        pass
    return None


def in_text(text, lines, role):
    """(file, who may) where a kept name stands inside a longer piece of a program."""
    for one in filter(None, map(read_line_, lines)):
        name = one[0]
        name = name[:-1] if name.endswith("/*") else os.path.basename(name)
        if role not in one[1] and name and not re.search(r"[*?\[]", name) and re.search(
                r"(?<![\w.-])%s%s" % (re.escape(name), "" if name.endswith("/") else r"(?![\w-])"), text):
            return one
    return None


def doubtful(found, lines, role, command):
    """A kept file, folder or link that a command names, where the command is not wholly a plain read."""
    handed = bool(re.search(r"(?<![\w-])xargs(?![\w-])", command))       # its names come from another command
    fed = bool(FEEDS.search(command))
    top = lib.same(os.path.realpath(lib.project()))
    for verb, args, _, where, here, *_ in found:
        if plain_read(verb, args) and not handed and not fed:
            continue
        args = spelled(args)
        words_ = named(args, where)
        hit = refused_writer(words_, lines, role, folders=False)
        # the kept folder itself, however the line wrote it
        hit = hit or refused_writer([os.path.join(w, "-") for w in words_ if os.path.isdir(w) and lib.same(w) != top],
                                    lines, role, folders=False)
        for full in words_:
            hit = hit or linked(full, lines, role)
        if not hit and (shell.language(verb) or verb in ("sed", "awk", "gawk", "mawk", "nawk")):
            hit = in_text(" ".join(args + [here or ""]), lines, role)
        # a folder above the kept file: only for what may be handed a folder to change
        if not hit and verb in ON_FOLDERS and not plain_read(verb, args) and not harmless(verb, args, lines):
            hit = refused_writer(words_, lines, role)
        if hit:
            return hit, False
        hit = could_spell([a for a in args if braces(a) is None], lines, role, where, verb in ON_FOLDERS)
        if hit:
            return hit, True
    if not found:
        hit = in_text(command, lines, role)       # a command that cannot be read
        if hit:
            return hit, False
    return None


def harmless(verb, args, lines):
    """A search of a folder that changes nothing in it, or takes only files of a name that is not kept."""
    if verb != "find":
        return False
    if not any(a in ("-delete", "-exec", "-execdir", "-ok", "-okdir") or a.startswith(("-fprint", "-fls")) for a in args):
        return True
    if "-name" not in args[:-1] or set(args) & {"-o", "-or", ",", "!", "-not"}:
        return False
    wanted, kept = args[args.index("-name") + 1], [k for k in map(read_line_, lines) if k]
    top = glob.escape(os.path.realpath(lib.project()))
    files = [f for k in kept for f in glob.glob(os.path.join(top, k[0]))] + [k[0] for k in kept]
    return not any(fnmatch.fnmatch(os.path.basename(f), wanted) for f in files if not f.endswith("*"))


def may_write(hit):
    """What is said of a kept file."""
    if hit[1]:
        return "%s is for %s to write" % (hit[0], " or ".join(hit[1]))
    return ('the "writers" line "%s" cannot be read, so %s is for no role to write (the person can rewrite it as '
            '"%s: who, who")' % (hit[1].line, hit[0], hit[0]))


def writer(d, tool, ti, lines):
    found = []
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = ti.get("file_path") or ti.get("notebook_path")
        paths = [shell.abspath(path, d.get("cwd") or lib.project())] if path else []
    elif tool in ("Bash", "PowerShell", "Monitor"):
        command, cwd = str(ti.get("command") or ""), d.get("cwd") or lib.project()
        try:
            found = list(shell.commands(command, cwd))
        except ValueError:
            found = []
        paths = [p for verb, args, targets, where, here, *_ in found for p in changed(verb, args, targets, here, where)]
        paths += list(shell.ps_writes(command, cwd)[0])
    else:
        return []
    role = lib.role(d)
    hit = refused_writer(paths, lines, role)
    if hit:
        return [("writer", "Action", may_write(hit) + ".",
                 "Leave the file, or hand what you would write to %s. The person changes the names in "
                 ".rulestop/packs.json. When the pack is set to stop, a change by the file tools is stopped and a command is "
                 "asked about when the file's name stands in it; on warn both go through with a note. Not every change is seen." % (" or ".join(hit[1]) or "the person"))]
    hit = doubtful(found, lines, role, str(ti.get("command") or ""))
    if not hit:
        return []
    hit, ranged_ = hit
    why = ("a range in this command is too long to write out and could name it" if ranged_
           else "this command names it and is more than a plain read")
    # not certain: the person is asked, and where nobody can answer it is refused
    return [("writer", "Action", "%s, and %s." % (may_write(hit), why),
             "To read it, use cat, head or grep on the file. To change it, hand that to %s. Not every command that changes "
             "it is seen."
             % (" or ".join(hit[1]) or "the person"), None, True)]


def written_lines(settings):
    value = settings.get("writers") or []
    return [value] if isinstance(value, str) else list(value)


def pre(d, tool, ti):
    settings = packs.settings(NAME)
    lines = written_lines(settings)
    found = writer(d, tool, ti, lines) if lines else []
    return found + window(d, tool, ti, settings)


def window(d, tool, ti, settings):
    if settings.get("no_window") is not True or tool not in ("Bash", "PowerShell", "Monitor"):
        return []
    try:
        found = list(shell.commands(str(ti.get("command") or ""), d.get("cwd") or lib.project()))
    except ValueError:
        return []                                    # a command that cannot be read is the other checks' matter
    if re.search(r"""(?:^|[;&|(\n])\s*"?\$\{?BROWSER\}?"?\s+\S""", str(ti.get("command") or "")):
        found.append(("$BROWSER", [], None, None, "", None, None))     # the reader fills the name in
    for verb, args, _, _, here, _, _ in found:
        targets = [] if verb == "$BROWSER" else opened(verb, args, here)
        if targets is not None and not may(targets, settings.get("may_open") or []):
            return [("window", "Action", "it would open a window on the person's screen (%s)." % lib.mask(verb)[:40],
                     NO_WINDOW)]
    return []


# ---------- the answer itself, by the person's own rules ----------
def fill(match):
    return " "


def said_by_it(text):
    """The answer without what it only shows: code blocks, inline code, quoted lines and words, web addresses."""
    text = re.sub(r"(?ms)^[ \t]*(```+|~~~+)[^\n]*?$.*?(?:^[ \t]*\1[ \t`~]*$|\Z)", fill, text)
    text = re.sub(r"(?m)(?:(?<=\n\n)|\A)(?:(?: {4}|\t)(?![ \t]*(?:[-*+]|\d+[.)])\s).*(?:\n|\Z))+", fill, text)
    text = re.sub(r"(?m)^[ \t]*>.*$", "", text)
    text = re.sub(r"(?m)^[ \t]*([-*_])(?:[ \t]*\1){2,}[ \t]*$", "", text)      # a line across the page
    for pattern in (r"(`+)[^\n]+?\1", r'"[^"\n]*"', "\u201c[^\u201c\u201d\n]*\u201d", "\u201e[^\u201c\u201d\n]*[\u201c\u201d]",
                    "\u00ab[^\u00bb\n]*\u00bb", "(?<!\\w)['\u2018][^'\u2018\u2019\\n]*(?:\u2019(?!\\w)|'(?!\\w))",
                    r"\b(?:https?|file)://\S+"):
        text = re.sub(pattern, fill, text)
    return text


def table(text):
    lines = text.split("\n")
    return any("|" in above and "|" in line and re.fullmatch(r"[ \t]*\|?(?:[ \t]*:?-+:?[ \t]*\|)+(?:[ \t]*:?-+:?[ \t]*)?", line)
               for above, line in zip(lines, lines[1:]))


def plain_start(line):
    return re.sub(r"[*_]", "", line).lstrip("# \t").casefold()


def shape_broken(text, rules):
    """What the answer breaks, in words for the agent."""
    out = []
    body = said_by_it(text)
    start = rules.get("starts_with")
    if isinstance(start, str) and start.strip():
        first = next((l for l in text.split("\n") if l.strip()), "")
        if not plain_start(first).startswith(plain_start(start)):
            out.append('it does not start with "%s"' % start.strip())
    if rules.get("no_table") is True and table(body):
        out.append("it holds a table")
    never = rules.get("never")
    for one in never if isinstance(never, list) else []:
        if not isinstance(one, str) or not one.strip():
            continue
        found = re.escape(one)
        if re.match(r"\w", one):
            found = r"(?<!\w)" + found
        if re.search(r"\w$", one):
            found += r"(?!\w)"
        if re.search(found, body, re.I):
            out.append('it holds "%s"' % one)
    most = rules.get("max_words")
    if type(most) is int and most > 0:
        count = sum(1 for w in body.split() if re.search(r"\w", w))
        if count > most:
            out.append("it has %d words, over your %d words" % (count, most))
    return out


# a question that asks the person, not one the answer asks and answers itself
ASKS = later(r"(?i)\b(?:should|shall|may|can|could|do|would) (?:i|we)\b|\bwant me to\b|\bdo you (?:want|need|prefer|have|mind)\b|"
             r"\b(?:would|do|which|what|where|when|who|how)\b[^?]*\byou (?:want|prefer|like|need|rather)\b|\bwould you\b|"
             r"\bare you (?:happy|ok|okay|fine|sure)\b|\bis (?:it|that) (?:ok|okay|fine|all right)\b|\bcan you\b|\bwhich\b[^?]*\byou\b")
COURTESY = later(r"(?i)\banything else\b|\b(?:any|other) (?:other )?questions\b|\b(?:does|did) (?:this|that|it) "
                 r"(?:help|make sense|answer)|^(?:does )?that make sense|\bcan i help\b")
ANSWERED = later(r"(?i)^\W*(?:yes|no|because|we do|we are|sure|of course|absolutely)\b")
COMMON = frozenset("the and you your for now should shall can could would want need this that with have has are was will "
                   "its what which when where who how not but all any our one two yes".split())
# open work: the agent says, of itself, that it waits or goes on
WILL = later(r"(?i)(?:\bi(?:'ll|\u2019ll| will| am going to|'m going to| am|'m)\b(?: (?:now|then|just|still))? "
             r"(?:continu(?:e|ing)|carry(?:ing)? on|go(?:ing)? on|keep(?:ing)? (?:working|going|watching|checking|an eye)|"
             r"wait(?:ing)?|check(?:ing)? back|report(?:ing)? back|resum(?:e|ing)|look(?:ing)? again|monitor(?:ing)?|"
             r"follow(?:ing)? up)\b)|^\W*(?:now |still )?waiting (?:for|on) (?:the|it|that|this) ")
NOT_MINE = later(r"(?i)\b(?:you|your|if|unless|not|never|go[- ]ahead|yes|say|tell|confirm|approve)\b|\?")


def lines_of(text):
    return [l.strip() for l in text.split("\n") if l.strip()]


def significant(text):
    return {w for w in re.findall(r"[^\W_]{3,}", text.casefold()) if w not in COMMON}


def listed(question, open_):
    """The list holds it: most of its words stand in one open line."""
    mine = significant(question)
    return bool(mine) and any(len(mine & significant(l)) >= min(2, len(mine)) and len(mine & significant(l)) >= 0.4 * len(mine)
                              for l in open_)


def questions_file(settings):
    """The open list's name. A setting that leads out of the project, by "..", a full path or a link, is not used."""
    value = str(settings.get("questions_file") or "").strip()
    try:
        inside = bool(value) and os.path.realpath(os.path.join(lib.project(), value)).startswith(
            os.path.join(lib.project(), ""))
    except (OSError, ValueError):
        inside = False
    return value if inside else "QUESTIONS.md"


def buried(text, settings):
    """The first question to the person that stands neither in the first three lines nor in the open list, else None."""
    lines = lines_of(said_by_it(text))
    if sum(len(l.split()) for l in lines) <= 60:        # all of a short answer is its beginning
        return None
    head = "\n".join(lines[:3])[:400]
    if any(s.rstrip(" )*_").endswith("?") for s in re.split(r"(?<=[.!?])\s+|\n", head)):
        return None
    open_ = open_lines(lib.read(os.path.join(lib.project(), questions_file(settings))))
    sentences = [s for l in lines if not l.startswith("#") for s in re.split(r"(?<=[.!?])\s+", l)]
    at = 0
    body = "\n".join(lines)
    for k, one in enumerate(sentences):
        q = one.strip(" )*_")
        found = body.find(one, at)
        at = found if found >= 0 else at
        if not q.endswith("?") or not ASKS.search(q) or COURTESY.search(q) or re.match(r"(?i)\W*you asked", q):
            continue
        if k + 1 < len(sentences) and ANSWERED.search(sentences[k + 1]):
            continue
        if found + len(one) <= len(head) or listed(q, open_ + lines[:3]):
            continue
        return q[-80:]
    return None


def waits(text):
    """The sentence of the last paragraph that says the agent waits or goes on, else None."""
    paragraphs = [p for p in re.split(r"\n\s*\n", said_by_it(text).strip()) if p.strip()]
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", paragraphs[-1] if paragraphs else ""):
        one = re.sub(r"^\s*(?:[-*+#]+|\d+[.)])\s*|\*\*", "", sentence).strip()
        if WILL.search(one) and not NOT_MINE.search(one):
            return one[:80]
    return None


def answer_findings(d, text, settings):
    """At most one send-back for each turn: the one the tool itself marks, or the one we remember."""
    rules = settings.get("shape") or {}
    if not rules or not text:
        return []
    with lib.State(NAME + "-answer-" + str(d.get("session_id") or "none")) as st:
        sent, active = st.pop("sent", False), d.get("stop_hook_active")
        if active or (active is None and sent):
            return []
        out = []
        broken = shape_broken(text, rules)
        if broken:
            out.append(("shape", "this answer breaks the person's rules for its shape: %s" % "; ".join(broken), None,
                        "Send the whole answer once more in that shape."))
        q = buried(text, settings) if rules.get("question_first") is True else None
        if q:
            out.append(("question", "it asks the person something after its first lines, and the open list does not hold it",
                        q, "Put that question in the first lines, or add it under \"## Open\" in %s."
                        % questions_file(settings)))
        # nothing runs: only where the tool says what does
        if rules.get("open_work") is True and d.get("background_tasks") == [] and not d.get("session_crons"):
            w = waits(text)
            if w:
                out.append(("waiting", "nothing is running that would wake this session", w,
                            "Do the work now, or start what will wake you, or say that it has stopped and what is left."))
        if out and packs.mode(NAME) == "block":
            st["sent"] = True
    return out


def stop(d, text):
    """[(check, reason, None, what to do)]"""
    if d.get("hook_event_name") == "SubagentStop":
        return []
    settings = packs.settings(NAME)
    return answer_findings(d, text, settings) + told(d, settings) + unread(settings) + unread_headings(settings)


def unread(settings):
    """A "writers" line that keeps nothing is said, once for each set of such lines."""
    bad = [str(l) for l in written_lines(settings) if not (read_line_(l) or (None, []))[1]]
    with lib.State(NAME + "-writers") as st:
        if st.get("said") == bad:
            return []
        st["said"] = bad
    return [("writer", "these \"writers\" lines cannot be read: %s. Where the file is clear, a change to it by the file tools is "
             "stopped for every role when set to stop and a command is asked about when its name stands in it (on warn "
             "both go through with a note), else the line does nothing" % "; ".join(bad), None,
             "Tell the person: a line is \"FILE: who, who\".")] if bad else []


def unread_headings(settings):
    """A heading about open questions that is not read is named, once for each set of them."""
    if not str(settings.get("command") or "").strip():
        return []
    name = questions_file(settings)
    odd = read_list(lib.read(os.path.join(lib.project(), name)))[2]
    with lib.State(NAME + "-headings") as st:
        if st.get("said", []) == odd:
            return []
        st["said"] = odd
    return [("command", "%s has a heading that is not read, so nothing under it is sent: %s" % (name, "; ".join(odd)[:200]),
             None, 'Only the lines under "## Open" or "## Open questions" are read.')] if odd else []


def answers(line, question):
    """The line is that question with an answer written after its question mark, and asks nothing more."""
    asks = re.search(r"""\?[\s)\]*_"']*(?:\([^()]*\))?[\s*_]*$""", question)      # a note in brackets may follow
    return bool(asks) and line.startswith(question + " ") and not line.rstrip(" )*_").endswith("?")


def told(d, settings):
    """A new line in the list runs the person's command."""
    command = str(settings.get("command") or "").strip()
    if not command:
        return []
    path = os.path.join(lib.project(), questions_file(settings))
    waiting, listed_, _ = read_list(lib.read(path))
    failed = None
    if not lib.approved(command):                    # a clone or a pull brought it, or it was typed by hand
        with lib.State(NAME) as st:
            if not waiting or st.get("unapproved") == command:
                return []
            st["unapproved"] = command
        return [("command", "the door command `%s` of this project is not approved on this computer, so it did not run"
                 % command, None, "If it is yours, run in your own terminal, from the project folder: %s. The agent "
                 "leaves it to the person." % lib.approve_line())]
    with lib.State(NAME) as st:
        told = st.get("told", [])
        if listed_:       # what has left the list is forgotten: the same words put there later are a new question
            told = [t for t in told if t in waiting or any(answers(l, t) for l in waiting)]
        answered = [l for l in waiting if any(t not in waiting and answers(l, t) for t in told)]
        before = after_outside(d.get("session_id"), path)
        tries = st.get("tries", {})
        tries = tries.get("of", {}) if tries.get("command") == command else {}     # a mended command starts again
        if listed_:
            tries = {l: n for l, n in tries.items() if l in waiting}
        for line in [l for l in waiting if l not in told and l not in answered and tries.get(l, 0) < MOST][:MOST]:
            # one limit for all of them, so that the whole reply check answers in time: the rest follow next time
            left = lib.REPLY_ENDS - time.monotonic() if lib.REPLY_ENDS else 5 * MOST
            if left < 1:
                break
            try:
                argv = words(command)
                code = tell(argv, before + lib.mask(lib.shown(line)), min(5, left))
                error = "it ended with code %d" % code if code else None
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                error = type(e).__name__
            if error:                                  # not told: it is tried again at a later answer
                failed, tries[line] = error, tries.get(line, 0) + 1
            else:
                told = (told + [line])[-200:]
        st["told"], st["tries"] = told, {"command": command, "of": tries}
    return [("command", "your door command did not work (%s)" % failed, None,
             "The question is still in the list; check \"command\" for the door pack.")] if failed else []
# rulestop: whole
