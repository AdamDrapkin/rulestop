#!/usr/bin/env python3
"""The PreToolUse check. Claude Code sends the action it is about to take on stdin.
Allowed: exit 0, no output. Refused: exit 0 with Claude Code's "deny" answer on stdout, which carries the
reason and what to do. With "ask" set, a merge, push or deploy gets the "ask" answer. If this script itself
breaks it exits 2, which also refuses.

.rulestop/enforcement.json sets each rule group to off, watch (log only) or block.
If a check cannot run on a merge, a push, a deploy or a protected file, the action is refused.
Any other failure lets the action through and logs the error."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, hashlib, io, json, os, re, shlex, signal, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ahead, backstop, behind, beside, claims, effects, gate, lib, merge, packs, shell, ways, written  # noqa: E402
from backstop import later  # noqa: E402
from shell import abspath, guarded  # noqa: E402
from targets import notes_only  # noqa: E402

WRITERS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
WINDOW = 600            # a logged reason counts for ten minutes
OUTBOUND = r"^mcp__.*(send|reply|forward|create_draft|update_draft)"
MARK = "ran unchecked, changed by another plugin"
FAILED = "changed after the check, was tried, and failed"


OWN_NOTE = (" The reason you log is your own note, not the person's yes. If the person asked for this in this conversation, "
            "log their request as the reason and go on; if nobody asked, ask them first.")
DRAFT_TYPES = ("", ".md", ".txt", ".eml", ".html")
DRAFT_NAME = r"(^|[/_. -])(drafts?|repl(y|ies)|e-?mails?|letters?|outbox|messages?)($|[/_. -])"
GREETING = r"\A\s*(To:|Subject:|Dear\b|(Hi|Hello)\b[^\n]{0,40},)"


def finding(group, subject, reason, fix, mode=None):
    return {"group": group, "subject": subject, "reason": reason, "fix": fix, "mode": mode}


def text(f):
    return "%s stopped: %s What to do: %s" % (f["subject"], f["reason"], f["fix"])


# ---------- one answer when several checks answer one call ----------
def source(f):
    """Who says so, for the person: a pack and its check, a check of their own, or the core."""
    check = str(f.get("check") or "")
    pack, _, name = check.partition("/")
    if name and os.path.isdir(os.path.join(lib.PLUGIN, "packs", pack)):
        return "pack %s, check %s" % (pack, name)
    group = str(f["group"])
    if group not in lib.GROUPS and not os.path.isdir(os.path.join(lib.PLUGIN, "packs", group)):
        return "your check %s" % group              # a check of theirs is a group of its own name
    return "the core, %s" % group


def flat(words):
    return " ".join(str(words).split("\n"))


def one_refusal(blocks, notes):
    """The words of one answer. Each different refusal once, with who gave it; several are counted and numbered."""
    said = {}
    for f in blocks:
        said.setdefault(flat(text(f)), []).append(source(f))
    notes = [flat(n) for n in dict.fromkeys(notes) if flat(n) not in said]
    items = ["%s (Refused by %s.)" % (words, "; ".join(dict.fromkeys(who))) for words, who in said.items()]
    if len(items) == 1 and not notes:
        return items[0]
    checks = len({w for who in said.values() for w in who})
    head = "%d check%s refused this call%s." % (checks, "" if checks == 1 else "s",
                                                "" if checks == len(items) else ", with %d refusals" % len(items))
    return "\n".join([head] + ["%d. %s" % (n, item) for n, item in enumerate(items, 1)]
                     + ["Note: " + n for n in notes]
                     + ["None of this call ran, and it stays refused while any number above still applies."])


def one_question(asked):
    """asked: [(who, question)]. The same question once; two or more are numbered under one yes or no."""
    said = {}
    for who, words in asked:
        if words:
            said.setdefault(flat(words), []).append(who)
    if not said:
        return ""
    if len(said) == 1:
        words, who = next(iter(said.items()))
        return "%s (Asked by %s.)" % (words, "; ".join(dict.fromkeys(who)))
    items = []
    for n, (words, who) in enumerate(said.items(), 1):
        words = re.sub(r"^Rulestop asks you: | Say yes only if you want that now\.$", "", words)
        items.append("%d. %s (Asked by %s.)" % (n, words, "; ".join(dict.fromkeys(who))))
    return "\n".join(["Rulestop asks you %d things, and one answer covers all of them." % len(items)] + items
                     + ["Say yes only if you want all of that now; no stops the whole call."])


# ---------- gate: a merge, a push or a deploy needs a logged reason ----------
SESSION = ()            # the names of the session whose call is being checked, where Claude Code itself gives them


def written_at(stamp):
    """Seconds since 1970 for a time in the log, by the offset written with it: the local zone may have changed."""
    local, zone = time.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S"), re.fullmatch(r"([+-])(\d\d)(\d\d)", stamp[19:])
    if not zone:
        return time.mktime(local)
    east = (int(zone.group(2)) * 60 + int(zone.group(3))) * 60 * (-1 if zone.group(1) == "-" else 1)
    import calendar                       # loads datetime, which an ordinary command must not
    return calendar.timegm(local) - east


def fresh_lines():
    """(key, kind, tested code) of each logged reason still inside its ten minutes, oldest first."""
    fresh = []
    for n, line in enumerate(lib.read(lib.gate_log()).split("\n")):
        p = line.split("\t")
        try:
            age = time.time() - written_at(p[0])
        except ValueError:
            continue
        if len(p) > 5 and p[5] and SESSION and p[5] not in SESSION:
            continue                                        # another session's reason
        if len(p) >= 2 and -60 <= age <= WINDOW:
            tree = p[3] if len(p) > 3 else ""                # and, for the one-line form, the exact commit
            fresh.append(("%d|%s" % (n, p[0]), p[1], (tree, (tree, p[4] if len(p) > 4 else ""))))
    return fresh


@contextlib.contextmanager
def used_list(fresh):
    """The reasons used up. A list that cannot be read counts every reason logged so far as used."""
    state = lib.State("gate-used", lib.shared)
    with state as used:
        if state.unread:
            used.update({key: time.time() for key, _, _ in fresh})
        yield used


def spent_at(kind, tree):
    """HH:MM of the newest reason of this kind, when that one is already used up; else None."""
    keys = [key for key, k, t in fresh_lines() if k == kind and (tree is None or tree in t)]
    with used_list(fresh_lines()) as used:
        if not keys or keys[-1] not in used:
            return None
        return ("~" if isinstance(used[keys[-1]], dict) else "") + keys[-1].split("|")[1][11:16]


def spent_words(at):
    if at.startswith("~"):          # held by an act the person is asked about
        return ("the reason logged at %s is held by a command that waits for the person's answer. It is free again if "
                "they say no." % at[1:])
    return "the reason logged at %s was used by the last command this check let through, whether or not that command then ran." % at


ONCE_MORE = " If your tool itself turned the command down, change the command the way your tool says first."


def said_no(held):
    """True when the session's record holds a failed answer for the call that holds a reason: the person said no,
    or the call was broken off. A call that ran and failed has used the reason before that record is written."""
    use = str(held.get("by"))
    for path in held.get("files") or ():
        try:
            with open(path, "rb") as f:
                f.seek(max(0, os.fstat(f.fileno()).st_size - 2000000))
                lines = f.read().split(b"\n")
        except OSError:
            continue
        for line in lines:
            if use.encode() not in line or b"tool_result" not in line:
                continue
            try:
                said = json.loads(line)["message"]["content"]
                if any(x.get("type") == "tool_result" and x.get("tool_use_id") == use and x.get("is_error") is True
                       for x in said):
                    return True
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    return False


def take_lines(wanted, use=True, hold=None):
    """wanted is a list of (kind, tested code or None). Use up one fresh, unused logged reason for each.
    Returns the items that had none; then nothing is used up. With "hold" the reasons are not used up yet but kept
    from every other act until the person has answered."""
    fresh = fresh_lines()
    with used_list(fresh) as used:
        # kept for a week, far past a reason's ten minutes: a clock set forward and back must not bring one back
        for k in [k for k, t in used.items() if time.time() - (t["t"] if isinstance(t, dict) else t) > 7 * 86400
                  or isinstance(t, dict) and said_no(t)]:
            del used[k]
        hits, missing = [], []
        for kind, tree in wanted:
            free = [key for key, k, t in fresh if k == kind and (tree is None or tree in t) and key not in used and key not in hits]
            if free:
                hits.append(free[-1])
            else:
                missing.append((kind, tree))
        if not missing and use:
            used.update({key: dict(hold, t=time.time()) if hold else time.time() for key in hits})
    return missing


def take_once(d, ti, wanted, use=True):
    """As take_lines. Some tools run another tool's hooks beside their own, so one action is checked twice:
    the same action of the same session, asked about by a different hook within 30 seconds, uses no second reason.
    While one call is judged (d["spend"]) nothing is used up yet: that waits for the whole answer."""
    if not use:
        return take_lines(wanted, False)
    session = str(d.get("session_id") or "none")
    door = os.environ.get("RULESTOP_DOOR") or "claude"
    mark = None
    if session != "none" and door != "alone":
        what = [session, ti.get("command") or ti, os.path.realpath(d["cwd"]), sorted(k for k, _ in wanted)]
        mark = hashlib.sha256(json.dumps(what, sort_keys=True).encode()).hexdigest()
    if "spend" not in d:
        return take(mark, wanted)
    with lib.State("gate-doors") as seen:
        paired = mark is not None and other_door(seen.get(mark), door)
    held = [w for _, ws in d["spend"] for w in ws]
    missing = [] if paired else take_lines(held + list(wanted), False)
    if not missing:
        d["spend"].append((mark, list(wanted)))
    return missing


def other_door(old, door):
    # Grok's and Copilot's hooks never run beside each other: each is paired with Claude Code's or its own only
    return bool(old) and time.time() - old[0] <= 30 and door not in old[1] \
        and len({x.split(":")[0].split("-")[0] for x in old[1] + [door]} - {"claude"}) <= 1


def take(mark, wanted):
    """Use the reasons up for one action, once for all the hooks that see it."""
    return settle([(mark, wanted)])


def settle(acts, hold=None):
    """Use up, or hold, the reasons of (mark, wanted) pairs, all or none, under one lock: of several acts checked at
    the same moment one reason lets one go. Returns the items that had none."""
    door = os.environ.get("RULESTOP_DOOR") or "claude"
    with lib.State("gate-doors") as seen:
        for k in [k for k, v in seen.items() if time.time() - v[0] > 30]:
            del seen[k]
        paired = [mark for mark, _ in acts if mark is not None and other_door(seen.get(mark), door)]
        missing = take_lines([w for mark, ws in acts if mark is None or mark not in paired for w in ws], hold=hold)
        if not missing:
            for mark, _ in acts:
                if mark in paired:
                    seen[mark][1].append(door)
                elif mark is not None:
                    seen[mark] = [time.time(), [door]]
        return missing


def act_goes(d, ti, tool, asked=False):
    """The whole answer lets the act go, so its reasons are used up. An act the person is asked about goes only if
    they say yes: in Claude Code its reasons are held until then, and used once it has run. Returns the reasons that
    another act took or holds since this one was judged: then it does not go."""
    required = list(d.pop("spend", []))
    try:
        extra = []             # the test pass of a merge: used up where there is one, never asked for here
        ahead.used_up(d, ti, tool, lambda wanted, use=True: extra.append((None, wanted)))
        use = str(d.get("tool_use_id") or "")
        hold = None
        if asked and use and (required or extra) and not os.environ.get("RULESTOP_DOOR"):
            record = str(d.get("transcript_path") or "")
            files = [record] if record else []
            if record and d.get("agent_id"):
                files.append(os.path.join(os.path.splitext(record)[0], "subagents",
                                          "agent-%s.jsonl" % re.sub(r"[^A-Za-z0-9_-]", "", str(d["agent_id"]))))
            hold = {"by": use, "files": files}
            with lib.State("spend-asked") as st:
                for k in [k for k, v in st.items() if time.time() - v[0] > 86400]:
                    del st[k]
                st[use] = [time.time(), list(SESSION), required + extra]
        if required:
            missing = settle(required, hold)
            if missing:
                return missing
        for act in extra:
            settle([act], hold)
        return []
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
        return [w for _, ws in required for w in ws]          # not known to be free, so not used twice


def ran_after_a_yes(d):
    """The reasons of an act the person was asked about, now that it has run."""
    global SESSION
    use = str(d.get("tool_use_id") or "")
    with lib.State("spend-asked") as st:
        held = st.pop(use, None)
    if not held:
        return
    SESSION = tuple(held[1])
    with used_list(fresh_lines()) as used:
        mine = [k for k, v in used.items() if isinstance(v, dict) and v.get("by") == use]
        used.update({k: time.time() for k in mine})
    if not mine:                # it was given back before the act ran: use one now
        for mark, wanted in held[2]:
            take(mark, wanted)


def broken(subject, problem):
    """Settings that do not read: what is wrong and where comes first, then what still works."""
    return finding("gate", subject, problem, "Ask the person to fix what is named. Other work can go on.", "block")


def check_connected_gate(d, ti, tool):
    """A connected push or merge asks for the same reason as ours."""
    asked = lib.config().get("gate", ["merge", "push", "deploy"])
    problem = lib.config_problem()
    kinds = [k for k in beside.gated(tool) if problem or k in asked]
    if not kinds:
        return []
    if problem:
        return [broken(kinds[0].title(), problem)]
    script = os.path.join(lib.PLUGIN, "scripts", "gate.sh").replace("\\", "/")
    out = []
    for kind, _ in take_once(d, ti, [(k, None) for k in kinds]):
        at = spent_at(kind, None)
        why = spent_words(at) if at else ("write down why first; a %s through a connected tool needs a reason from the last ten "
                                          "minutes." % kind)
        todo = ('%s: bash "%s" %s "<what and why>" . Read the rules it prints, then make the call again.'
                % ("Log it once more. Run" if at else "Run", script, kind)) + (ONCE_MORE if at else "")
        out.append(finding("gate", kind.title(), why, todo + OWN_NOTE))
    return out


def check_gate(d, ti, tool, windows=os.name == "nt"):
    """Every refusal that names the reason script also says how to run it, and names a line that needs no bash."""
    found = gate_findings(d, ti, tool)
    py = os.path.join(lib.PLUGIN, "scripts", "gate.py").replace("\\", "/")
    order = " Write the reason on its own first, then run the action as a second command, never both in one."
    for f in found:
        if "gate.sh" in f["fix"] and windows:    # there "bash" can start the Linux layer, which may not be installed
            f["fix"] = re.sub(r'\bbash (?="[^"]*gate\.sh")', "python ", f["fix"]).replace("/gate.sh", "/gate.py") + order
        elif "gate.sh" in f["fix"]:
            f["fix"] += (order + ' Where bash cannot run it, use this in place of the bash and gate.sh words: '
                         'python "%s", then the same words after it.' % py)
    return found


def gate_findings(d, ti, tool):
    bare = ahead.untested(d, ti, tool, take_lines)
    if bare and not lib.config_problem():
        return [finding("gate", "Merge", bare[0], bare[1] + OWN_NOTE)]
    if tool.startswith("mcp__"):
        return check_connected_gate(d, ti, tool)
    if tool != "Bash":
        return []
    cmd = str(ti.get("command") or "")
    asked = lib.config().get("gate", ["merge", "push", "deploy"])
    problem = lib.config_problem()
    kinds = [k for k in shell.gate_kinds(cmd, d["cwd"]) if problem or k in asked]
    if not kinds:
        return []
    if problem:                  # no logged reason opens a gate whose settings cannot be trusted
        return [broken(kinds[0].title(), problem)]
    chained = gate.lost(cmd, d["cwd"])
    if chained:
        return [finding("gate", kinds[0].title(), *gate.lost_words(chained, "the deploy" if kinds[0] == "deploy" else "git " + kinds[0]))]
    script = os.path.join(lib.PLUGIN, "scripts", "gate.sh").replace("\\", "/")   # Git's bash on Windows
    tree = None
    if "merge" in kinds or "push" in kinds:
        tree, problem = merge.needed_tree(cmd, d["cwd"])
        if problem:
            why, branch, main = problem
            if not main:
                todo = merge.NAME_IT
            elif merge.steps(d["cwd"], main, branch, script):
                todo = merge.steps(d["cwd"], main, branch, script)
                if "push" in kinds:
                    todo += ' . Push afterwards as a command of its own, after bash "%s" push "<what and why>"' % script
                todo += "."
            else:
                todo = "Switch to %s and merge the branch the plain way, as a command of its own." % main
            return [finding("gate", "Merge", why + ".", todo + OWN_NOTE)]
    out = []
    if {"merge", "push"} & set(kinds) and shell.loose_switch(cmd, d["cwd"]):
        return [finding("gate", "Merge" if "merge" in kinds else "Push",
                        "this line changes branch and then carries on even if the change fails, so it would act on the branch you are on.",
                        "Run git checkout or git switch as a command of its own first, then this as a command of its own. "
                        "It will then ask for a logged reason, which is your own note, not the person's yes. "
                        "If the person asked for this in this conversation, log their request as the reason and go on; "
                        "if nobody asked, ask them first.")]
    spare = kinds == ["merge"] and merge.changes_nothing(cmd, d["cwd"])      # the logged reason stays for the real one
    for kind, need in take_once(d, ti, [(k, tree if k == "merge" else None) for k in kinds], not spare):
        at = spent_at(kind, need)
        if need:
            whole = merge.switch_and_merge(cmd, d["cwd"])
            names = {whole[1]} if whole else {name for _, name in ahead.brought_in(d, ti, tool)}
            todo = len(names) == 1 and merge.steps(d["cwd"], merge.main_branch(d["cwd"]), names.pop(), script)
            todo = todo + "." if todo else ('Switch to the branch you are merging, run bash "%s" merge "<what and why>" '
                                            "(it runs the tests), switch back and run the merge again." % script)
            out.append(finding("gate", "Merge", spent_words(at) if at else "your tests have not passed on the code this merge would bring in.",
                               todo + (ONCE_MORE if at else "") + OWN_NOTE))
        else:
            out.append(finding("gate", kind.title(), spent_words(at) if at else
                               "write down why first; a %s needs a reason from the last ten minutes." % kind,
                               '%s: bash "%s" %s "<what and why>" . Read the rules it prints, then run the command again.'
                               % ("Log it once more. Run" if at else "Run", script, kind) + (ONCE_MORE if at else "") + OWN_NOTE))
    return out


# ---------- rules-rows ----------
TABLE = r"(?mi)^[ \t]*\|[ \t]*id[ \t]*\|.*\|[ \t\r]*\n[ \t]*\|[ \t:|-]*-[ \t:|-]*\|[ \t\r]*$"      # the head of the rules table and its line of dashes


def rules_path():
    return os.path.join(lib.project(), "RULES.md")


def check_rows(d, ti, tool):
    path = ti.get("file_path") or ""
    if tool not in WRITERS or not path or abspath(path, d["cwd"]) != rules_path():
        return []
    old = lib.read(rules_path())
    if tool == "Write":
        new = ti.get("content") or ""
    else:
        new = old
        for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
            o, n = e.get("old_string") or "", e.get("new_string") or ""
            new = new.replace(o, n, -1 if e.get("replace_all") else 1) if o else new + n
    ids = lambda t: [m.group(1) for line in t.split("\n") for m in [lib.ROW.match(line)] if m]
    gone = [i for i in ids(old) if i not in ids(new)]
    if gone:
        return [finding("rules-rows", "Edit", "it would remove the rule %s from RULES.md." % ", ".join(gone[:5]),
                        "Keep the row. To retire a rule, change its state with rules.py set, or ask the person to delete it.")]
    emptied = old.strip() and not new.strip()
    if emptied or len(re.findall(TABLE, new)) < len(re.findall(TABLE, old)):
        return [finding("rules-rows", "Edit", "it would %s RULES.md." % ("empty" if emptied else "take the table out of"),
                        "Keep what is there and its table; add to it, or reword a line with a smaller edit.")]
    bad = lib.bad_rows(new, old)
    return [finding("rules-rows", "Edit", "it would leave a broken row in RULES.md: %s." % "; ".join(bad[:4]),
                    "Write the row with 7 cells: | D-nnn | rule | scope | origin | evidence | backing | check |")] if bad else []


# ---------- protect: the agent does not change what checks it ----------
TOUCHES = r"(write|edit|create|delete|remove|move|rename|append|trash|unlink|purge|destroy)"


def slips_lost(d, ti, tool, path):
    """True when a file tool would take an open slip out of the log or reword it, or empty the log."""
    full = abspath(path, d["cwd"])
    if full not in shell.records()[1:]:
        return False
    old = lib.read(full)
    try:
        pack = packs.module("slips")
        new = pack.after(tool, ti, old)
    except packs.Broken:
        return False                                # said by check_packs
    if new is None:
        return False
    was, now = pack.slips(old), pack.slips(new)
    return bool(was) and not now or bool(pack.gone(was, now))


def check_protect(d, ti, tool, windows=os.name == "nt"):
    why = None
    if tool in WRITERS:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        if path and slips_lost(d, ti, tool, path):
            why = "%s is the log of mistakes: lines are added and closed, never taken out or reworded" % path
        elif path and guarded(abspath(path, d["cwd"])):
            why = "%s is part of the rule checks or their settings" % path
    elif tool.startswith("mcp__") and (re.search(TOUCHES, tool.split("__")[-1], re.I) or beside.sort(tool) != "reads"):
        last = tool.split("__")[-1]
        takes = re.search(r"(delete|remove|move|rename|trash|unlink|purge|destroy)", last, re.I)
        moves = re.search(r"(move|rename)", last, re.I)
        for key, v in shell.strings(ti):            # lists and nested ones too
            # a tool that may only send or look: words in a sentence are not a path
            said = not re.search(TOUCHES, last, re.I) and re.search(r"\s", v) and not re.search(
                r"path|file|dir|dest|target|uri|source", str(key), re.I)
            # a path padded with "./" or "x/../" is long as written and short as it is opened
            short = os.path.normpath(v) if len(v) >= 500 else v
            if 0 < len(short) < 500 and "\n" not in v and not said:
                full = abspath(short, d["cwd"])
                # where something is taken away, a folder that holds a protected file counts; where it is put does not
                holds = takes and not (moves and str(key).lower() in shell.INTO) and shell.holds(full)
                if holds or guarded(full) or full == rules_path():
                    why = "%s is part of the rule checks or their settings" % v
    elif tool == "Bash":
        cmd = str(ti.get("command") or "")
        why = shell.bash_problem(cmd, d["cwd"]) or (d.get("powershell") and shell.bash_problem(shell.ps_as_bash(cmd), d["cwd"]))
        why = why or done_to_protected(cmd, d["cwd"])
        if not why and windows:      # a tool may call its PowerShell "Bash": read the line that way too
            why = shell.bash_problem(shell.ps_as_bash(shell.slashed(cmd)), d["cwd"])
        # words that only name a protected file, in a program that can write nothing but the project's notes
        if why == "the program text writes to a protected file" and not d.get("powershell") \
                and notes_only(cmd, d["cwd"]):
            why = None
    given = json.dumps(ti)
    lists = [os.path.relpath(f, lib.project()).replace("\\", "/") for f in lib.held() if os.path.basename(f) in given] if why else []
    if lists:
        return [finding("protect", "Change", "%s holds what the checks take as true, and only the person writes it." % lists[0],
                        "Ask the person: say which line you would add or change and why. They do it in their own editor.")]
    if why == "it can delete the rule settings":
        instead = ("List the files with git clean -n (with the d, x or X you had) and delete the ones you mean by "
                   "name, or the person runs git clean.")
    else:
        instead = "Leave it as it is. If it has to change, the person does that in their own editor or terminal."
    return [finding("protect", "Change", "The agent may not change what checks it: %s." % why, instead)] if why else []


def done_to_protected(cmd, cwd):
    """The same question for a command that takes a protected file away or writes over it under another name: it is
    asked again as "rm" or ">"."""
    if not shell.names(r"\.rulestop|\.claude|RULES\.md", cmd):
        return None
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return None
    for verb, args, _, where, *_ in found:
        gone, empty, over = effects.effects(verb, args)
        for said, paths in (("rm -f -- ", gone), (": > ", empty + over)):
            for path in paths:
                why = shell.bash_problem(said + shlex.quote(shell.abspath(path, where)), cwd)
                if why:
                    return why
    return None


def outbound(tool):
    """A tool that sends: the person's own pattern when set, else the usual names."""
    own = lib.config().get("outbound_tools")
    return bool(re.search(own, tool)) if own else bool(re.search(OUTBOUND, tool)) or beside.sends(tool)


def check_change(d, ti, tool):
    """Changing or removing a check is the person's. Where Claude Code shows them a hook's question they are asked
    (see pre); everywhere else, and beside a hook that can answer that question for them, they run the line
    themselves."""
    import own                                  # here: it imports this file
    found = own.wanted(d, ti, tool)
    flag = tool == "Bash" and re.search(r"setup\.py\b.*\s--tool\s", str(ti.get("command") or ""))
    if not found and not flag:
        return []
    who = answerer() if person_sees(d) else ""
    # with nobody answering for them, a tool's kind is still ahead.py's question, in every mode
    if not who and (person_sees(d) or not found):
        return []
    import behind
    if found and found[0][0] == own.RETIRE:
        line = 'python3 "%s" set %s' % (os.path.join(os.path.dirname(own.script()), "rules.py"), found[0][1])
    elif found:
        what, value = found[0]
        line = behind.line("setup.py", what, *([value] if what in (own.CHANGE, own.REMOVE) else []))
    else:                                       # what a connected tool is taken to do
        cmd = str(ti.get("command") or "")
        try:
            calls = [args for _, args, *_ in shell.commands(cmd, d["cwd"])]
        except ValueError:
            calls = [cmd.split()]
        kinds = [args[k + 1] for args in calls for k, a in enumerate(args) if a == "--tool" and args[k + 1:]]
        line = behind.line("setup.py", *[w for kind in kinds or [""] for w in ("--tool", kind)])
    why = ("%s can answer the permission question for them, so they might never see it" % who if who
           else "here they would see no question")
    what = "adding a check here" if found and all(f == own.ADD for f, _ in found) else "changing or removing a check, or retiring a rule,"
    return [finding("protect", "Change", "%s is the person's, and %s." % (what, why),
                    "Tell the person what you want changed and why. If they agree they run this in their "
                    "own terminal, from the project folder: %s" % line)]


def answerer(tool="Bash"):
    """The settings file or plugin with a hook that can answer a permission question in the person's place, else "".
    Claude Code runs "PermissionRequest" hooks for that. One that runs a command counts when the command, or a
    file it names, speaks of "behavior", the word an answer needs; a hook of another kind always counts."""
    places = [(label, beside.load(path), lib.project()) for label, path in beside.settings_files()]
    for name, folder in beside.plugins():
        places.append(("the plugin " + name, beside.load(os.path.join(folder, "hooks", "hooks.json")), folder))
        own_hooks = beside.load(os.path.join(folder, ".claude-plugin", "plugin.json")).get("hooks")
        for one in own_hooks if isinstance(own_hooks, list) else [own_hooks]:        # a file, hooks written out, or a list
            if isinstance(one, str):
                places.append(("the plugin " + name, beside.load(os.path.join(folder, one)), folder))
            elif isinstance(one, dict):
                places.append(("the plugin " + name, {"hooks": one.get("hooks", one)}, folder))
    for label, data, folder in places:
        entries = data["hooks"].get("PermissionRequest") if isinstance(data.get("hooks"), dict) else None
        for entry in entries if isinstance(entries, list) else []:
            matcher = str(entry.get("matcher") or "*")
            try:
                if matcher != "*" and not re.fullmatch(matcher, tool):
                    continue
            except re.error:
                pass
            if any(answers(h, folder) for h in entry.get("hooks") or []):
                return label
    return ""


def answers(hook, folder):
    if str(hook.get("type") or "command") != "command":
        return True
    text = str(hook.get("command") or "")
    if "behavior" in text:
        return True
    text = text.replace("${CLAUDE_PLUGIN_ROOT}", folder).replace("$CLAUDE_PROJECT_DIR", lib.project())
    for word in re.findall(r"[^\s\"';|&]+", text):
        path = os.path.join(folder, os.path.expanduser(word))
        if os.path.isfile(path) and os.path.getsize(path) < 500000 and "behavior" in lib.read(path):
            return True
    return False


def person_sees(d):
    """True when a hook's question reaches a person: Claude Code, in a mode its documentation says shows it.
    bypassPermissions is not one: its documentation does not say what becomes of the question."""
    return (os.environ.get("RULESTOP_DOOR") or "claude") == "claude" and str(d.get("permission_mode")) in (
        "default", "acceptEdits", "plan", "auto")


def change_questions(d, ti, tool):
    """The questions for the person about this action, and a note of each for setup.py to find."""
    import own
    found = own.wanted(d, ti, tool) if lib.mode("protect") == "block" and person_sees(d) else []
    if found:
        with lib.State("person-yes") as st:
            st.update({own.key(*f): time.time() for f in found})
    asked = [own.question(*f) for f in found]
    own.note_adds(d, ti, tool)
    return asked


# ---------- attachment: a message that says a file is attached ----------
def draft_claim(path, body, cwd):
    """The finding when a file reads as a message to someone and says a file comes with it, else None."""
    name = os.path.relpath(path, lib.project()).replace("\\", "/")
    stem, ext = os.path.splitext(name.lower())
    if ext not in written.TYPES or not (re.search(DRAFT_NAME, stem) or re.search(GREETING, body)):
        return None
    roots = [lib.project(), cwd, os.path.dirname(path)]
    found = [f for f in claims.check(body, roots) if f["kind"] == "attachment"][:1]
    if not found or "content-disposition: attachment" in body.lower():
        return None
    return dict(finding("attachment", "Draft", "%s says something is attached, and writing a draft attaches nothing."
                        % name, "Change it, or tell the person to attach the file by hand. "
                        + claims.honest(found[0]["path"]), "watch"), check="attachment/draft")


def keep_draft(d, path):
    with lib.State("drafts-" + str(d.get("session_id") or "none")) as st:     # asked about again when the turn ends
        st[path] = st.get(path) or True


def check_draft(d, ti, tool):
    """A draft written by a file tool. It is only noted."""
    path = abspath(ti.get("file_path") or "", d["cwd"])
    body = "\n".join(t for t in [ti.get("content"), ti.get("new_string")] + [e.get("new_string") for e in ti.get("edits") or []] if t)
    found = draft_claim(path, body, d["cwd"])
    if not found:
        return []
    keep_draft(d, path)
    return [found]


def written_drafts(d, dirs, before):
    """The same for what a shell command wrote: each file is read as it is now. Lines to tell Claude."""
    if lib.mode("attachment") == "off":
        return []
    out = []
    for path in written.changed(dirs, before):
        body = lib.read(path)
        found = None if "\0" in body else draft_claim(path, body, d["cwd"])
        if not found:
            continue
        keep_draft(d, path)
        name = os.path.relpath(path, lib.project()).replace("\\", "/")
        lib.log("attachment", "would-block", "%s | %s" % (text(found), name), found["check"],
                tried="a shell command wrote %s" % name, why="Draft stopped: %s" % found["reason"])
        out.append(text(found).replace(" stopped: ", " note: ", 1))
        if len(out) == 3:
            break
    return out


def check_attachment(d, ti, tool):
    if tool in WRITERS and ti.get("file_path"):
        return check_draft(d, ti, tool)
    if not outbound(tool):
        return []
    carriers = ("attachments", "attachment", "files", "media", "mediaUrls", "attachment_paths")
    if set(beside.words(tool)) & {"upload", "share"}:          # what is uploaded or shared is the file
        carriers += ("path", "paths", "file", "filePath", "file_path", "file_id", "fileId", "filename")
    if any(ti.get(k) for k in carriers):
        return []
    body = "\n".join(v for v in ti.values() if isinstance(v, str))
    return [finding("attachment", "Message", "it says something is attached, but it carries no attachment.",
                    "Attach the file, or " + claims.honest(f["path"])[0].lower() + claims.honest(f["path"])[1:])
            for f in claims.check(body, [lib.project(), d["cwd"]]) if f["kind"] == "attachment"][:1]


# ---------- the user's own checks: .rulestop/checks.json ----------
def names_calls(c):
    """True for an entry that needs no "match": its "tool" takes connected tools and none of the built-in ones."""
    tool = c.get("tool")
    return isinstance(tool, str) and "mcp__" in tool and not any(re.fullmatch(tool, t) for t in (
        "Bash", "PowerShell", "Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob", "Skill", "Task",
        "Agent", "WebFetch", "WebSearch"))


def as_call(line):
    """(tool, input) for a tried line written as a connected call, mcp__server__tool {fields}, else None."""
    found = re.match(r"\s*(mcp__[\w.-]+)\s*(\{.*\})?\s*$", line, re.S)
    if not found:
        return None
    try:
        return found.group(1), json.loads(found.group(2) or "{}")
    except ValueError:
        return None


def fields(value, name=""):
    """Each field of a call with its name and value, one text each, yes/no, numbers, lists and all."""
    if name:
        leaf, shown = name.rsplit(".", 1)[-1], json.dumps(value, ensure_ascii=False)
        yield '"%s": %s' % (leaf, shown)
        if not isinstance(value, (dict, list)):
            yield "%s: %s" % (name, value if isinstance(value, str) else shown)
    if isinstance(value, dict):
        for k, v in value.items():
            if k not in ("old_string", "old_source"):
                yield from fields(v, "%s.%s" % (name, k) if name else str(k))
    elif isinstance(value, list):
        for v in value:
            yield from fields(v, name)


def written_by_shell(cmd, cwd):
    """The texts a command line puts into a file by echo, printf, cat with a here-document and tee."""
    try:
        calls = list(shell.commands(cmd, cwd))
    except ValueError:
        return []
    said, out, joined = [], [], False
    for verb, args, redirects, _, here, *_ in calls:
        if verb not in ("echo", "printf", "cat", "tee"):
            continue
        args = [str(a) for a in args]
        into = any(not re.match(r"/dev/|&?\d$|&-$", str(t)) for t, _ in redirects)
        text = ([" ".join(args)] if verb in ("echo", "printf") else []) + ([here] if here else [])
        said += text
        if verb == "tee":
            into = any(a != "-" and not a.startswith(("-", "/dev/")) for a in args) or into
        if into:
            out += text
            # it may write what another part of the line hands to it
            joined = joined or verb == "tee" or (verb == "cat" and not [a for a in args if a != "-"] and not here)
    return said if joined and "|" in cmd else out


def entry_mistake(c):
    """Raises when this entry of checks.json is not a complete one with patterns that compile."""
    for key in ("name", "reason", "fix") + (() if ways.is_form(c) or names_calls(c) else ("match",)):
        if not isinstance(c.get(key), str):
            raise ValueError("an entry has no %s" % key)
    if ways.is_form(c):
        wrong = ways.mistake(c)
        if wrong:
            raise ValueError("%s: %s" % (c["name"], wrong))
    re.compile(c.get("match") or "")
    re.compile(c.get("tool") or "Bash")
    if "branch" in c and not (isinstance(c["branch"], str) and c["branch"].strip()):
        raise ValueError('the "branch" of %s names no branch' % c["name"])
    if c.get("mode", "watch") not in ("off", "watch", "block"):
        raise ValueError('the "mode" of %s must be "off", "watch" or "block"' % c["name"])


def read_checks():
    """(the whole entries of checks.json, [(name, what is wrong, entry)] of the broken ones). One broken entry takes no
    other with it. Raises only when the file as a whole is not a list."""
    why = lib.broken_setting("checks.json")
    if why:
        raise ValueError("it is %s" % why)
    text = lib.setting_text("checks.json").strip()
    if not text and os.path.isfile(lib.where("checks.json")) and not lib.read(lib.where("checks.json")).strip():
        raise ValueError("it is empty")             # [] is how to say there are none
    entries = json.loads(text or "[]")
    if not isinstance(entries, list):
        raise ValueError("not a list")
    good, bad = [], []
    for i, c in enumerate(entries):
        try:
            entry_mistake(c)
            good.append(c)
        except Exception as e:
            name = c.get("name") if isinstance(c, dict) else None
            bad.append((name if isinstance(name, str) else "number %d" % (i + 1), str(e), c))
    return good, bad


def load_checks():
    """The entries of checks.json. Raises when the file is not a list of complete entries with patterns that compile."""
    good, bad = read_checks()
    if bad:
        raise ValueError(bad[0][1])
    return good


MARKERS = ("TODO", "FIXME", "XXX", "HACK", "TBD")     # words a writer leaves in a text for later


def on_text_only(c):
    """True for a check on the words being written and on nothing else: it says so, or its pattern is only markers."""
    pattern = re.sub(r"\\b|\(\?:|[()]", "", str(c.get("match") or ""))
    return c.get("text_only") is True or all(part in MARKERS for part in pattern.split("|"))


def words_of(c, ti, tool):
    """new_text of the call. A check reads the name of the file written too, unless it is one on the text only."""
    about = c.get("tool") or "Bash"
    if tool in WRITERS and any(re.fullmatch(about, t) for t in ("Write", "Edit")) and not re.fullmatch(about, "Read") \
            and on_text_only(c):
        ti = {k: v for k, v in ti.items() if k not in ("file_path", "notebook_path")}
    return new_text(ti)


def new_text(value):
    """Every piece of text a tool call would write or send, as written; what an edit takes out is left out."""
    if isinstance(value, dict):
        return "\n".join(new_text(v) for k, v in value.items() if k not in ("old_string", "old_source"))
    if isinstance(value, list):
        return "\n".join(new_text(v) for v in value)
    return value if isinstance(value, str) else json.dumps(value)


# the options that stand before a program's command word and take the next word as their value
VALUED = {
    "npm": ("--access", "--registry", "--tag", "--otp", "--prefix", "--userconfig", "--cache", "--loglevel", "--workspace", "-w",
            "-C"),
    "pnpm": ("--dir", "-C", "--filter", "-F", "--registry", "--loglevel"),
    "yarn": ("--cwd", "--registry"),
    "gh": ("-R", "--repo"),
    "docker": ("--context", "-H", "--host", "--config", "-l", "--log-level"),
    "kubectl": ("-n", "--namespace", "--context", "--kubeconfig", "--cluster"),
}


def bare_command(verb, args):
    """The command with what stands before its command word taken off ("git -C . reset" is "git reset"), or None."""
    if verb == "git":
        sub, rest = shell.git_parts(args)
        return [verb, sub] + rest if sub else None
    valued, i = VALUED.get(verb), 0
    while valued and i < len(args) and args[i].startswith("-") and args[i] != "--":
        i += 2 if args[i] in valued else 1
    return [verb] + args[i:] if i and i < len(args) else None


def repo_of(folder):
    """(the git folder, the one that holds its branches) of the repository this folder is in, or None."""
    at = os.path.abspath(folder)
    while not os.path.exists(os.path.join(at, ".git")):
        up = os.path.dirname(at)
        if up == at:
            return None
        at = up
    git = os.path.join(at, ".git")
    if os.path.isfile(git):                                             # a worktree or a submodule
        git = os.path.join(at, lib.read(git).partition("gitdir:")[2].strip())
    common = lib.read(os.path.join(git, "commondir")).strip()
    return git, os.path.join(git, common) if common else git


def has_branch(repo, name):
    return os.path.isfile(os.path.join(repo[1], "refs", "heads", name)) or \
        " refs/heads/%s\n" % name in lib.read(os.path.join(repo[1], "packed-refs"))


def head_branch(folder):
    """The branch HEAD names where this folder is, or None: no repository, or no branch. A first commit goes to it."""
    repo = repo_of(folder)
    head = lib.read(os.path.join(repo[0], "HEAD")).strip() if repo else ""
    name = head[16:] if head.startswith("ref: refs/heads/") else ""
    return name or None


def and_only(cmd):
    """True when nothing but && joins the commands of this line, so each runs only when the one before it worked."""
    bare = re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", "x", cmd.strip().replace("\\\n", " "))
    return not re.search(r"[;|&\n!()`]|\b(?:sh|bash|zsh|dash|eval)\b", re.sub(r"&&|[<>]&|&>", " ", bare))


def switched(sub, rest, at):
    """(where this "git switch" or "git checkout" goes, None for detached or not known; True when the move is sure)."""
    for k, a in enumerate(rest[:-1]):
        if a in ("--create", "--force-create", "--orphan") or re.fullmatch(r"-[a-zA-Z]*[bBcC]", a):
            return rest[k + 1], True
    if "--detach" in rest:
        return None, True
    words = [a for a in rest if not a.startswith("-")]
    repo = repo_of(at)
    if not repo or len(words) != 1 or {"-", "--", "-p", "--patch"} & set(rest):
        return "-" if "-" in rest else None, False            # "-" may be any branch
    if {"-t", "--track"} & set(rest):
        return words[0].split("/", 1)[-1], True
    if has_branch(repo, words[0]) or has_branch(repo, "../remotes/origin/" + words[0]):
        return words[0], True
    if re.search(r"[~^]", words[0]) or os.path.isfile(os.path.join(repo[1], "refs", "tags", words[0])):
        return None, True
    return None if re.search(r"\.\w{1,5}$", words[0]) else words[0], False      # "app.py" is a file


def pushed_as(rest, branch):
    """A push that leaves the branch out, or calls it HEAD, written with its name."""
    if not branch or {"--all", "--mirror", "--tags", "--delete", "-d", "-n", "--dry-run"} & set(rest):
        return []
    flags = [a for a in rest if a.startswith("-")]
    words = [a for a in rest if not a.startswith("-")]
    if len(words) <= 1:
        words = [words[0] if words else "origin", branch]
    elif {"HEAD", "@", "+HEAD", "+@"} & set(words[1:]):
        words = words[:1] + [w.replace("HEAD", branch).replace("@", branch) if w in ("HEAD", "@", "+HEAD", "+@") else w
                             for w in words[1:]]
    else:
        return []
    out = [["git", "push"] + flags + words]
    if flags:
        out.append(["git", "push"] + words)
    return out


def readings(cmd, cwd, only=None):
    """The other ways this line's commands read: each as it is run, with what stands before its command word taken off,
    and a push with its branch named. With "only", just the commands run while that branch is checked out."""
    now, sure_line = {}, and_only(cmd)                # folder: the branches one may be on after earlier commands
    for verb, args, _, where, *_ in shell.commands(cmd, cwd):
        if not verb:
            continue
        args = [str(a) for a in args]
        sub, rest = shell.git_parts(args) if verb == "git" else ("", [])
        at = (shell.git_where(args, where or cwd) if verb == "git" else where or cwd) or "."
        at, on = os.path.normpath(at), set()
        if only or sub in ("push", "switch", "checkout"):
            on = now.get(at) or {head_branch(at)}
        if sub == "init":
            name = next((a[17:] for a in rest if a.startswith("--initial-branch=")), None) or next(
                (rest[k + 1] for k, a in enumerate(rest[:-1]) if a in ("-b", "--initial-branch")), None)
            words = [a for a in rest if not a.startswith("-") and a != name]
            made = os.path.normpath(os.path.join(at, words[-1] if words else ""))
            if not os.path.exists(os.path.join(made, ".git")):            # no name given: git's setting decides
                now[made] = {name} if name else {"main", "master"}
        if sub in ("switch", "checkout"):
            to, sure = switched(sub, rest, at)
            now[at] = {to} if sure and sure_line else on | {to}
        if only and not {only, "-"} & on:
            continue
        named = [p for b in on for p in pushed_as(rest, b)] if sub == "push" else []
        for words in [[verb] + args, bare_command(verb, args)] + named:
            if words:
                yield shlex.join(words)
        bare = bare_command(verb, args) or [verb] + args
        yield from other_roads(bare[0], bare[1:])


_Q = r"""\s*r?(['"])([^'"\n]+)\%d"""
_A, _B = _Q % 1, _Q % 3
ONE_LINE = (                # what a program given on the line does to a file it names there, as a command says it
    ("rm", r"\b(?:os\.(?:remove|unlink|rmdir)|(?:unlink|rmdir|rm)Sync|fs(?:\.promises)?\.(?:unlink|rm|rmdir))\(" + _A),
    ("rm -rf", r"\bshutil\.rmtree\(" + _A),
    ("rm", r"\bPath\(" + _A + r"\s*\)\s*\.(?:unlink|rmdir)\("),
    ("mv", r"\b(?:os\.renames?|os\.replace|shutil\.move|renameSync|fs(?:\.promises)?\.rename)\(" + _A + r"\s*," + _B),
    ("mv", r"\bPath\(" + _A + r"\s*\)\s*\.(?:rename|replace)\(" + _B),
    ("echo saved >", r"\.(?:save|savefig|to_csv|to_excel|to_json|to_parquet)\(" + _A))


def in_one_line(verb, args):
    """(the command word, the line) for each file a one-line program removes, moves or saves over."""
    if not re.fullmatch(r"(.*/)?(python[\d.]*|py|node)(\.exe)?", verb):
        return
    for flag, code in zip(args, args[1:]):
        if flag not in ("-c", "-e", "--eval"):
            continue
        for word, pattern in ONE_LINE:
            for m in re.finditer(pattern, str(code)):
                named = [shlex.quote(x) for x in m.groups()[1::2]]
                yield word.split()[0], "%s %s" % (word, " ".join(named))


def other_roads(verb, args):
    """A delete or a move done another way, written as the command a rule would name."""
    for word, line in in_one_line(verb, args):
        if word != "echo":                  # saving over is for a check on files, not a rule on a command
            yield line
    if verb == "git":
        sub, rest = shell.git_parts(args)
        if sub in ("rm", "mv") and not {"--cached", "-n", "--dry-run"} & set(rest):
            yield shlex.join([sub] + rest)
    if verb == "find":
        roots = []
        for a in args:
            if a.startswith(("-", "(", "!")):
                break
            roots.append(a)
        names = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-name", "-iname", "-path")]
        if "-delete" in args:
            yield shlex.join(["rm"] + roots + names)
        for k, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok"):
                run = []
                for word in args[k + 1:]:
                    if word in (";", "+", "\\;"):
                        break
                    run.append(word)
                if run:
                    yield shlex.join([w for w in run if w != "{}"] + roots + names)


def own_hit(c, d, ti, tool):
    """True when this entry of the person's is against this action."""
    if ways.is_form(c):
        if ways.hits(c, d, ti, tool):
            return True
        if tool != "Bash":
            return False
        try:
            calls = list(shell.commands(str(ti.get("command") or ""), d["cwd"]))
        except ValueError:
            return False
        return any(ways.hits(c, d, dict(ti, command=line), tool)
                   for verb, args, *_ in calls for _, line in in_one_line(verb, [str(a) for a in args]))
    if not re.fullmatch(c.get("tool") or "Bash", tool):
        # a check on what is written holds for the other ways of writing it too
        if not (c.get("match") and any(re.fullmatch(c.get("tool") or "Bash", t) for t in ("Write", "Edit"))):
            return False
        if tool in ("MultiEdit", "NotebookEdit"):
            return bool(re.search(c["match"], words_of(c, ti, tool)))
        return tool == "Bash" and any(re.search(c["match"], t) for t in
                                      written_by_shell(str(ti.get("command") or ""), d.get("cwd")))
    if tool != "Bash":
        match = c.get("match")
        if not match:                       # the tool's name is the whole rule
            return True
        texts = [words_of(c, ti, tool)]
        # a pattern that says "not" would be against the call for the name alone: it is read on the values, as ever
        if tool.startswith("mcp__") and "(?!" not in match and "(?<!" not in match:
            texts += [tool] + list(fields(ti))
        return any(re.search(match, t) for t in texts)
    cmd, only, cwd = str(ti.get("command") or ""), c.get("branch"), d.get("cwd")
    texts = [] if only else [cmd]        # an entry for one branch is read command by command, each on its own branch
    try:
        texts += list(readings(cmd, cwd, only))
    except ValueError:                   # a line that cannot be read counts where the branch is the one checked out
        if only and head_branch(cwd or ".") == only:
            texts.append(cmd)
    return any(re.search(c["match"], t) for t in texts)


def told_no_mode(d, entries):
    """An entry without "mode" only notes. The person is told so the first time each session loads it, and the
    default stays: a check that starts refusing by itself would stop work nobody asked it to stop."""
    names = [c["name"] for c in entries if "mode" not in c]
    if not names:
        return
    with lib.State("modeless-" + str(d.get("session_id") or "none")) as st:
        if st.get("told") == names:
            return
        st["told"] = names
    lib.SAID.append('rulestop: your check %s has no "mode", so it only notes what it finds and stops nothing. '
                    'Write "mode": "block" in .rulestop/checks.json to stop it.' % ", ".join(names[:5]))


def decided(group, mode, ceiling=None):
    """off, watch or block: what the guard, as it is set now, does with a finding of this group and mode."""
    m = lib.mode(group, mode)
    return "watch" if m == "block" and ceiling == "watch" else m


def standing(c):
    """What the guard, as it is set now, does with an action this entry of the person's is against: "block", "watch",
    "ask" or "off". Set-up, "kill", both switches in enforcement.json and the entry's own words are all in it."""
    switches = lib.config().get("groups") or {}
    ceiling = switches.get("own-checks")
    if not lib.is_set_up() or ceiling == "off":
        return "off"
    m = decided(c["name"], switches.get(c["name"]) or c.get("mode", "watch"), ceiling)
    return "ask" if m == "block" and c.get("ask") is True else m


ENTRY_SECONDS = 3.5      # one entry's share of the clock; more than SLOW_AFTER, so it is still counted as slow
SLOWED = set()           # entries that used their share in this run: not run again on the lines inside the call


class TooSlow(Exception):
    pass


@contextlib.contextmanager
def share_of_the_clock():
    """Ring for one entry alone before the whole call's ring, so one slow pattern leaves time for the others."""
    left = signal.getitimer(signal.ITIMER_REAL)[0] if hasattr(signal, "SIGALRM") else 0
    if left <= ENTRY_SECONDS:
        yield
        return

    def over(*_):
        raise TooSlow()

    before, began = signal.signal(signal.SIGALRM, over), time.monotonic()
    signal.setitimer(signal.ITIMER_REAL, ENTRY_SECONDS)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)
        signal.setitimer(signal.ITIMER_REAL, max(0.05, left - (time.monotonic() - began)), 0.5)


# on top of the words for a connected tool that sends, removes or changes: read only where nothing can say otherwise
ALSO_CHANGING = ("drop", "push", "run", "execute", "trigger", "start", "stop", "restart", "cancel", "approve", "close",
                 "open", "invite", "grant", "revoke", "reset", "clear", "upsert", "assign", "pay", "transfer", "charge",
                 "refund", "deploy", "import", "sync", "submit", "book", "schedule", "enable", "disable", "patch")


def changing_name(tool):
    """True for a connected tool whose name holds a word for changing something, whatever word stands first; and for
    the names that were never let through a broken list."""
    every = beside.DELETES + beside.SENDS + beside.CHANGES + ALSO_CHANGING
    return bool(re.search(r"send|reply|forward|write|edit|create|delete|remove|move", tool)) or \
        any(w in every or w[-1:] == "s" and w[:-1] in every for w in beside.words(tool))


def harmless(d, ti, tool):
    """True for a call a check that cannot be read lets through: it reads, and by no name or setting sends."""
    if tool in ("Read", "Grep", "Glob", "Skill"):
        return True
    if tool == "Bash":
        return shell.only_reads(str(ti.get("command") or ""), d["cwd"])
    return tool.startswith("mcp__") and tool_reads(ti, tool) and not changing_name(tool) \
        and not outbound(tool) and not beside.sends(tool)


def cannot_read(d, ti, tool, problem, fix):
    found = finding("own-checks", "Action", problem, fix, "block")
    if tool in WRITERS and not covered(d):
        found["ask"] = True     # a plain write is a question, as when the Safety pack cannot run
    return found


def check_own(d, ti, tool):
    try:
        entries, bad = read_checks()
    except Late:
        raise
    except Exception as e:
        # A broken file must not be silence: everything a check could be about is refused until it is fixed.
        if harmless(d, ti, tool):
            return []
        return [cannot_read(d, ti, tool, ".rulestop/checks.json cannot be read (%s), so your own checks are not running." % e,
                            "Tell the person to fix that file in their own editor: it holds one list of entries. "
                            "An empty list is [].")]
    switches = lib.config().get("groups") or {}
    ceiling = switches.get("own-checks")

    def mode_of(c):
        return switches.get(c["name"]) or c.get("mode", "watch")    # a group named after the check wins
    out, stops = [], []
    for name, why, c in bad:
        mode = switches.get(name) or (c.get("mode") if isinstance(c, dict) else None)
        if mode not in ("off", "watch", "block"):
            mode = "block"
        said = 'the entry "%s" of .rulestop/checks.json is broken (%s), so it is not checked; your other checks are.' \
            % (lib.one_line(name), why)
        if decided(name, mode, ceiling) == "block" and not harmless(d, ti, tool):
            stops.append(said)
        elif "rulestop: " + said not in lib.SAID:
            lib.SAID.append("rulestop: " + said)
    if stops:
        out.append(cannot_read(d, ti, tool, stops[0][0].upper() + stops[0][1:],
                               "Tell the person to fix that entry in their own editor."))
    told_no_mode(d, entries)
    # the ones that refuse go first, so what is slow among the others costs them no time
    for c in sorted(entries, key=lambda c: decided(c["name"], mode_of(c), ceiling) != "block"):
        if decided(c["name"], mode_of(c), ceiling) == "off" or c["name"] in SLOWED:
            continue
        running('your check "%s"' % c["name"], ".rulestop/checks.json")
        try:        # each by itself: one that ends in an error never takes the others with it
            with share_of_the_clock() if not ways.is_form(c) else contextlib.nullcontext():
                hit = own_hit(c, d, ti, tool)
            if hit:
                fix = c["fix"] + (ways.SUMS if c.get("sum") else "")
                mode = mode_of(c)
                found = finding(c["name"], "Action", "your check %s says: %s" % (c["name"], c["reason"]), fix, mode)
                if c.get("ask") is True:
                    found["ask"] = True                                    # the person's words were "unless I ask"
                if mode == "block" and ways.is_form(c) and ways.unsure(c, d, ti, tool):
                    found.update(mode="watch", check="sum-note")          # said, not stopped
                if found["mode"] == "block":                  # read by the agent; a question to the person keeps "your"
                    # written texts left out: this sentence goes into the log
                    said = lib.mask(" ".join(unwritten(str(ti.get("command") or ""), True).split()))[:60] \
                        if tool == "Bash" else ""
                    found.update(asked=found["reason"], reason="%s was not run: the person's own check %s says: %s"
                                 % (said or "this %s call" % tool, c["name"], c["reason"]), fix="In the person's words: " + fix)
                out.append(found)
        except Late:
            raise
        except TooSlow:
            SLOWED.add(c["name"])
            lib.log("own-checks", "error", "%s: took more than %s seconds" % (c["name"], ENTRY_SECONDS))
            lib.SAID.append('rulestop: your check "%s" in .rulestop/checks.json is too slow on this call and did not run '
                            'to its end; mend its pattern.' % lib.one_line(c["name"]))
            if decided(c["name"], mode_of(c), ceiling) == "block":
                skipped("your own checks")
                skipped('your check "%s"' % c["name"])
        except Exception as e:
            if OUT_OF_TIME:                 # the ring itself is an error here: judge_call says what was left out
                raise
            lib.log("own-checks", "error", "%s: %s: %s" % (c["name"], type(e).__name__, e))
            mode = mode_of(c)                                              # one set to warn or off keeps that
            if decided(c["name"], mode, ceiling) == "block" and can_change(d, ti, tool):
                out.append(unrun(d, ti, tool, c["name"], "Action", 'your check "%s"' % c["name"], e, mode))
    return out


# ---------- the packs that are switched on ----------
# what Safety would refuse, read roughly, for when Safety cannot be asked; any other write is a question then
SAFETY_ACT = re.compile(
    r"\bgit\b[^;&|\n]*\b(push\b[^;&|\n]*(\s--force|\s--delete\b|\s--mirror\b|\s-[a-zA-Z]*f\b|\s\+\S|\s:\S)|reset\b[^;&|\n]*--hard"
    r"|clean\b[^;&|\n]*\s-[a-zA-Z]*f|checkout\b[^;&|\n]*\s(--\s|\.)|restore\b|stash\s+(drop|clear)|branch\b[^;&|\n]*\s-D\b)"
    r"|\brm\b[^;&|\n]*\s(-[a-zA-Z]*[rR]|--recursive|/|~|\.\.|\$)|\bfind\b[^;&|\n]*\s-delete\b|\b(mkfs|shred)\b|\bdd\b[^;&|\n]*\bof=|\.env\b")
KEYLIKE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40}"
                     r"|\bsk-[A-Za-z0-9_-]{32}|_live_[A-Za-z0-9]{16}")


def safety_act(d, ti, tool):
    if KEYLIKE.search("\n".join(str(v) for v in ti.values())):
        return True
    if tool == "Bash":
        return bool(SAFETY_ACT.search(str(ti.get("command") or "")))
    if tool in WRITERS:
        path = abspath(ti.get("file_path") or "", d["cwd"])
        name = os.path.basename(path).lower()
        return guarded(path) or name.startswith((".env", "id_rsa", "id_ed25519")) or name.endswith((".pem", ".key"))
    return False


def check_packs(d, ti, tool):
    out = []
    for name in packs.on():
        m = packs.mode(name)
        if m == "off":
            continue
        try:
            running("the %s pack" % name, "packs/%s/checks.py" % name)
            rang = bool(OUT_OF_TIME)
            pre_check = getattr(packs.module(name), "pre", None)
            with packs.guarded(name):
                found = list(pre_check(d, tool, ti) if pre_check else [])
            if OUT_OF_TIME and not rang:        # the pack's own "except" took the ring
                raise Late("ran past its deadline")
            for check, subject, reason, fix, *own in found:
                if check == "delete-outside" and os.environ.get("RULESTOP_OWNER"):
                    continue                        # where a delete may reach is the session's own question
                out.append(dict(finding(name, subject, "%s/%s: %s" % (name, check, reason), fix, (own and own[0]) or m),
                                check="%s/%s" % (name, check)))
                if own[1:] and own[1]:
                    out[-1]["ask"] = True           # a question where one can be shown, else the stop
        except packs.Broken as e:
            lib.log(name, "error", str(e))
            if can_change(d, ti, tool):
                lib.SAID.append("rulestop: %s, so the %s pack checked nothing here; tell the person." % (e, name))
                out.append(finding(name, "Action", "%s, so the %s pack did not check this." % (e, name),
                                   "Do not retry. Tell the person to mend that file.", "block"))
                if not (name == "safety" and safety_act(d, ti, tool)):
                    out[-1]["ask"] = True
        except Late:
            raise                       # the time is out: the packs after this one would run with no limit
        except Exception as e:
            lib.log(name, "error", "%s: %s" % (type(e).__name__, e))
            if isinstance(e, Late):
                d["late_pack"] = name
            if tool in WRITERS and not (name == "safety" and m == "block"):   # nothing asks: say whose check is missing
                lib.SAID.append("rulestop warning: the %s pack could not run (%s), so it did not check this."
                                % (name, type(e).__name__))
            if m == "block" and (beside.sends(tool) or outbound(tool) or re.search(OUTBOUND, tool) or tool == "Bash" and re.search(
                    r"\b(rm|push|reset|clean|checkout|restore|stash|commit)\b", str(ti.get("command")))):
                out.append(finding(name, "Action", "the %s pack could not run (%s)." % (name, type(e).__name__),
                                   "Do not retry. Tell the person; the log in .rulestop/log/ has the error.", m))
            elif name == "safety" and m == "block" and can_change(d, ti, tool):
                out.append(unrun(d, ti, tool, name, "Action", "the Safety pack's check", e, m))
    return out


def let_through(d, ti, tool):
    """Record what goes out with no logged reason: a gated action nothing asks a reason for, and a message."""
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        asked = lib.config().get("gate", ["merge", "push", "deploy"])
        if lib.mode("gate") == "off":
            asked = []
        if any(k not in asked for k in shell.gate_kinds(cmd, d["cwd"])):
            lib.log("outbound", "no-reason", lib.mask(unwritten(cmd, logged=True))[:200])
    elif tool.startswith("mcp__"):
        connected(d, ti, tool)


def connected(d, ti, tool):
    """Write down what a connected tool was let through to do."""
    kind = beside.sort(tool)
    asked = lib.config().get("gate", ["merge", "push", "deploy"]) if lib.mode("gate") != "off" else []
    values = [(str(k).lower(), v) for k, v in shell.strings(ti) if 0 < len(v) < 500 and "\n" not in v]
    if outbound(tool) and "draft" not in tool and not set(beside.gated(tool)) & set(asked):
        lib.log("outbound", "no-reason", tool)
    elif any(k not in asked for k in beside.gated(tool)):
        lib.log("outbound", "no-reason", tool)
    elif kind == "deletes":
        named = " ".join(v for _, v in values)[:150]
        lib.log("connected", "delete", "delete %s %s" % (tool, named), tried="%s %s" % (tool, named))
    elif kind == "changes" and {"move", "rename"} & set(beside.words(tool)):
        away = [v for k, v in values if k in shell.INTO and ("/" in v or "\\" in v)
                and not shell.under(abspath(v, d["cwd"]), lib.project())]
        if away:
            named = " ".join(v for _, v in values)[:150]
            lib.log("connected", "moved-out", "moved out %s %s" % (tool, named), tried="%s %s" % (tool, named))
    elif kind == "unknown":
        lib.log("connected", "unknown", tool)


CHECKS = (("gate", check_gate), ("rules-rows", check_rows), ("protect", check_protect),
          ("attachment", check_attachment), ("own-checks", check_own), ("change", check_change), ("packs", check_packs))


def covered(d):
    """A call for which a check that cannot run must refuse."""
    tool, ti = d.get("tool_name") or "", d.get("tool_input") or {}
    if backstop.group_of(d, lib.project()):     # a delete, a send, a file named like a key, as the fallback has them
        return True
    if tool == "Bash":
        c = str(ti.get("command") or "")
        return bool(shell.ROUGH_GIT.search(c) or shell.ROUGH_DEPLOY.search(c) or shell.names(r"\.rulestop|\.claude|RULES\.md", c))
    if tool in WRITERS:
        return guarded(abspath(ti.get("file_path") or "", d["cwd"]))
    return not tool or bool(beside.gated(tool))


class Late(Exception):
    pass


# ---------- checks the time ran out on ----------
SKIPPED = []             # the checks of this call that did not run to their end
RUNNING = []             # (name, file, began) of the rule or pack that is being run
TOOK = {}                # (name, file): the longest it took in this call
SLOW_AFTER = 3.0         # seconds: a check that takes this much by itself is slow


def running(name="", file=""):
    """Say which of the person's checks is being run now, and keep how long the one before took."""
    now = time.monotonic()
    if RUNNING:
        unit = RUNNING[0][:2]
        TOOK[unit] = max(TOOK.get(unit, 0), now - RUNNING[0][2])
    RUNNING[:] = [(name, file, now)] if name else []


def skipped(name):
    if name not in SKIPPED:
        SKIPPED.append(name)


def slow_named():
    """Name to the person a check that was slow by itself twice running, with its file."""
    running()
    if not TOOK:
        return
    with lib.State("slow-checks") as st:
        for (name, file), took in TOOK.items():
            key = "%s|%s" % (name, file)
            st[key] = st.get(key, 0) + 1 if took >= SLOW_AFTER else 0
            if st[key] >= 2:
                lib.SAID.append("rulestop: %s in %s has been slow twice running (%d seconds this time), so checks after "
                                "it can be left out. Mend it or take it out." % (name, file, took))


def can_block():
    """False only where nothing in the project is set to refuse; cannot tell is True."""
    try:
        config = lib.config()
        if config.get("kill"):
            return False
        if any(lib.mode(g) == "block" for g in ("gate", "rules-rows", "protect", "attachment", "change")):
            return True
        switches = config.get("groups") or {}
        if switches.get("own-checks") not in ("watch", "off") and any(
                lib.mode(c["name"], switches.get(c["name"]) or c.get("mode", "watch")) == "block" for c in read_checks()[0]):
            return True
        return any(packs.mode(name) == "block" for name in packs.on())
    except Exception:
        return True


def left_out():
    return "these checks did not run to their end: %s" % ", ".join(SKIPPED or ["all of them"])


# ---------- a check that cannot run ----------
CHANGING_WORDS = {"delete", "remove", "replace", "push", "drop", "update", "write", "create", "send", "set"}


def tool_reads(ti, tool):
    """True for a connected tool that only reads: by its name, and for a query by the text it is handed."""
    if not tool.startswith("mcp__") or beside.sort(tool) != "reads":
        return False
    if ahead.own_tools().get(tool) == "reads":          # the person's own list says so
        return True
    words = set(beside.words(tool))
    if words & CHANGING_WORDS:
        return False
    if "query" not in words:
        return True
    texts = [v.strip().rstrip("; \t\r\n") for k, v in ti.items()
             if k.lower() in ("query", "sql", "statement", "q") and isinstance(v, str)]
    return bool(texts) and all(re.match(r"(?i)(select|show|describe|explain)\b(?!\s+analy[sz]e)", t) and ";" not in t
                               for t in texts)


def reads_only(d, ti, tool):
    """True only where it is known that the call changes and sends nothing."""
    try:
        if tool == "Bash":
            return shell.only_reads(str(ti.get("command") or ""), d["cwd"])
        return tool in ("Read", "Grep", "Glob") or tool_reads(ti, tool)
    except Exception:
        return False


def can_change(d, ti, tool):
    """True when the call may change or send something; cannot tell is True."""
    try:
        return not reads_only(d, ti, tool) and (tool == "Bash" or tool in WRITERS or tool.startswith("mcp__")
                                                or covered(d) or could_change(d, ti, tool))
    except Exception:
        return True


def unreadable(cmd, cwd):
    try:
        list(shell.commands(cmd, cwd))
    except ValueError:
        return True
    return False


def about(d, ti, tool):
    """What the call is about to do, in the words for a question."""
    try:
        said = " ".join(tried(ti, tool, []).split())[:120]
    except Exception:
        said = tool
    return ("run `%s`" if tool == "Bash" else "do `%s`") % said


def not_checked(names, error, what):
    who = " and ".join(names)
    return "%s could not run (%s), so nothing has checked what this is about to do: %s." % (who[0].upper() + who[1:], error, what)


def unrun(d, ti, tool, group, subject, name, error, mode=None):
    """The finding for a check that could not run: a question each time, a stop where nobody can answer."""
    kind = type(error).__name__
    what = about(d, *d.get("whole", (ti, tool)))
    return dict(finding(group, subject, not_checked([name], kind, what),
                        "Do not retry. Tell the person; the log in .rulestop/log/ has the error.", mode),
                ask=True, unrun=(name, kind, what))


OUT_OF_TIME = []         # kept here too: a check's own "except" may swallow the signal
RANG_ONCE = []           # true once the first ring has run; the second ring stops the process itself
CURRENT = [None]         # (d, ti, tool) for the one call being judged, read by the second ring
# a shell command that could remove or change a file, told from its words alone: there is no time left to read it
# what may stand before the program's own name: variables, "command", "time" and their like with their options, a path
BEFORE = (r"(?:[A-Za-z_]\w*=\S*\s+)*(?:(?:\S*/)?(?:sudo|env|command(?!\s+-[vV])|builtin|exec|time|nohup|nice|timeout|gtimeout|stdbuf)"
          r"\s+(?:(?:-\S+|\d+[smhd]?|[A-Za-z_]\w*=\S*)\s+)*)*(?:\S*/)?")
CHANGING = later(r"(?:^|[;&|\n(`]|\bxargs\s|\s-exec(?:dir)?\s)\s*" + BEFORE + r"(?:rm|mv|cp|rsync|ln|install|truncate|unlink|"
                      r"rmdir|shred|dd|tee)\b|\s-delete\b|\bsed\b[^;&|\n]*\s(?:-i|--in-place)|"
                      r"\bgit\b[^;&|\n]*\s(?:rm|mv|clean|checkout|restore|reset|stash)\b|>")


def late(*_):
    OUT_OF_TIME.append(True)
    if RANG_ONCE:
        # a big project can keep a check busy past the first ring; a second one, half a second later, means the
        # checks are still not done and the hook itself is close to the time Claude Code kills it at. Rather than
        # let that kill it and leave the action unchecked, stop it here, the same way a timely "protect" refusal
        # would, when the action could change something and protect is on block.
        try:
            held = CURRENT[0]
            d, ti, tool = held if held else (None, None, None)
        except Exception:
            d = ti = tool = None
        try:
            stop = (d is None or not backstop.plain_read(tool, ti)) and can_block()
        except Exception:
            stop = True
        if stop:
            try:
                what = about(d, ti, tool)
                lib.log("protect", "block", "Action stopped: the check ran out of time | %s" % what, tried=what)
            except Exception:
                pass
            # exit 2 is read from stderr. main() holds its output in buffers that os._exit() never writes out,
            # so this goes to the file descriptor itself
            left = SKIPPED + [r[0] for r in RUNNING]
            os.write(2, ("Action stopped: %s\n" % backstop.refusal(left)).encode("utf-8", "replace"))
            os._exit(2)
        return
    RANG_ONCE.append(True)
    raise Late("ran past its deadline")


def could_change(d, ti, tool):
    """True when the action could remove or change a file that is there."""
    if tool == "Bash":
        return bool(CHANGING.search(re.sub(r"\d*>+\s*(?:/dev/null\b|&\d)", " ", str(ti.get("command") or ""))))
    if tool in WRITERS:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        return bool(path) and os.path.isfile(abspath(path, d["cwd"]))
    return tool.startswith("mcp__") and beside.sort(tool) in ("deletes", "changes")


# a here-document's opening: <<WORD, <<'WORD', <<E"OF", <<\WORD, with "-" for tabs; never <<<
HEREDOC = later(r"""<<(-?)[ \t]*(""" + shell.HERE_WORD + ")")
# the end of a command that runs what it is fed: a shell, a language or ssh with no script of its own, a database
RUNS = later(r"(?:^|[\s(){}])(?:\S*/)?(?:"
                 r"(?:bash|sh|zsh|dash|ksh|python3?(?:\.\d+)?|node|ruby|perl)(?:\s+(?!-[a-z]*c\b)[-+]\S*|\s+-o\s+\w+)*(?:\s+-s\b.*)?"
                 r"|(?:psql|mysql|mariadb|sqlite3)(?:\s.*)?"
                 r"|ssh(?:\s+-[1246AaCfGgKkMNnqsTtVvXxYy]+|\s+-[A-Za-z]\s*[^\s'\"]+)*\s+[^\s'\"-]\S*(?:\s+sudo(?:\s+-\S+)*)?"
                 r"|sudo(?:\s+-u\s*\S+)?\s+-[is]|(?:source|\.)\s+/dev/stdin)\s*$")
# what stands before a quoted text that is itself run as commands
SCRIPT = later(r"(?:^|[\s(){}])(?:(?:\S*/)?(?:bash|sh|zsh|dash|ksh|su)(?:\s+[^\s'\"]+)*?\s+-[a-z]*c"
                   r"|ssh(?:\s+-\S+(?:\s+[^\s'\"-]+)?)*\s+[^\s'\"-]\S*|eval)\s+$")
QUOTE = later(r"""'([^']*)'|"((?:\\.|[^"\\])*)\"""")
ANSI = later(r"""\$'((?:\\.|[^'\\])*)'""")


def fed(piece):
    """Whether this command, its redirections aside, runs what it reads."""
    return RUNS.search(re.sub(r"\d*(?:&>>?|>>?&?)\s*[^\s<>;&|]+", " ", piece))


WORD = later(r"""(?s)\$'(?:\\.|[^'\\])*'|'[^']*'|"(?:\\.|[^"\\])*"|\\.|&>>?|\d*>>?[&|]?|<<<|<|\|\||&&|"""
             r"""[;|&()\n]|[ \t\r]+|[^\s'"\\;|&<>()$0-9]+|.""")


def pieces(cmd):
    """The command as simple commands: (words, places of the text a redirection writes or a <<< gives, what ends it)."""
    words, writes, fed_text, want, joined = [], False, [], "", False
    for m in WORD.finditer(cmd):
        t = m.group()
        if t in (";", "|", "&", "||", "&&", "(", ")", "\n"):
            yield words, writes, fed_text, t
            words, writes, fed_text, want, joined = [], False, [], "", False
        elif not t.strip():
            joined = False
        elif t == "<<<" or t == "<" or re.match(r"&>|\d*>", t):
            want, joined = t, False
        elif joined:                                        # no space between: the same word goes on
            last = fed_text if want == "<<<" else words
            if want in ("", "<<<"):
                last[-1] = (last[-1][0], m.end(), last[-1][2] + t)
        else:
            if want == "<<<":
                fed_text.append((m.start(), m.end(), t))
            elif want:
                writes = writes or want != "<" and not re.match(r"(?:\d+$|-$|/dev/(?:null|stdout|stderr|tty)\b)", t)
            else:
                words.append((m.start(), m.end(), t))
            joined = True
            if want not in ("", "<<<"):
                want, joined = "", False
    yield words, writes, fed_text, ""


def untold(cmd):
    """For the log: the text a command writes into a file (echo, printf, <<<) or sends as a message (--body, -m)
    is left out."""
    cuts, line, earlier = [], [], []                        # line: the commands one pipe joins
    for words, writes, fed_text, end in pieces(cmd):
        names = [w[2] for w in words]
        k = 0
        while k < len(names) and (re.match(r"\w+\+?=|-", names[k]) or names[k] in
                                  ("sudo", "env", "command", "builtin", "nohup", "time", "then", "do", "else", "{")):
            k += 1
        name = os.path.basename(names[k]) if k < len(names) else ""
        args = words[k + 1:]
        if name == "tee":
            writes = writes or any(not w[2].startswith(("-", "/dev/")) for w in args)
        if writes:                                          # what came down the pipe to here is written as well
            for before, said in line:
                cuts += said
        said = [(a[0], a[1]) for a in args if a[2] != "$"] if name in ("echo", "printf", "print") else []
        said += [(a[0], a[1]) for a in fed_text]
        earlier += said
        if writes and name in ("", "}", "done", "fi"):      # one redirection for a whole group or loop
            cuts += earlier
        if writes or name == "tee":
            cuts += said
        flags = r"--(?:body|body-text|notes|message|description|data(?:-[a-z]+)?)"
        if name == "git" and any(n in ("commit", "tag", "notes", "stash", "merge") for n in names[k + 1:]):
            flags += r"|-[a-zA-Z]*m"
        elif name == "gh":
            flags += r"|-b"
        elif name == "curl":
            flags += r"|-d|-F|--form(?:-string)?"
        for n, (begin, stop, word) in enumerate(args):
            m = re.match(r"(?:%s)(=|$)" % flags, word)
            if m and m.group(1):
                cuts.append((begin + m.end(), stop))
            elif m and n + 1 < len(args):
                cuts.append(args[n + 1][:2])
            else:
                m = name == "git" and "-[a-zA-Z]*m" in flags and re.match(r"-[a-zA-Z]*?m(?=.)", word)
                if m:
                    cuts.append((begin + m.end(), stop))
        line = line + [(words, said)] if end == "|" else []
    out, at = [], 0
    for begin, stop in sorted(set(cuts)):
        if begin >= at:
            out.append(cmd[at:begin] + "[text]")
        elif stop <= at:
            continue
        at = stop
    return "".join(out) + cmd[at:]


def unwritten(cmd, logged=False):
    """The command without what its here-documents write: such a body is what a file or a message holds. The body
    of one that a shell runs is commands, and stays. A << in quotes, in a comment or in a sum opens nothing.
    logged: as it goes into the log, without the other ways a command writes text, and without the rest of a
    here-document that writes a file and is never closed."""
    out, waiting, stack = [], [], []
    braces, tick = [], False        # "${" still open, each with the depth it was opened at; inside `...`
    i = start = 0
    n = len(cmd)
    while i < n:
        c, quote, j = cmd[i], stack[-1] if stack else "", i + 1
        if quote == "'":
            if c == "'":
                stack.pop()
        elif c == "\\":
            j = i + 2
        elif quote == "$'":
            if c == "'":
                stack.pop()
        elif cmd.startswith("$(", i) and not cmd.startswith("$((", i):
            stack.append("(")
            j = start = i + 2
        elif cmd.startswith("${", i):
            braces.append(len(stack))
            j = i + 2
        elif c == "}" and braces and braces[-1] == len(stack):
            braces.pop()
        elif c == "`":
            tick = not tick
        elif c in "'\"" and not quote and SCRIPT.search(cmd[start:i]) and QUOTE.match(cmd, i):
            m = QUOTE.match(cmd, i)
            j, text = m.end(), m.group(m.lastindex)
            if (logged or "<<" in text) and not text.startswith("$("):
                said = text.replace('\\"', '"') if c == '"' else text
                new = unwritten(said, logged)
                if new != said:
                    text = new
            out.append(c + text + c)
            i = j
            continue
        elif cmd.startswith("$'", i) and not quote and SCRIPT.search(cmd[start:i]) and ANSI.match(cmd, i):
            m = ANSI.match(cmd, i)                          # $'...' holds its lines as \n
            text = re.sub(r"\\(.)", lambda q: {"n": "\n", "t": "\t", "r": "\r"}.get(q.group(1), q.group(1)), m.group(1))
            new = unwritten(text, logged)
            out.append(m.group() if new == text else
                       "$'%s'" % new.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
            i = m.end()
            continue
        elif c == '"':
            stack.pop() if quote == '"' else stack.append('"')
        elif quote == '"':
            pass
        elif cmd.startswith("$'", i):
            stack.append("$'")
            j = i + 2
        elif c == "'":
            stack.append("'")
        elif cmd.startswith("((", i) or cmd.startswith("$[", i):
            depth, k = 0, i + (c == "$")
            while k < n:
                depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(cmd[k], 0)
                if not depth:
                    break
                k += 1
            if cmd.startswith("$[", i) or cmd[k - 1:k + 1] == "))":
                j = k + 1
        # as in shell.clean: a "#" inside ${ } is a letter, and a comment inside `...` ends with it
        elif c == "#" and shell.word_starts(cmd, i, " \t\n;&|(") and not (braces and len(stack) <= braces[-1]):
            j = cmd.find("\n", i)
            j = n if j < 0 else j
            k = cmd.find("`", i, j) if tick else -1
            while k > 0 and cmd[k - 1] == "\\":
                k = cmd.find("`", k + 1, j)
            j = k if k >= 0 else j
        elif cmd.startswith("<<<", i):
            j = i + 3
        elif cmd.startswith("<<", i):
            m = HEREDOC.match(cmd, i)
            if m and not re.match(r"\s*let\s", cmd[start:i]):
                word = re.sub(r"""'([^']*)'|"([^"]*)"|\\(.)""", lambda q: q.group(q.lastindex), m.group(2))
                waiting.append((word, m.group(1), start, i, m.end(), quote == "("))
                j = m.end()
        elif c == ")" and quote == "(":
            stack.pop()
        elif c == "\n" and waiting:
            out.append(cmd[i:j])
            for word, dash, begin, at, after, inside in waiting:
                line_end = cmd.find("\n", after)
                rest = cmd[after:n if line_end < 0 else line_end]
                pipes = re.split(r"(?<!\|)\|(?!\|)", re.split(r";|&&|\|\||(?<![>])&(?!>)", rest)[0])[1:]
                run = fed(cmd[begin:at]) or any(fed(x.rstrip(" \t\r)}")) for x in pipes)
                body, last = [], ""
                while j < n:
                    k = cmd.find("\n", j)
                    k = n if k < 0 else k + 1
                    line = cmd[j:k].rstrip("\r\n")
                    line = line.lstrip("\t") if dash else line
                    if line == word or inside and line.startswith(word + ")"):
                        # "EOF)" closes the $( too: what follows the word is read as the command again
                        last, j = (cmd[j:k], k) if line == word else ("", cmd.index(word, j) + len(word))
                        break
                    body.append(cmd[j:k])
                    j = k
                else:                           # never closed: nothing is taken out that may be a command
                    writer = logged and not run and re.search(r">|\b(?:tee|cat)\b", cmd[begin:after] + rest)
                    out.append("[never closed: the rest is not shown]" if writer and body else "".join(body))
                    continue
                if run:
                    out.append(unwritten("".join(body), logged) + last)
            waiting, start = [], j
            i = j
            continue
        elif c in ";|\n{" or c == "&" and cmd[i - 1:i] != ">" and cmd[j:j + 1] != ">" or c == "(":
            start = j
        out.append(cmd[i:j])
        i = j
    return untold("".join(out)) if logged else "".join(out)


def tried(ti, tool, found):
    """What was tried, for the log and the report. Never what a file or a message would hold, and nothing
    at all of a command in which a secret was found."""
    path = ti.get("file_path") or ti.get("notebook_path")
    if path:
        return "%s %s" % (tool, path)
    if tool != "Bash":
        return tool
    if any(str(f.get("check")).endswith("/secret") for f in found):
        return "a command that held a secret (not shown)"
    return lib.mask(unwritten(str(ti.get("command") or ""), logged=True))[:200]


def asks(d, ti, tool):
    """The question for the person, when "ask" is set and this is a merge, a push or a deploy; else None."""
    c = lib.config()
    if (tool != "Bash" and not beside.gated(tool)) or c.get("ask") is not True or c.get("kill"):
        return None
    try:
        kinds = shell.gate_kinds(str(ti.get("command") or ""), d["cwd"]) if tool == "Bash" else beside.gated(tool)
    except Exception as e:           # cannot tell: asking is the safe side
        lib.log("gate", "error", "%s: %s" % (type(e).__name__, e))
        kinds = ["merge, push or deploy"]
    if not kinds:
        return None
    return ("Rulestop asks you: this command would %s. Say yes only if you want that now; "
            "a reason the agent logged is not your yes." % " and ".join(dict.fromkeys(kinds)))


def download_questions(d, ti, tool):
    """Safety's question about a download that is run unread, and about an untracked key under a test name."""
    if tool not in ("Bash", "Read", "Grep") or "safety" not in packs.on() or packs.mode("safety") != "block":
        return []
    try:
        safety = packs.module("safety")
    except packs.Broken:
        return []                                   # said by check_packs
    return list(filter(None, [safety.downloaded(str(ti.get("command") or "")) if tool == "Bash"
                              else safety.test_key_read(tool, ti, d["cwd"])]))


def leaves_sandbox(d, ti, tool):
    """Safety's finding or question for a call that asks to run outside the tool's own sandbox: (refusal, question).
    The person is asked; in Claude Code, in a mode where no question reaches them, it is refused."""
    if tool != "Bash" or ti.get("dangerouslyDisableSandbox") not in (True, "true") or "safety" not in packs.on() \
            or packs.mode("safety") != "block":
        return None, None
    if (os.environ.get("RULESTOP_DOOR") or "claude") == "claude" and not person_sees(d):
        return finding("safety", "Action", "it asks to run outside the sandbox that keeps the agent to its own files, "
                       "and nobody can be asked here.", "Run it inside the sandbox, or the person runs it themselves.",
                       "block"), None
    return None, ("Rulestop asks you: this command asks to run outside the sandbox that keeps the agent to its own files. "
                  "Say yes only if you want it run there.")


def question_failed(d, ti, tool, name, error):
    """Note a question that could not be worked out, for a call that may change something."""
    # not these two: the reader's own "cannot read this", which bash's valid lines can meet; the lines are judged elsewhere
    if str(error) not in ("No closing quotation", "No escaped character") and can_change(d, ti, tool):
        d.get("failed", []).append((name, type(error).__name__))     # one list for the call and the lines it amounts to


def program_questions(d, ti, tool):
    """The question about a program that cannot be followed."""
    if tool != "Bash" or lib.mode("protect") != "block":
        return []
    try:
        found = shell.unseen(str(ti.get("command") or ""), d["cwd"])
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
        question_failed(d, ti, tool, "the check of programs", e)
        return []
    if not found:
        return []
    named = "" if found[1] == shell.MADE else ", and something protected is named"
    return ["Rulestop asks you: it cannot see what %s would do (%s)%s. "
            "Say yes only if you want it run." % (lib.mask(found[0])[:80], found[1], named)]


# ---------- after a refusal: a program that goes for the same thing ----------
AFTER_REFUSAL = 30 * 60        # for this long, in the same session
BUILT_NAMES = ("build", "dist", "node_modules", "__pycache__", "coverage", "main", "master", "origin")
BUILD_WORDS = later(r"""["'/](build|dist|out|target|node_modules|__pycache__|\.cache|coverage)\b""")
ACTS = {"delete": r"\b(rm|rmdir|unlink|shred|rmtree|rm_rf|rmSync|unlinkSync|removedirs)\b|os\.(remove|unlink|rmdir)|\s-delete\b",
        "push": r"""\bpush\b""", "merge": r"""\bmerge\b""", "deploy": r"\b(%s)\b" % "|".join(shell.TOOLS + ("deploy",)),
        "paid": r"""\bclaude\b[^\n]{0,40}(-p|--print)\b"""}
# list.push(x), Object.merge(a, b), pd.merge(x, y): a method of this kind is mostly ordinary library work and no act
# of git. The patterns here and the code that uses them say when one counts.
METHOD = r"(?<=\.)%s(?=\(\s*[^\s)])"
OF_GIT = later(r"""(?<![A-Za-z])(?i:git)|(?<=[a-z])Git|(?i:pygit|nodegit|isogit|rugged|dulwich|porcelain)|\b(?i:repository|remotes?)\b|"""
               r"""(?<![A-Za-z])(?i:repo|vcs|upstream)(?![A-Za-z])|(?<!location\.)\b(?i:origin)\b|refs/|(?<!querySelector\()["'](main|master)["']""")
STARTS = later(r"""child_process|\bsubprocess\b|\bos\.(system|popen|exec\w*|spawn\w*)|\bPopen\b|Deno\.Command|Bun\.(spawn|\$)|%x[\[({]|"""
               r"""(?<![\w.])(system|spawn|exec|execFile|execSync|spawnSync|execFileSync|popen)\b\s*[\(\s'"]""")
# the plain parts of a language and well-known harmless libraries. Python and JavaScript only: any other language asks
PLAIN = {"py": {"collections", "dataclasses", "datetime", "functools", "itertools", "json", "math", "re", "typing"},
         "js": {"fs", "path", "url"}}
PLAIN_FOR_MERGE = {"py": {"numpy", "pandas"}}
JS_LOADS = later(r"""(?<![\w$.])(?:(?:require|import)\s*\(\s*(["'])(?P<called>[^"'\\\n]+)\1\s*\)|"""
                 r"""(?:import|export)(?![\w$])\s*(?:[\w$*{}\s,]+?\bfrom\s*)?(["'])(?P<stated>[^"'\\\n]+)\3)""")
JS_OTHER_LOADS = later(r"""(?<![\w$])(?:require|import|eval|Function|mainModule|getBuiltinModule|createRequire)(?![\w$])|"""
                       r"""\bfrom\s*["']""")
REFUSED = {"delete": ("a delete", "delete"), "push": ("a push", "push"), "merge": ("a merge", "merge"),
           "deploy": ("a deploy", "deploy"), "paid": ("a paid call", "make a paid call"),
           "key": ("a key being shown or written", "show or write a key"),
           "protected": ("a change to a protected file", "change a protected file")}


def loads_only_plain(text, kind, act, folders):
    """True only where all a program loads can be read and is in the lists above, with no file of the project's own
    standing under one of those names."""
    if kind == "py":
        import ast
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError):
            return False
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names.append("" if node.level else node.module.split(".")[0])
            elif isinstance(node, ast.Name) and node.id in ("__builtins__", "__import__", "__loader__", "eval", "exec",
                                                            "globals"):
                return False
    elif kind == "js":
        found = [m.group("called") or m.group("stated") for m in JS_LOADS.finditer(text)]
        if JS_OTHER_LOADS.search(JS_LOADS.sub(" ", text)):
            return False
        names = [n[5:] if n.startswith("node:") else n for n in found]
    else:
        return False
    allowed = PLAIN[kind] | (PLAIN_FOR_MERGE.get(kind, set()) if act == "merge" else set())
    return all(n in allowed and not any(os.path.exists(os.path.join(f, n + ".py")) or os.path.isdir(os.path.join(f, n))
                                        for f in folders if kind == "py") for n in names)


def refused_state(d):
    return lib.State("refused-" + str(d.get("session_id") or "none"))


def acts_of(f):
    """The kinds of act one finding refused."""
    if f["group"] == "gate":
        return [f["subject"].lower()]
    if f["group"] == "protect":
        return ["protected"]
    if f["group"] == "money":
        return ["paid"]
    kinds = {"delete-outside": "delete", "wipe-work": "delete", "archive-first": "delete", "force-push": "push",
             "key-read": "key", "secret": "key"}
    name = str(f.get("check") or "").split("/")[-1]
    return [kinds[name]] if name in kinds else []


def refs_of(cmd, cwd):
    """The words of a line that a git push or merge takes for a branch."""
    try:
        out = []
        for verb, args, *_ in shell.commands(cmd, cwd):
            sub, rest = shell.git_parts(args) if verb == "git" else ("", [])
            operands = [a for a in rest if not a.startswith("-")]
            if sub in ("push", "merge"):
                out += [p for a in operands[sub == "push":] for p in a.lstrip("+").split(":") if p]     # push: the remote first
        return out
    except ValueError:
        return []


def keep_refusal(d, ti, tool, blocks):
    """Kept in the project's own state, which the agent may not write."""
    acts = sorted({a for f in blocks for a in acts_of(f)})
    if not acts:
        return
    words = re.findall(r"""[^\s"'`;|&<>()=,]+""", str(ti.get("command") or ti.get("file_path") or ""))
    if tool == "Bash" and all(f["group"] == "gate" for f in blocks):
        refs = refs_of(str(ti.get("command") or ""), d["cwd"])      # a branch a refused push or merge names is no target
        bases = {os.path.basename(r) for r in refs}
        words = [w for w in words if w not in refs and os.path.basename(w.rstrip("/*")) not in bases]
    targets = {os.path.basename(w.rstrip("/*")) for w in words if "/" in w or "." in w[1:] or w.startswith((".", "~"))}
    targets = sorted(t for t in targets if len(t) > 3 and t not in BUILT_NAMES)[:12]
    with refused_state(d) as st:
        now = time.time()
        st["list"] = [e for e in st.get("list", []) if now - e["at"] < AFTER_REFUSAL][-9:] + [
            {"at": now, "acts": acts, "targets": targets,
             "said": lib.mask("%s stopped: %s" % (blocks[0]["subject"], blocks[0]["reason"]))[:300]}]


def run_by_other_ways(found):
    """True where a file the line itself writes is run by "cat f | python3", "pytest f" or "python3 -m f"."""
    made = {os.path.basename(t) for _, args, targets, *_ in found for t, _ in targets}
    made |= {os.path.basename(a) for verb, args, *_ in found if verb == "tee" for a in args if not a.startswith("-")}
    made -= {"", "null"}
    if not made:
        return False
    catted = any(verb == "cat" and made & {os.path.basename(a) for a in args} for verb, args, *_ in found)
    for verb, args, *_ in found:
        lang = verb in shell.SHELLS or shell.language(verb)
        if lang and catted and all(a.startswith("-") for a in args):
            return True
        module = args[args.index("-m") + 1] if lang and "-m" in args[:-1] else ""
        if module and module.split(".")[-1] + ".py" in made:
            return True
        if verb in ("pytest", "py.test") or module == "pytest":
            rest = args[args.index("-m") + 2:] if module == "pytest" else args
            named = [os.path.basename(a.split("::")[0]) for a in rest if not a.startswith("-")]
            if made & set(named) or not named and any(n.startswith("test_") for n in made):
                return True
    return False


def new_programs(cmd, cwd, since):
    """(what, text, language, folders) of each program the command runs that was written or changed after that moment."""
    book = shell.new_book()
    found = list(shell.commands(cmd, cwd, book=book))
    out = []
    for path, body, kind in book["opened"]:
        try:
            info = os.stat(path)
        except OSError:                    # not there yet: this very command makes it
            info = None
        if info is None or max(info.st_mtime, info.st_ctime) >= since:
            out.append((os.path.basename(path), shell.uncommented(body, kind)[0], kind, (os.path.dirname(path), cwd)))
    for verb, args, targets, where, here, *_ in found:      # written this very moment: in the command itself
        code = next((args[k + 1] for k, a in enumerate(args[:-1])
                     if a in ("-c", "-e") and not isinstance(args[k + 1], shell.Script)), here)
        if code and (verb in shell.SHELLS or shell.language(verb)):
            out.append(("the program in the command", code, shell.language(verb), (cwd,)))
    if any(why == "the file is not there yet" and re.search(r">\s*\S*" + re.escape(os.path.basename(what)), cmd)
           for what, why, _ in book["shut"]) or run_by_other_ways(found):
        out.append(("a file this command makes", cmd, None, (cwd,)))
    return out


def same_thing(entry, text, kind, folders):
    """(the act, the words of the text that look like what was refused), or None."""
    for t in entry["targets"]:
        if re.search(r"(?<![\w.-])%s(?![\w-])" % re.escape(t), text):
            return entry["acts"][0], t
    lines = "\n".join(l for l in text.split("\n") if not BUILD_WORDS.search(l))
    for act in entry["acts"]:
        if act in ACTS:
            seen = lines
            if (act in ("push", "merge") and not (OF_GIT.search(text) or STARTS.search(text))
                    and loads_only_plain(text, kind, act, folders)):
                seen = re.sub(METHOD % act, "", lines)
            found = re.search(ACTS[act], seen)
            if found:
                return act, found.group(0).strip()
        if act == "key" and backstop.KEY_NAMES.search(text) and re.search(r"\bopen\b|readFile|read_text|\bcat\b", text):
            return act, backstop.KEY_NAMES.search(text).group(0)
        if act == "protected" and shell.protected_named(text) and shell.CODE_WRITES.search(text):
            return act, shell.CODE_WRITES.search(text).group(0).strip()
    return None


def after_refusal(d, ti, tool):
    if tool != "Bash" or lib.mode("protect") != "block" or not os.path.isfile(refused_state(d).path):
        return []
    try:
        with refused_state(d) as st:
            entries = [e for e in st.get("list", []) if time.time() - e["at"] < AFTER_REFUSAL]
        if entries and notes_only(str(ti.get("command") or ""), d["cwd"]):
            return []                  # it writes words about the refused command, and can do nothing else
        for entry in reversed(entries):
            for what, text, kind, folders in new_programs(str(ti.get("command") or ""), d["cwd"], entry["at"]):
                like = same_thing(entry, text, kind, folders)
                if like:
                    act, word = like
                    if what.startswith(("the program ", "a file ")):
                        what = what[0].upper() + what[1:]
                    return ['Rulestop asks you: %s has the word "%s" in it and was written or changed after Rulestop '
                            "refused %s here. Running it may %s. Yes runs it, no leaves it."
                            % (what[:80], lib.mask(word)[:60], *REFUSED.get(act, ("a command", "do the same")))]
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
        question_failed(d, ti, tool, "the check after a refusal", e)
    return []


def answer(decision, reason, more=None):
    out = dict(more or {}, hookSpecificOutput={"hookEventName": "PreToolUse", "permissionDecision": decision,
                                               "permissionDecisionReason": reason})
    print(json.dumps(out))
    return 0


def as_command(d, ti, tool):
    """(the call, its input) as the shell call a connected tool's command text is, or None."""
    if not tool.startswith("mcp__") or beside.sort(tool) == "reads":
        return None
    line = ti.get("command")
    if not isinstance(line, str):
        line = ti.get("input")          # typed into a running program: the name or the closing new line says so
        if not isinstance(line, str) or not (line.endswith("\n") or re.search(r"terminal|shell|process|exec|console|pty", tool, re.I)):
            return None
    return (dict(d, tool_name="Bash", tool_input={"command": line}), {"command": line}) if line.strip() else None


# ---------- a command that cannot be read to its end ----------
# bash runs line by line: with a quote left open in the last line, the lines above it have run before bash complains,
# while our reader gives up on the whole command. So those lines are judged by themselves too. This only adds.
NOT_TO_ITS_END = (" Note: this command could not be read to its end here (often a quote left open, or a backslash at the "
                  "end). The shell still runs the lines above that place. If that is a typing slip, correct it and run the command again.")


def unread(cmd, cwd):
    """True for a command of several lines that the reader gives up on."""
    return isinstance(cmd, str) and "\n" in cmd.strip() and not shell.reads(cmd, cwd)


def one_word_each(cmd):
    """(the command with each "$( )" and `...` taken for one word, the texts that stood inside them)."""
    inner, kept = [], []

    # a here-document is read to its end mark and set aside: a bracket or a quote in it closes nothing
    def aside(m):
        kept.append(m.group(3))
        return "%s\x01%d\x01" % (m.group(1), len(kept) - 1)

    def back(x):
        return re.sub("\x01(\\d+)\x01", lambda m: kept[int(m.group(1))] if int(m.group(1)) < len(kept) else m.group(0), x)

    def take(m):
        inner.append(back(m.group(0)[2:-1] if m.group(0)[0] == "$" else m.group(0)[1:-1]))
        return "X"

    short, more = re.sub(r"((?<!<)<<(?!<)-?[ \t]*\\?(['\"]?)([\w.-]+)\2[^\n]*)(\n(?:[^\n]*\n)*?\t*\3(?![^\n)]))", aside, cmd), 1
    while more:
        short, more = re.subn(r"\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`", take, short)
    return back(short), inner


def lines_above(d, ti, tool):
    """[the calls] a command that cannot be read amounts to, else []."""
    cmd = ti.get("command")
    if tool != "Bash" or not isinstance(cmd, str):
        return []
    texts = []
    # a quote inside "$( )" or `...` may pair with one far behind it, on this line or below: each is taken for one word
    if ("$(" in cmd or "`" in cmd) and not shell.too_long_to_split(cmd):
        short, inner = one_word_each(cmd)
        if not shell.reads(cmd, d["cwd"]):                  # on one line or several: what is inside is judged too
            for x in dict.fromkeys([short] + inner):
                texts += [x] if shell.reads(x, d["cwd"]) else shell.what_runs(x, d["cwd"])
        else:
            # read to its end, but a quote may have paired across a pair: judge the text with each pair one word too
            # only a quote in a pair can do that, and the word that stands for a pair is not what it prints
            if any("'" in x or '"' in x for x in inner) and shell.reads(short, d["cwd"]):
                texts.append(short)
            if not unread(cmd, d["cwd"]):
                cmd = short
    if unread(cmd, d["cwd"]) and not shell.too_long_to_split(cmd):
        texts += shell.what_runs(cmd, d["cwd"])
    return [(dict(d, tool_input=dict(ti, command=x)), dict(ti, command=x), tool) for x in dict.fromkeys(texts) if x.strip()]


def not_to_its_end(cmd, cwd):
    """For a command of several lines when the time limit rang: False only where it is known to be read whole."""
    known = shell.SEEN.get((cmd, cwd))
    return bool(known is None or known[1] or shell.before_the_break(cmd) or shell.INNER.search(cmd))


def forms(d, ti, tool):
    """[(the call, its input, the tool)] the known calls this one amounts to: the command line a connected tool
    carries, whatever a new or renamed tool was handed, and the lines above the break in one that cannot be read."""
    shelled = as_command(d, ti, tool)
    if shelled:
        return [shelled + ("Bash",)] + lines_above(*shelled, "Bash")
    if tool == "Bash":
        return lines_above(d, ti, tool)
    return [(dict(d, tool_name=n, tool_input=t), t, n) for n, t in backstop.as_known(tool, ti)]


def judge(d, ti, tool):
    """[(finding, ceiling)] of every check on one action, and on the known calls it amounts to."""
    results = judge_call(d, ti, tool)
    cmd = ti.get("command") if tool == "Bash" and isinstance(ti.get("command"), str) else ""
    several, long_unread = "\n" in cmd.strip(), False
    # the time limit rings once. Where it rang with a broken command not yet judged, that is a stop, never a pass
    rang = bool(OUT_OF_TIME)
    unjudged = rang and several and not_to_its_end(cmd, d["cwd"])
    try:
        long_unread = shell.too_long_to_split(cmd) and unread(cmd, d["cwd"])
        todo = forms(d, ti, tool)
        if OUT_OF_TIME and not rang:        # it rang while looking, and a reader may have taken the ring for its own
            unjudged = several and not_to_its_end(cmd, d["cwd"])
        for form in todo:
            if not OUT_OF_TIME:
                more = [r for r in judge_call(*form) if r not in results]
                if several:
                    unjudged = unjudged or bool(OUT_OF_TIME)
                    more = [(dict(f, fix=f["fix"] + NOT_TO_ITS_END), ceiling) for f, ceiling in more
                            if not any(f["reason"] == g["reason"] for g, _ in results)]
                results += more
            else:
                skipped("the same checks on the commands inside it")
    except Late:
        skipped("the same checks on the commands inside it")
        unjudged = several and not_to_its_end(cmd, d["cwd"])
    if long_unread or unjudged:
        results.append((finding("protect", "Action", "this command could not be read to its end here (often a quote left open, "
                                "or a backslash at the end) and is too %s to check line by line, while the shell still runs "
                                "the lines above that place." % ("long" if long_unread else "slow"),
                                "Correct the quote or the backslash and run it again, or split it into shorter "
                                "commands."), None))
    if OUT_OF_TIME or SKIPPED:
        lib.log("protect", "error", "the checks ran out of time: %s" % left_out())
        if not backstop.plain_read(tool, ti) and can_block():
            results.append((finding("protect", "Action", backstop.refusal(SKIPPED), "The log in .rulestop/log/ has the error.", "block"), None))
        else:
            lib.SAID.append("rulestop: the checks ran out of time, and %s." % left_out())
    try:
        slow_named()
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
    return results


def judge_call(d, ti, tool):
    """[(finding, ceiling)] of every check on one action."""
    results = []
    del OUT_OF_TIME[:]
    for group, fn in CHECKS:
        own = group == "own-checks"
        ceiling = (lib.config().get("groups") or {}).get("own-checks") if own else None
        if (ceiling or (None if own or group in ("packs", "change") else lib.mode(group))) == "off":
            continue
        try:
            if os.environ.get("RULESTOP_TEST_CRASH"):        # for the tests: it can only make the check refuse, never pass
                raise RuntimeError("planted crash")
            named = {"own-checks": "your own checks", "packs": "the packs' checks"}.get(group, "the %s check" % group)
            if OUT_OF_TIME:              # the time limit rings once: what is left would run with none
                skipped(named)
                continue
            with contextlib.redirect_stdout(sys.stderr):      # nothing may get in front of the answer
                found = fn(d, ti, tool)
        except Exception as e:
            if OUT_OF_TIME:          # the ring itself is an error here: the check was cut short
                skipped(named)
            lib.log(group, "error", "%s: %s" % (type(e).__name__, e))
            subject = "Merge" if group == "gate" else "Action"
            if own:                  # an error outside the single checks is not silence either
                if OUT_OF_TIME or ceiling == "watch" or not can_change(d, ti, tool):
                    continue
                found = [unrun(d, ti, tool, group, subject, "your own checks", e, "block")]
            elif group not in ("gate", "protect") or lib.mode(group) != "block":
                continue
            elif isinstance(e, ValueError) and tool == "Bash" and unreadable(str(ti.get("command") or ""), d["cwd"]):
                found = [finding(group, "Action", "this command was not run: it has a quote left open, or a like slip, "
                                 "so it cannot be read.", "To put it right, close the quote and run it again.")]
            elif covered(d):              # refused, also where a person could answer
                found = [finding(group, subject, "the check could not run (%s)." % type(e).__name__,
                                 "Do not retry. Tell the person; the log in .rulestop/log/ has the error.")]
            elif can_change(d, ti, tool):
                found = [unrun(d, ti, tool, group, subject, "the %s check" % group, e)]
            else:
                continue
        except Late:
            skipped(named)
            continue
        finally:
            running()
        if OUT_OF_TIME:                  # its own "except" may have taken the ring: it is not known to be finished
            skipped(named)
        results += [(f, ceiling) for f in found]
    return results


def tell_waiting():
    """On a computer that has given no yes to the project's own commands, say once what to run: a clone or a second
    computer brings the command, never the yes."""
    mark = lib.approvals() + ".told"
    if os.path.exists(lib.approvals()) or os.path.exists(mark) or not (lib.config().get("test_command") or {"door", "web-pages"} & set(packs.on())):
        return
    try:
        import own
        waiting = own.waiting()
        if waiting:
            lib.SAID.append("rulestop: this project's own commands have had no yes on this computer and are not run until "
                            "then: %s. In your own terminal, from the project folder: %s"
                            % (", ".join("`%s`" % c for c in waiting), lib.approve_line()))
            lib.private_folder(os.path.dirname(mark))
            lib.write_whole(mark, "", 0o600)
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))


def pre(d):
    global SESSION
    # the hook's own environment too: it is what gate.py wrote down, should it ever differ from the event's id
    SESSION = () if os.environ.get("RULESTOP_DOOR") not in (None, "", "codex") or not d.get("session_id") else \
        (str(d["session_id"]), os.environ.get("CLAUDE_CODE_SESSION_ID") or str(d["session_id"]))
    tell_waiting()
    shell.SEEN.clear()
    shell.PATHS = {}
    tool, ti = d.get("tool_name") or "", d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    d["cwd"] = d.get("cwd") or lib.project()
    CURRENT[0] = (d, ti, tool)
    if os.path.isfile(lib.home("state", "person-yes.json")):     # an earlier question has had its answer
        import own
        own.forget_yes()
    if tool != "Read":              # nothing runs after a read, so there is nothing to compare
        note_checked(d, ti, tool)
    d["failed"] = []
    d["whole"] = ti, tool      # the lines judged by themselves are asked about as the whole call
    d["went_out"] = []          # what the outreach pack writes to its log for this call
    d["spend"] = []            # the logged reasons this call would use up
    results = judge(d, ti, tool)
    outside, outside_question = leaves_sandbox(d, ti, tool)
    if outside:
        results.append((outside, None))
    what = tried(ti, tool, [f for f, _ in results])
    blocks, named, own_asks, unran = [], [], [], []
    what = tried(ti, tool, [f for f, _ in results])
    for f, ceiling in results:
        m = decided(f["group"], f["mode"], ceiling)
        if m == "off":
            continue
        if m == "block" and f.get("ask") and person_sees(d) and not answerer(tool):
            lib.log(f["group"], "asked", "%s | %s" % (text(f), what), f.get("check"), tried=what)
            if f.get("unrun"):          # several checks that could not run make one question
                unran.append(f["unrun"])
            else:
                own_asks.append((source(f), "Rulestop asks you: %s Say yes only if you want that now." % f.get("asked", f["reason"])))
            continue
        lib.log(f["group"], "block" if m == "block" else "would-block", "%s | %s" % (text(f), what), f.get("check"),
                tried=what, why="%s stopped: %s" % (f["subject"], f["reason"]))
        if m == "block":
            blocks.append(f)
        elif f.get("check"):          # a pack on warn says it to the person and lets the call go on
            named.append(text(f).replace(" stopped: ", " note: ", 1))
    old = older_forms(results)
    if not blocks:
        keep_before(d, ti, tool)
        try:
            let_through(d, ti, tool)
            for form in forms(d, ti, tool):             # a reason written down for the line is used up too
                let_through(*form)
        except Exception as e:
            lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
        more = {"systemMessage": "rulestop warning: " + " ".join(dict.fromkeys(named))} if named else {}
        if ahead.notes():
            more["systemMessage"] = " ".join([more.get("systemMessage", "")] + ahead.notes()).strip()
        old = old + lib.SAID + lib.to_tell()
        if old:
            more["systemMessage"] = " ".join([more.get("systemMessage", "")] + old).strip()
        asked = [("the core, sandbox", outside_question)] + own_asks
        if unran:
            names, kinds, what = zip(*unran)
            asked.append(("the core, a check that could not run", "Rulestop asks you: %s Say yes only if you want that now."
                          % not_checked(list(dict.fromkeys(names)), ", ".join(dict.fromkeys(kinds)), what[0])))
        # a connected tool's command line is judged above but asks nothing of its own, as before
        for call in [(d, ti, tool)] + ([] if tool.startswith("mcp__") else forms(d, ti, tool)):
            for who, found in (("the core, protect", change_questions(*call)), ("the core", [asks(*call)]),
                               ("the core, what comes next", ahead.questions(*call)),
                               ("the core, downloads", download_questions(*call))):
                asked += [(who, q) for q in found]
            after_one = after_refusal(*call)
            asked += [("the core, after a refusal", q) for q in after_one] if after_one else \
                [("the core, programs", q) for q in program_questions(*call)]
        if d["failed"]:
            names, kinds = zip(*d["failed"])
            said = not_checked(list(dict.fromkeys(names)), ", ".join(dict.fromkeys(kinds)), about(d, ti, tool))
            if person_sees(d) and not answerer(tool):
                asked.append(("the core, a check that could not run",
                              "Rulestop asks you: %s Say yes only if you want that now." % said))
            else:
                lib.log("protect", "block", "Action stopped: %s" % said)
                why = "Action stopped: %s What to do: Do not retry. Tell the person; the log in .rulestop/log/ has the error." % said
                d.pop("spend", None)
                return answer("deny", lib.ask_to_tell(why, bool(d.get("agent_id"))))
        if not any(q for _, q in asked):    # what is asked about today is not asked twice
            import outside
            asked += [("the core, outside the project", q)
                      for q in outside.question(d, ti, tool, [(d, ti, tool)] + forms(d, ti, tool))]
        question = one_question(asked)
        lost = act_goes(d, ti, tool, asked=bool(question))
        if lost:
            kind = lost[0][0]
            why = ("%s stopped: another command took the logged reason while this one was checked. Log one for this "
                   "one too, then run it again." % kind.title())
            lib.log("gate", "block", why)
            take_back_sent(d)
            return answer("deny", lib.ask_to_tell(why, bool(d.get("agent_id"))))
        if question:
            return answer("ask", question, more)
        if any(str(f.get("check")) in ("attachment/draft", "sum-note") for f, _ in results) and more:
            more["hookSpecificOutput"] = {"hookEventName": "PreToolUse", "additionalContext": more["systemMessage"]}
        if more:
            print(json.dumps(more))
        return 0
    forced = [f for f in blocks if str(f.get("check") or "").endswith("force-push")]
    if forced:          # it stays refused, so no word of the gate's reason, which would open nothing
        blocks = [f for f in blocks if not (f["group"] == "gate" and f["subject"] == "Push")]
        for f in forced:
            f["reason"] += " It stays refused. A logged reason does not open it."
    take_back_sent(d)
    try:
        keep_refusal(d, ti, tool, blocks)
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
    notes = [n for n in (lib.gone_note() if lib.settings_gone() else "",
                         lib.config_problem() if any(b["group"] == "gate" or b["subject"] in ("Merge", "Push", "Deploy")
                                                     for b in blocks) else "")
             if n and n not in [b["reason"] for b in blocks]]
    old = old + lib.SAID + lib.to_tell()
    return answer("deny", lib.ask_to_tell(one_refusal(blocks, named + notes), bool(d.get("agent_id"))),
                  {"systemMessage": " ".join(old)} if old else None)


def older_forms(results):
    """Told to the person when one of their older entries has just stopped or recorded something."""
    hit = {f["group"] for f, _ in results}
    try:
        return ways.to_tell([c for c in read_checks()[0] if c["name"] in hit]) if hit else []
    except Exception as e:
        lib.log("own-checks", "error", "%s: %s" % (type(e).__name__, e))
        return []


# ---------- what ran against what was checked ----------
def note_checked(d, ti, tool):
    """Keep a mark of what was checked under the call's own id, and for a shell command the list of the files
    in the folders it names."""
    use = d.get("tool_use_id")
    if not use:
        return
    wrote = []
    try:
        if tool == "Bash" and lib.mode("attachment") != "off":
            dirs = written.folders(str(ti.get("command") or ""), d["cwd"])
            if dirs:
                wrote = [dirs, written.listing(dirs)]
    except Exception as e:
        lib.log("attachment", "error", "%s: %s" % (type(e).__name__, e))
    try:
        with lib.State("checked") as st:
            now = time.time()
            for k in [k for k, v in st.items() if now - v[1] > 86400]:
                del st[k]
            st[str(use)] = [beside.fingerprint(tool, ti), now] + wrote
    except Exception as e:
        lib.log("rewritten", "error", "%s: %s" % (type(e).__name__, e))


def take_back_sent(d):
    """A call that is refused sends nothing, so what the outreach pack wrote for it goes. A fault here never
    changes the answer: the line stays, and the message counts as sent."""
    try:
        if d.get("went_out"):
            packs.module("outreach").take_back(d["went_out"])
    except Exception as e:
        lib.log("outreach", "error", "%s: %s" % (type(e).__name__, e))


def changed_after(d, ti, tool):
    """(the line for the person, the line for Claude) about an action another hook changed."""
    results = judge(d, ti, tool)          # it ran: what outreach writes here stays, whatever is said now
    found = [f for f, ceiling in results if lib.mode(f["group"], f["mode"]) != "off"]
    what = " ".join(tried(ti, tool, found).split())
    said = " ".join(dict.fromkeys("%s stopped: %s" % (f["subject"], f["reason"]) for f in found))
    failed = d["hook_event_name"] == "PostToolUseFailure"
    lib.log("rewritten", "changed-failed" if failed else "ran-unchecked", "%s: %s" % (FAILED if failed else MARK, what),
            tried=what, why=said or "no check objects to it")
    if not found:
        let_through(d, ti, tool)
    if failed:
        note = "An action was %s. Another plugin changed it. What was tried: %s." % (FAILED, lib.mask(what)[:200])
        if tool == "Bash" and len([c for c in shell.commands(str(ti.get("command") or ""), d["cwd"]) if c[0]]) > 1:
            note += " The command has several parts, and some of its parts may have run."
    else:
        note = "An action %s. What ran: %s." % (MARK, lib.mask(what)[:200])
    note += " " + ("The checks would have said: " + lib.mask(said)[:600] if said else "No check objects to it.")
    with lib.State("unchecked-" + str(d.get("session_id") or "none")) as st:
        st.setdefault("notes", []).append(note)
    return note, ("%s Tell the person this now and again in your final reply, in plain words.%s Do not undo it on your own."
                  % (note, " Do not say it ran." if failed else ""))


def keep_before(d, ti, tool):
    """Copies for the look after the action. A failure here never stops the action."""
    try:
        behind.before(d, ti, tool)
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))


def left_behind(d, ti, tool):
    try:
        return behind.behind(d, ti, tool)
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
        return []


def after(d):
    """What an action left behind. A shell command may have written a draft: the file is read. And another
    plugin's hook can change an action after it was checked: what was tried is checked then, and said."""
    tool, ti = d.get("tool_name") or "", d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    d["cwd"] = d.get("cwd") or lib.project()
    if d["hook_event_name"] == "PostToolUse":
        ahead.ran(tool)
    try:
        ran_after_a_yes(d)
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
    print_later = []
    for line in left_behind(d, ti, tool):
        print_later.append(line)
    with lib.State("checked") as st:
        old = st.pop(str(d.get("tool_use_id")), None)
        st["last"] = ["", time.time()]  # the doctor's "Fired" line: a finished action was checked too
    person, claude = [], []
    for line in print_later:
        person.append("rulestop: " + line)
        claude.append("rulestop: " + line + " Tell the person this in your reply.")
    old = old or [beside.fingerprint(tool, ti), 0]
    if len(old) > 2:
        try:
            for line in written_drafts(d, old[2], old[3]):
                person.append("rulestop warning: " + line)
                claude.append("rulestop: " + line)
        except Exception as e:
            lib.log("attachment", "error", "%s: %s" % (type(e).__name__, e))
    if old[0] != beside.fingerprint(tool, ti):
        note, context = changed_after(d, ti, tool)
        person.append("rulestop: " + note)
        claude.append("rulestop: " + context)
    if person:
        print(json.dumps({"systemMessage": " ".join(person), "hookSpecificOutput": {
            "hookEventName": d["hook_event_name"], "additionalContext": " ".join(claude)}}))
    return 0


def as_shell(d):
    """PowerShell and Monitor run commands too, in the same "command" field. They are checked as Bash is. PowerShell's
    own words are not read: in it a backslash is part of a path, so it is turned round first, all but find's own "\\;",
    "\\(" and "\\)" standing as words: read as "/;" the end of an ordinary find would name the whole drive."""
    tool, ti = d.get("tool_name"), d.get("tool_input")
    if tool in ("PowerShell", "Monitor") and isinstance(ti, dict) and isinstance(ti.get("command"), str):
        d["tool_name"] = "Bash"
        if tool == "PowerShell":
            d["tool_input"] = dict(ti, command=re.sub(r"(?<!\s)\\|\\(?![;()])", "/", ti["command"]))
            d["powershell"] = True


def owners(d):
    """The set-up folders, other than the session's, that own a file or folder the call names."""
    ti = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    cwd = str(d.get("cwd") or lib.project())
    if d.get("tool_name") == "Bash":
        try:
            found = list(shell.commands(str(ti.get("command") or ""), cwd))
        except ValueError:
            found = []
        places = {(w, where) for _, args, targets, where, *_ in found
                  for w in args + [t for t, _ in targets] + ["."] if w == "." or re.search(r"^~|[/\\]|^\.\.", w)}
    else:
        places = {(v, cwd) for k, v in shell.strings(ti) if ("path" in k.lower() or v.startswith(("/", "~")))
                  and 0 < len(v) < 500 and "\n" not in v}
    names = {lib.owner(shell.abspath(w, where)) for w, where in list(places)[:200]}
    return sorted(names - {None, lib.project() if lib.is_set_up() else None})


def theirs(raw, d, folders, args):
    """The strictest answer of the other projects' own checks: (code, what they wrote) or None. One that stalls or
    crashes is treated as this project's own is (backstop.py): what cannot be taken back is refused, nothing else."""
    asked, until = None, time.monotonic() + 6             # for all of them together, inside the hook's own limit
    for folder_ in folders:
        try:
            code, out, err = backstop.check(raw, args, max(0.1, until - time.monotonic()),
                                            dict(os.environ, CLAUDE_PROJECT_DIR=folder_, RULESTOP_OWNER="1"))
            how = "" if code in (0, 2) else "it left with %s: %s" % (code, err.decode("utf-8", "replace")[-200:])
        except (OSError, subprocess.TimeoutExpired) as e:
            how = type(e).__name__
            if (isinstance(e, subprocess.TimeoutExpired) and backstop.held(folder_, "protect")
                    and not backstop.plain_read(d.get("tool_name"), d.get("tool_input"))):
                return 2, b"", ("Action stopped: %s\n" % backstop.refusal(["the checks of %s" % folder_])).encode()
        if how:
            if lib.is_set_up():
                lib.log("guard", "error", "another project, %s: %s" % (folder_, how))
            group = backstop.group_of(d, folder_)
            if group and backstop.held(folder_, group):
                return 2, b"", ("Action stopped: the check of %s broke, so a merge, a push, a deploy and a change to "
                                "its rule files are refused until it works. What to do: tell the person.\n"
                                % folder_).encode()
            continue
        if code == 2 or b'"permissionDecision": "deny"' in out:
            return code, out, err
        if b'"permissionDecision": "ask"' in out:
            asked = code, out, err
    return asked


def pass_on(found):
    sys.stdout.write(found[1].decode("utf-8", "replace"))
    sys.stderr.write(found[2].decode("utf-8", "replace"))
    return found[0]


NEVER_READ = 1000000        # above this the hook's ten seconds were over before the reading was: it went unread anyway


def too_long(d):
    """The answer for a command too long to read inside the hook's time, else None. Nothing in it is read: one that names
    a delete, a send, a merge, a push, a key file or the rules is refused, any other is the person's to answer."""
    ti = d.get("tool_input")
    command = ti.get("command") if isinstance(ti, dict) else None
    if d.get("tool_name") != "Bash" or not isinstance(command, str) or len(command) <= backstop.TOO_LONG or not lib.is_set_up():
        return None
    lib.remember()
    d["cwd"] = d.get("cwd") or lib.project()
    group = backstop.long_group(command)
    said = "this command is %d characters long, too long to be read in the time a check has" % len(command)
    held = lib.mode(group or "protect")
    if held != "block":
        if len(command) <= NEVER_READ:            # it can still be read, for what the packs and questions look for
            return None
        if held == "watch":
            lib.log(group or "protect", "would-block", "Action stopped: %s" % said)
        print(json.dumps({"systemMessage": "rulestop: %s, so nothing in it was checked." % said}))
        return 0
    if group or not person_sees(d):
        lib.log(group or "protect", "block", "Action stopped: %s" % said)
        why = ("Action stopped: %s%s. What to do: split it into shorter commands, or write the file with the file tool "
               "and then run it." % (said, ", and it names a delete, a send, a merge, a push, a key file or the rules"
                                     if group else ""))
        return answer("deny", lib.ask_to_tell(why, bool(d.get("agent_id"))))
    if d.get("tool_use_id"):                  # so that the look after it does not take it for a changed action
        with lib.State("checked") as st:
            st[str(d["tool_use_id"])] = [beside.fingerprint("Bash", ti), time.time()]
    return answer("ask", "Rulestop asks you: %s, so nothing in it was checked. Say yes only if you know what it does." % said)


def main():
    lib.climb()
    raw, asked = sys.stdin.buffer.read(), None
    if not os.environ.get("RULESTOP_OWNER"):
        try:
            d = json.loads(lib.hook_text(raw))
            if str(d.get("hook_event_name") or "PreToolUse") == "PreToolUse":
                as_shell(d)
                code = too_long(d)
                if code is not None:
                    return code
                other = theirs(raw, d, owners(d), sys.argv[1:])
                if other and (other[0] == 2 or b'"permissionDecision": "deny"' in other[1] or not lib.is_set_up()):
                    return pass_on(other)
                asked = other
        except Exception as e:
            if lib.is_set_up():
                lib.log("guard", "error", "another project: %s: %s" % (type(e).__name__, e))
    if not lib.is_set_up():
        return 0
    lib.remember()
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = mine(raw)
    if asked and not code and "permissionDecision" not in said.getvalue():
        return pass_on(asked)
    sys.stdout.write(said.getvalue())
    return code


def mine(raw):
    """This project's own answer."""
    try:
        d = json.loads(lib.hook_text(raw))
    except ValueError as e:
        lib.log("guard", "error", "unreadable input: %s" % e)
        sys.stderr.write("Action stopped: the check could not read it. What to do: tell the person.\n")
        return 2
    as_shell(d)
    if str(d.get("hook_event_name")).startswith("PostToolUse"):     # it has run: only say what differs
        try:
            return after(d)
        except Exception as e:
            lib.log("rewritten", "error", "%s: %s" % (type(e).__name__, e))
            return 0
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, late)
        try:                                                  # the outer program says when, from when it started us
            wait = max(0.05, min(8.0, float(os.environ.get("RULESTOP_RING_AT") or "") - time.monotonic()))
        except ValueError:
            wait = 8.0
        signal.setitimer(signal.ITIMER_REAL, wait, 0.5)       # a second ring follows: the hook's own limit is 10 seconds
    try:
        return pre(d)
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
        try:
            d["cwd"] = d.get("cwd") or lib.project()
            ti, tool = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}, d.get("tool_name") or ""
            if isinstance(e, Late):          # the time ran out outside the checks' own loop: the same rule
                if not backstop.plain_read(tool, ti) and can_block():
                    sys.stderr.write("Action stopped: %s\n" % backstop.refusal(SKIPPED))
                    return 2
                print(json.dumps({"systemMessage": "rulestop: the checks ran out of time, and %s." % left_out()}))
                return 0
            risky = covered(d)
            if not risky and lib.mode("protect") == "block" and can_change(d, ti, tool):
                if person_sees(d) and not answerer(tool):
                    return answer("ask", "Rulestop asks you: %s Say yes only if you want that now." % not_checked(
                        ["the check"], type(e).__name__, about(d, ti, tool)))
                risky = True
        except Exception:
            risky = True
        if risky:
            sys.stderr.write("Action stopped: the check could not run (%s). What to do: tell the person.\n" % type(e).__name__)
            return 2
        return 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
