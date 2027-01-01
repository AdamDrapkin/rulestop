#!/usr/bin/env python3
"""The money keeper's book for one project.
  budget.py                       every job: limit, used, who approved it
  budget.py used [--days N]       tokens by tool, session, helper agent, job, model and day, from
                                         the records of Claude Code and Codex
  budget.py ask --for "WHAT" (--tokens N | --dollars N) --until YYYY-MM-DD [--covers PATTERN]
                                  ask for a job's line; it counts nothing until it is approved
                                  --kind WORD files it with jobs like it; --fixes N asks, in the same yes, for N
                                  more for one second round of fixes
  budget.py fixes J-1             start the second round that was approved with the job: its limit grows, once
  budget.py history [J-1 | --kind WORD] [--all]   the last ten decisions, of that job's kind or that one; or all
  budget.py refuse J-1 --why "WHY"  yours alone, in your own terminal: kept with the job
  budget.py approve J-1 [--by NAME]     yours alone, in your own terminal
  budget.py close J-1             the job ended: keep what it used
  budget.py prices                make .rulestop/prices.json with empty prices for you to fill in"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, math, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import behind, lib, packs, usage  # noqa: E402

SOFT = 0.8
NO_JOB = "no job"
YARDSTICK = ("Dollars are your prices times the tokens: a yardstick to compare jobs with, not a bill. "
             "On a subscription plan you are not charged by the token.")


def path():
    return lib.home("budget.json")


def lines():
    """(the entries, why they cannot be read)"""
    try:
        d = json.loads(lib.read(path()) or "[]")
        if not isinstance(d, list) or not all(isinstance(x, dict) for x in d):
            raise ValueError                 # read in part, the rest would count as nothing and be written over
        return d, None
    except (ValueError, TypeError):
        return [], (".rulestop/budget.json cannot be read, so no job can be shown, asked for, approved or closed. "
                    "Nothing was changed. Put it right or restore it in your own editor.")


def save(entries):
    lib.write_whole(path(), json.dumps(entries, indent=2) + "\n")


def finite(value):
    """A figure that can be counted with: not text, not NaN and not Infinity."""
    return type(value) in (int, float) and math.isfinite(value)


def is_job(line):
    return "tokens" in line or "dollars" in line


def unit(line):
    return "tokens" if "tokens" in line else "dollars"


def amount(value, kind):
    return "{:,} tokens".format(int(value)) if kind == "tokens" else "$%.2f" % value


def since(line):
    return usage.when(line.get("since") or line.get("asked"))


def lines_named(text, known):
    return [i for i in dict.fromkeys(re.findall(r"(?<![\w-])J-\d+(?![\w-])", text)) if i in known]


def job_of(order, known):
    """The job a helper's order names: a line of the book, or a ticket, and then the line at that ticket's top if it
    has one. Two of a kind, or none, is no job: it is never guessed."""
    found = lines_named(order, known)
    if not found and re.search(r"(?i)\bticket|\d[-_][\w.-]*\.md\b", order):
        tickets = packs.module("tickets").named(order)[0]
        if len(tickets) == 1:
            found = lines_named(lib.read(tickets[0]).split("\n## ")[0], known)
            found = found or ["ticket " + os.path.basename(tickets[0])[:-3]]
    return found[0] if len(found) == 1 else NO_JOB


def by_job(rows):
    """{job: the rows of the helpers whose order names it}"""
    known, seen, out = [str(x.get("id")) for x in lines()[0] if is_job(x)], {}, {}
    for r in rows:
        if r["helper"]:
            asked = r.get("order") or ""
            if asked not in seen:
                seen[asked] = job_of(asked, known)
            out.setdefault(seen[asked], []).append(r)
    return out


def for_helpers(job):
    want = str(job.get("covers") or "")
    try:
        return not want or want == "agent" or bool(re.search(want, "Agent"))
    except re.error:
        return False


def terms(job):
    """What a use of this job is judged by. The book holds only what they are now."""
    return {"limit": job.get(unit(job)), "until": job.get("until"), "covers": job.get("covers") or "",
            "closed": job.get("closed"), "round": job.get("fixes_started")}


def had(jobs):
    """{job id: [[from when, terms]]}: the terms each job has had, kept under .rulestop/state. A change is dated by
    its own stamp (a close, a second round), and one made by hand from when it is first seen here."""
    out = {}
    try:
        with lib.State("money-terms", lib.shared) as st:
            for job in jobs:
                key, now = "%s %s" % (job.get("id"), job.get("asked")), terms(job)
                past = st.get(key)
                if not past:                    # not seen before: the stamps say what it was before them
                    then = dict(now, closed=None, round=None)
                    more = job.get("fixes_approved")
                    if now["round"] and finite(more) and finite(then["limit"]):
                        then["limit"] -= more
                    past = [[0, then]]
                last = past[-1][1]
                if now != last:
                    stamp = usage.when(now["closed"] if now["closed"] and now["closed"] != last["closed"] else
                                       now["round"] if now["round"] != last["round"] else None)
                    past.append([max(stamp.timestamp() if stamp else time.time(), past[-1][0]), now])
                st[key] = out[str(job.get("id"))] = past
    except OSError as e:
        lib.log("money", "error", "what a job was before could not be kept: %s" % e)
    for job in jobs:
        out.setdefault(str(job.get("id")), [[0, terms(job)]])
    return out


def holds(job, rows, named, apart, past):
    """Of the helpers' rows that name this job, those it can hold: used after its yes, and, by the terms it had when
    each was used ("past"), before its end and its close and inside its limit. "apart" are the rows that name another
    job approved by then."""
    start, end = since(job), usage.when(job.get("closed"))
    if not start:
        return []
    table = usage.prices()[0] if unit(job) == "dollars" else None
    out, total = [], 0
    for r in sorted(rows, key=lambda r: r["time"]):
        then = [x for at, x in past if at <= r["time"].timestamp()][-1]
        if r["time"] < start or (end and r["time"] > end) or then["closed"] or id(r) in apart:
            continue
        if table is None:
            total += usage.tokens([r])
        else:
            cost, missing = usage.dollars([r], table)
            if missing:
                continue                     # not priced: nobody can say it fits
            total += cost
        try:
            last = datetime.date.fromisoformat(str(then["until"]))
        except ValueError:
            continue
        if id(r) in named and for_helpers(then) and finite(then["limit"]) and total <= then["limit"] \
                and r["time"].astimezone().date() <= last:
            out.append(r)
    return out


def held_elsewhere(line, rows, past):
    """The rows of helpers that another approved job holds (holds, above). Every other row stays with each open job:
    a helper that names no job, a dead one, or one with no room left frees nothing."""
    others = {str(x.get("id")): x for x in lines()[0] if is_job(x) and x.get("approved_by") and x.get("id") != line.get("id")}
    if not others or not any(r["helper"] for r in rows):
        return []
    by = by_job(rows)
    named = {job: {id(r) for r in some} for job, some in by.items()}
    approved = {str(x.get("id")) for x in lines()[0] if is_job(x) and x.get("approved_by")}
    out = []
    for job, mine in named.items():
        if job in others:
            apart = {id(r) for other, some in by.items() if other != job and other in approved
                     for r in some if other in past and r["time"] >= (since(others.get(other) or line) or r["time"])}
            out += holds(others[job], rows, mine, apart, past[job])
    return out


def used(line, rows=None, transcript=None):
    """(how much of its limit the job has used, or None when that is not known; why not)"""
    kind = unit(line)
    if line.get("closed"):
        return line.get("used"), None if line.get("used") is not None else "it was not known when the job was closed"
    start = since(line)
    past = had([x for x in lines()[0] if is_job(x) and x.get("approved_by")])     # all, so that no change goes unseen
    if rows is None:          # from the first yes of any job: what another job has room for counts from its own yes
        first = [since(x) for x in lines()[0] if is_job(x) and x.get("approved_by")]
        rows = usage.read(transcript, min([s for s in first if s] + [start]) if start else None)
    everything = rows
    if start:
        rows = [r for r in rows if r["time"] >= start]
    if not rows and not usage.found(transcript):
        return None, "there are no session records for this folder"
    elsewhere = {id(r) for r in held_elsewhere(line, everything, past)}
    rows = [r for r in rows if id(r) not in elsewhere]
    if kind == "tokens":
        return usage.tokens(rows), None
    table, why = usage.prices()
    if why:
        return None, why
    total, missing = usage.dollars(rows, table)
    if missing:
        return None, "no price for %s in .rulestop/prices.json" % ", ".join(sorted(missing))
    return total, None


# the tools adapt.py notes as they run here, whose use no record that is counted holds
UNCOUNTED = {"cursor": "Cursor's old command line", "antigravity": "Antigravity", "gemini": "the gemini command", "grok": "Grok Build",
             "copilot": "Copilot CLI", "openclaw": "OpenClaw", "hermes": "Hermes Agent", "opencode": "OpenCode"}


def uncounted(line):
    """A sentence when one of those ran in this folder since the job was approved, else None."""
    start = since(line)
    if not start or line.get("closed"):
        return None
    try:
        seen = json.loads(lib.read(lib.home("state", "tools-ran.json")) or "{}")
        ran = [name for tool, name in UNCOUNTED.items() if tool in seen and seen[tool]["at"] >= start.timestamp()]
    except (ValueError, KeyError, TypeError):
        return None
    if ran:
        return "For job %s some use is not counted: %s ran here since it was approved." % (line.get("id"), ", ".join(ran))


def standing(line):
    if line.get("closed"):
        return "closed"
    if not line.get("approved_by"):
        return "waiting for approval"
    try:
        if datetime.date.today() > datetime.date.fromisoformat(str(line.get("until"))):
            return "past its date"
    except ValueError:
        return "has no readable end date"
    return "open"


def unused_round(line):
    """What the second round of an open, approved job would still add; None when there is none to start."""
    more = line.get("fixes_approved")
    if line.get("fixes_started") or not finite(more) or not more > 0 or whole(line) is None:
        return None
    return more if standing(line) == "open" else None


def round_shown(line):
    """Said beside the limit: the second round asked with a waiting job, or approved and not started."""
    more = unused_round(line) if line.get("approved_by") or line.get("closed") else line.get("fixes")
    return " (+%s second round)" % amount(more, unit(line)) if finite(more) and more > 0 else ""


def table():
    entries, broken = lines()
    if broken:
        return broken
    jobs = [x for x in entries if is_job(x)]
    if not jobs:
        return "No jobs yet. Ask for one: budget.py ask --for \"the new menu page\" --tokens 500000 --until 2030-01-31"
    out, shown = ["job | what for | used | limit | share | until | approved by | state"], False
    for x in jobs:
        kind, limit = unit(x), x.get(unit(x))
        if not finite(limit):
            out.append("%s | %s | ? | its limit is not a number" % (x.get("id"), x.get("for")))
            continue
        got, why = used(x) if x.get("approved_by") or x.get("closed") else (None, "not approved")
        shown = shown or kind == "dollars"
        out.append(" | ".join([str(x.get("id")), str(x.get("for")), amount(got, kind) if got is not None else "not known (%s)" % why,
                               amount(limit, kind) + round_shown(x), "%d%%" % round(100 * got / limit) if got is not None and limit else "-",
                               str(x.get("until")), str(x.get("approved_by") or "nobody"), standing(x)]))
    if any(unit(x) == "tokens" for x in jobs):
        out.append("Tokens are all four kinds added: input, cache write, cache read and output. "
                   "A job counts everything this project used in Claude Code and Codex from its approval on, but for "
                   "helper agents whose order names another approved line; "
                   "not counted here: %s." % usage.NOT_COUNTED)
    out += [s for s in (uncounted(x) for x in jobs if x.get("approved_by")) if s]
    helpers = by_job(usage.read())
    if helpers:
        out.append("Helper agents by the job their order names: %s." % "; ".join(
            "%s %s" % (job, amount(usage.tokens(some), "tokens")) for job, some in sorted(helpers.items())))
    if shown:
        out.append(YARDSTICK)
    return "\n".join(out)


def report(days=None):
    start = datetime.datetime.now().astimezone() - datetime.timedelta(days=days) if days else None
    rows = usage.read(None, start)
    if not rows:
        return ("No usage found in the records of Claude Code or Codex for this folder. Not counted here: %s."
                % usage.NOT_COUNTED)
    table_, why = usage.prices()

    def money(some):
        if why:
            return ""
        total, missing = usage.dollars(some, table_)
        return " | $%.2f" % total + (" + unpriced" if missing else "")

    def group(title, key):
        found = {}
        for r in rows:
            found.setdefault(key(r), []).append(r)
        out = ["", title + " | input | cache write | cache read | output | all" + ("" if why else " | dollars")]
        for name, some in sorted(found.items(), key=lambda kv: -usage.tokens(kv[1])):
            out.append(" | ".join([name] + ["{:,}".format(sum(r[k] for r in some)) for k in usage.KINDS]
                                  + ["{:,}".format(usage.tokens(some))]) + money(some))
        return out

    out = ["%d messages, %s tokens%s%s." % (len(rows), "{:,}".format(usage.tokens(rows)), money(rows).replace(" |", ",", 1),
                                            ", the last %d days" % days if days else "")]
    out += group("tool", lambda r: r["tool"])
    out += group("session", lambda r: r["session"][:8])
    out += group("helper agent", lambda r: "%s %s" % (r["type"] or "helper", r["helper"][:8]) if r["helper"] else "(the main session)")
    job = {id(r): name for name, some in by_job(rows).items() for r in some}
    out += group("job", lambda r: job.get(id(r), "(the main session)"))
    out += group("model", lambda r: r["model"])
    out += group("day", lambda r: r["time"].astimezone().strftime("%Y-%m-%d"))
    out += ["", "Not counted here: %s." % usage.NOT_COUNTED]
    out += [YARDSTICK if not why else "No dollars: %s. Make the form with budget.py prices." % why]
    return "\n".join(out)


def option(argv, name):
    if name in argv[:-1]:
        return argv[argv.index(name) + 1]
    return None


def ask(argv):
    with lib.locked("budget"):                   # one rewrite of budget.json at a time
        return _ask(argv)


def _ask(argv):
    entries, broken = lines()
    what, until, covers = option(argv, "--for"), option(argv, "--until"), option(argv, "--covers")
    limits = [(k, option(argv, "--" + k)) for k in ("tokens", "dollars") if option(argv, "--" + k)]
    try:
        datetime.date.fromisoformat(until or "")
        kind, value = limits[0]
        value = int(value) if kind == "tokens" else float(value)
        more = (int if kind == "tokens" else float)(option(argv, "--fixes")) if "--fixes" in argv else 0
        least = [value] + ([more] if "--fixes" in argv else [])
        if broken or not what or len(limits) != 1 or not all(finite(x) and round(x, 2) > 0 for x in least):
            raise ValueError
    except (ValueError, TypeError, IndexError, OverflowError):
        print(broken or 'Nothing was written. Give --for "what", one of --tokens N or --dollars N, and --until YYYY-MM-DD.')
        return 2
    number = 1 + max([int(str(x.get("id"))[2:]) for x in entries if str(x.get("id"))[2:].isdigit()] or [0])
    line = {"id": "J-%d" % number, "for": what, kind: value, "until": until,
            "asked": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    if covers:
        line["covers"] = covers
    if option(argv, "--kind"):
        line["kind"] = option(argv, "--kind")
    if "--fixes" in argv:
        line["fixes"] = more
    save(entries + [line])
    print("%s asked: %s, limit %s, until %s. It waits for approval: in your own terminal, in the project folder, run\n"
          "  %s" % (line["id"], what, amount(value, kind), until, behind.line("budget.py", "approve", line["id"])))
    if more:
        print("The same approval allows %s more for one second round of fixes (budget.py fixes %s)."
              % (amount(more, kind), line["id"]))
    if kind == "dollars" and usage.prices()[1]:
        print("A limit in dollars cannot be counted here: %s. Ask in --tokens, or fill in the prices first." % usage.prices()[1])
    return 0


def approve(job, by):
    with lib.locked("budget"):                   # one rewrite of budget.json at a time
        return _approve(job, by)


def _approve(job, by):
    """Writes who approved. Returns a sentence."""
    entries, broken = lines()
    line = next((x for x in entries if x.get("id") == job and is_job(x)), None)
    if broken or not line:
        return broken or "There is no job %s." % job
    if line.get("approved_by") or line.get("closed"):
        return "%s was already %s; nothing changed." % (job, "closed" if line.get("closed") else "approved")
    line["approved_by"] = by
    if line.get("fixes"):
        line["fixes_approved"] = line["fixes"]                     # what this yes covered, and no more later
    line["since"] = datetime.datetime.now().astimezone().isoformat()
    save(entries)
    had([line])
    said = "%s approved by %s. It counts what the project uses from now on." % (job, by)
    kind, limit, more = unit(line), line.get(unit(line)), line.get("fixes_approved")
    if finite(limit):
        said += " This yes covers a limit of %s" % amount(limit, kind)
        if type(more) in (int, float) and more > 0:
            said += ", and %s more for one second round (budget.py fixes %s)" % (amount(more, kind), job)
        said += "."
    return said


def whole(line):
    """All that one yes to this job would allow: its limit and the second round asked with it; None when unreadable."""
    both = [line.get(unit(line)), line.get("fixes", 0)]
    return sum(both) if all(finite(x) and x >= 0 for x in both) else None


def fixes(job):
    entries, broken = lines()
    line = next((x for x in entries if x.get("id") == job and is_job(x)), None)
    if broken or not line:
        print(broken or "There is no job %s." % job)
        return 1
    more = line.get("fixes_approved")
    why = ("it is closed" if line.get("closed") else "it was not approved" if not line.get("approved_by")
           else "no second round was approved with it" if type(more) not in (int, float) or whole(line) is None
           else "its second round was started before" if line.get("fixes_started") else
           "it is " + standing(line) if standing(line) != "open" else None)
    if why:
        print("Nothing changed for %s: %s. A new line needs a new approval." % (job, why))
        return 1
    kind = unit(line)
    line[kind] += more
    line["fixes"] = 0
    line["fixes_started"] = datetime.datetime.now().astimezone().isoformat()
    save(entries)
    print("%s: the second round is open. Its limit is now %s." % (job, amount(line[kind], kind)))
    return 0


def refuse(job, by, why):
    """Keeps a refusal with the job, which goes on waiting. Returns a sentence."""
    entries, broken = lines()
    line = next((x for x in entries if x.get("id") == job and is_job(x)), None)
    if broken or not line or line.get("approved_by") or line.get("closed"):
        return broken or ("%s was decided already; nothing changed." % job if line else "There is no job %s." % job)
    line.setdefault("refused", []).append(
        {"by": by, "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "why": why[:300]})
    save(entries)
    return "%s refused by %s; kept with the job." % (job, by)


def history(argv):
    """The decisions on job lines, newest last: the last ten of one kind, or with --all every one."""
    entries, broken = lines()
    if broken:
        print(broken)
        return 1
    jobs = [x for x in entries if is_job(x)]
    kind = option(argv, "--kind")
    named = next((x for x in jobs if x.get("id") in argv), None)
    missing = [a for a in argv if re.fullmatch(r"J-\d+", a) and a not in [x.get("id") for x in jobs]]
    if missing:
        print("There is no job %s." % missing[0])
        return 1
    if named:
        kind = str(named.get("kind") or "job")
    found = []
    for x in jobs:
        if kind and str(x.get("kind") or "job") != kind:
            continue
        said = [(r.get("at"), "refused", r.get("by"), r.get("why")) for r in x.get("refused") or [] if isinstance(r, dict)]
        if x.get("approved_by"):
            said.append((x.get("since"), "approved", x.get("approved_by"), ""))
        for at, what, by, why in said:
            used_ = x.get("used")
            found.append((usage.when(at), " | ".join(
                [str(x.get("id")), str(x.get("kind") or "job"), str(x.get("for")),
                 "%s %s" % (x.get(unit(x)), unit(x)), "%s by %s%s" % (what, by, ": %s" % why if why else ""),
                 str(at or "?")[:10], "used %s" % used_ if used_ is not None else "-"])))
    if not found:
        print("No money decisions%s yet." % (' of the kind "%s"' % kind if kind else ""))
        return 0
    found.sort(key=lambda f: f[0].timestamp() if f[0] else 0)
    shown = found if "--all" in argv else found[-10:]
    print("job | kind | what for | limit | decision | on | used")
    print("\n".join(text for _, text in shown))
    if len(shown) < len(found):
        print("%d older not shown: add --all." % (len(found) - len(shown)))
    return 0


def close(job):
    with lib.locked("budget"):                   # one rewrite of budget.json at a time
        return _close(job)


def _close(job):
    entries, broken = lines()
    line = next((x for x in entries if x.get("id") == job and is_job(x)), None)
    if broken or not line or line.get("closed"):
        print(broken or ("%s is closed already." % job if line else "There is no job %s." % job))
        return 1
    got = used(line)[0] if line.get("approved_by") else 0
    line["used"] = got
    line["closed"] = datetime.datetime.now().astimezone().isoformat()
    save(entries)
    kind = unit(line)
    print("%s closed: used %s of %s." % (job, amount(got, kind) if got is not None else "not known",
                                         amount(line.get(kind) or 0, kind)))
    print(table())
    return 0


def price_form():
    target = lib.home("prices.json")
    if os.path.exists(target):
        print("kept .rulestop/prices.json")
        return 0
    empty = {k: None for k in usage.PRICE_KEYS}
    lib.write_whole(target, json.dumps({"look_up": usage.PRICE_PAGE, "seen_on": "", "per_million_tokens":
                            {name: dict(empty) for name in ("opus", "sonnet", "haiku", "fable")}}, indent=2) + "\n")
    print("Made .rulestop/prices.json. Fill in the prices in your own editor, in dollars per million tokens, from\n"
          "  %s\nand write the day you looked in \"seen_on\". A name matches every model that holds it." % usage.PRICE_PAGE)
    return 0


def main(argv):
    try:
        return run(argv)
    except OSError as e:
        print(lib.not_written(e))
        return 1


def run(argv):
    argv, elsewhere = behind.only_here(argv, lib.project())
    if elsewhere:
        print(elsewhere)
        return 2
    command = argv[0] if argv else "jobs"
    if command in ("--help", "-h", "help"):
        print(__doc__)
        return 0
    if not lib.is_set_up():
        print("Rulestop is not set up here. Run setup.py --pack money first.")
        return 1
    if command == "jobs":
        print(table())
    elif command == "used":
        days = option(argv, "--days")
        if argv[1:] and not (len(argv) == 3 and days and days.isdigit()):
            print("Nothing was counted. Write budget.py used, or budget.py used --days 7 with a whole number of days.")
            return 2
        print(report(int(days) if days else None))
    elif command == "ask":
        return ask(argv)
    elif command == "approve" and argv[1:]:
        if os.environ.get("CLAUDECODE"):
            print("Not approved: this runs inside Claude Code, and the agent cannot approve its own job. "
                  "The person runs it in their own terminal.")
            return 1
        said = approve(argv[1], option(argv, "--by") or "you")
        print(said)
        return 0 if said.startswith("%s approved by " % argv[1]) else 1
    elif command == "refuse" and argv[1:]:
        if os.environ.get("CLAUDECODE"):
            print("Not written: this runs inside Claude Code. The person refuses in their own terminal.")
            return 1
        print(refuse(argv[1], "you", option(argv, "--why") or "no reason given"))
    elif command == "fixes" and argv[1:]:
        return fixes(argv[1])
    elif command == "history":
        return history(argv[1:])
    elif command == "close" and argv[1:]:
        return close(argv[1])
    elif command == "prices":
        return price_form()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
