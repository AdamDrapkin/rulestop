"""A check of the person's own about a file or a folder, held by every way it can be changed: the file tools,
the shell and connected tools. An entry of .rulestop/checks.json has "files" (a file or a folder in the project,
wildcards allowed) and one of:
  "never": "delete"   what is in it is not removed or emptied; it may be moved elsewhere in the project. With
                      "rows": true each of its lines is held too: a row may be added or a field of it changed
  "never": "edit"     what is in it is not changed or removed; new files may be added, and a file may be moved
                      as it is into an archive folder inside it (or the name given with --archive-to)
  "never": "rewrite"  no line that is in it is changed or removed; new lines and new files may be added (a log)
  "keep": "pattern"   no line matching the pattern is taken out or altered
A switch of branch is read from what git holds.
The shell is read by its commands: a script or program that changes a file by itself is not seen."""
import fnmatch, glob, json, os, re, subprocess
from collections import Counter

import lib, shell  # noqa: E402
from backstop import later  # noqa: E402

WRITERS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
NEVER = ("delete", "edit", "rewrite")
UNCHANGED = ("edit", "rewrite")            # what is there stays as it is
ARCHIVES = ("archive", "archived")
TAKES = r"(delete|remove|trash|unlink|purge|destroy|move|rename)"
CHANGES = r"(write|edit|create|append|update|replace|patch|insert|save|put|upload|copy|modify|overwrite)"
SENDS = r"mcp__.*(send|reply|forward|create_draft|update_draft).*"


KINDS = ("never", "keep", "no", "max_amount", "each", "names_of", "details")
WHOLE = ("max_amount", "each", "details")            # kinds that also read messages, with or without "files"
# thousands parted by a comma, a point, an apostrophe or a space, and decimals by the other sign
NUMBER = (r"(\d{1,3}(?:[,.'\u2019 \u00a0\u202f]\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d+)?)"
          r"(?:\s?(k|thousand|m|million)(?![a-z]))?")
CURRENCY = r"(?:dollars?|euros?|pounds?|francs?|rupees?|usd|eur|gbp|chf|inr|cad|aud|jpy)(?![a-z])"
# an amount of money: a currency sign or word before or after it. A bare number is not one.
AMOUNT = later(r"(?i)(?:[$\u00a3\u20ac\u00a5\u20b9\u20a9\u20bd]|(?<![a-z])(?:usd|eur|gbp|chf|inr|cad|aud|jpy))\s?%s"
                    r"|(?<![\d.,])%s\s?(?:%s|[\u20ac\u00a3\u20b9]|\$(?![\w{(]))" % (NUMBER, NUMBER, CURRENCY))


def amount_of(text):
    """The value of a figure written either way: 1,500.50 and 1.500,50 and 12 000."""
    n = re.sub(r"['\u2019 \u00a0\u202f]", "", text)
    parted = re.fullmatch(r"[1-9]\d{0,2}([.,])\d{3}(?:\1\d{3})*(?:(?!\1)[.,]\d{1,2})?", n)
    if parted:
        n = n.replace(parted.group(1), "")
    return float(n.replace(",", "."))


ADDRESS = later(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TO = ("to", "cc", "bcc", "recipient", "recipients", "email", "to_email", "address")


SUMS = (" A total passes only when the figures it adds up, each one standing in that file, are written in the same "
        "file beside it.")


def older(c):
    """One plain line for an entry of an older form that is known to stop harmless work, else None."""
    said = "%s %s" % (c.get("name"), c.get("reason"))
    start = 'Rulestop: your check "%s" also stops %%s. In .rulestop/checks.json, in place of its %%s, put %%s. '\
        'Nothing was changed.' % c.get("name")
    if "keep" in c:
        if all(re.search(r"(?i)signed|\bsent\b|\bfinal", t) for t in (c["keep"], said)):
            return start % ("a draft that only holds such a line", '"files" and "keep"',
                            '"files": "<the signed or sent document itself>", "never": "edit"')
        return None
    if is_form(c) or not any(re.fullmatch(c.get("tool") or "Bash", t) for t in ("Write", "Edit")):
        return None
    pattern, top = c.get("match") or "", lib.project()
    here = list(dict.fromkeys(f for f in re.findall(r"(?<![\w./-])((?:[\w.-]+/)+)", pattern)
                              if os.path.isdir(os.path.join(top, f))))
    words = re.sub(r"^(\(\?[a-z]+\))*", "", pattern)
    if here:                                         # the folder is in the pattern: the words are what is left
        words = re.sub(r"^(\(\?<![^)]*\))?%s(\.\*)?" % re.escape(here[0]), "", words.split("|")[0])
        flags = re.match(r"(\(\?i\))?", pattern).group(0)
        words = flags + words
    elif re.fullmatch(r"(?:\\b|\\ |[\w '-])+", words):
        words = pattern
        here = [n + "/" for n in sorted(set(re.findall(r"[\w-]+", said.lower()))) if os.path.isdir(os.path.join(top, n))]
    else:
        return None
    folder = here[0] if len(here) == 1 else "<the folder the rule is about>/"
    return start % ("a file that only names these words", '"tool" and "match"',
                    '"files": %s, "no": %s' % (json.dumps(folder), json.dumps(words)))


def to_tell(entries):
    """The lines for the older entries that have not been told yet in this project; each is told once."""
    out = []
    with lib.State("told-older") as told:
        for c in entries:
            line = older(c)
            key = json.dumps(c, sort_keys=True)
            if line and key not in told:
                told[key] = 1
                out.append(line)
    return out


def is_form(c):
    return "files" in c or any(k in c for k in KINDS)


def only_messages(c):
    return "files" not in c and any(k in c for k in WHOLE)


def mistake(c):
    """Why this entry is not a complete one, or None."""
    kinds = [k for k in KINDS if k in c]
    if len(kinds) != 1:
        return "it needs one of %s" % ", ".join('"%s"' % k for k in KINDS)
    if ("files" in c or kinds[0] not in WHOLE) and not (isinstance(c.get("files"), str) and c["files"].strip()):
        return '"files" is missing: name the file or folder'
    if "never" in c and c["never"] not in NEVER:
        return '"never" must be "delete", "edit" or "rewrite"'
    for k in ("keep", "no", "each"):
        if k in c:
            re.compile(c[k])
    if "max_amount" in c and type(c["max_amount"]) not in (int, float):
        return '"max_amount" must be a number, without quotes or commas'
    for k in ("names_of", "details"):
        if k in c and not (isinstance(c[k], str) and c[k].strip()):
            return '"%s" names no file or folder' % k
    if "rows" in c and (c.get("never") != "delete" or type(c["rows"]) is not bool):
        return '"rows" is true or false, and goes with "never": "delete"'
    if "sum" in c and ("each" not in c or type(c["sum"]) is not bool):
        return '"sum" is true or false, and goes with "each" and "stands_in"'
    if "each" in c and not (isinstance(c.get("stands_in"), str) and c["stands_in"].strip()):
        return '"stands_in" is missing: name the file that must hold what is written' 
    return None


_roots = {}
NOT_MEANT = (".git", "node_modules", ".venv", ".rulestop")     # where a bare name is not looked for


def computer(files):
    """Written with ~ or a drive letter: a path on this computer, not one counted from the project folder."""
    return files == "~" or bool(re.match(r"(~[^/\\]*|[A-Za-z]:)[/\\]", files))


def everywhere(files):
    """A pattern with no slash, or with one only at its end (folders only), means that name in every folder."""
    if not isinstance(files, str) or computer(files):
        return False
    name = files.rstrip("/\\")
    return bool(name.strip(". ")) and "/" not in name and "\\" not in name


def placed(files):
    """The one reading of "files", for every kind of check. A slash in front is the top of the project, whatever is
    on this computer. Only the project's own full folder, ~ or a drive letter name a path on the computer."""
    if computer(files):
        full = shell.drive(os.path.expanduser(files))
        return full if os.path.isabs(full) else os.sep + full     # a drive this computer has not: outside
    top = lib.project()
    if any(files == t or files.startswith(os.path.join(t, "")) for t in (top, os.path.realpath(top))):
        return files
    lead = "/\\" if os.sep == "\\" else "/"
    return (files.lstrip(lead) or ".") if files[:1] in tuple(lead) else files


def fits(c, path):
    """A pattern with wildcards and a folder in it, held to the name of the path: a new file counts as an old one.
    * stays within one folder and takes no dot name, ** takes any folders, what is in a folder that fits fits."""
    files = str(c["files"])
    if everywhere(files) or not re.search(r"[*?\[]", files):
        return False
    want = [p for p in placed(files).replace(os.sep, "/").split("/") if p not in ("", ".")]
    if os.path.isabs(placed(files)):
        want = os.path.relpath(placed(files), lib.project()).replace(os.sep, "/").split("/")
    plain = 0
    while plain < len(want) and not re.search(r"[*?\[]", want[plain]):
        plain += 1
    base = lib.same(os.path.realpath(os.path.join(lib.project(), *want[:plain])))
    full = lib.same(path)
    if not full.startswith(os.path.join(base, "")):
        return False
    have = full[len(os.path.join(base, "")):].split(os.sep)
    folder = files.endswith(("/", "\\"))

    def match(i, j):
        if i == len(want):
            return not folder or j < len(have) or os.path.isdir(path)
        if want[i] == "**":
            return match(i + 1, j) or (j < len(have) and not have[j].startswith(".") and match(i, j + 1))
        return (j < len(have) and (want[i].startswith(".") or not have[j].startswith("."))
                and fnmatch.fnmatchcase(have[j], lib.same(want[i])) and match(i + 1, j + 1))
    return match(plain, 0)


def named(c, path):
    """The path is one an "everywhere" entry names: it, or a folder it is in, has that name."""
    top, path = lib.same(os.path.realpath(lib.project())), lib.same(path)
    if not path.startswith(os.path.join(top, "")):
        return False
    parts = path[len(top):].strip(os.sep).split(os.sep)
    if any(p in NOT_MEANT for p in parts):
        return False
    want = lib.same(c["files"].rstrip("/\\"))
    if c["files"] != c["files"].rstrip("/\\") and not os.path.isdir(path):
        parts = parts[:-1]                           # folders only, and this last name is none
    return any(fnmatch.fnmatchcase(p, want) for p in parts)


def found(c):
    """Every file and folder there with a name the entry gives."""
    out = []
    for base, dirs, files in os.walk(lib.project()):
        dirs[:] = [d for d in dirs if d not in NOT_MEANT]
        there = dirs if c["files"] != c["files"].rstrip("/\\") else dirs + files
        hit = [n for n in there if fnmatch.fnmatchcase(lib.same(n), lib.same(c["files"].rstrip("/\\")))]
        out += [os.path.join(base, n) for n in hit]
        dirs[:] = [d for d in dirs if d not in hit]
    return out


def roots(c):
    full = os.path.join(lib.project(), placed(c["files"]).rstrip("/\\") or ".")
    if full not in _roots:                       # asked again for every file a command names
        there = glob.glob(full, recursive=True)       # ** is any depth, as fits() reads it
        if everywhere(c["files"]):
            there = found(c) or [full]
        _roots[full] = [lib.truecase(os.path.realpath(p)) for p in (there or [full])]
        if c.get("never") == "delete":
            _roots[full] += followed(c)
    return _roots[full]


def followed(c):
    """Where earlier moves took files of this entry: "never delete" goes with the file."""
    try:
        with open(lib.home("state", "followed.json"), encoding="utf-8") as f:
            return [str(p) for p in json.load(f).get(c["files"], [])]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def follow(c, places):
    fresh = [p for p in places if not touches(c, p)]
    if c.get("never") != "delete" or not fresh:
        return
    with lib.State("followed") as st:
        st[c["files"]] = list(dict.fromkeys(st.get(c["files"], []) + fresh))[-200:]
    _roots.clear()


def touches(c, path):
    """The path is one the entry is about."""
    if everywhere(c["files"]) and named(c, path):    # a new one too, in any folder
        return True
    return fits(c, path) or any(shell.under(path, r) for r in roots(c))


def files_in(c, path):
    """The files of the entry that taking `path` away would take: itself, or those of the entry inside it."""
    out = []
    for root in roots(c):
        top = path if shell.under(path, root) else root if shell.under(root, path) else None
        if top is None:
            continue
        if os.path.isfile(top):
            out.append(top)
        for folder, _, names in os.walk(top):
            out += [os.path.join(folder, n) for n in names]
            if len(out) > 500:
                break
    return out


def kept_lines(c, text):
    return Counter(line.strip() for line in text.split("\n") if re.search(c["keep"], line))


def holds_kept(c, path):
    return any(kept_lines(c, lib.read(f)) for f in files_in(c, path))


def struck(c, text):
    """Where the entry's own advice is to strike a line through, a struck line with its words kept still counts."""
    if not re.search(r"(?i)\bstri(?:k|ck)\w*\b.{0,40}\bthrough\b|~~", "%s %s" % (c.get("fix"), c.get("reason"))):
        return text
    out = []
    for line in text.split("\n"):
        if "~~" in line:                             # its words, and the part inside the marks without a note after it
            out += list(dict.fromkeys([line.replace("~~", ""), re.sub(r"~~(.+?)~~.*$", r"\1", line)]))
        else:
            out.append(line)
    return "\n".join(out)


def loses(c, old, new):
    return bool(kept_lines(c, struck(c, old)) - kept_lines(c, struck(c, new)))


def lines(text):
    return [line.rstrip() for line in text.split("\n") if line.strip()]


def rewrites(old, new):
    """True when a line of the old text is not in the new one as it was, in its order."""
    left = iter(lines(new))
    return not all(line in left for line in lines(old))


def fields(line, parted):
    return [w.strip() for w in re.split(r"[,;|\t]" if parted else r"\s+|[,;|]", line) if w.strip()]


def same_row(old, new):
    """True when the new line is the old row with something of it changed or added: more than half of its fields
    (its words, when it is not parted into fields) are kept, or of two the one that is not a date or a number."""
    parted = len(fields(old, True)) > 1
    was, now = Counter(fields(old, parted)), Counter(fields(new, parted))
    kept, total = was & now, sum(was.values())
    held = sum(kept.values())
    return held * 2 > total or (total == 2 and held == 1 and not re.fullmatch(r"[\d\s./:-]+", next(iter(kept))))


def drops_row(old, new):
    """True when a line of the old text has gone: it is not there, and no new line is that row changed."""
    was, now = Counter(map(str.strip, lines(old))), Counter(map(str.strip, lines(new)))
    fresh = list((now - was).elements())
    for gone in (was - now).elements():
        found = next((n for n in fresh if same_row(gone, n)), None)
        if found is None:
            return True
        fresh.remove(found)
    return False


def file_tool(c, d, ti, tool):
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    path = shell.abspath(path, d["cwd"]) if path else ""
    if not path or not touches(c, path) or not os.path.isfile(path):     # a new file takes nothing away
        return False
    old = lib.read(path)
    if tool == "NotebookEdit":
        return c.get("never") in UNCHANGED or (c.get("rows") and bool(old.strip())) or (
            "keep" in c and holds_kept(c, path))
    if tool == "Write":
        new, pairs = str(ti.get("content") or ""), []
    else:
        new, pairs = old, []
        for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
            o, n = e.get("old_string") or "", e.get("new_string") or ""
            pairs.append((o, n))
            new = new.replace(o, n, -1 if e.get("replace_all") else 1) if o else new + n
    if c.get("never") == "edit":
        return new != old or any(o != n for o, n in pairs)
    if c.get("never") == "rewrite":
        return rewrites(struck(c, old), struck(c, new)) or any(      # a line struck through keeps its words
            o not in old and rewrites(struck(c, o), struck(c, n)) for o, n in pairs)
    if c.get("rows"):
        return drops_row(old, new) or any(o not in old and drops_row(o, n) for o, n in pairs)
    if c.get("never") == "delete":
        return bool(old.strip()) and not new.strip()
    # the pieces too, for an edit whose old words are not in the file just as they were given
    return loses(c, old, new) or any(o not in old and loses(c, o, n) for o, n in pairs)


def archive_names():
    """The usual names, and the one the person gave Safety with --archive-to: its messages name that one."""
    import packs
    own = str(packs.settings("safety").get("archive_to") or "").replace("\\", "/").rstrip("/").split("/")[-1]
    return set(ARCHIVES) | ({own.lower()} if own else set())


def archived(c, path, final):
    """A move into an archive folder inside the guarded folder, over nothing: the file stays as it was."""
    for root in roots(c):
        if not (shell.under(path, root) and shell.under(final, root)) or os.path.isfile(final):
            continue
        old, new = (os.path.relpath(p, root).replace("\\", "/").lower().split("/") for p in (path, final))
        names = archive_names()
        if set(new) & names and not set(old) & names:
            return True
    return False


def said(cmd, cwd):
    """(the folders the command makes, what its mv commands write of their own, a clean or stash that sweeps)."""
    made, own, sweeps = set(), Counter(), False
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return made, own, sweeps
    for verb, args, _, where, *_ in found:
        if verb == "mkdir":
            made.update(map(lib.same, shell.paths(args, where)))
        elif verb == "mv":
            into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
            all_of = shell.paths([a for a in args if a != into], where)
            sources, dest = (all_of, shell.abspath(into, where)) if into else (all_of[:-1], all_of[-1] if all_of else None)
            own.update(lib.same(shell.destination(s, dest)) for s in sources if dest)
        elif verb == "git":
            sub, rest = shell.git_parts(args)
            flags = "".join(a[1:] for a in rest if re.match(r"-[A-Za-z]+$", a)) + " ".join(rest)
            sweeps = sweeps or (sub == "clean" and "f" in flags and "n" not in flags) or (
                sub == "stash" and bool({"-u", "-a", "--all", "--include-untracked"} & set(rest)))
    return made, own, sweeps


def lands(path, dest, made):
    """Where a move may put the file: in the folder, or under the new name. Both when it cannot be told."""
    inside = os.path.join(dest, os.path.basename(path.rstrip(os.sep)))
    if os.path.isdir(dest) or lib.same(dest) in made:
        return [inside]
    return [dest] if os.path.isfile(dest) else [dest, inside]


def came_from(moved, how, path):
    """The first place of a file this command has moved, when this step reaches it where it now lies."""
    path = lib.same(path)
    for now, was in moved.items():
        if path == now or fnmatch.fnmatch(now, path) or (how in ("removes", "moves") and shell.under(now, path)):
            return was
    return None


def moved_then(c, d, cmd, keeps):
    """For Safety's archive-first: True when a file that `keeps` counts is moved into an archive folder and the
    same command then changes, empties or removes it there. The move alone is not stopped."""
    return shell_way(dict(c, never="edit"), d, cmd, keeps)


def into_archive(finals):
    names = archive_names()
    return [f for f in finals if shell.under(f, lib.project())
            and {p.lower() for p in os.path.relpath(f, lib.project()).split(os.sep)[:-1]} & names]


def overwritten(c, source, final, gone):
    """A move that would put one file over a kept one that holds something."""
    return lib.same(final) != lib.same(source) and lib.same(final) not in gone and touches(c, final) \
        and os.path.isfile(final) and os.path.getsize(final) > 0


def remote_named(cmd, cwd):
    """("wipes", file, None) for each file that "curl -O" writes over: it takes the name from the address, so no
    word of the command names the file. wget keeps what is there and writes beside it."""
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return []
    out = []
    for verb, args, _, where, *_ in found:
        if verb != "curl":
            continue
        # in "-sLO" the O counts; in "-XPOST" it is part of the value of -X
        if not any(a in ("--remote-name", "--remote-name-all") or re.match(r"-[^-XHdouAbcCeEFKmPQrtTUwxyYz]*O", a)
                   for a in args):
            continue
        into = (shell.flag_values(args, "", "--output-dir") or [""])[-1]
        folder = shell.abspath(into, where or cwd) if into else where or cwd
        for a in args:
            name = re.split(r"[?#]", a.split("://", 1)[1])[0].rstrip("/").split("/")[1:] if "://" in a else []
            if name and os.path.isfile(os.path.join(folder, name[-1])):
                out.append(("wipes", os.path.join(folder, name[-1]), None))
    return out


_unanswered = set()                        # (folder, command) git did not answer on: waited for once, not per entry


def switched(c, d, cmd):
    """would_switch(). A git that hangs has not said that nothing kept is lost: then it is refused while there is
    something of the entry's to lose."""
    try:
        if (d["cwd"], cmd) not in _unanswered:
            return would_switch(c, d, cmd)
    except subprocess.TimeoutExpired:
        _unanswered.add((d["cwd"], cmd))
    held = any(holds_kept(c, r) if "keep" in c else files_in(c, r) for r in roots(c))
    said = "rulestop: git did not answer in time, so what this switch of branch would change is not known."
    if held and said not in lib.SAID:
        lib.SAID.append(said)
    return held


def would_switch(c, d, cmd):
    """True when a plain "git switch" or "git checkout" of a branch would take away a kept file, or put other
    committed content in its place that the entry does not let a file tool write."""
    try:
        found = list(shell.commands(cmd, d["cwd"]))
    except ValueError:
        return False
    for verb, args, _, where, *_ in found:
        if verb != "git":
            continue
        sub, rest = shell.git_parts(args)
        if sub not in ("switch", "checkout") or {"--", "--orphan", "--help", "-h"} & set(rest):
            continue
        new = bool({"-b", "-B", "-c", "-C", "--create", "--force-create"} & set(rest))
        words = ["@{-1}" if a == "-" else a for a in rest if a == "-" or not a.startswith("-")]
        words = words[1:] if new else words          # a new branch changes files only from another start point
        if len(words) != 1:                          # with paths named, the change is read from those
            continue
        where = shell.git_where(args, where or d["cwd"])

        def git(*line):
            r = subprocess.run(["git", "-C", where] + list(line), capture_output=True, timeout=4)
            return r.returncode, r.stdout.decode("utf-8", "replace")
        to = words[0]
        if git("rev-parse", "-q", "--verify", to + "^{commit}")[0]:
            far = git("for-each-ref", "--format=%(refname)", "refs/remotes/*/" + to)[1].split()
            if not far:
                continue
            to = far[0]
        code, out = git("diff", "--name-only", "--no-renames", "-z", "HEAD", to)
        top = git("rev-parse", "--show-toplevel")[1].strip()
        for name in [] if code else filter(None, out.split("\0")):
            path = lib.truecase(os.path.realpath(os.path.join(top, name)))
            if not os.path.isfile(path) or not touches(c, path):
                continue
            code, then = git("show", "%s:%s" % (to, name))
            if code:                                 # not on that branch: the switch takes it away
                if "never" in c or holds_kept(c, path):
                    return True
            elif file_tool(c, d, {"file_path": path, "content": then}, "Write"):
                return True
    return False


def shell_way(c, d, cmd, keeps=None):
    """With `keeps`, only what follows a move into an archive is judged."""
    made, own, sweeps = said(cmd, d["cwd"])
    moved, put_there, gone = {}, set(), set()         # where this command put a file -> where it was; wrote; took away
    kept_at = []
    if not keeps and switched(c, d, cmd):
        return True
    for how, path, dest in list(shell.changes(cmd, d["cwd"])) + remote_named(cmd, d["cwd"]):
        if how == "unread":                          # a command or a program that cannot be read, naming it
            name = os.path.basename(c["files"].rstrip("/\\"))
            text = path.casefold() if lib.folds() else path
            if (name and not keeps and lib.same(name) in text) or any(os.path.basename(p) in text for p in moved):
                return True
            continue
        at = lib.same(path)
        if how in ("writes", "wipes") and own[at] and (at in moved or any(os.path.dirname(p) == at for p in moved)):
            own[at] -= 1                           # the move's own writing of that file
            continue
        if how in ("writes", "wipes", "adds"):
            put_there.add(at)
        was = came_from(moved, how, path)
        if was:
            if c.get("never") == "edit" or (c.get("never") == "rewrite" and how != "adds"):
                return True
            if how == "adds":
                continue
            if how != "moves":
                return True if "never" in c else holds_kept(c, was)
            path = was
        found = files_in(c, path)
        if not found:
            continue
        if keeps:
            if how == "moves" and dest and keeps(path):
                finals = into_archive(lands(path, shell.destination(path, dest), made))
                if any(lib.same(f) in moved or lib.same(f) in put_there for f in finals):
                    return True                      # onto what this command has just put there
                moved.update((lib.same(f), path) for f in finals if not os.path.isfile(f))
            continue
        if how == "moves":
            finals = lands(path, shell.destination(path, dest), made) if dest else []
            inside = dest and dest != os.devnull and shell.under(dest, lib.project())
            if c.get("never") in UNCHANGED:
                if finals and not any(lib.same(f) in moved or lib.same(f) in put_there for f in finals) and all(
                        archived(c, path, f) for f in finals[-1:]):
                    moved.update((lib.same(f), path) for f in finals)
                    continue
                return True
            if inside:                               # moved elsewhere in the project it is still there
                if "never" in c and any(overwritten(c, path, f, gone) for f in finals):
                    return True
                kept_at += finals
                gone.add(at)
                moved.update((lib.same(f), path) for f in finals)
                continue
            return True if "never" in c else holds_kept(c, path)
        if c.get("never") == "edit" or (c.get("never") == "rewrite" and how != "adds"):
            return True
        if how == "adds":
            continue
        if how == "removes":
            return True if "never" in c else holds_kept(c, path)
        if c.get("rows") and at not in gone and any(os.path.isfile(f) and os.path.getsize(f) for f in found):
            return True                              # written over by a command: which rows stay is not known
        if how == "wipes" and "never" in c and at not in gone and any(
                os.path.isfile(f) and os.path.getsize(f) for f in found):
            return True
        if "keep" in c and holds_kept(c, path):      # written over by a command: what it writes is not known
            return True
    if sweeps and moved:
        return True
    if not keeps:
        follow(c, kept_at)
    return False


def connected(c, d, ti, tool):
    last = tool.split("__")[-1]
    takes, changes = re.search(TAKES, last, re.I), re.search(CHANGES, last, re.I)
    copies = re.search("copy", last, re.I)
    if not takes and not changes:
        return False
    named = [(str(k).lower(), shell.abspath(v, d["cwd"])) for k, v in shell.strings(ti)
             if 0 < len(v) < 500 and "\n" not in v]
    dest = next((p for k, p in named if k in shell.INTO), None)
    moves = re.search(r"(move|rename)", last, re.I)
    for key, path in named:
        if moves and key in shell.INTO:
            continue
        if copies and not takes and dest and key not in shell.INTO:      # what is copied from stays as it is
            continue
        found = files_in(c, path) if takes else [path] if touches(c, path) and os.path.isfile(path) else []
        if not found:
            continue
        if moves and dest and shell.under(dest, lib.project()) and c.get("never") not in UNCHANGED:
            follow(c, [shell.destination(path, dest)])
            continue
        if moves and dest and c.get("never") in UNCHANGED and archived(c, path, shell.destination(path, dest)):
            continue
        if c.get("never") == "edit":
            return True
        if c.get("never") == "rewrite":
            if re.search("append", last, re.I):
                continue
            content = ti.get("content")
            if takes or not isinstance(content, str) or rewrites(lib.read(path), content):
                return True
            continue
        if c.get("never") == "delete":
            content = ti.get("content")
            emptied = isinstance(content, str) and not content.strip() and os.path.getsize(path) \
                and not re.search("append", last, re.I)
            if takes or emptied or c.get("rows") and not re.search("append", last, re.I) and (
                    not isinstance(content, str) or drops_row(lib.read(path), content)):
                return True
            continue
        content = ti.get("content")
        if takes or not isinstance(content, str):
            if holds_kept(c, path):
                return True
        elif loses(c, lib.read(path), content):
            return True
    return False


# ---------- what is put there ----------
def apart(value, out):
    """The texts of a connected tool's input, the paths it names left out."""
    return "\n".join(v for _, v in shell.strings(value) if v not in out)


def put_by_shell(c, d, cmd):
    """(path, the text the command shows for it) for each file of the entry a command writes. The text is the
    command's own words, with the files it copies, moves or joins. A program that writes unseen is left out."""
    found = [p for how, p, dest in shell.changes(cmd, d["cwd"]) if how in ("writes", "wipes", "adds") and touches(c, p)]
    if not found:
        return []
    texts = []
    try:
        for verb, args, _, where, here, *_ in shell.commands(cmd, d["cwd"]):
            if verb in ("echo", "printf", "tee", "cat"):
                texts += args + [here]
            if verb in ("cp", "mv", "cat", "install", "rsync"):
                texts += [lib.read(p) for p in shell.paths(args, where) if os.path.isfile(p) and not touches(c, p)]
    except ValueError:
        texts = [cmd]
    return [(found[0], "", "\n".join(texts))] + [x for x in sed_made(c, d, cmd) if "no" in c]


def sed_made(c, d, cmd):
    """(path, before, after) for each file "sed -i" changes by plain s commands, so that a word made by the edit
    is seen."""
    out = []
    try:
        for verb, args, _, where, *_ in shell.commands(cmd, d["cwd"]):
            if verb != "sed" or not any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in args):
                continue
            rules = [m for a in args for m in [re.fullmatch(r"s([/|#,:])((?:\\.|(?!\1).)*)\1((?:\\.|(?!\1).)*)\1([gI0-9]*)", a)] if m]
            for path in shell.paths(args, where) if rules else []:
                if os.path.isfile(path) and touches(c, path) and os.path.getsize(path) < 200000:
                    old = new = lib.read(path)
                    for m in rules:
                        put_in = m.group(3).replace("\\", "\\\\").replace("&", "\\g<0>")
                        new = "\n".join(re.sub(m.group(2), put_in, line, count=0 if "g" in m.group(4) else 1)
                                        for line in new.split("\n"))
                    out.append((path, old, new))
    except (ValueError, re.error):
        pass
    return out


def put(c, d, ti, tool):
    """[(path or None for a message, the text before, the text after)] of what this action puts in place."""
    files = "files" in c
    if tool in WRITERS:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        path = shell.abspath(path, d["cwd"]) if path else ""
        if not files or not path or not touches(c, path):
            return []
        if tool == "Write":
            return [(path, lib.read(path), str(ti.get("content") or ""))]
        if (c.get("sum") or "no" in c) and tool != "NotebookEdit":       # the file as it will be      # a total is judged with the figures around it
            old = new = lib.read(path)
            for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
                o, n = e.get("old_string") or "", e.get("new_string") or ""
                new = new.replace(o, n, -1 if e.get("replace_all") else 1) if o else new + n
            return [(path, old, new)]
        if tool == "NotebookEdit":
            return [(path, "", str(ti.get("new_source") or ""))]
        return [(path, e.get("old_string") or "", e.get("new_string") or "")
                for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []]
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        return put_by_shell(c, d, cmd) if files else []
    if not tool.startswith("mcp__"):
        return []
    last = tool.split("__")[-1]
    if files and re.search(CHANGES, last, re.I):
        named = {v: shell.abspath(v, d["cwd"]) for _, v in shell.strings(ti) if 0 < len(v) < 500 and "\n" not in v}
        inside = [v for v, p in named.items() if touches(c, p)]
        if inside:
            return [(named[inside[0]], "", apart(ti, inside))]
    if files and "each" in c and "tool" not in c:        # a rule for that folder, not for every message
        return []
    if re.fullmatch(c.get("tool") or SENDS, tool) and ("tool" in c or set(c) & set(WHOLE)):
        return [(None, "", apart(ti, []))]
    return []


def bad(c, path, text):
    """What in this text the entry is against."""
    if "no" in c:
        return [m.group(0) for m in re.finditer(c["no"], text)]
    if "max_amount" in c:
        out = []
        for m in AMOUNT.finditer(text):
            number, size = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            value = amount_of(number) * {"k": 1e3, "t": 1e3, "m": 1e6}.get((size or " ")[0].lower(), 1)
            if value > c["max_amount"]:
                out.append(value)
        return out
    if "each" in c:
        return unfounded(c, text)
    if "names_of" in c:
        folder = os.path.realpath(os.path.join(lib.project(), c["names_of"]))
        own = os.path.relpath(path, folder).replace("\\", "/").split("/")[0] if path and shell.under(path, folder) else ""
        try:
            entries = os.listdir(folder)
        except OSError:
            return []
        folders = [n for n in entries if not n.startswith(".") and os.path.isdir(os.path.join(folder, n))]
        if folders:                                  # a folder each: a file beside them is for all of them
            if own and os.path.dirname(os.path.realpath(path)) == folder:
                return []
            entries = folders
        names = {n: re.sub(r"[-_]+", " ", os.path.splitext(n)[0]).strip() for n in entries if not n.startswith(".")}
        mine = names.get(own, "").lower()
        return [v.lower() for v in names.values() if len(v) > 2 and v.lower() != mine
                and re.search(r"(?i)(?<![a-z0-9])%s(?![a-z0-9])" % r"[ _-]+".join(map(re.escape, v.split())), text)]
    return []


def plain(text):
    return re.sub(r"(?<=\d),(?=\d{3})", "", text).lower()


MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
         r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)(?![a-z])\.?")
DATES = later(r"(?i)(?<![\w.])(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}([./-])\d{1,2}\1\d{2,4}|"
                   r"\d{1,2}(?:st|nd|rd|th)?\s+%s(?:\s+\d{4})?|%s\s+\d{1,2}(?:st|nd|rd|th)?(?![\d])(?:,?\s+\d{4})?)(?![\w]|\.\d)"
                   % (MONTH, MONTH))
# a document's own number: after "no.", "number", "#" or "ref", or after the document's word where it stands alone in
# a heading or has a year's slash ("act 117/2026")
PAPER = r"(?:invoice|estimate|bill|quote|receipt|act|work order|order|job)"
NUMBERED = later(r"(?im)(?:(?<![a-z])(?:no\.|n[\u00ba\u00b0]|number|num\.|ref(?:erence)?\b\.?)|(?<![#\w])#(?=\d))"
                      r"\s*[:#]?\s*\d+(?:[/-]\d+)*|(?<![a-z])%s\s+\d+/\d+|^[\s#*]*%s\s+\d+(?:-\d+)*(?=[\s*]*$)"
                      r"|^[\s#*]*%s\s+\d+(?=\s*:)" % (PAPER, PAPER, PAPER))
QUANTITY = r"(\d+(?:\.\d+)?)"
# "12 x 45", "3 hours at 60", "12 @ 45"
TIMES = later(r"(?<![\w.])%s\s*(?:[a-z]+\s+)?(?:x(?![a-z])|[\u00d7*@]|\bat(?![a-z]))\s*(?:[$\u00a3\u20ac]\s?)?%s(?![\w]|\.\d)"
                   % (QUANTITY, QUANTITY))
ALONE = later(r"(?<![\w.])\d+(?:\.\d+)?(?![\w]|\.\d)")


def products(line, stands):
    """The figures of a line that a quantity times a rate accounts for, the rate standing in the file and both written
    on that line with their total: (quantity, rate, total)."""
    from decimal import Decimal    # here: slow to load, and most checks add nothing up
    found = [(m.group(1), m.group(2)) for m in TIMES.finditer(line)]
    cells = [x.strip(" $\u00a3\u20ac") for x in re.split(r"[|\t]", line)]
    numbers = [x for x in cells if ALONE.fullmatch(x)]
    if len(numbers) > 2:                             # a row of a table: the last three figures of it
        found.append((numbers[-3], numbers[-2]))
    for q, r in found:
        total = Decimal(q) * Decimal(r)
        said = [x for x in ALONE.findall(line) if Decimal(x) == total]
        if said and stands(r):
            return {q, r, said[-1]}, said[-1]
    return set(), None


def unfounded(c, text):
    """The figures of the text that stand neither in the entry's file nor follow from what does."""
    out, standing, totals = [], [], []
    for line in (text.split("\n") if "\n" not in c["each"] else [text]):
        found, stands, _ = figures(c, line)
        made, total = products(plain(line), stands)
        if total:
            totals.append(total)
        standing += [x for x in found if x and x not in made and stands(x)]
        out += [x for x in found if x and x not in made and not stands(x)]
    if not c.get("sum"):
        return out
    stands = figures(c, "")[1]
    return [x for x in out if x not in totals and not added_up(x, standing + totals)
            and not written_out(x, text, lambda y: stands(y) or y in totals)]


def figures(c, text):
    """(the figures of the text, whether one stands in the entry's file, that file's words)"""
    held = plain(lib.read(os.path.join(lib.project(), c["stands_in"])))
    text = NUMBERED.sub(" ", DATES.sub(" ", text))     # a date or the paper's own number is no figure
    found = [plain((m.group(1) if m.groups() else m.group(0)) or "").rstrip(".,;:").lstrip("$\u00a3\u20ac")
             for m in re.finditer(c["each"], text)]
    return found, lambda x: re.search(r"(?<![\w.])%s(?!\w|\.\d)" % re.escape(x), held), held


def unsure(c, d, ti, tool):
    """True when all that a sum entry is against are totals with no figure beside them that the file's figures
    could make: such a total cannot be told from a right one."""
    if not c.get("sum"):
        return False
    new = []
    for path, before, after in put(c, d, ti, tool):
        for x in Counter(bad(c, path, after)) - Counter(bad(c, path, before)):
            found, stands, held = figures(c, after)
            lines = [line for line in plain(after).split("\n") if x in line]
            if any(y and stands(y) for y in found) or not all(re.search(r"total|\bsum\b|balance|amount due", l) for l in lines) \
                    or not can_make(x, held):
                return False
            new.append(x)
    return bool(new)


def can_make(total, held):
    """True when two or more of the figures in these words add up to it."""
    from decimal import Decimal    # here: slow to load, and most checks add nothing up
    try:
        goal, sums = Decimal(total), {}                  # sum -> the most figures that make it
        for n in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w]|\.\d)", held)[:200]:
            v = Decimal(n)
            for s, k in [(Decimal(0), 0)] + list(sums.items()):
                if 0 < v and s + v <= goal:
                    sums[s + v] = max(sums.get(s + v, 0), k + 1)
            if len(sums) > 20000:
                break
        return sums.get(goal, 0) > 1
    except ArithmeticError:
        return False


def added_up(total, parts):
    """True when the figure is what the figures beside it that stand in the file add up to, two or more, all of
    them: with any few of them a wrong total would pass."""
    from decimal import Decimal    # here: slow to load, and most checks add nothing up
    try:
        return len(parts) > 1 and sum(map(Decimal, parts)) == Decimal(total)
    except ArithmeticError:
        return False


PART = r"(?:[$\u00a3\u20ac]\s?)?\d+(?:\.\d+)?"
CHAIN = later(r"(?<![\w.])%s(?:\s*\+\s*%s)+(?![\w]|\.\d)" % (PART, PART))


def written_out(total, text, stands):
    """True when a line holds the figure and, beside it, the sum that makes it, each part standing in the file:
    "Total 1850 + 320 = 2170". A sum inside a longer reckoning (with x, -, /) is not read."""
    from decimal import Decimal    # here: slow to load, and most checks add nothing up
    for line in plain(text).split("\n"):
        for m in CHAIN.finditer(line):
            if re.search(r"(?:[*/\u00d7-]|\bx)\s*$", line[:m.start()]) or re.match(r"\s*(?:[*/\u00d7-]|x\b)", line[m.end():]):
                continue
            parts = re.findall(r"\d+(?:\.\d+)?", m.group(0))
            rest = line[:m.start()] + " " + line[m.end():]
            if all(map(stands, parts)) and sum(map(Decimal, parts)) == Decimal(total) and re.search(
                    r"(?<![\w.])%s(?!\w|\.\d)" % re.escape(total), rest):
                return True
    return False


def people(c):
    """[(addresses, the names and details)] of the person's file: one person a line, details set off by | or ;"""
    out = []
    for line in lib.read(os.path.join(lib.project(), c["details"])).split("\n"):
        found = [a.lower() for a in ADDRESS.findall(line)]
        if found and not line.lstrip().startswith("#"):
            words = [w.strip(" <>,:\t") for w in re.split(r"[|;]|\s,|,\s|<[^>]*>", ADDRESS.sub("", line))]
            out.append((found, [w.lower() for w in words if len(w) > 2]))
    return out


def astray(c, d, ti, tool):
    """A message that holds a person's name or detail and goes to another address."""
    if not re.fullmatch(c.get("tool") or SENDS, tool):
        return False
    pairs = shell.strings(ti)
    going = {a.lower() for k, v in pairs if str(k).lower() in TO for a in ADDRESS.findall(v)}
    text = " ".join(" ".join(v for k, v in pairs if str(k).lower() not in TO).lower().split())
    return any(going - set(addresses) and any(re.search(r"(?<!\w)%s(?!\w)" % re.escape(w), text) for w in words)
               for addresses, words in people(c))


def brings(c, d, ti, tool):
    """True when something new of what the entry is against would be put in place."""
    return any(Counter(bad(c, path, after)) - Counter(bad(c, path, before)) for path, before, after in put(c, d, ti, tool))


def hits(c, d, ti, tool):
    if "details" in c:
        return tool.startswith("mcp__") and astray(c, d, ti, tool)
    if "never" not in c and "keep" not in c:
        return brings(c, d, ti, tool) or bool(tool == "Bash" and d.get("powershell") and brings(
            c, d, dict(ti, command=shell.ps_as_bash(str(ti.get("command") or ""))), tool))
    if tool in WRITERS:
        return file_tool(c, d, ti, tool)
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        return shell_way(c, d, cmd) or bool(d.get("powershell") and shell_way(c, d, shell.ps_as_bash(cmd)))
    return tool.startswith("mcp__") and connected(c, d, ti, tool)
# rulestop: whole
