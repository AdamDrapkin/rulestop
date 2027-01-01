#!/usr/bin/env python3
"""What was refused here twice or more, and the way that works: three lines at most, for the start of a session,
and one for a message that asks for an action the gate has refused (seen.py message).
It reads the newest part of .rulestop/log/. No word of a refused command is shown, because it may hold a
secret: only the check's name and advice written here, or the fix the person wrote for a check of their own."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, packs  # noqa: E402

LINES, TIMES, QUIET_DAYS, NEWEST, LONG = 3, 2, 7, 256 * 1024, 199
MARK = "refused-again"      # in .rulestop/state: the start line looks for it, so Python starts only with news
CORE = ("gate", "protect", "rules-rows", "attachment", "figures")
WAYS = {
    "gate": "log the reason with gate.sh (gate.py without bash) as its own command, then run the action as a second one.",
    "protect": "leave the checks and their settings as they are; tell the person what was blocked and why.",
    "rules-rows": "keep every row and the table; retire a rule with rules.py set, and edit a few lines at a time.",
    "attachment": "attach the file first, or say plainly that nothing is attached.",
    "figures": "give only figures that a source in this session shows, or say a figure is assumed.",
    "safety/force-push": "push the plain way; if the history really must be rewritten, the person does it.",
    "safety/delete-outside": "delete only inside the project, by a full path; anything outside is the person's.",
    "safety/wipe-work": "commit or stash the work first, or ask the person.",
    "safety/secret": "keep the value out of files and commits; read it from the environment or an ignored file.",
    "safety/key-sent": "keep keys out of addresses; send one only in a header, to the service it belongs to.",
    "safety/key-read": "use the key without showing it (ssh -i, ssh-add), read the .pub file, or ask the person.",
    "safety/archive-first": "move old files to the archive folder and leave them there; a real delete is the person's.",
    "outreach/opt-out": "give a way to stop getting messages, then send.",
    "outreach/placeholder": "fill in every placeholder, or take it out, then send.",
    "outreach/twice": "do not send the same message to the same person again.",
    "outreach/day-limit": "stay within the day's limit and send the rest tomorrow.",
    "outreach/second-pass": "have the words read, run the command the refusal names, then send them unchanged.",
    "web-pages/placeholder": "fill in or remove placeholder text before it is put online.",
    "web-pages/fact": "state only facts the project's facts file holds; ask the person for a missing one.",
    "web-pages/noindex": "set noindex the way the project's page rules ask before it is put online.",
    "web-pages/proof": "look at the page as it is now and stamp it again, then deploy.",
    "web-pages/picture": "use only pictures that are there and recorded as allowed.",
    "web-pages/open": "ask the person to confirm the open line of the facts file, or take it off the page.",
    "web-pages/guides": "write down each listed guide as used, or left out with a reason, then change the page.",
    "web-pages/badge": "show each badge and logo once on a page.",
    "web-pages/privacy": "add a privacy page and link it in the foot, then deploy.",
    "web-pages/notfound": "add a not-found page of the site's own, then deploy.",
    "web-pages/share": "give the page a title, a description and a share picture, then deploy.",
    "safety/served": "build first, take keys and private data out of the build folder, then deploy on its own.",
    "outreach/second-reader": "have another helper read it with the commands the refusal names, then send it unchanged.",
    "web-pages/links": "write the page a link leads to, or correct the link, before the answer ends.",
    "web-pages/build": "mend what the build names and run the project's build command yourself before the answer ends.",
    "tickets/start": "claim a ticket that is ready, with an owner, before the work starts.",
    "tickets/job-sheet": "complete the job sheet's missing parts first.",
    "tickets/proof": "write what shows it works under Proof, then set the ticket to resolved.",
    "tickets/verdict": "get the check's verdict for the branch before the merge, and name the branch.",
    "tickets/work-left": "finish the claimed ticket, or mark it as waiting for the person, before ending.",
    "tickets/old-news": "look again in this turn before saying how things stand.",
    "honest-reports/tests": "run the tests and report what they said, or say they were not run.",
    "honest-reports/pushed": "push and see it succeed before saying so, or say it is not pushed.",
    "honest-reports/sent": "say sent only when the send succeeded in this session.",
    "honest-reports/attached": "say attached only when the file went with the message.",
    "honest-reports/done": "say what was done and what is left, with how it was checked.",
    "handover/decision": "write what the person decided in the decisions file, or say it was no decision.",
    "handover/kept": "write in the files the person keeps current what was changed, or say why not.",
    "handover/notes": "bring the notes file up to date before ending.",
    "handover/done": "write what is left next to what is done.",
    "handover/size": "cut the notes file down to what the next session needs.",
    "handover/window": "write the handover and start a new session.",
    "handover/parts": "fill every part of the handover.",
    "handover/uncommitted": "commit, or say in the handover what is not committed.",
    "handover/next-step": "name only files that are there in the next step.",
    "handover/git": "say only what git shows: commits that are there, and pushed only when pushed.",
    "handover/taken": "another conversation saved that file: read it and keep what it says before writing.",
    "money/no-reason": "give the reason in the call, or log it with the command the refusal names, then call.",
    "money/check-lost": "run the check as a command of its own, or join the two with && and nothing between them.",
    "money/how-paid": "say with each money figure whether it is the plan's allowance or real dollars.",
    "money/no-budget": "have the person add a budget line for it first.",
    "money/past-date": "the budget line is out of date: ask the person for a new one.",
    "money/past-limit": "stay within the budget, or ask the person to raise it.",
    "money/not-known": "find out the cost first, or ask the person.",
    "money/near-limit": "keep what is left of the budget for what matters, or ask the person.",
    "money/keeper-request": "ask for the money in plain facts, without telling the keeper how to answer.",
    "slips/open": "close the slip with a test that is there, or leave it open.",
    "slips/closed-bare": "name the test that fails on the old mistake, or leave the slip open.",
    "slips/correction": "write the correction in the slip log, or change the rule it broke, before ending.",
    "slips/dropped": "keep the open slip in the log until it is closed with a test.",
    "disk-care/remove-by-agent": "show the person the list and the command it prints; they run it themselves.",
    "disk-care/low-space": "tell the person space is low, and that Disk care can list what may go.",
    "read-first/not-read": "open the file the refusal names, then make the change again.",
    "door/window": "run the browser headless, or give the person the path or address to open.",
    "door/writer": "leave that file to the role the refusal names, or hand the words to a helper of that kind.",
    "door/shape": "send the answer in the shape the person asked for.",
    "door/question": "put a question for the person in the first lines, or in the open list.",
    "door/waiting": "go on now, or start what will wake you, or say the work has stopped.",
    "door/command": "go through the project's own door command; if it has no yes here, the person gives it.",
}


def entries():
    """The newest entries of the log, newest file first, NEWEST bytes at most."""
    folder, left = lib.home("log"), NEWEST
    try:
        names = sorted((n for n in os.listdir(folder) if n.endswith(".jsonl")), reverse=True)
    except OSError:
        return
    for name in names:
        if left <= 0:
            return
        try:
            with open(os.path.join(folder, name), "rb") as f:
                size = os.fstat(f.fileno()).st_size
                f.seek(max(0, size - left))
                data = f.read(left).split(b"\n")
        except OSError:
            continue
        for raw in data[1:] if size > left else data:      # a line cut in two is left out
            if b'"block"' not in raw:                        # most lines are not refusals: not read at all
                continue
            try:
                e = json.loads(raw.decode("utf-8", "replace"))
                when = datetime.datetime.fromisoformat(e["time"])
                key = e.get("check") or e["group"]
                if e["result"] != "block" or not isinstance(key, str):
                    continue
                if re.search(r"could not run|ran out of time|this command is \d+ characters",
                             str(e.get("why") or "") + str(e.get("text") or "")[:80]):
                    continue                                # a fault of the check, not something asked for
                yield key, when.astimezone(), str(e.get("tried")), str(e.get("text")).split(" ")[0].lower()
            except (RecursionError, ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError, RecursionError):
                continue
        left -= min(size, left)


def refused():
    """[(times, last time, check)] of what came back: twice or more with no quiet week between or since."""
    found = {}
    for key, when, tried, _ in entries():
        found.setdefault(key, set()).add((when, tried))
    quiet, out = datetime.timedelta(days=QUIET_DAYS), []
    now = datetime.datetime.now().astimezone()
    for key, seen in found.items():
        last, count = now, 0
        for when, _ in sorted(seen, reverse=True):
            if last - when > quiet:
                break
            last, count = when, count + 1
        if count >= TIMES:
            out.append((count, max(w for w, _ in seen), key))
    return sorted(out, reverse=True)


def way(key):
    """The way that works, for a check that is on and stops; else None."""
    name = key.split("/")[0]
    if key in CORE:
        return WAYS[key] if lib.mode(key) == "block" else None
    if "/" in key and name in packs.names():
        return WAYS.get(key) if name in packs.on() and packs.mode(name) == "block" else None
    try:                                                    # a check of the person's own
        for c in json.loads(lib.setting_text("checks.json").strip() or "[]"):
            if c["name"] == key:
                own = (lib.config().get("groups") or {}).get(key) or c.get("mode", "watch")
                # moving files is not the way for every task a rule about their lines refuses: then none is named
                if c.get("never") in ("edit", "rewrite") and re.search(r"(?i)\bmove\b|\barchive", str(c["fix"])):
                    return None
                return str(c["fix"]) if lib.mode(key, own) == "block" else None
    except (RecursionError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def line(key, times, what):
    def flat(words):
        return re.sub(r"[\x00-\x1f\x7f-\x9f]", "", " ".join(lib.mask(words).split()))
    text = "rulestop: %s refused %d times here. What works: %s" % (flat(key)[:60], times, flat(what))
    return text if len(text) <= LONG else text[:LONG - 3] + "..."


def lines():
    out = []
    if not lib.is_set_up():
        return out
    for times, _, key in refused():
        what = way(key)
        if what:
            out.append(line(key, times, what))
        if len(out) == LINES:
            break
    return out


def mark(key):
    """Called by the log after a refusal: note that this check has now come back."""
    if any(k == key for _, _, k in refused()):
        path = lib.home("state", MARK)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w"):
            pass


def at_start():
    """For the start of a session and after a summary: nothing is read unless the mark is under a week old."""
    try:
        if time.time() - os.path.getmtime(lib.home("state", MARK)) > (QUIET_DAYS + 1) * 86400:
            return ""
    except OSError:
        return ""
    return said()


def said():
    """Nothing here may stop a session."""
    try:
        return "\n".join(lines())
    except Exception as e:
        sys.stderr.write("rulestop: what was refused before could not be read: %s\n" % type(e).__name__)
        return ""


# The person's own message asks for an action: a verb at the start of a clause, with what it acts on. A word
# that only speaks of it ("the merge conflict", "the deploy script") is no request. English only.
END = r"(?=\s*(?:[.!?,;:)]|$|and\b|now\b|please\b|then\b))"
MAIN = r"(?:origin|github|gitlab|main|master|trunk|develop|the remote)\b"
ASKS = {
    "merge": r"merge (?:(?:it|this|that|them)(?:%s|(?= (?:in)?to\b))|(?:\S+ ){0,4}?(?:in)?to (?:the )?%s|"
             r"(?:the|this|that|my) (?:\S+ )?(?:branch|pr|pull request)\b)" % (END, MAIN),
    "push": r"push(?:%s| (?:it|this|that|them|everything)(?:%s|(?= to\b))| (?:to )?%s| (?:\S+ ){0,3}?to (?:the )?%s|"
            r" (?:the|my|these|those) (?:\S+ )?(?:branch|changes|commits?|code|work)\b)" % (END, END, MAIN, MAIN),
    "deploy": r"deploy\b(?! (?:script|file|log|notes?|step|section|docs?|button|problem|error|message|workflow|config"
              r"\w*|instructions?)\b)",
    "release": r"(?:release (?:(?:it|this|that|them)%s|the (?:new )?(?:version|app|update|build)\b)|"
               r"run (?:\S*/)?release\.sh\b|cut a release\b)" % END,
}
LEAD = (r"(?:^|[.!?;:,]|\band\b|\bthen\b) *(?:(?:please|now|then|also|ok|okay|yes|so|just|go ahead and|go ahead,?|"
        r"can you|could you|would you|will you)[ ,]+)*")
NOT_THEIRS = (r"(?s)```.*?(?:```|\Z)", r"(?s)<([A-Za-z][\w-]*)\b[^>]*>.*?</\1\s*>", r"(?m)^\s*>.*$",
              r'"[^"\n]*"', "\u201c[^\u201c\u201d]*\u201d")
PASTE = 3000


def asked(message):
    """The actions the message asks for."""
    text = str(message or "")
    if len(text) > PASTE or text.startswith("/"):
        return []
    for pattern in NOT_THEIRS:
        text = re.sub(pattern, " ", text)
    text = re.sub(r"[^\S\n]+", " ", text.replace("`", "")).replace("\n", ". ").lower()
    found = []
    for kind, pattern in ASKS.items():
        for m in re.finditer(LEAD + "(?=%s)" % pattern, text):
            if not re.search(r"\b(?:not|never|without|don't|dont)\b[^.!?;]*$", text[:m.end()]):
                found.append(kind)
                break
    return found


def at_message(d):
    """One line with the message that asks for what the gate has refused here, once a session; else ""."""
    kinds = asked(d.get("prompt"))
    if not kinds or not lib.is_set_up() or not any(key == "gate" for _, _, key in refused()) or not way("gate"):
        return ""
    held = lib.config().get("gate", ["merge", "push", "deploy"])
    week = datetime.datetime.now().astimezone() - datetime.timedelta(days=QUIET_DAYS)
    # "none" is a log that keeps no words: any action then counts
    came = {what for key, when, _, what in entries() if key == "gate" and when > week}
    for kind in kinds:
        could = ("deploy", "push") if kind == "release" else (kind,)
        action = next((k for k in could if k in held and (k in came or "none" in came)), None)
        if not action:
            continue
        with lib.State("message-" + str(d.get("session_id") or "none")) as st:
            if st.get("gate"):
                return ""
            st["gate"] = True
        script = os.path.join(lib.PLUGIN, "scripts", "gate.sh").replace("\\", "/")
        run = 'python "%s"' % script[:-2].__add__("py") if os.name == "nt" else 'bash "%s"' % script
        return ('rulestop: gate has refused a %s here before. First, as a command by itself: %s %s "<what and why>". '
                'Then the %s, as a second command.' % (action, run, action, kind))
    return ""


if __name__ == "__main__" and sys.argv[1:] == ["message"]:
    try:
        lib.climb()
        line_ = at_message(json.loads(lib.hook_text(sys.stdin.buffer.read())))
        if line_:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": line_}}))
    except Exception as e:                                  # nothing here may stop a message
        sys.stderr.write("rulestop: no line for this message: %s\n" % type(e).__name__)
elif __name__ == "__main__":
    print(said())
# rulestop: whole
