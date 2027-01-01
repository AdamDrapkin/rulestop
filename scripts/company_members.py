"""company.py member and check: one new member from start to end, and what each member still lacks.

  company.py member                        asks, one question at a time, at a terminal
  company.py member NAME --answers-to X --model M --may "..." [--orders PATH]
  company.py check                         names what each member lacks; 0 only when nothing is missing

Without the questions, model and permission are recorded as not confirmed. Nothing here starts a session, changes a
permission or spends anything. Records are kept and read through company.py's storage functions."""
import json, os, sys

import company

OPTIONS = ("--answers-to", "--model", "--may", "--orders")
USAGE = 'Use: company.py member, or company.py member NAME --answers-to X --model M --may "..." [--orders PATH]'
UNSEEN = ("This check cannot see: whether a session really runs, which model really serves, whether permissions are "
          "really set, or whether a proof is true.")


def one_line(word):
    return " ".join(word.split())


def usual(who):
    return "company/orders/%s.md" % who


def record(who):
    """(the member's record, or None where there is none or it cannot be read; whether there is one)."""
    text = company.read_record("members/%s.json" % who)
    if text is None:
        return None, False
    try:
        got = json.loads(text)
    except ValueError:
        return None, True
    return (got if isinstance(got, dict) else None), True


def names():
    return [f[:-5] for f in company.list_records("members") if f.endswith(".json") and company.NAME.fullmatch(f[:-5])]


def ask(question, default=""):
    word = one_line(input("%s%s: " % (question, " [%s]" % default if default else "")))
    return word or default


def options(rest):
    who, got = None, {}
    if rest and not rest[0].startswith("-"):
        who, rest = rest[0], rest[1:]
    if len(rest) % 2:
        raise company.Wrong(USAGE)
    for key, value in zip(rest[::2], rest[1::2]):
        if key not in OPTIONS or key in got:
            raise company.Wrong(USAGE)
        got[key] = one_line(value)
    return who, got


def orders_place(who, place):
    """The --orders path as kept. It stays in the project, and outside company/ and git's folder, where a file made
    here would count as a claim, a record or the word to clear."""
    top = os.path.realpath(company.top())
    full = os.path.realpath(os.path.join(top, place))
    if full == os.path.realpath(os.path.join(top, usual(who))):
        return usual(who)
    parts = os.path.relpath(full, top).lower().split(os.sep)
    held = os.path.realpath(company.folder()).lower() + os.sep
    if parts[0] in (".", "..", "company") or ".git" in parts or full.lower().startswith(held):
        raise company.Wrong("Orders stand in %s, or in a file of the project outside company/. Nothing is written."
                            % usual(who))
    return place


def checked(who):
    who = company.name(who)
    if who == "person":
        raise company.Wrong("person means you. Give the member another name.")
    return who


def member(rest):
    who, got = options(rest)
    asked = not got
    if asked and not sys.stdin.isatty():
        raise company.Wrong("Nobody to ask here, so nothing is written. " + USAGE)
    if not asked and (who is None or any(not got.get(k) for k in OPTIONS[:3])):
        raise company.Wrong(USAGE)
    who = checked(who if who is not None else ask("Name of the new member"))
    there = record(who)[1]
    if there:
        if not sys.stdin.isatty():
            raise company.Wrong("%s is recorded already. Only a person at a terminal replaces a record." % who)
        if ask("%s is recorded already. Type yes to replace the record" % who).lower() != "yes":
            raise company.Wrong("Left as it was.")
    if asked:
        got["--answers-to"] = ask("Whom does %s answer to (person, or another member)" % who, "person")
    boss = company.name(got["--answers-to"])
    if boss == who:
        raise company.Wrong("Nobody answers to themselves. Nothing is written.")
    confirmed = {"model": None, "may": None}
    if asked:
        got["--model"] = ask("Which model is %s to run on" % who)
        got["--may"] = ask("What may %s do without asking" % who)
        got["--orders"] = ask("Where do the orders for %s stand" % who, usual(who))
        if not got["--model"] or not got["--may"]:
            raise company.Wrong("A model and what may be done are both needed. Nothing is written.")
        for key, what in (("model", "the model"), ("may", "what may be done without asking")):
            by = ask("Who confirms %s (a name; empty if nobody)" % what)
            if by.lower() == who:
                raise company.Wrong("A member does not confirm for itself. Nothing is written.")
            confirmed[key] = by or None
    place = orders_place(who, got.get("--orders") or usual(who))
    kept = {"name": who, "answers_to": boss, "model": got["--model"], "may": got["--may"], "orders": place,
            "model_confirmed_by": confirmed["model"], "may_confirmed_by": confirmed["may"]}

    if place == usual(who):
        made = company.write_record("orders/%s.md" % who, company.orders_head(who))
    else:       # a place of the person's own lies outside company/; it is made only where there is nothing
        path = os.path.join(company.top(), place)
        made = not os.path.exists(path) and company.new_file(path, company.orders_head(who))
    if not company.write_record("members/%s.json" % who, json.dumps(kept, indent=2) + "\n", only_new=not there):
        raise company.Wrong("%s was recorded by someone else just now. Nothing of theirs is replaced." % who)
    print("Recorded company/members/%s.json. %s %s." % (who, "Made" if made else "Kept, it was there:", place))
    show(kept)


def show(m, footer=True):
    who, boss = m["name"], m["answers_to"]
    to = "the person" if boss == "person" else boss
    run = company.command()
    if m["orders"] == usual(who):
        work = ["Your orders stand in %s. Read no other member's orders." % m["orders"],
                "Your first open order: %s next %s" % (run, who),
                "Take it before you work on it: %s take %s JOB" % (run, who),
                'When it is finished: %s done %s JOB --proof "what you ran and what you saw"' % (run, who)]
    else:
        work = ["Your orders stand in %s. Read no other member's orders." % m["orders"]]
    sure = [w for w, key in (("The model", "model_confirmed_by"), ("This permission", "may_confirmed_by"))
            if not m[key]]
    lines = ["You are %s. You answer to %s." % (who, to), "Model asked for: %s." % m["model"]] + work + [
        "Then report to %s: the job, what you did, the proof, and what is still open." % to,
        "Keep that report with the job: write it in a text file and run: %s report JOB FILE" % run,
        "Without asking you may only: %s" % m["may"],
        "For anything else, ask %s first and wait." % to,
    ] + ["%s is NOT confirmed by anyone yet." % w for w in sure] + [
        "Clear your window only when %s tells you to, in words or with may-clear. Then write down where "
        "the work stands, commit (push if this project asks for it), run: %s clear %s" % ("the person" if boss == "person" else "%s or the person" % boss, run, who),
        "and end your answer with the line READY TO CLEAR and nothing after it.",
    ]
    print("\n--- The first message to give %s ---\n%s\n--- end of the message ---\n" % (who, "\n".join(lines)))
    if not footer:
        return
    print("This starts no session, changes no permission and spends nothing. You do those:\n"
          "- Open a session of your tool in the project folder and paste the message.\n"
          "- In Claude Code, /model chooses the model and /permissions sets what may run without asking.\n"
          "- In another tool, paste the message; set model and permissions the way that tool has it.")


def circles(team):
    """Each ring of members who answer to one another, once."""
    found = []
    for start in sorted(team):
        path, now = [], start
        while now in team and now not in path:
            path.append(now)
            now = team[now].get("answers_to")
        if now in path:
            ring = sorted(path[path.index(now):])
            if ring not in found:
                found.append(ring)
    return found


def lacks(who, m, team, claims, helped):
    out = []
    boss = m.get("answers_to")
    if not boss:
        out.append("whom they answer to is not recorded")
    elif boss != "person" and boss not in team:
        out.append("answers to %s, and there is no such member" % boss)

    place = m.get("orders")
    mine = {job: had for job, had in claims.items() if had.get("by") == who}
    jobs, done, readable = [], set(), False
    if not place or (place != usual(who) and not os.path.isfile(os.path.join(company.top(), place))):
        out.append("their orders are missing (%s)" % (place or "no place recorded"))
    elif place == usual(who):
        if company.read_record("orders/%s.md" % who) is None:
            out.append("their orders are missing (%s)" % place)
        else:
            jobs, _, done, _ = company.orders(who)
            readable = True

    waiting = [j for j in jobs if j not in done and j not in mine]
    for job in waiting:
        holder = claims.get(job, {}).get("by")
        out.append("their claim: order %s is open and %s" % (job, "held by %s" % holder if holder else "not claimed"))
    if not waiting and not mine and who not in helped and who not in company.settings()["leads"]:      # a lead need not hold a job
        out.append("their claim: nothing is claimed")

    if company.read_record("may-clear-" + who) is not None:
        out.append("their clearing line: they were told to clear and have not")

    for job in sorted(set(mine) | (done & set(jobs))):
        had = mine.get(job)
        if had is None or (had.get("done") and not str(had.get("proof") or "").strip()):
            if had is not None or job in done:
                out.append("their report: %s is done with no proof kept" % job)
        elif had.get("done") and readable and job in jobs and job not in done:
            out.append("their report: %s is done and their orders file does not say so" % job)

    for key, confirmed, what in (("model", "model_confirmed_by", "model"),
                                 ("may", "may_confirmed_by", "what they may do without asking")):
        if not m.get(key):
            out.append("%s: not recorded" % what)
        elif not m.get(confirmed):
            out.append("%s: confirmed by nobody" % what)
    return out


def faults():
    """(every member, what each still lacks)."""
    team, faults = {}, []
    everyone = names()
    if not everyone:
        raise company.Wrong("No member is recorded, so nothing is checked. Add one with: company.py member")
    for who in everyone:
        m = record(who)[0]
        if m is None:
            faults.append("%s: the record company/members/%s.json cannot be read" % (who, who))
        team[who] = m or {}
    claims = {job: had for job, had in ((j, company.claim_of(j)) for j in company.claim_jobs()) if had is not None}
    helped = {m.get("answers_to") for m in team.values()}
    for who in everyone:
        if team[who]:
            found = lacks(who, team[who], team, claims, helped)
            # one who was set up with the whole team and has had no order yet has nothing to claim
            if team[who].get("awaits_first_order") and not company.orders(who)[0]:
                found = [what for what in found if not what.endswith("nothing is claimed")]
            faults += ["%s: %s" % (who, what) for what in found]
    faults += ["a loop: %s answer to one another" % ", ".join(ring) for ring in circles(team)]
    faults += ["%s: a lead with no helpers" % who for who in everyone
               if who in company.settings()["leads"] and who not in helped]
    if not os.path.isfile(company.folder("LEAD-WINDOW.md")):    # a committed file, also where records are shared
        faults.append("the clearing rule company/LEAD-WINDOW.md is missing")
    return everyone, faults


def check():
    everyone, faults_found = faults()
    for fault in faults_found:
        print("- " + fault)
    print(UNSEEN)
    if faults_found:
        raise company.Wrong("%d missing, in %d members checked." % (len(faults_found), len(everyone)))
    print("Nothing is missing, in %d members checked." % len(everyone))
# rulestop: whole
