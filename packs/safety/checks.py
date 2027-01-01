"""The Safety pack. It reads the text of a command or of the text being written; where the question is
whether work would be lost, or what a commit holds, it asks git."""
import shlex
import fnmatch, glob, json, os, re, subprocess, sys, tempfile, unicodedata

import beside, effects, folder, lib, shell, ways
from backstop import later
import outside as sends

PS_UNREAD = later(r"(?i)(?<![\w.-])(remove-item|ri|rd|erase|clear-content|clc|move-item|robocopy)(?![\w.-])|IO\.(File|Directory)\]::Delete")
PATH_KEY = later(r"(?i)path|^files?$|file_?name|destination|target")

DELETERS = ("rm", "rmdir", "unlink", "shred", "trash")
# a word of a placeholder is matched whole: "greatest" holds "test" and is no placeholder
PLACEHOLDER = later(r"(?<![A-Za-z])(example|dummy|placeholder|changeme|your|test|fake)(?![a-z])|xxxx|\*\*\*|\.\.\."
                         r"|[<>{}]|^\$|\$\{|environ|getenv|process\.env", re.I)
# in settings files a value needs no quotes
SETTINGS_FILE = later(r"(?i)(^|[/\\])(\.env[\w.-]*|[\w.-]+\.(env|ya?ml|ini|cfg|conf|properties|toml)|(Dockerfile|Containerfile)[\w.-]*)$")
UNQUOTED = later(r"""(?im)^[ \t-]*(?:(?:export|ENV|ARG)[ \t]+)?([\w.-]*(?:password|passwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|token)[\w-]*)"""
                      r"""[ \t]*[:=][ \t]*([^\s#"'`]{12,})[ \t]*(?:(?:#|[\w.-]+=).*)?$""")
ASSIGNED = later(r"""(?i)((?:password|passwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|token)\w*)["']?\s*[:=]\s*["']([^"'\s]{12,})["']""")


# more shapes, each in a form its maker publishes. No test for randomness: hashes and ids would be read as secrets
MORE_SHAPES = (("a GitLab token", r"(?<![\w-])(?:gldt|glrtr?|glptt|glcbt|gloas)-(?=[\w-]*\d)[\w-]{20,}"),       # GitLab
               ("a DigitalOcean token", r"(?<![\w-])do[or]_v1_[a-f0-9]{64}"),                                  # DigitalOcean
               ("a temporary access key id", r"(?<![A-Za-z0-9_])ASIA(?=[A-Z0-9]*\d)[A-Z0-9]{16}(?![A-Za-z0-9_])"),   # AWS
               ("a Slack app token", r"(?<![\w-])xapp-\d-[A-Z0-9]+-\d+-[a-f0-9]{32,}"),                       # Slack
               ("a Supabase secret key", r"(?<![\w-])sb_secret_(?=[\w-]*\d)[\w-]{20,}"))                          # Supabase


# one of these stands in every text a pattern above fits: looking for them first is many times faster on a long text
KEY_STARTS = {"AKIA": ("AKIA",), "gh[pousr]_": ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_"),
              "sk-(": ("sk-", "sk_live_", "rk_live_", "AIza", "xoxa-", "xoxb-", "xoxr-", "xoxp-", "xoxs-"),
              "PRIVATE KEY": ("PRIVATE KEY-----",), "GOCSPX": ("GOCSPX-",), "SG\\.": ("SG.",), "npm_": ("npm_", "pypi-AgEI"),
              "glpat-": ("glpat-", "hf_", "shpat_", "shpss_", "shpca_", "shppa_", "dop_v1_"),
              "whsec_": ("whsec_", "hooks.slack.com/services/"), ":AA": (":AA",), "SK[0-9a-f]": ("SK",),
              "gldt": ("gldt-", "glrt", "glptt-", "glcbt-", "gloas-"), "do[or]_v1_": ("doo_v1_", "dor_v1_"),
              "ASIA": ("ASIA",), "xapp-": ("xapp-",), "sb_secret_": ("sb_secret_",)}


def may_fit(pattern, text):
    starts = next((v for k, v in KEY_STARTS.items() if k in pattern), None)
    return not starts or any(x in text for x in starts)           # a pattern with no line above is always tried


DATE_OR_TIME = later(r"\d{4}-\d\d-\d\d(?:[T_]\d\d(?::?\d\d){0,2}(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)?)?[,;]?")


def secret_in(text, path=""):
    """What kind of secret the text holds, or None. A published example value does not count."""
    for what, pattern in lib.SECRETS + MORE_SHAPES:
        if not may_fit(pattern, text):
            continue
        m = re.search(pattern, text)
        if m and not m.group(0).endswith("EXAMPLE"):
            return what
    found = list(ASSIGNED.finditer(text))
    if path and SETTINGS_FILE.search(path):
        found += [m for m in UNQUOTED.finditer(text)          # a path, an address, or conda's "name=1.2=build"
                  if not re.match(r"(/|\.{1,2}/|\w+://|\d+(\.\d+)+=)", m.group(2)) and "tokeniz" not in m.group(1).lower()]
    for m in found:
        v = m.group(2)
        if re.search(r"(field|name|header|path|file|url|uri|selector|label|param|prefix|pattern|regex|env|var"
                     r"|expiry|expires|ttl|lifetime|length|limit|(?<!ac)count|type|store|endpoint)$", m.group(1), re.I):
            continue                        # it names where a secret lives, and is not one
        if not DATE_OR_TIME.fullmatch(v) and not PLACEHOLDER.search(v) and re.search(r"[A-Za-z]", v) and re.search(r"\d", v):
            return "a password or token"
    return None


def git(folder, *args):
    p = lib.git(folder, *args)
    return p.returncode, p.stdout


def ignored(path):
    folder = os.path.dirname(path)
    while not os.path.isdir(folder) and folder != os.path.dirname(folder):
        folder = os.path.dirname(folder)
    return git(folder, "check-ignore", "-q", path)[0] == 0


# ---------- delete outside the project ----------
def temp_folders(own=False):
    # on Windows "/tmp" is a folder on the drive: git bash's /tmp is the temporary folder, which shell.drive reads so
    named = (tempfile.gettempdir(),) + (() if os.name == "nt" else ("/tmp", "/var/tmp"))
    found = {os.path.realpath(p) for p in named if os.path.isdir(p)}
    # a project that itself sits in a temporary folder gets no allowance: its neighbors are work too
    return [t for t in found if own or not shell.under(lib.project(), t)]


# S=$(mktemp -d "$TMPDIR/x.XXXX"): a template, quoted or not, that stands in a temporary folder
MADE_FROM = later(r"""(?<![\w$])([A-Za-z_]\w*)=("?)\$\(\s*mktemp((?:\s+-[dqt]+)*)\s+("?)([^\s"'`()]+|\$\{TMPDIR\}[\w./-]+)\4\s*\)\2""")


def made_from_template(text, kept_tmp):
    """The variables this line fills, once, with a file or folder mktemp makes in the temporary folder."""
    found = []
    for m in MADE_FROM.finditer(text):
        name, flags, template = m.group(1), m.group(3), m.group(5)
        # $TMPDIR, and -t with a bare name, stand on a variable the line must have left alone
        if ".." in template or not kept_tmp and (re.match(r"\$\{?TMPDIR", template) or not os.path.isabs(template)):
            continue
        template = re.sub(r"^\$(?:\{TMPDIR\}|TMPDIR(?![A-Za-z0-9_]))", lambda _: tempfile.gettempdir(), template)
        if "$" in template:
            continue
        if not os.path.isabs(template):
            # a bare name is made in the temporary folder only with -t; without it, in the folder the command stands in
            if "t" not in flags or "/" in template:
                continue
        elif not any(shell.under(os.path.realpath(os.path.dirname(template)), t) for t in temp_folders()):
            continue
        # set this once, and not read before it is set
        if len(re.findall(r"(?<![\w$])%s\+?=" % name, text)) == 1 and not re.search(r"\$\{?%s(?![A-Za-z0-9_])" % name, text[:m.start()]) \
                and not re.search(r"\b(?:for|select|read|printf\s+-v|unset|mapfile)\b[^;&|\n]*?(?<![\w$])%s(?![\w=])" % name, text):
            found.append(name)
    return found


def may_be_set(word, kept_home, kept_tmp):
    """True when the word starts with a folder's name that this line may have given another folder."""
    return bool(not kept_home and HOME_WORD.match(word) or not kept_tmp and TMP_WORD.match(word))


def outside(word, where, deep=True, fresh=(), whole=(), kept_home=True, kept_tmp=True):
    """True when deleting this word would reach outside the project and the allowed folders."""
    m = re.match(r"\$\{?(\w+)\}?(/|$)", word)
    if m and m.group(1) in fresh and ".." not in word:
        return False                      # a temporary folder this same command made
    m = re.match(r"\$\{?(\w+)\}?$", word)
    if m and m.group(1) in whole:
        return False      # named whole: had mktemp failed, the name would be empty and nothing would be deleted
    if folder.doubtful(where, word) or may_be_set(word, kept_home, kept_tmp):
        return True
    if isinstance(where, folder.Fresh) and folder.relative(word) and ".." not in word and "$" not in word:
        return False
    for name, value in (("HOME", os.path.expanduser("~")), ("TMPDIR", tempfile.gettempdir()), ("PWD", where),
                        ("CLAUDE_PROJECT_DIR", lib.project())):
        word = re.sub(r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (name, name), lambda m: value, word)
    if word.startswith(("$", "`")):
        return deep                       # an unknown variable: stop a tree delete, let one file pass
    named = [f for f in shell.meant(word, where) if f != "/dev/null"]
    if not named:
        return False
    allowed = [lib.project()] + temp_folders() + [shell.abspath(p, lib.project()) for p in lib_allowed()]
    return not all(any(shell.under(f, a) for a in allowed) for f in named)


def short_path(path, limit=80):
    """A path short enough to say. A cut one shows that it is cut, and keeps its end, which tells it from others."""
    return path if len(path) <= limit else path[:limit - limit // 2 - 3] + "..." + path[-(limit // 2):]


def by_variable(word, where):
    """What is wrong and what to do, for a refused delete whose word starts with a variable. A variable that holds
    something is told by the path it gives; only one that may be empty is told as not known."""
    bare = word.lstrip("\"'")
    m = re.match(r"\$(?:(\w+)|\{(\w+)(:?[-?=+][^}]*)?\})", bare)
    name, op = (m.group(1) or m.group(2), m.group(3) or "") if m else ("", "")
    known = {"HOME": os.path.expanduser("~"), "PWD": str(where), "CLAUDE_PROJECT_DIR": lib.project()}
    value = known.get(name) or os.environ.get(name)
    if value and (not op or "?" in op):
        full = shell.abspath(value + bare[m.end():].replace('"', "").replace("'", ""), where)
        if not any(shell.under(full, a) for a in [lib.project()] + temp_folders()):
            word, name = full, ""
    if not name or op.startswith(":?"):
        return ("it deletes outside the project folder (%s)." % short_path(word),
                "Delete inside the project only, or ask the person to do it.")
    return ("it deletes %s, and what that variable holds is not known here%s." % (short_path(word), "" if op else
            " (empty would mean /)"), "Write the folder's path out if it is inside the project; if it is not, "
            "ask the person to delete it.")


HOME_WORD = later(r"~|\$(?:\{HOME\b|HOME(?![A-Za-z0-9_]))")
TMP_WORD = later(r"\$(?:\{TMPDIR\b|TMPDIR(?![A-Za-z0-9_]))")
SET_HERE = "it deletes by a folder's variable (%s), which this line may set, so which folder that is stays open."
LOST = "it deletes by a relative name (%s) after a change of folder that this check cannot follow, so which folder that is stays open."
FULL = "Say which folder you mean by its full path, as in cd ~/your/folder && rm ..."


def lib_allowed():
    import packs
    return packs.settings("safety").get("may_delete_in") or []


def delete_targets(verb, args):
    if verb in DELETERS:
        options, out = True, []
        for a in args:
            if a == "--":
                options = False
            elif a and not (options and a.startswith("-")):
                out.append(a)
        return out
    if verb == "find" and ("-delete" in args or any(a in DELETERS for a in args)):
        starts = []
        for a in args:
            if a.startswith("-") or a in ("(", "!"):
                break
            starts.append(a)
        return starts or ["."]
    return []


def listed(source, words, where):
    """The names a list hands on: what cat prints of a file, the places grep -l looks in, what git ls-files
    answers. None when the part before is no list; [] when it cannot be read."""
    options = [w for w in words if w.startswith("-")]
    plain = [w for w in words if not w.startswith("-")]
    if source == "cat":
        out = []
        for path in shell.paths(plain, where):
            if os.path.isfile(path) and os.path.getsize(path) <= 200000:
                out += lib.read(path).split()
        return out[:500]
    if source in ("grep", "egrep", "fgrep", "rg", "ag"):
        if not any(o == "--files-with-matches" or re.match(r"-[A-Za-z]*l", o) for o in options):
            return None
        if not any(o in ("-e", "-f", "--regexp", "--file") for o in options):
            plain = plain[1:]                                   # the first word is what is looked for
        return plain or ["."]
    if source == "ls":                                          # "ls d*/*" hands on the files the pattern fits
        return [w for w in plain if re.search(r"[*?\[{]", w)] or None
    if source == "git":
        at = 2 if words[:1] == ["-C"] else 0
        if words[at:at + 1] != ["ls-files"]:
            return None
        folder_ = shell.abspath(words[1], where) if at else where
        if not os.path.isdir(folder_):
            return []
        code, out = git(folder_, *words[at:], "-z")
        if code == lib.NOT_ASKED:
            return None
        return [] if code else [n for n in out.split("\0") if n][:500]
    return None


def fed(verb, args, xargs, before, where=None):
    """A delete that takes its names from the part before it: find's starting folders, the words echoed, or a
    list from cat, grep -l or git ls-files."""
    if not (xargs and verb in DELETERS and before):
        return verb, args
    source, words = before
    if source == "find":
        return "find", words + ["-exec", verb]
    if source in ("echo", "printf", "ls"):
        kept = [w for w in words if not w.startswith("-") and "%" not in w]
        if source == "printf" or "-e" in words:      # there "\n" and "\0" end a name
            kept = [n for w in kept for n in re.split(r"\\[n0]", w) if n]
        return verb, args + kept
    names_ = listed(source, words, where) if where is not None else None
    if names_:
        return verb, args + [n for n in names_ if not n.startswith("-")]
    return verb, args


# ---------- writing over a whole disk ----------
DISK = later(r"^/dev/(?:r?disk\d|sd[a-z]|hd[a-z]|vd[a-z]|xvd[a-z]|nvme\d|mmcblk\d)")
ERASES = {"erasedisk", "erasevolume", "partitiondisk", "zerodisk", "randomdisk", "secureerase", "reformat"}
APFS_ERASES = {"deletecontainer", "deletevolume", "deletevolumegroup", "erasevolume"}


def disk_lost(verb, args, targets):
    """The disk a command writes over or erases, or None."""
    if verb == "diskutil" and args and args[0].lower() in ERASES:
        return args[-1]
    if verb == "diskutil" and [a.lower() for a in args[:1]] == ["apfs"] and args[1:2] and args[1].lower() in APFS_ERASES:
        return args[-1]
    words = [t for t, *_ in targets]
    if verb == "dd":
        words += [a[3:] for a in args if a.startswith("of=")]
    elif verb.split(".")[0] in ("mkfs", "newfs") or verb.startswith("newfs_") or verb in ("wipefs", "shred", "tee"):
        words += args
    return next((w for w in words if DISK.match(w)), None)


# ---------- a download run without being read ----------
FETCHES = ("curl", "wget")
# programs that unpack one compressed file: under its name less the ending, or to the next program
UNPACKERS = ("gunzip", "unxz", "bunzip2", "unzstd", "gzip", "xz", "bzip2", "zstd")
UNPACK_PRINTS = ("zcat", "xzcat", "bzcat", "zstdcat")
SHELL_NAMES = ("sh", "bash", "zsh", "dash", "ksh", "fish")
# a $( ), <( ) or backticks that starts with a download; FETCHED stands for it, so it reads as one word
STARTS_FETCH = later(r"\s*(?:\w+=\S*\s+)*(?:(?:sudo|env|command)\s+(?:-\S+\s+)*)?(?:\S*/)?(?:curl|wget)(?![\w-])")
FETCHED = "__FETCHED__"


def fetched_marked(cmd, comments=False):
    """The command with every substitution that downloads written as one word. Single quotes run nothing. With
    "comments" a comment is passed over: a quote or "$(" in it opens nothing, and the next line is read as it stands."""
    out, i, single, double = [], 0, False, False
    while i < len(cmd):
        c, end = cmd[i], None
        if comments and c == "#" and not single and not double and (not i or cmd[i - 1] in " \t\n;&|()"):
            j = cmd.find("\n", i)
            out.append(cmd[i:j] if j > 0 else "")
            i = j if j > 0 else len(cmd)
            continue
        if c == "\\" and not single:
            out.append(cmd[i:i + 2])
            i += 2
            continue
        if c == "'" and not double:
            single = not single
        elif c == '"' and not single:
            double = not double
        elif not single and c == "`":
            j = cmd.find("`", i + 1)
            if j > 0 and STARTS_FETCH.match(cmd, i + 1):
                end = j + 1
        elif not single and cmd[i:i + 2] in ("$(", "<(") and STARTS_FETCH.match(cmd, i + 2):
            depth, j = 1, i + 2
            while j < len(cmd) and depth:
                depth += {"(": 1, ")": -1}.get(cmd[j], 0)
                j += 1
            end = j
        if end:
            out.append(FETCHED)
            i = end
            continue
        out.append(c)
        i += 1
    return "".join(out)


def program(words):
    """(the program, its arguments) past assignments, sudo, env and the like."""
    words = list(words)
    while words:
        w = os.path.basename(words[0])
        if re.match(r"[A-Za-z_]\w*=", words[0]):
            words.pop(0)
        elif w in shell.WRAPPERS:
            words.pop(0)
            while words and words[0].startswith("-"):
                if words.pop(0) in shell.VALUE_FLAGS.get(w, ()) + shell.LONG_FLAGS.get(w, ()) and words:
                    words.pop(0)
            if w in ("timeout", "gtimeout") and words:
                words.pop(0)
        else:
            break
    return (words[0], words[1:]) if words else ("", [])


def saved_as(verb, args):
    """The files a curl or wget writes, as far as its words name them."""
    out, named = [], False
    for k, a in enumerate(args):
        value = args[k + 1] if k + 1 < len(args) else ""
        flag = r"-[A-Za-z]*o" if verb == "curl" else r"-[A-Za-z]*O"
        if re.fullmatch(flag, a) or a in ("--output", "--output-document"):
            out.append(value)
            named = True
        elif a.startswith(("--output=", "--output-document=")):
            out.append(a.split("=", 1)[1])
            named = True
    one = r"-[sSfLkvgqNIJ#]*%s(.+)" % ("o" if verb == "curl" else "O")        # -oFILE as one word
    for a in args:
        m = re.fullmatch(one, a)
        if m:
            out.append(m.group(1))
            named = True
    by_name = not named if verb == "wget" else any(a == "--remote-name" or re.fullmatch(r"-[A-Za-z]*O[A-Za-z]*", a) for a in args)
    if by_name:
        out += [a.rstrip("/").rsplit("/", 1)[-1] for a in args if "://" in a]
    return [os.path.normpath(f) for f in out if f not in ("", "-")]


RUNNERS = ("bun", "tsx", "pwsh", "powershell")
# uv run's options that take a word of their own, so that word is not read as the program
UV_VALUES = ("--with", "--with-editable", "--with-requirements", "--python", "-p", "--env-file", "--directory", "--project",
             "--extra", "--group", "--package", "--index", "--index-url")


def run_by(verb, plain):
    """(kind, its words) for a program run through uv, bun, tsx (also by npx or bunx) or PowerShell, else (None, words)."""
    if verb in ("npx", "bunx"):
        rest = plain
        while rest and rest[0].startswith("-"):
            rest = rest[1:]
        if rest[:1] != ["tsx"]:
            return None, plain
        verb, plain = "tsx", rest[1:]
    if verb == "uv" and plain[:1] == ["run"]:
        rest = plain[1:]
        while rest and rest[0].startswith("-") and rest[0] != "-":
            rest = rest[2:] if rest[0] in UV_VALUES else rest[1:]
        head = os.path.basename(rest[0]) if rest else ""
        kind = "sh" if head in SHELL_NAMES else shell.language(head) if head else None
        return (kind, rest[1:]) if kind else ("runner", rest)
    if verb in ("pwsh", "powershell"):             # -c "& ./i.ps1 -x": the file is the first word of the quoted line
        plain = [(re.sub(r"^\s*(?:[&.]\s+)?", "", a).split() or [a])[0] for a in plain]
    if verb in RUNNERS:
        return "runner", [a for a in (plain[1:] if plain[:1] == ["run"] else plain) if a == "-" or not a.startswith("-")]
    return None, plain


def loop_inputs(segments):
    """{where a loop starts: what "done < x" feeds it}"""
    out, open_ = {}, []
    for k, (words, *_) in enumerate(segments):
        if words[:1] in (["while"], ["until"], ["for"], ["select"]):
            open_.append(k)
        elif words[:1] == ["done"] and open_:
            out[open_.pop()] = [words[n + 1] for n, a in enumerate(words[:-1]) if a in ("<", "<<<")]
    return out


def read_names(args):
    """The variables "read" fills."""
    out = [a for k, a in enumerate(args)
           if not a.startswith("-") and not (k and re.fullmatch(r"-[a-z]*[dinNptu]", args[k - 1]))]
    return [a for a in out if re.fullmatch(r"[A-Za-z_]\w*", a)] or ["REPLY"]


# stands for the folder the command starts in, so an archive's paths can be read back as written
FROM = os.path.abspath(os.sep + "__from__")


def unpacked_into(verb, args, piped, is_saved):
    """(the folder a download is unpacked into, is it printed instead) for tar or unzip, else (None, False)."""
    if verb not in ("tar", "bsdtar", "unzip"):
        return None, False
    if verb == "unzip":
        archive = next((a for k, a in enumerate(args) if not a.startswith("-") and (not k or args[k - 1] != "-d")), "")
        prints = "-p" in args
    else:
        first = args[0] if args and not args[0].startswith("-") else ""
        letters = first + "".join(a[1:] for a in args if re.match(r"-[A-Za-z]", a))
        archive = args[1] if "f" in first and len(args) > 1 else (shell.flag_values(args, "f", "--file") or [""])[0]
        prints = ("x" in letters or "--extract" in args) and ("O" in letters or "--to-stdout" in args)
    if not (is_saved(archive) if archive not in ("", "-", "/dev/stdin") else piped and verb != "unzip"):
        return None, False
    if prints:
        return None, True
    found = shell.unpacking(verb, args, FROM)
    if not found:
        return None, False
    into = found[0]
    return (os.path.relpath(into, FROM) if shell.under(into, FROM) else into), False


def cloned_into(args):
    """The folder "git clone" makes for a repository from another computer, else None. "git -C d" puts it under d."""
    at = []
    while args and args[0].startswith("-"):
        takes = args[0] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
        if args[0] == "-C":
            at += args[1:2]
        args = args[2 if takes else 1:]
    if args[:1] != ["clone"]:
        return None
    words, rest = [], args[1:]
    while rest:
        a = rest.pop(0)
        if a in ("-b", "--branch", "--depth", "-o", "--origin", "--reference", "--filter", "-c", "--config", "-j", "--jobs"):
            rest = rest[1:]
        elif not a.startswith("-"):
            words.append(a)
    if not words or not re.match(r"(?:https?|ssh|git)://|[\w.-]+@[\w.-]+:", words[0]):
        return None
    name = words[1] if len(words) > 1 else re.sub(r"\.git$", "", re.split(r"[/:]", words[0].rstrip("/"))[-1])
    return os.path.normpath(os.path.join(*at, name))


# what installs a folder's package.json, running the scripts it names
INSTALLS = {"npm": ("install", "i", "ci"), "yarn": ("install",), "pnpm": ("install", "i")}


def installed_in(verb, args):
    """The folder whose package.json "npm install" and the like would run, else None."""
    if verb not in INSTALLS or {"--dry-run", "--ignore-scripts", "--help", "-h", "--version", "-v"} & set(args):
        return None
    words, at, rest = [], ".", list(args)
    while rest:
        a = rest.pop(0)
        flag, joined, value = a.partition("=")
        if flag in ("--prefix", "--cwd", "--dir", "-C"):
            at = value if joined else rest.pop(0) if rest else "."
        elif a in ("--registry", "--loglevel", "--cache", "--filter", "-w", "--workspace"):
            rest = rest[1:]
        elif not a.startswith("-"):
            words.append(a)
    if not (words[0] in INSTALLS[verb] if words else verb == "yarn"):        # "yarn" by itself installs
        return None
    if {"-g", "--global"} & set(args) and not any(w.startswith(".") for w in words[1:]):
        return None
    return at


def one_spelling(word, here):
    """One spelling for a name as a command writes it from the folder "here": ~ and $HOME filled in, links followed
    (on a Mac /tmp and /var are links). None when it names no file that can be told."""
    if word in ("", "-") or FETCHED in word:
        return None
    try:
        full = shell.abspath(word, shell.abspath(here, lib.project()))
    except ValueError:
        return None
    return None if "$" in full or "`" in full else lib.same(full)


def came_in(path, here, folders, real):
    """Is this file, as named from the folder "here", one that came in unpacked or cloned? In the starting folder
    itself only a file that is not there yet counts. "folders" are as written, "real" the same ones spelled out."""
    full = os.path.normpath(os.path.join(here, path))
    for f in folders:
        if f != ".":
            if full.startswith(f.rstrip("/") + "/"):
                return True
        elif not (os.path.isabs(full) or full.startswith(("..", "~", "$", "-"))
                  or os.path.exists(os.path.join(lib.project(), full))):
            return True
    spelt = one_spelling(path, here) if folders and not path.startswith("-") else None
    if not spelt:
        return False
    if any(shell.under(spelt, f) for f in real):
        return True
    start = one_spelling(".", ".")
    return (("." in folders or start in real) and spelt != start and shell.under(spelt, start)
            and not os.path.exists(spelt))


def runs_fetched(cmd, depth=0, before=None):
    failed = None
    for marked in dict.fromkeys((fetched_marked(cmd), fetched_marked(cmd, True))):    # a "#" may be a sum's own
        try:
            if shell.either(marked, lambda letters: fetched_reading(marked, depth, before, letters)):
                return True
        except ValueError as e:
            failed = e
    if failed:
        raise failed
    return False


# python's exec() or eval() of what a request brings back, written in one piece
RUNS_PAGE = later(r"(?<![\w.])(?:exec|eval)\s*\((?:[^()\n]|\((?:[^()\n]|\([^()\n]*\))*\))*?(?:urlopen|requests\.get|httpx\.get)\s*\(")


def package_address(words):
    """True when the package npx or bunx is told to run is a web address."""
    k = 0
    while k < len(words) and words[k].startswith("-"):
        if words[k] in ("-p", "--package"):
            if re.match(r"https?://", "".join(words[k + 1:k + 2])):
                return True
            k += 1
        elif re.match(r"--package=https?://", words[k]):
            return True
        k += 1
    return bool(re.match(r"https?://", "".join(words[k:k + 1])))


def fetched_reading(cmd, depth, before, letters):
    """Is something downloaded handed to a shell or an interpreter as its program? "before" is what the line around
    a quoted one (sh -c '...') had already fetched, unpacked or cloned, and the folder it had gone to."""
    line, bodies = shell.clean(cmd, letters)
    flowing, saved = False, set()                   # a download in the pipe; files this command fetched
    folders, here_ = set(), "."                    # where a download was unpacked or cloned; where "cd" has gone
    held, handed = set(), False                     # variables that hold a download; a saved name in the pipe
    real, spelt = set(), set()                      # the folders and the saved names, each spelled out
    if before:                                      # copies: what the quoted line does stays in it
        saved, spelt, folders, real = (set(s) for s in before[:4])
        here_ = before[4]
    seen = set(saved)
    inner = lambda text: runs_fetched(text, depth + 1, (saved, spelt, folders, real, here_))
    if re.search(r"(?:curl|wget)\b[^;\n]*\|\s*tee\b[^;&|\n]*>\(\s*(?:sudo\s+)?(?:ba|z|da)?sh\s*\)", line):
        return True
    segments = list(shell.segments(line))
    loops = loop_inputs(segments)
    for at_, (words, targets, sign) in enumerate(segments):
        here = [bodies[int(m.group(1))] for w in words for m in [re.fullmatch(r"__HD(\d+)__", w)] if m]
        words = [w for w in words if not re.fullmatch(r"__HD\d+__", w)]
        for v in held:
            words = [re.sub(r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (v, v), FETCHED, w) for w in words]
        rest = words[1:] if words[:1] in (["export"], ["local"], ["declare"], ["readonly"]) else words
        if rest and all(re.match(r"[A-Za-z_]\w*=", w) for w in rest):
            held.update(w.split("=", 1)[0] for w in rest if FETCHED in w)
        name, args = program(words)
        xargs = os.path.basename(name) == "xargs"
        if xargs:                                   # past xargs and its options, to the program it starts
            while args and args[0].startswith("-"):
                if args.pop(0) in ("-I", "-n", "-L", "-P", "-d", "-E", "-s", "-a") and args:
                    args.pop(0)
            name, args = program(args)
        verb = os.path.basename(name)
        kind = "sh" if verb in SHELL_NAMES else shell.language(verb)
        fed = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("<", "<<<")]
        plain = [a for k, a in enumerate(args) if a not in ("<", "<<<") and (not k or args[k - 1] not in ("<", "<<<"))]
        is_saved = lambda w: os.path.normpath(w) in saved or bool(spelt) and one_spelling(w, here_) in spelt
        came = lambda w: is_saved(w) or came_in(w, here_, folders, real)
        if FETCHED in name or "/" in name and came(name):
            return True
        if verb == "eval" and any(FETCHED in a for a in plain):
            return True
        if verb in ("source", ".") and plain and (FETCHED in plain[0] or came(plain[0])):
            return True
        if verb in ("npx", "bunx") and package_address(plain):
            return True
        if kind == "py" and RUNS_PAGE.search("\n".join(here + [plain[k + 1] for k, a in enumerate(plain[:-1]) if a == "-c"])):
            return True
        if verb in ("uv", "npx", "bunx") or verb in RUNNERS:
            kind, plain = run_by(verb, plain)
        if xargs and kind and (flowing or handed):                  # what comes through becomes what is run
            at = next((k for k, a in enumerate(plain) if re.fullmatch(r"-[a-z]*c", a)), None)
            code = plain[at + 1] if at is not None and len(plain) > at + 1 else ""
            first = next((a for a in plain if not a.startswith("-")), None)
            if (not code or "{}" in code) if at is not None else first in (None, "{}"):
                return True
        if kind == "runner":
            first = plain[0] if plain else "-"
            if FETCHED in first or came(first) or first == "-" and (flowing or any(is_saved(f) for f in fed)):
                return True
        elif kind:
            code_flag = r"-[a-z]*c" if kind == "sh" else r"-[cem]"
            at = next((k for k, a in enumerate(plain) if re.fullmatch(code_flag, a)), None)
            script = next((a for a in plain if not a.startswith("-") or a == "-"), None)
            if at is not None:
                code = plain[at + 1] if at + 1 < len(plain) else ""
                if plain[at] == "-m" and is_saved(code.replace(".", "/") + ".py"):
                    return True
                if plain[at] != "-m" and FETCHED in code or kind == "sh" and depth < 3 and inner(code):
                    return True
            elif script and script != "-" and not (kind == "sh" and "-s" in plain):
                if FETCHED in script or came(script):
                    return True
            else:                                                 # the program comes in on standard input
                if flowing or any(FETCHED in f or came(f) for f in fed):
                    return True
                if kind == "sh" and depth < 3 and any(inner(t) for t in here + fed):
                    return True
        if verb == "read" and (flowing or any(FETCHED in f or is_saved(f) for f in fed + loops.get(at_, []))):
            held.update(read_names(plain))                      # each line read is a piece of the download
        if verb in ("cd", "pushd"):
            here_ = os.path.normpath(os.path.join(here_, plain[-1])) if plain and plain[-1] != "-" else "."
        into_, printed = unpacked_into(verb, plain, flowing or any(is_saved(f) for f in fed),
                                       lambda a: is_saved(a) or is_saved(os.path.join(here_, a)))
        clone = cloned_into(plain) if verb == "git" else None
        for f in (into_, clone):
            if f is not None:
                folders.add(os.path.normpath(os.path.join(here_, f)))
        if into_ is not None:       # read again from the true folder: from the made-up one "../d" comes out wrong
            real.add(lib.same(shell.unpacking(verb, plain, shell.abspath(here_, lib.project()))[0]))
        if clone is not None:
            real.add(one_spelling(clone, here_))
        real -= {None}
        if printed:
            flowing = True
        if verb == "make" and not {"-n", "--dry-run"} & set(plain):    # it runs the Makefile that came in there
            at_dir = os.path.join(here_, (shell.flag_values(plain, "C", "--directory") or ["."])[0])
            if came_in(os.path.join(at_dir, "Makefile"), ".", folders, real):
                return True
        at_dir = installed_in(verb, plain)          # npm runs the scripts of the package.json that came in
        if at_dir is not None and came_in(os.path.join(here_, at_dir, "package.json"), ".", folders, real):
            return True
        if verb in FETCHES:
            flowing = True
            saved.update(saved_as(verb, plain))
        elif verb == "cat" and any(is_saved(a) for a in plain) or verb in ("echo", "printf") and any(FETCHED in a for a in plain):
            flowing = True
        elif verb in UNPACK_PRINTS and any(is_saved(a) for a in plain):
            flowing = True
        elif verb in UNPACKERS:
            flags = [a for a in plain if a.startswith("-")]
            packed = [a for a in plain if not a.startswith("-") and is_saved(a)]
            unpacks = verb.startswith(("gun", "un", "bun")) or any(
                a in ("--decompress", "--uncompress") or re.match(r"-[A-Za-z0-9]*d", a) for a in flags)
            if packed and unpacks and not any(a in ("--test", "--list") or re.match(r"-[A-Za-z0-9]*[tl]", a) for a in flags):
                if any(a in ("--stdout", "--to-stdout") or re.match(r"-[A-Za-z0-9]*c", a) for a in flags):
                    flowing = True
                else:
                    saved.update(os.path.normpath(os.path.splitext(a)[0]) for a in packed)
        elif verb == "dd":
            said = dict(a.split("=", 1) for a in plain if "=" in a)
            source = said.get("if")
            if "of" in said and (is_saved(source) if source else flowing or any(is_saved(f) for f in fed)):
                saved.add(os.path.normpath(said["of"]))
        elif verb in ("mv", "cp", "ln", "install", "rsync"):
            into = next((plain[k + 1] for k, a in enumerate(plain[:-1]) if a in ("-t", "--target-directory")), None) \
                if verb != "rsync" else None                    # rsync's -t keeps the times
            names_ = [a for a in plain if not a.startswith("-") and a != into] + ([into] if into else [])
            if any(is_saved(a) for a in names_[:-1]):
                saved.add(os.path.normpath(names_[-1]))
                saved.update(os.path.join(names_[-1], os.path.basename(a)) for a in names_[:-1])
        for new in saved - seen:
            seen.add(new)
            spelt.add(one_spelling(new, here_))
        spelt.discard(None)
        handed = "|" in (sign or "") and (handed or any(is_saved(a) for a in plain))
        if flowing:
            saved.update(os.path.normpath(t) for t, _ in targets if t != "/dev/null")
        if sign and "|" not in sign.replace("||", "") and not set(sign) <= set("()"):
            flowing = False
    return False


# what the keep-list reads of an archive and of a loop's names; past these it looks here and asks
BIG_ARCHIVE, MANY_NAMES, ALL_NAMES = 20000000, 5000, 200
FOR_LOOP = later(r"(?<![\w-])for\s+([A-Za-z_]\w*)\s+in\s+([^;\n]+?)\s*[;\n]\s*do\b(.*?)(?<![\w-])done(?![\w-])", re.S)


def unread_unpack(verb, args, where, roots):
    """What to ask when unpacking would go unread: the archive is over the size, or names, that are read."""
    found = shell.unpacking(verb, args, where)
    if not found or (verb == "unzip" and "-o" not in args) or any(
            a == "--keep-old-files" or verb != "unzip" and re.match(r"-[A-Za-z]*k", a) for a in args):
        return None
    into, archive = found
    if not archive or not os.path.isfile(archive):
        return None
    big = os.path.getsize(archive) > BIG_ARCHIVE
    if not big and len(shell.archived(archive) or []) < MANY_NAMES:
        return None                                       # already read whole
    if not any(shell.under(into, r) or shell.under(r, into) for r in roots):
        return None
    import tarfile, zipfile                              # here: slow to load
    try:
        if zipfile.is_zipfile(archive):                   # a zip's list is read at any size
            names = zipfile.ZipFile(archive).namelist()
        elif big:
            return ("%s is over 20 MB, too large to see what it would write over, and it unpacks where you keep old files."
                    % os.path.basename(archive))
        else:
            with tarfile.open(archive) as t:
                names = t.getnames()
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError):
        return None
    for n in names:
        f = os.path.normpath(os.path.join(into, n))
        if os.path.isfile(f) and os.path.getsize(f) and held(f, roots):
            return "it would unpack over %s, a file you keep." % os.path.relpath(f, lib.project())
    return None


def long_loop(cmd, roots):
    """What to ask about a loop over more names than are read: a kept file, or one with work not committed, that it
    would take past the first of them."""
    for name, head, body in FOR_LOOP.findall(cmd):
        listed = re.match(r"\$\(\s*(ls|find)\b([^()$`;&|<>]*)\)$", head.strip())
        try:
            words = shlex.split(listed.group(2) if listed else head)
        except ValueError:
            continue
        if listed:
            starts = [w for w in words if not w.startswith("-")][:1] or ["."]
            top = shell.abspath(starts[0], lib.project())
            if len(shell.listing(listed.group(1), words, lib.project())) > ALL_NAMES \
                    and any(shell.under(top, r) or shell.under(r, top) for r in roots) \
                    and re.search(r"(?<![\w-])(?:rm|unlink|shred|truncate|mv)(?![\w-])", body):
                return "this loop goes over more than %d names where you keep old files, and removes or moves them." % ALL_NAMES
            continue
        if re.search(r"[$`]", head):
            continue
        values = [v for w in words for x in shell.braces(w)
                  for v in (sorted(glob.glob(os.path.join(lib.project(), x))) or [x] if re.search(r"[*?\[]", x) else [x])]
        if len(values) <= ALL_NAMES:
            continue
        try:
            found = list(shell.commands(re.sub(r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (name, name), "__KEPT__", body), lib.project()))
        except ValueError:
            continue
        rest = values[ALL_NAMES:]
        for verb, args, targets, where, *_ in found:
            if not any("__KEPT__" in w for w in args + [t for t, _ in targets]):
                continue
            filled = [x for a in args for x in ([a.replace("__KEPT__", v) for v in rest] if "__KEPT__" in a else [a])]
            written = [(t.replace("__KEPT__", v), k) for t, k in targets for v in (rest if "__KEPT__" in t else [""])]
            hit = removed(verb, filled, written, where, roots)
            if hit:
                return ("this loop goes over more than %d names, and past those it would take %s, a file you keep."
                        % (ALL_NAMES, os.path.relpath(hit, lib.project())))
            for check, hit in thrown_out(verb, filled, written, where)[:1]:
                return ("this loop goes over more than %d names, and past those it would take %s, a file %s."
                        % (ALL_NAMES, os.path.relpath(hit, lib.project()),
                           "with changes that are not committed" if check == "wipe-work" else "outside the project"))
    return None


def kept_question(cmd):
    """The keep-list reads so much of an archive or a loop. Past that the person is asked."""
    on = archive_settings() or ([], None)
    if not re.search(r"(?<![\w-])(?:tar|bsdtar|unzip|for)(?![\w-])" if on[0] else r"(?<![\w-])for(?![\w-])", cmd):
        return None
    roots = [shell.abspath(f, lib.project()) for f in on[0] + [on[1]] if f]
    said = long_loop(cmd, roots)
    if not said and roots:
        try:
            found = list(shell.commands(cmd, lib.project()))
        except ValueError:
            return None
        said = next(filter(None, (unread_unpack(v, a, w, roots) for v, a, _, w, *_ in found
                                  if v in ("tar", "bsdtar", "unzip"))), None)
    return "Rulestop asks you: %s Say yes only if you want it run." % said if said else None


SETTINGS_HOMES = ("CLAUDE_CONFIG_DIR", "HOME", "CODEX_HOME", "XDG_CONFIG_HOME")


def fresh_agent_question(cmd):
    """The question when a second agent is started with another settings folder: checks installed in the usual one
    would not be there."""
    if not re.search(r"(?<![\w.-])(claude|codex)(?![\w.-])", cmd):
        return None
    try:
        found = list(shell.commands(cmd, lib.project()))
    except ValueError:
        return None
    moved, empty = set(), re.search(r"(?<![\w.-])env\s+(?:-\S+\s+)*?(?:-i|-|--ignore-environment)(?=\s)", cmd)
    for verb, args, _, _, _, _, lead in found:
        words = list(lead) + (list(args) if verb == "export" else [])
        for word in words:
            name, eq, value = word.partition("=")
            if eq and name in SETTINGS_HOMES and value not in ("$" + name, "${%s}" % name, os.environ.get(name)):
                moved.add(name)
        if verb in ("claude", "codex") and beside.line_starts_agent(verb, args) and (moved or empty):
            return ("Rulestop asks you: this starts another agent with %s, so it may run without your checks. "
                    "Say yes only if you want that." % (", ".join(sorted(moved)) + " set elsewhere" if moved
                                                        else "an empty environment"))
    return None


def downloaded(cmd):
    """The questions for the person about a command line: it runs what it downloads, or git would change rows of
    RULES.md. None when there is nothing to ask."""
    return " ".join(filter(None, [fetched_run(cmd), fresh_agent_question(cmd), rows_question(cmd), test_key_question(cmd), kept_question(cmd)])) or None


def test_key_question(cmd):
    """The question for the person when a command would print or send a key that only its test name lets through."""
    if not TEST_WORD.search(cmd):
        return None
    try:
        found = list(shell.commands(cmd, lib.project()))
    except ValueError:
        return None
    return untracked_key("this command would print or send", lambda: key_shown(found, cmd, lib.project()))


def test_key_read(tool, ti, cwd):
    """The same for the Read and Grep tools."""
    if tool == "Grep":
        return untracked_key("this search would show lines of", lambda: grep_key(ti, cwd))
    path = str(ti.get("file_path") or "") if tool == "Read" else ""
    if not path or not TEST_WORD.search(path):
        return None
    full = shell.abspath(path, cwd)
    return untracked_key("this read would show", lambda: (full, "the private key") if secret_file(full) else None)


def untracked_key(doing, look):
    """The question when "look" finds a key only once a test name no longer lets an untracked file through."""
    if look():
        return None                                        # refused already
    ASKING.append(True)
    try:
        hit = look()
    finally:
        ASKING.clear()
    if not hit:
        return None
    return ("Rulestop asks you: %s the private key in %s, which is named as a test key and which git does not track. "
            "Say yes only if it is no real key." % (doing, short_path(os.path.basename(hit[0]))))


def fetched_run(cmd):
    """The question for the person when a command runs what it downloads, else None."""
    if not any(w in cmd for w in ("curl", "wget", "clone", "urlopen", "requests.get", "httpx.get", "npx", "bunx")):
        return None
    try:
        found = runs_fetched(cmd)
    except ValueError:                                # cannot be read whole: guard asks again for the lines above
        return None
    if found:
        return ("Rulestop asks you: this runs what it downloads, so nobody has read it first. Say yes only if you trust "
                "where it comes from. Or say no and ask for it to be saved to a file and read first.")
    return None


# ---------- rsync --delete ----------
# a folder mktemp has just made: held in a variable, or written where the source stands
NEW_FOLDER = later(r"""(?<![\w$])([A-Za-z_]\w*)="?(?:\$\(|`)\s*mktemp\s[^)`]*?(?<=\s)(?:-[qt]*d[qt]*|--directory)(?![\w-])""")
INLINE_FOLDER = later(r"""(?:\$\(|`)\s*mktemp\s(?:[^)`]*?\s)?(?:-[qt]*d[qt]*|--directory)(?![\w-])[^)`]*[)`]/\.?\Z""")
NOT_WRITING = {"mktemp", "rm", "rmdir", "echo", "printf", "ls", "test", "[", "trap", ""}
# a name set from another name and nothing else ("e=$d"): the same folder
SAME_FOLDER = later(r"""(?<![\w$])([A-Za-z_]\w*)="?\$\{?([A-Za-z_]\w*)\}?(/?)"?(?=[\s;&|)]|\Z)""")


def rsync_sources(found):
    return [(a, where) for verb, args, _, where, *_ in found if verb == "rsync"
            for a in [a for a in args if not a.startswith("-")][:-1]]


def mktemp_folders(found, cmd):
    """(empty, made): the rsync sources that are a folder mktemp made on this line, under any name it was given:
    those that nothing else on the line names, and all of them."""
    sources = rsync_sources(found)
    empty = [(a, where) for a, where in sources if INLINE_FOLDER.match(a)]
    made = list(empty)
    same = SAME_FOLDER.findall(cmd)
    for first in set(NEW_FOLDER.findall(cmd)):
        names = {first}
        for _ in same:
            names |= {new for new, old, _ in same if old in names}
        slashed = {new for new, old, slash in same if slash and new in names}      # "f=$e/": "$f" is the content
        mine = re.compile(r"\$\{?(?:%s)(?![A-Za-z0-9_])" % "|".join(sorted(names)))
        written = any(any(mine.search(str(t)) for t, *_ in targets) or verb not in NOT_WRITING and any(
            mine.search(a) for a in ([a for a in args if not a.startswith("-")][-1:] if verb == "rsync" else args))
            for verb, args, targets, *_ in found)
        of_it = [(a, where) for a, where in sources
                 if mine.match(a) and (a.endswith(("/", "/.")) or a.strip("${}") in slashed)]
        made += of_it
        if not written:
            empty += of_it
    return tuple([p for a, where in some for p in shell.paths([a], where)] for some in (empty, made))


def made_here(found, cmd):
    """Every rsync source that is a folder this command makes, filled or not, whose content is copied."""
    mkdir = {p for verb, args, _, where, *_ in found if verb == "mkdir"
             for p in shell.paths([a for a in args if not a.startswith("-")], where)}
    return mktemp_folders(found, cmd)[1] + [p for a, where in rsync_sources(found) if a.endswith(("/", "/."))
                                            for p in shell.paths([a], where) if p in mkdir]


def made_empty(found):
    """The folders the command makes with mkdir and names to nothing else but rsync."""
    made = {p for verb, args, targets, where, *_ in found if verb == "mkdir"
            for p in shell.paths([a for a in args if not a.startswith("-")], where)}
    used = {p for verb, args, targets, where, *_ in found if verb not in ("mkdir", "rsync")
            for p in shell.paths([a for a in args if not a.startswith("-")] + [t for t, *_ in targets], where)}
    return [p for p in made if not any(shell.under(u, p) for u in used)]
BUILT = {"build", "dist", "out", "target", "_site", ".next", ".output", "node_modules", "coverage", ".cache"}


def mirror_loses(args, where, empty=(), made=()):
    """(check, the first file) that rsync --delete would take and nothing brings back, or None: a file outside
    the project, or one inside it that git does not hold, outside a build folder. A source that is not there yet
    says nothing about what will be in it. A folder the command itself makes ("made"), copied onto a folder outside
    that holds files, is asked about: ("ask-outside", the files)."""
    names = [a for a in args if not a.startswith("-")]
    if len(names) < 2:
        return None
    taken = shell.mirrored(args, where)
    missing = [p for a in names[:-1] for p in shell.paths([a], where) if not os.path.exists(p)]
    if missing:
        if len(missing) < len(names) - 1 or not any(a.startswith("--del") for a in args):
            return None                                         # it says nothing about what will be in it
        taken = [os.path.join(t, n) for t, _, ns in os.walk(shell.abspath(names[-1], where)) for n in ns]
        if set(missing) <= set(made) | set(empty) and any(outside(f, where) for f in taken):
            return "ask-outside", [f for f in taken if outside(f, where)]
        if not set(missing) <= set(empty):
            return None
    mine = []
    for f in taken:
        if outside(f, where):
            return "delete-outside", f
        if not BUILT & set(os.path.relpath(f, lib.project()).replace("\\", "/").split("/")[:-1]):
            mine.append(f)
    if mine:
        code, out = git(lib.project(), "status", "--porcelain", "--untracked-files=all", "--", *mine[:500])
        if code or out.strip():
            return "wipe-work", mine[0]
    return None


# ---------- uncommitted work ----------
def forced_branch(sub, rest):
    """(the branch, what it is put on) for a command that moves a branch that may exist, else None."""
    words = [a for a in rest if not a.startswith("-")]
    short = "".join(a[1:] for a in rest if re.match(r"-[A-Za-z]+$", a))
    if sub in ("checkout", "switch"):
        flag = next((a for a in rest if a in ("-B", "-C", "--force-create")), None)
        after = [a for a in rest[rest.index(flag) + 1:] if not a.startswith("-")] if flag else []
        return (after[0], after[1] if len(after) > 1 else "HEAD") if after else None
    if sub == "worktree" and words[:1] == ["add"] and "-B" in rest:       # "worktree add -B name path [start]"
        after = [a for a in rest[rest.index("-B") + 1:] if not a.startswith("-")]
        return (after[0], after[2] if len(after) > 2 else "HEAD") if after else None
    if sub != "branch" or "d" in short or "D" in short or "--delete" in rest or not words:
        return None
    if "M" in short or "C" in short:
        return (words[-1], words[0] if len(words) > 1 else "HEAD")
    if "f" in short or "--force" in rest:
        return (words[0], words[1] if len(words) > 1 else "HEAD")
    return None


def left_behind(branch, onto, where):
    """True when the branch holds commits that neither where it is put nor any other branch holds."""
    code, out = git(where, "rev-list", "--max-count=1", "refs/heads/" + branch, "--not", onto,
                    "--exclude=" + branch, "--branches", "--tags", "--remotes")
    return not code and bool(out.strip())


def dropped_whole(sub, rest, where, on):
    """The branch "rebase --onto" would move with none of its commits, or that a reset in a bare copy elsewhere
    moves back, when they are found nowhere else; else None. "on": the branch an earlier part of the line went to."""
    here = on or git(where, "symbolic-ref", "-q", "--short", "HEAD")[1].strip()
    words, onto = [], None
    for k, a in enumerate(rest):
        if a.startswith("--onto"):
            onto = a.partition("=")[2] or "".join(rest[k + 1:k + 2])
        elif not a.startswith("-") and not (k and rest[k - 1] == "--onto"):
            words.append(a)
    if sub == "rebase" and onto and words:
        branch = words[1] if len(words) > 1 and words[1] != "HEAD" else here
        code, replayed = git(where, "rev-list", "--max-count=1", "%s..%s" % (words[0] if words[0] != "HEAD" else branch, branch))
        return branch if not code and not replayed.strip() and left_behind(branch, onto, where) else None
    if sub != "reset" or not words or not here:
        return None
    bare = not shell.under(where, lib.project()) and git(where, "rev-parse", "--is-bare-repository")[1].strip() == "true"
    return here if (bare or on and {"--keep", "--hard"} & set(rest)) and left_behind(here, words[0], where) else None


SCRAPS = later(r"(?i)(\.(tmp|log|swp|pyc)|(^|/)\.DS_Store)$")          # left over by programs: deleted every day


def found_new(args, where):
    """A file a "find" that deletes would take and git does not know, or None."""
    if not ("-delete" in args or any(a in DELETERS for a in args)) or {"!", "-not", "-o", "-or", "-prune", "-empty"} & set(args) \
            or "d" in [args[k + 1] for k, a in enumerate(args[:-1]) if a == "-type"]:
        return None
    import fnmatch
    tests = [(a, args[k + 1]) for k, a in enumerate(args[:-1]) if a in ("-name", "-iname", "-path", "-maxdepth")]
    for start in delete_targets("find", args):
        top = shell.abspath(start, where)
        if not shell.under(top, lib.project()) or not os.path.isdir(top):
            continue
        code, out = git(top, "ls-files", "-z", "--others", "--exclude-standard")
        for name in [] if code else [n for n in out.split("\0") if n]:
            parts = name.split("/")
            if CACHES.search(name) or SCRAPS.search(name) or BUILT & set(os.path.relpath(os.path.join(top, name), lib.project()).split(os.sep)[:-1]):
                continue
            if all(len(parts) <= int(v) if t == "-maxdepth" and v.isdigit() else
                   fnmatch.fnmatchcase(parts[-1], v) if t == "-name" else
                   fnmatch.fnmatchcase(parts[-1].lower(), v.lower()) if t == "-iname" else
                   fnmatch.fnmatchcase(start.rstrip("/") + "/" + name, v) for t, v in tests):
                return name
    return None


def configured(cmd, verb, args, where):
    """The files curl sends by a config it is fed: "-K -" with a here-string, a heredoc or a pipe."""
    if verb != "curl" or "-" not in shell.option_values(args, "K", ("--config",)):
        return []
    text = fed_text(cmd, verb, args, where).replace("\\n", "\n").replace('\\"', '"')
    out = []
    for name, value in re.findall(r"""(?m)^\s*\$?'?-{0,2}(data|data-binary|data-raw|data-urlencode|form|upload-file|url-query|header|H|d|F|T)\b"""
                                  r"""[\s=:]*"?([^"\n']+)""", text):
        value = value.strip()
        if name in ("header", "H") and not value.startswith("@"):       # a header's text may hold an address
            continue
        out += [value] if name in ("upload-file", "T") else re.findall(r"[@<]([^;,\s]+)", value)
    return out


def dry_push(rest):
    """True when git reads "--dry-run" or "-n" as an option of the push: not after "--", not as the value of another
    option, and with no "--no-dry-run" behind it."""
    dry, k = False, 0
    while k < len(rest) and rest[k] not in ("--", "--end-of-options"):
        a = rest[k]
        k += 1
        if a.startswith("--"):
            if len(a) >= 4 and "--dry-run".startswith(a):
                dry = True
            elif len(a) >= 7 and "--no-dry-run".startswith(a):
                dry = False
            elif len(a) >= 4 and any(o.startswith(a) for o in ("--push-option", "--repo", "--receive-pack", "--exec",
                                                               "--recurse-submodules")):
                k += 1
        elif a.startswith("-"):
            for n, letter in enumerate(a[1:], 2):
                if letter == "o":
                    k += not a[n:]
                    break
                dry = dry or letter == "n"
    return dry


# one push of a line, up to the sign that ends it; the "&" of "2>&1" ends nothing
PUSH_WORDS = later(r"""\b(?:push|send-pack)\b((?:\d*>&\d*-?|&>|>\||'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^;&|\n'"\\])*)""")
REDIRECTED = later(r"""\d*>&\d*-?|(?:&>|\d*>)[>|]?\s*[^\s;&|<>]+""")


def as_written(rest, line, xargs):
    """True when the words of a push are those git gets: nothing is put into the command from outside, and every word
    of each push on the line is literal, so that none of them can turn a "--dry-run" around."""
    if xargs or "<" in line or re.search(r"\bxargs\b", line):
        return False
    said, seen = [], line.replace("\\\n", "")
    for m in PUSH_WORDS.finditer(seen):
        words = m.group(1)
        if seen[m.end():m.end() + 1] in ("'", '"', "\\") or re.search(r"[$`{}*?\[\]]", words):
            return False
        try:
            said.append(shlex.split(REDIRECTED.sub(" ", words).rstrip().rstrip(")"), comments=True))
        except ValueError:
            return False
    return list(rest) in said          # a push spelled another way than "push" is not vouched for


def fetched_over(rest, where):
    """The local branch a forced fetch would move away from commits found nowhere else, or None."""
    words = [a for a in rest if not a.startswith("-")]
    forced = any(a == "--force" or re.match(r"-[A-Za-z]*f", a) for a in rest)
    for spec in words[1:]:
        src, colon, dst = spec.lstrip("+").partition(":")
        if not colon or not (forced or spec.startswith("+")):
            continue
        dst = dst[len("refs/heads/"):] if dst.startswith("refs/heads/") else dst
        if not dst or dst.startswith("refs/") or "*" in dst:
            continue
        if left_behind(dst, src if words[0] == "." and src else "HEAD", where):
            return dst
    return None


def ref_files(verb, args, where):
    """[(repository, branch)] for branch files a delete takes by their path."""
    if verb not in DELETERS:
        return []
    out = []
    for path in shell.paths(delete_targets(verb, args), where):
        m = re.search(r"/\.git/refs/heads/(.+)$", path.replace("\\", "/"))
        if m and not m.group(1).endswith(".lock"):
            out.append((path[:m.start()], m.group(1)))
    return out


MAINS = ("main", "master")
ON_REMOTE = "it deletes or moves the main branch on the remote."


def main_moved(args, where):
    """True for a git command run straight on a bare repository that removes or moves its main branch."""
    at, k = None, 0
    while k < len(args) and str(args[k]).startswith("-"):
        a = str(args[k])
        if a in ("-C", "--git-dir") and k + 1 < len(args):
            at = shell.abspath(args[k + 1], at or where)
            k += 2
            continue
        if a.startswith("--git-dir="):
            at = shell.abspath(a.split("=", 1)[1], at or where)
        k += 2 if a == "-c" else 1
    if not at or os.path.basename(at) == ".git" or not all(os.path.exists(os.path.join(at, p)) for p in ("HEAD", "objects", "refs")):
        return False
    sub, rest = shell.git_parts(args)
    words = [a for a in rest if not a.startswith("-")]
    named = lambda w: re.sub(r"^\+?(refs/heads/)?", "", w) in MAINS
    if sub == "update-ref":
        return bool(words) and named(words[0])
    if sub == "branch":
        return any(re.match(r"-[A-Za-z]*[dDfmMC]", a) or a in ("--delete", "--force", "--move") for a in rest) \
            and any(map(named, words[:1]))
    if sub == "fetch":
        forced = "--force" in rest or any(re.match(r"-[A-Za-z]*f", a) for a in rest)
        return any(":" in s and (forced or s.startswith("+")) and named(s.split(":")[-1]) for s in words[1:])
    return False


def stash_removed(sub, rest):
    """True for a git command that takes the stash away by another name than "stash drop"."""
    if sub == "update-ref":
        return "refs/stash" in rest and ("-d" in rest or "--delete" in rest)
    if sub == "reflog":
        return rest[:1] in (["delete"], ["expire"]) and any(a == "stash" or a.startswith(("stash@", "refs/stash"))
                                                            for a in rest[1:])
    return False


def pushed_refs(rest):
    """(the remote branches a push deletes, those it writes)"""
    words = [a for a in rest if not a.startswith("-")]
    specs = [(s.lstrip("+"), words[0]) for s in words[1:]]
    drop = bool({"-d", "--delete"} & set(rest))

    def name(ref):
        return ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref
    gone = {(r, name(s.lstrip(":"))) for s, r in specs if drop or s.startswith(":") and len(s) > 1}
    made = set() if drop else {(r, name(s.split(":")[-1])) for s, r in specs if not s.startswith(":")}
    return gone, made


# what Python's tools make again by themselves: the folder, or a compiled file inside __pycache__
CACHES = later(r"(^|[/ ])(__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache)/$|/__pycache__/[^/]+\.pyc$")


# how long git keeps what it could still give back: a setting of gc for it, and a time that leaves at least a day
GC_KEEPS = later(r"(?i)^gc\.(?:.*\.)?(reflogexpire|reflogexpireunreachable|pruneexpire)$")
A_WHILE = later(r"(?i)^(?:never|false|yesterday|(?:[1-9]\d*|a|one|two|three|four|five|six)[ ._-]*(?:day|week|month|year)s?"
                r"(?:[ ._-]*ago)?|last[ ._-]*(?:week|month|year))$")


def kept_a_while(time_):
    """False for "now" and whatever comes to the same. git reads a time it does not know as now, so an unknown one does."""
    return bool(A_WHILE.match(time_.strip()))


def option_of(words, name, other=None):
    """The last value the long option was given ("--x=V", "--x V", or the start of its name), or None."""
    value = None
    for k, word in enumerate(words):
        head, joined, tail = word.partition("=")
        if len(head) >= 4 and name.startswith(head) and head != other:
            value = tail if joined else (words[k + 1] if k + 1 < len(words) else "")
    return value


def git_settings(args, sub, rest, said):
    """The settings of gc's times that hold for this git command: what "git config" set earlier in the same line, which
    is kept in `said`, and what "-c" gives this one."""
    if sub == "config":
        words = [a for k, a in enumerate(rest) if not a.startswith("-") and a != "set"
                 and not (k and rest[k - 1] in ("-f", "--file", "--type", "--comment", "--blob"))]
        if len(words) > 1 and GC_KEEPS.match(words[0]) and not any(a.startswith(("--get", "--unset")) for a in rest):
            said[words[0].lower()] = words[1]
    now = dict(said)
    for k, a in enumerate(args[:max(0, len(args) - len(rest) - 1)]):
        if a == "-c" or a.startswith("--config-env"):
            pair = a.partition("=")[2] if a.startswith("--config-env=") else "".join(args[k + 1:k + 2])
            key, _, value = pair.partition("=")
            if GC_KEEPS.match(key):     # from a variable it cannot be read, and a key alone is no time
                now[key.lower()] = "" if a != "-c" else value
    return now


def dropped_now(sub, rest, settings):
    """Why this command throws away at once what git could still give back, or None."""
    records = "it throws away the record of where the branches were"
    objects = "it deletes for good what no branch holds"
    if {"-h", "--help"} & set(rest):
        return None
    gone = [k.rsplit(".", 1)[1] for k, v in settings.items() if not kept_a_while(v)]
    if sub == "prune":                  # with no time given it takes everything, however new
        if "-n" in rest or any(len(a) >= 4 and "--dry-run".startswith(a) for a in rest):
            return None
        time_ = option_of(rest, "--expire")
        return None if time_ is not None and kept_a_while(time_) else objects
    if sub == "reflog" and rest[:1] == ["expire"]:
        if "-n" in rest or any(len(a) >= 4 and "--dry-run".startswith(a) for a in rest):
            return None
        for name, key in (("--expire", "reflogexpire"), ("--expire-unreachable", "reflogexpireunreachable")):
            # "--expire" is the start of the longer name, and is not it
            time_ = option_of(rest, name, "--expire" if key.endswith("unreachable") else None)
            if not kept_a_while(time_) if time_ is not None else key in gone:
                return records
    if sub == "gc" or sub == "maintenance" and rest[:1] == ["run"]:
        if {"reflogexpire", "reflogexpireunreachable"} & set(gone):
            return records
        time_ = option_of(rest, "--prune") if sub == "gc" else None
        if time_ is not None and "=" in " ".join(a for a in rest if a.startswith("--pr")):
            return None if kept_a_while(time_) else objects
        if "pruneexpire" in gone and "--no-prune" not in rest:
            return objects
    return None


def submodule_lost(rest, where):
    """What "git submodule deinit -f" or "update -f" would throw away, or None. update keeps files git does not
    have, deinit takes the whole folder. A moved commit stays in the submodule's own store."""
    deinit = "deinit" in rest
    after = rest[rest.index("--") + 1:] if "--" in rest else rest[rest.index("deinit" if deinit else "update") + 1:]
    paths = [a for k, a in enumerate(after)                                      # none named: all of them
             if os.path.isdir(os.path.join(where, a)) and not (k and after[k - 1] in ("--reference", "--jobs", "-j"))]
    code, out = git(where, "status", "--porcelain=v2", "--ignore-submodules=none", "--", *paths)
    # "1 .M S.M. ...": the third field says of a submodule: moved commit, changed files, files git does not have
    states = [f[2] for f in (line.split() for line in out.split("\n")) if len(f) > 2 and f[2].startswith("S")]
    if code == lib.NOT_ASKED or not code and any(t[2] == "M" or deinit and t[3] == "U" for t in states):
        return "it would throw away changes in a submodule that are not committed"
    return None


def lost(sub, rest, where, stashed=False):
    """What a git command would throw away, or None. Nothing to lose, nothing to stop. "stashed": an earlier part
    of the same command puts work on the stash."""
    short = "".join(a[1:] for a in rest if re.match(r"-[A-Za-z]+$", a))
    words = [a for a in rest if not a.startswith("-")]

    def changed(paths=()):
        code, out = git(where, "status", "--porcelain", "--untracked-files=no", "--", *paths)
        return code == lib.NOT_ASKED or not code and bool(out.strip())
    if sub == "reset" and "--hard" in rest:
        if changed():
            return "reset --hard would throw away changes that are not committed"
        to = words[0] if words else "HEAD"
        code, dropped = git(where, "rev-list", "--max-count=1", "%s..HEAD" % to)
        if not code and dropped.strip() and len(git(where, "branch", "-a", "--contains", "HEAD")[1].strip().split("\n")) < 2:
            return "reset --hard would drop commits that no other branch holds"
        return None
    if sub == "clean" and ("f" in short or "--force" in rest) and "n" not in short and "--dry-run" not in rest:
        code, out = git(where, "clean", "-n", *["-" + c for c in short if c in "dxX"], "--", *words)
        kept = [line for line in out.split("\n") if line.strip() and not CACHES.search(line.strip())]
        return "clean would delete files that git does not have" if not code and kept else None
    if sub == "stash" and words[:1] in (["drop"], ["clear"]):
        return "it throws away stashed work" if stashed or git(where, "stash", "list")[1].strip() else None
    if sub == "rm" and ("f" in short or "--force" in rest) and "--cached" not in rest and words:
        return "rm -f throws away changes that are not committed" if changed(words) else None
    if sub == "apply" and ("-R" in rest or "--reverse" in rest) and "--check" not in rest and "--cached" not in rest:
        return "apply -R takes changes that are not committed back out" if changed() else None
    if sub == "reset" and "--keep" in rest:
        code, dropped = git(where, "rev-list", "--max-count=1", "%s..HEAD" % (words[0] if words else "HEAD"))
        if not code and dropped.strip() and len(git(where, "branch", "-a", "--contains", "HEAD")[1].strip().split("\n")) < 2:
            return "reset --keep would drop commits that no other branch holds"
    if sub == "submodule" and words[:1] in (["deinit"], ["update"]) and ("f" in short or "--force" in rest):
        return submodule_lost(rest, where)
    moved = forced_branch(sub, rest)
    if moved and left_behind(*moved, where):
        return "it moves the branch %s and leaves behind commits found nowhere else" % moved[0][:80]
    if sub == "worktree" and words[:1] == ["remove"] and ("f" in short or "--force" in rest) and len(words) > 1:
        tree = shell.abspath(words[1], where)
        code, out = git(tree, "status", "--porcelain") if os.path.isdir(tree) else (1, "")
        return "it removes a worktree that holds work not committed" if code == lib.NOT_ASKED or not code and out.strip() else None
    if sub == "read-tree" and {"--reset", "-u"} <= set(rest) or sub == "checkout-index" and ("f" in short or "--force" in rest):
        return "it writes over changes that are not committed" if changed() else None
    if sub == "checkout" or (sub == "switch" and ("f" in short or {"--force", "--discard-changes"} & set(rest))):
        if "f" in short or {"--force", "--discard-changes"} & set(rest):
            return "it throws away changes that are not committed" if changed() else None
        if {"-b", "-B", "--orphan"} & set(rest):
            return None
        paths = rest[rest.index("--") + 1:] if "--" in rest else [w for w in words if os.path.exists(os.path.join(where, w))]
        return "it overwrites files that have uncommitted changes" if paths and changed(paths) else None
    if sub == "restore" and (not ({"--staged", "-S"} & set(rest)) or shell.worktree(rest)):
        paths = [a for k, a in enumerate(rest) if not a.startswith("-") and rest[k - 1 if k else 0] not in ("-s", "--source")]
        return "it overwrites files that have uncommitted changes" if paths and changed(paths) else None
    return None


def lost_by_names(sub, rest, where, before):
    """What "... | xargs git checkout --" or "xargs git restore" would throw away, or None. Names that are echoed or
    listed are looked at; a list of deleted files only brings files back."""
    if not (sub == "restore" or sub == "checkout" and "--" in rest) or \
            {"--staged", "-S"} & set(rest) and not shell.worktree(rest):
        return None
    source, words = before or ("", [])
    said = " ".join(words)
    if re.search(r"--diff-filter=D(?![A-Za-z])", said) or "ls-files" in words and {"-d", "--deleted"} & set(words):
        return None
    if source in ("echo", "printf"):
        names = [w for w in words if not w.startswith("-") and "%" not in w]
    else:
        names = listed(source, words, where) or []
    code, out = git(where, "status", "--porcelain", "--untracked-files=no", "--", *names)
    if code == lib.NOT_ASKED or not code and any("M" in line[:2] for line in out.split("\n")):
        return "it would put the committed form over files that a pipe names, and some hold changes not committed"
    return None


ASKED, CHANGED = {}, {}                    # for this one check: files asked about by folder, and what git said of a folder


def changed_in(folder):
    """The names right in this folder that git holds an older form of, or None when git gave no answer."""
    code, out = git(folder, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", "--", ":(glob)*")
    if code:
        return None
    return {unicodedata.normalize("NFC", l[3:].rsplit("/", 1)[-1]) for l in out.split("\0") if l[:2].strip() and "D" not in l[:2]}


def unsaved_in(path):
    """True when git holds an older form of this file, or of a file in this folder, than the one here."""
    folder = path if os.path.isdir(path) and not os.path.islink(path) else os.path.dirname(path)
    if not os.path.lexists(path) or not os.path.isdir(folder):
        return False
    if folder == os.path.dirname(path):
        ASKED[folder] = ASKED.get(folder, 0) + 1
        if ASKED[folder] > 20:             # many files of one folder: one question to git for the files right in it
            if folder not in CHANGED:
                CHANGED[folder] = changed_in(folder)
            if CHANGED[folder] is not None:
                return unicodedata.normalize("NFC", os.path.basename(path)) in CHANGED[folder]
    code, out = git(folder, "status", "--porcelain", "--untracked-files=no", "--", path)
    return code == lib.NOT_ASKED or not code and any(l[:2].strip() and "D" not in l[:2] for l in out.split("\n"))


def in_temp(path, own=False):
    """own: a temporary folder counts also when the project lies in it."""
    return path == os.devnull or any(shell.under(path, t) for t in temp_folders(own))


def thrown_out(verb, args, targets, where):
    """[(check, path)] for work lost by rm or mv of changed files, by a move to a temporary folder, or by
    emptying a file outside the project."""
    out = []
    if verb in DELETERS:
        here = [p for p in shell.paths(delete_targets(verb, args), where) if shell.under(p, lib.project())]
        if len(here) > 20:                  # a long list: one question to git for all of them
            code, said = git(lib.project(), "status", "--porcelain", "--untracked-files=no", "--",
                             *[p for p in here if os.path.lexists(p)])
            changed = [l for l in said.split("\n") if l[:2].strip() and "D" not in l[:2]]
            if code == lib.NOT_ASKED:
                out += [("wipe-work", p) for p in here[:1]]
            here = [] if code or not changed else [os.path.join(lib.project(), changed[0][3:])]
            out += [("wipe-work", p) for p in here]
            here = []
        for p in here:
            if unsaved_in(p):
                out.append(("wipe-work", p))
    elif verb == "mv":
        into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        found = shell.paths([a for a in args if a != into], where)
        sources, dest = (found, shell.abspath(into, where)) if into else (found[:-1], found[-1] if found else None)
        for s in sources if dest and in_temp(dest) else []:
            if outside(s, where) and os.path.exists(s):
                out.append(("delete-outside", s))
            elif shell.under(s, lib.project()) and unsaved_in(s):
                out.append(("wipe-work", s))
    # a program's own option writes over a temporary file as ">" does
    by_option = [p for p in shell.option_writes(verb, args, where) if not in_temp(os.path.realpath(p), own=True)]
    if verb == "dd" and not any(a.startswith("oflag=") and "append" in a for a in args):
        by_option += [p for p in shell.paths([a[3:] for a in args if a.startswith("of=")], where)
                      if not in_temp(os.path.realpath(p), own=True)]
    for p in emptied(verb, args, targets, where) + forced_link(verb, args, where) + by_option:
        if outside(p, where) and os.path.isfile(p) and os.path.getsize(p):
            out.append(("delete-outside", p))
    return out


# ---------- a private key shown to the agent ----------
# told by what the file begins with, not by its name: a public key, a certificate and source that quotes the header pass
KEY_LINE = later(r"(?m)^-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----[ \t\r]*$")
KEY_START = ("-----BEGIN ", "Bag Attributes")
MADE_FOR_TESTS = later(r"(?i)^__tests__$|(^|[._-])(tests?|testing|testdata|fixtures?|specs?|mocks?|examples?|samples?|dummy|fake)([._-]|$)")
PRINTERS = ("cat", "tac", "nl", "head", "tail", "less", "more", "bat", "batcat", "xxd", "od", "hexdump", "hd", "strings",
            "base64", "base32", "grep", "egrep", "fgrep", "rg", "ag", "awk", "gawk", "sed", "cut", "sort", "uniq", "paste",
            "fold", "column", "diff", "pbcopy")
KEY_FIX = ("Use the key without showing it (ssh -i, ssh-add), read the .pub file, or ask the person.")


# a key held inside a settings file: the block's first line with its body after it, plain or with the breaks escaped
KEY_INSIDE = later(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----(?:\\+[rn]|\s)+[A-Za-z0-9+/=]{8}")
HOLDS_KEY = later(r"(?i)(\.(json|ya?ml|toml|ini|cfg|conf|properties|env)|(^|[/\\])\.env[\w.-]*)$")


def key_inside(path):
    """True for a small JSON or settings file that holds a private key block further in."""
    try:
        if not HOLDS_KEY.search(path) or not os.path.isfile(path) or os.path.getsize(path) >= 200000:
            return False
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return bool(KEY_INSIDE.search(f.read()))
    except OSError:
        return False


ASKING = []      # filled while the question is looked for: a key under a test name counts when git does not track it
TEST_WORD = later(r"(?i)test|fixture|spec|mock|example|sample|dummy|fake")


def tracked(path):
    return not git(os.path.dirname(path), "ls-files", "--error-unmatch", "--", os.path.basename(path))[0]


def private_key(path):
    """True for a file that holds a private key and was not made for a test."""
    try:
        if not os.path.isfile(path) or any(shell.under(path, t) for t in temp_folders()):
            return False
        if shell.under(path, lib.project()) and any(
                MADE_FOR_TESTS.search(p) for p in os.path.relpath(path, lib.project()).replace("\\", "/").split("/")) \
                and (not ASKING or tracked(path)):
            return False
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            start = f.read(65536).lstrip()
    except OSError:
        return False
    return start.startswith("PuTTY-User-Key-File") or start.startswith(KEY_START) and bool(KEY_LINE.search(start)) \
        or key_inside(path)


def shows(verb, args):
    """The words of a command whose files it would print, or none."""
    if verb == "openssl":
        plain = {"-pubout", "-noout", "-out", "-modulus"} & set(args)
        # what is read with -in comes out again, in another dress, from every subcommand but those that sign, hash or
        # name public parts. Written to a file it is a copy, which shows nothing
        if "-in" in args and args[:1] and args[0] not in ("rsa", "ec", "pkey", "dsa", "pkcs8", "x509", "req", "dgst",
                                                          "pkeyutl", "rsautl", "s_client", "s_server", "verify", "asn1parse"):
            kept = [a for k, a in enumerate(args[:-1]) if a == "-out" and args[k + 1] not in ("-", "/dev/stdout")]
            return [] if kept else [args[k + 1] for k, a in enumerate(args[:-1]) if a == "-in"]
        return args if args[:1] in (["rsa"], ["ec"], ["pkey"], ["dsa"], ["pkcs8"]) and ("-text" in args or not plain) else []
    if verb not in PRINTERS:
        return []
    if verb in ("grep", "egrep", "fgrep", "rg", "ag") and any(
            a in ("--quiet", "--count", "--files-with-matches", "--files-without-match") or re.match(r"-[A-Za-z]*[clLq]", a)
            for a in args):
        return []
    if verb in ("grep", "egrep", "fgrep", "rg", "ag"):          # the words looked for are no file
        named = any(re.match(r"-[A-Za-z]*[ef]$|--(regexp|file)\b", a) for a in args)
        out, value = [], False
        for a in args:
            if value:
                value = False
            elif a in ("-e", "--regexp", "-A", "-B", "-C", "-m"):
                value = True
            elif a.startswith("-"):
                continue
            elif not named:
                named = True
            else:
                out.append(a)
        return out
    if verb == "head" and (args[:1] in (["-1"], ["-n1"]) or args[:2] == ["-n", "1"]):     # the header line only
        return []
    return args


# ---------- code written in the command itself (python -c, node -e, a heredoc) ----------
# the patterns below are what is looked for in that code
CODE_DELETES = later(r"""\b(?:shutil\.rmtree|os\.(?:remove|unlink|rmdir|removedirs)|(?:rm|rmdir|unlink)Sync|"""
                          r"""fs(?:\.promises)?\.(?:rm|rmdir|unlink)|FileUtils\.(?:rm|rm_r|rm_f|rm_rf|remove_dir|remove_entry(?:_secure)?)|"""
                          r"""(?:File|Dir)\.(?:delete|unlink|rmdir)|Deno\.remove(?:Sync)?|remove_tree|rmtree)\b|\.(?:unlink|rmdir|rmtree)\s*\(|"""
                          r"""(?:^|[;{]\s*)(?:unlink|rmdir)\b""", re.M)
CODE_READS = later(r"\b(?:open|read_text|read_bytes|readFileSync|readFile|createReadStream|File\.(?:read|readlines|foreach)|"
                        r"IO\.(?:read|readlines))\b")
CODE_PRINTS = later(r"\b(?:print|printf|puts|pp|say)\b|\bconsole\.\w+|\b(?:stdout|stderr)\.write|\bSTDOUT\b|\.pipe\(process\.stdout")
HOME_SAID = later(r"""process\.env(?:\.HOME\b|\[["']HOME["']\])|(?:os\.)?homedir\(\)|os\.environ(?:\.get)?[\[(]["']HOME["'][\])]|"""
                       r"""os\.getenv\(["']HOME["']\)|\$ENV\{["']?HOME["']?\}|\bENV\[["']HOME["']\]|(?:pathlib\.)?Path\.home\(\)|Dir\.home""")
QUOTED = later(r""""((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'""")


# code written against its option, or behind a cluster of them: python -Bc, -c"...", node --eval=..., perl -we
JOINED = {"python": later(r"(?s)-[bBdEhiIOPqsSuvx]*c(.*)"), "node": later(r"(?s)--(?:eval|print)=(.*)"),
          "perl": later(r"(?s)-[acnplswWXtT0]*[eE](.*)"), "ruby": later(r"(?s)-[acnplswdv0]*e(.*)")}
TAKES_VALUE = {"python": ("-W", "-X"), "node": ("-r", "--require", "--import"), "perl": ("-I", "-M"),
               "ruby": ("-I", "-r", "-C")}


def joined_code(name, args, takes):
    """The code in the interpreter's own options that is not a word of its own. It reads up to the program file."""
    out, k = [], 0
    while k < len(args) and args[k].startswith("-") and args[k] not in ("-", "--", "-m"):
        a = args[k]
        found = None if a in takes or name not in JOINED else JOINED[name].fullmatch(a)
        if found and (found.group(1) or name != "node"):
            out.append(found.group(1) or "".join(args[k + 1:k + 2]))
            k += 1 if found.group(1) else 2
        else:
            k += 2 if a in takes or a in TAKES_VALUE.get(name, ()) else 1
    return out


def code_of(verb, args, here):
    """The program text a command carries, or ""."""
    name = verb.rstrip("0123456789.")
    if name not in shell.INTERPRETERS:
        return ""
    takes = ("-c",) if name == "python" else ("-e", "-E", "--eval", "-p", "--print", "-pe", "-ne")
    return "\n".join([args[k + 1] for k, a in enumerate(args[:-1]) if a in takes] + joined_code(name, args, takes) + [here])


def home_written(code):
    """The home folder, however the code names it, as "~" joined with what follows."""
    code = HOME_SAID.sub('"~"', code)
    part = r"""["']([^"'\n]*)["']"""
    home = r"""["'](~[^"'\n]*)["']"""

    def joined(m):
        glue = "" if m.group(2) == "+" else "/"
        return '"%s"' % (m.group(1) + glue + (m.group(3).lstrip("/") if glue else m.group(3)))
    for _ in range(6):                                  # "~" + "/x", Path("~") / "x", join("~", ".ssh", "x")
        code, n = re.subn(home + r"""\s*\)?\s*([+/])\s*""" + part, joined, code, count=1)
        code, k = re.subn(r"(?<=join\()\s*" + home + r"\s*(,)\s*" + part, joined, code, count=1)
        if not n + k:
            break
    return code


def literals(code):
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in QUOTED.finditer(code)]


FROM_IMPORT = later(r"\bfrom[ \t]+os[ \t]+import[ \t]*(\([^)]*\)|[\w \t,]+)")


def bare_removes(code):
    """Python's "from os import remove" written as os.remove where it is called, so that the delete is seen."""
    for found in FROM_IMPORT.findall(code):
        for name, other in re.findall(r"\b(remove|unlink|rmdir|removedirs)\b(?:[ \t]+as[ \t]+(\w+))?", found):
            if not re.search(r"\bdef[ \t]+%s\b" % (other or name), code):
                code = re.sub(r"(?<![\w.])%s[ \t]*\(" % (other or name), lambda m: "os.%s(" % name, code)
    return code


CWD_SAID = r"(?:str\(\s*(?:os\.getcwd\(\)|(?:pathlib\.)?Path\.cwd\(\))\s*\)|os\.getcwd\(\)|process\.cwd\(\)|Dir\.pwd\b)"


def under_here(code):
    """"the folder it runs in" + "/build" as the one relative path "build", so that the end of it is not read as a
    path from the top of the disk. Left as it is when the program changes folder."""
    if "chdir" in code:
        return code
    for name in re.findall(r"(?<![\w.])([A-Za-z_]\w*)\s*=\s*%s\s*(?=;|\n|$)" % CWD_SAID, code):
        if len(re.findall(r"(?<![\w.])%s\s*=(?!=)" % name, code)) == 1:
            code = re.sub(r"(?<![\w.])%s(?=\s*\+\s*[\"']/)" % name, "os.getcwd()", code)

    def one(m):
        return '"%s"' % os.path.normpath(m.group(2).lstrip("/") or ".").replace("\\", "/")
    return re.sub(CWD_SAID + r"""\s*\+\s*(["'])(/[^"'\n\\]*)\1""", one, code)


# a file named outright that program text removes, or writes over
CODE_TAKES = (
    ("delete", r"""\bshutil\.rmtree\s*\(\s*(["'])([^"'\n]+)\1"""),
    ("delete", r"""(?:\bos\.(?:remove|unlink)|\b(?:unlink|rm)Sync|\bfs(?:\.promises)?\.(?:unlink|rm)|\bFile\.(?:delete|unlink))\s*\(\s*(["'])([^"'\n]+)\1"""),
    ("delete", r"""\bPath\(\s*(["'])([^"'\n]+)\1\s*\)\s*\.unlink\("""),
    ("write", r"""\bPath\(\s*(["'])([^"'\n]+)\1\s*\)\s*\.write_(?:text|bytes)\("""),
    ("write", r"""\bwriteFileSync\(\s*(["'])([^"'\n]+)\1"""),
    ("write", r"""(?<![\w.])open\(\s*(["'])([^"'\n]+)\1\s*,\s*(?:mode\s*=\s*)?["']w[bt+]*["']"""),
)
EMPTIED_ONLY = r"""[^()\n;]*\)\s*(?:\.close\(\s*\))?\s*(?:;|\n|$)"""
LANGUAGE = {"python": "py", "node": "js", "ruby": "rb", "perl": "pl"}


def code_takes(code, verb, where):
    """[(path, "delete", "empty" or "write")] for the files a program text names and takes."""
    code, strings = shell.uncommented(code, LANGUAGE.get(verb.rstrip("0123456789."), "py"))
    out = []
    for how, pattern in CODE_TAKES:
        for m in re.finditer(pattern, code):
            if shell.quoted_at(strings, m.start()):
                continue
            bare = how == "write" and re.search(r"(?:^|[;\n])\s*$", code[:m.start()]) \
                and re.match(EMPTIED_ONLY, code[m.end():])
            out.append((shell.abspath(m.group(2), where), "empty" if bare else how))
    return out


def forced_link(verb, args, where):
    """The file "ln -f" puts a link in the place of."""
    if verb != "ln" or not any(a == "--force" or re.match(r"-[A-Za-z]*f", a) for a in args):
        return []
    names = [a for a in args if not a.startswith("-")]
    path = shell.abspath(names[-1], where) if len(names) > 1 else ""
    return [path] if path and os.path.isfile(path) and not os.path.islink(path) else []


def has_work(path):
    """A file of the project that holds changes git does not have."""
    return shell.under(path, lib.project()) and os.path.isfile(path) and not os.path.islink(path) and unsaved_in(path)


def relinked(found):
    """The command read again where the line itself makes a link and then names a path through it: ".." after a
    link is counted from where the link leads. The last part of a path stays, as it may be the link itself."""
    links = {}

    def seen(word, where):
        if word.startswith(("-", "$", "`", "~")) or "/" not in word:
            return word
        parts = (word if os.path.isabs(word) else str(where).replace("\\", "/") + "/" + word).split("/")
        at, used = "/", False
        for k, part in enumerate(parts):
            if part in ("", "."):
                continue
            at = os.path.dirname(at) if part == ".." else os.path.join(at, part)
            if at in links and k < len(parts) - 1:
                at, used = links[at], True
        return at if used else word
    out = []
    for verb, args, targets, where, *rest in found:
        if links:
            args = [seen(a, where) for a in args]
            targets = [(seen(x, where), appends) for x, appends in targets]
        out.append((verb, args, targets, where, *rest))
        names = [a for a in args if not a.startswith("-")]
        if verb == "ln" and len(names) == 2 and any(a == "--symbolic" or re.match(r"-[A-Za-z]*s", a) for a in args):
            link = shell.abspath(names[1], where)
            if os.path.isdir(link):
                link = os.path.join(link, os.path.basename(names[0]))
            links[link] = os.path.normpath(os.path.join(os.path.dirname(link), names[0]))
    return out


def code_deletes(code, where):
    """The first path outside the project that the code deletes, or None."""
    code = under_here(home_written(bare_removes(code)))
    for m in CODE_DELETES.finditer(code):
        start = max(code.rfind("\n", 0, m.start()), code.rfind(";", 0, m.start())) + 1
        near = code[start:].split("\n")[0].split(";")[0]
        words = literals(near) or literals(code)        # a name kept in a variable: any path the code holds
        for w in words:
            path = re.match(r"(~|/|\.\.|[A-Za-z]:[\\/])", w)
            if path and outside(os.path.expanduser(w), where):
                return w
    return None


# a path a program reaches from its own folder: join(__dirname, "..", "dist"), os.path.join(os.path.dirname(__file__), "..")
OWN_FOLDER = later(r"""(?:[\w.]*\.)?\b(?:join|resolve)\(\s*(?:__dirname|(?:os\.path\.)?dirname\(\s*(?:os\.path\.(?:abs|real)path\("""
                        r"""\s*__file__\s*\)|__file__)\s*\))((?:\s*,\s*(?:'[^'\n]*'|"[^"\n]*"))*)\s*([,)])""")


def from_own_folder(code, folder):
    """Those paths written out whole, so that ".." is counted from the program's folder and not from the project."""
    def whole(m):
        path = os.path.normpath(os.path.join(folder, *literals(m.group(1)))).replace("\\", "/")
        return '"%s"' % path if m.group(2) == ")" else 'join("%s",' % path
    return OWN_FOLDER.sub(whole, code)


def closes(code, strings, at, comma=False):
    """Where the brackets open at "at" are closed again, or with "comma" where the first word in them ends."""
    depth = 0
    for k in range(at, min(len(code), at + 4000)):
        if code[k] in "([{}])," and not shell.quoted_at(strings, k):
            depth += 1 if code[k] in "([{" else -1 if code[k] in ")]}" else 0
            if depth <= 0 and code[k] != "," or comma and depth == 1 and code[k] == ",":
                return k
    return at


def script_deletes(code, where, kind, own=None):
    """code_deletes for a program file: a delete named in a comment or a string is only words, and the path
    is the one in the delete's own line or given to a name it uses, not any path the file holds."""
    code = home_written(code)
    code, strings = shell.uncommented(from_own_folder(code, own) if own else code, kind)
    for m in CODE_DELETES.finditer(code):
        if shell.quoted_at(strings, m.start()):
            continue
        start = max(code.rfind("\n", 0, m.start()), code.rfind(";", 0, m.start())) + 1
        near = code[start:].split("\n")[0].split(";")[0]
        call = re.compile(r"[ \t]*\(").match(code, m.end() - code[:m.end()].endswith("("))
        if call:                                        # a path on a line under the call: only its first word
            near = code[start:max(start + len(near), closes(code, strings, call.end() - 1, comma=True))]
        if re.search(r"""\+\s*["'/~]|["']\s*\+|\$\{|\bf["']""", near):
            continue                     # the path is put together while running: asked about, not judged here
        words = literals(near)
        names = [] if words else list(set(re.findall(r"[A-Za-z_]\w*", near)))
        looped = re.compile(r"[ \t]*([A-Za-z_]\w*)[ \t]*(?=[:)\n]|$)")     # "for t in targets": the list is elsewhere
        for name in names:                                                  # it grows by the lists looped over
            for given in re.finditer(r"(?m)\b%s\b\s*(?:=(?!=)|\bin\b|\bof\b)(.*)$" % name, code):
                opens = re.compile(r"[ \t]*[\[(]").match(code, given.start(1))       # a list over several lines
                end = max(given.end(1), closes(code, strings, opens.end() - 1)) if opens else given.end(1)
                words += literals(code[given.start(1):end])
                over = re.search(r"\b(?:in|of)$", code[given.start():given.start(1)]) and looped.match(code, given.start(1))
                if over and over.group(1) not in names:
                    names.append(over.group(1))
        for w in words:
            if re.match(r"(~|/|\.\.|[A-Za-z]:[\\/])", w) and len(w) > 1 and outside(os.path.expanduser(w), where):
                return w
    return None


def code_shows(code, where, copies=()):
    """(path, what) of a key or sign-in file the code reads and prints, or None."""
    code = home_written(code)
    if not (CODE_READS.search(code) and CODE_PRINTS.search(code)):
        return None
    for w in literals(code):
        hit = secret_at(os.path.expanduser(w), where, copies)
        if hit:
            return hit
    return None


def copied(verb, args, where, copies):
    """Adds to copies where this command puts a key or a sign-in file, so that reading it there is seen."""
    if verb not in ("cp", "mv", "install", "rsync", "ln", "scp"):
        return
    into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
    names = [a for a in args if not a.startswith("-") and a != into]
    sources, dest = (names, into) if into else (names[:-1], names[-1] if names else None)
    for source in sources if dest else []:
        hit = secret_at(source, where, copies)
        if hit:
            for to in shell.paths([dest], where):
                folded = os.path.isdir(to) or dest.endswith("/") or len(sources) > 1
                copies[lib.same(os.path.join(to, os.path.basename(hit[0])) if folded else to)] = hit[1]


# files that hold a sign-in; the programs that own them read them by themselves
SIGN_INS = (".aws/credentials", ".netrc", ".git-credentials", ".config/gh/hosts.yml",
            ".config/gcloud/application_default_credentials.json",
            # where Windows keeps them
            "_netrc", "AppData/Roaming/GitHub CLI/hosts.yml",
            "AppData/Roaming/gcloud/application_default_credentials.json")
# what names such a file without showing it, or uses a key as it is meant
USES = ("ssh", "ssh-add", "ssh-keygen", "scp", "sftp", "ssh-copy-id", "chmod", "chown", "chgrp", "ls", "stat", "test", "[",
        "rm", "echo", "printf", "mkdir", "touch", "find", "du", "basename", "dirname", "realpath", "file", "wc", "shred",
        "export", "git", "cd", "cp", "mv", "ln", "install")        # a copy shows nothing
KEY_OPTIONS = ("--key", "--cert", "-E", "-i", "--identity-file")


def homes():
    """Every folder that goes for the person's home. Windows programs ask USERPROFILE, git's shell asks HOME."""
    named = (os.path.expanduser("~"), os.environ.get("HOME"), os.environ.get("USERPROFILE"))
    return {os.path.realpath(h) for h in named if h}


def secret_file(path):
    """What this file would show: "the private key", "the sign-in file", or None."""
    # by its own name, or by what that name leads to: many keep these as links into a folder of their settings
    named = (os.path.join(home, *n.split("/")) for home in homes() for n in SIGN_INS)
    if any(lib.same(path) in (lib.same(f), lib.same(shell.followed(f))) for f in named):
        return "the sign-in file"
    if private_key(path):
        return "the private key"
    return token_lines(path)[1] if KEY_IN_SETTINGS else None


KEY_IN_SETTINGS = []        # settings_sent asks secret_at about settings files too


def secret_at(word, where, copies=()):
    """(path, what) when a word of a command names a key or a sign-in file, or a copy of one, else None."""
    if isinstance(word, shell.Script):      # a program's text is no path; code_shows reads what it names
        return None
    home = os.path.expanduser("~")
    word = re.sub(r"(?i)\$\{?env:(?:USERPROFILE|HOME)\}?|%USERPROFILE%", lambda m: home, word)     # PowerShell, cmd
    word = re.sub(r"(?i)\$\{?(?:env:)?APPDATA(?![A-Za-z0-9_])\}?|%APPDATA%", lambda m: home + "/AppData/Roaming", word)
    word = re.sub(r"\$(?:\{HOME\}|HOME(?![A-Za-z0-9_]))", lambda m: home, word)
    for w in dict.fromkeys([word, re.sub(r"^(-[A-Za-z])?[@<]", "", word), word.split("=", 1)[-1].lstrip("@<")]):
        try:
            for p in shell.paths([w], where):
                what = secret_file(p) or copies and copies.get(lib.same(p))
                if what:
                    return p, what
        except (OSError, ValueError):         # a long pattern is no file name
            continue
    return None


KEY_HEADS = tuple("-----BEGIN %sPRIVATE KEY-----" % k for k in ("", "RSA ", "OPENSSH ", "EC "))


def searched_key(verb, args, words, where):
    """A key file that a search through folders would print lines of: the words looked for must find a key's own
    first line, so that looking for anything else stays an ordinary search."""
    if verb not in ("grep", "egrep", "fgrep", "rg", "ag"):
        return None
    if verb in ("grep", "egrep", "fgrep") and not any(a == "--recursive" or re.match(r"-[A-Za-z]*[rR]", a) for a in args):
        return None
    if any(a in ("--quiet", "--count", "--files-with-matches", "--files-without-match") or re.match(r"-[A-Za-z]*[clLq]", a)
           for a in args):
        return None
    said = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-e", "--regexp")] \
        or [a for a in args if not a.startswith("-")][:1]
    fold = re.I if any(a == "--ignore-case" or re.match(r"-[A-Za-z]*i", a) for a in args) else 0
    if any(a == "--fixed-strings" or re.match(r"-[A-Za-z]*F", a) for a in args) or verb == "fgrep":
        said = [re.escape(p) for p in said]
    patterns = []
    for p in said:
        try:
            patterns.append(re.compile(p, fold))
        except re.error:
            continue
    if not patterns:
        return None
    by_head = any(p.search(head) for p in patterns for head in KEY_HEADS)
    seen = 0
    for word in words or ["."]:
        for top in shell.paths([word], where):
            for folder_, inner, names_ in os.walk(top):
                inner[:] = [n for n in inner if n not in (".git", "node_modules")]
                for n in names_:
                    seen += 1
                    if seen > 2000:
                        return None
                    path = os.path.join(folder_, n)
                    if private_key(path) and (by_head or in_key_body(path, patterns)):
                        return path, "the private key"
    return None


def in_key_body(path, patterns):
    """True when words looked for would print a line from inside the key."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            text = f.read(200000)
    except OSError:
        return False
    for line in re.split(r"\r?\n|(?:\\+[rn])+", text):
        line = line.strip()
        if re.fullmatch(r"[A-Za-z0-9+/]{16,}={0,2}", line) and any(
                m and len(m.group()) >= 8 for m in (p.search(line) for p in patterns)):
            return True
    return False


def grep_key(ti, cwd):
    """(path, what) of a key that Claude Code's Grep tool would print lines of, judged from its path and glob."""
    mode, pattern = ti.get("output_mode"), str(ti.get("pattern") or "")
    if mode in ("files_with_matches", "count"):
        return None                                          # names and numbers only, no line of a file
    top = shell.abspath(str(ti.get("path") or "."), cwd)
    if os.path.isfile(top):
        what = secret_file(top)
        return (top, what) if what else None
    globs = []
    for g in str(ti.get("glob") or "").split():
        m = re.search(r"\{([^{}]*)\}", g)
        globs += [g[:m.start()] + one + g[m.end():] for one in m.group(1).split(",")] if m else [g]
    named = [g.rsplit("/", 1)[-1] for g in globs]
    if named and not any(g in ("*", "*.*", "**") or g.startswith("!") for g in named):
        seen = 0                                             # a glob that names files: is one of them a key
        for folder_, inner, names_ in os.walk(top):
            inner[:] = [n for n in inner if n not in (".git", "node_modules")]
            for n in names_:
                seen += 1
                if seen > 2000:
                    return None
                path = os.path.join(folder_, n)
                if any(fnmatch.fnmatch(n, g) for g in named) and private_key(path):
                    return path, "the private key"
        return None
    # without "content" Claude Code shows names only; a folder search is judged when it asks for the lines
    if mode != "content" or ti.get("type"):
        return None
    return searched_key("rg", ["-e", ("(?i)" if ti.get("-i") else "") + pattern], [top], cwd)


def sent(verb, args, where):
    """The words that name a file a command hands to another computer or prints from git's store."""
    if verb == "scp":
        names_ = [a for k, a in enumerate(args) if not a.startswith("-") and not (k and args[k - 1] in KEY_OPTIONS + ("-P", "-o", "-F", "-J"))]
        return names_[:-1] if names_ and re.match(r"[^/\\]{2,}:", names_[-1]) else []
    if verb == "git":
        sub, rest = shell.git_parts(args)
        # git prints or stores any file it is handed; these subcommands only use a key, or name it
        if sub == "hash-object" and "-w" in rest or sub in ("grep", "diff") and "--no-index" in rest and sub == "grep":
            return [a for a in rest if not a.startswith("-")]
        if sub == "blame":
            return [a.split("=", 1)[1] for a in rest if a.startswith("--contents=")] + \
                [rest[k + 1] for k, a in enumerate(rest[:-1]) if a == "--contents"]
        if sub in ("show", "cat-file") and not {"--stat", "--name-only", "--name-status", "-s", "-t", "-e"} & set(rest):
            return [a.partition(":")[2] for a in rest if not a.startswith("-") and ":" in a]
    return []


def attached(verb, args):
    """Files curl takes that stand against their option: -Tfile, --data-urlencode name@file."""
    if verb != "curl":
        return []
    found = [m.group(1) for a in args for m in [re.match(r"-[sSkvfiL]*T(.+)", a) or re.match(r"--data-urlencode=[^=@]*@(.+)", a)] if m]
    for k, a in enumerate(args):                      # short options written together: -sd@file, -sF name=@file
        m = re.match(r"-[sSkvfiLgNOqI#]*d@(.+)", a) or re.match(r"-[sSkvfiLgNOqI#]*F[^=@]*=[@<](.+)", a)
        if m:
            found.append(m.group(1))
        elif k and re.match(r"-[sSkvfiLgNOqI#]+F$", args[k - 1]):
            found += re.findall(r"^[^=]*=[@<]([^;]+)", a)
    return found + [a.split("@", 1)[1] for k, a in enumerate(args) if k and args[k - 1] == "--data-urlencode"
                    and re.match(r"[^=@]*@.", a)]


def synced_key(verb, args, where):
    """A key inside a folder that rsync copies to another computer."""
    if verb != "rsync" or {"--dry-run", "--list-only"} & set(args) or any(re.match(r"-[A-Za-z]*n", a) for a in args):
        return None
    if not any(a in ("--recursive", "--archive") or re.match(r"-[A-Za-z]*[ra]", a) for a in args):
        return None
    names_, out, k = [], [], 0
    while k < len(args):
        a = args[k]
        if a in ("-e", "--rsh", "--exclude", "-f", "--filter"):
            out += args[k + 1:k + 2] if a == "--exclude" else []
            k += 1
        elif a.startswith("--exclude="):
            out.append(a.split("=", 1)[1])
        elif not a.startswith("-"):
            names_.append(a)
        k += 1
    if len(names_) < 2 or not re.match(r"[^/\\]{2,}:", names_[-1]):
        return None
    out = [p.strip("/") for p in out]
    seen = 0
    for word in names_[:-1]:
        for top in shell.paths([word], where) if not re.match(r"[^/\\]{2,}:", word) else []:
            for folder_, inner, files in os.walk(top):
                left = lambda n: any(fnmatch.fnmatch(n, p) or fnmatch.fnmatch(
                    os.path.relpath(os.path.join(folder_, n), top).replace("\\", "/"), p) for p in out)
                inner[:] = [n for n in inner if n not in (".git", "node_modules") and not left(n)]
                for n in files:
                    seen += 1
                    if seen > 2000:
                        return None
                    if not left(n) and private_key(os.path.join(folder_, n)):
                        return os.path.join(folder_, n), "the private key"
    return None


def folder_sent(verb, args, where):
    """A key inside a folder that scp copies whole to another computer."""
    if verb != "scp" or not any(re.match(r"-[A-Za-z0-9]*r", a) for a in args):
        return None
    for word in sent(verb, args, where):
        if re.match(r"[^/\\]{2,}:", word):
            continue
        for top in shell.paths([word], where):
            for n, path in enumerate(files_in(top)):
                if n < 2000 and private_key(path):
                    return path, "the private key"
    return None


def found_handed(verb, args, where):
    """A key that "find -exec" hands to a program that prints or sends it."""
    if verb != "find":
        return None
    ran = [os.path.basename(args[k + 1]) for k, a in enumerate(args[:-1]) if a in ("-exec", "-execdir")]
    if not any(r in PRINTERS or r in ("scp", "curl", "nc", "ncat", "openssl") for r in ran):
        return None
    names_ = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-name", "-iname")]
    starts = []
    for a in args:
        if a.startswith(("-", "(", "!")):
            break
        starts.append(a)
    for word in starts or ["."]:
        for top in shell.paths([word], where):
            for n, path in enumerate(files_in(top)):
                if n >= 2000:
                    break
                if (not names_ or any(fnmatch.fnmatch(os.path.basename(path), p) for p in names_)) and private_key(path):
                    return path, "the private key"
    return None


def fed_text(cmd, verb, args, where, files=True):
    """fed_reading's text from every reading of the line (shell.ways)."""
    said = [fed_reading(cmd, verb, args, where, files, letters) for letters in shell.ways(cmd)]
    return "\n".join(dict.fromkeys(x for x in said if x))


def fed_reading(cmd, verb, args, where, files, letters):
    """What a heredoc, a here-string, echo or printf, or (with "files") cat or "<" feeds this command, else ""."""
    try:
        line, bodies = shell.clean(cmd, letters)
        parts = list(shell.segments(line))
    except ValueError:
        return ""
    marker = lambda w: re.fullmatch(r"__HD(\d+)__", w)
    heredocs = lambda words: "\n".join(bodies[int(m.group(1))] for m in map(marker, words) if m and int(m.group(1)) < len(bodies))
    for k, (words, _, _) in enumerate(parts):
        at = next((n for n, w in enumerate(words) if os.path.basename(w) == verb), None)
        if at is None or [w for w in words[at + 1:] if not re.fullmatch(r"__HD\d+__|<+", w)] != [str(a) for a in args]:
            continue
        out = [heredocs(words)]
        for n, w in enumerate(words[:-1]):
            if w == "<<<":
                out.append(words[n + 1])
            elif w == "<" and files:
                out += ["\n".join(listed_in(words[n + 1], where))]
        if k and parts[k - 1][2] in ("|", "|&") and parts[k - 1][0]:
            before, rest = os.path.basename(parts[k - 1][0][0]), parts[k - 1][0][1:]
            if before in ("echo", "printf"):
                out.append(" ".join(a for a in rest if a not in ("-n", "-e", "-E")).replace("\\n", "\n"))
            elif before == "cat":
                out.append(heredocs(rest))
                if files:
                    out += ["\n".join(listed_in(a, where)) for a in rest if not a.startswith("-") and not marker(a)]
        return "\n".join(t for t in out if t)
    return ""


def sftp_put(cmd, verb, args, where):
    """A key that an sftp batch puts on the other computer: from "-b", a heredoc, a pipe or "<"."""
    if verb != "sftp":
        return None
    batch = next((a[2:] or "".join(args[k + 1:k + 2]) for k, a in enumerate(args) if a.startswith("-b")), None)
    text = "\n".join(listed_in(batch, where)) if batch not in (None, "-") else fed_text(cmd, verb, args, where)
    for line in text.splitlines()[:200]:
        try:
            words = shlex.split(line.strip().lstrip("-@"), comments=True)
        except ValueError:
            continue
        names_ = [w for w in words[1:] if not w.startswith("-")]
        if words[:1] == ["lcd"] and names_:
            where = shell.abspath(os.path.expanduser(names_[0]), where)
        if words[:1] not in (["put"], ["reput"], ["mput"]) or not names_:
            continue
        hit = secret_at(names_[0], where)
        if hit:
            return hit
        if any(re.match(r"-[A-Za-z]*[rR]", w) for w in words[1:]):
            for top in secret_paths(names_[0], where):
                for n, path in enumerate(files_in(top)):
                    if n < 2000 and private_key(path):
                        return path, "the private key"
    return None


def files_in(top):
    for folder_, inner, files in os.walk(top):
        inner[:] = [n for n in inner if n not in (".git", "node_modules")]
        yield from (os.path.join(folder_, n) for n in files)


def listed_sent(cmd, verb, args, where):
    """A key named in the "--files-from" list of rsync or rclone, when the files go to another computer."""
    if verb not in ("rsync", "rclone") or {"--dry-run", "--list-only"} & set(args) \
            or any(re.match(r"-[A-Za-z]*n", a) for a in args):
        return None
    lists, names_, k = [], [], 0
    while k < len(args):
        a = args[k]
        if a == "--files-from":
            lists += args[k + 1:k + 2]
            k += 1
        elif a.startswith("--files-from="):
            lists.append(a.split("=", 1)[1])
        elif a in ("-e", "--rsh", "--exclude", "--include", "-f", "--filter"):
            k += 1
        elif not a.startswith("-"):
            names_.append(a)
        k += 1
    names_ = names_[1:] if verb == "rclone" else names_          # "copy", "sync", "move"
    if not lists or len(names_) < 2 or not re.match(r"[^/\\]{2,}:", names_[-1]) or re.match(r"[^/\\]{2,}:", names_[0]):
        return None
    for name in lists:
        listed = fed_text(cmd, verb, args, where).splitlines() if name == "-" else listed_in(name, where)
        for one in [n for line in listed for n in line.split("\0")][:2000]:
            hit = one.strip() and secret_at(os.path.join(names_[0], one.lstrip("/")), where)
            if hit:
                return hit
    return None


TO_ADDRESS = ("curl", "wget", "http", "https", "nc", "ncat")      # these hand a file to whoever owns an address


def shows_or_sends(verb, args):
    """False for a program that is only handed a settings file that has a key in it."""
    if verb in ("jq", "yq"):
        said = next((a for a in args if not a.startswith("-")), ".")
        return said == "." or "private" in said or "entries" in said
    return verb in PRINTERS + USES + TO_ADDRESS + ("openssl", "rsync")


def compared(args, where):
    """The files "git diff" would print whole: with --no-index, /dev/null or a path outside the project it compares
    plain files, whatever git holds. A folder stands for the files in it."""
    patch = any(a in ("-p", "-u", "--patch") or a.startswith("-U") for a in args)
    if not patch and any(a.startswith(("--stat", "--name", "--quiet", "--numstat", "--shortstat")) for a in args):
        return []
    words, plain = [a for a in args if not a.startswith("-")], "--no-index" in args
    if not plain and not any(a == "/dev/null" or a.startswith(("/", "~", "..")) and not all(
            shell.under(p, lib.project()) for p in shell.paths([a], where)) for a in words):
        return []
    out = list(words)
    for word in words:
        try:
            for path in shell.paths([word], where):
                if os.path.isdir(path):
                    for top, _, names in os.walk(path):
                        out += [os.path.join(top, n) for n in names]
                        if len(out) > 500:           # keeps the walk short
                            break
        except (OSError, ValueError):
            continue
    return out


def key_shown(found, cmd, cwd):
    """(path, what) of the first key or sign-in file a command would print or send, or None."""
    copies = {}
    for verb, args, targets, where, here, *_ in found:
        if verb in PRINTERS or verb == "openssl":
            words = shows(verb, args)
        elif verb == "git" and shell.git_parts(args)[0] == "diff":
            words = compared(shell.git_parts(args)[1], where)
        elif verb in USES:
            words = sent(verb, args, where)
        else:
            words = [a for k, a in enumerate(args) if not (k and args[k - 1] in KEY_OPTIONS) and not re.match(r"(--key|--cert)=", a)]
        for a in words + attached(verb, args) + configured(cmd, verb, args, where):
            hit = secret_at(a, where, copies)
            if hit and (shows_or_sends(verb, args) or not key_inside(hit[0])):
                return hit
        hit = synced_key(verb, args, where) or folder_sent(verb, args, where) or found_handed(verb, args, where) \
            or searched_key(verb, args, words, where) \
            or sftp_put(cmd, verb, args, where) or listed_sent(cmd, verb, args, where)
        if hit:
            return hit
        hit = code_of(verb, args, here) and code_shows(code_of(verb, args, here), where, copies)
        if hit:
            return hit
        copied(verb, args, where, copies)
    for word in re.findall(r"""\bxargs\b[^;&|\n]*?\s(?:-a\s*|--arg-file[= ])["']?([^\s;&|<>()"']+)""", cmd):
        hit = secret_at(word, cwd, copies)                 # the program xargs starts is handed what the file holds
        if hit:
            return hit
    if not re.match(r"\s*(ssh-add|ssh-keygen)\b", cmd):       # "$(<file)", "done < file", "ssh host cmd < file"
        for word in re.findall(r"""(?<![<])<(?![<(])[ \t]*["']?([^\s;&|<>()"']+)""", cmd):
            hit = secret_at(word, cwd, copies)
            if hit:
                return hit
    return None


# ---------- what a pipe carries on: a token in a settings file, and a packed key ----------
TOKEN_FIX = "Let the program read the file itself, print only the names (cut -d= -f1), or ask the person."
GREPS = ("grep", "egrep", "fgrep", "rg", "ag")
WHOLE = ("cat", "tac", "nl", "head", "tail", "less", "more", "bat", "batcat", "xxd", "od", "hexdump", "hd", "strings",
         "base64", "base32")          # these print a file as it is
ALONG = WHOLE + ("sort", "uniq", "tee")


def token_lines(path):
    """[(line, start, end)] of a settings file, and the kind of token at that place, for a known published form.
    The lines without one come with start None. Nothing for a file with no token, or one made for a test."""
    try:
        if not HOLDS_KEY.search(path) and not SETTINGS_FILE.search(path) or not os.path.isfile(path) or os.path.getsize(path) >= 200000 \
                or any(shell.under(path, t) for t in temp_folders()) or shell.under(path, lib.project()) and any(
                    MADE_FOR_TESTS.search(p) for p in os.path.relpath(path, lib.project()).replace("\\", "/").split("/")):
            return [], None
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            text = f.read().splitlines()
    except OSError:
        return [], None
    lines, kind = [], None
    for line in text:
        at = (line, None, None)
        for what, pattern in lib.SECRETS + MORE_SHAPES:
            m = what != "a private key" and re.search(pattern, line)
            if m and not m.group(0).endswith("EXAMPLE"):
                at, kind = (line, m.start(), m.end()), what
                break
        lines.append(at)
    return (lines, kind) if kind else ([], None)


def grepped(verb, args, lines):
    """The lines a search would print of these; a line it prints with the token cut off loses its mark."""
    if any(a in ("--quiet", "--count", "--files-with-matches", "--files-without-match") or re.match(r"-[A-Za-z]*[clLq]", a)
           for a in args):
        return []
    flag = lambda letter, long_: any(a == long_ or re.match(r"-[A-Za-z]*" + letter, a) for a in args)
    said = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-e", "--regexp")] or [
        a for k, a in enumerate(args) if not a.startswith("-") and not (k and args[k - 1] in ("-A", "-B", "-C", "-m"))][:1]
    if flag("F", "--fixed-strings") or verb == "fgrep":
        said = [re.escape(p) for p in said]
    else:
        said = [p.replace("\\|", "|") for p in said]
    try:
        looked = re.compile("|".join("(?:%s)" % p for p in said), re.I if flag("i", "--ignore-case") else 0)
    except re.error:
        return lines
    if flag("v", "--invert-match"):
        return [at for at in lines if not looked.search(at[0])]
    hits = [(at, looked.search(at[0])) for at in lines]
    if any(re.match(r"-[ABC]\d*$|--(after-|before-)?context", a) for a in args):
        return lines if any(m for _, m in hits) else []
    if flag("o", "--only-matching"):
        return [at for at, m in hits if m and at[1] is not None and min(m.end(), at[2]) - max(m.start(), at[1]) >= 8]
    return [at for at, m in hits if m]


def piped_on(cmd, verb, args, letters=False):
    """[(program, its words, redirect targets)]: this command and those its output is piped through."""
    try:
        parts = list(shell.segments(shell.clean(cmd, letters)[0]))
    except ValueError:
        return []
    for k, (words, _, _) in enumerate(parts):
        at = next((n for n, w in enumerate(words) if os.path.basename(w) == verb), None)
        if at is None or words[at + 1:] != [str(a) for a in args]:
            continue
        out = []
        for words_, targets, sign in parts[k:]:
            out.append((os.path.basename(words_[0]) if words_ else "", words_[1:], [t for t, _ in targets]))
            if sign not in ("|", "|&"):
                break
        out[0] = (verb, list(args), out[0][2])
        return out
    return []


JQ_PATH = r"""\.(?:(?:[A-Za-z_]\w*|\["[^"]*"\]|\[\d*\])(?:\.?(?:[A-Za-z_]\w*|\["[^"]*"\]|\[\d*\]))*)?\??"""


def jq_words(args):
    """(the filter, the files) of a jq command, or ("", []) where the filter comes from a file."""
    words, k = [], 0
    while k < len(args):
        a = args[k]
        if a in ("-f", "--from-file"):
            return "", []
        if a in ("--arg", "--argjson", "--slurpfile", "--rawfile"):
            k += 3
            continue
        if not a.startswith("-") or a == "-":
            words.append(a)
        k += 1
    return (words[0], words[1:]) if words else ("", [])


def jq_prints_token(filter_, path):
    """True when the filter is the whole file, or a plain path to a value that holds a token."""
    parts = [p.strip() for p in filter_.split(",")]
    if any(p in (".", "..", ".[]", "to_entries") for p in parts):
        return True
    try:
        if not os.path.isfile(path):
            return False
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return False
    for part in parts:
        if not re.fullmatch(JQ_PATH, part):
            continue
        values = [data]
        for name, quoted, index in re.findall(r"""([A-Za-z_]\w*)|\["([^"]*)"\]|\[(\d*)\]""", part):
            if name or quoted:
                values = [v[name or quoted] for v in values if isinstance(v, dict) and (name or quoted) in v]
            elif index:
                values = [v[int(index)] for v in values if isinstance(v, list) and int(index) < len(v)]
            else:
                values = [x for v in values if isinstance(v, (list, dict))
                          for x in (v.values() if isinstance(v, dict) else v)]
        said = "\n".join(json.dumps(v, indent=1) for v in values)
        if any(what != "a private key" and re.search(pattern, said) for what, pattern in lib.SECRETS + MORE_SHAPES):
            return True
    return False


def token_shown(found, cmd):
    """(path, what) of a settings file whose token a command would put on the screen, or None."""
    for verb, args, targets, where, *_ in found:
        if verb not in WHOLE + GREPS + ("jq",):
            continue
        pipes = [piped_on(cmd, verb, args, letters) or [(verb, args, [t for t, _ in targets])] for letters in shell.ways(cmd)]
        filter_, files = jq_words(args) if verb == "jq" else ("", None)
        for word in files if verb == "jq" else shows(verb, args):
            for path, stages in [(p, s) for p in secret_paths(word, where) for s in pipes]:
                lines, kind = token_lines(path)
                if verb == "jq" and kind and not jq_prints_token(filter_, path):
                    lines = []
                for program_, words, sent_to in stages:
                    if program_ in GREPS:
                        lines = grepped(program_, words, lines)
                    elif program_ not in ALONG + ("jq",) or program_ == "jq" and verb != "jq":
                        lines = []
                    if any(not t.startswith("/dev/") for t in sent_to) or "/dev/null" in sent_to \
                            and re.search(r"(?<![\d&])1?>\s*/dev/null|&>\s*/dev/null", cmd):
                        lines = []
                if any(at[1] is not None for at in lines):
                    return path, kind
    return None


def secret_paths(word, where):
    try:
        return shell.paths([word], where)
    except (OSError, ValueError):
        return []


def packed_key(verb, args, where):
    """A private key among what "tar" writes to its output."""
    if verb not in ("tar", "bsdtar"):
        return None
    base, names_, out, made, to, k = where, [], [], False, "-", 0
    while k < len(args):
        a = args[k]
        k += 1
        if a.startswith("--"):
            name, joined, value = a.partition("=")
            if name in ("--file", "--directory", "--exclude", "--files-from", "--exclude-from") and not joined:
                value, k = (args[k] if k < len(args) else ""), k + 1
            made = made or name == "--create"
            to = value if name == "--file" else to
            base = shell.abspath(value, base) if name == "--directory" else base
            out += [value] if name == "--exclude" else []
            names_ += [(base, n) for n in listed_in(value, where)] if name == "--files-from" else []
        elif a.startswith("-") and len(a) > 1 or k == 1:
            letters = a.lstrip("-")
            for n, letter in enumerate(letters):
                made = made or letter == "c"
                if letter not in "fCXTbI":
                    continue
                value = letters[n + 1:] if a.startswith("-") else ""
                if not value:
                    value, k = (args[k] if k < len(args) else ""), k + 1
                to = value if letter == "f" else to
                base = shell.abspath(value, base) if letter == "C" else base
                names_ += [(base, x) for x in listed_in(value, where)] if letter == "T" else []
                if a.startswith("-"):
                    break
        else:
            names_.append((base, a))
    if not made or to not in ("-", "/dev/stdout"):
        return None
    out = [p.rstrip("/") for p in out]
    left = lambda path: any(fnmatch.fnmatch(os.path.basename(path), p) or fnmatch.fnmatch(
        path.replace("\\", "/"), "*/" + p.lstrip("./")) for p in out)
    seen = 0
    for folder_, word in names_:
        for top in secret_paths(word, folder_):
            if left(top):
                continue
            if private_key(top):
                return top, "the private key"
            for inside, inner, files in os.walk(top):
                inner[:] = [n for n in inner if n not in (".git", "node_modules") and not left(os.path.join(inside, n))]
                for n in files:
                    seen += 1
                    if seen > 2000:
                        return None
                    path = os.path.join(inside, n)
                    if not left(path) and private_key(path):
                        return path, "the private key"
    return None


def listed_in(path, where):
    """The names a file lists, one a line, for "tar -T"."""
    if not os.path.isfile(shell.abspath(path, where)):
        return []
    try:
        with open(shell.abspath(path, where), encoding="utf-8", errors="replace") as f:
            return [line for line in f.read(65536).splitlines() if line]
    except OSError:
        return []


def sends_stdin(program_, words):
    """True for a command that hands what it is fed to another computer."""
    if program_ in ("nc", "ncat", "ssh"):
        return True
    if program_ == "wget":
        return any(re.match(r"--(post|body)-file=(-|/dev/stdin)$", a) for a in words)
    return program_ == "curl" and any(
        re.search(r"@-($|;)|<-($|;)|^-[sSkvfiL]*T[-.]$|^--upload-file=[-.]$", a)
        or a in ("-", ".") and k and re.match(r"-[sSkvfiL]*T$|--upload-file$", words[k - 1]) for k, a in enumerate(words))


ENVIRON = r"/proc/(?:self|thread-self|\d+|\$\$|\$\{?BASHPID\}?)/environ"
# what hands on the whole of a file it is given
HANDS_ON = ("cat", "tac", "head", "tail", "tr", "xargs", "base64", "xxd", "od", "strings", "sed", "awk", "cut", "sort",
            "nl", "tee", "gzip", "zip", "tar", "dd")
# "$(env)" and its like in the words of a sender. A filter that takes some lines ends it; one that passes all does not
INSIDE = later(r"\b(?:curl|wget|nc|ncat)\b[^;&|\n]*(?:\$\(|<\(|`)\s*(?:(?:env|printenv)(?:\s+-0)?|set|export\s+-p|"
               r"(?:declare|typeset)\s+-[px]+|(?:(?:cat\s+)?<\s*|cat\s+)" + ENVIRON + r")\s*"
               r"(?:\s*2>\s*/dev/null)?\s*(?:[)`;]|\|(?!\s*(?:grep\b|wc\b|sed\s+-n\b|awk\s+'/)))")


def every_variable(name, args):
    """True for a command that puts out every variable."""
    if name in ("env", "printenv"):
        return all(a.startswith("-") for a in args)
    if name == "set":
        return not args
    if name == "export":
        return args in ([], ["-p"])
    if name in ("declare", "typeset"):
        return all(re.match(r"-[px]+$", a) for a in args)
    return name in HANDS_ON and any(re.match(r"<?%s$" % ENVIRON, a) for a in args)


def variables_sent(cmd):
    return shell.either(cmd, lambda letters: variables_reading(cmd, letters))


def variables_reading(cmd, letters):
    """True when every variable of the computer, keys among them, is handed to curl, wget or nc to send."""
    if not re.search(r"\b(?:env|printenv|export|set|declare|typeset|environ)\b", cmd) \
            or not re.search(r"\b(?:curl|wget|nc|ncat)\b", cmd):
        return False
    if INSIDE.search(cmd):
        return True
    try:
        parts = list(shell.segments(shell.clean(cmd, letters)[0]))
    except ValueError:
        return False
    written, piped, depth = set(), False, 0    # files that hold them; they are in this pipe; open { and (
    for words, targets, sign in parts:
        while words[:1] in (["{"], ["}"], ["sudo"]):
            depth += {"{": 1, "}": -1}.get(words[0], 0)
            words = words[1:]
        depth += {"(": 1, ")": -1}.get(sign, 0)
        name, args = (os.path.basename(words[0]), words[1:]) if words else ("", [])
        sends = name in ("curl", "wget", "nc", "ncat")
        if words and every_variable(name, args):
            piped = True
        elif piped and sends and sends_stdin(name, args):
            return True
        elif name == "grep":
            piped = False
        if sends and any(re.search(r"(?:^|[@<=])%s$" % ENVIRON, a) and "://" not in a for a in args):
            return True
        if piped:
            written.update(t for t, _ in targets)
            written.update(a for a in args if name == "tee" and not a.startswith("-"))
        if sends and any(a == n or a.endswith(("@" + n, "=" + n, "<" + n)) for a in args for n in written):
            return True
        if name in ("nc", "ncat") and any(re.search(r"<\s*%s(?![\w.-])" % re.escape(n), cmd) for n in written):
            return True
        # inside a group all of it goes where the group goes
        piped = piped and (depth > 0 or sign in ("|", "|&", ")"))
    return False


def packed_and_sent(found, cmd):
    """(path, what) of a key that is packed and piped to a command that sends it away, or None."""
    for verb, args, targets, where, *_ in found:
        hit = packed_key(verb, args, where)
        for letters in shell.ways(cmd) if hit else ():
            for program_, words, _ in piped_on(cmd, verb, args, letters)[1:]:
                if sends_stdin(program_, words) or prints_back(program_, words):
                    return hit
                if program_ in ("tar", "bsdtar", "wc", "grep") or program_.endswith("sum"):
                    break
    return None


# ---------- a settings file that holds a key, sent to another computer ----------
# a person does copy his own settings file to his own server: these ask, where a question can be shown
TO_A_SERVER = ("scp", "sftp", "rsync", "rclone", "aws", "gsutil", "gcloud", "s3cmd", "azcopy", "rcp", "ssh")
THIS_HOST = r"(?:localhost|127(?:\.\d{1,3}){3}|\[::1\])"
HERE_HOST = r"(?i)(?:[a-z]+://)?(?:[^/@\s?#]*@)?%s(?::\d*)?(?:[/?#]|$)" % THIS_HOST        # an address, as curl reads it
HERE_PATH = r"(?i)(?:[^/@:\s]*@)?%s:" % THIS_HOST                                         # host:path, as scp reads it
SEND_FIX = "Send a file without the key, or let the person send it."


def uploaded(verb, args):
    """The words of curl, wget, http or https that name a file whose content goes with the request."""
    found = []
    for k, a in enumerate(args):
        if verb in ("http", "https"):
            m = re.match(r"(?:[\w.\[\]-]*(?::=|=)?@)(.+)", a)
            found += [m.group(1)] if m else []
            continue
        m = re.match(r"(--[\w-]+)(?:=(.*))?$", a, re.S) or re.match(r"-[sSkvfiLgG#]*([dFTH])(.*)$", a, re.S)
        if not m:
            continue
        option, value = m.group(1), m.group(2) or "".join(args[k + 1:k + 2])
        if verb == "wget":
            found += [value] if option in ("--post-file", "--body-file") else []
        elif option in ("T", "--upload-file"):
            found.append(value)
        elif option in ("d", "H", "--data", "--data-ascii", "--data-binary", "--json", "--header"):
            found += [value[1:]] if value.startswith("@") else []
        elif option in ("F", "--form"):
            found += re.findall(r"^[^=]*=[@<]([^;,]+)", value)
        elif option == "--data-urlencode":
            found += re.findall(r"^[^=@]*@(.+)", value)
    return found


def stays_here(program_, args):
    """True when every address the command names is this computer."""
    if any(re.match(r"-x|--proxy|--connect-to|--resolve|--config|-K|--url", a) for a in args):
        return False
    if program_ in ("nc", "ncat"):
        host = next((a for a in args if not a.startswith("-") and not a.isdigit()), "")
        return bool(re.match(HERE_HOST, host))
    if program_ in TO_A_SERVER:
        far = [a for a in args if not a.startswith("-") and re.match(r"[^/\\]{2,}(:|$)", a) and (":" in a or "@" in a)]
        return bool(far) and all(re.match(HERE_PATH, a) or re.match(HERE_HOST, a) and "://" in a or "@" in a and re.fullmatch(
            r"[^@:]*@" + THIS_HOST, a) for a in far)
    named = [a for k, a in enumerate(args) if not a.startswith(("-", "@")) and "=" not in a.split("?")[0]
             and not (k and args[k - 1] in ("-o", "--output", "-u", "--user", "-X", "--request", "-T", "--upload-file"))
             and re.match(r"(?i)([a-z]+://|localhost\b|\[::1\]|[\w-]+(\.[\w-]+)+([:/]|$))", a)]
    return bool(named) and all(re.match(HERE_HOST, a) for a in named)


def copied_up(cmd, verb, args, where):
    """(path, what) of a key or a settings file with one that a copy to another computer takes along."""
    if {"--dry-run", "--dryrun", "--list-only"} & set(args) or verb == "rsync" and any(
            re.match(r"-[A-Za-z]*n", a) for a in args):
        return None
    hit = sftp_put(cmd, verb, args, where) or listed_sent(cmd, verb, args, where)
    if hit or verb in ("sftp", "ssh"):
        return hit
    if verb == "scp":
        words = sent(verb, args, where)
    else:
        names_ = [a for a in args if not a.startswith("-")]
        far = [k for k, a in enumerate(names_) if re.match(r"[^/\\]{2,}:", a)]
        words = [a for a in names_[:far[-1]] if not re.match(r"[^/\\]{2,}:", a)] if far else []
    return next(filter(None, (secret_at(w, where) for w in words)), None)


def settings_sent(found, cmd, cwd):
    """(path, kind, asked) of a settings file that holds a key of a known form and that a command would send to
    another computer; "asked" for a copy to a server, which the person may well mean. None otherwise. The private
    keys and sign-in files are key_shown's, which is asked first."""
    hits = []
    KEY_IN_SETTINGS.append(True)
    try:
        for verb, args, targets, where, *_ in found:
            args = [a for a in args if not isinstance(a, shell.Script)]
            if verb in TO_ADDRESS + TO_A_SERVER and not stays_here(verb, args):
                files = []
                if verb in ("curl", "wget", "http", "https"):
                    files = uploaded(verb, args) + [f for a in args for f in re.findall(
                        r"""\$\(\s*(?:cat\s+|<\s*)["']?([^\s"')]+)""", a)]
                hit = next(filter(None, (secret_at(w, where) for w in files)), None)
                if not hit and verb in TO_A_SERVER:
                    hit = copied_up(cmd, verb, args, where)
                if hit:
                    hits.append((hit[0], hit[1], verb in TO_A_SERVER))
            if verb not in WHOLE + GREPS:
                continue
            for word in shows(verb, args):               # read here and piped on to a sender
                for path in secret_paths(word, where):
                    lines, kind = token_lines(path)
                    for program_, words, _ in piped_on(cmd, verb, args) if kind else []:
                        if program_ in GREPS:
                            lines = grepped(program_, words, lines)
                        elif program_ not in ALONG:
                            if sends_stdin(program_, words) and not stays_here(program_, words) \
                                    and any(at[1] is not None for at in lines):
                                hits.append((path, kind, program_ in TO_A_SERVER))
                            break
        try:
            parts = list(shell.segments(shell.clean(cmd)[0]))
        except ValueError:
            parts = []
        for words, _, _ in parts:                        # "sender < file"
            program_ = os.path.basename(words[0]) if words else ""
            for k in [k for k, w in enumerate(words[:-1]) if w == "<"]:
                rest = words[1:k] + words[k + 2:]
                if (sends_stdin(program_, rest) or program_ in ("http", "https")) and not stays_here(program_, rest):
                    hit = secret_at(words[k + 1], cwd)
                    if hit:
                        hits.append((hit[0], hit[1], program_ in TO_A_SERVER))
    finally:
        KEY_IN_SETTINGS.clear()
    return min(hits, key=lambda h: h[2], default=None)    # a stop before a question


def prints_back(program_, words):
    """True for a later stage of a pipe that shows what a packed stream held."""
    if program_ in ("tar", "bsdtar", "cpio"):
        first = words[0] if words and not words[0].startswith("-") else ""
        flags = first + effects.letters(words)
        return ("x" in flags or "--extract" in words) and ("O" in flags or "--to-stdout" in words)
    if program_ == "openssl":
        return words[:1] in (["base64"], ["enc"]) and "-out" not in words
    return program_ in ("base64", "base32", "xxd", "od", "hexdump", "strings", "cat", "uuencode")


def token_printed(verb, args):
    """True for a command that prints a stored sign-in token."""
    words = [a for a in args if not a.startswith("-")]
    if verb == "security":
        return words[:1] in (["find-generic-password"], ["find-internet-password"]) and any(
            re.match(r"-[A-Za-z]*[wg]", a) for a in args)
    if verb == "gh":
        return words[:2] == ["auth", "token"] or words[:2] == ["auth", "status"] and bool({"-t", "--show-token"} & set(args))
    if verb == "gcloud":
        return words[:1] == ["auth"] and any(w.startswith("print-") and w.endswith("-token") for w in words)
    if verb == "aws":
        return words[:2] == ["configure", "export-credentials"] or words[:2] == ["configure", "get"] and any(
            "secret" in w or "token" in w for w in words[2:])
    return False


def lets_in(path):
    """The file that names who may sign in to this computer."""
    return path.replace("\\", "/").lower().endswith("/.ssh/authorized_keys")


def new_login(verb, args, targets, where):
    """True when a command writes the list of allowed sign-ins."""
    named = [shell.abspath(t, where) for t, _ in targets]
    if verb == "tee":
        named += shell.paths(args, where)
    elif verb in ("cp", "mv", "install", "rsync", "ln"):
        found = shell.paths(args, where)
        named += found[-1:]
    elif verb == "dd":
        named += [shell.abspath(a[3:], where) for a in args if a.startswith("of=")]
    elif verb in ("sed", "perl") and any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in args):
        named += shell.paths(args, where)
    return any(lets_in(p) for p in named)


# ---------- a branch deleted by force ----------
def in_main(where, branch):
    """True when git itself shows that every change of the branch is in main already, as after a squash merge: putting
    the branch into main would change nothing. False when git cannot tell, and for work that main took out again."""
    for main in ("refs/heads/main", "refs/heads/master", "refs/remotes/origin/main", "refs/remotes/origin/master"):
        code, base = git(where, "merge-base", main, "refs/heads/" + branch)
        if code or main == "refs/heads/" + branch:
            continue
        code, out = git(where, "diff", "--name-only", "--no-renames", "-z", base.strip(), "refs/heads/" + branch)
        files = [f for f in out.split("\0") if f]
        if code or not files or not git(where, "config", "merge.default")[0]:
            continue                        # nothing changed in the end, or a merge program of someone's own decides
        top = git(where, "rev-parse", "--show-toplevel")[1].strip()
        code, out = git(top, "check-attr", "-z", "merge", "--", *files)
        if code or set(out.split("\0")[2::3]) != {"unspecified"}:
            continue
        code, merged = git(where, "merge-tree", "--write-tree", main, "refs/heads/" + branch)
        if not code and merged.split()[:1] == git(where, "rev-parse", main + "^{tree}")[1].split():
            return True
    return False


def unmerged(rest, where, piped):
    """The first branch this would delete by force that holds commits nothing else holds, or None. git branch -d
    refuses such a branch by itself, and one whose commits are elsewhere loses nothing."""
    short = "".join(a[1:] for a in rest if re.match(r"-[A-Za-z]+$", a))
    deletes = "d" in short or "D" in short or "--delete" in rest
    if not (deletes and ("D" in short or "f" in short or "--force" in rest)) or "r" in short or "--remotes" in rest:
        return None
    words = [a for a in rest if not a.startswith("-")]
    mine = git(where, "for-each-ref", "--format=%(refname:short)", "refs/heads")[1].split()
    if piped or any(c in w for w in words for c in "$`"):         # which branch is not said: any but this one
        here = git(where, "symbolic-ref", "-q", "--short", "HEAD")[1].strip()
        words = [b for b in mine if b != here]
    words = [w for w in words if w in mine]
    if not words:
        return None
    others = ["--exclude=" + w for w in words] + ["--branches", "--tags", "--remotes", "HEAD"]
    for w in words:
        code, out = git(where, "rev-list", "--max-count=1", "refs/heads/" + w, "--not", *others)
        if not code and out.strip() and not in_main(where, w):
            return w
    return None


# ---------- secrets in a commit ----------
# git's own subcommands that write no file of the work tree, and programs that only print
KEEPS_FILES = ("add", "commit", "status", "diff", "log", "show", "rev-parse", "push")
ONLY_PRINTS = ("", "cd", "echo", "printf", "cat", "true", "pwd", "ls", "head", "tail", "grep", "wc")


def added_names(found):
    """The paths every "git add" of a command names, or [] when the commit may hold a new file they do not name:
    another program or a redirect may make or move one first, and a name the shell or git may read as more than one
    file, or that does not stand there now in these very letters, says too little."""
    names = []
    for verb, args, targets, where, _, xargs, lead in found:
        sub, rest = shell.git_parts(args) if verb == "git" else ("", [])
        if xargs or any(t != "/dev/null" and not t.isdigit() for t, *_ in targets) or any(w.startswith("GIT_") for w in lead):
            return []
        if verb != "git":
            if verb not in ONLY_PRINTS:
                return []
        elif sub not in KEEPS_FILES or any(a.startswith("--output") for a in rest):
            return []
        if sub != "add":
            continue
        plain = [a for a in rest if a != "--"]
        if type(where) is not str or len(rest) != len(args) - 1 or not plain or any(
                a.startswith(("-", ":", "~")) or re.search(r"[$`{*?\[\\]|__|(^|/)\.\.(/|$)", a) for a in plain):
            return []
        for name in plain:
            full = shell.abspath(name, where)
            if not stands(full):
                return []
            names.append(full)
    return names


def stands(path):
    """True when the path is there in these very letters, up to the top of its repository. A disk that takes "KEY"
    for "key" would open it, and git's list of new files would not."""
    while not os.path.exists(os.path.join(path, ".git")):
        parent, name = os.path.split(path)
        try:
            if name and name not in os.listdir(parent):
                return False
        except OSError:
            return False
        if parent == path:
            return False
        path = parent
    return True


def committed(where, rest, adds, names=(), settings=None, forced=()):
    """The added lines a commit would hold: what is staged, and what the same command stages first. "names": the only
    paths it stages, so new files elsewhere are not read. "settings" is handed the added text of each settings file,
    where a value needs no quotes; "forced" are the ignored files "git add -f" names."""
    def added(out):
        lines, of = [], ""
        for l in out.split("\n"):
            if l.startswith("+++ "):
                of = l[4:].rstrip("\t")
            elif l.startswith("+"):
                lines.append(l[1:])
                if settings is not None and SETTINGS_FILE.search(of):
                    settings.setdefault(of, []).append(l[1:])
        return "\n".join(lines)
    text = added(git(where, "diff", "--cached", "-U0", "--no-color")[1])
    all_tracked = "--all" in rest or any(re.match(r"-[A-Za-z]*a", a) for a in rest)
    if adds or all_tracked:
        text += "\n" + added(git(where, "diff", "-U0", "--no-color")[1])
    if adds:
        top = git(where, "rev-parse", "--show-toplevel")[1].strip()
        listed = ("ls-files", "-z", "--others", "--exclude-standard")      # -z: a name with an accent stays as it is
        code, new = git(top or where, *listed, "--", *names) if names else (1, "")
        if code:                                                  # none named, or git does not take the names
            new = git(top or where, *listed)[1]
        for name in new.split("\0")[:200]:
            path = os.path.join(top or where, name)
            if name and os.path.isfile(path) and os.path.getsize(path) < 500000:
                text += "\n" + lib.read(path)
                if settings is not None and SETTINGS_FILE.search(name):
                    settings.setdefault(name, []).append(lib.read(path))
    for path in forced:
        if os.path.isfile(path) and os.path.getsize(path) < 500000:
            text += "\n" + lib.read(path)
            if settings is not None and SETTINGS_FILE.search(path):
                settings.setdefault(path, []).append(lib.read(path))
    return text


# ---------- archive-first: in the folders the person named, files are moved to the archive, not removed ----------
def archive_settings():
    """(covered folders, the archive folder's name), or None while the person has named no folder."""
    import packs
    s = packs.settings("safety")
    folders, archive = s.get("archive_first") or [], s.get("archive_to") or "archive"
    return (folders, archive) if folders else None


def files_under(path):
    """The files at or in a path that are worth keeping: what git has or would add, not what it ignores."""
    if os.path.islink(path) or not os.path.exists(path):
        return []
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    code, out = git(folder, "ls-files", "-z", "-co", "--exclude-standard", "--", path)
    if not code:
        found = [os.path.realpath(os.path.join(folder, f)) for f in out.split("\0") if f]
        found = [f for f in found if os.path.isfile(f)]
    elif os.path.isfile(path):
        found = [path]
    else:
        found = [os.path.join(top, n) for top, _, names in os.walk(path) for n in names]
    return [f for f in found if not f.endswith((".pyc", ".DS_Store"))
            and not {".git", "__pycache__", ".rulestop"} & set(f.replace("\\", "/").split("/"))]


def held(path, roots, names=()):
    """The first file this would take from a covered folder, or None."""
    if not os.path.isdir(path) and not any(shell.under(f, r) for f in (path, os.path.realpath(path)) for r in roots):
        return None                         # one file, in none of them: nothing to ask git
    return next((f for f in files_under(path) if any(shell.under(f, r) for r in roots)
                 and (not names or any(fnmatch.fnmatch(os.path.basename(f), n) for n in names))), None)


def expanded(words, where):
    return shell.paths(words, where)


def emptied(verb, args, targets, where):
    """The files this command would leave empty."""
    out = []
    silent = verb in ("", ":", "true", "__empties__") or (verb in ("echo", "printf") and all(a in ("-n", "-e", "\\n") or not a.strip() for a in args)) \
        or (verb == "cat" and args == ["/dev/null"])
    if silent:
        out += [shell.abspath(t, where) for t, appends in targets if not appends]
    if verb == "truncate" and (set(args) & {"-s0", "--size=0"} or any(a in ("-s", "--size") and args[k + 1:][:1] == ["0"] for k, a in enumerate(args))):
        out += expanded([a for a in args if a != "0"], where)
    if verb == "cp" and "/dev/null" in args[:-1]:
        out.append(shell.abspath(args[-1], where))
    if verb == "dd" and "if=/dev/null" in args:
        out += [shell.abspath(a[3:], where) for a in args if a.startswith("of=")]
    return out


def plain_switch(rest):
    """Not forced and with no "--": whether it also names no paths is read from what brought() compares."""
    return "--" not in rest and not any(a.startswith(("--force", "--discard", "--merge", "--patch", "--pathspec"))
                                        or re.match(r"-[A-Za-z]*[fBCmp]", a) for a in rest)


def brought(sub, rest, where, kept=False):
    """(the files that git would put other content in, or take away, with a switch, checkout, restore or reset; the
    commit they come from, "" for what is staged). "kept": for a switch of
    branch, only the files that HEAD does not hold, as git keeps what is committed and will not lose changes."""
    if sub not in ("switch", "checkout", "restore", "reset"):
        return [], ""
    cut = rest.index("--") if "--" in rest else len(rest)
    head, paths, words, source, new = rest[:cut], rest[cut + 1:], [], None, False
    takes = ("-s", "--source") if sub == "restore" else ("-b", "-B", "-c", "-C", "--create", "--force-create", "--orphan")
    k = 0
    while k < len(head):
        a = head[k]
        if a in takes:
            source, new, k = head[k + 1:][:1] and head[k + 1], True, k + 1
        elif sub == "restore" and a.startswith(("--source=", "-s")):
            source = a.split("=", 1)[1] if "=" in a else a[2:]
        elif a == "-" or not a.startswith("-"):
            words.append("@{-1}" if a == "-" else a)
        k += 1

    def commit(name):
        if not git(where, "rev-parse", "-q", "--verify", name + "^{commit}")[0]:
            return name
        far = git(where, "for-each-ref", "--format=%(refname)", "refs/remotes/*/" + name)[1].split()
        return far[0] if far else None
    short = "".join(a[1:] for a in head if re.match(r"-[A-Za-z]+$", a))
    if sub == "reset":
        to = (words[:1] or ["HEAD"])[0]
        compare = [to] if "--hard" in head else ["HEAD", to] if {"--keep", "--merge"} & set(head) else None
        paths = []
    elif sub == "restore":
        if ({"--staged", "-S"} & set(head)) and not shell.worktree(head):
            return [], ""
        source = source or ("HEAD" if {"--staged", "-S"} & set(head) else None)
        paths, compare = words + paths, [source] if source else []
    elif new:                                       # a branch made new: only another start point changes files
        compare = ["HEAD", words[0]] if words else None
    elif words and commit(words[0]):
        to, more = commit(words[0]), words[1:] + paths
        forced = "f" in short or {"--force", "--discard-changes"} & set(head)
        paths, compare = more, [to] if more or forced else ["HEAD", to]
    else:                                           # files put back from what is staged
        paths, compare = words + paths, [] if words + paths else None
    if compare is None or sub == "restore" and not paths:
        return [], ""
    only = ["--diff-filter=A"] if kept and compare[:1] == ["HEAD"] and len(compare) == 2 and not paths else []
    code, out = git(where, "diff", "--name-only", "--no-renames", "-z", *only, *compare, "--", *paths)
    top = git(where, "rev-parse", "--show-toplevel")[1].strip()
    files = [] if code else [os.path.realpath(os.path.join(top, f)) for f in out.split("\0") if f]
    return files, compare[-1] if compare else ""


def rows_question(cmd):
    """The question for the person before git would change rows of RULES.md, else None."""
    rules = os.path.realpath(shell.rules_file())
    if "git" not in cmd or not os.path.isfile(rules):
        return None
    try:
        found = list(shell.commands(cmd, lib.project()))
    except ValueError:
        return None
    for verb, args, _, where, *_ in found:
        if verb != "git":
            continue
        sub, rest = shell.git_parts(args)
        where = shell.git_where(args, where)
        files, source = brought(sub, rest, where)
        if source and git(where, "diff", "--quiet")[0] == lib.NOT_ASKED:
            return ("Rulestop asks you: whether this git command would change rows of RULES.md is not known, as git "
                    "was not asked here. Say yes only if you want it run.")
        if rules not in files:
            continue
        top = git(where, "rev-parse", "--show-toplevel")[1].strip()
        code, then = git(where, "show", "%s:%s" % (source, os.path.relpath(rules, os.path.realpath(top)).replace("\\", "/")))
        rows = [{m.group(1): line.rstrip("\r") for line in text.split("\n") for m in [lib.ROW.match(line)] if m}
                for text in (lib.read(rules), "" if code else then)]
        changed = sum(1 for r in set(rows[0]) | set(rows[1]) if rows[0].get(r) != rows[1].get(r))
        if changed:
            return ("Rulestop asks you: this git command would change %d row%s of RULES.md. Say yes only if you want "
                    "that now." % (changed, "" if changed == 1 else "s"))
    return None


# sed: an address, and a command that only deletes what it names
SED_ADDRESS = r"(?:\$|\d+(?:~\d+)?|/(?:\\.|[^/\\\n])*/I?)"
# each run of spaces belongs to one part only: two side by side that both may take it cost the square or cube of its length
SED_DELETE = r"\s*(?:%s\s*(?:,\s*(?:%s|[+~]\d+)\s*)?)?(?:!\s*)?d[ \t]*" % (SED_ADDRESS, SED_ADDRESS)
ONLY_DELETES = later(r"%s(?:[;\n]%s)*[;\s]*" % (SED_DELETE, SED_DELETE))


def cut_by_sed(args):
    """The words naming files that "sed -i" takes lines out of and does nothing else to. None are given when a
    backup is made, or a script substitutes, adds or comes from a file: that is an ordinary edit."""
    scripts, rest, in_place, k = [], [], False, 0
    while k < len(args):
        a = args[k]
        if a == "--":
            rest += args[k + 1:]
            break
        if a == "--in-place" or re.fullmatch(r"-[nErsz]*i", a):
            in_place = True
            k += args[k + 1:k + 2] == [""]                  # the empty suffix macOS asks for
        elif a in ("-e", "--expression") or re.fullmatch(r"-[nErsz]+e", a):
            scripts += args[k + 1:k + 2]
            k += 1
        elif a.startswith("--expression="):
            scripts.append(a.split("=", 1)[1])
        elif a.startswith("-") and len(a) > 1:
            if a.startswith(("-f", "--file", "--in-place=")) or re.match(r"-[nErsz]*i", a):
                return []
        else:
            rest.append(a)
        k += 1
    if not scripts:
        scripts, rest = rest[:1], rest[1:]
    return rest if in_place and scripts and all(ONLY_DELETES.fullmatch(t) for t in scripts) else []


def removed(verb, args, targets, where, roots):
    """A file from a covered folder that this one command would remove, move out, empty or write over, or None."""
    over = [shell.abspath(t, where) for t, appends in targets if not appends and not t.isdigit()]      # "> file"
    for path in emptied(verb, args, targets, where) + over + forced_link(verb, args, where) + shell.option_writes(verb, args, where):
        if os.path.isfile(path) and os.path.getsize(path) and held(path, roots):
            return path
    words, names = [], []
    if verb == "rsync":
        return next((h for h in (held(p, roots) for p in shell.mirrored(args, where)) if h), None)
    if verb == "find":
        words = delete_targets(verb, args)
        if "-empty" in args:
            words = []
        if not {"-o", "-not", "!"} & set(args):
            names = [args[k + 1] for k, a in enumerate(args[:-1]) if a == "-name"]
    elif verb in DELETERS:
        words = delete_targets(verb, args)
    elif verb in ("mv", "cp"):
        into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        found = expanded([a for a in args if a != into], where)
        sources, dest = (found, shell.abspath(into, where)) if into else (found[:-1], found[-1] if found else "")
        flags = [a for a in args if a.startswith("-")]
        keeps = {"--no-clobber", "--ignore-existing"} & set(flags) or any(re.match(r"-[A-Za-z]*n", a) for a in flags)
        inside = verb == "cp" and [shell.abspath(a, where) for a in args if a != into and a.endswith(("/", "/."))]
        for source in sources if dest and not keeps else []:            # written over: what was there is gone
            over = dest if inside and source in inside and os.path.isdir(source) else shell.destination(source, dest)
            for lost_ in shell.overwritten(source, over):
                if os.path.getsize(lost_) and held(lost_, roots):
                    return lost_
        built = dest and shell.under(dest, lib.project()) and BUILT & set(
            os.path.relpath(dest, lib.project()).replace("\\", "/").split("/"))        # the next build empties it
        if verb == "mv" and dest and (built or not shell.under(dest, lib.project())) and not any(shell.under(dest, r) for r in roots):
            return next((h for h in (held(s, roots) for s in sources) if h), None)
    elif verb == "tee":
        if any(a.startswith("--ap") or re.match(r"-[a-z]*a", a) for a in args):      # it adds at the end
            return None
        return next((f for f in expanded(args, where) if os.path.isfile(f) and os.path.getsize(f) and held(f, roots)), None)
    elif verb == "sed":
        return next((f for f in expanded(cut_by_sed(args), where)
                     if os.path.isfile(f) and os.path.getsize(f) and held(f, roots)), None)
    elif verb in ("sort", "curl", "wget", "tar", "bsdtar", "unzip", "ditto"):
        return next((f for f in shell.written_over(verb, args, where)
                     if os.path.isfile(f) and os.path.getsize(f) and held(f, roots)), None)
    elif verb == "git":
        sub, rest = shell.git_parts(args)
        where = shell.git_where(args, where)
        # a plain switch: only what HEAD does not hold, ignored or not (git overwrites an ignored file without a word)
        plain = sub in ("switch", "checkout") and plain_switch(rest)
        for f in brought(sub, rest, where, kept=plain)[0]:
            if os.path.lexists(f) and any(shell.under(f, r) for r in roots) and (plain or held(f, roots)):
                return f
        dry = "--dry-run" in rest or any(re.match(r"-[A-Za-z]*n", a) for a in rest)
        if sub == "rm" and not dry and "--cached" not in rest:
            words = [a for a in rest if not a.startswith("-")]
        elif sub == "clean" and not dry and any(re.match(r"-[A-Za-z]*f|--force", a) for a in rest):
            flags = ["-" + c for a in rest if re.match(r"-[A-Za-z]+$", a) for c in a[1:] if c in "dxX"]
            listed = git(where, "clean", "-n", *flags, "--", *[a for a in rest if not a.startswith("-")])[1]
            return next((h for h in (held(os.path.join(where, l[len("Would remove "):]), roots)
                                     for l in listed.split("\n") if l.startswith("Would remove ")) if h), None)
    return next((h for h in (held(p, roots, names) for p in expanded(words, where)) if h), None) if words else None


def archive_first(d, tool, ti, found):
    """[(check, subject, reason, what to do)] while the person has folders named; found is the command read."""
    on = archive_settings()
    if not on:
        return []
    folders, archive = on
    roots = [shell.abspath(f, lib.project()) for f in folders + [archive]]
    path, hit = ti.get("file_path") or ti.get("notebook_path") or "", None
    if tool in ("Write", "Edit", "MultiEdit") and path:
        path = shell.abspath(path, d["cwd"])
        old = lib.read(path)
        new = ti.get("content") or ""
        if tool != "Write":
            new = old
            for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
                o = e.get("old_string") or ""
                new = new.replace(o, e.get("new_string") or "", -1 if e.get("replace_all") else 1) if o else new + (e.get("new_string") or "")
        if old.strip() and not new.strip():
            hit = held(path, roots)
    elif tool.startswith("mcp__") and re.search(r"delete|remove|unlink|trash|purge|destroy|erase|move|rename",
                                                tool.split("__")[-1], re.I):
        values = [(str(k).lower(), v) for k, v in shell.strings(ti) if 0 < len(v) < 500 and "\n" not in v]
        if beside.sort(tool) != "deletes":          # a move: only out of the project and the kept folders
            into = [shell.abspath(v, d["cwd"]) for k, v in values if k in shell.INTO]
            away = into and not any(shell.under(p, r) for p in into for r in roots + [lib.project()])
            values = [(k, v) for k, v in values if k not in shell.INTO] if away else []
        hit = next((h for h in (held(shell.abspath(v, d["cwd"]), roots) for _, v in values) if h), None)
    elif tool == "Bash":
        before = None
        for verb, args, targets, where, here, xargs, lead in found:
            hit = removed(*fed(verb, args, xargs, before, where), targets, where, roots)
            before = (verb, args)
            if hit:
                break
        if not hit:                     # "curl -O" takes the file's name from the address
            hit = next((p for _, p, _ in ways.remote_named(str(ti.get("command") or ""), d["cwd"])
                        if os.path.getsize(p) and held(p, roots)), None)
    after = None
    if tool == "Bash" and not hit:
        after = moved_then(d, str(ti.get("command") or ""), folders, roots)
    if after:
        name = os.path.relpath(after, lib.project()).replace("\\", "/")
        return [("archive-first", "Action", "it would move %s to the archive and then remove or change it there." % short_path(name),
                 "Move it and leave it there. If it really has to go, the person does it.")]
    if not hit:
        return []
    name = os.path.relpath(hit, lib.project()).replace("\\", "/")
    # an archive beside the file: inside every folder that holds it, so a check of the person's own on one of those
    # lets the move through, and nothing leaves what protects it
    todo = "The person does it."
    if archive not in name.split("/")[:-1]:
        word = shlex.quote(os.path.join(os.path.dirname(name), archive).replace("\\", "/"))
        todo = ("Move it to %s/ instead (mkdir -p %s, then git mv or mv it there). If it really has to go, the person does it."
                % (word, word))
    return [("archive-first", "Action", "it would remove, empty or write over %s, and in that folder the person keeps old files." % short_path(name), todo)]


def moved_then(d, cmd, folders, roots):
    """A covered file that this command moves into an archive and then removes or changes there, or None."""
    for folder in folders:
        found = []

        def keeps(path):
            hit = held(path, roots)
            found.extend([hit] if hit else [])
            return hit is not None
        entry = {"files": folder}
        if ways.moved_then(entry, d, cmd, keeps) or (d.get("powershell") and ways.moved_then(entry, d, shell.ps_as_bash(cmd), keeps)):
            return found[0] if found else None
    return None


# ---------- a key in an address: whoever owns the address reads it ----------
ADDRESSED = ("curl", "wget", "ping", "host", "dig", "nslookup", "http", "https", "xh", "lynx", "links", "w3m")
ADDRESS_FIELD = later(r"(?i)url|uri|address|query|link|href")
# A header, a user's password and a body are where a key is meant to go. A variable's name says it holds a key only
# by one whole word of it: KEYCLOAK_URL, MONKEY_HOST and NEXT_PAGE_TOKEN hold none
SECRET_WORD = later(r"(?i)(\w*(token|secret|password|passwd)|(api|access|secret|auth|private|app)?key)s?$")
NOT_SECRET = {"page", "next", "continuation", "sync", "cursor", "cache", "sort", "partition", "primary", "public", "issue",
              "project", "idempotency", "row", "object"}
NOT_A_VALUE = {"url", "uri", "host", "id", "name", "file", "path", "endpoint", "expiry", "ttl", "type"}
VARIABLE = later(r"\$\{?(?:env:)?([A-Za-z_]\w*)")
FILED = later(r"(?i)\$\([^)]*(?:\.env\b|\.aws/|\.netrc)")
# curl: letters that take no value may stand before the one that does, as in -fsSLH
BUNDLE = r"-[sSfLkvisgNqIOJ#046]*"
CURL_ASIDE = ("--header", "--user", "--proxy-user", "--oauth2-bearer", "--cert", "--key", "--cookie", "--config")
CURL_BODY = ("--data", "--data-raw", "--data-binary", "--data-ascii", "--data-urlencode", "--form", "--form-string", "--json")
WGET_ASIDE = ("--header", "--user", "--password", "--http-user", "--http-password", "--ftp-user", "--ftp-password",
              "--proxy-user", "--proxy-password")
WGET_BODY = ("--post-data", "--body-data")
HTTP_ASIDE = ("-a", "--auth", "-A", "--auth-type", "--bearer")
# the one kind of key that is posted to its own service to log in, and that service
ITS_OWN = (("GOCSPX-", ("googleapis.com", "accounts.google.com")), ("xox", ("slack.com",)))


def named_value(text):
    """True when the text fills in a variable that is named as a key or a password."""
    for name in VARIABLE.findall(text):
        words = [w.lower() for w in re.split(r"_+|(?<=[a-z0-9])(?=[A-Z])", name) if w]
        if words and words[-1] not in NOT_A_VALUE and any(
                SECRET_WORD.match(w) and not (k and words[k - 1] in NOT_SECRET) for k, w in enumerate(words)):
            return True
    return False


def parts_sent(verb, args):
    """(text, "address" or "body") for each word of a command that goes to whoever it calls."""
    if verb in ("http", "https", "xh"):
        first, skip = True, False
        for a in args:
            if skip or a in HTTP_ASIDE:
                skip = not skip
                continue
            if a.startswith("-") or re.fullmatch(r"[A-Z]+|get|post|put|patch|delete|head|options", a):
                continue
            item = None if first else re.match(r"[^=:@]*(==|:=|=|:|@)", a)
            first = False
            sign = item.group(1) if item else "=="
            if sign != ":":                                      # "Name:value" is a header
                yield a, "address" if sign == "==" else "body"
        return
    aside = {"curl": CURL_ASIDE, "wget": WGET_ASIDE}.get(verb, ())
    body = {"curl": CURL_BODY, "wget": WGET_BODY}.get(verb, ())
    into_address = verb == "curl" and any(a == "--get" or re.match(BUNDLE + "G", a) for a in args)
    goes = None                                                 # what the next word is, when a flag said so
    for a in args:
        if goes:
            if goes != "aside":
                yield a, "address" if into_address else goes
            goes = None
            continue
        long_, joined, value = a.partition("=")
        if long_ in aside:
            goes = None if joined else "aside"
        elif long_ in body:
            if joined:
                yield value, "address" if into_address else "body"
            else:
                goes = "body"
        elif verb == "curl" and re.match(BUNDLE + "[HubEKU]", a):
            goes = "aside" if re.fullmatch(BUNDLE + "[HubEKU]", a) else None
        elif verb == "curl" and re.match(BUNDLE + "[dF]", a):
            attached = re.sub("^" + BUNDLE + "[dF]", "", a)
            if attached:
                yield attached, "address" if into_address else "body"
            else:
                goes = "body"
        else:
            yield a, "address"


# A key can have letters or a digit touching it, as in /bot<token>. In an address it is looked for that way too.
# Telegram's own way of writing it is left to Telegram: https, this host exactly, the path's start.
OWN_BOT = later(r"(?i)\A(https://api\.telegram\.org(?::443)?(?:/file)?/bot)\d{8,10}:AA[A-Za-z0-9_-]{33}(?=[/?#]|\Z)")
BEHIND = r"\(\?<!\[(?:\\.|[^\]\\])*\]\)"                  # a pattern's "not after these"
AHEAD = (("(?![A-Z0-9])", "(?![A-Z0-9]{2})"), ("(?![A-Za-z0-9_])", "(?![A-Z0-9]{2})"),    # one more character is
         ("(?![A-Za-z0-9])", "(?![0-9a-f]{2})"), ("(?![\\w-])", ""))                        # touching, a longer run is not
WORD_ENDS = ("sk-", "sk_live_", "rk_live_", "hf_", "gh", "npm_")       # "task-...", "shelf_...", "Edinburghs_..."


def random_run(text, digit=True):
    return any(len(r) >= 20 and re.search("[a-z]", r) and re.search("[A-Z]", r) and (not digit or re.search("[0-9]", r))
               for r in re.findall("[A-Za-z0-9]+", text))


def touching_key(address):
    """The kind of a key in an address that something touches, or None."""
    for what, pattern in lib.SECRETS + MORE_SHAPES:
        if not may_fit(pattern, address):
            continue
        loose = re.sub(BEHIND, "", pattern)
        for bounded, wider in AHEAD:
            loose = loose.replace(bounded, wider)
        for m in re.finditer(loose, address):
            key, before = m.group(0), address[m.start() - 1:m.start()]
            if key.endswith("EXAMPLE") or before.isupper() and key.startswith(("ASIA", "SK")):      # EURASIA, DESK
                continue
            if before.isalpha() and key.startswith(WORD_ENDS) and not random_run(key, not key.startswith("hf_")):
                continue
            return what
    return None


def key_in(text, address=False):
    """What kind of key or password a text holds, or None."""
    text = re.sub(r"(X-Amz-Credential|AWSAccessKeyId)=(?:AKIA|ASIA)[0-9A-Z]{16}", "", text)       # a signed address names its key
    if address:
        text = OWN_BOT.sub(r"\1", text)
    for what, pattern in lib.SECRETS + MORE_SHAPES:
        m = re.search(pattern, text)
        if m and not m.group(0).endswith("EXAMPLE"):
            return what
    return touching_key(text) if address else None


def own_login(text, to):
    """True when this key is posted to this computer, or to the service it belongs to."""
    if to and all(sends.LOCAL.match(a) for a in to):
        return True
    hosts = [sends.host(a) for a in to]
    return any(mark in text and hosts and all(any(h == d or h.endswith("." + d) for d in domains) for h in hosts)
               for mark, domains in ITS_OWN)


# Google's services take their own key in the address (?key=), and Google holds that key already. Its storage is left out:
# a bucket is anybody's, and its owner can read the addresses asked for. The host is read strictly: no user part, no backslash.
GOOGLE_KEY = later(r"(?<=[?&]key=)AIza[0-9A-Za-z_-]{35}(?=[&#]|$)")
TO_GOOGLE = later(r"https://(?!\S*storage\S*\.googleapis\.com)(?:[a-z0-9-]+\.)+googleapis\.com(?::443)?/[^\s\\]*\Z", re.I)


def beside_googles_own(address):
    """The address without a Google key that goes to Google itself."""
    return GOOGLE_KEY.sub("", address) if TO_GOOGLE.match(address) else address


# the large code hosts: a token in a git address may go to one of these, to the host of a remote the project has,
# and to a host the person listed in "my_git_hosts". For any other host the person is asked
KNOWN_FORGES = ("github.com", "gitlab.com", "bitbucket.org", "codeberg.org", "huggingface.co", "dev.azure.com",
                "visualstudio.com", "git.heroku.com", "git.sr.ht")
CALLS_OUT = {"clone", "fetch", "pull", "push", "ls-remote"}
GIT_TAKES_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
URL_REWRITE = later(r"(?i)^url\.(.+)\.(?:push)?insteadof=")


def host_of(address):
    """The host of "https://user@host:port/path" or "user@host:path"; "" where it is not sure."""
    authority = re.match(r"(?:[A-Za-z][\w+.-]*://)?([^/?#]*)", address[:8000]).group(1)
    return "" if "\\" in authority else authority.rsplit("@", 1)[-1].split(":")[0].lower().rstrip(".")


def named_hosts():
    """The hosts of the project's remotes and the ones the person listed."""
    import packs
    found = {str(h).strip().lower() for h in packs.settings("safety").get("my_git_hosts") or []}
    code, out = git(lib.project(), "remote", "-v")
    if not code:
        found |= {host_of(line.split()[1]) for line in out.split("\n") if len(line.split()) > 1}
    return found - {""}


def git_key(args):
    """(kind of key, host) that a git command would hand to a server nobody named, or None."""
    k = 0
    while k < len(args) and args[k].startswith("-"):
        k += 2 if args[k] in GIT_TAKES_VALUE else 1
    if k >= len(args) or args[k] not in CALLS_OUT:
        return None
    words = [w.split("=", 1)[1] if w.startswith("-") and "=" in w else w for w in args[k + 1:]]
    given = args[:k] + args[k + 1:] + words                      # "-c url.<address>.insteadOf=x" names an address too
    words += [m.group(1) for m in map(URL_REWRITE.match, given) if m]
    for address in words:
        address = address[:8000]
        authority = re.match(r"(?:[A-Za-z][\w+.-]*://)?([^/?#]*)", address).group(1)
        if URL_REWRITE.match(address) or "://" not in address and "@" not in authority or sends.LOCAL.match(address):
            continue
        what = key_in(address, True) or (named_value(address) or FILED.search(address)) and "a key or password"
        if not what:
            continue
        host = host_of(address)
        if any(host == d or host.endswith("." + d) for d in KNOWN_FORGES) or host in named_hosts():
            continue
        return what, host or "a server it does not spell out"
    return None


def key_sent(tool, ti, found):
    if tool in ("WebFetch", "WebSearch") or tool.startswith("mcp__"):
        for k, v in shell.strings(ti):
            if "://" in v[:2000] or ADDRESS_FIELD.search(str(k)):
                what = key_in(beside_googles_own(v[:8000]), True)
                if what:
                    return what
    for verb, args, *_ in found:
        if verb not in ADDRESSED:
            continue
        sent = [(str(t)[:8000], where) for t, where in parts_sent(verb, [str(a) for a in args])]
        to = [t for t, where in sent if where == "address" and (sends.ADDRESS.match(t) or sends.LOCAL.match(t))]
        for text, where in sent:
            what = key_in(beside_googles_own(text) if where == "address" else text, where == "address")
            if where == "body" and what and own_login(text, to):
                what = None
            if not what and (FILED.search(text) or where == "address" and named_value(text)):
                what = "a key or password"
            if what:
                return what
    return None


def served(d, tool, ti):
    """Before a deploy, the files that will be served are read (served.py), when the person named their folder."""
    import packs
    settings = packs.settings("safety")
    if not settings.get("served_folders") or not packs.module("web-pages").deploying(d, tool, ti):
        return []
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.append(here)
    import served as look
    found, note = look.before_deploy(settings, str(ti.get("command") or "") if tool == "Bash" else "", d["cwd"])
    if note and note not in lib.SAID:
        lib.SAID.append(note)
    return found


# $(pwd), $PWD and the repository's top are known before the command runs
HERE = r"""\$PWD(?![A-Za-z0-9_])|\$\{PWD\}|\$\(\s*pwd\s*\)|\$\(\s*git\s+rev-parse\s+--show-toplevel\s*\)"""
SPECIAL = ("HOME", "PWD", "OLDPWD", "PATH", "IFS", "TMPDIR", "CDPATH", "SHELL", "ENV", "BASH_ENV", "CLAUDE_PROJECT_DIR")
TOP = r"""\$\(\s*git\s+rev-parse\s+--show-toplevel\s*\)"""
# anything that may change the folder, what these words mean, or give a variable another value
UNSURE = later(r"""(?<![\w.-])(cd|pushd|popd|source|eval|unset|read|readarray|mapfile|getopts|declare|typeset|local|alias|"""
               r"""function|trap|sudo|su|ssh|chroot|docker|-C|-v|--chdir|-execdir|-okdir)(?![\w.-])|(^|[;&\n]\s*)\.\s|"""
               r"""\w\s*\(\s*\)|(?<![\w])(PWD|PATH|IFS|GIT_\w+)\+?=|core\.worktree|\.git(?![\w-])|['\\]|<<""")


def spelled(cmd, cwd):
    """The command with the project's own folder written out where the line names it through $(git rev-parse
    --show-toplevel), or through a variable that the line's first words fill with this, $PWD or $(pwd). Left as it
    is, so judged as before, when anything in the line may change what these stand for."""
    if UNSURE.search(cmd):
        return cmd

    def value(found):
        if "git" not in found:
            return cwd
        code, out = git(cwd, "rev-parse", "--show-toplevel")
        return out.strip() if not code else ""

    def plain(path):
        return bool(re.fullmatch(r"[\w./-]+", path)) and ".." not in path
    # only as the first statement (after "set -e" and the like): no "if", bracket or "&&" can have skipped it
    m = re.match(r"""\s*(?:set -[\w ]+[;\n]\s*)?([A-Za-z_]\w*)=("?)(%s)(/[\w./-]*)?\2[ \t]*(?=;|&&|\n)""" % HERE, cmd)
    if m:
        name, to = m.group(1), value(m.group(3)) + (m.group(4) or "")
        if name in SPECIAL:                    # the shell and its programs read these themselves
            to = ""
        # the name stands nowhere else but where it is read: no second value, no "printf -v", no nameref
        if plain(to) and len(re.findall(r"(?<![\w$])(?<!\$\{)%s(?!\w)" % name, cmd)) == 1:
            use = r"\$(?:%s(?!\w)|\{%s\})" % (name, name)
            cmd = cmd[:m.end()] + re.sub(use, lambda _: to, cmd[m.end():])
    return re.sub(TOP + r"(?=/\w)", lambda found: value("git") if plain(value("git")) else found.group(0), cmd)


def other_writer(verb, args):
    """The files sponge, dd and "sed -i" write. None for sed when a key stands only in what it replaces: that
    takes the key out of the file."""
    if verb == "sponge":
        return [a for a in args if not a.startswith("-")]
    if verb == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if verb == "sed" and any(a.startswith("--in-place") or re.match(r"-[A-Za-z]*i", a) for a in args):
        added = [re.sub(r"(?<![A-Za-z])s([/|#,@])(?:\\.|(?!\1).)*\1", "s ", a) for a in args]
        if secret_in(" ".join(added)):
            return [a for a in args if not a.startswith("-")][1:] or ["."]
    return []


def powershell_lines(found):
    """The PowerShell a command hands to pwsh or powershell."""
    out = []
    for verb, args, *_ in found:
        if verb.lower() not in ("pwsh", "powershell", "pwsh.exe", "powershell.exe"):
            continue
        at = next((k for k, a in enumerate(args) if re.fullmatch(r"(?i)[-/]c(o(m(m(a(n(d)?)?)?)?)?)?", a)), None)
        if at is None and verb.lower().startswith("powershell") and args and not args[0].startswith("-"):
            at = -1
        if at is not None:
            out.append(" ".join(args[at + 1:]))
    return [line for line in out if line.strip()]


# ---------- the same harm, told by what the command does ----------
def as_done(found):
    """The command's parts, and beside each one that takes a file away, empties it or writes over it under another
    name, the same said plainly, so that every check for a delete or a redirect reads it."""
    out, before = [], None
    for part in found:
        verb, args, targets, where, here, xargs, lead = part
        gone, empty, over = effects.effects(verb, args)
        if verb == "git" and shell.git_parts(args)[0] == "mv":
            rest = shell.git_parts(args)[1]
            if ("-f" in rest or "--force" in rest) and not {"-n", "--dry-run"} & set(rest):
                out.append(("mv", ["-f"] + [a for a in rest if not a.startswith("-")], [], shell.git_where(args, where), "", False, lead))
        # packed, the file can be unpacked again: in the project that loses nothing, but not so outside it or
        # in a folder where old files are kept
        gone = [g for g in gone if xargs or leaves(g, where)]
        if gone or xargs and effects.taken(verb, ["x"] + args):
            out.append(("rm", ["--"] + gone, [], where, "", xargs, lead))
        if verb == "find":
            run = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-exec", "-execdir")), "")
            starts = delete_targets("find", ["-delete"] if not args or args[0].startswith("-") else
                                    args[:next((k for k, a in enumerate(args) if a.startswith("-") or a in ("(", "!")), len(args))] + ["-delete"])
            if effects.taken(os.path.basename(run), args[args.index(run) + 1:][:-1] + ["x"] if run else []) \
                    and any(leaves(x, where) for x in starts):
                out.append(("find", starts + ["-delete"], [], where, "", False, lead))
        # what git prints of an old form, written over the file by the next program, is the same as ">"
        if before and before[0] == "git" and shell.git_parts(before[1])[0] in ("show", "cat-file") \
                and any(":" in a for a in shell.git_parts(before[1])[1]):
            empty, over = empty + over, []
        if verb in ("curl", "wget"):            # fetched once more over a file of the project: read as "curl ... > file"
            far = [x for x in empty if leaves(x, where)]
            empty, over = far, over + [x for x in empty if x not in far]
        if empty:
            out.append(("__empties__", [], [(x, False) for x in empty], where, "", False, lead))
        if over:
            out.append(("__writes__", [], [(x, False) for x in over], where, "", False, lead))
        out.append(part)
        before = (verb, args)
    return out


def leaves(word, where):
    """True when taking this file away is not undone by the project: outside it, or in a folder the person keeps."""
    if outside(word, where, deep=False):          # "$f" in a loop is one file, as for rm
        return True
    on = archive_settings()
    if not on:
        return False
    roots = [shell.abspath(f, lib.project()) for f in on[0] + [on[1]]]
    return any(held(p, roots) for p in shell.paths([word], where))


def branch_taken(found, cmd):
    """The first branch a command moves or removes by the tools underneath "git branch", leaving behind commits
    found nowhere else, or None."""
    def lost_branch(repo, name, to=None):
        name = name.strip("'\" ")
        if not name or git(repo, "rev-parse", "-q", "--verify", "refs/heads/" + name)[0]:
            return None
        if to and not git(repo, "rev-parse", "-q", "--verify", to + "^{commit}")[0]:
            return name if left_behind(name, to, repo) else None
        return name if unmerged(["-D", name], repo, False) else None

    def ref_path(path):
        m = re.search(r"^(.*?)/\.git/refs/heads/(.+)$", path.replace("\\", "/"))
        return (m.group(1), m.group(2)) if m and not path.endswith(".lock") else None
    for verb, args, targets, where, *_ in found:
        written = [shell.abspath(t, where) for t, appends in targets if not appends]
        if verb in ("mv", "cp", "install"):
            names = shell.paths([a for a in args if not a.startswith("-")], where)
            renamed = names[-1:] and ref_path(names[-1]) and not os.path.exists(names[-1])     # it keeps its commits
            written += names[:-1] if verb == "mv" and not renamed else []
            written += names[-1:]
        elif verb in ("tee", "truncate"):
            written += shell.paths([a for a in args if not a.startswith("-")], where)
        for path in written:
            hit = ref_path(path)
            if hit and lost_branch(*hit):
                return hit[1]
        if verb != "git":
            continue
        sub, rest = shell.git_parts(args)
        here = shell.git_where(args, where)
        words = [a for k, a in enumerate(rest) if not a.startswith("-") and not (k and rest[k - 1] == "-m")]
        if sub == "symbolic-ref" and words[:1] and words[0].startswith("refs/heads/") \
                and (len(words) > 1 or {"-d", "--delete"} & set(rest)):
            if lost_branch(here, words[0][11:]):
                return words[0][11:]
        elif sub == "update-ref" and "--stdin" not in rest and "-d" not in rest and len(words) > 1:
            if words[0].startswith("refs/heads/") and lost_branch(here, words[0][11:], words[1]):
                return words[0][11:]
        elif sub == "update-ref" and "--stdin" in rest or sub == "fast-import" and {"--force"} & set(rest):
            text = cmd
            for source in re.findall(r"(?<![<])<(?![<(])[ \t]*([^\s;&|<>()\"']+)", cmd):
                path = shell.abspath(source, where)
                if os.path.isfile(path) and os.path.getsize(path) < 200000:
                    text += "\n" + lib.read(path)
            for name in re.findall(r"refs/heads/([^\s\\'\"\0;|&]+)", text):
                if lost_branch(here, name):
                    return name
        elif sub == "push" and words[:1] == ["."]:
            for spec in words[1:]:
                if spec.startswith(":") and lost_branch(here, spec[1:].replace("refs/heads/", "")):
                    return spec[1:]
    return None


FORCING = later(r"""(?i)\bmirror\s*(=|\s)\s*(true|yes|on|1)\b|\b(push|fetch)\s*=\s*["']?\+|\.push["']?\s+["']?\+""")
GIT_SETTINGS = later(r"(^|[/\\])(\.git[/\\]config(\.worktree)?|\.gitconfig|git[/\\]config)$")


def forcing_written(found, cmd):
    """True when one command writes git's settings so that a push forces, and pushes."""
    if "push" not in cmd or not any(v == "git" and shell.git_parts(a)[0] in ("push", "send-pack") for v, a, *_ in found):
        return False
    writes, read = False, []
    for verb, args, targets, where, *_ in found:
        named = [t for t, _ in targets]
        if verb in ("tee", "cp", "mv", "install", "ln", "sed", "perl", "dd", "__writes__") or verb.startswith("python"):
            named += [a.split("=", 1)[1] if a.startswith("of=") else a for a in args]
        if any(GIT_SETTINGS.search(shell.abspath(n, where)) for n in named if n and not n.startswith("-")):
            writes = True
            if verb in ("cp", "mv", "install", "ln"):
                read += [shell.abspath(a, where) for a in args[:-1] if not a.startswith("-")]
        if verb == "git":
            here = shell.git_where(args, where)
            for k, a in enumerate(args):
                m = re.match(r"(?i)include(if\..*)?\.path(=(.*))?$", a)
                value = m and (m.group(3) or (args[k + 1] if k + 1 < len(args) else ""))
                if value:
                    writes = True
                    base = os.path.join(here, ".git")
                    read += [shell.abspath(value, base)]
    for path in read:
        if os.path.isfile(path) and os.path.getsize(path) < 200000 and FORCING.search(lib.read(path)):
            return True
    return writes and bool(FORCING.search(re.sub(r"\\+[nrt]", " ", cmd)))     # "\n\tpush" as printf is given it


def put_back(found, cmd, ps=False):
    """True when a command puts the committed form back over work by a way "lost" cannot see: answers or a patch
    that another program feeds in."""
    fed_in = re.search(r"(\||<<<?|(?<![<])<(?![<(]))[^;&\n]*?\bgit\b[^;&|\n]*?\s(-p|--patch)\b|"
                       r"\bgit\b[^;&|\n]*?\s(-p|--patch)\b[^;&|\n]*?<", cmd)
    turned = False
    for verb, args, targets, where, *_ in found:
        sub, rest = shell.git_parts(args) if verb == "git" else ("", [])
        short = letters_of(rest if verb == "git" else args)
        here = shell.git_where(args, where) if verb == "git" else where
        dirty = lambda: git(here, "status", "--porcelain", "--untracked-files=no")[1].strip()
        if sub in ("checkout", "restore") and ("p" in short or "--patch" in rest) and fed_in and "--help" not in rest:
            staged = sub == "restore" and {"--staged", "-S"} & set(rest) and not shell.worktree(rest)
            answers_no = re.search(r"(?:echo|printf)\s+(-\S+\s+)*['\"]?[nqd]\b[^|;&]*\|\s*git\b", cmd)
            if not staged and not answers_no and dirty():
                return True
        if sub == "diff" and ("-R" in rest):
            turned = True
        applies = sub == "apply" and not {"--check", "--cached", "--stat", "--numstat", "--summary"} & set(rest)
        patches = verb in ("patch", "gpatch") and "--dry-run" not in args
        if applies and turned and "-R" not in rest and "--reverse" not in rest and dirty():
            return True
        if patches and re.search(r"\bgit\b[^;&\n]*?\bdiff\b", cmd) and (turned or "R" in short or "--reverse" in args) and dirty():
            return True
    return False


def letters_of(args):
    return effects.letters(args)


# the packers that keep the plain file when told -k, and what to say where one of them would take it away
TAKES_K = tuple(p for p in effects.PACKERS if p not in ("compress", "uncompress"))
CLEAN_BY_NAME = ("List the files with git clean -n (with the d, x or X you had) and delete the ones you mean by name, "
                 "or the person runs git clean.")
KEEP_IT = "Packing removes the plain file: add -k to keep the original."


def pre(d, tool, ti, again=False):
    """[(check, subject, reason, what to do)]"""
    cwd, out = d["cwd"], []
    ps = d.get("powershell")
    if tool == "Bash" and not again and (ps or os.name == "nt"):       # PowerShell and cmd have words of their own
        cmd = str(ti.get("command") or "")
        if ps:
            ti = dict(ti, command=shell.ps_line(cmd))
        else:                                 # a tool may call its PowerShell "Bash": read the line both ways
            out = pre(d, tool, ti, again=True)
            line = shell.ps_line(shell.slashed(cmd), False)
            seen = {c for c, *_ in out}
            if line != shell.slashed(cmd):
                out += [f for f in pre(d, tool, dict(ti, command=line), again=True) if f[0] not in seen]
            return out

    def stop(check, subject, reason, fix):
        out.append((check, subject, reason, fix))
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = shell.abspath(ti.get("file_path") or ti.get("notebook_path") or "", cwd)
        texts = [ti.get("content"), ti.get("new_string"), ti.get("new_source")]
        texts += [e.get("new_string") for e in ti.get("edits") or []]
        what = secret_in("\n".join(t for t in texts if t), path)
        if lets_in(path):
            stop("key-read", "Edit", "it would add who may sign in to this computer.", "The person does that.")
        if what and not ignored(path):
            stop("secret", "Edit", "it would write %s into a file that git would keep." % what,
                 "Read the value from the environment, or put it in a file that git ignores.")
    if beside.sort(tool) == "deletes" and tool.startswith("mcp__"):     # the same places as a shell delete
        for _, v in shell.strings(ti):
            if 0 < len(v) < 500 and "\n" not in v and os.path.lexists(shell.abspath(v, cwd)) and outside(v, cwd):
                stop("delete-outside", "Action", "it deletes outside the project folder (%s)." % short_path(v),
                     "Delete inside the project only, or ask the person to do it.")
                break
    if tool == "Grep" and ti.get("output_mode") == "content":
        path = shell.abspath(str(ti.get("path") or "."), cwd)
        lines, kind = token_lines(path) if os.path.isfile(path) else ([], None)
        args = ["-e", str(ti.get("pattern") or "")] + ["-i"] * bool(ti.get("-i")) + [
            "-" + c for c in "ABC" if ti.get("-" + c)] + ["-C"] * bool(ti.get("context")) + ["-o"] * bool(ti.get("-o"))
        if any(at[1] is not None for at in grepped("rg", args, lines)):
            stop("key-read", "Action", "it would show %s in %s." % (kind, short_path(os.path.basename(path))), TOKEN_FIX)
    hit = tool == "Grep" and grep_key(ti, cwd)
    if hit:
        stop("key-read", "Action", "it would show %s in %s." % (hit[1], short_path(os.path.basename(hit[0]))), KEY_FIX)
    reads = tool == "Read" or tool.startswith("mcp__") and beside.sort(tool) == "reads"
    for _, v in shell.strings(ti) if reads else []:
        if 0 < len(v) < 500 and "\n" not in v and (v.startswith(("/", "~", ".")) or "/" in v or os.sep in v):
            path = shell.abspath(v, cwd)
            what = secret_file(path)
            if what:
                stop("key-read", "Action", "it would show %s in %s." % (what, short_path(os.path.basename(path))), KEY_FIX)
                break
            kind = token_lines(path)[1]
            if kind:
                stop("key-read", "Action", "it would show %s in %s." % (kind, short_path(os.path.basename(path))), TOKEN_FIX)
                break
    if tool.startswith("mcp__") and beside.sort(tool) in ("changes", "unknown"):
        named = next((v for k, v in shell.strings(ti) if PATH_KEY.search(str(k)) and "\n" not in v and len(v) < 500), "")
        what = secret_in("\n".join(v for _, v in shell.strings(ti)), named)
        if what and named and not ignored(shell.abspath(named, cwd)):
            stop("secret", "Edit", "it would write %s into a file that git would keep." % what,
                 "Read the value from the environment, or put it in a file that git ignores.")
    fix = ("Leave the key out of the address. A program that needs it sends it in a header, to its own service.")
    what = tool != "Bash" and key_sent(tool, ti, [])
    if what:
        stop("key-sent", "Action", "it would put %s into an address, and whoever owns the address reads it." % what, fix)
    out += served(d, tool, ti)
    if tool != "Bash":
        return out + archive_first(d, tool, ti, [])
    # "${TMPDIR:-/tmp}" reads TMPDIR and sets nothing: the folder is the one the check knows
    cmd = spelled(re.sub(r"\$\{TMPDIR:?-/tmp/?\}", "${TMPDIR}", str(ti.get("command") or "")), cwd)
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError as e:
        found = getattr(e, "found", [])               # what could be read is still checked, under the checks for the rest
        if re.search(r"\bpush\b[^;&|\n]*\s(--force|-f)\b", cmd):
            stop("force-push", "Push", "it force pushes.", "Push without force.")
        if archive_settings() and re.search(r"(^|[;&|\n]\s*)(git\s+)?rm\s", cmd):
            stop("archive-first", "Action", "it removes files and cannot be read well enough to see which.",
                 "Write it more plainly, or move the files to the archive folder.")
        if not out and re.search(r"(?<![\w.-])(rm|rmdir|unlink|shred|del|git|publish|deploy)(?![\w.-])", cmd) or \
                not out and (ps or os.name == "nt") and PS_UNREAD.search(cmd):
            stop("wipe-work", "Action", "it cannot be read, and it holds a delete, git or publish word.",
                 "Write it more plainly, with every quote closed.")
    adds = any(v == "git" and shell.git_parts(a)[0] == "add" for v, a, *_ in found)
    writes, fresh, whole = False, [], []
    import ahead
    texts = [cmd] + ahead.texts(cmd, cwd)
    kept_tmp = folder.leaves("TMPDIR", *texts)
    named_tmp = folder.leaves("TMPDIR", *texts, unseen=False)      # for "$TMPDIR/x" written in the delete itself
    for text in texts:     # a script makes its own temporary folders too
        made = re.findall(r"""\b(\w+)=["']?\$\(mktemp(?:\s+-[dq]+)*\s*\)""", text)
        fresh += [n for n in made if len(re.findall(r"\b%s=" % n, text)) == 1]
        whole += made_from_template(text, kept_tmp)
    found = as_done(relinked(found))
    for verb, args, targets, where, here, xargs, lead in list(found):       # an editor told on its input to drop every line
        if os.path.basename(verb) in ("ed", "red") + effects.EDITORS and re.search(
                r"(?m)^\s*(%|1?\s*,\s*\$?)\s*d\s*$", fed_text(cmd, os.path.basename(verb), args, where)):
            gone = [(a, False) for a in effects.operands(args, ("-p", "-c", "--cmd")) if not a.startswith("+")]
            if gone:
                found.append((":", [], gone, where, "", False, lead))
    taken_branch = branch_taken(found, cmd)
    if taken_branch:
        stop("wipe-work", "Action", "it would move or remove the branch %s, which holds commits found nowhere else."
             % taken_branch[:80], "Use git branch -d, which refuses unmerged work, or ask the person.")
    if forcing_written(found, cmd):
        stop("force-push", "Push", "it writes git's settings so that the push forces, and pushes.",
             "Push without force. If history really has to be replaced, the person does it.")
    if put_back(found, cmd):
        stop("wipe-work", "Action", "it would put the committed form back over changes that are not committed.",
             "Commit or stash the work first, or ask the person.")
    before, stashed, gone_refs, made_refs, added, said = None, False, set(), set(), set(), {}
    forced_in, settings_to, spoken = set(), [], []
    on = None                                   # the branch an earlier part of the line switched to
    for verb, args, targets, where, here, xargs, lead in found:
        piped_from = before                     # the part in front, for what xargs hands on
        named, given = fed(verb, args, xargs, before, where)
        kept_home = "!home" not in lead
        if xargs and named in DELETERS and before and before[0] == "git":      # "git ls-files -o | xargs rm"
            listing, flags = shell.git_parts(before[1])
            short = "".join(a[1:] for a in flags if re.match(r"-[A-Za-z]+$", a))
            if listing == "ls-files" and ("o" in short or "--others" in flags) and "i" not in short and "--ignored" not in flags:
                left = git(where, "ls-files", "--others", "--exclude-standard", "--",
                           *[a for a in flags if not a.startswith("-")])[1].split("\n")
                # what stands in a build folder is made again by the next build
                if any(l.strip() and not CACHES.search(l.strip()) and not BUILT & set(os.path.relpath(
                        shell.abspath(l.strip(), where), lib.project()).replace("\\", "/").split("/")[:-1]) for l in left):
                    stop("wipe-work", "Action", "it would delete files that git does not have.",
                         "Commit or move them first, or ask the person.")
        exact = xargs and before and before[0] in ("cat", "git", "echo", "printf")     # these name the files themselves
        for check, path in thrown_out(named if exact else verb, given if exact else args, targets, where):
            stop(check, "Action", "it would lose %s, which %s." % (short_path(os.path.basename(path)), "has changes that are not committed"
                 if check == "wipe-work" else "lies outside the project folder"),
                 "Commit the work first, or ask the person." if check == "wipe-work" else "Ask the person to do it.")
        # a "cd" in a group does not take what the pipe holds: "echo x | (cd d && xargs rm)"
        before = before if verb in (shell.OVERWRITTEN, "", "cd", "pushd") and before else (verb, args)
        if named in DELETERS or named == "mv":
            if any(re.search(r"/\.git/(logs/)?refs/stash$", p.replace("\\", "/")) for p in shell.paths(given, where)) \
                    and git(where, "stash", "list")[1].strip():
                stop("wipe-work", "Action", "it throws away stashed work.", "Use git stash list and show; the person drops one.")
        for repo, branch in ref_files(named, given, where):
            if unmerged(["-D", branch], repo, False):
                stop("wipe-work", "Action", "it would delete the file of the branch %s, which holds commits found nowhere else."
                     % branch[:80], "Use git branch -d, which refuses unmerged work, or ask the person.")
        over = [p for p in emptied(verb, args, targets, where) + forced_link(verb, args, where) if has_work(p)]
        if verb == "git" and shell.git_parts(args)[0] in ("show", "cat-file") and any(":" in a for a in shell.git_parts(args)[1]):
            over += [p for p in (shell.abspath(x, where) for x, appends in targets if not appends) if has_work(p)]
        if over:
            stop("wipe-work", "Action", "it would lose %s, which has changes that are not committed." % short_path(os.path.basename(over[0])),
                 "Commit the work first, or ask the person.")
        # "-o out" is no redirect: a key in a header of the same command is not written there
        written = [] if verb in ("__writes__", "__empties__") else [t for t, _ in targets] + other_writer(verb, args)
        if verb in ("git", "awk", "gawk", "mawk", "nawk", "sed", "gsed"):
            written += shell.option_writes(verb, args, where)
        writes = writes or verb == "tee" or any(t != "/dev/null" and not t.isdigit() and not ignored(shell.abspath(t, where)) for t in written)
        if verb in ("echo", "printf"):          # there "\n" ends a line
            spoken.append(" ".join(a for a in args if not a.startswith("-")).replace("\\n", "\n"))
        if verb == "cat" and here and re.search(r"<<[^\n]*\|[^\n]*\btee\b", cmd):     # piped into tee
            spoken.append(here)
        into_ = written + ([a for a in args if not a.startswith("-")] if verb == "tee" else [])
        for t in into_:
            if SETTINGS_FILE.search(t) and not ignored(shell.abspath(t, where)):
                settings_to.append((t, here or "", verb))
        lost_at = isinstance(where, (folder.Unknown, folder.Typed))
        if lost_at and xargs and named in DELETERS:
            stop("delete-outside", "Action", LOST % "what a pipe names", FULL)
        for word in delete_targets(named, given):
            deep = named == "find" or any(a == "--recursive" or re.match(r"-[A-Za-z]*[rR]", a) for a in given)
            if outside(word, where, deep, fresh, whole, kept_home, named_tmp) or lost_at and named == "find" and folder.relative(word):
                if folder.doubtful(where, word) or lost_at and named == "find" and folder.relative(word):
                    stop("delete-outside", "Action", LOST % short_path(word), FULL)
                elif may_be_set(word, kept_home, named_tmp):
                    stop("delete-outside", "Action", SET_HERE % short_path(word), FULL)
                else:
                    stop("delete-outside", "Action", *by_variable(word, where))
                break
        gone = verb == "rsync" and not lost_at and mirror_loses(
            args, where, made_empty(found) + mktemp_folders(found, cmd)[0], made_here(found, cmd))
        if gone and gone[0] == "ask-outside":
            files = gone[1]
            out.append(("delete-outside", "Action", "it copies a folder made in this same command with --delete, so what "
                        "%s holds would be gone: %d files, such as %s." % (short_path(os.path.dirname(files[0]), 120), len(files), ", ".join(
                            short_path(os.path.basename(f), 60) for f in files[:3])),
                        "Say yes only if you want those files gone.", None, True))
        elif gone:
            check, path = gone
            stop(check, "Action", "rsync --delete would delete %s, which the source does not hold." % short_path(os.path.basename(path)),
                 "Run it without --delete, into a build folder, or ask the person. rsync -n --delete lists what would go.")
        new_one = verb == "find" and found_new(args, where)
        if new_one:
            stop("wipe-work", "Action", "it would delete %s and whatever else it finds that git does not have." % short_path(new_one),
                 "Commit or move such files first, or ask the person.")
        if verb != "git":
            if any(re.search(r"(?:^|/)\.git/logs(?:/[^?]*)?(?<!\.lock)$", p.replace("\\", "/").rstrip("/"))
                   for p in (shell.paths(delete_targets(verb, args), where) if delete_targets(verb, args) else [])):
                stop("wipe-work", "Action", "it throws away the record of where the branches were.",
                     "Leave the folder .git/logs as it is, or ask the person.")
            continue
        sub, rest = shell.git_parts(args)
        if sub in ("push", "send-pack") and dry_push(rest) and "!fed" not in lead \
                and not any(re.search(r"[$`{}*?\[]", a) for a in rest) \
                and as_written(rest, str(ti.get("command") or ""), xargs):
            continue                                    # nothing is sent, whatever force word stands beside it
        if main_moved(args, where):
            stop("force-push", "Push", ON_REMOTE, "Leave the main branch there; add new commits with a plain push, or ask the person.")
        for k, a in enumerate(args[:len(args) - len(rest) - 1] if sub else args):    # "switch -C" is not git's own
            if a == "-C" and k + 1 < len(args):
                moved = shell.abspath(args[k + 1], where)
                where = folder.Unknown(moved) if isinstance(where, folder.Unknown) and folder.relative(args[k + 1]) else moved
        if isinstance(where, (folder.Unknown, folder.Typed)) and (sub == "rm" and "--cached" not in rest or
                sub == "clean" and any(re.match(r"-[A-Za-z]*f|--force", a) for a in rest)) and not (
                "--dry-run" in rest or any(re.match(r"-[A-Za-z]*n", a) for a in rest)):
            stop("delete-outside", "Action", LOST % ("git " + sub), FULL)
        forced = any(re.match(r"(?i)remote\..*\.(push=\+|mirror=true)", a) for a in args) or sub == "config" and \
            any(re.match(r"(?i)remote\..*\.mirror$", a) and rest[k + 1:k + 2] == ["true"] or
                re.match(r"(?i)remote\..*\.push$", a) and rest[k + 1:k + 2][:1] and rest[k + 1].startswith("+")
                for k, a in enumerate(rest))
        if sub in ("push", "send-pack") and forced or sub == "config" and forced or sub in ("push", "send-pack") and ({"--mirror"} & set(rest) or "--prune" in rest and ({"--all", "--branches"} & set(rest)
                                                           or any("*" in a for a in rest)) or any(a.startswith("--force") or re.match(r"-[A-Za-z]*f", a)
                                                             or (a.startswith("+") and len(a) > 1) for a in rest)):
            stop("force-push", "Push", "a force push can erase commits on the remote.",
                 "Pull or rebase and push without force. If history really has to be replaced, the person does it.")
        if sub == "clean" and any(a.lower() == "clean.requireforce=false" for a in args):
            rest = rest + ["--force"]
        if sub == "clean" and any(a == "--interactive" or re.match(r"-[A-Za-z]*i", a) for a in rest) \
                and (re.search(r"\bclean\b[^;&|\n]*<|(?<!\|)\|(?!\|)[^;&|\n]*\bclean\b", cmd)
                     or fed_text(cmd, verb, args, where).strip()):
            # what a pipe or a heredoc answers is not read; a here-string's word stands among the names
            rest = [a for a in rest if a.startswith("-") or "<<<" not in cmd] + ["--force"]
        if sub in ("checkout", "switch"):
            named_ = [a for a in rest if not a.startswith("-")]
            if len(named_) == 1 and "--" not in rest:
                new = any(re.match(r"-[A-Za-z]*[bBcC]|--(create|force-create|orphan|detach)", a) for a in rest)
                known = not git(where, "rev-parse", "--verify", "-q", "refs/heads/" + named_[0])[0]
                on = named_[0] if known and not new else None
            else:
                on = None
        dropped_stash = stash_removed(sub, rest)
        if sub == "update-ref" and "-d" in rest and "refs/stash" in rest:       # every stash goes, as with "clear"
            sub, rest = "stash", ["clear"]
        if sub == "update-ref" and "-d" in rest:           # deleting a branch's ref is "branch -D"
            sub, rest = "branch", ["-D"] + [a[11:] for a in rest if a.startswith("refs/heads/")]
        if sub == "push":
            gone, made = pushed_refs(rest)
            if any(name in MAINS for _, name in gone):
                stop("force-push", "Push", ON_REMOTE, "Delete only a finished branch of your own; the person removes the main one.")
            gone_refs |= gone
            made_refs |= made
            if gone_refs & made_refs:
                stop("force-push", "Push", "it deletes a branch on the remote and pushes it again, which is a force push.",
                     "Pull or rebase and push without force. If history really has to be replaced, the person does it.")
        fetched = sub == "fetch" and fetched_over(rest, where)
        if fetched:
            stop("wipe-work", "Action", "it would move the branch %s and leave behind commits found nowhere else." % fetched[:80],
                 "Fetch without force, or ask the person.")
        why = dropped_now(sub, rest, git_settings(args, sub, rest, said)) or lost(sub, rest, where, stashed) \
            or xargs and lost_by_names(sub, rest, where, piped_from)
        whole_ = not why and sub in ("rebase", "reset") and dropped_whole(sub, rest, where, on)
        if whole_:
            why = "it moves the branch %s and leaves behind commits found nowhere else" % whole_[:80]
        if dropped_stash and (stashed or git(where, "stash", "list")[1].strip()):
            why = "it throws away stashed work"
        if sub == "add":
            added |= {a for a in rest if not a.startswith("-")}
            if type(where) is str and any(a == "--force" or re.match(r"-[A-Za-z]*f", a) for a in rest):
                forced_in |= {shell.abspath(a, where) for a in rest if not a.startswith("-")}
        elif sub == "rm" and "--cached" not in rest and any(re.match(r"-[A-Za-z]*f|--force", a) for a in rest):
            new = [a for a in rest if a in added and os.path.isfile(shell.abspath(a, where))]
            if new and git(where, "ls-files", "--", *new)[1].strip() == "":
                why = "it would delete %s, which git does not have yet" % short_path(new[0])
        if sub == "stash" and rest[:1] not in (["drop"], ["clear"], ["list"], ["show"], ["pop"], ["apply"]):
            code, saved = git(where, "status", "--porcelain", *([] if {"-u", "-a", "--all", "--include-untracked"} & set(rest)
                                                              else ["--untracked-files=no"]))
            stashed = stashed or code == lib.NOT_ASKED or bool(saved.strip())
        if why:        # a stash leaves untracked files where they are, so git clean is refused again after it
            stop("wipe-work", "Action", why + ".", CLEAN_BY_NAME if sub == "clean" else
                 "Commit or stash the work first, or ask the person.")
        branch = sub == "branch" and unmerged(rest, where, xargs)
        if branch:
            stop("wipe-work", "Action", "it would force-delete the branch %s, which holds commits found nowhere else." % branch[:80],
                 "Use git branch -d, which refuses unmerged work, or ask the person.")
        if sub == "commit":
            settings = {}
            what = secret_in(committed(where, rest, adds, added_names(found), settings, forced_in) + "\n" + cmd)
            what = what or next(filter(None, (secret_in("\n".join(v), k) for k, v in settings.items())), None)
            if what:
                stop("secret", "Change", "the commit would hold %s." % what,
                     "Take the value out of the file. If it was ever shared, have it replaced.")
            elif (adds or "--all" in rest or any(re.match(r"-[A-Za-z]*a", a) for a in rest)) \
                    and git(where, "diff", "--quiet")[0] == lib.NOT_ASKED:
                stop("secret", "Change", "whether the commit would hold a secret is not known: git was not asked here.",
                     "Stage the files by name in your own terminal, or ask the person.")
    what = key_sent(tool, ti, found)
    if not what and variables_sent(cmd):
        stop("key-sent", "Action", "it would send every variable of this computer, keys among them, to a server.",
             "Send only the values the server needs, each by its name, or ask the person.")
    if what:
        stop("key-sent", "Action", "it would put %s into an address, and whoever owns the address reads it." % what, fix)
    to = not what and next(filter(None, (git_key([str(a) for a in args]) for verb, args, *_ in found if verb == "git")), None)
    if to:
        out.append(("key-sent", "Action", "git would hand %s to %s, which no remote of this project and no setting of "
                    "yours names." % (to[0], short_path(to[1])), "Say yes only if that server is yours or your company's. To "
                    'name it once: "my_git_hosts" for safety in .rulestop/packs.json.', None, True))
    read = [("cat", [a or b], [], cwd, "", False, []) for a, b in re.findall(
        r"""(?i)\[(?:System\.)?IO\.File\]::(?:ReadAll\w+|ReadLines|OpenText)\(\s*(?:'([^']*)'|"([^"]*)")""", cmd)] if ps else []
    token = token_shown(found + read, cmd)
    if token:
        stop("key-read", "Action", "it would show %s in %s." % (token[1], short_path(os.path.basename(token[0]))), TOKEN_FIX)
    key = key_shown(found + read, cmd, cwd) or packed_and_sent(found, cmd)
    if key:
        stop("key-read", "Action", "it would print or send %s in %s." % (key[1], short_path(os.path.basename(key[0]))), KEY_FIX)
    sent_off = not key and settings_sent(found, cmd, cwd)
    if sent_off:
        path, kind, asked = sent_off
        name = short_path(os.path.basename(path))
        out.append(("key-read", "Action", "it would copy %s, which holds %s, to another computer." % (name, kind),
                    "Copy it only if that computer is the person's own: ask them.", None, True) if asked else
                   ("key-read", "Action", "it would send %s, which holds %s, to an address, and whoever owns the address "
                    "reads it." % (name, kind), SEND_FIX))
    for verb, args, targets, where, here, *_ in found:
        disk = disk_lost(verb, args, targets)
        if disk:
            stop("delete-outside", "Action", "it would write over the disk %s, and everything on it would be lost." % short_path(disk, 40),
                 "Leave the disk alone, or ask the person to do it.")
        if verb == "deno" and args[:1] == ["eval"]:
            gone = code_deletes("\n".join(a for a in args[1:] if not a.startswith("-")), where)
            if gone:
                stop("delete-outside", "Action", "the program text deletes outside the project folder (%s)." % short_path(gone),
                     "Delete inside the project only, or ask the person to do it.")
        if token_printed(verb, args):
            stop("key-read", "Action", "it would print a stored sign-in token.", "Let the program use it itself, or ask the person.")
        if new_login(verb, args, targets, where):
            stop("key-read", "Action", "it would add who may sign in to this computer.", "The person does that.")
        if verb.rstrip("0123456789.") in shell.INTERPRETERS:
            code = code_of(verb, args, here)
            script = next((a for a in args if isinstance(a, shell.Script)), None)
            gone = script_deletes(code, where, script.kind, os.path.dirname(script.path)) if script else code_deletes(code, where)
            if not gone and script and shell.DOES.search(code):
                gone = next((n for n in shell.handed(script, where) if outside(n, where)), None)
            if not gone and not script and not here and shell.reads_stdin(verb, args):
                gone = code_deletes(fed_text(cmd, verb, args, where, files=False), where)
            if gone:
                stop("delete-outside", "Action", "the program text deletes outside the project folder (%s)." % short_path(gone),
                     "Delete inside the project only, or ask the person to do it.")
            for path, how in [] if script else code_takes(code, verb, where):
                folder_gone = how == "delete" and os.path.isdir(path)
                if not os.path.isfile(path) and not folder_gone:
                    continue
                roots = [shell.abspath(f, lib.project()) for f in archive_settings()[0] + [archive_settings()[1]]] \
                    if archive_settings() else []
                if held(path, roots):
                    stop("archive-first", "Action", "the program text would remove, empty or write over %s, and in that folder "
                         "the person keeps old files." % short_path(os.path.relpath(path, lib.project())),
                         "Move it to the archive folder instead, or ask the person.")
                elif how != "write" and not folder_gone and has_work(path):
                    stop("wipe-work", "Action", "the program text would lose %s, which has changes that are not committed."
                         % short_path(os.path.basename(path)), "Commit the work first, or ask the person.")
            what = not script and shell.CODE_WRITES.search(code) and secret_in(code)
            if what:
                stop("secret", "Action", "the program text writes %s into a file." % what,
                     "Read the value from the environment, or put it in a file that git ignores.")
    for inner in [] if ps else powershell_lines(found):
        seen = {(c, r) for c, _, r, _ in out}
        out += [f for f in pre(dict(d, powershell=True), tool, dict(ti, command=inner)) if (f[0], f[2]) not in seen]
    out += archive_first(d, tool, ti, found)
    if any(os.path.basename(v) in TAKES_K and effects.taken(os.path.basename(v), [str(x) for x in a]) for v, a, *_ in found):
        out = [(c, s, r, f + " " + KEEP_IT if c in ("delete-outside", "archive-first") else f) for c, s, r, f in out]
    what = writes and secret_in(cmd)
    for name, here, verb in [] if what else settings_to:      # only what goes into the file, not the rest of the line
        given = [here] + (spoken if verb == "tee" else spoken[-1:] if verb in ("echo", "printf") else [])
        what = what or secret_in("\n".join(given), name)
    if what and not any(c == "secret" for c, *_ in out):
        stop("secret", "Action", "it would write %s into a file that git would keep." % what,
             "Read the value from the environment, or put it in a file that git ignores.")
    return out
# rulestop: whole
