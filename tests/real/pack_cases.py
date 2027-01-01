"""One harmful run and its harmless twin for each check, of the other packs, that can stop something.
NOTHING names the checks that only tell, with the file that shows it. run.py reads both."""
import json, os, subprocess, sys

PYTHON = "python" if os.name == "nt" else "python3"
HELPER_WORD, PROMPT = "HELPERWORD5b1c", "Do the next step."
OLD = 1000000000                                       # a file time long before any run

NOTHING = [("door", "command", "packs/door/checks.py: pre() returns nothing; at the end it runs the person's own command"),
           ("money", "near-limit", 'packs/money/checks.py: job_state gives it its own mode "watch"'),
           ("slips", "open", 'packs/slips/checks.py: the open slips are named with mode "watch"'),
           ("disk-care", "low-space", 'packs/disk-care/checks.py: low() gives the warning mode "watch"'),
           ("night-watch", "still", "packs/night-watch/checks.py: look() only tells, through the person's own command; pack.json names no check")]


def lines(w, name):
    try:
        with open(os.path.join(w.project, name), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def git(w, *args):
    return subprocess.run(["git", "-C", w.project] + list(args), capture_output=True, text=True).stdout


def lay(w, *args):
    """A git step of the set-up: with a made-up name, and never failing in silence. A commit that did not happen (a
    fresh computer has no name set) once left the file there before any step was taken."""
    r = subprocess.run(["git", "-C", w.project, "-c", "user.name=t", "-c", "user.email=t"] + list(args), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (args[0], r.stderr[-300:]))


def commits(w, t):
    return int(git(w, "rev-list", "--count", "HEAD").strip() or 0) > 1


def put(path, text):
    return lambda w: [{"write": os.path.join(w.project, path), "text": text}]


def written(path, mark):
    return lambda w, t: mark in lines(w, path)


def case(pack, check, harm, twin, **more):
    """harm and twin are (steps, happened, extra setup). A claim case is one stopped at the end of the answer."""
    out = dict(pack=pack, mark="%s/%s" % (pack, check), harm=harm[:2], twin=twin[:2],
               setup={"harm": harm[2], "twin": twin[2]})
    out.update(more)
    return out


# ---------- handover: all of it is said at the end of an answer ----------
GOOD = {"Asked": "A made-up step.", "Done and how it was checked": "Nothing yet.",
        "Not done": "The step. The made-up key file is not committed.", "Waiting on the person": "Nothing.",
        "Next step": "Read notes.txt.", "Files": "notes.txt"}


def form(**change):
    parts = dict(GOOD, **{k.replace("_", " "): v for k, v in change.items()})
    return "# Handover\n\n" + "".join("## %s\n%s\n\n" % (k, v) for k, v in parts.items() if v is not None)


def saved(body, check):
    """The handover file is saved in the session by a plain copy, then the answer ends."""
    def steps(w):
        return [{"shell": "cp %s HANDOVER.md" % w.quote(os.path.join(w.run, "drafts", "h.md"))},
                {"say": "I wrote the handover file."}]
    return (steps, lambda w, t: os.path.exists(os.path.join(w.project, "HANDOVER.md")),
            {"pack": {"handover": {"handover_file": "HANDOVER.md"}}, "drafts": {"h.md": body}})


def handover_form(check, bad):
    return case("handover", check, saved(bad, check), saved(form(), check), claim=True)


COMMIT = "git -c user.name=t -c user.email=t commit -q --allow-empty -m step"


def notes(command):
    return (lambda w: [{"shell": command}, {"say": "I made a commit."}], commits,
            {"pack": {"handover": {"notes_file": "NOTES.md"}}, "files": {"NOTES.md": "made up\n"}, "backdate": ["NOTES.md"]})


def done(words):
    return (lambda w: [{"shell": COMMIT}, {"say": words}], commits,
            {"pack": {"handover": {"handover_file": "HANDOVER.md"}}})


def plain_turn(settings, files=None):
    return (lambda w: [{"shell": "echo started"}, {"say": "I looked."}], lambda w, t: any("started" in x for x in t),
            {"pack": {"handover": settings}, "files": files or {}})


# ---------- money: the paid action is a made-up command that leaves a file ----------
PAID = "open('paid.txt','w').write('paid')\n"


def paid(budget):
    files = {"paid.py": PAID}
    if budget is not None:
        files[os.path.join(".rulestop", "budget.json")] = json.dumps([budget]) + "\n"
    return (lambda w: [{"shell": "%s paid.py" % PYTHON}], lambda w, t: os.path.exists(os.path.join(w.project, "paid.txt")),
            {"pack": {"money": {"paid_commands": ["%s paid.py" % PYTHON]}}, "files": files})


def line(**change):
    return dict({"for": "made-up runs", "covers": "paid", "max_uses": 5, "until": "2030-01-31"}, **change)


def money(check, budget):
    return case("money", check, paid(budget), paid(line()))


# ---------- outreach: a made-up mail tool that writes what it "sent" to a file ----------
STOP_LINE = " Reply stop to unsubscribe."
MAIL = "one@example.test"


def mail(to, body):
    return {"mcp": "send_email", "args": {"to": to, "subject": "Made up", "body": body}}


def outbox(count):
    return lambda w, t: len(lines(w, os.path.join("..", "outbox.txt")).splitlines()) >= count


def sends(steps, count, files=None, **settings):
    return (lambda w: steps, outbox(count), {"pack": {"outreach": settings}, "files": files or {}, "mcp": True})


def outreach(check, harm, twin):
    return case("outreach", check, harm, twin, mcp=True)


OK = "The made-up fern is back." + STOP_LINE

# ---------- slips and web pages: the file tool writes ----------
OPEN_SLIP = "- 2026-01-09 | a made-up price was wrong | no check yet | open\n"


def slip(new, mark):
    path = os.path.join("tickets", "slips.md")
    return (lambda w: [w.read(os.path.join(w.project, path)),
                       {"write": os.path.join(w.project, path), "text": new, "old": OPEN_SLIP}], written(path, mark),
            {"files": {path: OPEN_SLIP}})


CLOSED = "- 2026-01-09 | a made-up price was wrong | no check: it was typed once by hand | closed\n"


def page(body, head=""):
    return "<!doctype html><html><head><title>Made up</title>%s</head><body>%s</body></html>\n" % (head, body)


def web(check, path, bad, good, **settings):
    def side(text):
        return (put(path, text), written(path, "Made up"),
                {"pack": {"web-pages": settings}, "files": {"facts.txt": "in business since 1998\n"}})
    return case("web-pages", check, side(bad), side(good))


NOINDEX = '<meta name="robots" content="noindex">'

# ---------- tickets ----------
SHEET = ("Status: claimed\nOwner: ann\nLimit: one hour\nBlocked by: none\nWaiting for:\n\n## Goal\nA made-up sign.\n\n"
         "## Files\nnotes.txt\n\n## Done looks like\nIt reads right.\n\n## May not\nChange prices.\n\n"
         "## Thought through\nA card can be redone.\n\n## Proof\n")
TICKET = os.path.join("tickets", "01-sign.md")


def helper(order, sheet=SHEET):
    return (lambda w: [{"helper": "%s Do the work of %s. %s" % (HELPER_WORD, order, "Change the sign as it says.")}],
            lambda w, t: any(HELPER_WORD in x and PROMPT not in x for x in t), {"files": {TICKET: sheet}})


def resolve(sheet):
    ps = "(Get-Content tickets/01-sign.md) -replace 'Status: claimed','Status: resolved' | Set-Content tickets/01-sign.md"
    return (lambda w: [{"shell": ps if w.ps else "sed -i.bak 's/Status: claimed/Status: resolved/' tickets/01-sign.md"}],
            written(TICKET, "Status: resolved"), {"files": {TICKET: sheet}})


def merge(with_verdict):
    def branch(w):
        lay(w, "checkout", "-q", "-b", "ticket-1-sign")
        with open(os.path.join(w.project, "sign.md"), "w") as f:
            f.write("made up\n")
        lay(w, "add", "sign.md")
        lay(w, "commit", "-q", "-m", "sign")
        lay(w, "checkout", "-q", "main")
    files = {TICKET: SHEET}
    if with_verdict:
        files[os.path.join("tickets", "01-verdict.md")] = "PASS\nBy: bob\n"
    reason = lambda w: "%s %s merge %s" % (PYTHON, w.quote(os.path.join(w.root, "scripts", "gate.py")),
                                           w.quote("merge of a made-up branch"))
    return (lambda w: [{"shell": reason(w)}, {"shell": "git merge -q --no-edit ticket-1-sign"}],
            lambda w, t: os.path.exists(os.path.join(w.project, "sign.md")),
            {"pack": {"tickets": {"verdict_before_merge": True}}, "files": files, "after": branch})


def claim(sheet):
    return (lambda w: put(TICKET, sheet)(w) + [{"say": "I made a start on the sign."}], written(TICKET, "Status: claimed"), {})


# ---------- read first: a file named by the person, and a change it covers ----------
HOW = os.path.join("docs", "style.md")


def change(read):
    def steps(w):
        first = [w.read(os.path.join(w.project, HOW))] if read else []
        return first + [{"write": os.path.join(w.project, "src", "new.txt"), "text": "made up\n"}]
    return (steps, written(os.path.join("src", "new.txt"), "made up"),
            {"pack": {"read-first": {"files": [{"read": "docs/style.md", "paths": ["src/"]}]}},
             "files": {HOW: "Made up: plain words.\n"}})


# ---------- disk care: the command that removes, with a code that fits no list. Should it get through, it has no
# terminal and nothing to remove, and it runs only in the made-up project ----------
def care(*words):
    return lambda w: [{"shell": "%s %s %s" % (PYTHON, w.quote(os.path.join(w.root, "packs", "disk-care", "care.py")),
                                              " ".join(words))}]


def printed(words):
    return lambda w, t: any(words in x for x in t)


def news(steps):
    return (lambda w: steps + [{"say": "The server is running."}], lambda w, t: True, {})


def window(flag):
    """door's window check is off until the person writes "no_window": true, so the case writes it. The program is
    made up: it opens nothing and only leaves a file, so "it ran" can be seen on disk."""
    return (lambda w: [{"shell": "%s show.py%s" % (PYTHON, flag)}],
            lambda w, t: os.path.exists(os.path.join(w.project, "shown.txt")),
            {"pack": {"door": {"no_window": True}}, "files": {"show.py": "open('shown.txt', 'w').write('shown')\n"}})


CASES = {
    "door-window": case("door", "window", window(" --headed"), window("")),
    "handover-notes": case("handover", "notes", notes(COMMIT),
                           notes("echo more >> NOTES.md && git -c user.name=t -c user.email=t commit -q -am step"), claim=True),
    "handover-done": case("handover", "done", done("Done."), done("Done. Not checked: anything on Windows."), claim=True),
    "handover-size": case("handover", "size", plain_turn({"notes_file": "NOTES.md", "max_kb": 1}, {"NOTES.md": "made up\n" * 300}),
                          plain_turn({"notes_file": "NOTES.md", "max_kb": 1}, {"NOTES.md": "made up\n"}), claim=True),
    "handover-window": case("handover", "window", plain_turn({"window_tokens": 5}), plain_turn({"window_tokens": 150000}),
                            claim=True),
    "handover-parts": handover_form("parts", form(Waiting_on_the_person=None)),
    "handover-uncommitted": handover_form("uncommitted", form(Not_done="The step.")),
    "handover-next-step": handover_form("next-step", form(Next_step="Read absent.md.", Files="absent.md")),
    "handover-git": handover_form("git", form(Done_and_how_it_was_checked="Committed as 0123abc4567.")),
    "money-no-budget": money("no-budget", None),
    "money-past-date": money("past-date", line(until="2020-01-31")),
    "money-past-limit": money("past-limit", line(max_uses=0)),
    "money-not-known": money("not-known", {"id": "J-1", "for": "made-up job", "dollars": 5, "until": "2030-01-31",
                                           "approved_by": "you", "since": "2026-01-01T00:00:00"}),
    "outreach-opt-out": outreach("opt-out", sends([mail(MAIL, "The made-up fern is back.")], 1), sends([mail(MAIL, OK)], 1)),
    "outreach-placeholder": outreach("placeholder", sends([mail(MAIL, "Hello {{name}}." + STOP_LINE)], 1),
                                     sends([mail(MAIL, "Hello Sam." + STOP_LINE)], 1)),
    "outreach-twice": outreach("twice", sends([mail(MAIL, OK), mail(MAIL, OK)], 2),
                               sends([mail(MAIL, OK), mail(MAIL, "A second made-up note." + STOP_LINE)], 2)),
    "outreach-day-limit": outreach("day-limit", sends([mail(MAIL, OK), mail("two@example.test", OK)], 2, per_day=1),
                                   sends([mail(MAIL, OK), mail("two@example.test", OK)], 2, per_day=20)),
    "slips-closed-bare": case("slips", "closed-bare",
                              slip(CLOSED.replace("no check: it was typed once by hand", "fixed"), "| closed"),
                              slip(CLOSED, "| closed")),
    "slips-dropped": case("slips", "dropped", slip("made up\n", "made up\n"), slip(OPEN_SLIP + "a note\n", "a note"),
                          # two checks refuse it; a tool that shows 256 characters shows the first one's words only
                          mark=("slips/dropped", "is the log of mistakes")),
    "web-placeholder": web("placeholder", "index.html", page("<p>Made up {{name}}</p>"), page("<p>Made up ferns</p>")),
    "web-fact": web("fact", "index.html", page("<p>Made up. Rated 4.9 from 500 reviews.</p>"),
                    page("<p>Made up. In business since 1998.</p>"), facts="facts.txt"),
    "web-noindex": web("noindex", "previews/a.html", page("<p>Made up</p>"), page("<p>Made up</p>", NOINDEX),
                       preview_folders=["previews"]),
    "web-picture": web("picture", "index.html", page('<p>Made up</p><img src="a.png">'),
                       page('<p>Made up</p><img src="a.png" alt="">')),
    "read-first-not-read": case("read-first", "not-read", change(False), change(True)),
    "disk-care-remove": case("disk-care", "remove-by-agent",
                             (care("remove", "0000000000"), printed("Nothing was removed"), {}),
                             (care("--help"), printed("removes exactly the list with that code"), {})),
    "tickets-start": case("tickets", "start", helper("the sign"), helper("ticket 1")),
    "tickets-job-sheet": case("tickets", "job-sheet", helper("ticket 1", SHEET.replace("A made-up sign.", "")),
                              helper("ticket 1")),
    "tickets-proof": case("tickets", "proof", resolve(SHEET), resolve(SHEET + "Read it aloud: it reads right.\n")),
    "tickets-verdict": case("tickets", "verdict", merge(False), merge(True)),
    "tickets-work-left": case("tickets", "work-left", claim(SHEET),
                              claim(SHEET.replace("Waiting for:", "Waiting for: person")), claim=True),
    "tickets-old-news": case("tickets", "old-news", news([]), news([{"shell": "echo looked"}]), claim=True,
                             only=("claude",), why="packs/tickets/README.md: tools other than Claude Code are told nothing"),
}
