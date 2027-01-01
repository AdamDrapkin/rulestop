#!/usr/bin/env python3
"""Which of your agents start heavy, and a lighter version to say yes to. Read from this project's session records.

  light.py                    for each kind of agent: its first call, what it may use, what it used; changes nothing
  light.py apply NAME [--yes]   give that agent's own file the shorter list of tools
  light.py add NAME [--yes]     write an agent file for work a general helper keeps being started for
  light.py undo NAME [--yes]    put back what apply or add changed
"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, fnmatch, json, os, re, secrets, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import behind
import lib, team, usage  # noqa: E402

ENOUGH = 5
GENERAL = ("general-purpose", "claude", "")


# ---------- reading the records (part A) ----------
# A run is a dict: {kind: str, session: str, helper: str, first: int (tokens sent in the first answer) or None,
#                   time: datetime, used: set of tool names, order: str, description: str}
def read_runs():
    """[run] of every helper of Claude Code in this project's records."""
    paths = {}
    for session, helper, path in usage.files(usage.folders()):
        if helper:
            paths.setdefault((session, helper), []).append(path)
    runs = []
    for (session, helper), found in paths.items():
        earliest, used = None, set()
        for path in found:
            for _, t, _, c in usage.messages(path):
                size = c["input"] + c["cache_write"] + c["cache_read"]
                if size and (not earliest or (t, -size) < (earliest[0], -earliest[1])):
                    earliest = (t, size)
            used |= _used(path)
        if not earliest and not used:
            continue
        kind, description = _meta(found)
        runs.append({"kind": kind, "session": session, "helper": helper, "first": earliest[1] if earliest else None,
                     "time": earliest[0] if earliest else _time(found), "used": used, "order": usage.order(found[0]),
                     "description": description})
    return runs


def _meta(found):
    """(kind, description) of a run, from whichever of its records has them said beside it."""
    for path in found:
        try:
            meta = json.loads(lib.read(path[:-6] + ".meta.json"))
            kind, description = str(meta.get("agentType") or ""), str(meta.get("description") or "")
        except (ValueError, AttributeError):
            continue
        if kind:
            return kind, description
    return "", ""


def _time(found):
    """The earliest time the records of a run name; the earliest of all when they name none."""
    times = [usage.when(o.get("timestamp")) for path in found for o in _lines(path, '"timestamp"')]
    return min(filter(None, times), default=datetime.datetime.min.replace(tzinfo=datetime.timezone.utc))


def _used(path):
    """The names of the tools one record shows called."""
    names = set()
    for o in _lines(path, '"tool_use"'):
        try:
            if o.get("type") == "assistant":
                names |= {c["name"] for c in o["message"]["content"]
                          if isinstance(c, dict) and c.get("type") == "tool_use" and isinstance(c.get("name"), str)}
        except (KeyError, TypeError, AttributeError):
            continue
    return names


def _lines(path, holding):
    """What each line of a record that holds the word says; broken lines are passed over."""
    for line in lib.read(path).split("\n"):
        if holding in line:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if isinstance(o, dict):
                yield o


def agent_file(kind):
    """(path, what team.agent says of it) for the project's own file of that name; else None."""
    for path, has, _ in team.there():
        if has and has["name"] == kind:
            return path, has
    return None


def _covers(entry, used):
    """Whether an entry of a file's list stands for a tool that was called."""
    base = entry.split("(")[0].strip()
    if "*" in base:                                # a pattern of names
        return any(fnmatch.fnmatchcase(u, base) for u in used)
    if base in ("Task", "Agent"):
        return bool(used & {"Task", "Agent"})
    if base.startswith("mcp__"):                   # a whole server may be named
        return any(u == base or u.startswith(base + "__") for u in used)
    return base in used


def _entry(entry):
    """An entry of a file's list without the note or the quotes written around it."""
    return re.sub(r"(^[^(#]*|\))\s+#.*$", r"\1", entry).strip().strip("\"'`")


def _listed(has):
    """The entries of a file's list; none when it allows every tool."""
    listed = [_entry(e) for e in has["tools"]]
    return [] if "*" in listed else listed         # "*": every tool, whatever else stands beside it


def _never(has, used):
    """The line naming what a file allows and no run on record called."""
    listed = _listed(has)
    if not listed:
        return "  never used: cannot be named, its file allows every tool"
    return "  never used: %s" % (_plain(", ".join(e for e in listed if not _covers(e, used))) or "none")


def _may(has):
    return _plain(", ".join(has["tools"]) or "every tool (its file names none)")


def proposal(kind, runs):
    """None, or {"tools": [shorter list], "rare": [tools used in only one run], "runs": how many were looked at}."""
    mine = [r for r in runs if r["kind"] == kind]
    found = agent_file(kind) if len(mine) >= ENOUGH else None
    if not found:
        return None
    used, listed = set().union(*(r["used"] for r in mine)), _listed(found[1])
    if listed:                                     # only ever fewer of what the file already allows
        tools = [e for e in listed if _covers(e, used) or e.split("(")[0].strip() == "Read"]
        if not tools or len(tools) >= len(listed):      # an empty list would mean every tool
            return None
    else:
        tools = sorted(used | {"Read"})
    rare = sorted(u for u in used if sum(u in r["used"] for r in mine) == 1)
    return {"tools": tools, "rare": rare, "runs": len(mine)}


def _plain(text):
    """A name from a record or a file, safe to print."""
    return "".join(c if c.isprintable() else "?" for c in text)


def _count(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def _size(tokens):
    return "not recorded" if tokens is None else format(tokens, ",")


def _median(runs):
    """The middle first call of the runs that say their size; None when none does."""
    sizes = [r["first"] for r in runs if r["first"] is not None]
    return int(statistics.median(sizes)) if sizes else None


def _not_run(runs):
    """The lines about the project's own agents that no run on record is of."""
    seen, out = {r["kind"] for r in runs}, []
    for _, has, _ in team.there():
        if has and has["name"] not in seen:
            seen.add(has["name"])
            out += ["", "%s: no run on record" % _plain(has["name"]), "  may use: %s" % _may(has), _never(has, set())]
    return out


def report(runs):
    """The lines of the plain command."""
    if not runs:
        return ["No record of a helper of Claude Code was found for this project."] + _not_run(runs)
    kinds = {}
    for r in runs:
        kinds.setdefault(r["kind"], []).append(r)
    out = ["Kinds of agent in this project's records, heaviest first call first (in tokens)."]
    for kind, mine in sorted(kinds.items(), key=lambda k: (-(_median(k[1]) or 0), k[0])):
        name, found = _plain(kind) or "not named", agent_file(kind)
        used = {}
        for r in mine:
            for tool in r["used"]:
                used[tool] = used.get(tool, 0) + 1
        out += ["", "%s: %s" % (name, _count(len(mine), "run")),
                "  first call, the middle value: %s" % _size(_median(mine)),
                "  may use: %s" % (_may(found[1]) if found else "not known here"),
                "  used: %s" % (", ".join("%s in %d" % (_plain(t), n) for t, n in
                                          sorted(used.items(), key=lambda u: (-u[1], u[0]))) or "no tool")]
        if found:
            out.append(_never(found[1], set(used)))
        else:
            out.append("  This project has no file for it (it may be in the user folder, a plugin or built in), "
                       "so no shorter list is proposed.")
        if len(mine) < ENOUGH:
            out.append("  %s: too few to say." % _count(len(mine), "run"))
            continue
        offer = proposal(kind, runs)
        if not offer:
            if found:
                out.append("  No shorter list is proposed.")
            continue
        out += ["  A shorter list: %s" % _plain(", ".join(offer["tools"])),
                "  A tool used rarely may be missing afterwards. Used in only one run: %s."
                % (_plain(", ".join(offer["rare"])) or "none"),
                "  Runs looked at: %d." % offer["runs"]]
        if team.SEAL.search(found[1]["text"].replace("\r\n", "\n")):
            out.append("  Nothing was changed. This file is written from TEAM.md: change the Tools in its row there.")
        else:
            out.append("  Nothing was changed. To take it (that prints the line that puts it back): %s"
                       % behind.line("light.py", "apply", name, nr=_nr(name)))
    return out + _not_run(runs)


def codex_report():
    """The lines about Codex and the other tools."""
    sessions, sizes, names = set(), {}, set()
    for path, head in usage.rollouts():
        session = str(head.get("id") or path)
        sessions.add(session)
        for _, t, _, c in usage.codex_messages(path):
            size = c["input"] + c["cache_write"] + c["cache_read"]
            if size and (session not in sizes or t < sizes[session][0]):
                sizes[session] = (t, size)
        for o in _lines(path, "_call"):
            p = o.get("payload")
            if isinstance(p, dict) and p.get("type") in ("function_call", "custom_tool_call") and isinstance(p.get("name"), str):
                names.add(p["name"])
    if sessions:
        out = ["", "Codex: %s. First call, the middle value: %s." %
               (_count(len(sessions), "session"), _size(_median([{"first": s} for _, s in sizes.values()]))),
               "  Tools called: %s." % (_plain(", ".join(sorted(names))) or "none"),
               "  Which kind of agent ran and which tools it was offered are not recorded there as far as this "
               "program reads, so nothing is proposed."]
    else:
        out = ["", "Codex: No Codex records of this project were found."]
    return out + ["Records of %s are not read." % usage.NOT_COUNTED]


# ---------- changing, taking back, repeated work, before and after (part B) ----------
def _agents():
    return os.path.join(lib.project(), ".claude", "agents")


def _inside(path):
    """The path lies in the project's .claude/agents, and no link leads it out of the project."""
    return os.path.abspath(path).startswith(_agents() + os.sep) and \
        os.path.realpath(path).startswith(lib.project() + os.sep)


def _records():
    path = lib.home("light.json")
    if not os.path.lexists(path):
        return []
    try:
        found = json.loads(team.text_of(path))
    except ValueError:
        found = None
    if not isinstance(found, list) or not all(isinstance(r, dict) for r in found):
        raise team.Wrong("%s cannot be read; it was left as it is" % team.short(path))
    return found


def _keep(records):
    lib.write_whole(lib.home("light.json"), json.dumps(records, indent=1) + "\n")
    _ignore()


def _ignore():
    """Git ignores the record, which holds words from the latest order. Other lines are left as they are."""
    path = lib.home(".gitignore")
    try:
        with open(path, "rb") as f:
            was = f.read()
    except FileNotFoundError:
        was = b""
    if b"light.json" not in was.split():
        lib.write_whole(path, was + (b"\n" if was and not was.endswith(b"\n") else b"") + b"light.json\n")


def _words(run):
    """What the work was, without paths, numbers and quoted words."""
    text = run["description"].strip() or (run["order"].strip().splitlines() or [""])[0]
    text = re.sub(r'"[^"]*"|`[^`]*`|\u201c[^\u201d]*\u201d|(?<!\w)\'[^\']*\'(?!\w)', " ", text.lower())
    text = re.sub(r"\S*[/\\]\S*|\S+\.[a-z][a-z0-9]{0,4}\b|\d+", " ", text)
    return " ".join(re.findall(r"[^\W_]+", text))


def repeated(runs):
    """[(name for a new agent, [runs])] for work a general helper was started for ENOUGH times or more."""
    groups = {}
    for run in runs:
        words = _words(run) if run["kind"] in GENERAL else ""
        if words:
            groups.setdefault(words, []).append(run)
    taken = set(GENERAL)
    for path, has, _ in team.there():
        taken.add(os.path.splitext(os.path.basename(path))[0].lower())
        if has:
            taken.add(str(has["name"]).lower())
    added = {r.get("words") for r in _records() if r.get("what") == "add"
             and os.path.isfile(os.path.join(lib.project(), str(r.get("path"))))}
    out = []
    for words, group in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0])):
        if len(group) < ENOUGH or words in added:          # made already
            continue
        base = "-".join(re.findall(r"[a-z0-9]+", words)[:4])[:40].strip("-") or "helper"
        name, n = base, 1
        while name in taken:
            n += 1
            name = "%s-%d" % (base, n)
        taken.add(name)
        out.append((name, group))
    return out


def extra_report(runs):
    """The lines about repeated work, and about the first call before and after each change made."""
    out = []
    try:
        found, records = repeated(runs), _records()
    except team.Wrong as e:
        return ["", "Stopped: %s" % e]
    if found:
        out += ["", "Work a general helper was started for again and again:"]
        out += ["  %s: %d runs, first call %s tokens (median). light.py add %s shows the file it would write."
                % (name, len(group), _size(_median(group)), name) for name, group in found]
    if records:
        out += ["", "First call before and after each change:"]
        for r in records:
            try:
                when = datetime.datetime.fromisoformat(r["when"])
                since = [x for x in runs if x["kind"] == r["name"] and x["time"] > when]
                before = "  %s (%s): before %s" % (r["name"], r["what"], "not recorded" if r["first"] is None
                                                  else format(r["first"], ",") + " tokens")
            except (KeyError, TypeError, ValueError):
                out.append("  a record that cannot be read")
                continue
            if not since:
                out.append(before + ", no run since.")
                continue
            since = [x for x in since if x["first"] is not None]
            if len(since) < ENOUGH:
                out.append(before + ", %d run%s since, too few to say." % (len(since), "" if len(since) == 1 else "s"))
            else:
                out.append(before + ", since then %s (median of %d runs)." % (format(_median(since), ","), len(since)))
        out.append("These are the sizes the records hold, not a promise.")
    return out


def _with_tools(text, tools):
    """(the text with this list of tools and nothing else changed, the old lines, the new lines)"""
    lines = text.splitlines(True)
    bare = [l.rstrip("\r\n") for l in lines]
    close = next(i for i in range(1, len(bare)) if re.match(r"---[ \t]*$", bare[i]))
    at = [i for i in range(1, close) if re.match(r"tools[ \t]*:(\s|$)", bare[i])]
    if len(at) > 1:
        raise team.Wrong("its head has more than one tools line")
    end = "\r\n" if lines[0].endswith("\r\n") else "\n"
    if not at:
        new = ["tools: " + ", ".join(tools) + end]
        return "".join(lines[:close] + new + lines[close:]), ["(no tools line: every tool)"], new
    k = at[0]
    stop = k + 1
    while stop < close and (not bare[stop].strip() or bare[stop][0] in " \t" or bare[stop].startswith("- ")):
        stop += 1
    while not bare[stop - 1].strip():
        stop -= 1
    start, value = re.match(r"(tools[ \t]*:[ \t]*)(.*)$", bare[k]).groups()
    if " #" in value or value.startswith("#"):
        raise team.Wrong("its tools line has a note after it; change it by hand")
    if stop == k + 1:
        if value[:1] in ("|", ">", '"', "'", "{", "&"):
            raise team.Wrong("its tools are written in a form that is not changed here")
        joined = ", ".join(tools)
        if value.startswith("["):
            joined = "[%s]" % joined
        if start.endswith(":"):
            start += " "
        new = [start + joined + lines[k][len(bare[k]):]]
    else:
        items = [re.match(r"([ \t]*-[ \t]+)", bare[i]) for i in range(k + 1, stop)]
        if value or not all(items):
            raise team.Wrong("its tools are written in a form that is not changed here")
        new = [lines[k]] + [items[0].group(1) + t + end for t in tools]
    return "".join(lines[:k] + new + lines[stop:]), lines[k:stop], new


def _show(label, lines):
    print(label)
    for line in lines:
        print("  " + line.rstrip("\r\n"))


def _make(record, path):
    """The record first, so that no change is ever without its way back; then the file, checked."""
    records, before = _records(), record["before"]
    _keep(records + [record])
    try:
        lib.write_whole(path, record["after"])
        want = team.agent(record["after"])["tools"]
        if team.agent(team.text_of(path))["tools"] != want:
            raise team.Wrong("the file written does not read as meant")
    except (OSError, team.Wrong):
        if before is not None:
            lib.write_whole(path, before)
        elif os.path.isfile(path) and team.text_of(path) == record["after"]:
            os.remove(path)
        _keep(records)
        raise


def _record(name, what, path, before, after, runs):
    return {"name": name, "what": what, "path": team.short(path), "before": before, "after": after,
            "when": datetime.datetime.now(datetime.timezone.utc).isoformat(), "first": _median(runs), "runs": len(runs)}


def _no(why):
    print("%s Nothing was changed." % why)
    return 1


def apply(name, yes):
    runs = [r for r in read_runs() if r["kind"] == name]
    found = agent_file(name)
    if not found:
        return _no("There is no file for %s in .claude/agents/." % name)
    path = found[0]
    if not _inside(path):
        return _no("The file for %s is not in this project's .claude/agents/, or a link leads out of it." % name)
    text = team.text_of(path)
    if team.SEAL.search(text.replace("\r\n", "\n")):
        return _no("%s is made from TEAM.md: change Tools there and run team.py write." % team.short(path))
    plan = proposal(name, runs)
    if not plan:
        return _no("No shorter list for %s: %d run(s) on record, too few or nothing to take off." % (name, len(runs)))
    tools = list(plan["tools"])
    if not tools or not all(team.TOOL.fullmatch(t) and "\n" not in t for t in tools):
        return _no("The list proposed for %s cannot be written." % name)
    team.agent(text)              # a head that cannot be read is not touched
    after, old, new = _with_tools(text, tools)
    if after == text:
        return _no("%s already has this list." % team.short(path))
    print(team.short(path))
    _show("Old:", old)
    _show("New:", new)
    if plan["rare"]:
        print("Used in one run only: %s." % ", ".join(plan["rare"]))
    print("Note: a tool used rarely may be missing afterwards.")
    made = secrets.token_hex(4)
    print("Runs looked at: %d. To put it back: %s" % (plan["runs"], behind.line("light.py", "undo", name, nr=made)))
    if not team.agreed("Write this?", yes):
        return 1
    if not _inside(path) or team.text_of(path) != text:
        return _no("The file changed while you were asked.")
    _make(dict(_record(name, "apply", path, text, after, runs), mark=made), path)
    print("Wrote %s." % team.short(path))
    return 0


def add(name, yes):
    if not team.NAME.fullmatch(name):
        return _no("%s is not a name an agent can have." % name)
    path = os.path.join(_agents(), name + ".md")
    if os.path.lexists(path):
        return _no("Something is at %s already." % team.short(path))
    if not _inside(path):
        return _no(".claude/agents/ leads out of this project.")
    group = dict(repeated(read_runs())).get(name)
    if not group:
        return _no("No repeated work is named %s. light.py lists what there is." % name)
    latest = max(group, key=lambda r: r["time"])
    tools = sorted({t for r in group for t in r["used"] if team.TOOL.fullmatch(t) and "\n" not in t} | {"Read"})
    order = latest["order"].replace("\r\n", "\n").strip()[:1500]
    text = ("---\nname: %s\ndescription: %s\ntools: %s\n---\n\n"
            "This file was made from %d runs of a general helper. Read it and correct it before it is used.\n\n"
            "The words of the latest order:\n\n%s\n"
            % (name, team.quoted("For this repeated work: " + _words(latest)[:200]), ", ".join(tools), len(group), order))
    print("%s would hold:\n\n%s" % (team.short(path), text))
    made = secrets.token_hex(4)
    print("To remove it again: %s" % behind.line("light.py", "undo", name, nr=made))
    if not team.agreed("Write this file?", yes):
        return 1
    if os.path.lexists(path) or not _inside(path):
        return _no("Something came to %s while you were asked." % team.short(path))
    _make(dict(_record(name, "add", path, None, text, group), words=_words(latest), mark=made), path)
    print("Wrote %s. Tell your main agent to use it. A new session may be needed to see it (not checked here)."
          % team.short(path))
    return 0


def _nr(name):
    """The mark of the last change of this name on record, which is the backup a line names."""
    try:
        return next((r.get("mark") or r.get("when") for r in reversed(_records()) if r.get("name") == name), "0")
    except (team.Wrong, OSError):
        return "?"


def undo(name, yes):
    records = _records()
    at = next((i for i in reversed(range(len(records))) if records[i].get("name") == name), None)
    if at is None:
        return _no("There is no change of %s on record." % name)
    r = records[at]
    path, before = os.path.join(lib.project(), r["path"]), r["before"]
    if not _inside(path):
        return _no("%s is not in this project's .claude/agents/, or a link leads out of it." % r["path"])
    now = team.text_of(path) if os.path.isfile(path) else None
    if now != r["after"]:
        print("%s is not as this command left it, so it is left alone." % r["path"])
        if before is None:
            print("It was made by light.py add. Remove it by hand if you do not want it.")
        else:
            old = _with_tools(before, ["Read"])[1]
            _show("To put the tools back by hand, the old lines were:", old)
        return 1
    if before is None:
        print("%s was made by light.py add and would be removed." % r["path"])
    else:
        print("%s would be as it was before:" % r["path"])
        _show("Old lines:", _with_tools(before, ["Read"])[1])
    if not team.agreed("Put it back?", yes):
        return 1
    if not _inside(path) or team.text_of(path) != now:
        return _no("The file changed while you were asked.")
    if before is None:
        os.remove(path)
    else:
        lib.write_whole(path, before)
    _keep(records[:at] + records[at + 1:])
    print("Done.")
    return 0


# ---------- the command ----------
def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    argv, elsewhere = behind.only_here(argv, lib.project(), lambda rest: _nr(([a for a in rest if a != "--yes"] + ["", ""])[1]))
    if elsewhere:
        print(elsewhere)
        return 2
    yes, rest = "--yes" in argv, [a for a in argv if a != "--yes"]
    if not rest:
        runs = read_runs()
        print("\n".join(report(runs) + extra_report(runs) + codex_report()))
        return 0
    if len(rest) == 2 and rest[0] in ("apply", "add", "undo"):
        try:
            return {"apply": apply, "add": add, "undo": undo}[rest[0]](rest[1], yes)
        except team.Wrong as e:
            print("Stopped: %s" % e)
        except OSError as e:
            print(lib.not_written(e))
        return 1
    print("Not known: %s. Nothing was changed.\n\n%s" % (" ".join(argv), __doc__))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
