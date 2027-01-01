#!/usr/bin/env python3
"""The rule table tools.
  seed                 give every rule in RULES.md with no state the state "live"
  build                write the live list to .rulestop/live-rules.md
  for WORD [WORD ...]  print the live rules that hold every word
  set ID STATE [--why TEXT]   change a rule's state; the history is kept
  check                find broken rows, repeated ids and states that contradict the table"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, io, json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, packs, screen  # noqa: E402
from backstop import later  # noqa: E402

# a row of any id, so that the person's own numbering is seen; and what reads like "keep it, do not delete it"
ANY_ROW = later(r"^\s*\|\s*([A-Za-z]{1,8}-\d+)\s*\|")
KEEPS = later(r"\barchiv(?:e|es|ed|ing)\b|\b(?:do not|don't|never)\s+(?:ever\s+)?(?:delete|remove|throw (?:away|out))\b"
                   r"|\b(?:not|never)\s+(?:be\s+)?(?:deleted|removed|thrown (?:away|out))\b"
                   r"|\bkeep\b[^.|]*\b(?:old|files?|notes?|copies|drafts?|records?|versions?|photos?|documents?|everything)\b", re.I)
NOT_FOLDERS = ("node_modules", "dist", "build", "venv", "__pycache__", "target", "vendor")


def all_rows():
    """[(id, cells)] of every live table row of RULES.md, whatever letters its id has."""
    s = lib.states()
    text = lib.read(os.path.join(lib.project(), "RULES.md"))
    return [(m.group(1), lib.cells(l)) for l in text.split("\n") for m in [ANY_ROW.match(l)] if m and s.get(m.group(1), "live") == "live"]


def archive_folders():
    return packs.settings("safety").get("archive_first") or [] if "safety" in packs.on() and packs.mode("safety") != "off" else []


def offer():
    """For rules that read like keeping old files while archive-first is off: what to ask the person, as lines."""
    if archive_folders():
        return []
    text = lib.read(os.path.join(lib.project(), "RULES.md"))
    rules = [(i, c[1]) for i, c in all_rows() if len(c) > 1 and KEEPS.search(c[1])]
    rules += [("A line", m.group(2)) for m in re.finditer(r"(?m)^\s*([-*+]|\d+[.)])\s+(.+)$", text) if KEEPS.search(m.group(2))]
    if not rules:
        return []
    said = " ".join(t for _, t in rules)
    named = re.search(r"\b([\w.-]*archive[\w.-]*)/", said, re.I)
    archive = named.group(1) if named else "archive"
    top = lib.project()
    folders = sorted(n for n in os.listdir(top) if os.path.isdir(os.path.join(top, n)) and not n.startswith(".")
                     and n not in NOT_FOLDERS and n != archive)
    meant = [n for n in folders if re.search(r"(?<![\w-])%s(?:/|\s+folder)" % re.escape(n), said)]
    folders = meant or folders or ["."]
    import behind
    return ["%s reads like a rule to keep old files: %s" % (rules[0][0], rules[0][1][:100]),
            "Safety's archive-first check is off. On, it refuses removing or emptying files in: %s. Old files go to %s/."
            % (", ".join(folders), archive),
            "It switches on only on the person's yes, with the folders they name (this also switches on the Safety pack):",
            "  " + behind.line("setup.py", "--archive-first", *folders, "--archive-to", archive)]


def switched_on():
    """Every check that is on, by the name it logs under."""
    out = [g for g in ("gate", "protect", "rules-rows", "attachment", "figures") if lib.mode(g) != "off"
           and (g != "gate" or lib.config().get("gate", ["merge"]))]
    for n in packs.on():
        if packs.mode(n) != "off":
            out += ["%s/%s" % (n, c) for c in packs.meta(n)["checks"] if c != "archive-first" or packs.settings(n).get("archive_first")]
    try:
        out += [c["name"] for c in json.loads(lib.read(lib.home("checks.json")) or "[]")]
    except (ValueError, KeyError, TypeError):
        print("checks.json cannot be read, so your own checks are left out.")
    return out


def unchecked():
    """What to tell the person about rules of theirs that nothing checks, as lines; [] when every rule has a check."""
    import holds                             # here: holds asks this module for the rows
    found = holds.every()
    bare = [(i, text) for i, text, word, _ in found if word == holds.WORDS]
    keeps = [i for i, _, word, note in found if word != holds.WORDS and "safety/archive-first" in note]
    loose = len([l for l in lib.read(os.path.join(lib.project(), "RULES.md")).split("\n") if re.match(r"\s*([-*+]|\d+[.)])\s+\S", l)])
    out = []
    if bare:
        out.append("Nothing checks these rules of yours (%d):" % len(bare))
        out += ["  %s: %s" % (i, t[:100]) for i, t in bare[:15]]
        out += ["  and %d more" % (len(bare) - 15)] if len(bare) > 15 else []
    if loose:
        out.append("%d lines in RULES.md are not rows, so nothing checks them." % loose)
    if out:
        out.append("Ask the agent to make one of these a check (/rulestop:add-check).")
    out += list(lib.stale_ties().values())
    if keeps:
        out.append("%s: checked by safety/archive-first, only in: %s." % (", ".join(keeps), ", ".join(archive_folders())))
    return out


def persons(rid):
    """Whether this rule is the person's: any row the agent did not write as its own."""
    return any(i == rid and c[3:4] != ["AGENT"] for i, c in lib.rules())


def record(rid, state, why):
    with lib.locked("rules-state"):      # the file is rewritten whole, so two records must not cross
        try:
            with open(lib.home("state.tsv"), encoding="utf-8", errors="surrogateescape", newline="") as f:
                before = f.read()
        except FileNotFoundError:
            before = ""
        row = "%s\t%s\t%s\t%s\n" % (rid, state, time.strftime("%Y-%m-%d %H:%M"), " ".join(why.split()))
        lib.write_whole(lib.home("state.tsv"), before + row, 0o600)


def problems():
    table = lib.rules()
    out = lib.bad_rows(lib.read(os.path.join(lib.project(), "RULES.md")))
    ids = {i for i, _ in table}
    out += ["%s has a state but no row" % i for i in lib.states() if i not in ids]
    out += ["%s has an unknown state %s" % (i, s) for i, s in lib.states().items() if s not in lib.STATES]
    return out + list(lib.stale_ties().values())


def main(argv):
    try:
        return run(argv)
    except OSError as e:
        print(lib.not_written(e))
        return 1


def run(argv):
    import argparse                      # here: slow to load, and no check needs it
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("seed", "build", "check"):
        sub.add_parser(name)
    sub.add_parser("for").add_argument("words", nargs="+")
    s = sub.add_parser("set")
    s.add_argument("id")
    s.add_argument("state", choices=lib.STATES)
    s.add_argument("--why", default="")
    a = ap.parse_args(argv)
    if a.cmd in ("seed", "build", "check") and not os.path.isfile(os.path.join(lib.project(), "RULES.md")):
        print("There is no RULES.md in %s, so there is nothing to %s. Nothing was written." % (lib.project(), a.cmd))
        return 1
    if a.cmd == "seed":
        new = [i for i, _ in lib.rules() if i not in lib.states()]
        for i in new:
            record(i, "live", "seed")
        print("seeded %d rule(s)" % len(new))
    elif a.cmd == "build":
        os.makedirs(lib.home(), exist_ok=True)
        live = lib.live_rules()
        lib.write_whole(lib.home("live-rules.md"), "".join("- %s: %s\n" % (i, c[1]) for i, c in live if len(c) > 1))
        print("%d live rule(s) written to .rulestop/live-rules.md" % len(live))
    elif a.cmd == "for":
        found = [(i, c) for i, c in lib.live_rules() if all(w.lower() in " ".join(c).lower() for w in a.words)]
        for i, c in found:
            print("%s: %s" % (i, c[1]))
        if not found:
            print("No live rule holds every one of: %s." % " ".join(a.words))
    elif a.cmd == "set":
        if a.id not in {i for i, _ in lib.rules()}:
            print("%s is not in RULES.md" % a.id)
            return 1
        import own                           # here: it imports this file
        # without a terminal it is not the person, whatever the environment says
        nobody = screen.held_by_an_agent() or not (sys.stdin and sys.stdin.isatty())
        if nobody and lib.is_set_up() and lib.mode("protect") == "block" and own.retiring_asks(a.id, a.state):
            if not own.said_yes(own.RETIRE, "%s %s" % (a.id, a.state)):
                print("Nothing was changed: retiring the rule %s is the person's. They are asked when the command stands "
                      "on its own; or they run it in their own terminal." % a.id)
                return 1
        record(a.id, a.state, a.why)
        print("%s is now %s" % (a.id, a.state))
        with contextlib.redirect_stdout(io.StringIO()):
            run(["build"])
        entries = lib.own_entries()
        mine = {e["name"] for e in entries if a.id in [i for i, _ in lib.tied_rows(e)]}
        for name, said in lib.stale_ties(entries).items():
            if name in mine:
                print(said)
    else:
        found = problems()
        notes = list(lib.ties()[1].values())            # said, and no failure
        print("\n".join(found + notes) if found + notes else "PASS")
        return 1 if found else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
