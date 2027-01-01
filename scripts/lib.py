"""Shared pieces: where the project is, its settings, the log, and locked state files.
Everything the checks read or write for a project lives in that project's .rulestop/ folder."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, fnmatch, hashlib, io, json, os, re, stat, subprocess, tempfile, time, unicodedata, shlex

import backstop
from backstop import later


def fits(pattern, translate=fnmatch.translate):
    """fnmatch's own reading of a pattern. Python 3.9 raises an error in the middle of a check for a range written
    backwards, "[b-a]"; there everything from the first "[" to the last "]" fits any text, so never less than before."""
    said = translate(pattern)
    try:
        re.compile(said)
        return said
    except re.error:
        return translate(re.sub(r"\[.*\]", "*", pattern, flags=re.S))


fnmatch.translate = fits                 # glob, pathlib and fnmatch look it up by this name at every call

# What we say is UTF-8 wherever it goes. Windows would write a pipe in its own code page, which has no place for
# much of what a file name or a note holds, and the program would end there
import sys
for _out in (sys.stdout, sys.stderr):
    if (getattr(_out, "encoding", None) or "utf-8").lower().replace("-", "") != "utf8" and hasattr(_out, "reconfigure"):
        _out.reconfigure(encoding="utf-8", errors="backslashreplace")

PLUGIN = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
# seconds from the start of the reply check by which everything that waits must have ended; its hook has 20
REPLY_SECONDS, REPLY_ENDS = 12, None
STATES = ("live", "paused", "one-off", "done", "superseded", "withdrawn")
ROW = later(r"^\s*\|\s*(D-\d+)\s*\|")
ALL_IDS = later(r"^\s*\|\s*([A-Za-z]{1,8}-\d+)\s*\|")
# Used only when enforcement.json cannot be read: the protection stays on, the rest only records.
BROKEN = {"kill": False, "gate": ["merge", "push", "deploy"], "groups": {"gate": "block", "protect": "block", "rules-rows": "block"}, "default": "watch"}
KEPT = ("enforcement.json", "packs.json", "checks.json", "tools.json")    # what is remembered outside the project


_named = {}

MARKS = ("\ufeff", "\u00ef\u00bb\u00bf", "\u2229\u2557\u2510")      # a byte-order mark, and as cp1252 and cp437 garble it


def hook_text(raw):
    """A hook's input, read the one way: without the mark some tools and shells put in front of it."""
    text = raw.decode("utf-8", "replace")
    while text.startswith(MARKS):
        text = text[1 if text[0] == "\ufeff" else 3:]
    return text


def project():
    """The folder Claude Code names; without it, the nearest folder upward where setup was run."""
    named = os.environ.get("CLAUDE_PROJECT_DIR")
    if named:                                     # asked for every file a check meets: followed once in a run
        if named not in _named:
            _named[named] = os.path.realpath(named)
        return _named[named]
    here = start = os.path.realpath(os.getcwd())
    while not os.path.isfile(os.path.join(here, ".rulestop", "enforcement.json")) and not os.path.isfile(memory_file(here)):
        if os.path.dirname(here) == here:
            return start
        here = os.path.dirname(here)
    return here


_linked = {}


def own_settings(folder):
    return os.path.isfile(os.path.join(folder, ".rulestop", "enforcement.json")) or os.path.isfile(memory_file(folder))


def borrowed():
    """For a linked git worktree with no settings of its own, the folder of the main checkout whose .rulestop/ it goes
    by, the log and what the checks keep with it; else None."""
    top = project()
    if own_settings(top):
        return None
    if top not in _linked:
        _linked[top] = backstop.linked(top)
    main = _linked[top]
    return main if main and own_settings(main) else None


def home(*parts):
    return os.path.join(borrowed() or project(), ".rulestop", *parts)


def connect_elsewhere_path(tool):
    """Where this project keeps the mark that it was connected to this tool (OpenClaw, Hermes or OpenCode, each
    of which keeps its own settings outside the project, under a full path): .rulestop/state/, which git ignores,
    so a fresh clone carries none and is never wrongly told it moved."""
    return home("state", "connect-elsewhere", tool + ".json")


def mark_connected_elsewhere(tool, on):
    """Set or clear the mark that this project was connected to this tool from here."""
    path = connect_elsewhere_path(tool)
    if on:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        write_whole(path, "{}", 0o600)
    elif os.path.exists(path):
        os.remove(path)
        try:
            os.rmdir(os.path.dirname(path))
        except OSError:
            pass


def connected_elsewhere(tool):
    return os.path.isfile(connect_elsewhere_path(tool))


def project_root_of(folder):
    """The nearest folder at or above `folder` that holds Rulestop's own settings (a `.rulestop/`), or None. Self
    contained: used by the plugins that live outside the project (hermes/, opencode/, openclaw/), which do not
    import lib.py, so this copy must read exactly as this one does."""
    here = os.path.realpath(folder)
    while not os.path.isdir(os.path.join(here, ".rulestop")):
        up = os.path.dirname(here)
        if up == here:
            return None
        here = up
    return here


NAMED_AS = []          # the folder Claude Code named, when the checks come from a set-up folder above it


def owner(path):
    """The nearest set-up folder at or above a path, or None."""
    here = os.path.realpath(path)
    while not os.path.isfile(os.path.join(here, ".rulestop", "enforcement.json")) and not os.path.isfile(memory_file(here)):
        if os.path.dirname(here) == here:
            return None
        here = os.path.dirname(here)
    return here


def climb():
    """For a hook: a session or a call in a subfolder is held by the set-up folder above it. Setup does not
    call this, so a new project inside another is set up as its own."""
    named = os.environ.get("CLAUDE_PROJECT_DIR")
    above = named and owner(named)
    if named and not above:                   # a folder inside a linked worktree of a set-up folder
        here = os.path.realpath(named)
        while backstop.linked(here):
            if own_settings(backstop.linked(here)):
                above = here
                break
            here = os.path.dirname(here)
    if above and above != os.path.realpath(named):
        NAMED_AS[:] = [os.path.realpath(named)]
        os.environ["CLAUDE_PROJECT_DIR"] = above


_folds = {}


def folds():
    """True when the project's own disk takes "Invoices" and "invoices" for one name. Looks; writes nothing."""
    top = project()
    if top not in _folds:
        try:
            found = [os.path.join(top, n) for n in os.listdir(top)]
        except OSError:
            found = []
        _folds[top] = False
        for full in found + [top]:
            head, name = os.path.split(full)
            if name.swapcase() != name and not os.path.islink(full):
                try:
                    _folds[top] = os.path.samefile(full, os.path.join(head, name.swapcase()))
                except OSError:
                    pass
                break
    return _folds[top]


def same(path):
    """A path as it is compared: two that the disk takes for one come out equal."""
    path = os.path.normcase(path)                        # Windows: any case, either slash
    # such a disk also takes an accented letter typed as one sign or as two for the same
    return unicodedata.normalize("NFC", path).casefold() if folds() else path


_listed, _cased = {}, {}


def listed(folder):
    """(the names in a folder, each by its caseless form). Read once in a run: a check may meet thousands of its files."""
    if folder not in _listed:
        names = os.listdir(folder)
        _listed[folder] = set(names), {n.casefold(): n for n in reversed(names)}
    return _listed[folder]


def truecase(path):
    """A full path with each part that exists written as the disk has it, so that git and messages meet it."""
    if not folds():
        return path
    head, name = os.path.split(path)
    if not name or head == path:
        return path
    if head not in _cased:
        _cased[head] = truecase(head)
    out = _cased[head]
    try:
        names, caseless = listed(out)
    except OSError:                                  # not there, or not to be read
        return os.path.join(out, name)
    if name not in names and os.path.lexists(os.path.join(out, name)):
        name = caseless.get(name.casefold(), name)
    return os.path.join(out, name)


def memory_folder():
    """Where this computer remembers which projects were switched on. No branch or stash reaches it."""
    named = os.environ.get("RULESTOP_MEMORY") or os.path.join(
        os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "rulestop")
    if named not in _named:                       # followed once in a run, like the project folder
        _named[named] = os.path.realpath(named)
    return _named[named]


def memory_file(folder):
    return os.path.join(memory_folder(), hashlib.sha256(os.path.normcase(folder).encode()).hexdigest()[:24] + ".json")


def approvals():
    """Where the person's yes to this project's own commands is kept: on this computer, never in the project."""
    return os.path.join(memory_folder(), "approved", os.path.basename(memory_file(borrowed() or project())))


def approved(command):
    """True when the person approved this exact text here. What a clone or a pull brought was never approved."""
    try:
        with open(approvals(), encoding="utf-8") as f:
            return hashlib.sha256(command.encode("utf-8", "surrogateescape")).hexdigest() in json.load(f)
    except (OSError, ValueError, TypeError):
        return False


def approve(command):
    if approved(command):
        return
    try:
        with open(approvals(), encoding="utf-8") as f:
            done = json.load(f)
    except (OSError, ValueError):
        done = []
    private_folder(os.path.dirname(approvals()))
    done = (done + [hashlib.sha256(command.encode("utf-8", "surrogateescape")).hexdigest()])[-50:]
    write_whole(approvals(), json.dumps(done), 0o600)


def approve_line():
    import behind                       # behind imports this file
    return behind.line("setup.py", "--approve-command")


def hooks_off():
    """The settings files that switch every hook off, so that no check of ours runs. The hooks cannot say it."""
    user = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    out = []
    for path in [os.path.join(project(), ".claude", n) for n in ("settings.json", "settings.local.json")] + [
            os.path.join(user, n) for n in ("settings.json", "settings.local.json")]:
        try:
            with open(path, encoding="utf-8-sig") as f:
                if json.load(f).get("disableAllHooks") is True:
                    out.append(path)
        except (OSError, ValueError, AttributeError):
            continue
    return out


def off_note():
    found = hooks_off()
    return ('Rulestop: checks are off here. "disableAllHooks" is set in %s. Take that line out, in your own editor.'
            % " and ".join(found)) if found else ""


def bad_link(path):
    """Why nothing may be written at this path of the project, or "": a link that leads out of it, or nowhere."""
    top, full = project(), os.path.abspath(path)
    if not full.startswith(top + os.sep):
        return ""
    if os.path.islink(full) and not os.path.exists(full):
        return "is a link that leads nowhere"
    if not os.path.realpath(full).startswith(top + os.sep):
        return "is a link, or lies behind a link, that leads outside the project"
    return ""


def write_whole(path, data, mode=None):
    """All of the new content or none of it: on a full disk what was there stays whole. It is written beside the
    file, read back, and only then put in its place, with the mode and owner the file had."""
    data = data.encode("utf-8", "surrogateescape") if isinstance(data, str) else data
    real, tmp = os.path.realpath(path), None
    try:
        if bad_link(path):
            raise OSError(40, "it " + bad_link(path))
        try:
            old = os.stat(real)
        except FileNotFoundError:
            old = None
        if old is not None and not os.access(real, os.W_OK):
            raise OSError(13, "the file is read-only")
        if mode is None:
            if old is not None:
                mode = stat.S_IMODE(old.st_mode)
            else:
                mask = os.umask(0)
                os.umask(mask)
                mode = 0o666 & ~mask
        os.makedirs(os.path.dirname(real), exist_ok=True)
        handle, tmp = tempfile.mkstemp(prefix=os.path.basename(real) + ".", suffix=".tmp", dir=os.path.dirname(real))
        with os.fdopen(handle, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        with open(tmp, "rb") as f:
            if f.read() != data:
                raise OSError(5, "what was written does not read back")
        os.chmod(tmp, mode)
        if old is not None and hasattr(os, "chown"):
            try:
                os.chown(tmp, old.st_uid, old.st_gid)
            except OSError:
                pass
        os.replace(tmp, real)
    except OSError as e:
        raise OSError(e.errno, e.strerror or str(e), path) from None
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


def not_written(e):
    """The one line a command says when a file could not be written."""
    return "Stopped: %s was not written (%s). What was there is whole. Fix that and run this again." % (
        e.filename or "a file", e.strerror or e)


def strict_json(path):
    """The file as it is, or a plain ValueError. A file that would lose something when written back is refused."""
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("it is not UTF-8. Open it in your editor, save it as UTF-8 and run this again") from None

    def once(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError('it holds "%s" twice. Remove one of them in your editor and run this again' % key)
            out[key] = value
        return out
    return json.loads(text, object_pairs_hook=once)


def private_folder(path):
    """A folder under the memory folder that only its owner can open, with every folder on the way."""
    top = memory_folder()
    os.makedirs(path, exist_ok=True)
    while path == top or path.startswith(top + os.sep):
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass
        path = os.path.dirname(path)


def noted():
    """What a pull took away that the person has already been told of."""
    try:
        with open(memory_file(project()), encoding="utf-8") as f:
            return json.load(f).get("held") or []
    except (OSError, ValueError, AttributeError):
        return []


_parsed, _held, _read = {}, {}, {}      # one check asks for the same few files thousands of times


def memory():
    text = read(memory_file(borrowed() or project()))
    if text not in _parsed:
        try:
            _parsed[text] = json.loads(text)["files"]
        except (RecursionError, ValueError, KeyError, TypeError):
            _parsed[text] = None
    return dict(_parsed[text]) if isinstance(_parsed[text], dict) else _parsed[text]


SAID = []          # for the person, at the end of this check


def loosened(files):
    """In plain words, what these settings do not stop. Nothing for no settings at all."""
    try:
        c = json.loads(files["enforcement.json"])
        if c.get("kill"):
            return ['"kill" puts every check on watch, so nothing is refused']
        groups = c.get("groups") or {}
        out = ["%s is %s" % (g, groups.get(g, c.get("default", "watch"))) for g in ("gate", "protect", "rules-rows")
               if groups.get(g, c.get("default", "watch")) != "block"]
        # an empty list is what Rulestop's own pack-only setup writes, so beside a pack it is no news
        if c.get("gate") == [] and not (c.get("gate_not_asked") or any(
                isinstance(p, dict) and p.get("on") for p in json.loads(files.get("packs.json") or "{}").values())):
            out.append("no merge, push or deploy asks for a reason")
        return out
    except (KeyError, ValueError, TypeError, AttributeError):
        return []


CHOICES = ("packs.json", "checks.json", "enforcement.json")
# which change to a setting takes something away: a number that rises or falls, a list that loses or gains an entry, a
# switch that goes off, or a value that was set and is now another
LOOSER = {"keeper_up_to_tokens": "up", "keeper_up_to_dollars": "up", "money_tools": "removed", "paid_tools": "changed",
          "paid_commands": "removed", "min_free_gb": "down", "command": "changed", "max_kb": "up", "window_tokens": "up",
          "give_at_start": "off", "per_day": "up", "second_pass": "off", "own_addresses": "added", "send_tools": "changed",
          "opt_out_words": "added", "files": "removed", "may_delete_in": "added", "archive_first": "removed",
          "folder": "changed", "free_kinds": "added", "small_order_chars": "up", "verdict_before_merge": "off",
          "facts": "changed", "preview_folders": "added", "proof": "changed", "source": "removed",
          "markdown_folders": "removed", "correction": "off", "every_message": "off", "correction_words": "removed", "no_window": "off",
          "may_open": "added", "writers": "removed", "idle_minutes": "up", "say_how_paid": "off",
          "also": "removed", "guides": "removed", "guides_note": "changed", "kept_current": "removed", "shape": "changed",
          "site_folders": "removed", "build": "changed",
          "second_reader": "off", "served_folders": "removed", "served_allowed": "added", "my_git_hosts": "added",
          "decisions_said_back": "off", "decisions_even_on_warn": "off", "kept_even_on_warn": "off"}


def took(kind, old, new):
    """(True when `new` takes something away from `old`, the value that keeps it)."""
    if kind == "up":
        return new > old, old
    if kind == "down":
        return new < old, old
    if kind == "off":
        return old is True and new is not True, old
    if kind == "removed":
        lost = [x for x in old if x not in new]
        return bool(lost), new + lost
    if kind == "added":
        return any(x not in old for x in new), [x for x in new if x in old]
    return bool(old) and new != old, old


def pack_start(pack):
    try:
        return pack_meta(pack).get("settings") or {}
    except (OSError, ValueError, AttributeError):
        return {}


def settings_taken(pack, was, now):
    """[the name of each setting `now` turns down], with what was there put back into `now`."""
    start, gone = pack_start(pack), []
    for key, kind in LOOSER.items():
        if key not in start:
            continue
        old, new = [e[key] if key in e and type(e[key]) is type(start[key]) else start[key] for e in (was, now)]
        lost, keep_ = took(kind, old, new)
        if lost:
            now[key] = keep_
            gone.append('the setting "%s" of the pack "%s"' % (key, pack))
    return gone


RANK = {"off": 0, "watch": 1, "block": 2}
BUILT_IN = ("gate", "protect", "rules-rows", "attachment", "figures")      # without a line, "default" is their mode


def group_mode(c, group):
    """The mode this group has under these settings; None where a pack or a check of the person's decides it."""
    groups = c.get("groups") or {}
    if group in groups:
        return groups[group]
    if group in BUILT_IN:
        return c.get("default", "watch")
    return "block" if group == "own-checks" else None       # no line: no ceiling on the person's checks


def modes_taken(was, now):
    """[the name of each switch `now` turns down], with what was there put back into `now`."""
    gone = []
    if was.get("kill") is not True and now.get("kill") is True:
        now["kill"] = False
        gone.append('the setting "kill" (true puts every check on watch)')
    if RANK[now.get("default", "watch")] < RANK[was.get("default", "watch")]:
        now["default"] = was["default"] if "default" in was else "watch"
        gone.append('the setting "default"')
    old = was.get("groups") or {}
    for group in dict.fromkeys(list(old) + list(now.get("groups") or {}) + list(BUILT_IN) + ["own-checks"]):
        before, after = group_mode(was, group), group_mode(now, group)
        if after is None:
            lost = before == "block"
        elif before is None:
            lost = after != "block"
        else:
            lost = RANK[after] < RANK[before]
        if lost:
            if group in old:
                now["groups"] = dict(now.get("groups") or {}, **{group: old[group]})
            else:
                now["groups"] = {k: v for k, v in (now.get("groups") or {}).items() if k != group}
            gone.append('the group "%s" as it was' % group)
    main_was, main_now = was.get("main_branch") or "", now.get("main_branch") or ""
    if main_now != main_was and (main_was or main_now not in ("main", "master")):
        now["main_branch"] = main_was
        gone.append('the setting "main_branch"')
    if (now.get("outbound_tools") or "") != (was.get("outbound_tools") or ""):
        now["outbound_tools"] = was.get("outbound_tools") or ""
        gone.append('the setting "outbound_tools" (which tools send)')
    return gone


def unreadable(name, old, new):
    """For a new file that cannot be read, or holds a wrong entry, where the old one was right: (in words, the old
    one). Otherwise None. A broken enforcement.json would switch the question off, a broken packs.json the packs."""
    try:
        was = json.loads(old or "{}")
        if not isinstance(was, dict) or (name == "enforcement.json" and wrong_values(was)) \
                or (name == "packs.json" and not any(isinstance(e, dict) and e.get("on") for e in was.values())):
            return None
    except (RecursionError, ValueError, KeyError, TypeError, AttributeError):
        return None
    try:
        now = json.loads(new or "{}")
        if isinstance(now, dict) and not (name == "enforcement.json" and wrong_values(now)):
            return None
    except (RecursionError, ValueError, KeyError, TypeError, AttributeError):
        pass
    asked = name == "enforcement.json" and was.get("ask") is True
    return ["your settings in .rulestop/%s (the new file cannot be read or holds a wrong entry)" % name] + (
        ['the question put to you before a merge, a push or a deploy ("ask")'] if asked else []), was


def taken(name, old, new):
    """(what `new` takes away from `old`, in words; `new` with those put back). Neither file is changed."""
    if name != "checks.json":          # a broken checks.json refuses everything a check could be about
        broken = unreadable(name, old, new)
        if broken:
            return broken
    try:
        empty = "[]" if name == "checks.json" else "{}"
        was = json.loads(old or empty)
        now = json.loads(new or empty)
        gone = []
        if name == "enforcement.json":
            command = was.get("test_command")
            if command and now.get("test_command") != command:
                now["test_command"] = command
                gone.append('the setting "test_command"')
            if was.get("ask") is True and now.get("ask") is not True:
                now["ask"] = True
                gone.append('the question put to you before a merge, a push or a deploy ("ask")')
            gone += modes_taken(was, now)
            every = ["merge", "push", "deploy"]
            lost, keep_ = took("removed", was.get("gate", every), now.get("gate", every))
            if lost:
                gone.append("the reason asked before a %s" % " and a ".join(k for k in keep_ if k not in now.get("gate", every)))
                now["gate"] = keep_
        elif name == "packs.json":
            for pack, e in was.items():
                if not (isinstance(e, dict) and e.get("on")):
                    continue
                n = now.get(pack)
                if not (isinstance(n, dict) and n.get("on")) or warns(pack, n) and not warns(pack, e):
                    gone.append('the pack "%s"' % pack)
                    now[pack] = e
                else:
                    gone += settings_taken(pack, e, n)
        else:
            rank, at = {"off": 0, "watch": 1, "block": 2}, {c["name"]: k for k, c in enumerate(now)}
            for c in was:
                k = at.get(c["name"])
                if c.get("mode") == "off":
                    continue
                if k is None:
                    now.append(c)
                elif rank.get(now[k].get("mode", "watch"), 2) < rank.get(c.get("mode", "watch"), 2) \
                        or dict(now[k], mode=0) != dict(c, mode=0):
                    now[k] = c
                else:
                    continue
                gone.append('your check "%s"' % c["name"])
        return gone, now
    except (RecursionError, ValueError, KeyError, TypeError, AttributeError):
        return [], None


def warns(pack, entry):
    mode_ = entry.get("mode")
    if mode_ is None:
        try:
            mode_ = (pack_meta(pack).get("settings") or {}).get("mode", "warn")
        except (OSError, ValueError, AttributeError):
            return False
    return mode_ in ("warn", "watch")


# git settings of a folder that name a program which looking at its files would run. The fsmonitor, the hooks and the
# pagers are switched off on the command line instead; these are named by the folder, so they cannot be.
RUNS_A_PROGRAM = re.compile(r"(?i)filter\..*\.(clean|smudge|process)$|diff\.external$|diff\..*\.(command|textconv)$|"
                            r"merge\..*\.driver$|"
                            r"lfs\.extension\..*\.(clean|smudge)$")     # git-lfs, set up by the person, runs these
NOT_ASKED = -99                  # the exit code git() gives when it did not ask
_named_programs = {}


def named_program(folder, timeout, seen=()):
    """"" when nothing in this repository's own settings, or its submodules', names a program; else what does."""
    if folder in _named_programs:
        return _named_programs[folder]

    def ask(*args):
        p = subprocess.run(["git", "-C", folder, "-c", "core.fsmonitor=false", *args], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=timeout)
        p.stdout = p.stdout.decode("utf-8", "surrogateescape")    # not as text: that turns a CR in a path into a newline
        return p
    said = ask("config", "--list", "--show-scope", "--includes", "-z")
    found = "settings git cannot read" if said.returncode and os.path.isdir(folder) else ""
    parts = said.stdout.split("\0")
    for scope, entry in zip(parts[::2], parts[1::2]):
        key = entry.split("\n", 1)[0]
        if scope in ("local", "worktree") and RUNS_A_PROGRAM.match(key):
            found = key
    top = ask("rev-parse", "--show-toplevel").stdout.rstrip("\n") if not found else ""
    if top:                                        # git status looks inside submodules, with their settings
        # the index of the repository asked about: core.worktree can point where "git -C <top>" finds another one
        listed = ask("ls-files", "-s", "-z", "--full-name", "--", ":/")
        found = "an index git cannot list" if listed.returncode else ""
        for line in listed.stdout.split("\0"):
            sub = os.path.join(top, line.split("\t", 1)[-1])
            if line.startswith("160000 ") and sub not in seen and os.path.exists(os.path.join(sub, ".git")):
                found = found or named_program(sub, timeout, (*seen, sub))
    _named_programs[folder] = found
    return found


def git(folder, *args, timeout=4, errors="replace"):
    """Every git a check runs. Nothing the folder's own settings name is run; when that cannot be had, git is not
    asked, the exit code is NOT_ASKED and the person is told. A caller must not read that as "nothing there"."""
    words = [a for a in args if a != "-c" and "=" not in a]
    sub = words[0] if words else ""
    flags = args[:args.index("--")] if "--" in args else args          # after it come names, which decide nothing
    looks = sub in ("status", "merge-tree") or words[:2] == ["worktree", "remove"] \
        or sub == "diff" and "--cached" not in flags and not any("..." in a for a in flags) \
        or sub == "ls-files" and any(re.match(r"-[A-Za-z]*m|--m", a) for a in flags)      # -zm, --mod
    if looks:
        key = named_program(folder, timeout)
        if key:
            why = ("rulestop: git was not asked about %s: its own git settings (%s) name a program that asking could "
                   "run. What there is changed or not committed is not known. To have it looked at, keep that setting in your "
                   "own global git settings instead (Git LFS: git lfs install, then git lfs uninstall --local)." % (folder, key))
            if why not in SAID:
                SAID.append(why)
            return subprocess.CompletedProcess(args, NOT_ASKED, "", why)
    args = list(args)
    if sub in ("diff", "show", "log"):
        at = args.index(sub) + 1
        args[at:at] = ["--no-ext-diff", "--no-textconv"]
    return subprocess.run(
        ["git", "--no-pager", "-C", folder, "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
         "-c", "log.showSignature=false", *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
        timeout=timeout, encoding="utf-8", errors=errors,
        env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="none"))   # no fetching of what is missing


def committed_as_it_is(folder, path):
    """as_committed where git status may not be asked: the file is held against the last commit's, which runs no
    program. A filter on the file itself would make the two differ by design, so then it is not known: True."""
    attribute = git(folder, "check-attr", "filter", "--", path)
    if attribute.returncode or not attribute.stdout.rstrip().endswith((": unspecified", ": unset")):
        said = "rulestop: a git filter is set on %s, so whether it was edited here or came with a commit is not known." % path
        if said not in SAID:
            SAID.append(said)
        return True
    blob = git(folder, "cat-file", "blob", "HEAD:./" + path)
    try:
        with open(os.path.join(folder, path), encoding="utf-8", errors="replace") as f:
            return not blob.returncode and f.read() == blob.stdout
    except OSError:
        return False


def as_committed(name):
    """True when git says this settings file is what a commit holds: it came with a pull or a branch, not from
    an edit made here."""
    try:
        if named_program(borrowed() or project(), 4):
            return committed_as_it_is(borrowed() or project(), ".rulestop/" + name)
        r = git(borrowed() or project(), "status", "--porcelain", "--ignored", "--", ".rulestop/" + name)
    except OSError:
        return False
    except subprocess.TimeoutExpired:
        return True
    return r.returncode == NOT_ASKED or r.returncode == 0 and not r.stdout.strip()    # not known: as if it came so


_withheld = {}


def withheld(name):
    """(what was taken away, the text in force) when a pulled change takes away a pack or a check, else None.
    The remembered ones stay in force until the person accepts: setup.py --accept-settings."""
    old, new = (memory() or {}).get(name), read(home(name)) if os.path.isfile(home(name)) else ""
    if old is None and name == "enforcement.json":
        old = of_the_main_folder()
    if old is None or old == new:
        return None
    key = (project(), name, old, new)
    if key not in _withheld:
        gone, kept = taken(name, old, new)
        _withheld[key] = (gone, json.dumps(kept, indent=2)) if gone and as_committed(name) else None
    return _withheld[key]


def of_the_main_folder():
    """A linked worktree with settings of its own that no check has seen yet: the main folder's remembered settings,
    so that what is held there is held here. None outside a worktree."""
    main = backstop.linked(project())
    if not main:
        return None
    try:
        return json.loads(read(memory_file(main)))["files"]["enforcement.json"]
    except (RecursionError, ValueError, KeyError, TypeError, AttributeError):
        return None


def parsed(name, text):
    """A settings file as it reads, or None when it cannot be read or holds a wrong entry."""
    empty = [] if name == "checks.json" else {}
    try:
        d = json.loads(text) if text else empty
        if not isinstance(d, type(empty)) or name == "enforcement.json" and wrong_values(d):
            return None
        return d
    except (RecursionError, ValueError, TypeError, AttributeError):
        return None


def off_or_gone(name, was, now):
    """[(what was on and is now off or gone, how to put it back into `now`)] for two settings files as they read.
    Only that: a value that is merely looser is the person's to set and is not named."""
    out = []

    def lost(words, put):
        out.append((words, put))
    try:
        if name == "checks.json":
            have = {c["name"]: k for k, c in enumerate(now)}
            for c in was:
                if c.get("mode", "warn") == "off":
                    continue
                k = have.get(c["name"])
                if k is None:
                    lost('your check "%s"' % c["name"], lambda d, c=c: d.append(c))
                elif RANK.get(now[k].get("mode", "warn"), 1) < RANK.get(c.get("mode", "warn"), 1):
                    lost('the stop of your check "%s"' % c["name"], lambda d, c=c, k=k: d[k].update(mode=c["mode"]))
        elif name == "packs.json":
            for pack, e in was.items():
                if not (isinstance(e, dict) and e.get("on")):
                    continue
                n = now.get(pack)
                if not (isinstance(n, dict) and n.get("on")):
                    lost('the pack "%s"' % pack, lambda d, p=pack, e=e: d.update({p: e}))
                    continue
                if warns(pack, n) and not warns(pack, e):
                    lost('the stop of the pack "%s" (it only warns now)' % pack,
                         lambda d, p=pack: d[p].update(mode="stop"))
                start = pack_start(pack)
                for key, kind in LOOSER.items():
                    if kind == "off" and key in start and e.get(key, start[key]) is True and n.get(key, start[key]) is not True:
                        lost('the setting "%s" of the pack "%s"' % (key, pack),
                             lambda d, p=pack, key=key: d[p].update({key: True}))
        else:
            if was.get("kill") is not True and now.get("kill") is True:
                lost('every stop ("kill" is true)', lambda d: d.update(kill=False))
            for group in dict.fromkeys(list(was.get("groups") or {}) + list(now.get("groups") or {}) + list(BUILT_IN)):
                before, after = group_mode(was, group), group_mode(now, group)
                if after is not None and before != "off" and RANK.get(after, 2) < RANK.get(before, 0):
                    lost('the %s of "%s"' % ("stop" if before == "block" else "notes", group),
                         lambda d, g=group, m=before: d.update(groups=dict(d.get("groups") or {}, **{g: m})))
            if was.get("ask") is True and now.get("ask") is not True:
                lost('the question before a merge, a push or a deploy ("ask")', lambda d: d.update(ask=True))
            if was.get("test_command") and not now.get("test_command"):
                lost('the test that has to pass before a merge', lambda d: d.update(test_command=was["test_command"]))
            every = ["merge", "push", "deploy"]
            gone = [k for k in was.get("gate", every) if k not in now.get("gate", every)]
            if gone:
                lost("the reason asked before a %s" % " and a ".join(gone),
                     lambda d: d.update(gate=d.get("gate", every) + gone))
    except (KeyError, ValueError, TypeError, AttributeError):
        return []
    return out


def record_lock():
    return os.path.join(memory_folder(), "locks", "record.lock")


LOCK_TRIES = 100        # each after a very short wait: far more than other runs' --forget can use up


@contextlib.contextmanager
def locked_record():
    """One writer of the remembered copy at a time. The lock is beside it: .rulestop/ may be the thing that is gone.
    --forget takes the lock file away, so a run that waited for the file that went takes the new one. Where it cannot
    be had at all (a link that leads nowhere), an OSError, as for a folder that cannot be written."""
    path = record_lock()
    for tried in range(1, LOCK_TRIES + 1):
        try:
            private_folder(os.path.dirname(path))
            f = os.fdopen(os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8")
        except (FileExistsError, FileNotFoundError):     # the folder was removed or made just now
            if tried == LOCK_TRIES or os.path.isfile(os.path.dirname(path)):
                raise
            time.sleep(0.005)
            continue
        lock(f)
        try:
            if os.path.samestat(os.fstat(f.fileno()), os.stat(path)):
                break
        except FileNotFoundError:
            pass
        f.close()
        time.sleep(0.005)
    else:
        raise OSError("the lock %s is taken away each time" % path)
    with f:
        yield


def remove_record_lock():
    """The lock file and its folder, so that --forget leaves nothing. Another project's next write makes them anew."""
    for remove, path in ((os.remove, record_lock()), (os.rmdir, os.path.dirname(record_lock()))):
        try:
            remove(path)
        except OSError:                          # already gone, or in use by another run
            pass


def note_of_project():
    try:
        with open(memory_file(project()), encoding="utf-8") as f:
            note = json.load(f)
        return note if isinstance(note, dict) else {}
    except (OSError, ValueError):
        return {}


def when(path):
    try:
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(os.stat(path).st_mtime))
    except OSError:
        return ""


def edited_since(name, was, now, listed):
    """`listed` (what would be switched on again, as it was) without what was since changed by hand: a change that
    itself takes nothing away is the person's later word about that entry."""
    def keyed(d):
        return {c["name"]: c for c in d} if name == "checks.json" else dict(d)

    def alone(d, key):
        part = {key: d[key]} if key in d else {}
        return list(part.values()) if name == "checks.json" else part
    a, b, kept = keyed(was), keyed(now), keyed(listed)
    for key in set(a) | set(b):
        if a.get(key) != b.get(key) and not off_or_gone(name, alone(a, key), alone(b, key)):
            if key in b:
                kept[key] = b[key]
            else:
                kept.pop(key, None)
    return list(kept.values()) if name == "checks.json" else kept


def switched_off(note, files, held_names):
    """Holds the files against the ones seen last. What was on and is now off or gone, by no script of ours, goes
    into note["untold"] once, and what it was into note["lost"], for setup.py --switch-on-again."""
    # what was told before and left off is the person's answer: only what has not been told yet stays listed
    lost, told, found = dict(note.get("lost") or {}) if note.get("untold") else {}, dict(note.get("told") or {}), []
    old = note.get("files") or {}
    for name in CHOICES:
        if name not in old or name in held_names:
            continue
        if broken_setting(name):         # the remembered one is not overwritten with nothing
            files[name] = old[name]
            continue
        was, now = parsed(name, old[name]), parsed(name, files.get(name, ""))
        if was is None:
            continue
        if now is None:                      # a broken file is never what the next one is held against
            seen = hashlib.sha256(files[name].encode()).hexdigest()
            files[name] = old[name]
            if name == "packs.json" and told.get(name) != seen:     # the other two refuse and say so themselves
                told[name] = seen
                found.append((name, ["your packs as they were set (the file cannot be read)"]))
                lost.setdefault(name, old[name])
            continue
        told.pop(name, None)
        for listed in (lost, note.get("lost") or {}):
            if name in listed and parsed(name, listed[name]) is not None:
                try:
                    listed[name] = json.dumps(edited_since(name, was, now, parsed(name, listed[name])))
                except (KeyError, ValueError, TypeError, AttributeError):
                    pass
        words = [w for w, _ in off_or_gone(name, was, now)]
        # no reason asked at all, beside a pack that is on, is what a pack-only setup writes: no news (see loosened)
        if name == "enforcement.json" and now.get("gate") == [] and any(
                isinstance(e, dict) and e.get("on") for e in (parsed("packs.json", files.get("packs.json", "")) or {}).values()):
            words = [w for w in words if not w.startswith("the reason asked")]
        if words:
            found.append((name, words))
            before = parsed(name, lost.get(name, ""))
            if name in lost and before is not None:            # keep what an earlier change took, too
                for _, put in off_or_gone(name, before, was):
                    put(was)
            lost[name] = json.dumps(was)
    if not found:
        lost = note.get("lost") or {}
    if found:
        import behind                       # behind imports this file
        said = []
        for name, words in found:
            since = when(home(name))
            since = "since " + since if since else "removed after " + when(memory_file(project()))
            said.append("off or gone in .rulestop/%s (%s): %s." % (name, since, ", ".join(words)))
        said = ("rulestop: %s No Rulestop script did this. If you did, there is nothing to do. To switch it on again: "
                "%s" % (" ".join(said), behind.line("setup.py", "--switch-on-again")))
        note["untold"] = (note.get("untold") or []) + [said]
        log("settings", "loosened", said)
    note["lost"], note["told"] = lost, told


def switch_on_again(write=True):
    """Puts back what was on and went off or away, and says what in words. Only that; the rest of each file stays as
    it is. With write=False nothing is written: the list to show before the person's yes."""
    lost = note_of_project().get("lost") or {}
    back = []
    for name, text in lost.items():
        was, now = parsed(name, text), parsed(name, read(home(name)))
        if was is None:
            continue
        if now is None:
            now, items = was, [("%s as it was" % name, None)]
        else:
            items = off_or_gone(name, was, now)
            for _, put in items:
                put(now)
        if items:
            if write:
                write_setting(name, json.dumps(now, indent=2) + "\n")
            back += [w for w, _ in items]
    if not write:
        return back
    with locked_record():
        note = note_of_project()
        if note:
            note["lost"] = {}
            write_whole(memory_file(project()), json.dumps(note, ensure_ascii=False), 0o600)
    return back


def write_setting(name, text, basis=None, chose=()):
    """A settings file as one of our own scripts writes it on the person's order. What this write changes, against
    `basis` (what the script read) or else the file, is the person's choice: it goes into the remembered copy, so it is
    not told as news, and into what --switch-on-again would bring back, so that it never undoes it. `chose` names what
    the order was about, changed or not."""
    with locked_record():
        before = read(home(name)) if basis is None else basis
        write_whole(home(name), text)
        note = note_of_project()
        try:
            was, new = parsed(name, before), parsed(name, text)
            for part in ("files", "lost"):
                if name not in (note.get(part) or {}):
                    continue
                kept, a, b = parsed(name, note[part][name]), was, new
                if name == "checks.json":
                    a, b, kept = [{c["name"]: c for c in d} for d in (a, b, kept)]
                for key in set(a) | set(b):
                    if a.get(key) != b.get(key) or key in chose:
                        if key in b:
                            kept[key] = b[key]
                        else:
                            kept.pop(key, None)
                note[part][name] = json.dumps(list(kept.values()) if name == "checks.json" else kept, indent=2) + "\n"
            write_whole(memory_file(project()), json.dumps(note, ensure_ascii=False), 0o600)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass                                  # nothing remembered yet: the next check keeps the file as it is


def tell_gone():
    """The settings are not in the folder: said once, until they are back."""
    gone = settings_gone()
    if gone == ('"gone_told": true' in read(memory_file(project()))):
        return
    try:
        with locked_record():
            note = note_of_project()
            note["gone_told"] = gone
            if gone:
                note["untold"] = (note.get("untold") or []) + [
                    "rulestop: the settings in .rulestop/ (enforcement.json with them) is gone from the folder. The "
                    "settings seen last stay in force. To have the files again, take them back from git (git checkout, "
                    "git stash pop). To switch off on purpose, run in your own terminal: %s" % _forget_line()]
            write_whole(memory_file(project()), json.dumps(note, ensure_ascii=False), 0o600)
    except OSError:
        pass


def to_tell():
    """What waits to be told, once: only for a hook whose answer the person sees."""
    if '"untold": [' not in read(memory_file(project())):
        return []
    try:
        # the lock is in the memory folder: .rulestop/ may be the thing that is gone, and is not made again
        with locked_record():
            note = note_of_project()
            out = note.pop("untold", None) or []
            write_whole(memory_file(project()), json.dumps(note, ensure_ascii=False), 0o600)
        return out
    except OSError:
        return []


def remember(accept=False):
    """Keep a copy of the settings outside the project. Called whenever a check runs with them in place."""
    if borrowed():                                 # a worktree's are the main folder's to keep
        return
    tell_gone()
    if not os.path.isfile(home("enforcement.json")):
        return
    note = home("state", "plugin-folder")          # git's own hook reads it, to name gate.sh with its path
    if read(note) != PLUGIN:
        try:
            os.makedirs(home("state"), exist_ok=True)
            write_whole(note, PLUGIN)
        except OSError:
            pass
    now = {n: read(home(n)) for n in KEPT if os.path.isfile(home(n))}
    if not accept and now == (memory() or {}) and not noted():
        return                                    # nothing moved: the plain call ends here
    try:
        with locked_record():                    # not between a script's write and its note of it
            _keep(accept)
    except OSError:
        _keep(accept)


def _keep(accept):
    files = {n: read(home(n)) for n in KEPT if os.path.isfile(home(n))}
    old = memory() or {}
    gone = []
    for name in CHOICES:
        held_back = None if accept else withheld(name)
        if held_back:
            gone += held_back[0]
            files[name] = held_back[1]
    note = note_of_project()
    was_note = json.dumps(note, sort_keys=True)
    if not accept:
        switched_off(note, files, [n for n in CHOICES if withheld(n)])
    if gone and (files != old or gone != noted()):
        import behind                       # behind imports this file
        said = ("rulestop warning: a pull or a branch change takes away %s. What was there stays in force. If you want "
                'it gone, run in your own terminal, from the project folder: %s'
                % (", ".join(gone), behind.line("setup.py", "--accept-settings")))
        SAID.append(said)
        log("settings", "loosened", said)
    if files != old or gone != noted():
        fresh = [w for w in loosened(files) if w not in loosened(old)]
        if fresh:
            said = ("rulestop warning: the settings in .rulestop/enforcement.json turn checks down: %s. If you did not "
                    "choose this, for example in a project you cloned, open that file before you go on." % "; ".join(fresh))
            SAID.append(said)
            log("settings", "loosened", said)
    note.update(project=project(), files=files, held=gone)
    if json.dumps(note, sort_keys=True) != was_note:
        try:
            private_folder(memory_folder())
            write_whole(memory_file(project()), json.dumps(note, ensure_ascii=False), 0o600)
        except OSError:
            pass


def remember_put_back(name, was, now):
    """After a put-back: what was remembered from the change that is gone is not later taken for a pull."""
    if name not in KEPT:
        return
    try:
        with open(memory_file(project()), encoding="utf-8") as f:
            note = json.load(f)
        if note["files"].get(name) == was:
            note["files"][name] = now
            write_whole(memory_file(project()), json.dumps(note, ensure_ascii=False), 0o600)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass


def held():
    """The person's own lists that a check believes: the facts file of Web pages, and the files a check of theirs
    reads. The agent does not write them; the person does, in their own editor."""
    said = (project(), setting_text("packs.json"), setting_text("checks.json"))
    if said in _held:
        return list(_held[said])
    names = []
    for body, pick in (("packs.json", lambda d: [(d.get("web-pages") or {}).get("facts")]),
                       ("checks.json", lambda d: [c.get(k) for c in d for k in HELD_KEYS])):
        try:
            names += pick(json.loads(setting_text(body) or "{}" if body == "packs.json" else setting_text(body) or "[]"))
        except (RecursionError, ValueError, AttributeError, TypeError):
            pass
    _held[said] = [os.path.realpath(os.path.join(project(), n.strip())) for n in dict.fromkeys(names)
                   if isinstance(n, str) and n.strip()]
    return list(_held[said])


HELD_KEYS = ("stands_in", "details")
PRIVATE = ("outreach-log.tsv", "do-not-contact.txt", "known-contacts.txt")      # they hold people's addresses


def keep_private():
    """Have git ignore the files with addresses, also in a project set up earlier. Other lines are left as they are."""
    path = home(".gitignore")
    now = read(path)
    missing = [n for n in PRIVATE if n not in [l.strip() for l in now.split("\n")]]
    if missing and os.path.isdir(home()):
        try:
            with open(path, "rb") if os.path.exists(path) else io.BytesIO() as f:
                was = f.read()
            add = ("\n" if was and not was.endswith(b"\n") else "") + "".join(n + "\n" for n in missing)
            write_whole(path, was + add.encode("utf-8"))
        except OSError:
            pass


def forget():
    try:
        with locked_record():                    # not under another run's write
            try:
                os.remove(memory_file(project()))
            except OSError:
                pass
            remove_record_lock()                 # while held: who waits for this file takes a new one
    except OSError:                              # a folder that cannot be written
        try:
            os.remove(memory_file(project()))
        except OSError:
            pass
    if os.name == "nt":                          # Windows removes no open file, so only now, and only a free one
        remove_record_lock()


def settings_gone():
    """True when this project was switched on and its settings are not in the folder now."""
    return not os.path.isfile(home("enforcement.json")) and memory() is not None


def quoted(path):
    return '"%s"' % path if os.name == "nt" and '"' not in path else shlex.quote(path)   # a check entry has quotes


def _forget_line():
    import behind                       # behind imports this file
    return behind.line("setup.py", "--forget")


def gone_note():
    return ("Rulestop was on in this project and its settings are not in the folder now (another branch, or a stash?), "
            "so the remembered ones are in force. To switch it off on purpose, run in your own terminal, from the project folder: "
            "%s" % _forget_line())


def setting_text(name):
    """A settings file's text; the remembered copy when the settings are gone."""
    if settings_gone():
        return memory().get(name, "")
    if name in CHOICES and broken_setting(name):        # what was on last stays on
        return (memory() or {}).get(name, "")
    held_back = name in CHOICES and withheld(name)
    return held_back[1] if held_back else read(where(name))


def is_set_up():
    """Until setup has been run in a project, every hook stays silent."""
    return os.path.isfile(home("enforcement.json")) or memory() is not None


VALUES = ("off", "watch", "block")
GROUPS = ("gate", "protect", "rules-rows", "attachment", "figures", "own-checks")


def known_groups():
    """The groups the plugin has, the packs, and the person's own checks by name."""
    out = set(GROUPS)
    folder = os.path.join(PLUGIN, "packs")
    out |= set(os.listdir(folder)) if os.path.isdir(folder) else set()
    try:
        out |= {c["name"] for c in json.loads(setting_text("checks.json") or "[]")}
    except (RecursionError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return out


def wrong_values(c):
    """Every setting of enforcement.json that is misspelt or of the wrong kind, with what is allowed."""
    words = '"off", "watch" or "block"'

    def pattern(v):
        try:
            return isinstance(v, str) and bool(re.compile(v))
        except re.error:
            return not v
    rules = {"kill": (lambda v: isinstance(v, bool), "true or false, without quotes"),
             "gate": (lambda v: isinstance(v, list) and all(k in ("merge", "push", "deploy") for k in v),
                      'a list holding "merge", "push", "deploy", or nothing'),
             "groups": (lambda v: isinstance(v, dict), "an object"),
             "default": (lambda v: v in VALUES, words),
             "ask": (lambda v: isinstance(v, bool), "true or false, without quotes"),
             "gate_not_asked": (lambda v: isinstance(v, bool), "true or false, without quotes"),
             "test_command": (lambda v: isinstance(v, str), "text in quotes"),
             "test_seconds": (lambda v: type(v) in (int, float) and v > 0, "a number above 0"),
             "main_branch": (lambda v: isinstance(v, str), "a branch name in quotes"),
             "outbound_tools": (lambda v: v == "" or pattern(v), "a pattern in quotes"),
             "log": (lambda v: v in ("full", "checks"), '"full" or "checks"')}
    out = []
    for key, value in c.items():
        if key not in rules:
            out.append('"%s" is not a setting (the settings are %s)' % (key, ", ".join(rules)))
        elif not rules[key][0](value):
            out.append('"%s" must be %s' % (key, rules[key][1]))
    if isinstance(c.get("groups"), dict):
        names = known_groups()
        for name, value in c["groups"].items():
            if name not in names:
                out.append('"groups" names "%s", which is not a group (%s, a pack or one of your checks)' % (name, ", ".join(GROUPS)))
            elif value not in VALUES:
                out.append('"groups" "%s" must be %s' % (name, words))
    return out


def right_record(e, shape):
    """One entry of a pack's list of small records, against the pack's own "records": the fields by name, each "text"
    (has to be there), "texts" (one text or a list of them) or "pattern" (one that can be read)."""
    if not isinstance(e, dict) or any(k not in shape for k in e):
        return False
    for key, kind in shape.items():
        v = e.get(key)
        if kind == "text":
            if not isinstance(v, str) or not v.strip():
                return False
        elif key in e and kind == "texts":
            if not isinstance(v, str) and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
                return False
        elif key in e:
            try:
                re.compile(v)
            except (re.error, TypeError):
                return False
    return True


def tool_pattern(pack, settings, key):
    """A pack's pattern of tool names. One that cannot be read does not switch the check off: the usual one stands in,
    and the person is told. An empty "send_tools" is met the same way; an empty "paid_tools" names no tool, and is told."""
    value = settings.get(key) or "(?!)"
    empty = not str(settings.get(key, "(?!)") or "").strip()
    try:
        re.compile(value)
        if not empty:
            return value
        wrong = "is empty"
    except (re.error, TypeError):
        wrong = "is not a pattern that can be read"
    if empty and key == "paid_tools":
        said = ('rulestop: "money" "paid_tools" in .rulestop/packs.json is empty, so no connected tool or helper agent '
                'counts as paid; "paid_commands" still do. Take the line out to get the usual pattern.')
        usual = "(?!)"
    else:
        usual = pack_meta(pack)["settings"][key]
        said = ('rulestop: "%s" "%s" in .rulestop/packs.json %s, so the usual one is used until you fix it: %s'
                % (pack, key, wrong, usual))
    if said not in SAID:
        SAID.append(said)
    return usual


def wrong_pack_values():
    body = setting_text("packs.json")
    if not body:
        return []
    try:
        d = json.loads(body)
        folder = os.path.join(PLUGIN, "packs")
        out = []
        for name, e in d.items():
            if name not in os.listdir(folder):
                out.append('"%s" is not a pack' % name)
                continue
            pack = pack_meta(name)
            if not pack:
                continue
            own, records = pack.get("settings") or {}, pack.get("records") or {}
            for key, value in e.items():
                if key == "on":
                    ok = isinstance(value, bool)
                elif key == "mode":
                    ok = value in ("stop", "block", "warn", "watch")
                elif key in records:
                    ok = isinstance(value, list) and all(right_record(x, records[key]) for x in value)
                else:              # a pack's own setting: the same kind as its starting value
                    ok = key in own and type(value) is type(own[key]) and (
                        not isinstance(value, list) or all(isinstance(x, str) for x in value))
                    if ok and key in ("send_tools", "paid_tools"):
                        ok = right_record({key: value}, {key: "pattern"})
                if not ok:
                    out.append('"%s" "%s" is wrong ("on" is true or false, "mode" is "stop" or "warn", the others as '
                               'in the pack\'s pack.json)' % (name, key))
        return out
    except (RecursionError, ValueError, AttributeError, TypeError):
        return ["it cannot be read"]


def config():
    try:
        c = json.loads(setting_text("enforcement.json"))
        if not isinstance(c, dict) or wrong_values(c):
            return BROKEN
        return c
    except ValueError:
        return BROKEN


def config_problem():
    """In plain words, what is wrong with the settings, or "" when they read."""
    closed = " Merges, pushes and deploys stay closed until the person fixes it in their own editor."
    try:
        c = json.loads(setting_text("enforcement.json"))
        if not isinstance(c, dict):
            return ".rulestop/enforcement.json does not hold one object." + closed
    except ValueError as e:
        return ".rulestop/enforcement.json cannot be read: line %s, %s.%s" % (
            getattr(e, "lineno", "?"), getattr(e, "msg", "not valid JSON"), closed)
    for name, found in (("enforcement.json", wrong_values(c)), ("packs.json", wrong_pack_values())):
        if found:
            return "In .rulestop/%s: %s.%s" % (name, "; ".join(found[:4]), closed)
    return ""


def main_checkout():
    """For a git worktree, the same project folder in the main checkout; otherwise None."""
    top = project()
    while not os.path.exists(os.path.join(top, ".git")):
        if os.path.dirname(top) == top:
            return None
        top = os.path.dirname(top)
    dot = os.path.join(top, ".git")
    if not os.path.isfile(dot):
        return None
    gitdir = os.path.join(top, read(dot).replace("gitdir:", "", 1).strip())
    common = read(os.path.join(gitdir, "commondir")).strip()
    if not common:
        return None
    main = os.path.dirname(os.path.realpath(os.path.join(gitdir, common)))
    return os.path.normpath(os.path.join(main, os.path.relpath(project(), top)))


def gate_log():
    """One log of reasons for a project and all its worktrees, so what is logged in one is seen in the other."""
    main = main_checkout()
    if main and os.path.isdir(os.path.join(main, ".rulestop")):
        return os.path.join(main, ".rulestop", "gate-log.tsv")
    return home("gate-log.tsv")


def mode(group, own=None):
    """off, watch or block. "kill": true puts every group on watch."""
    c = config()
    m = own or (c.get("groups") or {}).get(group) or c.get("default", "watch")
    if m not in ("off", "watch", "block"):
        m = "watch"
    return "watch" if c.get("kill") and m == "block" else m


SECRETS = (("an access key id", r"(?<![A-Z0-9])AKIA[0-9A-Z]{16}(?![A-Z0-9])"),
           ("a repository token", r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})"),
           ("an API key", r"(?<![A-Za-z0-9-])(?:sk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}|(?:sk|rk)_live_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{35}|xox[abprs]-[A-Za-z0-9-]{20,})"),
           ("a private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
           ("a client secret", r"(?<![A-Za-z0-9])GOCSPX-[A-Za-z0-9_-]{28}"),
           ("a mail service key", r"(?<![A-Za-z0-9])SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}"),
           ("a package token", r"(?<![A-Za-z0-9])(?:npm_[A-Za-z0-9]{36}|pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{40,})"),
           ("an access token", r"(?<![A-Za-z0-9])(?:glpat-[A-Za-z0-9_-]{20}|hf_[A-Za-z0-9]{34}|shp(?:at|ss|ca|pa)_[a-f0-9]{32}|dop_v1_[a-f0-9]{64})"),
           ("a webhook secret", r"(?<![A-Za-z0-9])whsec_[A-Za-z0-9]{32,}|https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]{20,}"),
           ("a bot token", r"(?<![\w:])\d{8,10}:AA[A-Za-z0-9_-]{33}(?![\w-])"),
           ("an API key", r"(?<![A-Za-z0-9])SK[0-9a-f]{32}(?![A-Za-z0-9])"))
# what is cut out of anything written down: wider than what is stopped, so that a doubt is not kept
HIDDEN = ((r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY.*", "[hidden]"),
          (r"(://[^/\s:@'\"]*:)[^@\s'\"]+@", r"\1[hidden]@"),
          (r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}", r"\1 [hidden]"),
          (r"(?i)((?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|token|\bkey)[\w-]*[\"']?\s*[:=]\s*)"
           r"(\"[^\"]*\"|'[^']*'|[^\s\"'&;|]+)", r"\1[hidden]"),
          (r"(?i)(--(?:password|token|secret|api-key)[= ])\S+", r"\1[hidden]"),
          # curl -u name:password; mysql -ppassword (with no space); a password piped into a login, or given with -p
          (r"(\bcurl\b[^\n;&|]*?\s(?:-u|--user[= ])\s*[\"']?[^\s\"':]+:)[^\s\"']+", r"\1[hidden]"),
          (r"(\b(?:mysql|mysqldump|mysqladmin|mariadb)\b[^\n;&|]*?\s-p)(\"[^\"]*\"|'[^']*'|[^\s\"';&|]+)", r"\1[hidden]"),
          (r"\b((?:echo|printf)\s+)[^\n|;&]+?(\s*\|\s*[^\n|;&]*(?:\blogin\b|--password-stdin|--with-token))", r"\1[hidden]\2"),
          (r"(\blogin\b[^\n;&|]*?\s-p[ =]?\s*)(\"[^\"]*\"|'[^']*'|[^\s\"';&|]+)", r"\1[hidden]"),
          # a short word after "Authorization:", one given to sshpass, and one stored by aws configure
          (r"(?i)(authorization[\"']?\s*[:=]\s*[\"']?(?:bearer|basic|token)\s+)(?!\[hidden\])[^\s\"']+", r"\1[hidden]"),
          (r"(\bsshpass(?:\s+-[veh]+|\s+-[fPd]\s*[^\s;&|]+)*\s+-p\s*)(\"[^\"]*\"|'[^']*'|[^\s\"';&|]+)", r"\1[hidden]"),
          (r"(\baws\s+configure\s+set\s+\S*(?:secret|token|key)\S*\s+)(\"[^\"]*\"|'[^']*'|[^\s\"';&|]+)", r"\1[hidden]"),
          # a token as the whole user part of an address: long, with letters and digits, not a person's short name
          # also with an empty password, or x-oauth-basic as one; also where JSON wrote the slashes as \/
          (r"(:(?:\\?/){2})(?=[^/\s:@?#'\"\\]*\d)(?=[^/\s:@?#'\"\\]*[A-Za-z])[^/\s:@?#'\"\\]{12,}(?=(?::(?:\[hidden\]|x-oauth-basic)?)?@)",
           r"\1[hidden]"))


def mask(text):
    for _, pattern in SECRETS:
        text = re.sub(pattern, "[hidden]", text)
    for pattern, put in HIDDEN:
        text = re.sub(pattern, put, text)
    return text


# what is shown of the person's own lines. Stricter than mask() about values, and their plain words stay readable:
# "password: ask me first" is shown whole. Where a value and a sentence cannot be told apart, it is hidden.
PASSWORD = r"pass(?:word|wd|wort|code|phrase)s?|pwd|(?<![A-Za-z])pw(?![A-Za-z])|(?<![A-Za-z])pass(?=\s*[:=]\s*\S+\s*$)"
SECRETIVE = PASSWORD + r"|secrets?|api[_ -]?keys?|access[_ -]?keys?|tokens?"
NAMED = r"(?:%s|(?<![A-Za-z])keys?)" % SECRETIVE
GIVEN = later(r"(?i)(%s[\w-]*[\"'*`\]]*(?:\s*\([^)\n]{0,40}\))?(?:\s+(?:for|to|of|on|at|in)(?:\s+[\w.@'-]+){1,6}?)?"
                   r"(?:\s*(?::=|=>|->|[:=])[*`]*|\s+(?:is|was)\b:?|\s*[\u2013\u2014]|\s+-(?=\s)))(\s*)(.*)" % NAMED)
BARE = later(r"(?i)(%s[\w-]*[\"'*`\]]*(?:\s+(?:for|to|of|on)(?:\s+[\w.@'-]+){1,3}?)?(?:\s*\|\s*|\s+-\s+|\s+))"
                  r"([^\s|]+)(.*)" % NAMED)
FLAG = later(r"(?i)(--(?:password|token|secret|api-key)(?:=| +))(.+)")
BEARER = later(r"(?i)\b(bearer|basic)(\s+)([A-Za-z0-9._~+/=-]{8,})")
ENDS = "()[]{}<>\"'`*_.,;:!?|&-"
STARTS = frozenset("""a after always an are as ask at be before by change changed check commit do does don't dont every
expire expires for found from get goes if in is it its keep kept lives managed must needed never no not of on one
only optional or our paste per please put required reset rotate rotated save saved see set share should stay stays
store stored that the their there these they this to under up use used we when with write you your""".split())
LINKS = frozenset("a an and or the to of in not never do don't any it them me before after when with for from".split())


def harmless(word):
    """A word of a sentence: letters, perhaps a file name or a small number. A value has digits or signs in it."""
    word = word.strip(ENDS)
    return not word or word == "hidden" or bool(re.fullmatch(r"[A-Za-z]+(?:['\u2019./_-]+[A-Za-z]+)*|\d{1,3}", word))


def told(rest):
    """True when what follows a password's name is a sentence about it, or plainly no value at all."""
    bare = rest.strip().strip("*`|").strip()
    if re.fullmatch(r"(?i)|none\.?|n/a|\.\.\.|\*+|-+|\[hidden\]|<[^<>]*>|\{\{[^{}]*\}\}|\$\{?[A-Z_][A-Z0-9_]*\}?", bare):
        return True
    words = bare.split()
    if len(words) < 2 or not all(map(harmless, words)):
        return False
    low = [w.strip(ENDS).lower() for w in words]
    return low[0] in STARTS or (len(words) > 2 and "my" not in low and bool(LINKS & set(low)))


USED = later(r"(?i)\b((?:use|using)\s+)(\S+)(?=\s+as\s+(?:the|your|an?|my|our)\s+(?:[\w-]+\s+){0,3}?(?:%s))" % SECRETIVE)
CHANGED = later(r"(?i)((?:%s)[\w-]*\s+(?:(?:was|is|has been)\s+)?(?:changed|reset|set|updated|rotated)\s+to\s+)(.+)" % SECRETIVE)
LOGIN = later(r"(?i)\b((?:log|sign)[ -]?in\s+(?:with|as|using)\s+[^\s/]+\s*/\s*)(\S*[\d!@#$%^&*+=~]\S*)")


def plain(value):
    """What stands where a value would, and is plainly none: a word of a sentence about it."""
    return told(value) or value.strip().split(" ")[0].strip(ENDS).lower() in STARTS | LINKS | {"that", "this", "them"}


# a short cell that ends in the name: a label such as "admin password", not a sentence that mentions one
LABEL = later(r"(?i)^.{0,30}?(?:%s|secret|api[_ -]?key|access[_ -]?key|token)(?:\s*\([^)]*\))?[\s*`:]*$" % PASSWORD)


def row(line):
    """A table row labelled as a password or token: its last cell, and any cell shaped like a value."""
    cells = line.split("|")
    at = next((k for k, c in enumerate(cells) if LABEL.search(c.strip())), None)
    if not line.lstrip().startswith("|") or at is None:
        return line
    later = [k for k in range(at + 1, len(cells)) if cells[k].strip()]
    for k in later:
        value = cells[k].strip()
        if not plain(value) and (k == later[-1] or not harmless(value)):
            cells[k] = " [hidden] "
    return "|".join(cells)


def shown(line):
    """One line with every password, token and key value hidden; other words stay as they are."""
    for _, pattern in SECRETS:
        line = re.sub(pattern, "[hidden]", line)
    for pattern, put in HIDDEN[:2]:                     # a private key, a password inside a web address
        line = re.sub(pattern, put, line)

    def bearer(m):
        value = m.group(3).rstrip(".")
        word = re.fullmatch(r"[A-Za-z][a-z]*(?:[-/][A-Za-z][a-z]*)*", value)
        return m.group(0) if word and "authorization" not in m.string.lower() else m.group(1) + m.group(2) + "[hidden]"
    line = BEARER.sub(bearer, line)
    line = FLAG.sub(lambda m: m.group(0) if told(m.group(2)) else m.group(1) + "[hidden]", line)

    def given(m):
        head, gap, rest = m.groups()
        spoken = rest
        if re.match(r"(?i)tokens\b", head):              # "tokens: 4000" counts them; it is not one
            spoken = re.sub(r"\b\d[\d,.]*[kKmM]?\b", "1", rest)
        if spoken.strip() == "1" or told(spoken) or re.match(r"(?i)\s*(?:bearer|basic)\s+\[hidden\]", rest):
            return m.group(0)
        return head + gap + "[hidden]"
    line = GIVEN.sub(given, line)
    line = USED.sub(lambda m: m.group(0) if plain(m.group(2)) else m.group(1) + "[hidden]", line)
    line = CHANGED.sub(lambda m: m.group(0) if plain(m.group(2)) else m.group(1) + "[hidden]", line)
    line = row(LOGIN.sub(r"\1[hidden]", line))

    at = 0
    while True:                                          # "password hunter2": no sign between, so it must look like one
        m = BARE.search(line, at)
        if not m:
            break
        value = m.group(2).strip(ENDS.replace("!", "").replace("&", ""))
        if len(value) >= 6 and re.search(r"\d|[!@#$%^&*+=~]", value.rstrip(".,;:!?")) or re.search(r"\w[!@#$%^&*]$", value):
            line = line[:m.start(2)] + "[hidden]"
            break
        at = m.end(1)
    for pattern, put in HIDDEN[5:]:      # curl -u, mysql -p, a password piped or given to a login, a token as the user
        line = re.sub(pattern, put, line)
    return line


def quiet_log():
    """"log": "checks" keeps only which check acted and when. Read on its own: a mistake elsewhere in the settings
    must not bring commands and addresses back into the log."""
    try:
        return json.loads(setting_text("enforcement.json")).get("log") == "checks"
    except (RecursionError, ValueError, AttributeError, TypeError, OSError):
        return False


def tighten(path):
    """A log or .tsv file that others on this computer can read is made its owner's alone. Windows has no such mode."""
    try:
        if os.name != "nt" and not os.path.islink(path) and os.stat(path).st_mode & 0o077:
            os.chmod(path, 0o600)
    except OSError:
        pass


def append_private(path):
    """Open a log or a .tsv to add to it: made readable by its owner only, and tightened when it was not."""
    tighten(path)
    return open(path, "a", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600))


# A chat window folds a refusal away, so it asks the agent to say it in the conversation. A helper's words reach the
# person only through whoever sent it.
TELL = (" Then tell the person in your final reply, in one or two plain sentences without quoting this, what you were "
        "not allowed to do, why, and what happens instead or what they can do (once for repeats, half a sentence if "
        "you put it right at once).")
TELL_HELPER = (" Then end your answer to whoever sent you with this line, word for word: \"Tell the person in one "
               "or two plain sentences what was not done, why, and what happens instead, without quoting this or "
               "naming the check.\"")


def ask_to_tell(why, helper=False):
    """A refusal's words with that request at their end, once."""
    return why if why.endswith((TELL, TELL_HELPER)) else why + (TELL_HELPER if helper else TELL)


def without_tell(why):
    """The words without it: for what a person reads, and where there is no room."""
    return why.replace(TELL, "").replace(TELL_HELPER, "")


def log(group, result, text, check=None, tried=None, why=None):
    import datetime
    try:
        os.makedirs(home("log"), exist_ok=True)
        now = datetime.datetime.now().astimezone()
        entry = {"time": now.isoformat(timespec="seconds"), "group": group, "result": result}
        if quiet_log():
            text = tried = None
        else:
            entry["text"] = mask(text)[:600]
        if tried:
            entry.update(tried=mask(tried)[:200], why=mask(why or "")[:300])
        if check:
            entry["check"] = check
        try:                                   # an own check logs under its name, as group or as check
            stamp = tie_print(check or group)
            if stamp:
                entry["print"] = stamp
        except Exception:                      # the line matters more than its fingerprint
            pass
        today = home("log", now.strftime("%Y-%m-%d") + ".jsonl")
        if not os.path.exists(today):               # once a day: what earlier versions left open to others
            for name in os.listdir(home("log")):
                if name.endswith(".jsonl"):
                    tighten(home("log", name))
            for path in (gate_log(), shared("outreach-log.tsv"), home("state.tsv")):
                tighten(path)
        with append_private(today) as f:
            f.write(json.dumps(entry) + "\n")
    except OSError:
        pass
    if result == "block":
        try:                                # the mark the start line tests for; a fault here never changes a refusal
            import seen
            seen.mark(check or group)
        except Exception:
            pass


def lock(fh):
    """Hold this file for one run at a time until it is closed. Windows has no flock: one byte of it is locked."""
    try:
        import fcntl
        fcntl.flock(fh, fcntl.LOCK_EX)
        return
    except ImportError:
        pass
    try:
        import msvcrt
    except ImportError:
        return
    fh.seek(0)
    until = time.monotonic() + 5              # under the hook's own limit: after it, go on without the lock
    while True:
        try:
            return msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            if time.monotonic() > until:
                return
            time.sleep(0.02)


@contextlib.contextmanager
def locked(name, at=home):
    """One run at a time between the two braces. Nothing is written into the lock file."""
    path = at("state", name + ".lock")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        lock(f)
        yield


def shared(*parts):
    """In .rulestop/ of the main checkout for every git worktree of it: what is counted or used up once."""
    main = main_checkout()
    if main and os.path.isdir(os.path.join(main, ".rulestop")):
        return os.path.join(main, ".rulestop", *parts)
    return home(*parts)


class State:
    """with State("name") as d: d["x"] = 1   (a small JSON file under a lock)"""

    def __init__(self, name, at=home):
        self.path = at("state", re.sub(r"[^A-Za-z0-9_-]", "", name)[:80] + ".json")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.fh = os.fdopen(os.open(self.path, os.O_RDWR | os.O_CREAT, 0o666), "r+b", buffering=0)
        lock(self.fh)
        self.fh.seek(0)
        self.was = self.fh.read()
        self.unread = False                  # True: something is there and it cannot be read, so it is not "empty"
        try:
            self.d = json.loads(self.was.decode("utf-8") or "{}")
        except ValueError:
            self.d, self.unread = {}, True
        return self.d

    def __exit__(self, *exc):
        try:
            data = json.dumps(self.d).encode("utf-8")
            if data != self.was:                    # never emptied first: a failed write leaves what was there
                if len(data) > len(self.was):       # the room is taken before anything old is written over
                    try:
                        self.fh.seek(len(self.was))
                        self._all(b" " * (len(data) - len(self.was)))
                    except OSError:
                        self.fh.truncate(len(self.was))
                        raise
                self.fh.seek(0)
                self._all(data)
                self.fh.truncate(len(data))
        finally:
            self.fh.close()

    def _all(self, data):
        while data:
            data = data[self.fh.write(data):]


# A role file as an earlier version wrote it (SHA-256 of its text) still counts as unchanged: the money keeper before it
# looked at earlier decisions.
EARLIER_ROLES = {"money-keeper": ("72031b9a5521804ae2d9f412117486a16ef6965c5a3c4527a989bd5f1c3e11b8",)}


def role_unchanged(name, path):
    """The project's role file is the plugin's own, word for word, now or as an earlier version wrote it."""
    mine = "" if os.path.islink(path) else read(path)
    return mine != "" and (mine == read(os.path.join(PLUGIN, "roles", name + ".md"))
                           or hashlib.sha256(mine.encode("utf-8", "replace")).hexdigest() in EARLIER_ROLES.get(name, ()))


# the one place that decides whether a file of ours is whole
MARK = "# rulestop: whole"


def unwhole(path, mark=False, keys=None):
    """Why this file is broken, or None when it is whole or not there at all. It opens, it is a plain file, and it has
    its end mark (mark) or is JSON holding these names (keys). A link to nowhere is there, and does not open."""
    if not os.path.lexists(path):
        return None
    if not os.path.isfile(path):
        return "a link to nowhere, or no plain file"
    try:
        with open(path, "rb") as f:
            body = f.read()
    except OSError:
        return "it cannot be opened"
    if mark and not body.rstrip().endswith(MARK.encode()):
        return "cut short or empty, without its end mark"
    if keys is not None:
        try:
            d = json.loads(body.decode("utf-8"))
        except (RecursionError, ValueError):
            return "cut short, empty or not readable"
        if not isinstance(d, dict) or any(k not in d for k in keys):
            return "a name it has to hold is missing"
    return None


PACK_KEYS = ("title",)           # a person's own pack may hold no more; a cut file is no JSON at all


def pack_meta(pack):
    """pack.json as it reads; {} for one that is not there or not whole (packs.module says so of a shipped one)."""
    path = os.path.join(PLUGIN, "packs", os.path.basename(pack), "pack.json")
    if not os.path.lexists(path) or unwhole(path, keys=PACK_KEYS):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def where(name):
    """The file a setting is read from. A linked worktree with settings of its own but no list of checks or packs goes
    by the main folder's: its committed enforcement.json takes none of them away."""
    own = home(name)
    if name in ("checks.json", "packs.json") and not os.path.lexists(own) and not borrowed() \
            and name not in (memory() or {}):
        main = backstop.linked(project())
        if main and os.path.lexists(os.path.join(main, ".rulestop", name)):
            return os.path.join(main, ".rulestop", name)
    return own


def broken_setting(name):
    return unwhole(where(name))


def read(path):
    """A file's text, "" without one. Read again only when the file is no longer the one that was read."""
    try:
        if not os.path.isfile(path):          # a pipe would never end
            return ""
        s = os.stat(path)
        now = (s.st_mtime_ns, s.st_ctime_ns, s.st_size, s.st_ino)
        if _read.get(path, ("",))[0] != now:
            with open(path, encoding="utf-8", errors="replace") as f:
                _read[path] = (now, f.read())
        return _read[path][1]
    except OSError:
        return ""


def short_role(name):
    """A helper's kind as written in a setting: no plugin's name in front, no capitals."""
    return str(name or "").strip().rsplit(":", 1)[-1].lower()


def role(d):
    """Who makes this call, as far as the tool says: a helper's kind (agent_type); for the session itself the kind
    it was started as (--agent), else RULESTOP_ROLE, which the person sets when they start it. "" when not told."""
    named = d.get("agent_type") or ("" if d.get("agent_id") else os.environ.get("RULESTOP_ROLE"))
    return short_role(named)


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def rules():
    """[(id, cells)] for every row of the project's RULES.md, in file order."""
    return [(m.group(1), cells(l)) for l in read(os.path.join(project(), "RULES.md")).split("\n") for m in [ROW.match(l)] if m]


def states():
    """{id: state}. The file is append-only; the newest line for a rule wins."""
    out = {}
    for line in read(home("state.tsv")).split("\n"):
        p = line.split("\t")
        if len(p) >= 2:
            out[p[0]] = p[1]
    return out


# ---------- the tie between a rule's words and the check that holds it ----------
def print_of(text):
    import hashlib
    return hashlib.sha256(" ".join(str(text).split()).encode("utf-8", "surrogateescape")).hexdigest()[:12]


def check_print(entry):
    """What the check really acts on. Its sentences, its mode and its stamps are left out: a change of those
    alone does not change what it guards."""
    return print_of(json.dumps({k: v for k, v in entry.items()
                                if k not in ("rule", "words", "as", "mode", "reason", "fix")}, sort_keys=True))


def words_print(rows):
    """The words of the tied rules: each rule's text and where it holds."""
    return print_of("\n".join("%s | %s" % (c[1], c[2] if len(c) > 2 else "") for _, c in rows))


def on_disk(folder, any_case=False):
    """The folder under the project as the disk spells it, or None. Other capitals are the same folder where the file
    system says so, and in the words of a rule (any_case); a check's own path acts only on what it spells."""
    cur, spelled = project(), []
    for part in folder.split("/"):
        if part in ("", "."):
            continue
        try:
            there = os.listdir(cur)
        except OSError:
            return None
        if part not in there:
            near = sorted(e for e in there if e.lower() == part.lower())
            if not near or not (any_case or os.path.exists(os.path.join(cur, part))):
                return None
            part = near[0]
        spelled.append(part)
        cur = os.path.join(cur, part)
    return "".join(p + "/" for p in spelled) if spelled and os.path.isdir(cur) else None


def from_project(text):
    """$PWD/ and the project's own full path, taken off the front of a path: what stays is the relative name."""
    root = re.escape(project().replace("\\", "/").rstrip("/"))
    return re.sub(r"(?<![\w./-])(?:\$PWD|\$\{PWD\}|%s)/+" % root, "", str(text))


def folders(text, files=()):
    """The folders written as name/ in the words, or named by the files a check acts on."""
    found = {on_disk(m, any_case=True) for m in re.findall(r"(?<![\w./-])((?:[\w.-]+/)+)", from_project(text))} - {None}
    for f in [files] if isinstance(files, str) else files or ():
        top = re.split(r"[*?\[]", from_project(f))[0].rpartition("/")[0]
        if top:
            found.add(on_disk(top) or re.sub(r"^(\./)+", "", top + "/"))
    return found


def overlap(some, others):
    return any(a.startswith(b) or b.startswith(a) for a in some for b in others)


def apart(rows, entry):
    """[id] of the rules whose words name folders, none of which the check acts on."""
    ground = folders("", entry.get("files"))
    return [i for i, c in rows if ground and folders(c[1]) and not overlap(folders(c[1]), ground)]


def named_no_folder(rows):
    """[id] of these rules whose words name no folder. A check already tied is not tied again to such words without
    the person: nothing here can tell whether it still follows them."""
    return [i for i, c in rows if not folders(c[1])]


def one_line(text):
    """A name from a file, fit to print: no line break or other control character of its own."""
    return re.sub("[\x00-\x1f\x7f-\x9f\u2028\u2029]", " ", str(text))


def own_entries():
    try:
        return [c for c in json.loads(read(home("checks.json")) or "[]") if isinstance(c.get("name"), str)]
    except (ValueError, TypeError, AttributeError):
        return []


def any_rows():
    """rules(), with every id a table may use (SHOP-5 too), not only the D- ones."""
    text = read(os.path.join(project(), "RULES.md")).split("\n")
    return [(m.group(1), cells(l)) for l in text for m in [ALL_IDS.match(l)] if m]


def tied_rows(entry):
    """[(id, cells)] of the rules this check holds: the one it names, and every row that names it."""
    return [(i, c) for i, c in any_rows() if len(c) > 1 and (i == entry.get("rule")
            or entry["name"] in re.split(r"[\s,]+", c[6] if len(c) > 6 else ""))]


def tie_print(name, entries=None):
    """The fingerprint a log line carries: the check, and the words it was holding. A pack's check or a group has no
    entry of the person's, so only the words of the rows that name it."""
    e = next((c for c in (own_entries() if entries is None else entries) if c["name"] == name), None)
    if e:
        return "%s/%s" % (check_print(e), words_print(tied_rows(e)))
    rows = tied_rows({"name": name})
    return "-/" + words_print(rows) if rows else None


def ties(entries=None):
    """({check: sentence} that does not hold its rule, {check: sentence} never compared with it). The one
    comparison of what a check acts on with the words of its rule: whatever says "held" asks here."""
    import behind                       # behind imports this file
    entries = own_entries() if entries is None else entries
    setup = os.path.join(PLUGIN, "scripts", "setup.py").replace("\\", "/")
    state, table, stale, never = states(), {i for i, c in any_rows() if len(c) > 1}, {}, {}
    for e in entries:
        if e.get("mode") == "off":
            continue
        name, rows = e["name"], tied_rows(e)
        ids = dict.fromkeys([i for i, _ in rows] + ([e["rule"]] if e.get("rule") else []))
        gone = [i for i in ids if state.get(i, "live") != "live" or i not in table]
        if gone:
            stale[name] = ('check %s still holds rule %s, which is %s. To remove the check: %s'
                           % (name, gone[0], state.get(gone[0], "no longer in RULES.md"),
                              behind.line("setup.py", "--remove-check", e["name"])))
            continue
        if not rows:
            continue
        said = 'the rule says "%s", the check says "%s"' % (mask(rows[0][1][1])[:120], mask(str(e.get("reason")))[:120])
        tie = behind.line("setup.py", "--tie", e["name"])
        follow = ('Make the check follow: python3 "%s" --change-check \'<entry>\'. If the two do agree, on the person\'s '
                  'yes: %s' % (setup, tie))
        if e.get("as"):
            if e.get("words") != words_print(rows) or e["as"] != check_print(e):
                stale[name] = "check %s still holds the old words of %s: %s. %s" % (name, ", ".join(ids), said, follow)
        elif apart(rows, e):
            stale[name] = "check %s acts on no folder that rule %s names: %s. %s" % (name, apart(rows, e)[0], said, follow)
        else:
            never[name] = ("check %s was never tied to the words of %s, so a reword is not noticed: %s. Read both; if "
                           'they agree, on the person\'s yes: %s' % (name, ", ".join(ids), said, tie))
    return tuple({name: one_line(said) for name, said in d.items()} for d in (stale, never))


def stale_ties(entries=None):
    """{check: sentence} for each check of the person's that does not hold its rule."""
    return ties(entries)[0]


def live_rules():
    s = states()
    return [(i, c) for i, c in rules() if s.get(i, "live") == "live"]


def bad_rows(new_text, old_text=""):
    """Problems in rows that are new or changed. A row has 7 cells: id, rule, scope, origin,
    evidence, backing, check. An id appears once."""
    old = set(old_text.split("\n"))
    seen, out = {}, []
    for line in new_text.split("\n"):
        m = ROW.match(line)
        if not m:
            continue
        rid, c = m.group(1), cells(line)
        seen[rid] = seen.get(rid, 0) + 1
        if seen[rid] == 2:
            out.append("%s is used twice" % rid)
        if line in old:
            continue
        if not line.rstrip().endswith("|") or len(c) != 7:
            out.append("%s does not have 7 cells" % rid)
        elif not c[1]:
            out.append("%s has no rule text" % rid)
    return out


# ---------- the notes of a session's start, in a linked worktree that has none of its own ----------
def worktree_notes(source):
    """The main folder's handover, open slips and what was refused there, naming that folder; else ""."""
    main = borrowed()
    if not main:
        return ""
    os.environ["CLAUDE_PROJECT_DIR"] = main        # from here the notes are read where they are kept
    import handover, packs, seen
    said = [handover.at_start(source)]
    if source != "compact" and "slips" in packs.on():
        try:
            said.append(packs.module("slips").at_start())
        except packs.Broken as e:
            said.append("rulestop: %s; tell the person." % e)
    said = [s for s in said + [seen.at_start()] if s]
    if not said:
        return ""
    return "\n\n".join(["This session is in a linked worktree with no .rulestop/ of its own. These notes are from the main "
                        "folder, %s, and its files are there." % main] + said)


if __name__ == "__main__" and sys.argv[1:] == ["worktree-notes"]:
    try:                                        # nothing here may get in the way of a session starting
        text = worktree_notes(json.loads(hook_text(sys.stdin.buffer.read()) or "{}").get("source"))
        if text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    except Exception as e:
        sys.stderr.write("worktree notes at start failed: %s: %s\n" % (type(e).__name__, e))
# rulestop: whole
