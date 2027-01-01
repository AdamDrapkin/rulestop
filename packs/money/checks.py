"""The Money pack. A budget the person writes in .rulestop/budget.json: a list of lines
  {"for": "helper agents", "covers": "agent", "amount": 5, "until": "2030-01-31"}
"covers" is "agent" for helper agents, or a pattern looked for in the tool's name or the command.
"max_uses" may be given in place of "amount". Spending is read from the session's own transcript and from the
project's record of sessions (scripts/record.py, the last 30 days), from "since" (YYYY-MM-DD) when a line says so.

A job line has "tokens" or "dollars" as its limit and "approved_by"; scripts/budget.py writes it, and what it
used is read from the project's records since it was approved."""
import contextlib, datetime, fnmatch, glob, hashlib, json, os, re, time

import behind, beside, budget, gate, lib, packs, shell
from backstop import later
import record as kept

# the answer to a call that was refused before it ran: a hook's refusal, Rulestop's own or another's, the person's no,
# a permission rule's or auto mode's denial, or a helper of a kind that is not there
NEVER_RAN = later(r"(?:<tool_use_error>)?(?:PreToolUse:\S+ hook error:|[A-Z]\w+ stopped: [\w-]+/|"
                  r"The user doesn't want to proceed with this tool use|Permission to use \w+[^\n]{0,400}? has been denied|"
                  r"Permission for this action (?:has been|was) denied|Agent type '[^'\n]*' not found)")


def actions(tool, ti, ran=None, transcript=None):
    """What the call would pay for, as texts a budget line can cover; empty when it is not a paid action.
    ran is the result of a call that has run, "" when it is not kept."""
    s = packs.settings("money")
    paid = lib.tool_pattern("money", s, "paid_tools")
    helpers = bool(re.search(paid, "Agent"))             # a person can leave helpers out of paid_tools
    if tool == "Bash":
        try:
            found = [(v, a) for v, a, *_ in shell.commands(str(ti.get("command") or ""), lib.project())]
        except ValueError:
            return []
        return [c for c, v, a in ((" ".join([v] + a), v, a) for v, a in found)
                if any(c == p or c.startswith(p + " ") for p in s.get("paid_commands") or [])
                or helpers and beside.line_starts_agent(v, a)]
    if tool == "SendMessage":                            # one that ran says itself whether it woke a helper
        woke = beside.starts_helper(tool, ti, transcript) if ran is None else \
            bool(re.search("resumedAgentId|Resuming agent", ran or ""))
        return ["Agent"] if helpers and woke else []
    if helpers and beside.HELPER.match(tool):
        return ["Agent"]
    return [tool] if re.search(paid, tool) else []


def covers(line, action):
    want = str(line.get("covers") or "")
    if budget.is_job(line):
        if line.get("closed"):
            return False
        if not want:
            return True
    if want == "agent":
        words = action.split()
        return action == "Agent" or beside.line_starts_agent(words[0], words[1:])
    try:
        return bool(want and re.search(want, action))
    except re.error:
        return False


def never_ran(result):
    """True only when the record marks it an error and it opens with a refusal: a call that failed may have cost."""
    said = result.get("content")
    if isinstance(said, list):
        said = "\n".join(str(c.get("text") or "") for c in said if isinstance(c, dict))
    return bool(result.get("is_error") is True and NEVER_RAN.match(str(said)))


def calls(path, helpers=True, answered=None):
    """[(tool, input, the result as text)] from the session's record, and from the records of its helpers, which
    lie in the folder named after it. None when the session's own record cannot be read. A call that never ran is left
    out. The ids of the calls that have an answer are put in "answered"."""
    found, results, refused = [], {}, set()
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    content = (json.loads(line).get("message") or {}).get("content")
                except (ValueError, AttributeError):
                    continue
                for c in content if isinstance(content, list) else []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        found.append((c.get("id"), str(c.get("name")), c.get("input") or {}))
                    elif isinstance(c, dict) and c.get("type") == "tool_result":
                        results[c.get("tool_use_id")] = json.dumps(c.get("content"))
                        if never_ran(c):
                            refused.add(c.get("tool_use_id"))
    except (OSError, TypeError):
        return None
    if answered is not None:
        answered.update(results)
    out = [(name, ti, results.get(i)) for i, name, ti in found if i in results and i not in refused]   # none yet: running
    if helpers and str(path).endswith(".jsonl"):
        folder = os.path.join(glob.escape(str(path)[:-6]), "subagents", "**", "*.jsonl")
        for one in sorted(glob.glob(folder, recursive=True)):
            out += calls(one, False, answered) or []
    return out


def no_limit(line):
    """Why this line's limit cannot be read, or None. Such a line is no limit, and that is said."""
    if budget.is_job(line):
        limit = line.get(budget.unit(line))
        return None if budget.finite(limit) and limit > 0 else \
            "job %s has no limit above 0 that can be read" % line.get("id")
    most, amount = line.get("max_uses"), line.get("amount")
    wrong = most is not None and not (type(most) is int and most >= 0) \
        or amount is not None and not (budget.finite(amount) and amount >= 0)
    if wrong or most is None and amount is None:
        return ('the line "%s" in .rulestop/budget.json has a limit that cannot be read: "max_uses" is a whole number, '
                '"amount" a number, without quotes' % str(line.get("for"))[:60])
    return None


def job_state(line, transcript):
    """The same answer for a job line. A note is (check, text, its own mode or None)."""
    job, kind, limit = str(line.get("id")), budget.unit(line), line.get(budget.unit(line))
    if not line.get("approved_by"):
        return ("no-budget", "job %s is waiting for approval" % job), None
    try:
        until = datetime.date.fromisoformat(str(line.get("until")))
    except ValueError:
        return ("past-date", "job %s has no end date written YYYY-MM-DD" % job), None
    if datetime.date.today() > until:
        return ("past-date", "job %s ran out on %s" % (job, until)), None
    if no_limit(line):
        return ("no-budget", no_limit(line)), None
    got, why = budget.used(line, transcript=transcript)
    if got is None:
        return None, ("not-known", "what job %s has used is not known: %s" % (job, why), None)
    said = "job %s has used %s of %s" % (job, budget.amount(got, kind), budget.amount(limit, kind))
    if got >= limit:
        return ("past-limit", said), None
    if got >= budget.SOFT * limit:
        return None, ("near-limit", said + ": finish the part in hand, then stop", "watch")
    return None, None


def elsewhere(line, session, here):
    """The costs (a number or None) of the uses this line covers in our own record: those of other sessions, and
    of this one too when no transcript of it could be read (here is False). The bill itself cannot be seen."""
    try:
        since = datetime.datetime.fromisoformat(str(line.get("since"))).timestamp()
    except ValueError:
        since = 0
    return [e.get("cost") for e in kept.entries()
            if not (here and e.get("session") == session) and e.get("t", 0) >= since
            and any(covers(line, a) for a in actions(str(e.get("name")), e.get("what") or {}, ""))]


def unreadable():
    """True when our own record is there and cannot be read. No file, or an empty one, is a record of nothing."""
    path = kept.path()
    if not os.path.lexists(path):
        return False
    if lib.bad_link(path):
        return True
    try:
        with open(path, "rb") as f:
            lines = [x for x in f.read().split(b"\n") if x.strip()]
    except OSError:
        return True
    for line in lines:
        try:
            if "session" in json.loads(line.decode("utf-8", "replace")):
                return False                             # one line cut short by a crash does not stop the work
        except (ValueError, TypeError):
            continue
    return bool(lines)


# A use is noted here when it is let through, and counted against other sessions until our record has it. No
# after-action event comes for a call that was then refused elsewhere, crashed or was cut off: its note lasts this long,
# and so does the note of a call that runs longer.
PENDING = 900


def line_key(line):
    return hashlib.sha256(json.dumps(line, sort_keys=True).encode()).hexdigest()[:16]


def running(line, session, pending, use=None, answered=None):
    """How many uses of this line were let through that no record has yet: other sessions', and this one's own calls
    that are another call than this one ("use") and have no answer: calls started together, and helpers'."""
    done = [e for e in kept.entries() if any(covers(line, a) for a in actions(str(e.get("name")), e.get("what") or {}, ""))]
    left = 0
    for note in sorted(pending.get(line_key(line), []), key=lambda n: n[1]):
        who, at, call = (list(note) + [None])[:3]
        hit = next((k for k, e in enumerate(done) if e.get("session") == who and e.get("t", 0) >= int(at)), None)
        if hit is not None:
            del done[hit]                                    # one record settles one note
        elif time.time() - at <= PENDING and (who != session or
                use and call and call != use and answered is not None and call not in answered):
            left += 1
    return left


@contextlib.contextmanager
def noted(wanted):
    """The notes of uses let through, held under their lock. Notes that cannot be read or written are logged, and
    what was found from the record still stands."""
    st, notes = lib.State("money-pending", lib.shared) if wanted else None, None
    try:
        notes = st.__enter__() if st else None
    except OSError as e:
        lib.log("money", "error", "a use could not be noted: %s" % e)
    yield {} if notes is None else notes
    if notes is not None:
        try:
            st.__exit__()
        except OSError as e:
            lib.log("money", "error", "a use could not be noted: %s" % e)


def state(line, record, transcript=None, session=None, pending=None, use=None, answered=None):
    """(problem or None, note or None) for one line that covers the action."""
    if budget.is_job(line):
        return job_state(line, transcript)
    try:
        until = datetime.date.fromisoformat(str(line.get("until")))
    except ValueError:
        return ("past-date", "its \"until\" is not a date written YYYY-MM-DD"), None
    if datetime.date.today() > until:
        return ("past-date", "its budget line ran out on %s" % until), None
    if no_limit(line):
        return ("no-budget", no_limit(line)), None
    other = elsewhere(line, session, record is not None)
    # Claude Code names a transcript: one that cannot be read leaves what was spent unknown. The other tools name none,
    # and there our own record is the only one, empty before the session's first action.
    if unreadable():
        return None, ("not-known", "the record of sessions cannot be read, so what was spent is not known", None)
    if record is None and transcript and not kept.entries(session or "none"):
        return None, ("not-known", "there is no record of this session, so what was spent is not known", None)
    mine = [result for name, ti, result in record or [] if any(covers(line, a) for a in actions(name, ti, result))]
    most, amount = line.get("max_uses"), line.get("amount")
    started = running(line, session, pending or {}, use, answered) if most is not None else 0
    if most is not None and len(mine) + len(other) + started >= most:
        return ("past-limit", "its %d uses are used up %s" % (most, "over its sessions" if other or started else
                                                              "in this session")), None
    if amount is None:
        return None, None
    # a result is JSON text inside JSON text, hence the backslashes the pattern allows
    shown = [kept.stated(r or "") for r in mine]
    known = sum(x for x in shown + other if isinstance(x, (int, float)))
    if known >= amount:
        return ("past-limit", "the record shows its limit reached"), None
    unknown = sum(1 for x in shown + other if not isinstance(x, (int, float)))
    return None, ("not-known", "the record shows no cost for %d earlier use(s), so what was spent is not known" % unknown,
                  None) if unknown else None


def keeper_limit(line):
    """The most the money keeper role may approve for a job of this kind; 0 unless the person set it."""
    return packs.settings("money").get("keeper_up_to_" + budget.unit(line)) or 0


def keeper_unchanged():
    """The project's money keeper file is the plugin's own, word for word (lib.role_unchanged)."""
    return lib.role_unchanged("money-keeper", os.path.join(lib.project(), ".claude", "agents", "money-keeper.md"))


def asking_the_keeper(tool, ti):
    s = packs.settings("money")
    return (tool in ("Task", "Agent") and ti.get("subagent_type") == "money-keeper" and keeper_unchanged()
            and bool(s.get("keeper_up_to_tokens") or s.get("keeper_up_to_dollars")))


def unreasoned(tool, ti):
    """The finding for a call to a tool the person named under "money_tools" that gives no reason."""
    names = packs.settings("money").get("money_tools") or []
    if not any(isinstance(n, str) and fnmatch.fnmatchcase(tool, n) for n in names):
        return []
    if any(isinstance(ti.get(k), str) and len(ti[k].strip()) >= 10 for k in ("reason", "why", "objective", "purpose")):
        return []
    with lib.State("money-reasons") as logged:
        if 0 <= time.time() - logged.get(tool, 0) < 600:
            return []
    script = os.path.join(lib.PLUGIN, "packs", "money", "reason.py").replace("\\", "/")
    return [("no-reason", "Action", "%s costs money for each call, and no reason is given." % tool,
             'Put a "reason" in the call where the tool takes one, or run python3 "%s" %s "<why>" and make the call '
             "again within ten minutes." % (script, tool))]


def needed(d, jobs):
    """Kept for the end of the answer: this session asked for work that one of these waiting jobs is for."""
    if jobs:
        with lib.State("money-" + str(d.get("session_id") or "none")) as st:
            st["needed"] = sorted(set(st.get("needed", [])) | set(jobs))


def made(job, record):
    """True when a command of this session is the one that asked for the job."""
    return any(n == "Bash" and "budget.py" in str(ti.get("command") or "") and "%s asked:" % job in (ran or "")
               for n, ti, ran in record)


def pre(d, tool, ti):
    out = unreasoned(tool, ti)
    wanted = actions(tool, ti, transcript=d.get("transcript_path"))
    if wanted and asking_the_keeper(tool, ti):           # it has to be able to run before the line is approved
        needed(d, re.findall(r"J-\d+", str(ti.get("prompt") or "")))
        if "approv" not in str(ti.get("prompt") or "").lower():
            return out
        return out + [("keeper-request", "Action", "the request tells the money keeper how to answer about approving, so its "
                 "answer would not count.", "Start it again with only the job's id as the whole prompt, for example J-1.")]
    if not wanted:
        return out
    chained = gate.lost(str(ti.get("command") or ""), lib.project(), lambda text: bool(actions("Bash", {"command": text}))) \
        if tool == "Bash" else None
    if chained:
        out.append(("check-lost", "Action") + gate.lost_words(chained, "the paid command"))
    lines, broken = budget.lines()
    if not lines and not broken and ti.get("subagent_type") == "Explore" and packs.mode("money") != "block":
        return out          # no budget at all: a helper that only looks around gets no note
    answered = set()
    record = calls(d.get("transcript_path"), answered=answered)
    session = str(d.get("session_id") or "none")[:100]
    use = str(d.get("tool_use_id") or "")[:100] or None
    counted = [x for x in lines if not budget.is_job(x) and type(x.get("max_uses")) is int
               and any(covers(x, a) for a in wanted)]
    # held from the count to the note, so that two sessions cannot both take the last use
    with noted(counted) as pending:
        for k in list(pending):
            pending[k] = [n for n in pending[k] if time.time() - n[1] <= PENDING]
            if not pending[k]:
                del pending[k]
        take = []
        for action in wanted:
            fits = [x for x in lines if covers(x, action)]
            mine = [state(x, record, d.get("transcript_path"), session, pending, use, answered) for x in fits]
            if not mine:
                out.append(("no-budget", "Action", broken or "no budget line covers %s." % action[:60],
                            'Ask for one with python3 "%s" ask --for "WHAT" --tokens N --until YYYY-MM-DD (--dollars N may stand '
                            'for --tokens N), or the person adds a line to .rulestop/budget.json.' % command()))
                continue
            fine = [note for problem, note in mine if not problem]
            take += [x for x, (problem, _) in zip(fits, mine) if not problem and x in counted]
            if not fine:
                needed(d, [str(x.get("id")) for x in lines
                           if budget.is_job(x) and not x.get("approved_by") and covers(x, action)])
                check, why = mine[0][0]
                more = [x for x in lines if budget.is_job(x) and covers(x, action) and budget.unused_round(x)]
                way = second_round(more[0]) if check == "past-limit" and more else (
                    "Finish without it: do what is left with your own tools, which this does not stop, and say what was left "
                    "out. To pay for more, the person approves a new job line or changes this one. To see the lines: "
                    'python3 "%s"' % command())
                out.append((check, "Action", why + ".", way))
            for x in fits if fine else []:   # another line lets it go: the broken one is said all the same
                if no_limit(x) and not x.get("closed"):
                    out.append(("no-budget", "Note", no_limit(x) + ".", "Put its figure right.", "watch"))
            for x in fits:                   # said, never stopped: the figure is there, and is not all of it
                missing = budget.is_job(x) and x.get("approved_by") and budget.uncounted(x)
                if missing:
                    out.append(("not-known", "Note", missing, "Look at that tool's own usage page.", "watch"))
            if fine and all(fine):
                check, why, own = fine[0]
                fix = "Finish the part in hand."
                if check == "not-known":
                    fix = ("Look at your account before spending more. For a job line, fill in .rulestop/prices.json "
                           '(python3 "%s" prices) or ask for a limit in tokens.' % command())
                out.append((check, "Action" if why.startswith("what job") else "Note", why + ".", fix, own))   # unmeasured: stopped on stop
        # a refused call does not run, so it holds nothing
        if session != "none" and (packs.mode("money") != "block" or not any(f[0] in ("no-budget", "past-limit", "past-date")
                                                                            for f in out)):
            for x in take:
                pending.setdefault(line_key(x), []).append([session, time.time()] + ([use] if use else []))
    return out


def command():
    return os.path.join(lib.PLUGIN, "scripts", "budget.py").replace("\\", "/")


def second_round(line):
    """What to do at the limit of a job whose second round was approved and not started. Closing it would lose it."""
    return ('A second round was approved with this job: start it with %s . Go on within the new '
            "limit, and do not close the job first." % behind.line("budget.py", "fixes", str(line.get("id"))))


def handover():
    """With the handover pack on, where that is to be written."""
    if "handover" not in packs.on():
        return ""
    script = os.path.join(lib.PLUGIN, "scripts", "handover.py").replace("\\", "/")
    return ' in the handover file (python3 "%s" new makes it; fill in each part)' % script


def answers(d, text):
    """The text the money keeper gave, also when it was handed back by a tool instead of as its last words."""
    said = [text]
    for line in lib.read(d.get("agent_transcript_path") or "").split("\n"):
        try:
            for c in json.loads(line)["message"]["content"]:
                if c.get("type") == "tool_use" and c.get("name") == "SubagentHandback":
                    said.append(str(c["input"].get("message") or ""))
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return "\n".join(said)


def keeper_answer(d, text):
    """Record the approvals in the money keeper's own answer, up to the most the person allows."""
    if not keeper_unchanged():
        return
    for job in dict.fromkeys(re.findall(r"(?m)^\W*APPROVE (J-\d+)\W*$", answers(d, text))):
        line = next((x for x in budget.lines()[0] if x.get("id") == job and budget.is_job(x)), None)
        if line and budget.whole(line) is not None and budget.whole(line) <= keeper_limit(line):
            lib.log("money", "approved", budget.approve(job, "money keeper"))
    said = answers(d, text)
    for found in re.finditer(r"(?m)^\W*REFUSE (J-\d+)\b[ \t:,.\u2014-]*(.*)$", said):
        job, why = found.group(1), found.group(2).strip()
        if not why.strip("*_` "):                      # the reason is on a line under it, unless that decides a job
            below = said[found.end():].strip().split("\n")[0].strip()
            why = "" if re.match(r"\W*(APPROVE|REFUSE) J-\d", below) else below
        lib.log("money", "refused", budget.refuse(job, "money keeper", why or "no reason given"))


# ---------- how a figure is paid ----------
FIGURE = later(r"(?i)(?<![\w$])(?:US|CA|AU)?[$\u20ac\u00a3\u00a5\u20b9]\s?\d[\d,]*(?:\.\d+)?|\b(?:USD|EUR|GBP)\s?\d[\d,]*(?:\.\d+)?|"
               r"(?<![\w.])\d[\d,]*(?:\.\d+)?\s?(?:\u20ac|(?:US\s)?(?:dollars?|euros?|cents?|USD|EUR|GBP)\b)")
HOW = later(r"(?i)\bplan(?:['\u2019]?s)?\s+(?:\w+\s+)?allowance\b|\ballowance\s+of\s+(?:the|your)\s+plan\b|"
            r"\b(?:covered\s+by|paid\s+by|included\s+in|part\s+of|out\s+of|from|on|within)\s+(?:the|your|my|our)\s+(?:\w+\s+)?"
            r"(?:plan|subscription)\b|\breal\s+(?:dollars?|money|euros?|pounds|cents|cash)\b|\bout[\s-]of[\s-]pocket\b|"
            r"\b\d[\d,.]*\s?(?:US\s)?(?:dollars?|euros?|cents?),?\s+real\b(?!\s+[a-z])|"
            r"\b(?:charged|billed)\s+to\s+(?:the|your|a)\s+(?:\w+\s+)?(?:card|account)\b|\bpay[\s-]as[\s-]you[\s-]go\b")
NOTHING = later(r"(?i)\bno\s+(?:real\s+)?money\s+(?:was\s+|has\s+been\s+)?spent\b")
FOR_ALL = later(r"(?i)\b(?:all|every|each|both|these|the)\s+(?:of\s+)?(?:the\s+|these\s+)?(?:money\s+|dollar\s+)?"
                r"(?:figures?|amounts?|sums?|costs?|prices?|dollars)\b")
NOT_ITS_OWN = later(r"(?s)```.*?(?:```|\Z)|`[^`\n]*`|\"[^\"\n]*\"|\u201c[^\u201d\n]*\u201d|(?m:^\s*>[^\n]*$)")


def unpaid_figures(text):
    """The money figures that do not say how they are paid: not in their own sentence, nor in the one after it ("That is
    real dollars"), the head of their table, the line above their list, or a sentence that speaks of all figures. Code
    and quoted words are not the answer's own figures."""
    out, above, head = [], "", ""
    text = NOT_ITS_OWN.sub(" x ", text)
    sentences = [re.split(r"(?<=[.!?])\s+", line) for line in text.split("\n")]
    if any(HOW.search(s) and FOR_ALL.search(s) and not FIGURE.search(s) for line in sentences for s in line):
        return []
    for line, parts in zip(text.split("\n"), sentences):
        row, item = line.lstrip().startswith("|"), re.match(r"\s*(?:[-*+]|\d+[.)])\s", line)
        head = (head or line) if row else ""
        for k, part in enumerate(parts):
            after = parts[k + 1] if k + 1 < len(parts) else ""
            told = [part, head, above if row or item else ""]
            told += [after] if re.match(r"(?i)(?:that|this|it|these|those|both|they)\b", after) else []
            if not any(HOW.search(t) for t in told):
                nothing = any(NOTHING.search(t) for t in told)      # "no money was spent" speaks for a zero only
                out += [m.group(0).strip() for m in FIGURE.finditer(part)
                        if not (nothing and not re.search(r"[1-9]", m.group(0)))]
        if line.strip() and not row and not item:
            above = line
    return list(dict.fromkeys(out))


def how_paid(d, text):
    """Sent back once for each answer: the try after that goes, whatever it says."""
    if packs.settings("money").get("say_how_paid") is not True:
        return []
    found = unpaid_figures(text)
    with lib.State("money-" + str(d.get("session_id") or "none")) as st:
        if st.pop("paid_back", False) and d.get("stop_hook_active") is not False or not found:
            return []
        st["paid_back"] = packs.mode("money") == "block"
    return [("how-paid", "the answer gives %s and does not say how that is paid" % ", ".join(found[:4]), None,
             "Say with each figure whether it is the plan's allowance or real dollars; where you do not know, say that "
             "plan's allowance or real dollars is not known.")]


def stop(d, text):
    """At the end of an answer: an open job near or at its limit, or waiting, is said once each. A waiting one holds
    the answer only in the session that asked for it or needed it; elsewhere the person is told beside the answer."""
    if d.get("hook_event_name") == "SubagentStop":
        if d.get("agent_type") == "money-keeper":
            keeper_answer(d, text)
        return []
    jobs = [x for x in budget.lines()[0] if budget.is_job(x) and not x.get("closed")]
    fine = [str(x.get("covers") or "") for x in jobs if job_state(x, d.get("transcript_path"))[0] is None]
    # a job still waiting says nothing while an approved one covers the same work
    jobs = [x for x in jobs if x.get("approved_by") or not {"", str(x.get("covers") or "")} & set(fine)]
    out, beside_it = how_paid(d, text), []
    record = calls(d.get("transcript_path"))
    with lib.State("money-" + str(d.get("session_id") or "none")) as st:
        for x in jobs:
            problem, note = job_state(x, d.get("transcript_path"))
            found = problem or (note[:2] if note and note[0] == "near-limit" else None)
            if not found:
                continue
            more = found[0] == "past-limit" and budget.unused_round(x)
            mark = "%s %s%s" % (x.get("id"), found[0], " round" if more else "")   # the limit after it is said again
            # with no record to read it cannot be told who asked for it, so it holds as before
            if not x.get("approved_by") and found[0] == "no-budget" and record is not None \
                    and str(x.get("id")) not in st.get("needed", []) and not made(x.get("id"), record):
                if mark + " beside" not in st.get("said", []):
                    st["said"] = st.get("said", []) + [mark + " beside"]
                    beside_it.append('%s. To approve it, in your own terminal: %s'
                                     % (found[1], behind.line("budget.py", "approve", str(x.get("id")))))
                continue
            if mark in st.get("said", []):
                continue
            st["said"] = st.get("said", []) + [mark]
            fix = {"past-limit": "Stop this job: write what is done and what is not%s, then close it with "
                                 '%s . More needs a new line the person approves.'
                                 % (handover(), behind.line("budget.py", "close", str(x.get("id")))),
                   "near-limit": "Finish the part in hand and start nothing new.",
                   "no-budget": 'The person approves it in their own terminal: %s' % behind.line("budget.py", "approve", str(x.get("id"))),
                   "past-date": "Close it, or ask for a new line."}[found[0]]
            if more:
                fix = second_round(x)
            if found[0] == "no-budget" and keeper_unchanged() and budget.whole(x) is not None \
                    and budget.whole(x) <= keeper_limit(x):
                fix = "Start the money-keeper helper with only the job's id as its prompt, or the person approves it."
            if found[0] == "no-budget" and not x.get("approved_by"):
                fix = ("Give the person the answer to what they asked first and in full, then one line about the job. "
                       + fix)
            out.append((found[0], found[1], None, fix))
    if beside_it:              # shown to the person with this answer; the agent is not sent back for it
        with lib.State("unchecked-" + str(d.get("session_id") or "none")) as st:
            st["notes"] = st.get("notes", []) + beside_it
    return out
# rulestop: whole
