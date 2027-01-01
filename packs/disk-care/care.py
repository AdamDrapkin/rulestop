"""Disk care: old work copies of this project and old leftovers of Claude Code's temp folder.

Everything is kept unless each question about it has a clear answer. What cannot be read is kept. A folder has two
sides: what it holds, and what outside it still points to it (a link, a running program, a mount). Both are asked."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import glob, hashlib, json, os, re, shutil, stat, subprocess, sys, time

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))

import lib, packs

HOUR = 3600
OLD = 24 * HOUR
HOME_DEEP = 3                        # how far down your home folder links are looked for: ~/a/b/link
NAMED = re.compile(r"backup|keep|unsaved|uncommitted", re.I)
PACKAGES = ("node_modules", "__pycache__", ".DS_Store")      # ignored by git, and made again by a program
# A setting whose name says it holds a word, with a value that is one bare word: "MODE=lib" names no folder "lib".
# Any other setting may name one, so it does.
WORD_SETTING = re.compile(r"(?:(?:\w*_)?(?:MODE|LEVEL|COLOU?RS?|LANG|TERM|USER|LOGNAME)|(?:NODE|APP|RAILS|RACK)_ENV)"
                          r"=[^/:=,;\"'\s]*$")


class Cannot(Exception):
    """What is in use cannot be told."""


def uid():
    return os.getuid() if hasattr(os, "getuid") else 0


def temp_root():
    """Claude Code's temp folder of this user, or "" where its place is not known."""
    if os.name == "nt":
        return ""
    return os.path.realpath(os.path.join(os.environ.get("CLAUDE_CODE_TMPDIR") or "/tmp", "claude-%d" % uid()))


def inside(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def git(folder, *args):
    try:
        r = lib.git(folder, *args, timeout=60, errors="surrogateescape")
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return r.returncode, r.stdout


def meant(word, cwd):
    """The paths a program means by a word of its command or environment: a relative one is taken from where it
    stands, and doubled slashes and links are followed. Only what is really there counts."""
    out = []
    parts = re.split(r"[\n=:,;\"']", word) + word.split("\n")
    # one word can be a whole line of shell; there only what looks like a path, or follows -I, -L or -C, is taken
    parts += [p for p in re.split(r"[\s=:,;\"'()<>|&`]+", word) if "/" in p or p[:2] in ("-I", "-L", "-C")]
    # a path glued to its option
    parts += [re.sub(r"^-(?:[ILC]|[A-Za-z](?=.*/))", "", p) for p in parts if p.startswith("-")]
    for part in parts:
        part = part.strip()
        if part:
            full = os.path.join(cwd, part)
            if os.path.exists(full):
                out += [os.path.normpath(full), os.path.realpath(full)]
    return out


def sockets():
    """{inode: the path a unix socket was bound by, as given}, which may be a relative one."""
    try:
        with open("/proc/net/unix", encoding="utf-8", errors="surrogateescape") as f:
            rows = [line.rstrip("\n").split(None, 7) for line in f]
    except OSError:
        return {}
    return {"socket:[%s]" % r[6]: r[7] for r in rows[1:] if len(r) == 8 and not r[7].startswith("@")}


def from_proc():
    """(paths, words) of each program of this user, as Linux tells them: where it stands, what it runs, holds open and
    has mapped in; its command and its environment. What the system does not let be read is not in it."""
    names, words, bound = [], [], sockets()
    for pid in filter(str.isdigit, os.listdir("/proc")):
        at = "/proc/%s/" % pid
        try:
            if os.stat(at).st_uid != uid():
                continue
        except OSError:
            continue
        try:
            held = ["fd/" + n for n in os.listdir(at + "fd")]
        except OSError:
            held = []
        cwd = None
        for one in ["cwd", "exe"] + held:
            try:
                to = os.readlink(at + one)
            except OSError:
                continue
            names.append(to)
            if one == "cwd":
                cwd = to
            elif to in bound and cwd:
                names.append(os.path.normpath(os.path.join(cwd, bound[to])))
        try:
            with open(at + "maps", encoding="utf-8", errors="surrogateescape") as f:
                mapped = [line.rstrip("\n").split(None, 5) for line in f]
            names += [m[5] for m in mapped if len(m) == 6 and m[5].startswith("/")]
        except OSError:
            pass
        for one in ("environ", "cmdline"):
            try:
                with open(at + one, "rb") as f:
                    said = f.read().decode("utf-8", "surrogateescape").replace("\0", "\n")
                words.append(said)
                for word in said.split("\n") if cwd else []:
                    if one == "cmdline" or not WORD_SETTING.match(word):
                        names += meant(word, cwd)
            except OSError:
                pass
    return names, "\n".join(words)


def in_use():
    """(every path a program holds open, runs, maps in or stands in; every command line and environment).
    Cannot when that cannot be told."""
    if os.name == "nt":
        raise Cannot("Windows does not say which folders programs are in")
    names, lines = [], ""
    lsof = shutil.which("lsof") or ("/usr/sbin/lsof" if os.path.exists("/usr/sbin/lsof") else None)
    try:
        if lsof:
            r = subprocess.run([lsof, "-nP", "-w", "-u", str(uid()), "-F", "n"], capture_output=True, text=True,
                               errors="surrogateescape", timeout=60)
            names = [l[1:] for l in r.stdout.splitlines() if l.startswith("n/")]
        elif os.path.isdir("/proc/self/fd"):
            names = from_proc()[0]
        ps = shutil.which("ps") or "/bin/ps"
        with_env = ["-E"] if sys.platform == "darwin" else []     # Linux tells the environment in /proc
        p = subprocess.run([ps, "-axww"] + with_env + ["-o", "command="], capture_output=True, text=True,
                           errors="surrogateescape", timeout=30)
        lines = p.stdout
        if p.returncode:
            lines = ""
    except (OSError, subprocess.SubprocessError):
        names = []
    if not names or not lines.strip():
        raise Cannot("the list of running programs could not be read")
    if os.path.isdir("/proc/self/fd"):                 # on top of lsof, which does not tell an environment
        try:
            more, words = from_proc()
        except OSError:
            raise Cannot("the list of running programs could not be read")
        names, lines = names + more, lines + "\n" + words
    held = set()
    for n in names:
        while n not in held and n != os.path.dirname(n):
            held.add(n)
            n = os.path.dirname(n)
    return held, re.sub(r"/(?:\.?/)+", "/", lines)


def mentions(text, path):
    """Whether the text names this folder or something in it; "sess-10" and "sess-1.bak" are not "sess-1"."""
    return re.search(re.escape(path) + r"(?![\w~+@%-]|\.\w)", text) is not None


def used(path, use):
    held, lines = use
    short = path[len("/private"):] if path.startswith("/private/") else path
    return any(q in held or mentions(lines, q) for q in {path, short})


def linked(project):
    """[(a link, where it leads)] for the links in the project, its work copies, the temp folder and the upper levels
    of your home folder. No link is followed to look further. Cannot when the project or a copy cannot be read through."""
    def shut(e):
        if not isinstance(e, FileNotFoundError):
            raise Cannot("%s cannot be read, so what it points to is not known" % e.filename)
    places_to_look = [(project, None, shut)] + [(c["worktree"], None, shut) for c in copies(project)
                                                if os.path.isdir(c["worktree"])]
    places_to_look += [(temp_root(), None, None), (os.path.expanduser("~"), HOME_DEEP, None)]
    found = []
    for top, deep, failed in places_to_look:
        if not top or not os.path.isdir(top):
            continue
        folders = [(os.path.realpath(top), 1)]
        while folders:
            folder, level = folders.pop()
            try:
                with os.scandir(folder) as entries:       # tells a link without asking about each file again
                    for e in entries:
                        if e.is_symlink():
                            found.append((e.path, os.path.realpath(e.path)))
                        elif e.is_dir(follow_symlinks=False) and level != deep:
                            folders.append((e.path, level + 1))
            except OSError as e:
                if failed:
                    failed(e)
    return found


def pointed_at(path, links):
    """A link outside "path" that leads into it, or None."""
    real = os.path.realpath(path)
    return next((at for at, to in links if inside(to, real) and not inside(at, real)), None)


def plain(field):
    """A field of mountinfo as it is meant: a space and the like are written there as \\040."""
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), field)


def mount_table():
    """[(disk, the part of it that is mounted, where)] for every mount."""
    if not sys.platform.startswith("linux"):
        return []
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        return [(r[2], plain(r[3]), plain(r[4])) for r in (line.split(" ") for line in f)]


def mounts():
    """Every place something is mounted. A bind mount of the same disk shows nowhere else."""
    return [at for _, _, at in mount_table()]


def on_disk(path, table):
    """(disk, where "path" lies on that disk), or None."""
    under = [m for m in table if inside(path, m[2])]
    if not under:
        return None
    disk, root, at = max(reversed(under), key=lambda m: len(m[2]))       # of two on one place, the later one is seen
    return disk, os.path.normpath(os.path.join(root, os.path.relpath(path, at)))


def layers():
    """[(a folder an overlay mount is made of, where that overlay is)]. One given by a relative path is not known."""
    if not sys.platform.startswith("linux"):
        return []
    out = []
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        for line in f:
            left, _, right = line.rstrip("\n").partition(" - ")
            kind = right.split(" ")
            if kind[0] != "overlay":
                continue
            for option in kind[-1].split(","):
                name, _, value = option.partition("=")
                if name.rstrip("+") in ("lowerdir", "upperdir", "datadir"):
                    out += [(os.path.realpath(plain(v)), plain(left.split(" ")[4]))
                            for v in value.split(":") if v.startswith("/")]
    return out


def shown_elsewhere(real):
    """Why the files of this folder are also in use at another place, in plain words; else None."""
    table = mount_table()
    here, root = on_disk(real, table), temp_root()
    temp = on_disk(root, table) if root else None
    if here:
        disk, own = here
        for d, r, where in table:
            if d == disk and inside(r, own) and not inside(where, real):
                return "part of it is also mounted at %s, where its files would be gone too" % where
        # a folder above it, inside the temp folder; one further up, such as all of /tmp, is not counted
        for d, r, where in table:
            if temp and d == disk == temp[0] and inside(r, temp[1]) and inside(own, r) \
                    and os.path.normpath(os.path.join(where, os.path.relpath(own, r))) != real:
                return "the folder above it is also mounted at %s, where its files would be gone too" % where
    for layer, where in layers():
        if inside(layer, real) or root and inside(real, layer) and inside(layer, root):
            return "it, or a folder in or above it, is a layer of the overlay mounted at %s" % where
    for told_by in glob.glob("/sys/block/loop*/loop/backing_file"):
        try:
            with open(told_by, encoding="utf-8", errors="surrogateescape") as f:
                image = f.read().rstrip("\n")
        except FileNotFoundError:                                        # the disk was let go just now
            continue
        if inside(image, real):
            return "a disk image inside it is in use as a disk: %s" % image
    return None


def walk(path):
    """(newest time stamp, bytes, entries) with no link followed, or (None, why it is kept, None)."""
    def stop(e):
        raise e
    try:
        top = os.lstat(path)
        real = os.path.realpath(path)
        new, size, count, seen = 0, 0, 0, [(path, top)]
        if any(inside(m, real) for m in mounts()):
            return None, "something is mounted inside it, and what is there is not its own", None
        view = shown_elsewhere(real)
        if view:
            return None, view, None
        if stat.S_ISDIR(top.st_mode):
            for folder, dirs, files in os.walk(path, onerror=stop):
                seen += [(f, os.lstat(f)) for f in (os.path.join(folder, n) for n in dirs + files)]
        for full, s in seen:
            if s.st_uid != uid():
                return None, "it holds another user's file", None
            if s.st_dev != top.st_dev:
                return None, "another disk is mounted inside it", None
            if stat.S_ISLNK(s.st_mode) and not inside(os.path.realpath(full), real):
                return None, "it holds a link to something outside it", None
            new = max(new, s.st_mtime, s.st_ctime)       # a copy can carry an old date; the second one it cannot
            size += getattr(s, "st_blocks", 0) * 512 or s.st_size
            count += 1
        return new, size, count
    except OSError:
        return None, "part of it cannot be read", None


def main_branch(project):
    code, head = git(project, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    for name in ([head.strip().split("/", 1)[-1]] if not code else []) + ["main", "master"]:
        if not git(project, "rev-parse", "--verify", "-q", "refs/heads/" + name)[0]:
            return name
    return None


def copies(project):
    """[{worktree, HEAD, branch, locked, ...}] without the first, which is the project's own checkout."""
    code, out = git(project, "worktree", "list", "--porcelain")
    if code:
        return []
    return [dict(line.partition(" ")[::2] for line in block.split("\n")) for block in out.split("\n\n") if block][1:]


def held_back(project, c, base):
    """Why git says this copy is kept, or None."""
    path, branch = c["worktree"], c.get("branch", "").replace("refs/heads/", "", 1)
    if "locked" in c:
        return "it is locked"
    if not branch:
        return "its head is detached"
    if NAMED.search(os.path.basename(path)) or NAMED.search(branch):
        return "its name says it was kept on purpose"
    if not base:
        return "the project's main branch cannot be told"
    if git(project, "merge-base", "--is-ancestor", c.get("HEAD", ""), "refs/heads/" + base)[0]:
        return "its branch is not joined into %s" % base
    if c.get("HEAD") == git(project, "rev-parse", "refs/heads/" + base)[1].strip():
        return "it is at the tip of %s (just started)" % base
    code, remotes = git(project, "remote")
    if code or (remotes.strip() and (git(path, "log", "-1", "--format=%h", "HEAD", "--not", "--remotes") != (0, ""))):
        return "it has commits that are on no remote"
    code, stashes = git(path, "stash", "list", "--format=%gs")
    if code or re.search(r"^(?:WIP on|On) %s:" % re.escape(branch), stashes, re.M):
        return "its branch has a stash"
    code, status = git(path, "status", "--porcelain", "-z", "--ignored=matching", "--untracked-files=all")
    if code:
        return "git was not asked, as its own settings name a program: what it holds is not known" \
            if code == lib.NOT_ASKED else "git cannot read its status"
    for entry in filter(None, status.split("\0")):
        parts = entry[3:].rstrip("/").split("/")
        if entry[:2] != "!!" or not set(parts) & set(PACKAGES):
            return "it has unsaved or ignored files, for example %s" % entry[3:]
    code, tracked = git(path, "ls-files", "-v")
    if code or any(l[:1].islower() or l[:1] == "S" for l in tracked.split("\n")):
        return "it has unsaved files that git is told not to look at"
    return None


def judge_copy(project, c, base, use, links, now):
    """(item to remove, None) or (None, why it is kept)."""
    path = c["worktree"]
    real = os.path.realpath(path)
    if inside(os.path.realpath(project), real):
        return None, "it holds the project folder"
    why = held_back(project, c, base)
    if why:
        return None, why
    new, size, count = walk(path)
    if new is None:
        return None, size
    at = pointed_at(path, links)
    if at:
        return None, "a link outside it points into it: %s" % at
    code, own = git(path, "rev-parse", "--absolute-git-dir")
    if code:
        return None, "its git folder cannot be read"
    for f in ("HEAD", "logs/HEAD"):
        try:
            new = max(new, os.lstat(os.path.join(own.strip(), f)).st_mtime)
        except OSError:
            pass
    if now - new < HOUR:
        return None, "it changed in the last hour"
    if use and used(real, use):
        return None, "a program is in it"
    branch = c["branch"].replace("refs/heads/", "", 1)
    return {"kind": "copy", "path": path, "bytes": size, "mark": c.get("HEAD", ""),
            "why": "work copy of %s, joined into %s, nothing unsaved" % (branch, base)}, None


def places(root):
    """The session folders and loose files of the temp folder. The folder of a whole project is never one."""
    out = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if (name == "s" or name.startswith("-")) and os.path.isdir(path) and not os.path.islink(path):
            out += [os.path.join(path, n) for n in sorted(os.listdir(path))]
        else:
            out.append(path)
    return out


def judge_left(project, path, use, links, now):
    """(item to remove, None) or (None, why it is kept)."""
    if os.path.islink(path):
        return None, "it is a link; neither it nor what it points to is touched"
    if inside(os.path.realpath(project), path) or inside(os.path.realpath(os.path.expanduser("~")), path):
        return None, "it holds the project folder or your home folder"
    new, size, count = walk(path)
    if new is None:
        return None, size
    at = pointed_at(path, links)
    if at:
        return None, "a link outside it points into it: %s" % at
    for folder, dirs, files in os.walk(path) if os.path.isdir(path) else []:
        if ".git" in dirs + files or ("HEAD" in files and "objects" in dirs):
            return None, "it holds a project copy"
        if any(NAMED.search(n) for n in dirs + files):
            return None, "a name in it says it was kept on purpose"
    if NAMED.search(os.path.basename(path)):
        return None, "its name says it was kept on purpose"
    if now - new < OLD:
        return None, "it changed in the last 24 hours"
    name = os.path.basename(path)
    if use and (used(path, use) or len(name) > 11 and re.search(re.escape(name) + r"(?![\w~+@%-])", use[1])):
        # an open session names its folder's name, or its transcript: the name with ".jsonl"
        return None, "a program is using it"
    return {"kind": "temp", "path": path, "bytes": size, "mark": "%r %d" % (new, count),
            "why": "temp folder of an agent session, unchanged for over 24 hours, no program uses it"}, None


def listing(now=None, untold=None):
    """([items that may go], [(path, why it is kept)]). Removes nothing. Why the programs could not be read is
    added to "untold"."""
    now = time.time() if now is None else now
    project = lib.project()

    def told_or_not(ask, otherwise):
        try:
            return ask()
        except Cannot as e:
            if untold is not None:
                untold.append(str(e))
            return otherwise
    use, links = told_or_not(in_use, None), told_or_not(lambda: linked(project), [])
    go, kept = [], []

    def judged(path, result):
        item, why = result
        go.append(item) if item else kept.append((path, why))
    base = main_branch(project)
    for c in copies(project):
        if os.path.isdir(c["worktree"]):
            judged(c["worktree"], judge_copy(project, c, base, use, links, now))
    root = temp_root()
    if root and os.path.isdir(root):
        try:
            found = places(root)
        except OSError:
            found, kept = [], kept + [(root, "it cannot be read")]
        for path in found:
            judged(path, judge_left(project, path, use, links, now))
    return go, kept


def program():
    return os.path.abspath(__file__).replace("\\", "/")


def told(size):
    for unit, n in (("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if size >= n:
            return "%.1f %s" % (size / n, unit)
    return "%d KB" % max(1, size // 1024) if size else "0 KB"


def show(go, kept, whole=False):
    print("May go (this list removes nothing):" if go else "Nothing may go.")
    for item in go:
        print("  %s  %s\n      why: %s" % (told(item["bytes"]), item["path"], item["why"]))
    print("Kept:")
    if whole or len(kept) <= 20:
        for path, why in kept:
            print("  %s: %s" % (path, why))
    else:                                        # a long list is told by reason, with one of each
        reasons = {}
        for path, why in kept:
            reasons.setdefault(why.split(", for example")[0], []).append(path)
        for why, paths in sorted(reasons.items(), key=lambda r: -len(r[1])):
            print("  %d because %s, such as %s" % (len(paths), why, paths[0]))
        print('  Each one: python3 "%s" list --all' % program())
    print("%d may go, %s in all. %d kept." % (len(go), told(sum(x["bytes"] for x in go)), len(kept)))


def plan_file():
    return lib.home("state", "disk-care.json")


def code_of(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode("utf-8")).hexdigest()[:10]


def offer(go):
    """Write the list down and say the command that removes exactly it."""
    plan = {"made": time.time(), "items": [{k: x[k] for k in ("kind", "path", "mark")} for x in go]}
    try:
        os.makedirs(os.path.dirname(plan_file()), exist_ok=True)
        lib.write_whole(plan_file(), json.dumps(plan))
    except OSError:
        print("The list could not be written down (a full disk?), so there is no command to remove it.")
        return
    if "disk-care" not in packs.on():
        print("To remove them, first switch the pack on: setup.py --pack disk-care")
    print("To remove exactly these, run this yourself in your own terminal within one hour:")
    print('  python3 "%s" remove %s' % (program(), code_of(plan)))


def take(item, links):
    """Judge it again, then remove it. (bytes freed, None) or (0, why it was kept). Cannot when that cannot be told."""
    project, path, use, now = lib.project(), item["path"], in_use(), time.time()
    if not os.path.lexists(path):
        return 0, "it is not there any more"
    if item["kind"] == "copy":
        c = next((c for c in copies(project) if c["worktree"] == path), None)
        if not c:
            return 0, "it is no longer a work copy of this project"
        now_is, why = judge_copy(project, c, main_branch(project), use, links, now)
    else:
        root = temp_root()
        if not root or path not in places(root):
            return 0, "it is not in the temp folder"
        now_is, why = judge_left(project, path, use, links, now)
    if why:
        return 0, why
    if now_is["mark"] != item["mark"]:
        return 0, "it changed since the list"
    if item["kind"] == "copy":
        if git(project, "worktree", "remove", path)[0]:             # no force: git refuses what has work in it
            return 0, "git refused to remove it"
    else:
        try:
            shutil.rmtree(path) if os.path.isdir(path) else os.unlink(path)
        except OSError as e:
            return 0, "it could not be removed whole (%s)" % e
    return now_is["bytes"], None


def remove(code):
    def no(why):
        print("Nothing was removed: " + why)
        return 1
    if os.environ.get("CLAUDECODE"):
        return no("this runs inside Claude Code, and the agent cannot remove your files. Run it in your own terminal.")
    if not sys.stdin.isatty():
        return no("run this in your own terminal.")
    if "disk-care" not in packs.on():
        return no("the Disk care pack is switched off. Switch it on: setup.py --pack disk-care")
    try:
        with open(plan_file(), encoding="utf-8") as f:
            plan = json.load(f)
        fits = code_of(plan) == code and 0 <= time.time() - plan["made"] <= HOUR
    except (OSError, ValueError, TypeError, KeyError):
        fits = False
    if not fits:
        return no("that code does not fit a list made in the last hour. Make the list again.")
    try:
        os.unlink(plan_file())
    except OSError:
        return no("the list cannot be used up.")
    gone = freed = 0
    links = None
    for item in plan["items"]:
        try:
            if links is None:                   # once for the whole list: it reads every folder that may hold one
                links = linked(lib.project())
            size, why = take(item, links)
        except Cannot as e:
            print("Cannot tell what is in use (%s), so the rest is kept." % e)
            break
        if why:
            print("kept %s: %s" % (item["path"], why))
        else:
            gone, freed = gone + 1, freed + size
            print("removed %s (%s)" % (item["path"], told(size)))
    print("%d removed, %s freed." % (gone, told(freed)))
    return 0


def main(argv):
    if len(argv) == 2 and argv[0] == "remove":
        return remove(argv[1])
    if argv and argv not in (["list"], ["list", "--all"]):
        print('python3 "%s"              lists what may go and removes nothing' % program())
        print('python3 "%s" remove CODE  removes exactly the list with that code; yours to run' % program())
        return 0 if set(argv) & {"-h", "--help"} else 2
    untold = []
    go, kept = listing(untold=untold)
    show(go, kept, "--all" in argv)
    if untold:
        print("Cannot tell what is in use (%s), so nothing can be removed here. This is a list only." % untold[0])
    elif go:
        offer(go)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
