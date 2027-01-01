#!/usr/bin/env python3
"""Looks for keys and private data in the files a site will serve: the build folder, as it is on the disk.
  served.py [FOLDER ...] [--max-mb 10]     without a folder, the ones in "served_folders" of the Safety pack
It reads and changes nothing, and never prints a key: it names the file, the kind, and a mark you can put on your list.
Exit: 0 nothing found, 1 something found, 2 there was nothing to read. The Safety pack runs the same look before a deploy."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, base64, hashlib, json, os, re, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import lib, packs, shell  # noqa: E402

MAX_MB = 10
# For each key shape the repository knows, by a mark of its pattern: a plain text that stands in every key of it, so that
# a file without one is passed at the speed of a search for a word. A shape that is new or was changed has no line here
# and is looked for in every file the slow way, until its line is added: slower, never missed.
HINTS = {"4d2c9973": ("AKIA",), "288138bf": ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_"),
         "15e25778": ("sk-", "k_live_", "AIza", "xox"), "78df5e81": ("PRIVATE KEY",), "1c8cffb5": ("GOCSPX-",),
         "0f8eac23": ("SG.",), "87e781c3": ("npm_", "pypi-AgEIcH"),
         "acd24afd": ("glpat-", "hf_", "shpat_", "shpss_", "shpca_", "shppa_", "dop_v1_"),
         "5cffa553": ("whsec_", "hooks.slack.com/services/"), "53628d0b": (":AA",), "91076315": ("SK",),
         "9b4985ae": ("gldt-", "glrt-", "glrtr-", "glptt-", "glcbt-", "gloas-"), "f4ecef27": ("doo_v1_", "dor_v1_"),
         "72acb7c5": ("ASIA",), "7be6c1c0": ("xapp-",), "13e155c3": ("sb_secret_",)}
# a whole key and not only its first line: a library that reads keys holds the line, with no key after it
BLOCK = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----(?:\\+[rn]|\s)+"
                   r"(?:[A-Za-z-]+: [^\n\\]*(?:\\+[rn]|\s)+)*"
                   r"[A-Za-z0-9+/=]{40}")
ENV_NAME = re.compile(r"(?i)^(?:\.env(?:[.-][\w.-]+)?|[\w-]+\.env)$")
ENV_SAMPLE = re.compile(r"(?i)[.-](example|sample|template|dist|defaults?)$")
# a Google key made for a browser is meant to be seen: beside its Firebase settings, or in the address of a map
BROWSER_KEY = re.compile(r"authDomain|maps\.googleapis\.com/maps/api/")
MAP_INSIDE = re.compile(r"sourceMappingURL=data:application/json[^,\s]{0,60};base64,([A-Za-z0-9+/=]+)")
MAC_HOME = re.compile(r"/Users/([A-Za-z0-9][\w.-]*)(?=[/\\])")
WINDOWS_HOME = re.compile(r"(?<=[\\/])[Uu]sers(?:\\+|/)([A-Za-z0-9][\w.-]*)(?=[/\\])")
# "/home/about/" is an ordinary page of a site, so on its own this needs a sign that it is a folder on a disk
LINUX_HOME = re.compile(r"/home/([A-Za-z0-9][\w.-]*)(?=/)")
ON_DISK = re.compile(r"file://$")
DISK_PART = re.compile(r"/(?:[^\s\"'`<>/]+/){0,8}?node_modules/")
# no person's: made-up names in a text about paths, and the build machines'
NOBODY = {"shared", "public", "default", "username", "user", "you", "yourname", "your-name", "your_name", "name", "me",
          "example", "runner", "circleci", "ubuntu", "node", "vscode", "app", "build", "builder", "gitlab-runner", "vsts"}


def mark(value):
    """What a found value goes by on the person's list. The value itself is written down nowhere."""
    return hashlib.sha256(value.encode("utf-8", "surrogateescape")).hexdigest()[:16]


def shapes():
    out = []
    for what, pattern in lib.SECRETS + packs.module("safety").MORE_SHAPES:
        out.append((what, re.compile(pattern), HINTS.get(hashlib.sha256(pattern.encode()).hexdigest()[:8])))
    return out


_starts = {}


def around(text, hint):
    """The stretch of text round each place a hint stands, with written-out line breaks made into spaces. Every shape
    goes on for 14 letters, digits, "-" or "_" at least, so a place that does not is no key; an address has "/" too."""
    if hint not in text:
        return
    if hint not in _starts:
        _starts[hint] = re.compile(re.escape(hint) + (r"[\w/-]{14}" if "/" in hint else r"[A-Za-z0-9_-]{14}"))
    for m in _starts[hint].finditer(text):
        at = m.start()
        yield at, re.sub(r"\\+[nrt]", " ", text[max(0, at - 40):at + 400])


def no_key(what, value, text, at):
    """True for what has a key's shape and is none, or is meant to be seen."""
    if value.endswith("EXAMPLE"):
        return True
    if value.startswith("sk-") and not value.startswith(("sk-ant-", "sk-proj-")):
        # "sk-loading-spinner-..." is the name of a style: short words, where a key has a long run with digits in it
        return not any(re.search(r"\d", run) for run in re.findall(r"[A-Za-z0-9]{20,}", value))
    return value.startswith("AIza") and bool(BROWSER_KEY.search(text[max(0, at - 300):at + 340]))


def keys(text, known):
    """[(what, value)]"""
    out = {}
    for what, pattern, hints in known:
        if hints == ("PRIVATE KEY",):
            if "PRIVATE KEY" in text:
                for m in BLOCK.finditer(text):
                    out.setdefault(m.group(0), what)
            continue
        if hints is None:
            for m in pattern.finditer(re.sub(r"\\+[nrt]", " ", text)):
                if not no_key(what, m.group(0), m.string, m.start()):
                    out.setdefault(m.group(0), what)
            continue
        for hint in hints:
            for at, near in around(text, hint):
                for m in pattern.finditer(near):
                    if not no_key(what, m.group(0), text, at):
                        out.setdefault(m.group(0), what)
    if text.startswith("PuTTY-User-Key-File-") and "Private-Lines:" in text:
        out[text] = "a private key"
    return [(what, value) for value, what in out.items()]


def own_homes():
    """The home folder of whoever runs this, when it is some person's own."""
    return {h for h in (os.path.expanduser("~"), os.environ.get("HOME") or "")
            if len([p for p in re.split(r"[\\/]", h) if p]) > 1 and os.path.basename(h).lower() not in NOBODY}


DRIVE = re.compile(r"(?:^|[^A-Za-z])[A-Za-z]:(?:\\+|/)$")


def starts(text, at):
    """True when a path begins here, and does not go on from a longer one."""
    return not at or not (text[at - 1].isalnum() or text[at - 1] in "_.-")


def home_paths(text, sources=False):
    """Each search begins with a plain word: one that begins with "not after a letter" tries every place of the text."""
    out = {}
    if "/Users/" in text:
        out.update({"/Users/" + m.group(1): m.group(1) for m in MAC_HOME.finditer(text) if starts(text, m.start())})
    if "sers\\" in text or ":/" in text and "sers/" in text:
        for m in WINDOWS_HOME.finditer(text):
            if DRIVE.search(text[max(0, m.start() - 6):m.start()]):
                out["\\Users\\" + m.group(1)] = m.group(1)
    if "/home/" in text:
        for m in LINUX_HOME.finditer(text):
            if not starts(text, m.start()):
                continue
            if sources or ON_DISK.search(text[max(0, m.start() - 8):m.start()]) or DISK_PART.match(text, m.end()):
                out["/home/" + m.group(1)] = m.group(1)
    out.update({h: "" for h in own_homes() if h in text and re.search(re.escape(h) + r"(?![\w.-])", text)})
    return [("the path of a home folder", value) for value, name in out.items() if name.lower() not in NOBODY]


def source_map(text):
    """What only a source map says: the names of the files it was made from."""
    try:
        data = json.loads(text.lstrip(")]}'\n"))
        parts = [data] + [s.get("map") for s in data.get("sections") or []]
        names = [str(n) for p in parts if isinstance(p, dict) for n in [p.get("sourceRoot") or ""] + (p.get("sources") or [])]
    except (ValueError, AttributeError, TypeError, RecursionError):
        return []
    ends = [(re.split(r"[\\/]", n.split("?")[0])[-1], n) for n in names]
    out = [("a source map made from a settings file (%s)" % end[:40], "map\0" + n) for end, n in ends if env_file(end)]
    return out + home_paths("\n".join(names), sources=True)


def env_file(name):
    return bool(ENV_NAME.match(name)) and not ENV_SAMPLE.search(name)


def in_text(text, name, known):
    """[(what, value)] of one file."""
    out = keys(text, known) + home_paths(text)
    if name.lower().endswith(".map"):
        out += source_map(text)
    if "sourceMappingURL=data:" in text:
        for m in MAP_INSIDE.finditer(text):
            try:
                inside = base64.b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4)).decode("latin-1")
            except ValueError:
                continue
            out += [(what + ", in the source map inside it", v) for what, v in in_text(inside, "x.map", known)]
    if env_file(name) and text.strip():
        out.append(("a settings file for keys (.env)", ".env\0" + text))
    return out


def as_text(data):
    """Every byte as one sign, so that no file is unreadable; a file in UTF-16 as what it says."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    return data.decode("latin-1")


PICTURES = re.compile(r"(?i)\.(png|jpe?g|gif|webp|avif|ico|mp4|webm|mov|mp3|wav|ogg|woff2?|ttf|otf|eot|zip|gz|br|tgz|wasm|pdf)$")


PACKED = re.compile(r"(?i)\.(zip|gz|br|zst|tgz|tar|7z|rar|bz2|xz)$")


def look(folders, allowed=(), max_mb=MAX_MB, seconds=None):
    """{"found": [(file, what, mark)], "unread": [(file, why)], "read": how many files, "gone": [a folder not there]}.
    A folder is a name in the project, or (the name to show, its full path). With a time limit, films, pictures and
    fonts come last, and what was not reached is in "unread"."""
    out, known = {"found": [], "unread": [], "read": 0, "gone": [], "listed": 0}, shapes()
    until, allowed, files = time.monotonic() + seconds if seconds else None, {str(a).strip().lower() for a in allowed}, []
    for folder in folders:
        folder, full = folder if isinstance(folder, tuple) else (folder, shell.abspath(folder, lib.project()))
        if not os.path.isdir(full):
            out["gone"].append(folder)
            continue

        def shut(e, full=full, folder=folder):
            out["unread"].append((shown(e.filename or full, full, folder), "the folder cannot be opened"))
        for where, dirs, names in os.walk(full, onerror=shut):
            for name in [d for d in dirs if os.path.islink(os.path.join(where, d))]:
                out["unread"].append((shown(os.path.join(where, name), full, folder), "a link to a folder"))
            files += [(os.path.join(where, n), full, folder) for n in names]
    files.sort(key=lambda f: bool(PICTURES.search(f[0])))
    for path, full, folder in files:
        name = shown(path, full, folder)
        if until and time.monotonic() > until:
            out["unread"].append((name, "the time was over"))
            continue
        try:
            size = os.stat(path).st_size
            if not os.path.isfile(path):
                out["unread"].append((name, "not a plain file"))
                continue
            if size > max_mb * 1024 * 1024:
                out["unread"].append((name, "too large, %.0f MB" % (size / 1048576)))
                continue
            with open(path, "rb") as f:
                text = as_text(f.read())
        except OSError as e:
            out["unread"].append((name, "it cannot be opened (%s)" % (e.strerror or type(e).__name__)))
            continue
        out["read"] += 1
        if PACKED.search(path) and not os.path.isfile(path.rpartition(".")[0]):      # unless its unpacked file is there
            out["unread"].append((name, "packed, what is inside was not looked at"))
        for what, value in dict((v, (w, v)) for w, v in in_text(text, os.path.basename(path), known)).values():
            if mark(value) in allowed:
                out["listed"] += 1
            else:
                out["found"].append((name, what, mark(value)))
    return out


def shown(path, full, folder):
    name = "%s/%s" % (folder.rstrip("/\\"), os.path.relpath(path, full).replace("\\", "/"))
    return re.sub(r"[\x00-\x1f\x7f]", "?", name)[-160:]


def few(items, most, say):
    return ", ".join(say(i) for i in items[:most]) + (" and %d more" % (len(items) - most) if len(items) > most else "")


def unread_words(unread):
    return few(unread, 5, lambda u: "%s (%s)" % u)


BUILDERS = ("hugo", "jekyll", "eleventy", "webpack", "rollup", "parcel", "esbuild", "make")
NOT_BUILDING = ("echo", "printf", "cat", "ls", "cd", "git", "rm", "test", "cp", "mv", "mkdir", "du", "zip", "tar", "rsync")
BUILD_WORD = re.compile(r"(?i)(build|generate|export)(:.*)?")


def builds(cmd, cwd):
    """True when a command also makes the files that it then deploys: what is read before it runs is not what goes out.
    A deploy's own words name a folder ("--dir build"), so there only its "--build" counts."""
    try:
        for verb, args, *_ in shell.commands(cmd, cwd):
            if shell.deploys(verb, args):
                if "--build" in args:
                    return True
            elif verb in BUILDERS or verb not in NOT_BUILDING and any(BUILD_WORD.fullmatch(a) for a in args[:4]):
                return True
    except ValueError:
        pass
    return False


SEEN = {}            # one action can be put to the checks in more than one form: the folder is read once for it


def before_deploy(settings, cmd, cwd, seconds=3):
    """(findings, a line for the person) for the Safety pack. Three seconds: the hook has eight for every check, and the
    Web pages pack may take four of them for the same deploy."""
    folders = tuple(str(f) for f in settings.get("served_folders") or [] if str(f).strip())
    if not folders:
        return [], ""
    if cmd and builds(cmd, cwd):
        return [("served", "Deploy", "this command also builds what it deploys, so the files that "
                 "will be served cannot be read before.",
                 "Run the build first. Then deploy with a command of its own that does not build again.")], ""
    key = folders, tuple(settings.get("served_allowed") or [])
    if key not in SEEN:
        SEEN[key] = look(folders, key[1], seconds=seconds)
    got, notes, out = SEEN[key], [], []
    if got["found"]:
        out.append(("served", "Deploy", "files that will be served hold what should stay private: %s."
                    % few(got["found"], 4, lambda f: "%s in %s (mark %s)" % (f[1], f[0], f[2])),
                    "Take it out and build again; a key that was ever served has to be replaced. If it is made up, or meant to "
                    'be seen, the person puts its mark in "served_allowed" for safety in .rulestop/packs.json.'))
    if got["gone"]:
        notes.append("the folder %s is not there, so what will be served was not read" % ", ".join(got["gone"]))
    if got["unread"]:
        notes.append("not read before this deploy: " + unread_words(got["unread"]))
    return out, "rulestop: %s." % "; ".join(notes) if notes else ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*", metavar="FOLDER")
    ap.add_argument("--max-mb", type=float, default=MAX_MB, help="a larger file is named and not read (default %d)" % MAX_MB)
    a = ap.parse_args(argv)
    settings = packs.settings("safety")
    folders = [(f, os.path.abspath(f)) for f in a.folders] or settings.get("served_folders") or []
    if not folders:
        print('Name the folder that will be served, or put it in "served_folders" for safety in .rulestop/packs.json.')
        return 2
    began = time.monotonic()
    got = look(folders, settings.get("served_allowed") or [], a.max_mb)
    for name, what, sign in got["found"]:
        print("%s: %s (mark %s)" % (name, what, sign))
    for name, why in got["unread"]:
        print("NOT READ %s: %s" % (name, why))
    for name in got["gone"]:
        print("There is no folder %s." % name)
    print("%d file%s read in %d ms. %s%s" % (
        got["read"], "" if got["read"] == 1 else "s", (time.monotonic() - began) * 1000,
        "%d found." % len(got["found"]) if got["found"] else "Nothing found.",
        " %d on your list let through." % got["listed"] if got["listed"] else ""))
    if got["found"]:
        print('Made up, or meant to be seen? Put its mark in "served_allowed" for safety in .rulestop/packs.json.')
    return 1 if got["found"] else 2 if not got["read"] else 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
