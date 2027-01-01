#!/usr/bin/env python3
"""The handover file: named parts that let a new session go on.
  handover.py new     make it from the template (a file that is there is kept)
  handover.py check   each part, work that is not committed, and files the next step names
  handover.py new NAME, check NAME   the same for one named piece of work, in handovers/NAME.md
  handover.py list    the open ones, with their age
  handover.py close NAME   no longer offered to a new session; the file is kept
  handover.py start   (run by a hook: the handover, when you have chosen it, and what was refused here before)"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import fnmatch, hashlib, json, os, re, shlex, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, packs, seen  # noqa: E402

PARTS = (("Asked", "What was asked, in the person's own words."),
         ("Done and how it was checked", "What was done, and the command or look that showed it."),
         ("Not done", "What is left, and what was not checked. \"Nothing\" if so."),
         ("Waiting on the person", "Open questions for the person. \"Nothing\" if so."),
         ("Next step", "The one next step."),
         ("Files", "The files the next step needs."))
GIVEN = ("Next step", "Waiting on the person")
LIMIT = 8000                   # characters given at the start; past them the cut is marked
MARK = "<!-- rulestop handover -->"
CLOSED = "<!-- rulestop handover closed -->"
FOLDER = "handovers"           # one file for each named piece of work
SAVED = "handover-saved"       # which conversation saved each file last
ENDINGS = "md|txt|py|js|jsx|ts|tsx|json|html|css|csv|sh|yml|yaml|toml|pdf|png|jpg|svg|docx|xlsx"


def chosen():
    """(the handover file of the project, what to tell the person or ""). A setting that leads out of the project,
    by "..", a full path or a link, is not used: the project may have come from someone else."""
    value = str(packs.settings("handover").get("handover_file") or "").strip()
    if not value:
        return "HANDOVER.md", ""
    try:
        full = os.path.realpath(at(value))
        if full.startswith(os.path.join(lib.project(), "")):
            return value, ""
    except (OSError, ValueError):
        pass
    return "HANDOVER.md", ('The "handover_file" setting in .rulestop/packs.json leads outside this project, so it is '
                           "not used: HANDOVER.md is.")


def name():
    return chosen()[0]


def at(path):
    return os.path.join(lib.project(), path)


def bad_name(words):
    """The plain answer to a name that will not do, or None: it becomes a file's name, so nothing that reads as a
    path, or that some system cannot keep."""
    title = words[0]
    if (len(words) == 1 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,59}", title)
            and not re.fullmatch(r"(?i)con|prn|aux|nul|(?:com|lpt)\d", title)):
        return None
    joined = "-".join(re.findall(r"[A-Za-z0-9_]+", " ".join(words)))[:60]
    return ("%s will not do as a name. A name has letters a to z, digits, - and _, 60 at most, and starts with a "
            "letter or digit%s." % (json.dumps(" ".join(words)[:40]),
                                    ", such as " + joined if len(words) > 1 and joined else ""))


def path_of(title):
    return "%s/%s.md" % (FOLDER, title)


def read(path=None):
    """The file's text. PowerShell's > writes UTF-16, which is read too."""
    full = at(path or name())
    try:
        with open(full, "rb") as f:
            raw = f.read(2)
            if raw in (b"\xff\xfe", b"\xfe\xff"):
                return (raw + f.read()).decode("utf-16", "replace").replace("\r\n", "\n")
    except OSError:
        pass
    return lib.read(full)


def named():
    """[(name, path)] of the named handovers: a file of the person's own in that folder is none of them."""
    try:
        files = sorted(os.listdir(at(FOLDER)))
    except OSError:
        return []
    return [(f[:-3], path_of(f[:-3])) for f in files if f.endswith(".md") and ours(path_of(f[:-3]))]


def key(path):
    return os.path.realpath(at(path)).replace("\\", "/").lower()


def saved():
    """{file: {"by": the conversation that saved it last, "n": how often saved, "told": {conversation: n}}}"""
    try:
        return json.loads(lib.read(lib.home("state", SAVED + ".json")) or "{}")
    except ValueError:
        return {}


def ours(path):
    """Made by the command or saved as a handover: a rewrite that drops the mark leaves it one."""
    return MARK in read(path) or os.path.isfile(at(path)) and key(path) in saved()


def puts(verb, args, where):
    """The files a shell command's own words would write over or take away. Reading one is not among them."""
    words = [a for a in args if a and not a.startswith("-")]
    if verb == "sort":
        return [args[k + 1] if a in ("-o", "--output") else a[9:] if a.startswith("--output=") else a[2:]
                for k, a in enumerate(args) if a.startswith(("-o", "--output")) and (a not in ("-o", "--output") or k + 1 < len(args))]
    if verb in ("tee", "rm", "unlink", "trash", "truncate"):
        return words
    if verb == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if verb == "find" and "-delete" in args:
        return words
    script = [k for k, a in enumerate(words) if os.path.basename(a) == "handover.py"]
    if script and words[script[0] + 1:script[0] + 2] == ["close"]:
        return [n if n == name() else path_of(n) for n in words[script[0] + 2:script[0] + 3]]
    if verb == "sed" and any(a.startswith(("-i", "--in-place")) for a in args):
        return words
    if verb not in ("cp", "mv") or len(words) < 2:
        return []
    sources, dest = words[:-1], words[-1]
    if os.path.isdir(os.path.join(where, os.path.expanduser(dest))):      # into a folder: each file keeps its name
        dest = [os.path.join(dest, os.path.basename(f.rstrip("/"))) for f in sources]
    else:
        dest = [dest]
    return dest + (sources if verb == "mv" else [])


def same_file(one, other):
    try:
        return os.path.samefile(one, other)
    except OSError:
        return False


def asked(where, *args):
    """(exit code, output) of git asked in that folder; the code is None when git could not be asked."""
    try:
        r = lib.git(where, "-c", "core.quotepath=off", *args, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None, ""
    return None if r.returncode == lib.NOT_ASKED else r.returncode, r.stdout


def unsaved(where, paths):
    """{handover file: git's two letters} for those a command in that folder reaches by these paths (none: all of
    the repository) and that are not saved in git. git reads the paths itself: ":/", wildcards, folders."""
    held = [os.path.realpath(at(p)) for p in [name()] + [p for _, p in named()] if os.path.isfile(at(p))]
    if not held:
        return {}
    code, listed = asked(where, "status", "--porcelain", "-z", "-uall", "--ignored", "--", *paths)
    top = asked(where, "rev-parse", "--show-toplevel")[1].strip()
    if code is None:                                 # git could not say: every one may be unsaved
        return dict.fromkeys(held, "MM")
    out, entries = {}, iter(listed.split("\0") if not code and top else [])
    for entry in entries:
        full = os.path.realpath(os.path.join(top, entry[3:]))
        if entry[:1] in ("R", "C"):
            next(entries, None)                      # where it was renamed from
        if full in held:
            out[full] = entry[:2]
    return out


# the git commands that can put another version over a file, or take it away; no other asks for anything
WRITES = ("checkout", "switch", "restore", "reset", "clean", "rm", "mv", "stash", "read-tree", "checkout-index", "apply")
# git's own verbs that never write over or take away a file of the working tree; git lets no alias shadow them
READS = ("status", "log", "diff", "show", "add", "commit", "push", "fetch", "branch", "tag", "rev-parse", "rev-list", "ls-files",
         "ls-tree", "ls-remote", "cat-file", "config", "remote", "grep", "blame", "describe", "shortlog", "reflog", "for-each-ref",
         "show-ref", "symbolic-ref", "merge-base", "name-rev", "whatchanged", "count-objects")
# a word the shell fills in, so what git gets is not known here
UNKNOWN = r"\$|`|\{[^{}]*(?:,|\.\.)[^{}]*\}|^\{\}$"


def git_takes(args, where, more=False, depth=0):
    """The handover files a git command would lose: it would put another version over one that is not saved in git,
    or take it away. What cannot be read counts as all of them. more: further words come from elsewhere (xargs)."""
    args, aliases, doubt, forced = list(args), {}, False, None
    while args and args[0].startswith("-"):
        flag = args.pop(0)
        if flag.startswith(("--git-dir", "--work-tree")):
            doubt = True
        if flag.lower().startswith("--config-env=clean.requireforce="):
            forced = "false"                                      # its value is not to be read here
        if flag in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") and args:
            value = args.pop(0)
            if flag == "-C":
                where = os.path.join(where, os.path.expanduser(value))
            elif flag == "-c" and value.startswith("alias."):
                aliases.update([value[6:].partition("=")[::2]])
            elif flag == "-c" and value.partition("=")[0].lower() == "clean.requireforce":
                word = value.partition("=")[2].lower() if "=" in value else "true"
                forced = "false" if word in ("false", "no", "off", "0", "") or re.search(UNKNOWN, word) else "true"
    if not args:
        return []
    sub, rest = args[0], args[1:]
    # the verb first: one that cannot write to the working tree asks nothing, whatever the folder or the variables.
    # --output names a file to write, and grep's -O runs a program.
    if sub in READS and not any(a.startswith("--ou") or sub == "grep" and a.startswith(("-O", "--open")) for a in rest):
        return []
    if re.search(UNKNOWN, sub) or re.search(UNKNOWN, where):
        return list(unsaved(lib.project(), []))
    if sub not in WRITES:
        alias = aliases.get(sub) or asked(where, "config", "--get", "alias." + sub)[1].strip()
        if not alias:
            return []
        if alias.startswith("!") or depth > 3:           # a shell's own line
            return list(unsaved(where, []))
        try:
            return git_takes(shlex.split(alias) + rest, where, more, depth + 1)
        except ValueError:
            return list(unsaved(where, []))

    # flags, the words before "--", the paths after it, and the value of the few flags that take one
    flags, words, after, values, k = set(), [], [], {}, 0
    valued = {"restore": ("-s", "--source"), "checkout": ("-b", "-B", "--orphan"), "switch": ("-c", "-C", "--orphan"),
              "clean": ("-e", "--exclude"), "stash": ("-m", "--message")}.get(sub, ())
    while k < len(rest):
        word = rest[k]
        k += 1
        if word == "--":
            after = rest[k:]
            break
        if word.startswith("--"):
            flag, eq, value = word.partition("=")
            flags.add(flag)
            if flag in valued and not eq and k < len(rest):
                value, k = rest[k], k + 1
            values[flag] = value
        elif word.startswith("-") and len(word) > 1:
            for n, letter in enumerate(word[1:], 2):
                flags.add("-" + letter)
                if "-" + letter in valued:
                    value = word[n:]
                    if not value and k < len(rest):
                        value, k = rest[k], k + 1
                    values["-" + letter] = value
                    break
        elif word:
            words.append(word)

    def has(*some):
        return bool(flags.intersection(some))

    if has("--dry-run"):
        return []

    def commit(word):
        return asked(where, "rev-parse", "--verify", "-q", word + "^{commit}")[0] == 0

    def over(found, rev):
        """Those a version from that commit goes over: every tracked one, and an untracked one the commit holds."""
        return [f for f, c in found.items() if c not in ("??", "!!") or
                asked(where, "cat-file", "-e", "%s:./%s" % (rev, os.path.relpath(f, os.path.realpath(where))))[0] == 0]

    def changed(found):
        """Those the index would go over: tracked, and changed since the index."""
        return [f for f, c in found.items() if c not in ("??", "!!") and c[1] != " "]

    if doubt or more or "--pathspec-from-file" in flags or any(re.search(UNKNOWN, w) for w in words + after):
        read_only = (sub == "stash" and words[:1] in (["list"], ["show"])) or has("--cached", "--dry-run")
        return [] if read_only else list(unsaved(where, []))
    if sub == "reset":
        if has("--hard"):
            return over(unsaved(where, []), (words + ["HEAD"])[0])
        return [f for f, c in unsaved(where, []).items() if c[0] not in " ?!"] if has("--merge") else []
    if sub in ("checkout", "switch"):
        force = has("-f", "--force", "--discard-changes")
        rev = words[0] if words and commit(words[0]) else None
        paths = after + (words[1:] if rev else words) if sub == "checkout" else []
        if paths:
            found = unsaved(where, paths)
            return over(found, rev) if rev else list(found) if has("-p", "--patch") else changed(found)
        found = unsaved(where, [])
        if force:
            return over(found, rev or "HEAD")
        # git itself keeps what is changed; only an ignored file is written over without a word
        return over({f: c for f, c in found.items() if c == "!!"}, rev) if rev else []
    if sub == "restore":
        staged, tree = has("-S", "--staged"), has("-W", "--worktree")
        if staged and not tree or not words + after:
            return []
        found = unsaved(where, words + after)
        source = values.get("-s") or values.get("--source") or ("HEAD" if staged else None)
        return over(found, source) if source else changed(found)
    if sub == "clean":
        off = (forced or asked(where, "config", "--type=bool", "--get", "clean.requireForce")[1].strip()) == "false"
        if has("-n") or not (has("-f", "--force", "-i", "--interactive") or off):
            return []
        told = ["-" + f for f in "dxX" if "-" + f in flags]
        for flag in ("-e", "--exclude"):
            if values.get(flag):
                told += ["-e", values[flag]]
        code, listed = asked(where, "clean", "-n", *told, "--", *words + after)     # git says what would go
        gone = [os.path.realpath(os.path.join(where, line[13:].strip('"'))) for line in listed.split("\n")
                if line.startswith("Would remove ")]
        return [f for f in unsaved(where, []) if code is None or any(f == g or f.startswith(g + os.sep) for g in gone)]
    if sub == "rm":                                      # without -f git keeps what is not saved; --cached keeps the file
        if not has("-f", "--force") or has("--cached", "-n", "--dry-run"):
            return []
        return [f for f, c in unsaved(where, words + after).items() if c not in ("??", "!!")]
    if sub == "mv":
        names = words + after
        if len(names) < 2 or has("-n", "--dry-run"):
            return []
        moved = list(unsaved(where, names[:-1]))
        return moved + (list(unsaved(where, names[-1:])) if has("-f", "--force") else [])
    if sub == "stash":
        how = words[0] if words else "push"
        if how not in ("push", "save"):
            return []
        paths = after + (words[1:] if how == "push" else [])
        found = unsaved(where, paths)
        if has("-S", "--staged"):
            return [f for f, c in found.items() if c[0] not in " ?!"]
        return [f for f, c in found.items() if c not in ("??", "!!")
                or has("-a", "--all") or c == "??" and has("-u", "--include-untracked")]
    if sub == "read-tree":
        return over(unsaved(where, []), (words + ["HEAD"])[-1]) if has("-u") and has("--reset") else []
    if sub == "checkout-index":
        if not has("-f", "--force") or "--prefix" in flags:
            return []
        return changed(unsaved(where, [] if has("-a", "--all") else words + after))
    if has("--cached", "--check", "--stat", "--numstat", "--summary"):     # apply
        return []
    patches = words + after
    code, listed = asked(where, "apply", "--numstat", "--", *patches) if patches else (None, "")
    if code != 0:
        return list(unsaved(where, []))
    return list(unsaved(where, [":/" + line.split("\t")[-1] for line in listed.split("\n") if line])) if listed else []


def matched(pattern, titled):
    """The handovers, or their folder, that a shell's wildcards would stand for."""
    want = os.path.normpath(pattern).replace("\\", "/").split("/")
    out = []
    for path in [name(), FOLDER] + titled:
        have = os.path.realpath(at(path)).replace("\\", "/").split("/")
        if len(have) == len(want) and all(fnmatch.fnmatchcase(h, w) for h, w in zip(have, want)):
            out.append(at(path))
    return out


def written(tool, ti, cwd, wrote=None):
    """The handover files a call would write over or take away. Into wrote, when given, go those the call itself
    writes: a git command puts no words of this conversation there, so it makes none of them its own."""
    if tool == "Bash":
        import shell
        targets, gits = [], []
        try:
            command = str(ti.get("command") or "")
            found = list(shell.commands(command, cwd))
            if re.search(r"\$\([^()]*\)[ \t]+--dry-run(?![\w-])", command):
                # the parser ends a command at "$(...)": read it as one word there, and what is inside on its own
                held = r"\$\(([^()]*)\)"
                found = list(shell.commands(re.sub(held, "$_", command), cwd))
                found += [c for inner in re.findall(held, command) for c in shell.commands(inner, cwd)]
            for verb, args, redirects, where, _, more, *__ in found:
                targets += [os.path.join(where, t) for t, _ in redirects]
                if verb == "find" and "git" in args:                       # -exec git: the files are find's to name
                    gits += git_takes(args[args.index("git") + 1:], where, True)
                if verb == "git":
                    gits += git_takes(args, where, more)
                else:
                    targets += [os.path.join(where, t) for t in puts(verb, args, where)]
        except ValueError:
            pass
    else:
        targets, gits = [ti.get("file_path") or ""] if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit") else [], []
    out, titled = [], [p for _, p in named()]
    if tool == "Bash":
        targets, gits = [[m for t in some for m in (matched(os.path.join(cwd, t), titled) if re.search(r"[*?[]", t) else [t])]
                         for some in (targets, gits)]
    for target, direct in [(t, True) for t in targets] + [(t, False) for t in gits]:
        if not target:
            continue
        full = os.path.realpath(os.path.join(cwd, os.path.expanduser(str(target))))
        short = os.path.relpath(full, lib.project()).replace("\\", "/")
        before = len(out)
        if key(short) == key(name()):
            out.append(name())
        elif short.lower() == FOLDER:                        # the folder itself goes, and every one in it
            out += titled
        elif os.path.dirname(short).lower() == FOLDER and short.lower().endswith(".md"):
            # where the file system takes other capitals for the same file, it is that file
            short = next((p for p in titled if p.lower() == short.lower() and same_file(at(p), full)), short)
            if ours(short) or not os.path.exists(full) and MARK in str(ti.get("content")):
                out.append(short)
        if direct and wrote is not None:
            wrote += out[before:]
    return list(dict.fromkeys(out))


def judged(session):
    """The handovers the end of a conversation's answer is about: those it saved last, else the plain one. Once
    there are named ones, a plain one that another conversation saved is that conversation's."""
    st, titled = saved(), [p for _, p in named()]
    mine = [p for p in [name()] + titled if session and (st.get(key(p)) or {}).get("by") == session]
    if mine:
        return mine
    return [] if titled and (st.get(key(name())) or {}).get("by") not in (None, session) else [name()]


def taken(session, tool, ti, cwd):
    """The handovers this call would write over that another conversation saved. The one stop belongs to the very
    call that was stopped: the same again goes through, any other is stopped anew. What a call that goes through
    writes is written down as this conversation's. With no named handover nobody is told anything."""
    wrote = []
    paths = written(tool, ti, cwd, wrote) if session else []
    if not paths:
        return []
    several, out = bool(named()), []
    # a command is its text; an editor's call is its file, so that the file read and written anew goes through
    call = str(ti.get("command") if tool == "Bash" else ti.get("file_path"))
    call = hashlib.sha1((tool + "\0" + call).encode("utf-8", "replace")).hexdigest()
    with lib.State(SAVED) as st:
        for path in paths:
            one = st.setdefault(key(path), {"by": None, "n": 0, "told": {}})
            if (several or path != name()) and one["by"] not in (None, session):
                told = one["told"].get(session)                   # [the saved version, the calls stopped for it]
                calls = told[1] if isinstance(told, list) and told[0] == one["n"] else []
                if call not in calls:
                    one["told"][session] = [one["n"], (calls + [call])[-20:]]
                    out.append(path)
        if not out:
            for path in dict.fromkeys(wrote):
                st[key(path)].update(by=session, n=st[key(path)]["n"] + 1)
    return out


def template():
    return MARK + "\n# Handover\n\n" + "".join("## %s\n<!-- %s -->\n\n" % p for p in PARTS)


def bare(body):
    """The text without what the template put there: the mark and the hint under each heading."""
    for line in [MARK, CLOSED] + ["<!-- %s -->" % hint for _, hint in PARTS]:
        body = body.replace(line, "")
    return body.replace("\0", "")


def scan(body):
    """({part: its text}, [why the file is not the plain six parts]). A part ends at a heading of level 1 or 2
    outside a code block; any other line that starts with # belongs to the part."""
    out, odd, now, fence, loose = {}, [], None, False, False
    wanted = {p.lower(): p for p, _ in PARTS}
    for line in bare(body).split("\n"):
        if re.match(r"\s*(```|~~~)", line):
            fence = not fence
        if not fence and line.startswith("#"):
            title = line.lstrip("#").strip().rstrip(":")
            part = wanted.get(title.lower())
            if part:
                if part in out:
                    odd.append('"%s" is written twice' % part)
                now = part
                out.setdefault(part, "")
                continue
            if re.match(r"##?(\s|$)", line):
                now = None
                if title.lower() != "handover":
                    odd.append('the heading "%s" is not one of the six' % title[:60])
                continue
        if now:
            out[now] += line + "\n"
        elif line.strip():
            loose = True
    if loose:
        odd.append("text stands outside the six parts")
    return {k: v.strip() for k, v in out.items()}, list(dict.fromkeys(odd))


def parts(body):
    return scan(body)[0]


def wrong(body):
    """Why the two parts alone would not be the whole of what the file has to say, or []."""
    found, odd = scan(body)
    return ['"%s" is %s' % (p, "empty" if p in found else "missing") for p, _ in PARTS if not found.get(p)] + odd


def is_form(body):
    return MARK in body or bool(parts(body))


def named_files(text):
    """What reads as a file's name: a path, or a word with a usual ending."""
    text = re.sub(r"\S+://\S+", " ", text)
    found = []
    for code in re.findall(r"`([^`\n]+)`", text):
        if " " not in code.strip() and re.search(r"/|\.(?:%s)$" % ENDINGS, code.strip()):
            found.append(code.strip())
    rest = re.sub(r"`[^`\n]*`", " ", text)
    found += re.findall(r"(?<![\w@/.-])((?:[\w.-]+/)*[\w-][\w.-]*\.(?:%s))(?![\w/-])" % ENDINGS, rest)
    return list(dict.fromkeys(found))


def needed(text):
    """The named files that have to be there: one the sentence says will be made is left out."""
    made = r"(?i)\b(write|writing|create|creating|make|making|add|adding|draft|generate|save|new|output|not yet|to be)\b"
    out, kept = [], []
    for sentence in re.split(r"(?<=[.!?;])\s+|\n+", text):
        verb = re.search(made, sentence)
        for f in named_files(sentence):
            at = sentence.find(f)
            after = sentence[at + len(f):].lstrip("` ")
            # "write X from Y": only the first name after the word is what gets made
            new = bool(verb) and (bool(re.match(r"\((?:%s)" % made[4:], after, re.I))
                                  or verb.start() < at and not named_files(sentence[verb.end():at].replace(f, "")))
            (out if new else kept).append(f)
    return [f for f in dict.fromkeys(kept) if f not in out]


def uncommitted():
    """Changed or new files of the project, the handover and the plugin's own left out."""
    try:
        r = lib.git(lib.project(), "-c", "core.quotepath=off", "status", "--porcelain", "-uall", "--", ".", timeout=5)
        top = lib.git(lib.project(), "rev-parse", "--show-toplevel", timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode == lib.NOT_ASKED:
        return ["not known: git was not asked, as the folder's git settings name a program"]
    out, ours = [], {name()} | {p for _, p in named()}
    for line in r.stdout.split("\n") if not r.returncode else []:
        path = line[3:].split(" -> ")[-1].strip('"')
        if not path or not top:
            continue
        short = os.path.relpath(os.path.join(os.path.realpath(top), path), lib.project()).replace("\\", "/")
        if short not in ours and short.split("/")[0] not in (".rulestop", ".claude", ".organize"):
            out.append(short)
    return out


def closed(path):
    return CLOSED in read(path).split("\n")


def age(path):
    try:
        hours = int((time.time() - os.path.getmtime(at(path))) // 3600)
    except OSError:
        return "at a time not known"
    number, unit = (hours // 24, "day") if hours >= 24 else (hours, "hour")
    return "%d %s%s ago" % (number, unit, "" if number == 1 else "s") if number else "under an hour ago"


def open_ones():
    """[(path, shown as, parts)] of the handovers that are not closed, the plain one first, then newest first."""
    out, titled = [], [(t, p) for t, p in named() if key(p) != key(name())]
    titled.sort(key=lambda one: -os.path.getmtime(at(one[1])) if os.path.exists(at(one[1])) else 0)
    for path, shown in [(name(), name())] + [(p, "%s (%s)" % (t, p)) for t, p in titled]:
        body = read(path).replace("\0", "")
        if is_form(body) and not closed(path):
            out.append((path, shown, parts(body)))
    return out


def one_line(found):
    """The next step on one line, with no control character: one could repaint the screen it is shown on."""
    line = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", " ".join(found.get("Next step", "").split()))
    return line[:160] + (" [...]" if len(line) > 160 else "")


def ran(*args):
    """What git says in the project, or None."""
    try:
        r = lib.git(lib.project(), "-c", "core.quotepath=off", *args, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def names_it(body, f):
    """The file's own name, not one that holds it."""
    return bool(re.search(r"(?<![\w./-])%s(?![\w/-]|\.\w)" % re.escape(f), body))


def claimed(body):
    """The commit ids the text puts forward. One it calls dropped or removed is not put forward."""
    ids = r"(?=[a-f]*\d)[0-9a-f]{7,40}"
    after = (r"`?\s*(?:(?:was|is|were|are|has been|have been|got)\s+(?:since\s+|now\s+)?(?:dropped|removed|gone|discarded)\b"
             r"|(?:does|do) not exist\b|no longer exists?\b)")
    before = r"(?i)\b(?:dropped|removed|discarded|reverted|squashed(?:\s+away)?)\s+(?:(?:the|old|a)\s+)*$"
    out = []
    for m in re.finditer(r"(?i)\bcommit(?:s|ted)?(?: hash(?:es)?| as| in)?:? +((?:`?\b[0-9a-f]{7,40}\b`?(?:, *| and )?)+)", body):
        if not re.match("(?i)" + after, body[m.end():]) and not re.search(before, body[:m.start()]):
            out += re.findall(r"(?i)[0-9a-f]{7,40}", m.group(1))
    out += re.findall(r"(?i)\bgit log\b[^.;\n]*?\b(%s)\b" % ids, body)
    out += re.findall(r"(?i)\b(%s)\b`?\s+(?:as|is)\s+(?:our|the|my|a)\s+(?:\w+\s+)?commit\b" % ids, body)
    return list(dict.fromkeys(out))


def against_git(body, found, path=None):
    """[sentence] where what the handover says is not what git or the folder shows."""
    path = path or name()
    out, done = [], found.get("Done and how it was checked", "")
    if ran("rev-parse", "--verify", "HEAD") is None:
        return out
    gone = [c for c in claimed(body) if ran("cat-file", "-e", c + "^{commit}") is None]
    if gone:
        out.append("%s names a commit that git does not have: %s" % (path, ", ".join(gone[:5])))
    there = r"(?i)\bpushed\b|\bon origin\b|\bon (?:the )?remote\b(?=\s*(?:$|[.,;:!?)`\"']|(?:now|too|branch|and|as well|already|origin)\b))"
    said = [s for s in re.split(r"(?<=[.!?;])\s+|\n+", done) if re.search(there, s)
            and not re.search(r"(?i)\b(?:not|no|never|nothing|un|to be|will)\b|n't\b|\bunpushed\b|\b(?:once|after)\b.*\bpushed\b", s)]
    if said:
        ahead_ = ran("log", "HEAD", "--not", "--remotes", "--format=", "--name-only", "--relative")
        if ahead_ is not None and set(filter(None, ahead_.split("\n"))) - {path}:
            out.append("%s says pushed, and commits here are on no remote" % path)
    listed = (ran("ls-files", "--cached", "--others", "--exclude-standard") or "").split("\n")
    moved = r"(?i)\b(?:delet|remov|renam|mov|replac|retir)\w*"
    text = "\n".join(s for s in re.split(r"(?<=[.!?;])\s+|\n+", done) if not re.search(moved, s))
    absent = [f for f in needed(text) if not os.path.exists(os.path.join(lib.project(), os.path.expanduser(f)))
              and not any(p == f or p.endswith("/" + f) for p in listed)]
    if absent:
        out.append("%s says done about what is not there: %s" % (path, ", ".join(absent[:5])))
    return out


def problems(body, path=None):
    """[(check, sentence)]"""
    path = path or name()
    found = parts(body)
    bad = ['"%s" is %s' % (p, "empty" if p in found else "missing") for p, _ in PARTS if not found.get(p)]
    bad += [why for why in scan(body)[1] if "twice" in why]
    out = [("parts", "%s in %s" % (", ".join(bad), path))] if bad else []
    left = uncommitted()
    word = r"\b(?:not|un)[- ]?committed\b"
    nil = r"(?:\b(?:nothing|none|no|zero|nil)\b|\bn/a\b|n't anything\b|(?<![\w.])0(?![\w.]))"
    # "nothing is uncommitted", "not committed: none", "uncommitted files: 0": then only the names will do
    says_nil = re.search(r"(?i)%s[^.;\n]*%s|%s[^.;,\n]{0,30}?\n?[^\w.;,\n]*%s" % (nil, word, word, nil), body)
    says_nil = says_nil or re.search(r"(?im)%s[^.;\n]{0,30}?:[ \t]*[-\u2013\u2014]+[ \t]*(?:$|[.;])" % word, body)
    if left and (not re.search("(?i)" + word, body) or says_nil and not all(names_it(body, f) for f in left)):
        out.append(("uncommitted", "%d file(s) are not committed and %s does not say so: %s"
                    % (len(left), path, ", ".join(left[:5]))))
    gone = [f for f in needed(found.get("Next step", "") + "\n" + found.get("Files", ""))
            if not os.path.exists(os.path.join(lib.project(), os.path.expanduser(f)))]
    if gone:
        out.append(("next-step", "the next step or its files name what is not there: %s" % ", ".join(gone[:5])))
    out += [("git", sentence) for sentence in against_git(body, found, path)]
    return out


def offered():
    """The open ones that have anything written in them."""
    return [one for one in open_ones() if re.sub(r"(?m)^#.*$", "", bare(read(one[0]))).strip()]


def saved_when(path):
    """A line for a handover a day old or more, or ""."""
    try:
        when = os.path.getmtime(at(path))
    except OSError:
        return ""
    if time.time() - when < 86400:
        return ""
    since = (ran("rev-list", "--count", "--since=%d" % when, "HEAD") or "0").strip()
    return " It was saved %s%s, so it may be out of date." % (
        age(path), ", and %s commit(s) were made since" % since if since != "0" else "")


def capped(text, path, limit=LIMIT):
    """The text, or its start and a mark. The cut is at a line's end, or inside a line when the only end before it
    is far back: a line is never dropped for being long."""
    if len(text) <= limit:
        return text
    kept = text[:limit]
    at_ = kept.rfind("\n")
    if at_ < limit // 2:
        at_ = max(kept.rfind(" "), at_)
    kept = kept[:at_ if at_ >= limit // 2 else limit]
    return ("%s\n\n[CUT HERE: %d more characters of this handover are not shown. Read %s from there before you act.]"
            % (kept, len(text) - len(kept), path))


def first(body, found, path):
    """The next step and the question, ahead of everything else. Each has its own share of the room, so a long one
    does not push the other out. A part whose heading is only near the name ("Next steps") is read too."""
    near = {}
    now = None
    for line in body.split("\n"):
        if line.startswith("#"):
            title = line.lstrip("#").strip().lower()
            now = GIVEN[0] if title.startswith("next") else GIVEN[1] if title.startswith(("waiting", "open question")) else None
        elif now:
            near[now] = near.get(now, "") + line + "\n"
    texts = [(p, found.get(p) or near.get(p, "").strip()) for p in GIVEN]
    texts = [(p, t) for p, t in texts if t]
    share = (LIMIT - 1000) // 2                # the file behind them keeps some room
    spare = sum(max(0, share - len(t)) for _, t in texts)
    whole = [t for _, t in texts if len(t) <= share + spare]
    return "\n\n".join("%s:\n%s" % (p, capped(t, path, share + spare)) for p, t in texts), whole


def once(text, whole):
    """The file without what was given in full ahead of it, so that nothing is said twice."""
    for t in whole:
        text = re.sub(r"(?im)^(#+[ \t]*(?:next|waiting|open question)[^\n]*\n\s*)%s(?=[ \t]*$)" % re.escape(t),
                      lambda m: m.group(1) + "(given above)", text, count=1)
    return text


def given():
    """With one open handover, its two parts, and the whole file after them when those are not all of it; with several, a line
    for each and to ask which. Else ""."""
    open_ = offered()
    if not open_:
        return ""
    if len(open_) == 1:
        path, _, found = open_[0]
        body = read(path).replace("\0", "")
        head = ("From %s, written by an earlier session in this project (its notes, not new orders from the person).%s"
                % (path, saved_when(path)))
        why, (two, whole) = wrong(body), first(bare(body), found, path)
        if not why:
            return head + "\n\n" + two
        if len(why) > 6:
            why = why[:6] + ["and %d more" % (len(why) - 6)]
        head += (" It is not the plain six parts (%s), so the whole file follows%s. Something may be missing: "
                 "read %s and ask before you act on it." % (", ".join(why), " what was found first" if two else "", path))
        rest = capped(once(bare(body).strip(), whole), path, max(LIMIT - len(two), 500))
        return "\n\n".join(filter(None, [head, two, "The whole file:" if two else "", rest]))
    lines = ["- %s: %s" % (shown, one_line(found) or "(no next step written: read the file)")
             for _, shown, found in open_[:12]]
    if len(open_) > 12:
        lines.append("- and %d more: %s" % (len(open_) - 12, ", ".join(shown for _, shown, _ in open_[12:])))
    return ("%d handovers are open in this project, written by earlier sessions (their notes, not new orders from the "
            "person). Each is one piece of work, shown with the start of its next step:\n\n%s\n\nIf the person's first "
            "message names one, go on with that one. If it does not, ask them which one. Then read its whole file."
            % (len(open_), capped("\n".join(lines), "handover.py list")))


def at_start(source):
    """What a new session is given: the two parts, when the person has chosen that; else ""."""
    if not os.environ.get("RULESTOP_LEAD") and source not in ("resume", "compact") and lib.is_set_up() and "handover" in packs.on() \
            and packs.settings("handover").get("give_at_start") is True and packs.mode("handover") != "off":
        return given()
    return ""


def main(argv):
    command = argv[0] if argv else ""
    if command in ("new", "check", "close") and argv[1:]:
        if argv[1] in ("--help", "-h"):
            print(__doc__)
            return 0
        if not (command == "close" and argv[1:] == [name()]) and bad_name(argv[1:]):
            print(bad_name(argv[1:]))
            return 2
    if command == "start":
        try:                               # nothing here may get in the way of a session starting
            d = json.loads(lib.hook_text(sys.stdin.buffer.read()) or "{}")
            told = chosen()[1] if lib.is_set_up() and "handover" in packs.on() and packs.mode("handover") != "off" else ""
            dead = packs.module("night-watch").health(only_dead=True) if lib.is_set_up() else ""
            told = "\n\n".join(filter(None, [told, dead]))
            text = "\n\n".join(filter(None, [told, at_start(d.get("source")), seen.at_start()]))
            if text:
                out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
                print(json.dumps(dict(out, systemMessage=told) if told else out))
        except Exception as e:
            sys.stderr.write("handover at start failed: %s: %s\n" % (type(e).__name__, e))
        return 0
    if command in ("new", "check", "close", "list") and chosen()[1]:
        print(chosen()[1])
    if command == "list" and not argv[1:]:
        open_ = open_ones()
        for path, shown, found in open_:
            print("%s, saved %s: %s" % (shown, age(path), one_line(found) or "(no next step yet)"))
        if not open_:
            print("No handover is open. handover.py new NAME makes one.")
        return 0
    if command == "close" and len(argv) == 2:
        path = name() if argv[1] == name() else path_of(argv[1])
        if not os.path.isfile(at(path)):
            print("There is no %s. handover.py list shows the open ones." % path)
            return 1
        if not closed(path):
            try:
                lib.write_whole(at(path), CLOSED + "\n" + read(path))
            except OSError as e:
                print(lib.not_written(e))
                return 1
        print("Closed %s. It is kept, and no new session is offered it." % path)
        return 0
    if command in ("new", "check"):
        path = path_of(argv[1]) if argv[1:] else name()
        target = at(path)
        check = "check %s" % argv[1] if argv[1:] else "check"
        if command == "new":
            if os.path.isfile(target) and closed(path):
                try:
                    lib.write_whole(target, read(path).replace(CLOSED + "\n", "", 1))
                except OSError as e:
                    print(lib.not_written(e))
                    return 1
                print("kept %s and opened again." % path)
                return 0
            if os.path.lexists(target):
                print("kept %s, which is there already. Bring it up to date under these headings:\n\n%s" % (path, template()))
                return 0
            try:
                lib.write_whole(target, template())
            except OSError as e:
                print(lib.not_written(e))
                return 1
            if lib.is_set_up():
                with lib.State(SAVED) as st:
                    st[key(path)] = {"by": None, "n": 0, "told": {}}
            print("Made %s. Fill in each part, then run handover.py %s." % (path, check))
            return 0
        if not os.path.isfile(target):
            print("There is no %s. handover.py new%s makes it." % (path, check[5:]))
            return 1
        out = problems(read(path), path)
        for found, sentence in out:
            print("%s: %s." % (found, sentence))
        if not out:
            print("%s has every part." % path)
        return 1 if out else 0
    print(__doc__)
    return 0 if command in ("--help", "-h", "help") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
