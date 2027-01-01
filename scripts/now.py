#!/usr/bin/env python3
"""One short page of what goes on in this project now. It reads only, and leaves out what is not there.
  now.py                print the page
  now.py --write FILE   the same, also into FILE (a new one, or a page this wrote before)"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, handover, packs, report, start  # noqa: E402

MARK = "<!-- rulestop now -->"
MOST, LONG = 8, 160


def clean(words):
    """One line: no control character, no key or password, no longer than the page allows."""
    words = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", " ".join(lib.shown(words).split()))
    return words if len(words) <= LONG else words[:LONG - 3] + "..."


def read(rel):
    return lib.read(os.path.join(lib.project(), *rel.split("/")))


def under(body, heading):
    """The lines under a "## heading", comments left out."""
    body = re.sub(r"(?s)<!--.*?-->", "", body)
    m = re.search(r"(?ims)^##[ \t]+%s[ \t]*$(.*?)(?=^##? |\Z)" % re.escape(heading), body)
    found = [re.sub(r"^\s*(?:[-*+]\s+)?", "", l).strip() for l in m.group(1).split("\n")] if m else []
    return [l for l in found if l and l.strip(" .\"'").lower() not in ("nothing", "none")]


def handovers():
    try:
        return handover.open_ones()
    except OSError:
        return []


def tickets():
    """(claimed ones, ones that wait for the person)"""
    claimed, waiting = [], []
    try:
        pack = packs.module("tickets")
        for path in pack.every():
            body = lib.read(path)
            name = pack.short(path)
            if pack.status(body) == "claimed":
                claimed.append("%s, by %s" % (name, pack.line(body, "Owner") or "nobody named"))
            if pack.line(body, "Waiting for").lower().startswith("person") and not pack.over(body):
                goal = under(body, "Goal")
                waiting.append("%s%s" % (name, ": " + goal[0] if goal else ""))
    except (OSError, ValueError):
        pass
    return claimed, waiting


def next_step():
    found = under(read("NEXT.md"), "The next step")
    for _, _, parts in handovers():
        found = found or [l for l in parts.get("Next step", "").split("\n") if l.strip()]
    return found[:3]


def decisions():
    """The last three: by date where each entry starts with one, else the last three written."""
    place = start.decisions_place()
    if not place:
        return []
    top = os.path.join(lib.project(), place)
    if os.path.isdir(top):
        names = sorted(n for n in os.listdir(top) if n.endswith((".md", ".txt")) and n.lower() != "readme.md")
        return ["%s/%s" % (place, n) for n in names[-3:]][::-1]
    body = re.sub(r"(?s)<!--.*?-->", "", read(place))
    found = [m.group(1).strip() for m in re.finditer(r"(?m)^[-*+][ \t]+(.+)$", body)]
    found = found or [m.group(1).strip() for m in re.finditer(r"(?m)^##+[ \t]+(.+)$", body)]
    if found and all(re.match(r"\d{4}-\d\d-\d\d", f) for f in found):
        found.sort(key=lambda f: f[:10])
    return found[-3:][::-1]


def uncommitted():
    try:        # --no-optional-locks: a look does not rewrite git's index
        r = lib.git(lib.project(), "status", "--porcelain", "--", ".", timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if r.returncode == lib.NOT_ASKED:
        return ["not known: git was not asked, as the folder's git settings name a program"]
    return [l[3:] for l in r.stdout.split("\n") if l] if r.returncode == 0 else []


def stops():
    found = sorted(report.stopped(list(report.lines())), key=lambda a: a[0])[-3:][::-1]
    return ["%s%s: %s" % (when, " (x%d)" % times if times > 1 else "", what) for when, times, what, _ in found]


def page():
    import events                               # here: it reads this file too
    claimed, waiting = tickets()
    waiting += under(read("QUESTIONS.md"), "Open")
    for _, _, parts in handovers():
        waiting += under("## w\n" + parts.get("Waiting on the person", ""), "w")
    said = []
    for title, found in (("Next step", next_step()), ("Claimed tickets", claimed), ("Helpers running", events.running()), ("Waiting for you", waiting),
                         ("Last three decisions", decisions()), ("Not committed", uncommitted()), ("Last stops", stops()),
                         ("Failed turns and sessions left open", report.broken_off(list(report.lines()))[:3])):
        if found:
            said += ["", "## " + title] + ["- " + clean(f) for f in found[:MOST]]
            if len(found) > MOST:
                said.append("- and %d more" % (len(found) - MOST))
    head = ["# Now, %s: %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), clean(os.path.basename(lib.project())))]
    if not said:
        said = ["", "Nothing to show yet: no next step, ticket, question, decision, change or stop was found here."]
    return "\n".join(head + said)


def write(rel, text):
    """Only a new file, or one that starts with our mark, and never among the checks' own."""
    path = os.path.abspath(rel)
    real = lib.same(os.path.realpath(path))
    ours = [lib.same(os.path.realpath(p)) for p in (lib.home(), os.path.join(lib.project(), ".rulestop"), lib.PLUGIN)]
    if any(real == top or real.startswith(top + os.sep) for top in ours):
        why = "that is where Rulestop keeps its own files"
    elif os.path.isdir(path):
        why = "it is a folder"
    elif os.path.lexists(path) and not lib.read(path).startswith(MARK):
        why = "a file is there that this did not write"
    else:
        try:
            lib.write_whole(path, MARK + "\n" + text + "\n")
            return 0
        except OSError as e:
            why = e.strerror or str(e)
    print("%s was not written: %s." % (rel, why))
    return 1


def main(argv):
    if argv and argv[0] in ("--help", "-h"):
        print(__doc__)
        return 0
    if argv and (argv[0] != "--write" or len(argv) != 2 or argv[1].startswith("-")):
        print(__doc__)
        return 2
    lib.climb()
    text = page()
    if lib.is_set_up() and lib.config_problem():
        text += "\n\n" + lib.config_problem()
    print(text)
    return write(argv[1], text) if argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
