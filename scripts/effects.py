"""What one command does to files, told by the effect and not by the program's name: the ones it takes away, the ones
it leaves with nothing of theirs, and the ones it puts other content in."""
import os, re

# programs that replace a file by another form of it: the file named is gone afterwards unless they are told to keep it
PACKERS = ("gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "lzma", "unlzma", "compress", "uncompress", "pigz",
           "unpigz", "pbzip2", "lbzip2", "pixz", "lzip")
KEEP_ON_ASK = ("zstd", "unzstd", "brotli", "lz4", "bzip3")          # these keep the file unless told to remove it
KEEPS = ("--keep", "--stdout", "--to-stdout", "--test", "--list", "--help", "--version")
# an option that says by itself that the source goes, whatever the program
REMOVES = ("--remove-files", "--remove-source-files", "--delete-source", "--remove-source", "-sdel")
# for these -o is not the file that is written
NOT_OUTPUT = ("ls", "find", "grep", "egrep", "fgrep", "rg", "ag", "unzip", "tar", "bsdtar", "ssh", "scp", "sftp", "rsync",
              "ps", "mount", "cp", "mv", "rm", "set", "test", "[", "du", "stat", "cat", "less", "head", "tail", "wc",
              "file", "git", "docker", "podman", "kubectl", "echo", "printf")
OUT_FLAGS = ("-o", "--output", "-out", "--out", "--outfile", "--output-file")
EDITORS = ("ex", "vi", "vim", "nvim", "view")
ALL_LINES = re.compile(r"(^|\|)\s*:?\s*(%|1\s*,\s*\$)\s*d(e(l(e(te?)?)?)?)?\s*(\||$)")


def letters(args):
    """The short options' letters, bundled or not."""
    return "".join(a[1:] for a in args if re.match(r"-[A-Za-z0-9]+$", a))


def operands(args, takes=()):
    """The words that are no option, nor the value of an option named in "takes"."""
    out, skip, options = [], False, True
    for a in args:
        if skip:
            skip = False
        elif options and a == "--":
            options = False
        elif options and a.startswith("-") and len(a) > 1:
            skip = a in takes
        else:
            out.append(a)
    return out


def values(args, flags):
    out = []
    for k, a in enumerate(args):
        name, joined, value = a.partition("=")
        if name in flags:
            out += [value] if joined else args[k + 1:k + 2]
    return out


def taken(verb, args):
    """The files this command removes without a delete's name."""
    short, long_ = letters(args), {a for a in args if a.startswith("--")}
    if verb in PACKERS:
        if long_ & set(KEEPS) or set("kctlhV") & set(short):
            return []
        return operands(args, ("-S", "--suffix"))
    if verb in KEEP_ON_ASK:
        if not ("--rm" in args or verb == "brotli" and "j" in short) or set("ctl") & set(short):
            return []
        return operands(args, ("-o", "--output-dir-flat"))
    if verb == "zip" and ("--move" in args or "m" in short):
        return operands(args)[1:]
    if set(args) & set(REMOVES):
        names = operands(args, ("-f", "--file", "-C", "--directory", "--exclude", "-e", "--rsh"))
        if verb == "rsync":
            return [] if "--dry-run" in args or "n" in short else names[:-1]
        if verb in ("7z", "7za", "7zz"):
            return names[2:]
        if verb in ("tar", "bsdtar") and args and not args[0].startswith("-") and "f" in args[0]:
            return names[2:]                                # "tar czf archive files": the archive stays
        return names
    return []


def outputs(verb, args):
    """(the files the command names as its output, the files it reads them from; None when it cannot tell)."""
    out, inputs = [], None
    if verb == "sort":
        for k, a in enumerate(args):
            m = re.match(r"-[A-Za-z]*?o(.*)$", a)
            if m and not a.startswith("--"):
                out += [m.group(1)] if m.group(1) else args[k + 1:k + 2]
        out += values([a for a in args if a.startswith("--")] if any(a.startswith("--output=") for a in args) else args,
                      ("--output",))
        inputs = [a for a in operands(args, ("-o", "--output", "-k", "-t", "-S", "-T")) if a not in out]
    elif verb == "uniq":
        names = operands(args, ("-f", "-s", "-w"))
        out, inputs = names[1:2], names[:1]
    elif verb == "shuf":
        out = values(args, ("-o", "--output"))
        inputs = operands(args, ("-o", "--output", "-n", "--head-count", "-i"))
    elif verb == "xxd":
        names = operands(args, ("-s", "-l", "-c", "-g", "-o"))
        out, inputs = names[1:2], names[:1]
    elif verb == "openssl":
        out = values(args, ("-out",))
        inputs = values(args, ("-in",)) or (["/dev/null"] if args[:1] == ["rand"] else None)
    elif verb == "dd":
        out = [a[3:] for a in args if a.startswith("of=")]
        inputs = [a[3:] for a in args if a.startswith("if=")] or None
    elif verb == "tee":
        out = [] if "-a" in args or "--append" in args or "a" in letters(args) else operands(args)
    elif verb == "install":
        names = operands(args, ("-m", "-o", "-g", "-t", "-S"))
        if len(names) > 1 and "d" not in letters(args):
            out, inputs = names[-1:], names[:-1]
    elif verb not in NOT_OUTPUT:
        out = values(args, OUT_FLAGS)
    return [o for o in out if o not in ("", "-", "/dev/null", "/dev/stdout", "/dev/stderr")], inputs


def named_outputs(verb, args):
    """Files a program is told to write its output to, where what they held before is not read back: git's own
    options, find's print-to-file actions, and the download programs. A file that is not there yet is no loss,
    which the checks see for themselves."""
    out = []
    if verb == "git":
        words, k = list(args), 0
        while k < len(words) and words[k].startswith("-"):              # git's own options before the subcommand
            k += 2 if words[k] in ("-C", "-c", "--git-dir", "--work-tree") else 1
        cmd, rest = (words[k], words[k + 1:]) if k < len(words) else ("", [])
        if cmd in ("log", "diff", "show"):
            out = values(rest, ("--output",))
        elif cmd == "archive":
            out = values(rest, ("-o", "--output")) + [a[2:] for a in rest if a.startswith("-o") and len(a) > 2]
        elif cmd == "bundle" and rest[:1] == ["create"]:
            out = [a for a in rest[1:] if a == "-" or not a.startswith("-")][:1]
    elif verb == "find":
        out = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-fprint", "-fprint0", "-fprintf", "-fls")]
    elif verb in ("curl", "wget"):
        short, long_ = ("o", "--output") if verb == "curl" else ("O", "--output-document")
        for k, a in enumerate(args):
            m = re.match(r"-[A-Za-z#]*?%s(.*)$" % short, a)
            if a == long_ or m and not a.startswith("--") and not m.group(1):
                out += args[k + 1:k + 2]
            elif a.startswith(long_ + "="):
                out.append(a.split("=", 1)[1])
            elif m and not a.startswith("--") and a.startswith("-" + short):
                out.append(m.group(1))
    return [o for o in out if o not in ("", "-", "/dev/null", "/dev/stdout", "/dev/stderr")]


def edited_away(verb, args):
    """The files an editor run from the command line is told to delete every line of."""
    if verb in EDITORS:
        said = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-c", "--cmd")]
        said += [a[1:] for a in args if a.startswith("+") and len(a) > 1]
        if any(a == "-c" or re.match(r"-[a-z]*c$", a) for a in args):
            said += [args[k + 1] for k, a in enumerate(args[:-1]) if re.match(r"-[a-z]+c$", a)]
        if not any(ALL_LINES.search(s) for s in said):
            return []
        used = set(said)
        return [a for a in operands(args) if a not in used and not a.startswith("+")]
    if verb in ("sed", "gsed") and any(a.startswith("--in-place") or re.match(r"-[A-Za-z]*i", a) for a in args):
        words = operands(args, ("-e", "-f"))
        script = values(args, ("-e",)) or words[:1]
        files = words if values(args, ("-e",)) else words[1:]
        quiet = "n" in letters([a for a in args if not a.startswith("-i")]) or any(re.match(r"-n?i?n", a) for a in args)
        every = any(re.fullmatch(r"\s*(1\s*,\s*\$\s*)?d\s*;?\s*", s) for s in script)
        nothing = quiet and not any(re.search(r"(^|[/;}\s\d$])[pPw]\s*($|[;}\s])", s) for s in script)
        return files if every or nothing else []
    return []


def effects(verb, args):
    """(taken away, emptied, written over) as the command's own words name them."""
    verb = os.path.basename(verb)
    args = [str(a) for a in args]
    gone, empty, over = taken(verb, args), edited_away(verb, args), []
    out, inputs = outputs(verb, args)
    empty += named_outputs(verb, args)
    for o in out:
        if inputs is not None and o in inputs:
            if verb == "openssl":                            # openssl empties its output before it has read
                empty.append(o)
            continue                                        # sorted or edited in place: it keeps what it held
        nothing = bool(inputs) and all(i == "/dev/null" for i in inputs)
        (empty if nothing else over).append(o)
    return gone, empty, over
# rulestop: whole
