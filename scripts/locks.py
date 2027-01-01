#!/usr/bin/env python3
"""From written rules to locks. With no words: the list, saying of each written rule whether a check holds it
(refuses), only notes it, or whether it is only written. It reads files and changes nothing. A rule is tied to a
check only where the files say so: the row's own "checked by" column, or a check's "rule". It does not guess.

    locks.py                                   the list
    locks.py --past [--yes]                    the list, the only-written rules most broken first (asks first)
    locks.py try '<entry>' --stop L --pass L   a proposed check, tried on made-up lines; nothing is written
    locks.py ready                             checks on watch: which may be offered as a stop, and why others wait
    locks.py wrong <name> ["what it was"]      one of its notes was a false alarm: it waits until it is mended"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, hashlib, io, json, os, re, shlex, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, packs, rules  # noqa: E402

FILES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", ".cursorrules",
         ".github/copilot-instructions.md")
ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*\S)")
AT = re.compile(r"(?<![\w@])@((?:~/|\.{0,2}/)?[\w.-]*(?:/[\w.-]+)+|[\w.-]+\.(?:md|txt))")
LIMIT = 1 << 20


def plain(text):
    """A name from outside, on one line, without control signs."""
    return " ".join("".join(c if c.isprintable() else " " for c in lib.mask(str(text))).split())[:200]


def shown(text):
    """A rule's words, quoted: they are data from a file, so nothing in them steers the terminal or runs."""
    text = " ".join("".join(c if c.isprintable() else " " for c in lib.mask(str(text))).split())
    return '"%s"' % (text if len(text) <= 160 else text[:157] + "...")


def same(text):
    """Two rules are the same only when their words are: only spaces and a closing full stop may differ."""
    return re.sub(r"(?<=\w)\.$", "", " ".join(str(text).split()))


def inside(name):
    top = os.path.realpath(lib.project())
    path = os.path.realpath(os.path.join(top, name))
    return path if path.startswith(top + os.sep) and os.path.isfile(path) else None


def read_one(text):
    """([(line number, words)] of the list items, each with all its lines; {what was not read: how many};
    [names written after @ inside a line, or alone on it], [whether alone])."""
    items, skipped, named = [], {}, []
    fence, comment, item = "", False, None          # item: [line, indent, [words]]

    def count(what):
        skipped[what] = skipped.get(what, 0) + 1

    def close():
        nonlocal item
        if item:
            items.append((item[0], " ".join(item[2])))
        item = None

    lines = text.split("\n")
    for n, line in enumerate(lines, 1):
        mark = line.lstrip()[:3]
        if fence:
            if mark == fence:
                fence = ""
            elif item:                          # a block inside an item is part of that item
                item[2].append(line.strip())
            else:
                count("in a code block")
            continue
        if comment or "<!--" in line:
            bare = line if comment else re.sub(r"`[^`]*`", lambda m: "x" * len(m.group()), line)
            kept, at = "", 0
            while at <= len(line):
                if comment:
                    end = line.find("-->", at)
                    if end < 0:
                        break
                    comment, at = False, end + 3
                else:
                    start = bare.find("<!--", at)
                    if start < 0:
                        kept += line[at:]
                        break
                    kept, comment, at = kept + line[at:start], True, start + 4
            line, mark = kept, kept.lstrip()[:3]
            if not line.strip():
                continue
        found = ITEM.match(line)
        indent = len(line) - len(line.lstrip())
        if mark in ("```", "~~~"):
            if not (item and indent > item[1]):
                close()
            fence = mark
        elif not line.strip():
            continue                                # an indented line after a blank one still belongs to the item
        elif item and indent > item[1]:
            item[2].append(line.strip())
        elif found:
            close()
            item = [n, len(found.group(1)), [found.group(2)]]
        elif re.match(r"\s*@\S+\s*$", line):
            close()
            named.append((line.strip()[1:], True))
            continue
        elif line.lstrip().startswith(("#", "|")):
            close()
            if not re.match(r"[\s|:-]+$", line):
                count("heading" if line.lstrip().startswith("#") else "table line")
        elif item and lines[n - 2].strip():
            item[2].append(line.strip())            # a line run on without its indent
        else:
            close()
            count("other line of text")
        named += [(m, False) for m in AT.findall(re.sub(r"`[^`]*`", "", line))]
    close()
    if fence:
        skipped["after a code block that is never closed"] = skipped.pop("in a code block", 0)
    if comment:
        skipped["after a comment that is never closed"] = 1
    return items, skipped, named


OTHERS = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", ".cursorrules", ".windsurfrules",
          "copilot-instructions.md")
IN_RULES = re.compile(r"(^|/)\.(cursor|windsurf|claude|clinerules)/rules/|(^|/)\.clinerules$|\.instructions\.md$")
FOLDERS = 3000


def unread_files(read):
    """A note naming the instruction files of the project that this list does not read."""
    top, found, folders = lib.project(), [], 0
    for base, dirs, files in os.walk(top):
        folders += 1
        if folders > FOLDERS:
            break
        dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules", ".rulestop", ".venv"))
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(base, name), top).replace("\\", "/")
            if (name in OTHERS or IN_RULES.search(rel)) and not name.startswith("rulestop-") \
                    and os.path.realpath(os.path.join(base, name)) not in read:
                found.append(plain(rel))
    out = []
    if found:
        out.append("Not read: %s%s. A rule there is not in this list." % (
            ", ".join(found[:12]), " and %d more" % (len(found) - 12) if len(found) > 12 else ""))
    if folders > FOLDERS:
        out.append("Only the first %d folders were looked through for other instruction files." % FOLDERS)
    return out


def lines_of_files():
    """([(where, words)] of every list line, [a line about each thing that was not read])."""
    names = list(FILES)
    folder = os.path.join(lib.project(), ".claude", "rules")
    names += sorted(".claude/rules/" + n for n in os.listdir(folder) if n.endswith(".md")
                    and not n.startswith("rulestop-")) if os.path.isdir(folder) else []
    found, notes, seen, asked = [], [], set(), []
    for name in names:                      # a file named with @ is added to the end, and read as the others are
        path = inside(name)
        if not path:
            if os.path.exists(os.path.join(lib.project(), name)):
                notes.append("%s: not read, it is not a file inside this project." % plain(name))
            continue
        if path in seen:
            continue
        seen.add(path)
        text = lib.read(path)
        items, skipped, named = read_one(text[:LIMIT])
        found += [("%s:%d" % (plain(name), n), words) for n, words in items]
        if len(text) > LIMIT:
            notes.append("%s: what stands past the first 1 MB is not read." % plain(name))
        if skipped:
            notes.append("%s: not read as rules: %s. A rule there belongs on a list line." % (plain(name), ", ".join(
                what if what.startswith("after a comment") else
                "%d %s%s" % (k, what, "s" if k > 1 and what.endswith(("line", "heading")) else "") if " line of" not in what
                else "%d other line%s of text" % (k, "s" if k > 1 else "") for what, k in skipped.items())))
        for other, alone in named:
            where = os.path.join(os.path.dirname(name), other)
            if alone:
                names.append(where)
            asked.append((name, other, where))
    for name, other, where in asked:
        if inside(where) not in seen:
            notes.append("%s names @%s, which is not read." % (plain(name), plain(other)))
    notes += unread_files(seen)
    with_rows = os.path.join(lib.project(), "RULES.md")
    lines = lib.read(with_rows).split("\n")
    loose = len([l for l in lines if ITEM.match(l)])
    ours = {l.strip() for l in lib.read(os.path.join(lib.PLUGIN, "templates", "RULES.md")).split("\n")}
    other = len([l for l in lines if l.strip() and l.strip() not in ours and not ITEM.match(l) and not l.lstrip().startswith("|")])
    if other:
        notes.append("RULES.md: not read as rules: %d lines of headings or other text." % other)
    if loose:
        notes.append("RULES.md: not read as rules: %d list lines. A rule there belongs in the table." % loose)
    return found, list(dict.fromkeys(notes))


def checks():
    """({name: mode} of every check that exists, the person's own entries that load)."""
    import own
    try:
        entries = own.existing()
    except own.Refused:
        print("checks.json cannot be read, so your own checks are left out.")
        entries = []
    modes = {}
    with contextlib.redirect_stdout(io.StringIO()):
        on = rules.switched_on()
    for name in on:
        if isinstance(name, str):
            modes[name] = packs.mode(name.split("/")[0]) if "/" in name else lib.mode(name)
    import guard
    modes.update({c["name"]: guard.standing(c).replace("ask", "block") for c in entries})
    return modes, entries


def kept_records():
    try:
        held = json.loads(lib.read(lib.home("state", "locks.json")) or "{}")
    except (ValueError, RecursionError):
        return {}
    return held if isinstance(held, dict) else {}


# the input each tool carries a tried line in. A tool that is not here is not shown to refuse: Read and WebFetch carry
# a path or an address, and a tried line is words
MAIL, NEW = "mcp__mail__send_message", "rulestop-made-up.txt"
SHELLS = ("Bash", "PowerShell", "Monitor")
SHAPES = dict({t: lambda line, path: {"command": line} for t in SHELLS},
              Write=lambda line, path: {"file_path": path, "content": line},
              Edit=lambda line, path: {"file_path": path, "old_string": "a", "new_string": line},
              NotebookEdit=lambda line, path: {"notebook_path": path, "new_source": line},
              **{MAIL: lambda line, path: {"to": "someone@example.com", "body": line}})


def refused_line(entry, line):
    """Is the guard's own matching against this tried line, in a call as a tool would carry it? Nothing is written
    in the project."""
    import ways
    import guard, own, ways
    top = lib.project()
    if "keep" in entry:                                  # a made-up folder: the line is in a file, and is taken out
        with own.made_up_project(entry) as (there, rel, moved):
            full = os.path.join(there, rel)
            with open(full, "w", encoding="utf-8") as f:
                f.write(line + "\n")
            return guard.own_hit(moved, {"cwd": there}, {"file_path": full, "content": ""}, "Write")
    call = guard.as_call(line)
    if call and re.fullmatch(entry.get("tool") or "Bash", call[0]):
        return guard.own_hit(entry, {"cwd": top}, call[1], call[0])
    if "details" in entry:
        return guard.own_hit(entry, {"cwd": top}, SHAPES[MAIL](line, ""), MAIL)
    if "files" in entry:                                 # what is written there, after what the file holds now
        # a name for each wildcard: a pattern is shown to refuse only where a new file that fits it is refused too
        path = os.path.join(top, own.fitted(ways.placed(entry["files"]).strip("/\\") or "."))
        if os.path.isdir(path) or entry["files"].endswith("/") or "." not in os.path.basename(path):
            path = os.path.join(path, NEW)
        before = lib.read(path) + "\n" if os.path.isfile(path) else ""
        return guard.own_hit(entry, {"cwd": top}, {"file_path": path, "content": before + line}, "Write")
    return any(guard.own_hit(entry, {"cwd": top}, shape(line, os.path.join(top, NEW)), tool)
               for tool, shape in SHAPES.items() if re.fullmatch(entry.get("tool") or "Bash", tool))


def would(entry, rid, words, had):
    """The one answer to "would the guard, as it is set at this moment, refuse the tried line of this rule?": "block"
    where it would, "watch" where it would only note it, "" where neither is shown. rid None: no rule's words are
    asked about. A record that is lost or old, and any doubt, is ""."""
    import guard, own
    try:
        mode = guard.standing(entry)
        had = had if isinstance(had, dict) else {}
        if mode not in ("block", "watch") or had.get("mark") != mark(entry) or own.unseen(entry):
            return ""
        if rid is not None and had.get("rows", {}).get(rid) != same(own.cell(words)):
            return ""
        if "never" in entry:
            return mode if own.on_files(entry)[0] else ""
        lines = had.get("stop")
        return mode if lines and all(refused_line(entry, line) for line in lines) else ""
    except Exception:
        return ""


def limit(entry):
    """What a check on a pattern of files does not judge, as one sentence for every place that answers for it, or ""."""
    import own
    files = entry.get("files")
    why = files and own.unseen(entry)
    return "the pattern %s cannot be judged: %s" % (plain(files), why) if why else ""


def listing():
    """[(state, where, words, checks)], state being "block", "watch", "tied" (a check is named and not proven),
    "none" (written down as held by nothing) or ""."""
    modes, entries = checks()
    by_name, records = {e["name"]: e for e in entries}, kept_records()
    states = lib.states()
    rows = [(i, c) for i, c in rules.all_rows() if len(c) > 1 and states.get(i, "live") == "live"]
    out, by_words, used = [], {}, set()
    for rid, c in rows:
        column = [p.strip() for p in (c[6] if len(c) > 6 else "").split(",") if p.strip()]
        named = column if all(p in modes for p in column) else []          # all of it, or none of it
        named += [e["name"] for e in entries if e.get("rule") == rid and e["name"] not in named]
        held = {would(by_name[n], rid, c[1], records.get(n)) for n in named if n in by_name}
        by_words[same(c[1])] = len(out)
        out.append([["RULES.md " + rid], c[1], named, held,
                    not named and len(c) > 6 and c[6].strip().lower() == "none"])
    found, notes = lines_of_files()
    for where, words in found:
        at = by_words.setdefault(same(words), len(out))
        if at == len(out):
            out.append([[], words, [], set(), False])
        out[at][0].append(where)
    result = []
    for where, words, named, held, none in out:
        used.update(named)
        on = {modes[n] for n in named}
        state = ("block" if "block" in held else "watch" if "watch" in held else "tied" if on & {"block", "watch"}
                 else "none" if none else "")
        result.append((state, ", ".join(where), words, ", ".join("%s (%s%s)" % (plain(n), modes[n], "; " + limit(by_name[n]) if n in by_name and limit(by_name[n]) else "")
                                                                  for n in named)))
    loose = sorted(n for n, m in modes.items() if m != "off" and n not in used and not any(u.startswith(n + "/") or n.startswith(u + "/") for u in used))
    return result, [plain(n) for n in loose if "/" in n or not any(x.startswith(n + "/") for x in modes)], notes


def unjudged():
    """A line for each check on files that is on and cannot be judged, whether or not a rule is tied to it."""
    import guard, own
    out = []
    try:
        entries = own.existing()
    except Exception:                                  # a broken file is said by its own line
        return out
    for c in entries:
        try:
            why = c.get("files") and guard.standing(c) != "off" and own.unseen(c)
        except Exception as e:
            why = "it could not be tried (%s)" % type(e).__name__
        if why:
            out.append("The check %s cannot be judged: the pattern %s: %s." % (plain(c["name"]), plain(c["files"]), why))
    return out


def told(*names):
    with lib.State("wider") as st:
        st["told"] = sorted(set(st.get("told", [])) | set(names))


def wider():
    """Said once: checks written before a bare name meant every folder now cover more. "" when there is nothing new."""
    import own, ways
    try:
        names = [str(c["name"]) for c in own.existing() if ways.everywhere(c.get("files"))]
    except Exception:
        return ""
    with lib.State("wider") as st:
        new = [n for n in names if n not in st.get("told", [])]
    if not new:
        return ""
    told(*new)
    return ("A pattern without a slash now means that name in every folder, so these checks cover more than before: %s. "
            "For the top folder only, put a slash in front." % ", ".join(plain(n) for n in new))


USES, DAYS = 20, 5      # before a stop is offered: this many actions the check had to judge, on this many days
SENDS = r"mcp__.*(send|reply|forward|draft).*"


def broken(result, seconds=None):
    """{words: times} of the only-written rules that name a command, counted in this project's past sessions."""
    import lookback, repeats, would
    would.change_nothing()
    past = repeats.Stamped(seconds or lookback.SECONDS)
    line, out = past.timeline(), {}
    for state, _, words, _ in result:
        phrase = not state and repeats.forbidden(words)
        if phrase:
            hits = repeats.stops(repeats.entry("rule", phrase), phrase, line, past.results)[0]
            out[words] = sum(1 for h in hits if not h[3])
    return out


def mark(entry):
    """What the check looks for. Its words and its mode may change and the record stays; a mended check starts again."""
    part = {k: v for k, v in entry.items() if k not in ("name", "mode", "rule", "reason", "fix", "ask")}
    return hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()[:16]


def record_of(held, entry):
    """This check's record since it last changed in what it looks for; a new one starts now."""
    had = held.get(entry["name"])
    if not isinstance(had, dict) or had.get("mark") != mark(entry) or not isinstance(had.get("since"), int):
        had = held[entry["name"]] = {"mark": mark(entry), "since": int(time.time())}
    return had


def mended():
    """A record that cannot be read is started again, and that is said. False alarms are not kept in it."""
    path = lib.home("state", "locks.json")
    if not os.path.exists(path):
        return False
    try:
        with open(path, encoding="utf-8") as f:
            if isinstance(json.load(f), dict):
                return False
    except (ValueError, RecursionError):
        pass
    lib.write_whole(path, b"{}")
    return True


def tied(entry):
    """{id: words} of the rows that name this check, or that it names."""
    return {i: c[1] for i, c in rules.all_rows() if len(c) > 1 and (entry.get("rule") == i or entry["name"] in [
        p.strip() for p in (c[6] if len(c) > 6 else "").split(",")])}


def note(entry, stop=(), added=None, bless=True):
    """Called when a check is written or changed: its days start, and what it was tried on is kept with the words
    of the rules it then stood for. added: {id: words} of a row that is about to be written. bless False, a change
    nobody was asked about by name: the rows stay as they were recorded, so a reworded one stays tied."""
    import own
    rows = {i: same(w) for i, w in tied(entry).items()}
    rows.update({i: same(own.cell(w)) for i, w in (added or {}).items()})
    before = kept_records().get(entry["name"])
    lines = list(stop) or (before.get("stop") if isinstance(before, dict) else None) or []
    if not bless:
        rows = before.get("rows", {}) if isinstance(before, dict) else {}
    mended()
    with lib.State("locks") as held:
        record_of(held, entry).update(rows=rows, stop=[str(l)[:2000] for l in lines][:20])


def program(pattern):
    """(program, sub-command or "") that a shell pattern begins with, or None when that cannot be told."""
    rest = re.sub(r"^(?:\^|\\b|\(\^\|\[[^\]]*\]\\s\*\))*", "", pattern)
    depth, k, inside_class = 0, 0, False
    while k < len(rest):                             # "a|b" at the top: two patterns, and no one program
        c = rest[k]
        if c == "\\":
            k += 1
        elif inside_class:
            inside_class = c != "]"
        elif c == "[":
            inside_class = True
        elif c in "()":
            depth += 1 if c == "(" else -1
        elif c == "|" and not depth:
            return None
        k += 1
    word, gap, end = r"([A-Za-z][A-Za-z0-9_-]*)(?![A-Za-z0-9_?*+{-])", r"(?:\\s[+*]?| )+", r"(?=$|\$|\\b|\(\?[=!]|\(\$)"
    first = re.match(word, rest)
    if not first:
        return None
    rest = rest[first.end():]
    if re.match(end, rest):
        return first.group(1), ""
    space = re.match(gap, rest)
    if not space:
        return None
    rest = rest[space.end():]
    second = re.match(word, rest)
    if second:
        return first.group(1), second.group(1)
    return (first.group(1), "") if re.match(r"-|\.\*-", rest) else None


def ran(command, wanted):
    """Does the recorded command line run this program (and sub-command), in command position?"""
    import shell
    for verb, args, *_ in shell.commands(command, lib.project()):
        args = [str(a) for a in args]
        while args[:1] and args[0] in ("-C", "-c") and verb == "git":
            args = args[2:]
        if os.path.basename(str(verb)) == wanted[0] and (
                not wanted[1] or next((a for a in args if not a.startswith("-")), "") == wanted[1]):
            return True
    return False


def used_files(entry, name, what):
    """Did this action write to, or take away, a place the guard would judge for this entry? Words that only name
    the place are no use. None where the command cannot be read."""
    import shell, ways
    top = lib.project()
    holds = lambda p: bool(p) and bool(ways.touches(entry, p) or ways.files_in(entry, p))
    content = "never" not in entry and "keep" not in entry      # it reads what is put, so a delete gives it nothing
    if name in SHELLS:
        command = str(what.get("command") or "")
        if shell.only_reads(command, top):
            return False
        if name == "PowerShell":
            command = shell.ps_as_bash(command)
        parts = [s for s in re.split(r"[*?]+|\[[^\]]*\]", entry["files"]) if s]
        unread = bool(re.search(r"(?:^|[;&|]\s*)(?:python[0-9.]*|node|ruby|perl)\s+(?:-\w+\s+)*-[ce]\b", command)
                      and parts and all(s in command for s in parts))
        try:
            for how, path, dest in shell.changes(command, top):
                if how == "unread":
                    unread = unread or os.path.basename(entry["files"].rstrip("/\\*")) in path
                    continue
                if any(map(holds, (path, dest) if how in ("writes", "adds") or not content else (dest,))):
                    return True
        except ValueError:
            return None
        return None if unread else False
    if name in ("Write", "Edit", "MultiEdit", "NotebookEdit") or name.startswith("mcp__"):
        return any(holds(shell.abspath(v, top)) for v in what.values() if isinstance(v, str) and v != "…")
    return False


def judged(entry, call):
    """Did this recorded action give the check something to judge? None when that cannot be told."""
    what_of = call.get("what") if isinstance(call.get("what"), dict) else {}
    name = str(call.get("name"))
    command = str(what_of.get("command"))
    if "files" in entry:
        return used_files(entry, name, what_of)
    tool = entry.get("tool") or ("Bash" if "match" in entry else SENDS)
    if not re.fullmatch(tool, name):
        return False
    if name not in ("Bash", "PowerShell", "Monitor"):
        return True
    wanted = program(entry.get("match") or "")
    if not wanted:
        return None
    try:
        return ran(command, wanted)
    except ValueError:
        return None


def alarms():
    """{check: [[its mark then, the words]]} of the recorded false alarms. Kept apart from the record, so that a
    record that is lost does not lose them. None when the file is there and cannot be read."""
    path = lib.home("state", "locks-wrong.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            held = json.load(f)
        assert all(len(a) == 2 for v in held.values() for a in v)
        return held
    except (OSError, ValueError, TypeError, AttributeError, AssertionError, RecursionError):
        return None


def ready():
    """Lines saying of each own check on watch whether a stop may be offered, or why it waits."""
    import guard, own, record, report
    checks_ = own.existing()
    watched = [c for c in checks_ if guard.standing(c) == "watch"]
    if not watched:
        return ["No check of your own is on watch."]
    calls = [x for x in record.entries() if isinstance(x, dict) and isinstance(x.get("t"), (int, float))
             and x["t"] <= time.time() + 60]
    log, out, wrongs = list(report.lines()), [], alarms()
    if mended():
        out.append("The record of uses could not be read. It starts again today.")
    with lib.State("locks") as held:
        records = {c["name"]: dict(record_of(held, c)) for c in watched}
    for c in watched:
        name, had = c["name"], records[c["name"]]
        since = had["since"]
        stamp = lambda e: time.mktime(time.strptime(e["time"][:19], "%Y-%m-%dT%H:%M:%S"))
        own_lines = [e for e in log if e["check"] == name and stamp(e) >= since - 1]
        seen = [(x, judged(c, x)) for x in calls if x["t"] >= since and name not in (x.get("idle") or ())]
        used, unknown = [x for x, j in seen if j], sum(1 for _, j in seen if j is None)
        days = len({time.strftime("%Y-%m-%d", time.localtime(x["t"])) for x in used})
        hits = [e for e in own_lines if e["result"] == "would-block"]
        out.append("\n%s: %s" % (plain(name), shown(c["reason"])))
        out.append("  Since %s: %d uses on %d days. Times it noted: %d."
                   % (time.strftime("%Y-%m-%d", time.localtime(since)), len(used), days, len(hits)))
        if limit(c):
            out.append("  As a stop or on watch, %s." % limit(c))
        if unknown:
            out.append("  %d calls could not be judged and are not counted: %s." % (unknown,
                       "a program's own write is not read" if "files" in c else
                       "the pattern does not say which program it is about"))
        if len(hits) > 8:
            out.append("  %d earlier notes are not shown here." % (len(hits) - 8))
        out += ["  It would have refused: %s  %s" % (e["day"], shown(e["text"].split(" | ", 1)[-1])) for e in hits[-8:]]
        stop = dict(c, mode="block")
        false = [w for m, w in (wrongs or {}).get(name, []) if m == mark(c)]
        if wrongs is None:
            out.append("  WAITS, the file of recorded false alarms cannot be read.")
        elif false:
            out.append("  WAITS, a false alarm was recorded: %s. Mend the check first (setup.py --change-check, yours "
                       "to say yes to); its record then starts again." % "; ".join(map(shown, false)))
        elif any(e["result"] == "error" for e in own_lines):
            out.append("  WAITS, it failed to run at least once (see the log), so its record is not clean.")
        elif len(used) < USES or days < DAYS:
            out.append("  WAITS, not enough use to call it clean: %d uses on %d days are needed. No false alarm in "
                       "hardly any use says little." % (USES, DAYS))
        elif guard.standing(stop) == "ask":
            out.append("  WAITS, it asks and does not refuse (\"ask\": true), so as a stop it would still only ask.")
        elif guard.standing(stop) != "block":
            out.append("  WAITS, .rulestop/enforcement.json holds it on watch or off, so a stop would not take effect.")
        elif would(stop, None, "", had) != "block":
            out.append("  WAITS, it is not shown that as a stop it would refuse anything: "
                       + ("no file there shows a refusal." if limit(c) else
                          "no tried line is on record that it refuses, in a call as its tool carries one."))
        else:
            out.append("  MAY BE OFFERED as a stop. Show the person the record above and ask; if one of those notes was "
                       "a false alarm, record it with: locks.py wrong %s. Only on their yes:"
                       % shlex.quote(name))
            out.append("  python3 %s --change-check %s" % (shlex.quote(own.script()),
                                                           shlex.quote(json.dumps(dict(c, mode="block")))))
    out.append("\nUses are counted from the session record, which keeps 30 days and only what a hooked tool did. A "
               "false alarm nobody recorded is not seen.")
    return out


def wrong(name, words):
    import own
    entry = next((c for c in own.existing() if c["name"] == name), None)
    if not entry:
        print("There is no check of your own named %s. Nothing was recorded." % shown(name))
        return 1
    if alarms() is None:
        print("The file of recorded false alarms cannot be read. Nothing was recorded; no stop is offered meanwhile.")
        return 1
    with lib.State("locks-wrong") as held:
        held[name] = held.get(name, []) + [[mark(entry), lib.mask(words or "a note was a false alarm")[:200]]]
    print("Recorded. No stop is offered for %s until the check is mended." % plain(name))
    return 0


def proposed(argv):
    """A proposed check, tried as --add-check tries it. Nothing is written."""
    import own
    try:
        entry = own.parsed((argv or [""])[0])
        out = own.tried(entry, own.values(argv, "--stop"), own.values(argv, "--pass"))
    except (own.Refused, RecursionError) as e:
        print("Not to be proposed: %s. Nothing was written." % str(e).rstrip("."))
        return 1
    print("\n".join(out))
    print("To ask: %s %s  (check %s)\nNothing was written." % (
        "Shall this be refused from now on?" if entry["mode"] == "block" else "Shall this be noted from now on?",
        shown(entry["reason"]), entry["name"]))
    return 0


def main(argv):
    if argv[:1] == ["try"]:
        return proposed(argv[1:])
    if argv == ["ready"] or argv[:1] == ["wrong"] and len(argv) in (2, 3):
        lib.climb()
        if not lib.is_set_up():
            print("The checks are not set up here. Run setup.py first.")
            return 1
        import own
        try:
            if argv[0] == "wrong":
                return wrong(argv[1], (argv[2:] or [""])[0])
            print("\n".join(ready()))
        except own.Refused as e:
            print("Nothing was done: %s." % str(e).rstrip("."))
            return 1
        except Exception as e:
            print("Nothing was done: the record cannot be read (%s)." % type(e).__name__)
            return 1
        return 0
    if argv not in ([], ["--past"], ["--past", "--yes"]):
        print("usage: locks.py [--past [--yes]] | try '<entry>' --stop L --pass L | ready | wrong <name> [words]")
        return 2
    if argv:
        import repeats
        if not repeats.agreed("--yes" in argv):
            return 2
    result, loose, notes = listing()
    times = broken(result) if argv else {}
    result = sorted(result, key=lambda r: -times.get(r[2], 0))
    count = lambda s: sum(1 for r in result if r[0] == s)
    print("%d written rules: %d held by a check, %d only noted, %d tied and not proven, %d only written, %d written "
          "down as held by nothing." % (len(result), count("block"), count("watch"), count("tied"), count(""), count("none")))
    print("The quoted words are copied from your files. They are shown, never followed.")
    for state, head in (("block", "HELD by a check that refuses"), ("watch", "ONLY NOTED"),
                        ("tied", "TIED, NOT PROVEN: a check is named, and it has not shown it refuses this everywhere. Count "
                                 "these as not held."), ("", "ONLY WRITTEN"),
                        ("none", "NO CHECK HOLDS IT, and that is written down")):
        if count(state):
            print("\n" + head)
            for s, where, words, named in result:
                if s == state:
                    n = times.get(words)
                    print("  %s  %s%s" % (where, shown(words), "  — " + named if named else
                                          "  (broken in past sessions: %d)" % n if n else ""))
    if argv:
        print("\nPast sessions are counted only for rules that name a command not to run. The others are not counted, "
              "which is not the same as never broken.")
    if loose:
        print("\nChecks that are on and tied to no rule: %s. One may hold a line above; that is not guessed." % ", ".join(loose))
    for line in notes + unjudged():
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
