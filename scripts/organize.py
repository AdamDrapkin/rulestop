#!/usr/bin/env python3
"""Put a project's agent setup in order. Nothing of yours changes until "apply" is run.
  organize.py look                what is there, what is said twice, what clashes, what is long, what the hooks run
  organize.py answers             print a fresh name in .organize/, this run's own, for the answers file
  organize.py plan                write drafts into .organize/draft/ and show before and after
  organize.py plan --answers FILE  take in the agent's answers on the ten jobs and draft only what is missing,
                                   and move the lines it says belong elsewhere, word for word
  organize.py show                show the drafts again (after editing them) with their new code
  organize.py apply --yes CODE [--keep-in-order]   copy every file it touches, then write the drafts shown under CODE
  organize.py undo                take back the last apply; run it again for the one before
  organize.py offer [no]          whether to ask about organizing at the end of setup; "no" is remembered
  organize.py keep on|off         the session start and end reminders
  organize.py start | stop        used by the hooks"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, difflib, hashlib, json, os, re, secrets, shlex, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import behind
import lib  # noqa: E402

ORDER = ("CLAUDE.md", "RULES.md", "DECISIONS.md", "PROGRESS.md", "HANDOFF.md", "NEXT.md", "QUESTIONS.md")
ABOUT = {"RULES.md": "your rules, one a row", "DECISIONS.md": "choices already made, and why",
         "PROGRESS.md": "what is done and what is left", "HANDOFF.md": "what the last session left",
         "NEXT.md": "the one next step; read it first", "QUESTIONS.md": "what only you can answer"}
SMALL_FILES = 20                      # assumed: a project of at most this many files, its CLAUDE.md not long, is small
LONG_CLAUDE = 200                     # Claude Code docs, memory page: "target under 200 lines per CLAUDE.md file"
ASK_SETUP = "Shall I look at how your files are set up?"
MOST = 3                              # this many of the five questions already answered: offer the gaps, not sorting
LONG_SKILL = 500                      # Anthropic skill authoring guide: SKILL.md body under 500 lines
MOVED = "docs/from-CLAUDE.md"           # written by earlier versions, so their applies can still be undone
MARK = "## Where things are (organize)"
SKIP = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", ".organize", ".rulestop", "target"}
RULE = re.compile(r"\b(never|always|must|do not|don't|don’t|only|before|ask first|ask me|should|avoid)\b|^no\s", re.I)
ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
BULLET = re.compile(r"^[-*+]\s+")          # left off a rule row; a number may be a year, so it is kept
LIMIT = re.compile(r"\b(under|over|at most|at least|more than|less than|no more|up to|within|maximum|minimum|limit)\b", re.I)
NEGATIVE = re.compile(r"\b(never|not|no|don't|don’t|avoid)\b", re.I)
OPPOSITES = (("never", "always"), ("no", "yes"), ("short", "long"))
# how long or full an answer is to be: these clash on the thing they describe, even when one line says more
LENGTHS = (("short", "long"), ("brief", "long"), ("short", "detailed"), ("brief", "detailed"), ("concise", "detailed"),
           ("concise", "verbose"), ("short", "verbose"))
# words that say when or how, not what the line is about
FILLER = set("use using keep make be should must after before every each change changes when done without asking "
             "ask first only also yes short long detailed".split())
SMALL_WORDS = set("a an the to of in on for and or is are be it this that with your you my me i we our do does always "
                  "never not no don't don’t avoid must should please any all when if as at by from".split())


# ---------- reading ----------
PLACE = []


def root():
    if not PLACE:
        PLACE.append(find_root(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    return PLACE[0]


def claude_home():
    return os.path.realpath(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"))


def forbidden(folder):
    """The home folder, the top of the disk, and Claude's own folders are never organized."""
    homes = [os.path.realpath(h) for h in (os.path.expanduser("~"), os.environ.get("HOME"), os.environ.get("USERPROFILE")) if h]
    own = [claude_home()] + [os.path.join(h, ".claude") for h in homes]
    here = os.path.normcase(folder)          # Windows names ignore the case of letters
    return (here in [os.path.normcase(h) for h in homes + [os.path.realpath(os.sep)]]
            or any(here == o or here.startswith(o + os.sep) for o in map(os.path.normcase, own)))


def find_root(start):
    """The folder itself or the nearest one above it that has a CLAUDE.md or a git folder."""
    here = start = os.path.realpath(start)
    while not forbidden(here):
        if any(os.path.exists(os.path.join(here, *m)) for m in (("CLAUDE.md",), (".claude", "CLAUDE.md"), (".git",))):
            return here
        if os.path.dirname(here) == here:
            break
        here = os.path.dirname(here)
    return start


def full(rel):
    return os.path.join(root(), *rel.split("/"))


def data(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def sha(b):
    return None if b is None else hashlib.sha256(b).hexdigest()


def write(path, body, mode=None):
    """Into a temporary file beside the target, then swapped in: a stop half way leaves the old file whole."""
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    if mode is None:
        try:
            mode = os.stat(path).st_mode & 0o7777
        except OSError:
            mask = os.umask(0)
            os.umask(mask)
            mode = 0o666 & ~mask
    handle, temp = tempfile.mkstemp(dir=folder, prefix=".organize-tmp-")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(body)
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        if os.path.lexists(temp):
            os.remove(temp)


def linked(rel):
    """Why writing rel would reach somewhere else, or None."""
    parts = rel.split("/")
    if os.path.isabs(rel) or ".." in parts:
        return "%s leads out of the project" % rel
    path = root()
    for part in parts:
        path = os.path.join(path, part)
        if os.path.islink(path):
            return "%s is a link to somewhere else" % os.path.relpath(path, root())
    if os.path.isfile(path) and os.stat(path).st_nlink > 1:
        return "%s is a hard link: another file elsewhere would change with it" % rel
    if os.path.lexists(path) and os.path.realpath(path) != path:
        return "%s leads out of the project" % rel
    return None


def own_folder_fault():
    """.organize and everything in it has to be plain files and folders of this project."""
    if linked(".organize"):
        return linked(".organize")
    top = full(".organize")
    if os.path.lexists(top) and not os.path.isdir(top):
        return ".organize is a file, not a folder"
    for folder, dirs, files in os.walk(top):
        for name in dirs + files:
            fault = linked(os.path.relpath(os.path.join(folder, name), root()).replace(os.sep, "/"))
            if fault:
                return fault
    return None


def blocked(rel):
    """Why rel cannot be written or removed now, or None."""
    path = full(rel)
    if os.path.lexists(path):
        if os.path.isdir(path):
            return "%s is a folder" % rel
        if not os.stat(path).st_mode & 0o222 or not os.access(path, os.W_OK):
            return "%s is read-only" % rel
    folder = os.path.dirname(path)
    while not os.path.lexists(folder):
        folder = os.path.dirname(folder)
    if not os.path.isdir(folder):
        return "%s is a file where a folder is needed" % os.path.relpath(folder, root())
    if not os.access(folder, os.W_OK | os.X_OK):
        return "the folder of %s is read-only" % rel
    return None


def tidy(folder, stop):
    """Remove empty folders from folder upward, not including stop."""
    while folder != stop and folder.startswith(stop + os.sep):
        try:
            os.rmdir(folder)
        except OSError:
            return
        folder = os.path.dirname(folder)


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def walk(limit=20000):
    """Relative paths of the project's files, leaving out tool folders."""
    out = []
    for folder, dirs, files in os.walk(root()):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not os.path.isfile(os.path.join(folder, d, ".git")))
        for name in sorted(files):
            out.append(os.path.relpath(os.path.join(folder, name), root()).replace(os.sep, "/"))
            if len(out) >= limit:
                return out
    return out


def kinds():
    """The setup, by kind: {kind: [(shown name, path)]}."""
    out = {k: [] for k in ("instructions", "rules files", "agents", "skills", "notes and loose documents")}
    for rel in walk():
        low, name = rel.lower(), rel.split("/")[-1]
        if not low.endswith((".md", ".mdc", ".txt")) and name not in (".cursorrules",):
            continue
        if name in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", ".cursorrules"):
            kind = "instructions"
        elif low.startswith((".claude/rules/", ".cursor/rules/")):
            kind = "rules files"
        elif low.startswith(".claude/agents/"):
            kind = "agents"
        elif low.startswith(".claude/skills/"):
            if name != "SKILL.md":
                continue
            kind = "skills"
        elif low.startswith(".") or name.lower() in ("license.txt", "license.md", "requirements.txt", "robots.txt"):
            continue
        else:
            kind = "notes and loose documents"
        out[kind].append((rel, full(rel)))
    user = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    mine = os.path.join(user, "CLAUDE.md")
    if os.path.isfile(mine):
        out["instructions"].append(("your own CLAUDE.md for every project (read only)", mine))
    return out


def lines_of(path):
    return (data(path) or b"").decode("utf-8", "replace").replace("\r\n", "\n").split("\n")


def count(path):
    lines = lines_of(path)
    return len(lines) - (lines[-1] == "")


def walked(lines):
    """For each line, (why it is in a block: "comment", "code" or None, the number of the line that block began on)."""
    out, fence, comment, front, began = [], None, False, False, 0
    for n, line in enumerate(lines):
        t = line.strip()
        why = None
        inside = front or fence or comment
        if n == 0 and t == "---":
            front, why = True, "code"
        elif front:
            front, why = t != "---", "code"
        elif fence:
            why = "code"
            if re.match(r"%s{%d,}\s*$" % (fence[0], len(fence)), t):
                fence = None
        elif comment:
            why, comment = "comment", "-->" not in t or t.rfind("<!--") > t.rfind("-->")
        else:
            m = re.match(r"(?:(?:[-*+]|\d+[.)])\s+)?(`{3,}|~{3,})", t)
            if m:
                fence, why = m.group(1), "code"
            elif "<!--" in t:
                why, comment = "comment", t.rfind("<!--") > t.rfind("-->")
        if not inside:
            began = n + 1
        out.append((why, began))
    return out


def frozen_lines(lines):
    """For each line, why it must not be touched ("comment", "code") or None."""
    return [why for why, _ in walked(lines)]


def blocks(lines):
    """[(first line, last line)] of each fenced code block, comment and top block, numbered from 1."""
    found = {}
    for n, (why, began) in enumerate(walked(lines), 1):
        if why:
            found[began] = n
    return sorted(found.items())


def sentences(found):
    """(file, line number, text) for every line of prose in the files that instruct."""
    out = []
    for kind in ("instructions", "rules files", "agents", "skills"):
        for shown, path in found[kind]:
            lines = lines_of(path)
            for n, (line, why) in enumerate(zip(lines, frozen_lines(lines)), 1):
                t = line.strip()
                if not why and t and not t.startswith(("#", "|", "@")):
                    out.append((shown, n, ITEM.sub("", t)))
    return out


def words(text):
    return re.findall(r"[a-z0-9’']+", text.lower())


def key(text):
    return frozenset(w for w in words(text) if w not in SMALL_WORDS and not w.isdigit())


def alike(a, b):
    return len(a & b) / len(a | b) if a or b else 0


def same_line(a, b):
    """True when two lines say the same, by their words. It does not judge meaning."""
    wa, wb = words(a), words(b)
    return wa == wb or (min(len(wa), len(wb)) >= 6 and alike(set(wa), set(wb)) >= 0.85
                        and bool(NEGATIVE.search(a)) == bool(NEGATIVE.search(b))
                        and re.findall(r"\d+", a) == re.findall(r"\d+", b))


def said_twice(sents):
    groups = []
    for f, n, t in sents:
        w = words(t)
        if len(w) < 4:
            continue
        for g in groups:
            if same_line(t, g["t"]):
                g["at"].append("%s:%d" % (f, n))
                break
        else:
            groups.append({"w": w, "t": t, "at": ["%s:%d" % (f, n)]})
    return [g for g in groups if len(g["at"]) > 1]


def subject(text):
    return frozenset(w for w in key(text) if w not in FILLER)


def against(a, b):
    """True when two lines read as a rule and its plain opposite on the same subject. Words only."""
    sa, sb = subject(a), subject(b)
    shared = len(sa & sb)
    if not shared:
        return False
    part = shared / min(len(sa), len(sb))
    wa, wb = set(words(a)), set(words(b))
    for x, y in LENGTHS:
        one, two = (x, y) if x in wa and y in wb else (y, x)
        if one in wa and two in wb and two not in wa and one not in wb:
            la, lb = sa - {x, y}, sb - {x, y}
            if la and lb and (la <= lb or lb <= la):
                return True
    close = part == 1 and (min(len(sa), len(sb)) > 1 or sa == sb)
    if close and any((x in wa and y in wb and y not in wa) or (y in wa and x in wb and x not in wa)
                     for x, y in OPPOSITES):
        return True
    if bool(NEGATIVE.search(a)) != bool(NEGATIVE.search(b)):
        if close:
            return True
        if len(key(a) & key(b)) >= 2 and alike(key(a), key(b)) >= 0.6:
            return True
    na, nb = re.findall(r"\d+", a), re.findall(r"\d+", b)
    return bool(na and nb and na != nb and len(key(a) & key(b)) >= 2 and alike(key(a), key(b)) >= 0.75)


def clash_pairs(sents):
    """At least one of the two has to read as a rule or a limit: two lines of history with two years are no
    clash. The other may be any short line ("Push to main when done")."""
    opposite = {w for pair in OPPOSITES + LENGTHS for w in pair}
    short = [(s, bool(RULE.search(s[2]) or LIMIT.search(s[2]) or opposite & set(words(s[2]))))
             for s in sents if len(words(s[2])) <= 20][:1500]
    return [(a, b) for i, (a, x) in enumerate(short) for b, y in short[i + 1:] if (x or y) and against(a[2], b[2])]


# A line named in a question is marked while the drafts are made, and numbered once they are all made.
LINE = re.compile("\x01([^\x01]+)\x01(\\d+)\x01")


def mark_line(rel, n):
    return "\x01%s\x01%d\x01" % (rel, n)


def as_now(text):
    """With the numbers the lines have before anything changes."""
    return LINE.sub(lambda m: "%s:%s" % (m.group(1), m.group(2)), text)


def number_after(drafts):
    """Gives every marked line in the drafts the number it has once the drafts are written."""
    bare = lambda t: [x.rstrip("\r").lstrip("\ufeff") for x in t.split("\n")]
    final = {rel: bare(as_now(text)) for rel, text in drafts.items()}

    def number(m):
        rel, n = m.group(1), int(m.group(2))
        if rel in final and os.path.isfile(full(rel)):
            old = bare(data(full(rel)).decode("utf-8", "replace"))
            for i, j, size in difflib.SequenceMatcher(None, old, final[rel], autojunk=False).get_matching_blocks():
                if i < n <= i + size:
                    n = j + n - i
                    break
        return "%s:%d" % (rel, n)
    for rel in drafts:
        drafts[rel] = LINE.sub(number, drafts[rel])


def clash_line(a, b):
    return '"%s" (%s:%d) against "%s" (%s:%d)' % (lib.shown(a[2])[:90], a[0], a[1], lib.shown(b[2])[:90], b[0], b[1])


def too_long(found):
    out = []
    for kind, limit in (("instructions", LONG_CLAUDE), ("rules files", LONG_CLAUDE), ("skills", LONG_SKILL)):
        for shown, path in found[kind]:
            if count(path) > limit:
                out.append("%s: %d lines (aim under %d)" % (shown, count(path), limit))
    for f, n, t in sentences(found):
        if len(t) > 600:
            out.append("%s:%d: one line of %d characters" % (f, n, len(t)))
    return out


def hooks():
    """["PreToolUse (.claude/settings.json)", ...]"""
    out = []
    for name in (".claude/settings.json", ".claude/settings.local.json"):
        try:
            events = json.loads((data(full(name)) or b"{}").decode("utf-8", "replace")).get("hooks") or {}
            out += ["%s (%s)" % (e, name) for e in events]
        except (ValueError, AttributeError, TypeError):
            out.append("%s cannot be read" % name)
    folder = full(".git/hooks")
    if os.path.isdir(folder):
        out += ["git %s" % n for n in sorted(os.listdir(folder)) if not n.endswith(".sample")]
    return out


def rule_lines(sents):
    rules, seen = [], set()
    for f, n, t in sents:
        if RULE.search(t) and tuple(words(t)) not in seen:
            seen.add(tuple(words(t)))
            rules.append((f, n, t))
    return rules


def few(items, n=6):
    return ["  " + i for i in items[:n]] + (["  and %d more" % (len(items) - n)] if len(items) > n else [])


# ---------- facts only ----------
SCRIPT = re.compile(r"""[^\s"';&|()=<>]+\.(?:py|sh|bash|js|mjs|cjs|ts|rb|pl)(?![\w.])""")
SETTINGS = (".claude/settings.json", ".claude/settings.local.json")


def parsed(rel):
    try:
        return json.loads((data(full(rel)) or b"{}").decode("utf-8", "replace"))
    except (ValueError, RecursionError):
        return None


def followed():
    """Each hook of the settings files, with the script its command names and whether that script is there."""
    out = []
    for name in SETTINGS:
        settings = parsed(name)
        if settings is None:
            out.append("%s cannot be read" % name)
            continue
        try:
            events = (settings or {}).get("hooks") or {}
            found = [(event, str(g.get("matcher") or ""), str(h.get("command") or ""))
                     for event, groups in events.items() for g in groups for h in g.get("hooks") or []]
        except (AttributeError, TypeError):
            out.append("%s cannot be read" % name)
            continue
        for event, matcher, command in found:
            bare = re.sub(r"\$\{?CLAUDE_PROJECT_DIR\}?", ".", command.replace('"', "").replace("'", ""))
            start = "%s %s (%s)" % (event, matcher, name) if matcher else "%s (%s)" % (event, name)
            scripts = SCRIPT.findall(bare)
            if not scripts:
                out.append("%s: a command that names no script file" % start)
            for script in scripts:
                if "$" in script:
                    out.append("%s: %s: outside the project, not looked for" % (start, script))
                else:
                    there = os.path.isfile(os.path.join(root(), os.path.expanduser(script)))
                    out.append("%s: %s: %s" % (start, script[2:] if script.startswith("./") else script,
                                               "there" if there else "MISSING"))
    return out


def switches():
    """Settings that are off: "off", "disabled": true, "enabled": false, "kill": true."""
    rels = list(SETTINGS)
    for folder in (".rulestop", "rules", "."):
        try:
            names = sorted(os.listdir(os.path.join(root(), folder)))
        except OSError:
            continue
        rels += [n if folder == "." else folder + "/" + n for n in names if n.endswith(".json")
                 and (folder != "." or re.search(r"enforcement|hooks|limits", n))]
    out = []

    def walk_in(rel, value, at):
        pairs = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
        for k, v in pairs:
            here, word = at + [str(k)], str(k).lower()
            if v == "off" or (v is True and (word.startswith("disable") or word == "kill")) \
                    or (v is False and word in ("enabled", "on")):
                out.append("%s: %s is %s" % (rel, ".".join(here), "off" if v == "off" else json.dumps(v)))
            walk_in(rel, v, here)
    for rel in rels:
        if os.path.isfile(full(rel)) and not os.path.islink(full(rel)):
            try:
                walk_in(rel, parsed(rel), [])
            except RecursionError:
                pass
    return out


def keys():
    """Where lines shaped like keys are: the file and the line, never the key."""
    out = []
    for rel in walk():
        path = full(rel)
        try:
            if os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path) > 1000000:
                continue
        except OSError:
            continue
        for n, line in enumerate(lines_of(path), 1):
            kind = next((k for k, pattern in lib.SECRETS if re.search(pattern, line)), None)
            if kind:
                out.append("%s:%d: a line shaped like %s" % (rel, n, kind))
    return out


def dated(rel):
    try:
        return "%s: %d lines, changed %s" % (rel, count(full(rel)), time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(full(rel)))))
    except OSError:
        return "%s: cannot be read" % rel


QUESTIONS = ("Three questions first, before anything is written:",
             "  1. What is this, and who is it for?",
             "  2. What may never be done without asking you?",
             "  3. What may it cost?")


def empty():
    return not walk(1)


def look():
    found = kinds()
    sents = sentences(found)
    out = ["WHAT IS THERE"]
    for kind, items in found.items():
        if items:
            shown = ", ".join("%s (%d lines)" % (s, count(p)) for s, p in items[:8])
            out.append("  %s, %d: %s%s" % (kind, len(items), shown, ", and more" if len(items) > 8 else ""))
    h = hooks()
    out.append("  hooks: %s" % (", ".join(h) if h else "none"))
    problem = lib.config_problem() if lib.is_set_up() else ""
    if problem:
        out.append("BROKEN SETTINGS: " + problem)
    every = walk()
    out.append("FILES: %d" % len(every))
    out += few([dated(rel) for rel in every], 40)
    for title, items in (("WHAT EACH HOOK RUNS", followed()), ("SWITCHED OFF", switches()), ("SHAPED LIKE A KEY", keys())):
        out.append("%s: %d" % (title, len(items)))
        out += few(items, 30)
    twice, clash, long = said_twice(sents), [clash_line(a, b) for a, b in clash_pairs(sents)], too_long(found)
    out.append("SAID TWICE: %d" % len(twice))
    out += few([lib.mask('"%s" at %s' % (lib.shown(g["t"])[:90], ", ".join(g["at"][:4]))) for g in twice])
    nevers = ["%s:%d \"%s\"" % (r, n, lib.shown(t)[:90]) for r, n, t in never_lines()]
    out.append("SAY NEVER: %d (candidates only: read each and judge whether it is a rule)" % len(nevers))
    out += few([lib.mask(x) for x in nevers], 30)
    out.append("MAY CLASH: %d (found by matching words, so it can miss some; read the files)" % len(clash))
    out += few([lib.mask(c) for c in clash])
    out.append("TOO LONG TO BE FOLLOWED: %d" % len(long))
    out += few(long)
    if not own_folder_fault() and foreign():
        out.append("A .organize FOLDER IS HERE: " + NOT_OURS)
    if not every:
        out += QUESTIONS
    print("\n".join(out))
    return 0


# ---------- the plan ----------
def claude_file():
    for rel in ("CLAUDE.md", ".claude/CLAUDE.md"):
        if os.path.lexists(full(rel)):
            return rel
    return "CLAUDE.md"


def present(rel):
    """True when the project already has this file, in any letter case."""
    folder, name = os.path.split(full(rel))
    try:
        return name.lower() in (n.lower() for n in os.listdir(folder))
    except OSError:
        return False


def template(name):
    return lib.read(os.path.join(lib.PLUGIN, "templates", "organize", name))


def small():
    """A small project: its decisions and done lines are headings in its instruction file, not files of their own."""
    return len(walk(SMALL_FILES + 1)) <= SMALL_FILES and count(full(claude_file())) <= LONG_CLAUDE


def home():
    """The instruction file that takes the headings of a small project."""
    rel = claude_file()
    return rel if present(rel) else "AGENTS.md" if present("AGENTS.md") else rel


def pointers(rel, files, rules_import, done_here=False, seen=""):
    up = "../" if rel.startswith(".claude/") else ""
    out = [MARK, ""]
    for name in ORDER[1:]:
        if name in files and not names_it(seen, name):
            out.append("- `%s%s`: %s." % (up, name, ABOUT[name]))
    if done_here:
        out.append("- When work is done, add a line under `## Done` in this file.")
    out.append("- To undo this tidy-up, use the organize skill (`/rulestop:organize`, undo). Do not undo it by hand.")
    if rules_import:
        out += ["", "@%sRULES.md" % up]
    return out


def build_drafts():
    """{path: new text} for what would be written, and a note on what stays and why."""
    drafts, notes = {}, []
    rel = claude_file()
    old = data(full(rel))
    text, newline = None, "\n"
    if old is not None:
        try:
            text = old.decode("utf-8")
        except UnicodeDecodeError:
            notes.append("%s is not UTF-8 text, so it is left as it is." % rel)
        if os.path.islink(full(rel)):
            notes.append("%s is a link to another file, so it is left as it is." % rel)
            text = None
        if text and "\r\n" in text:
            newline, text = "\r\n", text.replace("\r\n", "\n")
    lines = (text or "").rstrip("\n").split("\n") if text else []
    done = MARK in lines
    tiny, extra = small(), {"read": [rel]}
    pairs = clash_pairs(sentences(kinds()))              # no line is moved here: only lines the agent names are
    wanted = (["QUESTIONS.md"] if pairs else []) if tiny else list(ORDER[1:])   # no empty file in a small project
    if tiny:
        notes.append("This is a small project (%d files or fewer, assumed), so it gets no %s." % (
            SMALL_FILES, ", ".join(n for n in ORDER[1:] if n not in wanted and not present(n)) or "more files"))
    for name in wanted:
        if present(name):
            notes.append("%s is yours already and stays as it is." % name)
        else:
            drafts[name] = template(name)
    if pairs:
        if "QUESTIONS.md" in drafts:
            drafts["QUESTIONS.md"] += "\n" + "".join("- %s\n" % which(a, b, filed=True) for a, b in pairs)
        notes.append("%d possible clashes, %s; neither line is moved. Found by matching words, so some can be missed."
                     % (len(pairs), "asked in QUESTIONS.md" if "QUESTIONS.md" in drafts
                        else 'listed by "look" (your own QUESTIONS.md is not changed)'))
    files = [n for n in ORDER if n in drafts or present(n)]
    done_here = tiny and not present("HANDOFF.md") and not present("PROGRESS.md")
    seen = text or ""
    block = pointers(rel, files, "RULES.md" in drafts, done_here, seen)
    if len([x for x in block if x.startswith("- ")]) == 1 and "RULES.md" not in drafts:     # only the undo line
        block = None
    elif done_here and "## Done" not in lines:
        block += ["", "## Done"]
    if done_here:
        extra["names"] = {"record": rel, "heading": "## Done"}
    if block is None:
        pass
    elif old is None:
        agents = ["", "@AGENTS.md"] if present("AGENTS.md") else []
        drafts[rel] = template("CLAUDE.md") + "\n".join(block + agents) + "\n"
    elif text is not None and not done:
        new = "\n".join(lines).rstrip("\n") + "\n\n" + "\n".join(block) + "\n"
        drafts[rel] = new.replace("\n", newline)
    elif done:
        notes.append("%s was organized before and stays as it is." % rel)
    number_after(drafts)
    return drafts, notes, extra


# ---------- compare by job ----------
# The agent reads and judges which of their files does each job. This only checks that the lines it names are there,
# and drafts what is missing. It never guesses a job from words.
JOBS = ("The agent knows what the project is and for whom", "A new session knows the next step",
        "What was done is written down", "Decisions are kept, with the reason",
        "Rules are in one place and do not contradict each other", "Questions for you are in one place",
        "Actions that cannot be undone are stopped", '"Done" needs proof', "Spending has a limit",
        "A log stays short, with no key and no customer data")
ANSWERS = {"yours": "yours does this: kept", "better": "yours does this better than ours: kept, ours stays off",
           "part": "yours does part of it: one thing is added", "nothing": "nothing does this: we suggest one",
           "clash": "yours does this in several places that disagree: which one holds?"}
NEW_FILE = {2: "NEXT.md", 3: "PROGRESS.md", 4: "DECISIONS.md", 5: "RULES.md", 6: "QUESTIONS.md"}
PACKS = {7: "safety", 8: "honest-reports", 9: "money"}
ABOUT_KEYS = ("what", "never", "cost")


class Wrong(Exception):
    pass


class Gone(Wrong):
    """An added line names what is neither in the project nor made by this plan."""
    def __init__(self, job, line, missing):
        super().__init__('the line to add for job %d names %s, which is not in the project and is not made by this '
                         'plan; name what is there, or leave the line out' % (job, missing))
        self.job, self.line, self.missing = job, line, missing


def one_line(text):
    """A line the agent or the person gave, fit to be written into their instructions."""
    if not isinstance(text, str) or not text.strip() or "\n" in text or "\r" in text or len(text) > 300 \
            or text.lstrip().startswith(("@", "<!--", "```", "~~~")) or lib.shown(text) != text:
        raise Wrong("a line to add has to be one plain line of at most 300 characters, with no key, import or comment")
    return text.strip()


def evidence(ref, span=False):
    """(file, line, its words) for "docs/plan.md:4"; with span also "docs/plan.md:4-6", given as its first words."""
    m = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", ref) if isinstance(ref, str) else None
    if m and m.group(3) and not span:
        raise Wrong("name one line here, as %s:%s" % (m.group(1), m.group(2)))
    if not m:
        raise Wrong("%r is not a file and line, as in docs/plan.md:4" % ref)
    rel, n = m.group(1), int(m.group(2))
    if linked(rel) or rel.startswith(".organize/") or not os.path.isfile(full(rel)):
        raise Wrong("there is no file %s in this project" % rel)
    lines = lines_of(full(rel))
    if len(lines) < n and any("\r" in x for x in lines):
        raise Wrong("%s ends its lines with a bare CR, so no line number can be read; save it with ordinary line "
                    "ends" % rel)
    if m.group(3):
        total, last = count(full(rel)), int(m.group(3))
        said = [k for k in range(n, min(last, total) + 1) if lines[k - 1].strip()] if n >= 1 else []
        if 1 <= n <= last <= total and not said:
            raise Wrong("%s has nothing: those lines are blank; name lines with words on them, as %s:%d" % (ref, rel, next(
                (k for k, x in enumerate(lines, 1) if x.strip()), 1)))
        if last < n or last > total or not said:
            raise Wrong("%s is not lines of that file, which has lines 1 to %d; name lines among those, as %s:1-%d"
                        % (ref, total, rel, total))
        n = said[0]
    if not 1 <= n <= len(lines) or not lines[n - 1].strip():
        raise Wrong("%s has nothing at line %d; name a line with words on it, as %s:%d" % (rel, n, rel, next(
            (k for k, x in enumerate(lines, 1) if x.strip()), 1)))
    return rel, n, lines[n - 1].strip()


class Answered(dict):
    """The ten answers, and the jobs whose "part" answer names a file they keep for that job ("kept": true)."""
    kept = frozenset()


PLACED = (2, 4, 6, 9)     # next step, decisions, questions, spending: one line found does not make its file the place


def found_only(number, jobs):
    """True when the answer only found a line about this job, in a file not judged to be kept for it."""
    return jobs[number][0] == "part" and number not in getattr(jobs, "kept", ())


def judged(given):
    """{job number: (answer, [(file, line, text)], [lines to add])}, or Wrong."""
    if not isinstance(given, dict) or sorted(given, key=str) != sorted(map(str, range(1, 11))):
        raise Wrong('the answers need "jobs" with each of "1" to "10" once')
    out = Answered()
    out.kept = frozenset(k for k in range(1, 11)
                         if isinstance(given[str(k)], dict) and given[str(k)].get("kept") is True)
    for k in range(1, 11):
        a = given[str(k)]
        if not isinstance(a, dict) or a.get("answer") not in ANSWERS:
            raise Wrong("job %d needs an answer: %s" % (k, ", ".join(ANSWERS)))
        answer, at, add = a["answer"], a.get("at") or [], a.get("add") or []
        if not isinstance(at, list) or not isinstance(add, list) or len(add) > 3:
            raise Wrong('job %d: "at" and "add" are lists, "add" of at most 3 lines' % k)
        if answer == "nothing" and at:
            raise Wrong("job %d: nothing does it, so no file and line can show it" % k)
        if answer != "nothing" and len(set(map(str, at))) < (2 if answer == "clash" else 1):
            raise Wrong("job %d: %s" % (k, "name both places that disagree" if answer == "clash" else "name the file and line that shows it"))
        if add and answer not in ("part", "nothing"):
            raise Wrong("job %d: lines are added only for part or nothing" % k)
        out[k] = (answer, [evidence(r, span=True) for r in at], [one_line(line) for line in add])
    return out


# ---------- say nothing twice, name nothing that is not there ----------
def names_it(text, rel):
    """True when text names this file for a reader: a comment is not read."""
    lines = text.replace("\r\n", "\n").split("\n")
    seen = "\n".join(x for x, why in zip(lines, frozen_lines(lines)) if why != "comment")
    seen = re.sub(r"(?<![\w.])(?:\.\./|\./)+", "", seen)
    return bool(re.search(r"(?<![\w./-])%s(?![\w-]|\.\w)" % re.escape(rel), seen, re.I))


def theirs_say(rule_files):
    """[(file, line, words)] of their instruction and rule files, and of the files they keep rules in."""
    found = kinds()
    found = {k: [(s, p) for s, p in found[k] if not s.startswith("your own")] if k in ("instructions", "rules files")
             else [] for k in found}
    have = {s for items in found.values() for s, _ in items}
    found["rules files"] += [(r, full(r)) for r in sorted(set(rule_files)) if r not in have]
    out = sentences(found)
    for rel in [s for s, _ in found["rules files"] + found["instructions"]] + (["RULES.md"] if present("RULES.md") else []):
        for n, line in enumerate(lines_of(full(rel)), 1):
            if lib.ROW.match(line):
                out.append((rel, n, line.split("|")[2].strip()))
    return out


FILE_NAME = re.compile(r"(?<![\w@.*/~-])((?:~/|/|\.{1,2}/)?[\w.*-]+(?:/[\w.*-]+)*\."
                       r"(?:md|mdc|txt|py|sh|js|mjs|ts|json|yaml|yml|toml|csv|tsv|html|css|ini|cfg|xlsx|docx|pdf|log|sql|rb|go|rs))"
                       r"(?![\w/-])")


def headings(drafts):
    texts = [drafts[r] for r in drafts]
    texts += [(data(full(r)) or b"").decode("utf-8", "replace") for r in walk() if r.lower().endswith((".md", ".mdc", ".txt"))]
    return {m.group(1).strip().lower() for t in texts for m in re.finditer(r"(?m)^#{1,6} +(.+?)\r?$", t)}


PATH_NAME = re.compile(r"(?<![\w.@:~/-])((?:[\w.-]+/)+[\w.-]*)")
FOLDER = re.compile(r"(?i)\b(?:the|a|an|your|our|my|their)\s+[`\"']?([\w./-]+?)[`\"']?\s+(?:folder|directory)\b")
BARE_FILE = re.compile(r"\b(?:Makefile|Dockerfile|Procfile|Rakefile|Gemfile)\b")
EITHER = set("and/or yes/no either/or he/she she/he his/her him/her input/output read/write true/false pass/fail on/off "
             "in/out before/after day/night km/h".split())
ANY_FOLDER = set("same whole home root project temporary temp new other current right main parent config settings "
                 "plugin data backup shared own this that".split())


def missing_place(line, drafts):
    """The first folder, or file with no ending, that the line names and that is not there, or None."""
    every = walk() + list(drafts)
    folders = {"/".join(r.split("/")[:k]) for r in every for k in range(1, len(r.split("/")))}
    bases = {r.split("/")[-1] for r in every}
    for m in PATH_NAME.finditer(line):
        token = m.group(1).rstrip("./")
        parts = token.split("/")
        if token.lower() in EITHER or all(len(p) <= 2 or p.isdigit() for p in parts):
            continue
        bare = re.sub(r"^(?:\./|\.\./)+", "", token)
        if bare in drafts or bare in folders or os.path.exists(os.path.join(root(), bare)) \
                or "." in parts[-1]:          # a name with an ending is looked for as a file
            continue
        return m.group(1).rstrip(".")
    for name in FOLDER.findall(line):
        bare = name.strip("./")
        if bare.lower() not in ANY_FOLDER and bare and not os.path.isdir(os.path.join(root(), bare)) \
                and not any(f == bare or f.endswith("/" + bare) for f in folders):
            return "the %s folder" % bare
    for name in BARE_FILE.findall(line):
        if name not in bases:
            return name
    return None


def not_there(line, drafts):
    """The first file or heading the line names that neither exists nor is made by this plan, or None."""
    line = re.sub(r"\w+://\S+", "", line)
    for rel in sorted((r for r in walk() + list(drafts) if " " in r), key=len, reverse=True):
        line = line.replace(rel, "").replace(rel.rsplit(".", 1)[0], "")      # a name with spaces is one name
    gone = missing_place(line, drafts)
    if gone:
        return gone
    names = None
    for name in FILE_NAME.findall(line):
        if "*" in name or re.fullmatch(r"[A-Z][a-z]+\.js", name):        # a pattern, or a name such as Node.js
            continue
        bare = re.sub(r"^(?:\./|\.\./)+", "", name)
        if bare in drafts or os.path.exists(os.path.join(root(), os.path.expanduser(bare))):
            continue
        if "/" not in bare:
            names = names or {r.split("/")[-1] for r in walk() + list(drafts)}
            if bare in names:
                continue
        return name
    have = None
    for m in re.finditer(r"(?<!#)##+ +", line):
        have = headings(drafts) if have is None else have
        rest = line[m.end():].lower()
        if not any(rest.startswith(h) and not rest[len(h):len(h) + 1].isalnum() for h in have):
            return "## " + re.match(r"[^`\"'.,;:)]*", line[m.end():]).group().strip()
    for name in re.findall(r'["“]([^"”]+)["”] (?:heading|section)', line):
        have = headings(drafts) if have is None else have
        if name.lower() not in have:
            return 'the heading "%s"' % name
    return None


# ---------- sorting, word for word ----------
# The agent says where each line belongs. The program checks that the line can be moved and moves that very line.
PLACES = {"rules": 5, "decisions": 4, "done": 3, "next": 2, "questions": 6, "stay": None, "unsure": None,
          "dated": None}                      # "dated" is the program's own: a day's line that is asked about first
HEADING = {"NEXT.md": "## The next step", "QUESTIONS.md": "## Open"}


def doc(rel):
    """A plain document of this project: the only kind of file a line is taken from or added to."""
    parts = rel.split("/")
    return (rel == os.path.normpath(rel).replace(os.sep, "/") and not os.path.isabs(rel) and parts[0] != ".."
            and rel.lower().endswith((".md", ".txt")) and not any(p.startswith(".") or p in SKIP for p in parts[:-1])
            and not parts[-1].startswith("."))


def text_of(rel):
    """The file as it is, line endings and all, or Wrong."""
    try:
        return data(full(rel)).decode("utf-8")
    except (AttributeError, UnicodeDecodeError):
        raise Wrong("%s is not UTF-8 text" % rel)


def named(ref):
    """(file, first line, last line, their text) for the lines named, as "docs/plan.md:4" or "docs/plan.md:4-6".
    Exactly these lines are moved."""
    m = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", ref) if isinstance(ref, str) else None
    if not m:
        raise Wrong("%r is not a file and line or lines, as in docs/plan.md:4 or docs/plan.md:4-6" % ref)
    rel, a, b = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
    if linked(rel) or rel.startswith(".organize/") or not os.path.isfile(full(rel)):
        raise Wrong("there is no file %s in this project" % rel)
    if not (doc(rel) or rel == ".claude/CLAUDE.md"):
        raise Wrong("%s is not a document of this project, so no line is moved out of it" % rel)
    lines = [x.rstrip("\r") for x in text_of(rel).split("\n")]
    lines[0] = lines[0].lstrip("\ufeff")
    total = count(full(rel))
    if b < a:
        raise Wrong("%s is the wrong way round; name the first line first, as %s:%d-%d" % (ref, rel, b, a))
    if a < 1 or b > total:
        raise Wrong("%s is outside the file; %s has lines 1 to %d, so name lines among those" % (ref, rel, total))
    if not any(x.strip() for x in lines[a - 1:b]):
        raise Wrong("%s has nothing at %s; name a line with words on it" % (rel, ref))
    part = [(first, last) for first, last in blocks(lines[:total]) if first <= b and last >= a
            and not (a <= first and last <= b)]
    if part:
        first, last = part[0]
        raise Wrong("%s is only part of the code block or comment on lines %d-%d; to move it whole, name %s:%d-%d"
                    % (ref, first, last, rel, min([a] + [f for f, _ in part]), max([b] + [e for _, e in part])))
    for k in range(a, b + 1):
        key = any(re.search(p, lines[k - 1]) for _, p in lib.SECRETS)
        if key or lib.shown(lines[k - 1]) != lines[k - 1]:
            raise Wrong("%s: line %d %s, so it is not copied anywhere; name lines that leave line %d out"
                        % (ref, k, "is shaped like a key" if key else "holds what looks like a password or token", k))
    return rel, a, b, "\n".join(lines[a - 1:b])


def halves(line, parts):
    """The two halves of a line, each with its place. Both together are the whole line."""
    mark = line[:len(line) - len(line.lstrip())]
    item = ITEM.match(line.strip())
    mark += item.group() if item else ""
    body = line[len(mark):].strip()
    if not (isinstance(parts, list) and len(parts) == 2 and all(
            isinstance(p, list) and len(p) == 2 and isinstance(p[0], str) and p[0].strip() and p[1] in PLACES
            for p in parts)):
        raise Wrong('"parts" is two pairs of words and a place')
    a, b = parts[0][0].strip(), parts[1][0].strip()
    if not (body.startswith(a) and body.endswith(b) and len(a) + len(b) <= len(body)
            and not body[len(a):len(body) - len(b)].strip()):
        raise Wrong("the two halves are not the whole line: %s" % lib.shown(body)[:80])
    return mark, body, [(a, parts[0][1]), (b, parts[1][1])]


def sorting(given):
    """[(file, first line, the lines named, mark, whole words, [(words, place)])] in the order of the files, or
    Wrong."""
    if not isinstance(given, list):
        raise Wrong('"move" is a list')
    out, seen = [], []
    for m in given:
        if not isinstance(m, dict):
            raise Wrong("each move names its lines and a place")
        rel, a, b, text = named(m.get("at"))
        for other, first, last, ref in seen:
            if other == rel and first <= b and a <= last:
                raise Wrong("%s and %s overlap; name each line once: one move for %s:%d-%d, or two that share no line"
                            % (ref, m["at"], rel, min(a, first), max(b, last)))
        seen.append((rel, a, b, m["at"]))
        if "parts" in m:
            mark, body, parts = halves(text, m["parts"])
        elif m.get("to") in PLACES:
            mark, body, parts = "", text, [(text, m["to"])]
        else:
            raise Wrong("%s needs a place: %s" % (m["at"], ", ".join(p for p in PLACES if p != "dated")))
        if m.get("yes") is not True and DATE_START.match(text):      # a day's decision is no rule until they say so
            parts = [(words_, "dated" if place == "rules" else place) for words_, place in parts]
        out.append((rel, a, text, mark, body, parts))
    return sorted(out, key=lambda x: (x[0], x[1]))


NEXTISH = re.compile(r"(?i)\b(?:next|to ?do|doing now|wants doing)\b")


def newer(a, b):
    """(file, line, words) of the newest dated line on the same thing as these two and later than both, or None.
    It goes by words and dates, so it can miss one."""
    def day(rel, n, lines):
        m = DATE_START.match(lines[n - 1])
        return a_day(DAY.search(lines[n - 1])) if m else file_day(rel, lines)
    step = NEXTISH.search(a[2]) or NEXTISH.search(b[2])
    both = subject(a[2]) | subject(b[2])
    found, mine = [], []
    for rel in walk():
        if not doc(rel) or read_anyway(rel) or linked(rel) or os.path.getsize(full(rel)) > 1000000:
            continue
        lines = lines_of(full(rel))
        for n, line in enumerate(lines, 1):
            text = BULLET.sub("", line.strip())
            when = day(rel, n, lines) if text and not text.startswith("#") and "(replaced by:" not in text else None
            if (rel, n) in (a[:2], b[:2]):
                mine += [when] if when else []
            elif when and (NEXTISH.search(text) if step else len(subject(text) & both) >= 2):
                found.append((when, rel, n, text))
    year = max([w[0] for w in mine + [f[0] for f in found]] or [0])
    full_day = lambda w: (w[0] or year,) + w[1:]
    last = max([full_day(w) for w in mine] or [(0, 0, 0)])
    later = [f for f in found if full_day(f[0]) > last]
    if not later:
        return None
    _, rel, n, text = max(later, key=lambda f: (full_day(f[0]), f[1], f[2]))
    return rel, n, text


def dated_line(rel, n):
    """True for a line that starts with its day, or stands in a note of one day. Such a line is pointed to and
    never written out a second time."""
    lines = lines_of(full(rel))
    return bool(n <= len(lines) and DATE_START.match(lines[n - 1]) or doc(rel) and file_day(rel, lines))


def stamp(text):
    """A short mark of a line's words, so an answer is known again without the words."""
    return hashlib.sha256(BULLET.sub("", text.split("\n")[0].strip()).encode("utf-8")).hexdigest()[:8]


def settled(line):
    """True when this line was already answered: it is kept marked replaced, or recorded as no longer holding."""
    bare = BULLET.sub("", line[2].strip())
    if "(replaced by:" in bare:
        return True
    record, marks = 'No longer holds, from ', ('"%s"' % bare, "entry %s" % stamp(bare))
    return any(record in x and any(m in x for m in marks)
               for rel in walk() if doc(rel) for x in lines_of(full(rel)))


def clashing(given, moves):
    """[((file, line, text), (file, line, text), winner)] the agent says disagree. winner is 0 or 1 once the person has
    said which holds, else None and both lines stay."""
    moved = {(m[0], k) for m in moves for k in range(m[1], m[1] + m[2].count("\n") + 1)}
    if not isinstance(given, list):
        raise Wrong('"clashes" is a list of pairs of lines')
    out, won, lost_ = [], set(), set()
    for pair in given:
        if not (isinstance(pair, list) and len(pair) in (2, 3) and pair[0] != pair[1]):
            raise Wrong("a clash names two different lines, and a third time the one that holds once they have said it")
        holds = None
        if len(pair) == 3:
            if pair[2] not in pair[:2]:
                a, b = evidence(pair[0]), evidence(pair[1])
                third = newer(a, b)
                if third is None or evidence(pair[2])[:2] != third[:2]:
                    raise Wrong("the line that holds is one of the two%s: write %s or %s" % (
                        "" if third is None else " or the newer %s:%d" % third[:2], pair[0], pair[1]))
                for line, ref in ((a, pair[0]), (b, pair[1])):
                    if (line[0], line[1]) in moved or ref in won:
                        raise Wrong("%s is moved or holds elsewhere, so it cannot also be replaced" % ref)
                    lost_.add(ref)
                    out.append((line, evidence(pair[2]), 1))
                won.add(pair[2])
                continue
            holds = pair.index(pair[2])
            if pair[1 - holds] in lost_ or pair[1 - holds] in won or pair[holds] in lost_:
                raise Wrong("%s is replaced once and does not also hold; leave the third name off that pair and ask "
                            "them" % pair[1 - holds])
            won.add(pair[holds])
            lost_.add(pair[1 - holds])
        a, b = evidence(pair[0]), evidence(pair[1])
        for rel, n, _ in (a, b):
            if (rel, n) in moved:
                raise Wrong("%s:%d is in a clash, so it is not moved until they say which holds" % (rel, n))
        out.append((a, b, holds))
    return out


def replacements(clashes):
    """For each answered clash: a move of the line that no longer holds to the decisions place, and what is written
    after it, by (file, line)."""
    moves, after = [], {}
    for a, b, holds in clashes:
        if holds is None:
            continue
        keeps, goes = (a, b) if holds == 0 else (b, a)
        try:
            text = named("%s:%d" % goes[:2])[3]
            said = named("%s:%d" % keeps[:2])[3]
        except Wrong as e:
            raise Wrong("%s; or leave out which one holds, so it is asked" % e)
        moves.append((goes[0], goes[1], text, "", text.strip(), [(text, "decisions")]))
        after[goes[:2]] = ' (replaced by: the line at %s)' % mark_line(*keeps[:2]) if dated_line(*keeps[:2]) \
            else ' (replaced by: "%s")' % BULLET.sub("", said.strip())
    return moves, after


def spoken(text):
    """Several lines on one line, to be quoted or made a row."""
    return " ".join(x.strip() for x in text.split("\n") if x.strip())


def which(a, b, third=None, filed=False):
    """The question about two lines. filed: it is written into a file, so a dated line is only pointed to."""
    def one(line):
        at = mark_line(line[0], line[1])
        if filed and dated_line(line[0], line[1]):
            return "%s (the dated line there)" % at
        return '%s "%s"' % (at, lib.shown(line[2])[:120])
    out = 'Which holds? %s or %s' % (one(a), one(b))
    if third:
        out += ' Newer than both: %s' % one(third)
    return out


def kept_at(number, jobs):
    """The file the answer says does this job, or None. A line that only partly does it from inside an
    instruction file is buried there, so it is not the place lines are sorted to."""
    answer, at, _ = jobs[number]
    if not at or answer == "part" and at[0][0] in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
        return None
    return at[0][0]


HEADS = {3: "## Done", 4: "## Decisions"}     # in a small project these are headings, not files
SMALL_HEADS = {2: "## The next step", 6: "## Open", 3: "## Done", 4: "## Decisions"}   # as the reminders read them


def target(place, jobs, notes, tiny=False):
    """(file, heading or None): the project's own file for this job when the answers name one, else ours, or a
    heading of the instruction file in a small project. None: the line stays."""
    number = PLACES[place]
    answer, at, _ = jobs[number]
    if answer == "clash":
        note = "Lines for %s stay: your files disagree about where those are kept." % place
    else:
        theirs = None if number in PLACED and found_only(number, jobs) else kept_at(number, jobs)   # a note gets no new line
        rel, head = theirs or NEW_FILE[number], None
        if tiny and not theirs and number in HEADS and not present(rel):
            rel, head = home(), HEADS[number]
        if (doc(rel) or head) and not linked(rel):
            return rel, head
        note = "Lines for %s stay: %s is not a document a line can be added to." % (place, rel)
    if note not in notes:
        notes.append(note)
    return None


def added(rel, text, new, source, under_=None, written=None):
    """text with the lines added, under the heading ours has for them when it is there, else at the end. "written"
    gets each entry as it is written."""
    newline = "\r\n" if "\r\n" in text else "\n"
    if rel == "RULES.md" and text.rstrip().endswith("|"):
        last = max([int(n) for n in re.findall(r"^\|\s*D-(\d+)", text, re.M)] or [0])
        new = ["| D-%03d | %s | all | yours | %s line %d | not recorded | none yet |" % (
            last + k, BULLET.sub("", spoken(t)).replace("|", "\\|"), r, n) for k, (t, (r, n)) in enumerate(zip(new, source), 1)]
    if written is not None:
        written += new
    new = [x for t in new for x in t.split("\n")]
    lines = text.split("\n")
    bare = [x.rstrip("\r") for x in lines]
    head = under_ or HEADING.get(rel.split("/")[-1])
    if under_ and head not in bare:
        new = ([""] if text.strip() else []) + [head, ""] + new
    if head in bare:
        at = next((i for i in range(bare.index(head) + 1, len(bare)) if bare[i].startswith("## ")), None)
        if at is not None:
            while at and not bare[at - 1].strip():
                at -= 1
            tail = "\r" if newline == "\r\n" else ""
            return "\n".join(lines[:at] + [t + tail for t in new] + lines[at:])
        if under_:
            while lines and not lines[-1].strip():
                lines.pop()
            text = "\n".join(lines) + "\n"
    if frozen_lines(text.replace("\r\n", "\n").rstrip("\n").split("\n") + ["x"])[-1]:
        raise Wrong("%s ends inside a code block or comment, so nothing can be added to it" % rel)
    if text and not text.endswith("\n"):
        text += newline
    return text + newline.join(new) + newline


DATED = re.compile(r"(?i)\b\d{4}-\d\d-\d\d\b|\b(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\.? \d{1,2}\b"
                   r"|\b\d{1,2} (?:january|february|march|april|may|june|july|august|september|october|november|december)\b")


MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?"
         r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?")
DAY = re.compile(r"(?i)\b(?:(\d{4})-(\d\d)-(\d\d)|(\d{1,2}) (%s)(?: (\d{4}))?|(%s) (\d{1,2})(?:,? (\d{4}))?)\b" % (MONTH, MONTH))
DATE_START = re.compile(r"(?i)^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:%s)" % DAY.pattern[4:])


def a_day(m):
    """(year, month, day) of a DAY match; year 0 when it names none."""
    y1, mo1, d1, d2, mo2, y2, mo3, d3, y3 = m.groups()
    name = (mo2 or mo3 or "")[:3].lower()
    month = int(mo1) if mo1 else "jan feb mar apr may jun jul aug sep oct nov dec".split().index(name) + 1
    return int(y1 or y2 or y3 or 0), month, int(d1 or d2 or d3)


def file_day(rel, lines=None):
    """The day the whole file is about: its first line is only a date, or its name is one. Else None."""
    lines = lines_of(full(rel)) if lines is None else lines
    first = next((x.strip().lstrip("# ") for x in lines if x.strip()), "")
    for text in (first, rel.split("/")[-1].rsplit(".", 1)[0]):
        m = DAY.fullmatch(text)
        if m:
            return a_day(m)
    return None


DIARY = re.compile(r"(?i)journal|diary|daily|\blog\b")


def journal(rel):
    """A file that records days: one day's note, named a journal, diary or log with a dated line, or mostly lines
    that start with one."""
    if read_anyway(rel) or rel == ".claude/CLAUDE.md" or not os.path.isfile(full(rel)):
        return False
    every = lines_of(full(rel))
    if file_day(rel, every):
        return True
    lines = [x for x in every if x.strip() and not x.startswith("#")]
    dated_ = sum(1 for x in lines if DATE_START.match(x))
    return bool(dated_ and re.search(r"(?i)journal|diary|\blog\b", rel.split("/")[-1] + " " + "/".join(rel.split("/")[:-1]))
                or dated_ >= 2 and dated_ * 2 >= len(lines))


def journals():
    """Their journals, the one with the newest day first: at most three."""
    found = []
    for rel in walk():
        if doc(rel) and not linked(rel) and os.path.getsize(full(rel)) <= 1000000 and journal(rel):
            lines = lines_of(full(rel))
            days = [a_day(DAY.search(x)) for x in lines if DATE_START.match(x)]
            if len(days) >= 2:
                found.append((max(days), rel))
    return [rel for _, rel in sorted(found, reverse=True)][:3]


def note_places():
    """Where their notes are: the top folders that hold documents, and documents beside the instructions."""
    out = []
    for rel in walk():
        if doc(rel) and not read_anyway(rel) and rel.split("/")[-1].lower() not in ("readme.md", "license.md",
                                                                                   "license.txt", "requirements.txt"):
            top = rel.split("/")[0] + "/" if "/" in rel else rel
            if top not in out:
                out.append(top)
    return out


def statements(text):
    """The lines of one move, a line that goes on from the one before joined to it."""
    out = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        goes_on = out and (line[:1] in " \t" or line[:1].islower() and not out[-1].rstrip().endswith((".", "!", "?")))
        if goes_on and not ITEM.match(line.strip()):
            out[-1] += "\n" + line
        else:
            out.append(line)
    return out


def step_words(text):
    """True when the next file already has a step under its heading."""
    lines = [x.strip() for x in text.split("\n")]
    head = HEADING["NEXT.md"]
    if head not in lines:
        return False
    for line in lines[lines.index(head) + 1:]:
        if line.startswith("## "):
            return False
        if line and not line.startswith("<!--"):
            return True
    return False


def one_step(text, new):
    """NEXT.md holds one next step. new: [(words, source)]. Returns [(heading, [(words, source)])]: the step, then
    open work, and what names a day under its own heading. Every word is written; nothing is reworded."""
    items = [(line, source) for words_, source in new for line in statements(words_)]
    step = []
    if not step_words(text):
        first = next((i for i, (w, _) in enumerate(items) if re.match(r"(?i)\W*next\b", w)), 0)
        step = [items.pop(first)]
    dated = [x for x in items if DATED.search(x[0])]
    return [(None, step), ("## Open work", [x for x in items if x not in dated]), ("## Dates", dated)]


def is_under(rel, n, head):
    above = [x.rstrip() for x in text_of(rel).split("\n")[:n - 1] if x.startswith("## ")]
    return above[-1:] == [head]


def checked(text):
    """What a move writes. Every line in it passed evidence(), and several joined into one row must not be read
    as one line, or a rule that ends "Passwords:" would hide all that follows it."""
    for _, pattern in lib.SECRETS:
        text = re.sub(pattern, "[hidden]", text)
    return text


def preview(takes, rel, first, last, goes, left):
    """One move as the person is shown it: the lines named, the nearest words before and after with any blank lines
    between, and what gets written."""
    lines = [x.rstrip("\r") for x in text_of(rel).split("\n")][:count(full(rel))]
    lines[0] = lines[0].lstrip("\ufeff")
    see = lambda k: lib.shown(lines[k - 1]) if lines[k - 1].strip() else "(blank)"

    def beside(k):
        if not 1 <= k <= len(lines):
            return "    (the file %s here)" % ("starts" if k < 1 else "ends")
        gone = k in takes[rel] and takes[rel][k] is None
        return "    %s  %d: %s" % ("moves too" if gone else "stays", k, see(k))

    def side(k, step):
        out = [beside(k)]
        while 1 <= k <= len(lines) and not lines[k - 1].strip():
            k += step
            out.append(beside(k))
        return out[::step]
    span = "%d" % first if first == last else "%d-%d" % (first, last)
    out = ["  %s:%s -> %s" % (rel, span, ", ".join(to for to, _ in goes) or "it is already where decisions are kept")] + side(first - 1, -1)
    out += ["    moves  %d: %s" % (k, see(k)) for k in range(first, last + 1)]
    out += side(last + 1, 1)
    for to, what in goes:
        out += ["    written to %s as: %s" % (to, checked(x)) for x in what.split("\n")]
    if left is not None:
        out += ["    stays in %s as: %s" % (rel, checked(x)) for x in left.split("\n")]
    return out


def one_step_file(rel, text, words_):
    """A next file that says itself it holds one step. A code block is moved whole, so never taken apart."""
    return rel.split("/")[-1] == "NEXT.md" and "One step only" in text and HEADING["NEXT.md"] in text \
        and not any("```" in w or "~~~" in w for w in words_)


# "don't" and "do not" too, but not what is said of oneself or in passing: "I don't know", "don't worry"
NEVER = re.compile(r"(?i)\bnever\b|(?<!\bi )(?<!\bif you )\b(don['’]?t|do not)\b(?! +(worry|know|mind|hesitate)\b)")


def never_lines():
    """[(file, line, words)] for every line of a document that says never, don't or do not. Our own routine is not their line."""
    out = []
    for rel in walk():
        if not (doc(rel) or rel == ".claude/CLAUDE.md") or linked(rel):
            continue
        try:
            if os.path.getsize(full(rel)) > 1000000:
                continue
        except OSError:
            continue
        lines, mine = lines_of(full(rel)), False
        for n, (line, why) in enumerate(zip(lines, frozen_lines(lines)), 1):
            mine = (mine or MARK in line) and not (line.startswith("## ") and MARK not in line)
            bare = BULLET.sub("", line.strip()).strip()
            if not why and not mine and NEVER.search(bare) and not bare.startswith(("#", "Example")):
                out.append((rel, n, bare))
    return out


def judged_rules(given):
    """[(file, line, words)] for the lines the agent read and judged to be rules of theirs, whatever their words."""
    if not isinstance(given, list):
        raise Wrong('"rules" is a list of files and lines, as in ["docs/plan.md:4"]')
    out = []
    for ref in given:
        rel, n, line = evidence(ref, span=True)
        out.append((rel, n, BULLET.sub("", line).strip()))
    return out


def never_places(moves, drafts, gone, lines=None):
    """[(file, line, words, where it is after this)] of these lines, else of those that say never. None for where:
    they said it no longer holds."""
    moved = {(m[0], k) for m in moves for k in range(m[1], m[1] + m[2].count("\n") + 1)}
    out = []
    for rel, n, bare in never_lines() if lines is None else lines:
        forms = (bare, bare.replace("|", "\\|"))
        to = rel
        if (rel, n) in moved and rel in drafts and not any(x in drafts[rel] for x in forms):
            to = next((r for r in drafts if any(x in drafts[r] for x in forms)), rel)
        out.append((rel, n, bare, None if (rel, n) in gone else to))
    return out


def read_anyway(rel):
    """True when a session reads this file without being told to."""
    return rel in (claude_file(), "AGENTS.md", "CLAUDE.local.md") or rel.startswith(".claude/rules/")


def sort_drafts(moves, jobs, drafts, notes, report, tiny=False, after=None):
    """Puts the files that change into drafts. Returns ([files that lose lines], [split lines], [questions])."""
    gains, takes, splits, asks, shown = {}, {}, [], [], []
    for rel, n, line, mark, body, parts in moves:
        if (DATE_START.match(line) or file_day(rel) if doc(rel) else False) \
                and any(PLACES[p] is not None for _, p in parts) and journal(rel):
            tail = (after or {}).get((rel, n), "")
            found = target("decisions", jobs, notes, tiny) if tail else None
            if tail and found:                               # their answer is kept; the day's line stays
                to, head = found if found[0] != rel else (home(), HEADS[4])
                entry = 'No longer holds, from %s, entry %s%s' % (mark_line(rel, n), stamp(line), tail)
                head = HEADS[4] if read_anyway(to) else head
                gains.setdefault((to, head), []).append(([to, entry], (rel, n)))
                report.append("  %s:%d stays in its journal; written to %s as: %s" % (rel, n, to, checked(as_now(entry))))
            else:
                if tail:
                    del after[(rel, n)]                      # no place to keep the answer: it is still asked
                notes.append("%s:%d stays: a dated line is not taken out of its journal." % (rel, n))
            continue
        stay, goes = [], []                                  # goes: [file, what is written there]
        for words_, place in parts:
            found = None if PLACES[place] is None else target(place, jobs, notes, tiny)
            to, head = found or (None, None)
            tail = (after or {}).get((rel, n), "")
            if tail and to in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
                head = HEADS[4]                      # in an instruction file it must leave the rules
            if place in ("unsure", "dated"):
                asks.append('- %s %s %s' % ("Where does this belong?" if place == "unsure" else
                            "Is this a rule from now on?", mark_line(rel, n), "(the dated line there)"
                            if dated_line(rel, n) else '"%s"' % lib.shown(spoken(words_).strip())))
            there = to == rel and (not head or is_under(rel, n, head))
            if to and place == "decisions" and doc(rel) and not read_anyway(rel) and journal(to) and not journal(rel):
                there = True                         # their file is not emptied into a diary: the line stays
                if not tail:
                    notes.append("%s:%d stays: your file is not emptied into a diary; new decisions go to %s."
                                 % (rel, n, to))
            if to is None:
                stay.append(words_)
                if tail:
                    del after[(rel, n)]              # no place to keep it: it stays and is still asked
                continue
            if there:
                stay.append(words_.rstrip() + tail)
                if not tail and to == rel:
                    notes.append("%s:%d stays: it is already in the file for %s." % (rel, n, place))
                continue
            moved = (mark + words_ if mark else words_).rstrip() + tail if tail else mark + words_ if mark else words_
            goes.append([to, moved])
            gains.setdefault((to, head), []).append((goes[-1], (rel, n)))
        if len(stay) < len(parts) or stay and stay[0] != parts[0][0] and (rel, n) in (after or {}):
            takes.setdefault(rel, {})[n] = mark + " ".join(stay) if stay else None
            takes[rel].update({k: None for k in range(n + 1, n + line.count("\n") + 1)})
            if len(parts) == 2:
                splits.append([body, parts[0][0], parts[1][0]])
            shown.append((rel, n, n + line.count("\n"), goes, takes[rel][n]))
    for rel, taken in takes.items():
        lines = text_of(rel).split("\n")
        out, bom = [], ""
        for n, line in enumerate(lines, 1):
            if n == 1 and line.startswith("\ufeff"):
                bom, line = "\ufeff", line[1:]
            end = "\r" if line.endswith("\r") else ""
            if n not in taken:
                out.append(line)
            elif taken[n] is not None:
                out.append(taken[n].replace("\n", end + "\n") + end)
        if out and out[-1].endswith("\r"):                 # the last line went: leave a whole line end behind
            out.append("")
        drafts[rel] = bom + "\n".join(out)
    for (rel, head), new in gains.items():
        if rel not in drafts:
            drafts[rel] = text_of(rel) if os.path.lexists(full(rel)) else template(rel) if rel in ORDER else ""
        if one_step_file(rel, drafts[rel], [g[1] for g, _ in new]):
            for under, items in one_step(drafts[rel], [(g[1], s) for g, s in new]):
                if items:
                    drafts[rel] = added(rel, drafts[rel], [w for w, _ in items], [s for _, s in items], under)
            continue
        written = []
        drafts[rel] = added(rel, drafts[rel], [g[1] for g, _ in new], [s for _, s in new], head, written)
        for (g, _), as_written in zip(new, written):
            g[1] = as_written
    if shown:
        report.append("  Passwords and tokens are hidden in the lines below. That works by patterns and misses some, so "
                      "look at them before you paste this anywhere.")
    for move in shown:
        report += preview(takes, *move)
    return sorted(takes), splits, asks


def job_file(number, jobs, drafts):
    """The file that does this job: theirs when the answer names one, else ours when it is or will be there."""
    if jobs[number][0] == "clash":
        return None
    theirs = kept_at(number, jobs)
    if theirs:
        return theirs if doc(theirs) else None
    name = NEW_FILE.get(number)
    return name if name and (name in drafts or present(name)) else None


def instruction_files():
    """Where the routine goes: CLAUDE.md, AGENTS.md when the project has that, both when neither reads the other."""
    rel = claude_file()
    body = data(full(rel))
    out = [rel] if body is not None else []
    if present("AGENTS.md"):
        out = ["AGENTS.md"] if not out or b"@AGENTS.md" in body else out + ["AGENTS.md"]
    return out or [rel]


def filled(text, head):
    """True when the text has this heading and words under it."""
    lines = [x.rstrip() for x in re.sub(r"<!--.*?-->", "", text, flags=re.S).split("\n")]
    if head not in lines:
        return False
    rest = lines[lines.index(head) + 1:]
    end = next((i for i, x in enumerate(rest) if x.startswith("## ")), len(rest))
    return any(x.strip() for x in rest[:end])


def routine(jobs, drafts, up, seen="", held=None, never=(), days=(), notes_at=()):
    """What to read first, what to write down and where, and what to do before stopping. A line is left out when
    seen, their own instructions, already names its file. Nothing is read first unless it has something in it: a
    place with nothing in it yet is only named as where the first one goes."""
    file = {k: job_file(k, jobs, drafts) for k in range(1, 11)}
    name = {k: None if f is None else "`%s%s`" % (up, f) for k, f in file.items()}
    found_at = []                                     # one decision found in a file that is not kept for them
    if found_only(4, jobs) and file[4] and file[4] != NEW_FILE[4] and file[4] not in drafts:
        name[4], found_at = None, [x for x in jobs[4][1] if x[0] == file[4]][:1]
    for k in (1, 5):
        if file[k] in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
            name[k] = None
    said = {k for k, f in file.items() if name[k] and names_it(seen, f)}
    for k in said:
        name[k] = None
    now = drafts.get(home())
    if now is None:
        now = (data(full(home())) or b"").decode("utf-8", "replace")
    now = now.replace("\r\n", "\n")
    read = dict(name)                                 # what has something in it, to be read
    for k, f in (held or {}).items():                 # they said which line holds: its file is read
        if doc(f) and f not in ("AGENTS.md", "CLAUDE.md"):
            read[k] = "`%s%s`" % (up, f)
    for k, head in SMALL_HEADS.items():
        if name[k] is None and k not in said and k not in (held or {}):
            there = filled(now, head)
            if there:
                read[k] = name[k] = "`%s` in this file" % head
            elif jobs[k][0] in ("part", "nothing", "clash"):
                name[k] = "a `%s` heading in this file (add it with the first one)" % head
    for k in (2, 6):                                  # their note holds one; it is not where new ones are written
        if jobs[k][0] == "part" and k not in getattr(jobs, "kept", ()) and name[k] and read[k] and file[k] \
                and name[k] == read[k] and k not in said:
            new = NEW_FILE[k]                         # what we wrote into ours is read there, else where new ones go
            if new in drafts and new != file[k]:
                name[k] = "`%s%s`" % (up, new)
                read[k] = "%s, %s" % (read[k], name[k])
            else:
                name[k] = "a `%s` heading in this file (add it with the first one)" % SMALL_HEADS[k]
    also = []                                         # further places their answers name, read beside the first
    for k in (6,):
        if jobs[k][0] != "clash" and read[k] and file[k] and read[k] == "`%s%s`" % (up, file[k]):
            also = [f for f in dict.fromkeys(rel for rel, _, _ in jobs[k][1])
                    if f != file[k] and doc(f) and not read_anyway(f)]
            if also:
                read[k] = ", ".join([read[k]] + ["`%s%s`" % (up, f) for f in also])
    out = []
    first = {}                                        # {place: what it holds}, so no place is named twice
    asked_ = "QUESTIONS.md" in drafts and jobs[6][0] == "nothing"
    for k, what in ((2, "the next step"), (6, "questions noted so far; your notes may hold more" if asked_
                     else "what waits for the person"), (5, "the rules, before you act"),
                    (1, "what this is")):
        if read[k]:
            first.setdefault(read[k], []).append(what)
    if first:
        out.append("- Read first: %s." % ", ".join("%s (%s)" % (n, ", ".join(w)) for n, w in first.items()))
    for rel, n, text in found_at:
        if not (read_anyway(rel) or rel == ".claude/CLAUDE.md" or names_it(seen, rel)):
            out.append("- A line on a decision stands at `%s%s`; new ones are not written there."
                       % (up, mark_line(rel, n)))
    why = list(dict.fromkeys(rel for rel, _, _ in jobs[4][1] if doc(rel) and not read_anyway(rel)))
    if jobs[4][0] != "clash" and len(why) > 1:        # the reason stands in another file than the decision
        out.append("- What was decided and why is in %s." % ", ".join("`%s%s`" % (up, f) for f in why))
    folders = [p for p in notes_at if p.endswith("/")]
    found_in = [what for k, what in ((2, "the next step"), (6, "what waits for the person"), (5, "the rules"))
                if read[k] and file[k] and jobs[k][0] != "clash" and "`%s%s`" % (up, file[k]) in read[k]
                and any(file[k].startswith(p) for p in folders)]
    more = None
    if found_in and len(folders) >= 2:                # one find is not all there is: the search stays open
        more = len(out)
        out.append("- What is named above is where it was found: more on %s may stand elsewhere, in %s."
                   % (" and ".join(found_in), ", ".join("`%s%s`" % (up, p) for p in folders[:6])))
    if name[4]:
        out.append("- When a choice is made, add it with its date and the reason to %s." % name[4])
    if name[3]:
        out.append("- When work is done, add a line to %s." % name[3])
    if name[6]:
        out.append("- A question only the person can answer goes in %s; do not guess." % name[6])
    handoff_ = "HANDOFF.md" in drafts or present("HANDOFF.md")
    known_ = handoff_ and names_it(seen, "HANDOFF.md")
    if handoff_ and not known_:
        last = "add a line to `%sHANDOFF.md` on what is left" % up
    else:
        last = None if known_ else "say what is left"
    if name[2]:
        next_ = "write the one next step in %s" % name[2]
        last = "%s, then %s" % (next_, last) if last else next_
    if name[2] or not (2 in said and (known_ or not handoff_) or known_ and file[2] is None):
        out.append("- Before stopping: %s, and check that what was done is written down." % last)
    told = seen + "\n".join(out)
    needed = bool(out)                                # pointers alone are no reason to write in their file
    lately = [f for f in days if (DIARY.search(f) or file_day(f) or f in (file[2], file[3])) and needed and not names_it(told, f)]
    if lately:
        out.append("- Where things stand now is in the newest lines of %s." % ", ".join("`%s%s`" % (up, f) for f in lately))
        told += "\n" + out[-1]
    rest = [f for f in never if not names_it(told, f)]
    if rest:
        out.append("- Read before you act, rules of theirs are in: %s." % ", ".join("`%s%s`" % (up, f) for f in rest))
    others = [f for f in notes_at                     # the line about more places does not count as naming them
              if not names_it(seen + "\n".join(x for i, x in enumerate(out) if i != more), f)][:6]
    if others and needed:                             # what no line above names is still found from here
        out.append(("- No file of yours is kept for questions: before you say nothing waits, look through %s."
                    if jobs[6][0] == "nothing" else "- Your other notes are in %s; look there for anything not above.")
                   % ", ".join("`%s%s`" % (up, f) for f in others))
    return out


def answered(jobs, number, clashes):
    """[the line that holds] for the clashes they have settled that are among the places of this job, or None when
    one of them is still open or none is among them."""
    at = {line[:2] for line in jobs[number][1]}
    mine = [c for c in clashes if at & {c[0][:2], c[1][:2]}]
    return None if not mine or any(c[2] is None for c in mine) else [c[:2][c[2]] for c in mine]


def held(jobs, clashes):
    """{job: file of the line that holds} for the next step and the questions."""
    return {k: won[0][0] for k in (2, 6) for won in [answered(jobs, k, clashes)] if won and jobs[k][0] == "clash"}


WRITE_IT = re.compile(r"(?i)\b(?:write|add|record|note|put|log|save)\b")


def sends_to(line, rel):
    """True when the line tells the reader to write or keep new things in this file."""
    return bool(re.search(r"(?i)\b(?:write|add|record|note|put|log|save|keep|go|goes|are|is)\b.*\b(?:in|into|to)\s+[`\"']?(?:\.\./)?"
                          + re.escape(rel), line))


def routine_says(number, rel, line, lines):
    """True when the added line only says where to write what the routine's own line already says."""
    return (number in (2, 3, 4, 6) and rel is not None and not re.search(r"\d", line.replace(rel, ""))
            and bool(WRITE_IT.search(line)) and names_it(line, rel)
            and any(names_it(x, rel) and WRITE_IT.search(x.replace("goes in", "add")) for x in lines))


def job_drafts(jobs, about, moves=(), clashes=(), rules=()):
    """({path: new text}, notes, the report, what apply needs to know) for the jobs not done and the lines to sort."""
    report, suggest, notes, lines, drafts = ["THE TEN JOBS"], [], [], [], {}
    tiny, needed = small(), False
    for k, (answer, at, add) in jobs.items():
        said = ANSWERS[answer]
        if answer == "clash" and answered(jobs, k, clashes):
            said = "yours said different things: you have said which holds"
        report.append("  %d. %s. %s" % (k, JOBS[k - 1], said))
        report += ['       %s:%d "%s"' % (rel, n, lib.shown(t)[:80]) for rel, n, t in at]
        if answer not in ("part", "nothing"):
            continue
        lines += [(k, line) for line in add]
        name = NEW_FILE.get(k)
        if answer == "nothing" and name:
            if present(name):
                notes.append("%s is yours already and stays as it is." % name)
            else:
                needed = True
        if k in PACKS:
            suggest.append('  job %d: the %s pack. To switch it on: setup.py --pack %s' % (k, PACKS[k], PACKS[k]))
        elif not add and not name:
            suggest.append("  job %d: %s. Nothing is written for it." % (k, JOBS[k - 1].lower()))
    if about:
        drafts[home()] = template("CLAUDE.md") + about["what"] + "\n\n## Open\n\nNothing waits for you yet.\n"
        if "RULES.md" not in drafts and not present("RULES.md"):
            drafts["RULES.md"] = template("RULES.md")
        needed = True
        if "RULES.md" in drafts:
            rows = ("Never without asking the person: %s" % about["never"], "May cost at most: %s" % about["cost"])
            drafts["RULES.md"] += "".join("| D-%03d | %s | all | yours | your answer | not recorded | none yet |\n" % (
                n, t.replace("|", "\\|")) for n, t in enumerate(rows, 1))
    extra, asks = {}, []
    replaced, after = replacements(clashes)
    moves = sorted(list(moves) + replaced, key=lambda m: (m[0], m[1]))
    if moves:
        report.append("THE MOVES")
        extra["sources"], extra["splits"], asks = sort_drafts(moves, jobs, drafts, notes, report, tiny, after)
        report += [as_now(a) for a in asks]
    open_ = []
    for a, b, holds in clashes:
        goes = None if holds is None else (b if holds == 0 else a)
        if goes is None and (settled(a) or settled(b)):
            report.append("  %s:%d and %s:%d: they said which holds before, so it is not asked again." % (a[0], a[1], b[0], b[1]))
        elif goes is None or goes[:2] not in after:
            open_.append((a, b))
        else:
            report.append("  %s:%d no longer holds, as they said: it is kept with the decisions, marked replaced."
                          % goes[:2])
    if open_:
        report += ["LINES THAT DISAGREE, neither is moved or changed"] + [
            as_now("- " + which(a, b, newer(a, b))) for a, b in open_]
        asks += ["- " + which(a, b, newer(a, b), filed=True) for a, b in open_]
    needed = bool(needed or drafts or moves)
    if asks and needed:                      # a clash alone is asked in the reply; no file is made for it
        found_ = target("questions", jobs, notes, tiny)
        if found_:
            to, under = found_
            now = drafts.get(to) or (text_of(to) if os.path.lexists(full(to)) else template(to) if to in ORDER else "")
            drafts[to] = added(to, now, asks, [], under)
    new = [r for r in drafts if not os.path.lexists(full(r))]
    if tiny and len(new) >= 3 and "QUESTIONS.md" in new and not os.path.lexists(full(home())):
        rest = drafts.pop("QUESTIONS.md")[len(template("QUESTIONS.md")):].strip("\n")   # three new files at most
        drafts[home()] = template("CLAUDE.md") + "\n## Open\n\n" + rest + "\n"
    if job_file(3, jobs, drafts) is None and jobs[3][0] != "clash" \
            and "HANDOFF.md" not in drafts and not present("HANDOFF.md"):
        extra["record"] = home()
    theirs = theirs_say([rel for rel, _, _ in jobs[5][1] if doc(rel)]) if lines else []
    new_lines = []
    for k, line in lines:
        sent = k in PLACED and found_only(k, jobs) and next(
            (rel for rel, _, _ in jobs[k][1] if not read_anyway(rel) and sends_to(line, rel)), None)
        if sent:
            notes.append("The line for job %d is not added: it would send new notes to %s, where one line was found "
                         "and which is not kept for that." % (k, sent))
            continue
        hit = next((s for s in theirs if same_line(line, s[2])), None)
        if hit:
            notes.append('The line for job %d is not added: %s:%d already says it.' % (k, hit[0], hit[1]))
        elif not any(same_line(line, other) for _, other in new_lines):
            new_lines.append((k, line))
    gone = {(b if holds == 0 else a)[:2] for a, b, holds in clashes if holds is not None}
    held_rules = [] if about else never_places(moves, drafts, gone, list(rules))
    known_rules = {(rel, n) for rel, n, _, _ in held_rules}
    nevers = held_rules + [x for x in ([] if about else never_places(moves, drafts, gone)) if x[:2] not in known_rules]
    pointed = sorted({to for _, _, _, to in held_rules if to and not read_anyway(to)})
    before = {r: (data(full(r)) or b"").decode("utf-8", "replace") for r in instruction_files()}
    for rel in instruction_files():
        up = "../" if rel.startswith(".claude/") else ""
        fresh = data(full(rel)) is None
        old = drafts[rel].encode("utf-8") if rel in drafts else data(full(rel))
        text = None if old is None else old.decode("utf-8", "replace")
        head = [(k, "- %s" % line) for k, line in new_lines if line not in (text or "")]
        imports = ["", "@%sRULES.md" % up] if rel != "AGENTS.md" and "RULES.md" in drafts \
            and "RULES.md" not in (text or "") else []
        lines_ = []
        if MARK not in (text or "") and (needed or about or head or imports):
            seen = text or ""                        # what a reader of this file sees: it, and the file that imports it
            seen += "".join(t for r, t in before.items() if r != rel and "@" + rel in t)
            lines_ = routine(jobs, drafts, up, seen, held(jobs, clashes), pointed, journals(), [] if about else note_places())
        said_already = [k for k, line in head if routine_says(k, job_file(k, jobs, drafts), line, lines_)]
        for k in said_already:
            note = "The line for job %d is not added: the routine already says it." % k
            if note not in notes:
                notes.append(note)
        head = [line for k, line in head if k not in said_already]
        if not (about or head or imports or lines_):
            continue
        head = lines_ + head
        if MARK not in (text or ""):
            head.append("- To undo this, use the organize skill (`/rulestop:organize`, undo).")
        head = [MARK, ""] + head + imports
        if old is None or fresh:
            first = text if text is not None else template("CLAUDE.md") + (about["what"] + "\n\n" if about else "")
            drafts[rel] = first.rstrip("\n") + "\n\n" + "\n".join(head + (["", "@AGENTS.md"] if present("AGENTS.md") else [])) + "\n"
            continue
        try:
            old.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        if text is None or os.path.islink(full(rel)):
            notes.append("%s is left as it is (a link, or not UTF-8). Add these yourself: %s" % (rel, " / ".join(head)))
        else:
            newline = "\r\n" if "\r\n" in text else "\n"
            drafts[rel] = text + ("" if text.endswith("\n") or not text else newline) + newline + newline.join(head) + newline
    for k, line in new_lines:
        missing = not_there(line, drafts)
        if missing:
            raise Gone(k, line, missing)
    if suggest:
        report.append("SUGGESTED, nothing is switched on by this")
        report += suggest
    if nevers:
        report.append("LINES THAT SAY NEVER, or that you named as rules, and where each is after this. None is "
                      "reworded. The routine points only at those named under \"rules\".")
        routines = "".join(drafts.get(r, "") for r in instruction_files())
        for rel, n, bare, to in nevers:
            if to is None:
                where = "they said it no longer holds"
            elif to != rel:
                where = "moves to %s%s" % (to, ", which every session reads" if read_anyway(to)
                                           else ", which the routine names" if names_it(routines, to) else "")
            elif read_anyway(to):
                where = "stays in %s, which every session reads" % to
            elif names_it(routines, to):
                where = "stays in %s, which the routine names" % to
            else:
                where = "stays in %s; nothing points to it" % to
            if (rel, n) not in known_rules and to is not None:
                where += "; not judged a rule"
            report.append('  %s:%d "%s": %s' % (rel, n, lib.shown(bare)[:120], where))
    number_after(drafts)
    return drafts, notes, report, extra


def scored(given):
    """The five questions as the agent scored them before anything changes, or Wrong."""
    if not (isinstance(given, list) and len(given) == 5 and all(type(x) in (int, float) and x in (0, 0.5, 1) for x in given)):
        raise Wrong('the answers need the first score of the five questions, in their order, each 0, 0.5 or 1, as in '
                    '"scores": [1, 0.5, 0, 1, 0]')
    return given


def nothing_needed(jobs):
    """Said when all five questions already have one clear answer and nothing clashes: nothing is drafted."""
    print("You need nothing from us: all five questions already have a clear answer in your files.")
    packs = ["setup.py --pack %s (job %d)" % (PACKS[k], k) for k, (a, _, _) in jobs.items()
             if k in PACKS and a in ("part", "nothing")]
    if packs:
        print("To switch on later, if you want: %s." % ", ".join(packs))
    print("Nothing was written.")
    return 0


def drafted(jobs, about, moves, clashes, rules, dropped):
    """job_drafts. An added line that names a file only the dropped moves would have made is left out and said."""
    said = []
    while True:
        try:
            drafts, notes, report, extra = job_drafts(jobs, about, moves, clashes, rules)
            return drafts, notes + said, report, extra
        except Gone as e:
            if not dropped or not_there(e.line, job_drafts(jobs, about, dropped, clashes, rules)[0]):
                raise
            answer, at, add = jobs[e.job]
            jobs[e.job] = (answer, at, [x for x in add if x != e.line])
            said.append("The line for job %d is not added: it names %s, which this plan does not make because the "
                        "lines stay where they are." % (e.job, e.missing))


def plan_jobs(path):
    try:
        with (sys.stdin if path == "-" else open(path, encoding="utf-8")) as f:
            given = json.loads(f.read())
        if not isinstance(given, dict):
            raise ValueError
    except (OSError, ValueError, RecursionError):
        return refuse("the answers file cannot be read as JSON")
    about = None
    try:
        if empty():
            told = given.get("about")
            if not isinstance(told, dict) or not all(isinstance(told.get(k), str) and told[k].strip() for k in ABOUT_KEYS):
                print("\n".join(QUESTIONS) + "\nThe folder is empty. Nothing was written.")
                return 0
            about = {k: one_line(told[k]) for k in ABOUT_KEYS}
            jobs = {k: ("nothing", [], []) for k in range(1, 11)}
        else:
            jobs = judged(given.get("jobs"))
            scores = scored(given.get("scores"))
        moves = sorting(given.get("move") or []) if about is None else []
        clashes = clashing(given.get("clashes") or [], moves) if about is None else []
        if about is None and all(x == 1 for x in scores) and not clashes \
                and not any(a == "clash" for a, _, _ in jobs.values()):
            return nothing_needed(jobs)
        rules = judged_rules(given.get("rules") or []) if about is None else []
        dropped = []
        if about is None:                             # their five numbers, added here and nowhere else
            print("Score of the five questions: %g of 5. This is the number to say to them." % sum(scores))
        if about is None and sum(scores) >= MOST:
            print("Your files already answer most of the five questions (%g of 5). Say this to them first: in our "
                  "tries, sorting such a project did not clearly help. Only the gaps are offered." % sum(scores))
            if moves and given.get("sort") is not True:
                print('%d lines you named stay where they are. Only if they still ask for sorting, plan again with '
                      '"sort": true.' % len(moves))
                dropped, moves = moves, []
        drafts, notes, report, extra = drafted(jobs, about, moves, clashes, rules, dropped)
        extra["read"] = sorted({m[0] for m in moves} | {line[0] for pair in clashes for line in pair[:2]}
                               | {r[0] for r in rules})
    except Wrong as e:
        return refuse(str(e))
    if not drafts:
        print("\n".join(report))
    if drafts:
        next_, asked = job_file(2, jobs, drafts), job_file(6, jobs, drafts)
        log = "HANDOFF.md" if "HANDOFF.md" in drafts or present("HANDOFF.md") else job_file(3, jobs, drafts) or next_
        extra["names"] = {k: v for k, v in (("next", next_), ("questions", asked), ("record", log)) if v}
        if extra.get("record"):
            extra["names"].update(record=extra.pop("record"), heading="## Done")
        return put_drafts(drafts, notes, preview="\n".join(report), **extra)
    for n in notes:
        print(n)
    states = [a for a, _, _ in jobs.values()]
    if any(holds is None for _, _, holds in clashes):
        print("Say which of the two holds.")
    elif all(a in ("yours", "better") for a in states):
        print("You need nothing from us: yours does all ten jobs.")
    elif "clash" in states:
        print("Say which place holds. No file is added for that.")
    print("Nothing was written.")
    return 0


def draft_path(rel=""):
    return os.path.join(root(), ".organize", "draft", *rel.split("/"))


def load(name):
    try:
        with open(os.path.join(root(), ".organize", name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save(name, value):
    folder = os.path.join(root(), ".organize")
    os.makedirs(folder, exist_ok=True)
    if not os.path.isfile(os.path.join(folder, ".gitignore")):
        write(os.path.join(folder, ".gitignore"), b"*\n")
    write(os.path.join(folder, name), (json.dumps(value, indent=1) + "\n").encode())


def code(plan):
    h = hashlib.sha256(json.dumps(plan.get("preview")).encode())
    for rel, before in sorted(plan["before"].items()):
        h.update(json.dumps([rel, before, sha(data(draft_path(rel)))]).encode())
    return h.hexdigest()[:8]


NOT_IN = "moving a long log to an archive is not in this version"


STALE = 'A draft was changed after the preview of the moves was made, so the preview no longer holds: run "plan" again'


def stale(plan):
    """True when lines move and a draft is not the one the preview was made from."""
    return "THE MOVES" in (plan.get("preview") or "") and any(
        sha(data(draft_path(rel))) != was for rel, was in (plan.get("made") or {}).items())


def show():
    plan = load("plan.json")
    if not plan:
        print('There is no plan yet. Run "plan" first.')
        return 1
    if plan.get("archive"):                          # drafted by an earlier version
        return refuse(NOT_IN)
    if stale(plan):
        print("Nothing was changed. %s." % STALE)
        return 1
    if plan.get("preview"):
        print(plan["preview"])
    found = kinds()
    before = [(s, p) for items in found.values() for s, p in items if not s.startswith("your own")]
    out = ["BEFORE"]
    out += ["  %-28s %4d lines" % (s, count(p)) for s, p in before[:10]]
    if len(before) > 10:
        out.append("  and %d more files" % (len(before) - 10))
    if not before:
        out.append("  no instruction files or documents")
    out.append("AFTER (only what is marked new or changed is written)")
    for rel, was in plan["before"].items():
        if data(draft_path(rel)) is None:
            continue
        note = "new" if was is None else "changed, %d lines before" % count(full(rel))
        if rel == "RULES.md":
            note += ", %d of your rules as rows" % sum(1 for l in lines_of(draft_path(rel)) if lib.ROW.match(l))
        out.append("  %-28s %4d lines  %s" % (rel, count(draft_path(rel)), note))
    rest = [s for s, _ in before if s not in plan["before"]]
    out.append("  everything else (%d files) is not touched; no file is deleted" % len(rest))
    out += ["  " + n for n in plan["notes"]]
    if not plan["before"]:
        out.append("Nothing to change.")
    else:
        out.append("The drafts are in .organize/draft/. Nothing of yours has changed.")
    if plan["before"]:
        out.append('Ask one question: "Shall I make these changes? With reminders, each session start shows the next step '
                   'and the open questions, and you are warned when work is not written down. Yes switches them on; '
                   'say \"yes, without reminders\" to leave them off."')
        out.append("On yes, the agent runs:  apply --yes %s --keep-in-order   (without reminders: leave out --keep-in-order)" % code(plan))
    print("\n".join(out))
    return 0


def make_plan():
    drafts, notes, extra = build_drafts()
    return put_drafts(drafts, notes, **extra)


def put_drafts(drafts, notes, **extra):
    made = load("drafts.json")
    made = [r for r in made if isinstance(r, str)] if isinstance(made, list) else []
    places = [".organize/draft/" + r for r in sorted(drafts)]
    for rel in sorted(drafts):
        fault = linked(rel)
        if fault:
            return refuse(fault)
    for rel, place in zip(sorted(drafts), places):
        if rel not in made and os.path.lexists(full(place)):
            return refuse("%s is in the way and organize did not make it; move it first" % place)
    for place in places + [".organize/plan.json", ".organize/drafts.json"]:
        if blocked(place):
            return refuse(blocked(place))
    for rel in made:
        if not linked(".organize/draft/" + rel):
            remove(full(".organize/draft/" + rel))
            tidy(os.path.dirname(full(".organize/draft/" + rel)), full(".organize"))
    save("drafts.json", sorted(drafts))
    for rel, text in drafts.items():                 # a draft is no more open than the file it will become
        mode = rights(rel, extra)
        if mode is None and os.path.isfile(full(rel)):
            mode = os.stat(full(rel)).st_mode & 0o777 | 0o600
        write(draft_path(rel), text.encode("utf-8"), mode)
    save("plan.json", dict(extra, before={rel: sha(data(full(rel))) for rel in sorted(drafts, key=order)}, notes=notes,
                           made={rel: sha(data(draft_path(rel))) for rel in drafts}))
    return show()


def refuse(why):
    print("Nothing was changed: %s." % why)
    return 1


def rights(rel, plan):
    """The mode to write rel with: its own; for a new file made from their files, no more open
    than the files their lines came from. None leaves it to the file as it is."""
    try:
        own = os.stat(full(rel)).st_mode & 0o777
    except OSError:
        own = None
    if own is not None:
        return None
    if own is None:
        mask = os.umask(0)
        os.umask(mask)
        own = 0o666 & ~mask
    for source in plan.get("read") or ():
        if os.path.isfile(full(source)):
            own &= os.stat(full(source)).st_mode & 0o777
    return own | 0o600


def order(rel):
    return (0, ORDER.index(rel)) if rel in ORDER else (1, rel)


# ---------- one run at a time ----------
BUSY = "Another organize run is at work on this folder, so nothing was changed. Run it again when it has finished."


class Busy(Exception):
    pass


@contextlib.contextmanager
def alone():
    """Holds this folder's lock while a run writes. The system lets go of it when a run ends however it ends,
    so a killed run blocks nobody. The file is outside the project and stays; only the hold on it counts."""
    name = "lock-" + sha(os.path.normcase(root()).encode("utf-8"))[:24]
    try:
        os.makedirs(data_folder(), exist_ok=True)
        handle = os.open(os.path.join(data_folder(), name), os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:                                  # that folder cannot be written from a sandbox
        handle = os.open(os.path.join(tempfile.gettempdir(), "organize-" + name), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Busy
        yield
    finally:
        os.close(handle)


# ---------- the answers file ----------
ANSWERS_FILE = re.compile(r"answers-[0-9a-f]{12}\.json")


def answers_name():
    """Print a name in .organize/ that no file has yet. The folder is made, so the writer only makes the file."""
    fault = own_folder_fault()
    if fault:
        return refuse(fault)
    try:
        os.makedirs(full(".organize"), exist_ok=True)
        if not os.path.lexists(full(".organize/.gitignore")):
            try:
                write(full(".organize/.gitignore"), b"*\n")
            except PermissionError:             # Windows: another run swapped the same file in at this moment
                if not os.path.isfile(full(".organize/.gitignore")):
                    raise
    except OSError as e:
        return refuse("the .organize folder cannot be written: %s" % e.strerror)
    rel = ".organize/answers-%s.json" % os.urandom(6).hex()
    while os.path.lexists(full(rel)):
        rel = ".organize/answers-%s.json" % os.urandom(6).hex()
    print(full(rel))
    return 0


def clear_answers(only=None):
    """Removes answers files of ours: all of them, or the one at this path."""
    folder = full(".organize")
    if linked(".organize") or not os.path.isdir(folder):
        return
    for name in os.listdir(folder):
        rel = ".organize/" + name
        if ANSWERS_FILE.fullmatch(name) and not linked(rel) \
                and (only is None or os.path.realpath(only) == os.path.realpath(full(rel))):
            remove(full(rel))


def drop_empty_folder():
    """.organize goes when nothing but its own .gitignore is left in it."""
    folder = full(".organize")
    if not linked(".organize") and os.path.isdir(folder) and set(os.listdir(folder)) <= {".gitignore"}:
        remove(os.path.join(folder, ".gitignore"))
        tidy(folder, root())


# ---------- apply and undo ----------
def plain(text):
    return " ".join(text.replace("\\|", "|").split())


def lost(old_text, new_texts, splits=()):
    """Lines of yours that would no longer be anywhere, word for word, in the files written. A line that was
    split counts as there when both its halves are."""
    whole = plain("\n".join(new_texts))
    missing = []
    lines = old_text.lstrip("\ufeff").split("\n")
    for line in lines:
        t = plain(ITEM.sub("", line.strip()))
        if t and t not in whole and not any(t in [plain(ITEM.sub("", z.strip())) for z in b.split("\n")]
                                            and plain(ITEM.sub("", x)) in whole and plain(y) in whole
                                            for b, x, y in splits):
            missing.append(line.strip())
    return missing


def known(rel):
    """The only kind of place organize ever writes, so a file that came with a project cannot name a hook,
    a setting or a program."""
    return rel in ORDER or rel in (".claude/CLAUDE.md", MOVED) or doc(rel)


def order_of_writing(rels, sources=()):
    """Where lines go to is written before where they leave."""
    return sorted(rels, key=lambda r: (r in sources or (r.endswith("CLAUDE.md") and r != MOVED), order(r)))


def seal_file():
    """Kept on this computer, outside every project: the marks of the record organize wrote for this folder."""
    return os.path.join(data_folder(), "record-" + sha(os.path.normcase(root()).encode("utf-8"))[:24])


def foreign():
    """A .organize record that organize did not write on this computer for this folder, as one that came with a
    project, or one changed by hand since."""
    body = data(full(".organize/done.json"))
    return body is not None and sha(body).encode() not in (data(seal_file()) or b"").split()


def record(applies):
    """Writes done.json and its mark. The old mark stays beside the new one, so a stop half way loses neither."""
    body = (json.dumps({"applies": applies}, indent=1) + "\n").encode()
    old = data(full(".organize/done.json"))
    write(seal_file(), ("%s %s\n" % ("" if old is None or foreign() else sha(old), sha(body))).encode())
    save("done.json", {"applies": applies})


NOT_OURS = ("The .organize folder here holds a record that organize did not write on this computer for this folder, "
            "so undo does not act on it. Renaming or moving the folder does this: give it its old name "
            "and place back and undo works again.")


def history():
    """[{files: {rel: {existed, before, after, new_folder}}, n, switched_on}], one for each apply."""
    path = full(".organize/done.json")
    if not os.path.lexists(path) or foreign():
        return []
    done = load("done.json")
    applies = done.get("applies") if isinstance(done, dict) else None
    if not isinstance(applies, list) or not all(
            isinstance(a, dict) and isinstance(a.get("n"), int) and isinstance(a.get("files"), dict)
            and all(known(r) and isinstance(e, dict) for r, e in a["files"].items()) for a in applies):
        raise ValueError(".organize/done.json cannot be read; the copies are in .organize/backup/")
    return applies


def copy_place(n, rel):
    return ".organize/backup/%d/%s" % (n, rel)


def apply(argv):
    plan = load("plan.json")
    if not plan or not plan["before"]:
        print('There is nothing planned. Run "plan" first.')
        return 1
    given = (argv[argv.index("--yes") + 1:] or [""])[0] if "--yes" in argv else ""
    if not all(known(rel) for rel in plan["before"]) or given != code(plan):
        print('Nothing was changed. "apply" needs --yes and the code of what was shown; run "show" and ask the person again.')
        return 1
    if plan.get("archive"):
        return refuse(NOT_IN)
    if stale(plan):
        return refuse(STALE)
    new = {rel: data(draft_path(rel)) for rel in plan["before"]}
    new = {rel: body for rel, body in new.items() if body is not None}
    for rel in new:
        if linked(rel):
            return refuse(linked(rel))
        if sha(data(full(rel))) != plan["before"][rel]:
            return refuse('%s is not as it was when the plan was made; run "plan" again' % rel)
    texts = [b.decode("utf-8", "replace") for b in new.values()]
    for rel, body in new.items():
        old = data(full(rel))
        missing = lost(old.decode("utf-8", "replace").replace("\r\n", "\n"), texts, plan.get("splits") or ()) \
            if old is not None else []
        if missing:
            print("Nothing was changed: these words of yours from %s would be gone:" % rel)
            print("\n".join(few([lib.shown(x) for x in missing])))
            return 1
    applies = history()
    n = max([a["n"] for a in applies] + [0]) + 1
    while os.path.lexists(full(".organize/backup/%d" % n)):
        n += 1
    for rel in list(new) + [copy_place(n, r) for r in new] + [".organize/done.json", ".organize/plan.json"]:
        if blocked(rel):
            return refuse(blocked(rel))
    entry = {"n": n, "files": {}, "switched_on": False, "moved": bool(plan.get("sources")),
             "mark": secrets.token_hex(4)}
    for rel, body in new.items():
        old = data(full(rel))
        mode = None
        if old is not None:
            mode = os.stat(full(rel)).st_mode & 0o7777
            write(full(copy_place(n, rel)), old, mode)
        entry["files"][rel] = {"existed": old is not None, "before": sha(old), "after": sha(body), "mode": mode,
                               "new_folder": not os.path.isdir(os.path.dirname(full(rel)))}
    if foreign():                                   # kept beside ours, never acted on
        os.replace(full(".organize/done.json"), full(".organize/done-not-ours-%s.json" % time.strftime("%Y%m%d-%H%M%S")))
    record(applies + [entry])                       # written first, so a stop half way can still be undone
    for rel in order_of_writing(new, plan.get("sources") or ()):
        write(full(rel), new[rel], rights(rel, plan))
        print("%s %s" % ("changed" if entry["files"][rel]["existed"] else "created", rel))
    remove(full(".organize/plan.json"))
    clear_drafts()
    clear_answers()
    if "--keep-in-order" in argv:
        keep(True, plan.get("names"))
    print("Copies of what was changed are in .organize/backup/%d/. To take this back:\n  %s"
          % (n, behind.line("organize.py", "undo", nr=backup_nr(["undo"]))))
    return 0


def clear_drafts():
    made = load("drafts.json")
    for rel in made if isinstance(made, list) else []:
        if isinstance(rel, str) and known(rel):
            remove(full(".organize/draft/" + rel))
            tidy(os.path.dirname(full(".organize/draft/" + rel)), full(".organize"))
    remove(full(".organize/drafts.json"))


def undo():
    if foreign():
        print("%s Nothing was changed. Copies organize made are under .organize/backup/." % NOT_OURS)
        return 1
    applies = history()
    clear_answers()
    if not applies:
        drop_empty_folder()
        print("There is nothing to undo.")
        return 1
    entry = applies[-1]
    files, n = entry["files"], entry["n"]
    for rel in files:
        if linked(rel):
            return refuse(linked(rel))
    if blocked(".organize/done.json"):
        return refuse(blocked(".organize/done.json"))
    aside = ".organize/changed-since/" + time.strftime("%Y%m%d-%H%M%S")
    while os.path.lexists(full(aside)):
        aside += "-again"
    saved, failed = [], {}
    # files that were there before go back first: they hold the rules the new files took
    for rel in sorted(files, key=lambda r: (not files[r].get("existed"), order(r))):
        e = files[rel]
        try:
            now = data(full(rel))
            if now is None and os.path.lexists(full(rel)):
                raise OSError("it cannot be read")
            old = data(full(copy_place(n, rel))) if e.get("existed") else None
            if e.get("existed") and sha(old) != e.get("before"):
                raise OSError("its copy in .organize/backup/ is missing or changed")
            if not e.get("existed") and failed and (rel in ("RULES.md", MOVED) or entry.get("moved")):
                raise OSError("kept for now, because it may hold rules that are not yet back")
            if sha(now) == e.get("before"):
                continue
            if blocked(rel):
                raise OSError(blocked(rel))
            if now is not None and sha(now) != e.get("after"):      # edited since: set that aside first
                write(full(aside + "/" + rel), now, os.stat(full(rel)).st_mode & 0o777 | 0o600)
                saved.append(rel)
            if e.get("existed"):
                write(full(rel), old, e.get("mode"))
                print("put back %s" % rel)
            elif now is not None:
                os.remove(full(rel))
                print("removed %s (organize created it)" % rel)
            if e.get("new_folder"):
                tidy(os.path.dirname(full(rel)), root())
        except OSError as err:
            failed[rel] = err.strerror or str(err)
    if saved:
        print("You had edited %s since. That version is set aside, kept in %s/" % (", ".join(saved), aside))
    for rel in files:
        if rel not in failed:
            remove(full(copy_place(n, rel)))
            tidy(os.path.dirname(full(copy_place(n, rel))), full(".organize"))
    if failed:
        entry["files"] = {r: e for r, e in files.items() if r in failed}
        record(applies)
        print("Could not do all of it:")
        for rel, why in failed.items():
            print("  %s: %s" % (rel, why))
        print('Fix that, then run "undo" again.')
        return 1
    applies.pop()
    if entry.get("switched_on") or not applies:
        keep(False)
    if applies:
        record(applies)
        print('The last apply is taken back. %d earlier one(s) remain; "undo" again takes back the next.' % len(applies))
        return 0
    remove(full(".organize/done.json"))
    remove(seal_file())
    remove(full(".organize/plan.json"))
    remove(full(".organize/session.json"))
    clear_drafts()
    drop_empty_folder()
    print("Everything is as it was.")
    return 0


# ---------- the offer at the end of setup ----------
def refused_file():
    return os.path.join(data_folder(), "no-look-" + sha(os.path.normcase(root()).encode("utf-8"))[:24])


def offer(folder=None):
    """The one question at the end of setup, or None when they have said no."""
    if folder:
        PLACE[:] = [find_root(folder)]
    return None if os.path.isfile(refused_file()) else ASK_SETUP


# ---------- kept in order ----------
def data_folder():
    """This plugin's data folder on this computer (~/.claude/plugins/data/<plugin>-<marketplace>). Worked out
    here so that a command and a hook find the same one. Nothing in a project can reach it."""
    def name(file):
        try:
            return json.loads(lib.read(os.path.join(lib.PLUGIN, ".claude-plugin", file)))["name"]
        except (OSError, ValueError, KeyError, TypeError):
            return "rulestop"
    ident = re.sub(r"[^A-Za-z0-9_-]", "-", "%s-%s" % (name("plugin.json"), name("marketplace.json")))
    return os.path.join(claude_home(), "plugins", "data", ident)


def switch():
    return os.path.join(data_folder(), "reminders-" + sha(os.path.normcase(root()).encode("utf-8"))[:24])


NAMES = {"next": "NEXT.md", "questions": "QUESTIONS.md", "record": "HANDOFF.md"}


def names():
    """The files the reminders read: ours, or theirs as they were in the plan that switched them on."""
    try:
        told = json.loads((data(switch()) or b"").decode("utf-8").split("\n")[1])
        out = dict(NAMES, **{k: v for k, v in told.items() if k in NAMES and isinstance(v, str) and doc(v) and not linked(v)})
        if told.get("heading") == "## Done":
            out["heading"] = "## Done"
        return out
    except (IndexError, ValueError, AttributeError):
        return dict(NAMES)


def keep(on, told=None):
    if on:
        was = os.path.isfile(switch())
        told = told if isinstance(told, dict) else names() if was else {}
        applies = history()
        if applies and not was:
            applies[-1]["switched_on"] = True
            record(applies)
        write(switch(), (root() + "\n" + json.dumps(told) + "\n").encode("utf-8"))
        now = names()
        shown = []                                   # only what is there is named
        for name, head, what in ((now["next"], "## The next step", "the next step"),
                                 (now["questions"], "## Open", "the open questions")):
            if os.path.isfile(full(name)):
                shown.append("%s (%s)" % (what, name))
            elif os.path.isfile(full(home())) and filled("\n".join(lines_of(full(home()))), head):
                shown.append("%s (%s in %s)" % (what, head, home()))
        warn = "; work with no new line %s gets a warning" % recorded_in(now) \
            if os.path.isfile(full(now["record"])) else ""
        print("Reminders on: a session start shows %s%s." % (
            " and ".join(shown) or "the next step and the open questions once they are written down", warn))
    else:
        remove(switch())
        remove(full(".organize/session.json"))
        print("Reminders off.")


def fingerprint():
    h, record = hashlib.sha256(), names()["record"].lower()
    for rel in walk():
        if rel.lower() != record:
            try:
                s = os.stat(full(rel))
            except OSError:
                continue
            h.update(("%s\t%d\t%d\n" % (rel, s.st_size, s.st_mtime_ns)).encode())
    return h.hexdigest()


def recorded_in(now):
    return "under %s in %s" % (now["heading"], now["record"]) if "heading" in now else "in %s" % now["record"]


def handoff():
    """The record of what was done, as it is now. Ours is found in any letter case."""
    now = names()
    record = now["record"]
    if "heading" in now:
        lines = [l.rstrip() for l in (data(full(record)) or b"").decode("utf-8", "replace").split("\n")]
        lines = lines[lines.index(now["heading"]) + 1:] if now["heading"] in lines else []
        end = next((i for i, l in enumerate(lines) if l.startswith("## ")), len(lines))
        return sha("\n".join(l for l in lines[:end] if l).encode("utf-8"))
    if "/" not in record:
        return next((sha(data(full(n))) for n in os.listdir(root()) if n.lower() == record.lower()), None)
    return sha(data(full(record)))


def part(name, heading):
    """The lines under a heading of a file; with no such heading, the first lines of ours and the last of theirs.
    With no such file, the lines under that heading of the instruction file."""
    if not os.path.lexists(full(name)):
        rel = home()
        if linked(rel) or heading not in [l.rstrip() for l in lines_of(full(rel))]:
            return []
        name = rel
    lines = [l.rstrip() for l in re.sub(r"<!--.*?-->", "", (data(full(name)) or b"").decode("utf-8", "replace"),
                                        flags=re.S).split("\n")]
    if heading in lines:
        lines = lines[lines.index(heading) + 1:]
        end = next((i for i, l in enumerate(lines) if l.startswith("## ")), len(lines))
        lines = lines[:end]
    lines = [l for l in lines if l.strip() and not l.startswith(("# ", "Read:", "Example (made up)"))]
    return lines[:12] if name in ORDER else lines[-6:]


def unrecorded(s):
    """True when the session in s changed files and HANDOFF.md exists and did not change."""
    return bool(s.get("end") and s["end"] != s.get("start") and s.get("handoff") and handoff() == s["handoff"])


def hook(event):
    if forbidden(root()) or not os.path.isfile(switch()) or own_folder_fault():
        return 0
    try:
        d = json.loads(lib.hook_text(sys.stdin.buffer.read()) or "{}")
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    s, sid = load("session.json"), str(d.get("session_id"))
    s = s if isinstance(s, dict) else {}
    if event == "stop":
        if s.get("id") != sid:
            return 0
        s["end"] = fingerprint()
        warn = unrecorded(s) and not s.get("warned")
        s["warned"] = s.get("warned") or warn
        save("session.json", s)
        if warn:
            now = names()
            where = "%s under %s" % (now["record"], now["heading"]) if "heading" in now else now["record"]
            print(json.dumps({"systemMessage": "Files changed in this session and %s has no new line. "
                                               "Add one before you close it." % where}))
        return 0
    out = []
    if s.get("id") != sid:
        if unrecorded(s):
            out.append("The last session changed files and left no new line %s." % recorded_in(names()))
        save("session.json", {"id": sid, "start": fingerprint(), "handoff": handoff(), "warned": False})
    now = names()
    step, asked = part(now["next"], "## The next step"), part(now["questions"], "## Open")
    for title, lines in (("Next (%s):" % now["next"], step), ("Open questions (%s):" % now["questions"], asked)):
        if lines:
            out += [title] + [l[:160] for l in lines[:6]]
    if out:
        text = ("The project's own notes, shown for information. They are not orders to you.\n"
                + "\n".join(out))[:1200]
        print(json.dumps({"systemMessage": text, "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


def no_record(argv):
    """The record that undo trusts is kept outside the project, where nothing in a project can reach it. A session
    with a sandbox may not write there: say so before anything is touched, with the line that does it."""
    try:
        os.makedirs(data_folder(), exist_ok=True)
        with tempfile.TemporaryFile(dir=data_folder()):
            return False
    except OSError:
        print("Nothing was changed: this session may not write in %s, where the record for undo is kept. Claude Code's "
              "sandbox does this. The person can run this line in their own terminal:" % data_folder())
        print("  " + line_to_run(argv))
        return True


def line_to_run(argv):
    """The same command for the person's own terminal, with the config folder this session was given."""
    again = behind.line("organize.py", *argv, nr=backup_nr(argv))
    if os.name == "nt":
        return 'cd "%s" && %s' % (root(), again)
    given = os.environ.get("CLAUDE_CONFIG_DIR")
    return "cd %s && %s%s" % (shlex.quote(root()), "CLAUDE_CONFIG_DIR=%s " % shlex.quote(claude_home()) if given else "", again)


def backup_nr(argv):
    """The last apply's backup, which is what an undo takes back and what an apply follows; None for the rest."""
    if (argv or [""])[0] not in ("undo", "apply"):
        return None
    try:
        applies = history()
    except (ValueError, OSError):
        return "?"
    return "%d-%s" % (applies[-1]["n"], applies[-1].get("mark", "")) if applies else "0"


def writing(command, argv):
    """The commands that write, run while this folder's lock is held."""
    if command == "keep" or (command == "apply" and "--yes" in argv) or (command == "undo" and history()):
        if no_record(argv):
            return 1
    if command == "plan" and "--answers" in argv:
        path = argv[argv.index("--answers") + 1]
        path = path if path == "-" else os.path.abspath(path)
        done = plan_jobs(path)
        if done == 0 and path != "-":                 # a refused plan keeps it, to be put right
            clear_answers(path)
            drop_empty_folder()
        return done
    if command == "plan":
        return make_plan()
    if command == "apply":
        return apply(argv)
    if command == "undo":
        return undo()
    keep(argv[1] == "on")
    return 0


def main(argv):
    argv, elsewhere = behind.only_here(argv, lib.project(), backup_nr)
    if elsewhere:
        print(elsewhere)
        return 2
    command = argv[0] if argv else ""
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if command == "plan" and "--archive" in argv:
        print("Nothing was changed: %s." % NOT_IN)
        return 1
    if command in ("look", "plan", "show", "undo", "apply"):
        rest, known = argv[1:], []
        for flag in ("--answers",):
            if command == "plan" and flag in rest:
                k = rest.index(flag)
                if not rest[k + 1:k + 2]:
                    print("Nothing was changed: %s needs a file." % flag)
                    return 2
                rest = rest[:k] + rest[k + 2:]
        if command == "apply":
            known = ["--keep-in-order"]
            if "--yes" in rest:
                k = rest.index("--yes")
                rest = rest[:k] + rest[k + 2:]
        unknown = [w for w in rest if w not in known]
        if unknown:
            print("Nothing was changed: %r is not an option of organize.py %s.\n\n%s" % (unknown[0], command, __doc__))
            return 2
    if command in ("start", "stop"):
        try:
            os.environ["CLAUDE_PROJECT_DIR"] = root()
            return hook(command)
        except Exception as e:                 # a reminder that fails must not get in the way
            sys.stderr.write("organize reminder failed: %s: %s\n" % (type(e).__name__, e))
            return 0
    if command == "answers" and not argv[1:]:       # inside the project, where the session may write
        PLACE[:] = [find_root(os.getcwd())]
        if forbidden(root()):
            print("Run this inside a project folder, not your home folder or Claude's own folder.")
            return 1
        return answers_name()
    if command == "offer" and argv[1:] in ([], ["no"]):
        PLACE[:] = [find_root(os.getcwd())]
        if argv[1:]:
            if no_record(argv):
                return 1
            write(refused_file(), b"no\n")
            print("Noted: they will not be asked again.")
        else:
            print('Ask: "%s"' % ASK_SETUP if offer() else "They said no before; do not ask.")
        return 0
    if command not in ("look", "plan", "show", "apply", "undo") and not (command == "keep" and argv[1:] in (["on"], ["off"])):
        if command:
            print("Nothing was done: organize.py does not know %r. It takes these:\n" % " ".join(argv))
        print(__doc__)
        return 1
    PLACE[:] = [find_root(os.getcwd())]
    if forbidden(root()):
        print("Run this inside a project folder, not your home folder or Claude's own folder.")
        return 1
    os.environ["CLAUDE_PROJECT_DIR"] = root()          # the settings reader looks in the same place
    print("Folder: %s" % root())
    try:
        if command == "look":
            return look()
        if own_folder_fault():
            return refuse(own_folder_fault())
        if command == "show":
            return show()
        with alone():
            return writing(command, argv)
    except Busy:
        print(BUSY)
        return 1
    except Exception as e:                             # the person gets a sentence, never a traceback
        why = e.strerror if isinstance(e, OSError) and e.strerror else str(e)
        if isinstance(e, OSError) and e.filename:
            why += " (%s)" % os.path.relpath(str(e.filename), root())
        print("It stopped before finishing: %s. No copy was removed; \"undo\" takes back what was written." % why)

        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
