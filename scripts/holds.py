#!/usr/bin/env python3
"""What holds each written rule, in one word. The office, setup, the doctor and the report ask here and write none of
their own. HELD: a check that names this rule, set to refuse, seen to stop for it. NOTED: a check that only warns or was
never seen to stop. ONLY WORDS: everything else. With --json, the words for every row, for the office."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard, lib, packs, report, rules, stopped as above  # noqa: E402
from adapters import common  # noqa: E402

HELD, NOTED, WORDS = "HELD", "NOTED", "ONLY WORDS"


def off_here():
    """Why nothing is checked here now, or ""."""
    why = above.warning([None]) or lib.off_note()
    folder = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    said = {}
    for path in (os.path.join(folder, "settings.json"), os.path.join(lib.project(), ".claude", "settings.json"),
                 os.path.join(lib.project(), ".claude", "settings.local.json")):
        found = common.held_json(lib.read(path)).get("enabledPlugins")
        said.update(found if isinstance(found, dict) else {})
    if not why and any(k.split("@")[0] == "rulestop" and v is False for k, v in said.items()):
        why = "the Rulestop plugin is switched off in Claude Code's settings"
    return why


def stops():
    return [e for e in report.lines() if e["result"] in ("block", "asked") and isinstance(e["check"], str)
            and not re.search(r"could not run|ran out of time", "%s %s" % (e.get("why"), e["text"]))]    # a fault is no stop


# A group (the plugin's own guard) counts for a row only when the words are about what it looks at. "gate" asks a
# reason the agent writes itself, so it is never more than NOTED.
ABOUT = {"protect": r"\b(?:hook|rulestop|enforcement) *(?:files?|settings|config\w*)\b|\.rulestop\b"
                    r"|\bchecks\.json\b|\b(?:change|edit|disable|switch off|turn off|loosen)\w* (?:the |its |your )?(?:own )?(?:checks|hooks|guard)\b",
         "rules-rows": r"\bRULES\.md\b|\brules? rows?\b|\b(?:remove|delete|drop|erase)\w* (?:a |the |any )?(?:written )?rules?\b",
         "attachment": r"\battach", "figures": r"\b(?:figures?|numbers?)\b", "gate": r"\b(?:merg|push|deploy|publish|releas)"}
# for protect, the stop must also be of that kind: it stops secrets and unreadable commands too
STOPPED = {"protect": r"may not change what checks it|is the person's|holds what the checks take"}


def named(row, cells, entries, twice=False):
    """({check that names this rule and is on: its mode}, [packs named whole], {checks on for its words alone},
    [groups named that do not look at what the rule says])."""
    names = set(re.split(r"[\s,]+", cells[6] if len(cells) > 6 else "")) - {"", "none"}
    out, away = {}, []
    for c in entries:                   # a check tied to another rule holds only that one
        theirs = c.get("rule")
        if (c["name"] in names or c["name"] == row) and theirs in (None, "", row) or theirs == row and not twice:
            out[str(c["name"])] = guard.standing(c)         # the guard's own answer: every switch is in it
    whole = []
    for name in sorted(names - {str(c["name"]) for c in entries}):
        pack, _, check = name.partition("/")
        if name in ABOUT:
            if not re.search(ABOUT[name], cells[1], re.I):
                away.append(name)
                continue
            out[name] = lib.mode(name) if name != "gate" or lib.config().get("gate", ["merge"]) else "off"
        elif pack in packs.on() and not check:
            whole.append(pack)
        elif pack in packs.on() and check in packs.meta(pack)["checks"]:
            out[name] = packs.mode(pack)
    implied = {}
    if len(cells) > 1 and rules.KEEPS.search(cells[1]) and rules.archive_folders():
        implied["safety/archive-first"] = packs.mode("safety")
    return ({n: m for n, m in out.items() if m != "off"}, whole, {n: m for n, m in implied.items() if m != "off"}, away)


def refused(stop, name, cells, entries):
    """Whether this logged stop was made by this check as it is now, for this rule's words as they are now."""
    entry = next((c for c in entries if c["name"] == name), None)
    if entry and entry.get("as") and (entry["as"] != lib.check_print(entry)
                                      or entry.get("words") != lib.words_print(lib.tied_rows(entry))):
        return False                    # keepsame's stamp: the check or the words moved since a person tied them
    if stop["check"] != name or name in STOPPED and not re.search(STOPPED[name], "%s %s" % (stop.get("why"), stop["text"])):
        return False
    now = lib.tie_print(name, entries)
    return bool(now) and stop.get("print") == now           # a line without a print proves nothing about the words


def rows():
    """One answer for each live row of RULES.md, by line: two rows with one id are two answers."""
    try:
        entries = guard.load_checks()               # a file the guard cannot read runs no check of the person's
    except (ValueError, TypeError, AttributeError, re.error):
        entries = []
    log, off, out = stops(), off_here() or ("" if lib.is_set_up() else "not set up"), []
    states, found = lib.states(), []
    for n, line in enumerate(lib.read(os.path.join(lib.project(), "RULES.md")).split("\n"), 1):
        m = rules.ANY_ROW.match(line)
        if m and states.get(m.group(1), "live") == "live" and len(lib.cells(line)) > 1:
            found.append((n, m.group(1), lib.cells(line)))
    ids = [row for _, row, _ in found]
    for n, row, cells in found:
        twice = ids.count(row) > 1
        own, whole, implied, away = named(row, cells, entries, twice)
        did = [name for name, m in own.items() if m == "block" and name != "gate"
               and any(refused(e, name, cells, entries) for e in log)]
        word = WORDS if off or not (own or implied) else HELD if did else NOTED
        if off:
            note = "checks are off here"
        elif word == HELD:
            note = ", ".join(sorted(did))
        elif word == NOTED:
            note = ", ".join(c + ("" if m == "block" else ", only notes") for c, m in sorted({**own, **implied}.items()))
        elif away:
            note = "%s does not look at what this rule says" % ", ".join(away)
        else:
            note = "a pack is named, not a check: %s" % ", ".join(whole) if whole else ""
        if twice:
            note = "; ".join(filter(None, [note, "the id %s is used on %d rows" % (row, ids.count(row))]))
        import locks                                  # what a check on a pattern of files does not judge
        part = ["%s: %s" % (c["name"], locks.limit(c)) for c in entries if c["name"] in own and locks.limit(c)]
        out.append({"id": row, "line": n, "text": cells[1], "check": cells[6] if len(cells) > 6 else "",
                    "word": word, "note": "; ".join([note] + part if note else part)})
    return out


def every():
    """[(row id, rule's words, word, what to show beside it)] for each row of RULES.md."""
    return [(r["id"], r["text"], r["word"], r["note"]) for r in rows()]


TITLES = ((HELD, "a check that names the rule was seen to stop for it"),
          (NOTED, "a check only warns, or was never seen to stop"), (WORDS, "nothing checks them"))


def lines():
    """One line for each of the three words."""
    import locks
    found, out = every(), []
    for word, title in TITLES:
        some = ["%s (%s)" % (row, note) if note and word != WORDS else
                "%s: %s%s" % (row, lib.mask(text)[:80], " (%s)" % note if note else "") if word == WORDS else row
                for row, text, said, note in found if said == word]
        out.append("%s, %s (%d): %s" % (word, title, len(some), "; ".join(some) or "none"))
    loose = len(re.findall(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+\S", lib.read(os.path.join(lib.project(), "RULES.md"))))
    out[-1] += ", and %d lines in RULES.md that are not rows" % loose if loose else ""
    out += locks.unjudged()
    return out


def seen_run():
    """Whether a real call was recorded here."""
    last = []
    try:
        with open(lib.home("state", "checked.json"), encoding="utf-8") as f:
            last = [v[1] for v in json.load(f).values()]
    except (OSError, ValueError, TypeError, AttributeError, IndexError):
        pass
    return bool(last or stops())          # a refusal is a real call too


if __name__ == "__main__":
    lib.climb()
    if "--json" in sys.argv:
        print(json.dumps(rows()))
    else:
        print("\n".join(lines()))
# rulestop: whole
