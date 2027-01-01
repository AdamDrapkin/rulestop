"""The Tickets pack. A ticket is one Markdown file, tickets/NN-short-name.md: lines at its top (Status, Owner,
Limit, Blocked by, Waiting for) and sections (Goal, Files, Done looks like, May not, Proof). The pack reads
them; it never writes one."""
import glob, json, os, re, subprocess

import beside, claims, lib, merge, packs, shell
from backstop import later

NAME = "tickets"
TICKET = later(r"^(\d+)[-_][^/]*(?<![-_]verdict)\.md$", re.I)
# a Status value that says finished: "resolved" however it goes on; the other words only when no word follows
OTHERS = r"(?:done|closed|finished|completed?)(?![\w-])(?![ \t]*[^\W\d_])"
DRESS = "`*\u2705\u2714\ufe0f\"'[]()"                  # marks around a value that say nothing
# a command that says a ticket is resolved: "resolved" beside "Status", or as the word a replacement puts in
SETS = later(r"(?i)status[^\n;&|]{0,60}?(?<!not )\bresolved\b|(?<![\w.-])resolved\s*[/|#,@]|[/|#,@]\s*resolved(?![\w.-])")
# an echo whose whole text is a status line that says finished, and the file it goes into
ADDS = later(r"""(?i)\b(?:echo|printf)\s+(?:-\w+\s+)?(["'])[ \t]*status\**[ \t]*:\**[ \t]*[\["'(*]*(?:closed|done|finished|completed?)"""
                  r"""[\]"')*.]*(?:\\n)?\1[ \t]*(?:>>?|\|[ \t]*tee(?:[ \t]+-a)?)[ \t]*["']?([^\s;&|"'<>]+)""")
# a finished status line that begins what a command writes over a file, or that sed puts in place of a numbered line
WRITTEN = later(r"""(?im)(?:^|\b(?:printf|echo)(?:[ \t]+-\w+|[ \t]+'%s(?:\\n|\n)')*[ \t]+["'])[ \t]*status\**[ \t]*:\**[ \t]*"""
                r"""(?:resolved|done|closed|finished|completed?)(?![\w-])(?![ \t]*[^\W\d_])""")
NUMBERED = later(r"""(?i)["']\d+(?:[ci]\\?[ \t]*|s/\.\*/)status\**[ \t]*:\**[ \t]*(?:resolved|done|closed|finished|completed?)\b""")
# s/old/new/flags, where a sed or perl script starts or behind an address that names Status
SWAP = later(r"(?:(?<=['\";\s])|(?<=Status/)|(?<=Status:/))[ \t]*s([/|#,@])((?:\\.|(?!\1)[^\n\\])*)\1"
                  r"((?:\\.|(?!\1)[^\n\\])*)\1(\w*)")
# the words of an order that only reads or looks something up
ASKS = later(r"(?i)^\s*(?:please\s+)?(?:(?:can|could|would|will) you\s+(?:please\s+)?)?(?:find|search|read|list|look|where|"
                  r"which|what|how|show|count|summari[sz]e|explain|report where|check|review|research|verify|inspect|audit|compare)\b")
CHANGES = later(r"(?i)\b(?:(?:re)?write|edit|fix|build|add|change|create|delete|remove|implement|refactor|commit|push|merge|"
                     r"update|rename|move|install|send|deploy|replace|make|apply|publish|correct|repair|tidy|clean|revise|convert|"
                     r"generate|set up|drop|format|improve)\b")
TOLD_NOT = later(r"(?i)\b(?:do not|don't|never|without|no need to)\s+\w+(?:\s+(?:or|and)\s+\w+)?")


def folder():
    return str(packs.settings(NAME).get("folder") or "tickets").strip("/")


def every():
    """Every ticket file of the project, the pack's folder first, then the .scratch places."""
    top = lib.project()
    found = sorted(glob.glob(os.path.join(glob.escape(top), folder(), "*.md")))
    found += sorted(glob.glob(os.path.join(glob.escape(top), ".scratch", "*", "issues", "*.md")))
    return [p for p in found if TICKET.match(os.path.basename(p))]


def line(body, name):
    m = re.search(r"(?im)^[ \t]*(?:[-+*][ \t]+)?\**%s\**[ \t]*:\**[ \t]*(.*)$" % name, body.split("\n## ")[0])
    return m.group(1).strip().strip("*").strip() if m else ""


def status(body):
    """The status in the pack's own words: agents also write "done" and "in progress"."""
    said = line(body, "Status").lower().strip(DRESS + " ")
    if re.match(r"resolved\b|" + OTHERS, re.sub("[`*]", "", said)):
        return "resolved"
    return "claimed" if re.match(r"(?:claimed|in[ -]progress)\b", said) else said


def over(body):
    """Whether a ticket others wait for is finished, whatever is said behind the word: "done by Ann" is done."""
    return bool(re.match(r"(?:resolved|done|closed|finished|completed?)\b", re.sub("[`*]", "", line(body, "Status").lower().strip(DRESS + " "))))


def number(path):
    return int(TICKET.match(os.path.basename(path)).group(1))


def short(path):
    return os.path.relpath(path, lib.project()).replace("\\", "/")


def named(text):
    """(the tickets an order names that are there, the names that are not)"""
    found, gone = [], []
    held = every()
    for m in re.finditer(r"(?:[\w./-]*/)?\b\d+[-_][\w.-]*?\.md\b", text):
        word = m.group(0).rstrip(".")
        if not TICKET.match(os.path.basename(word)):
            continue
        hit = [p for p in held if ("/" + short(p)).endswith("/" + word.lstrip("./")) or short(p) == word
               or ("/" not in word and os.path.basename(p) == word)]
        hit = hit or [p for p in held if word.endswith("/" + short(p))]
        found += hit
        if not hit:
            gone.append(word)
    for m in re.finditer(r"(?i)\bticket\s+#?(\d+)\b", text):
        found += [p for p in held if number(p) == int(m.group(1)) and short(p).startswith(folder() + "/")][:1]
    return list(dict.fromkeys(found)), gone


# the next field of a ticket, or a heading
FIELD = later(r"(?i)^\s*(?:#|(?:[-+*][ \t]+)?\**(?:status|owner|skill|limit|blocked by|waiting for|goal|files|done looks like|"
              r"may not|proof|type|priority)\**\s*:)")
# a line that reads as "Some words:" and is not already a known field: stop there too, unless it goes on naming
# a ticket itself ("Ticket:", "Needs:", "See:")
OTHER_FIELD = later(r"(?i)^\s*(?:[-+*][ \t]+)?\**[A-Za-z][A-Za-z '/]*\**[ \t]*:")
NAMES_TICKET = later(r"(?i)^\s*(?:[-+*][ \t]+)?\**(?:tickets?|needs|see|depends|blockers?)\b")
# a ticket named as one, whatever the label before it; and the things a number beside them counts instead
SAYS_TICKET = later(r"(?i)\btickets?\b[\s*:#]*(\d+(?:\s*(?:,|and|&)\s*#?\d+)*)|(?<!\w)#(\d+)|\b(\d+)[-_][\w.-]*\.md\b")
UNIT = later(r"(?i)(?<![a-z])(?:hours?|points?|days?|size|teams?|sprints?)(?![a-z])")


def blockers(body):
    """The numbers "Blocked by" gives, on its line or, when that is empty, in what stands under it. Dates are not read."""
    head = body.split("\n## ")[0]
    m = re.search(r"(?im)^[ \t]*(?:[-+*][ \t]+)?\**Blocked by\**[ \t]*:\**(.*)$", head)
    said = m.group(1) if m else ""
    if m and (not said.strip(" *") or re.search(r"(?i)\bbelow\b|:\s*$", said)):
        other = False                                        # past a label of some other field
        for one in head[m.end():].split("\n"):
            if FIELD.match(one):
                break
            one = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", one)
            names = [n for found in SAYS_TICKET.findall(one) for n in found if n]
            if re.match(r"\s*#?\d", one):
                said += " " + one
            elif UNIT.search(one):
                said += " " + " ".join(names)
                other = other or bool(OTHER_FIELD.match(one))
            elif OTHER_FIELD.match(one) and not NAMES_TICKET.match(one):
                said += " " + " ".join(names)
                other = True
            elif names or not other or NAMES_TICKET.match(one):
                said += " " + one
    return [int(n) for n in re.findall(r"\d+", re.sub(r"\d{4}-\d\d-\d\d", " ", said))]


def waits_on(path, body):
    """The numbers under "Blocked by" whose ticket in the same folder is not resolved or not there."""
    beside_it = {number(p): p for p in every() if os.path.dirname(p) == os.path.dirname(path)}
    return [n for n in blockers(body) if n not in beside_it or not over(lib.read(beside_it[n]))]


def not_ready(path):
    """Why this ticket cannot be worked on now, or None."""
    body = lib.read(path)
    if status(body) != "claimed":
        return "%s is not claimed (Status: %s)" % (short(path), status(body) or "none")
    owner = line(body, "Owner")
    if not words(owner) or NOBODY.match(owner.strip(DRESS + " .-").casefold()):
        return "%s has no owner" % short(path)
    open_ones = waits_on(path, body)
    if open_ones:
        return "%s is blocked by ticket %s, which is not resolved" % (short(path), ", ".join(map(str, open_ones)))
    return None


# an owner that says there is none
NOBODY = later(r"(?:none|nobody|no one|no owner|not (?:yet )?assigned|unassigned|to be (?:decided|assigned)|tbd|n/a|n\.a)(?!\w)")


def words(text):
    """True when something is written: comments, {{placeholders}}, sub-headings and the marks of a code block are not."""
    text = re.sub(r"<!--.*?-->|\{\{.*?\}\}|^\s*<[^>\n]*>\s*$", " ", text, flags=re.S | re.M)
    text = re.sub(r"(?m)^[ \t]*(?:#{2,6}[ \t].*|(?:```|~~~)[\w-]*[ \t]*)$", " ", text)
    return bool(re.search(r"\w", text))


def proof(body):
    """True when the Proof section shows something: a line in bold that only names what should follow, the fence of a
    code block and a table with no words in its rows show nothing."""
    text = section(body, "Proof")
    text = re.sub(r"(?m)^[ \t]*(\*\*|__)[A-Za-z][A-Za-z '-]{0,40}\1[ \t]*:?[ \t]*$", " ", text)
    text = re.sub(r"(?m)^[ \t]*(?:```|~~~).*$", " ", text)
    text = re.sub(r"(?m)^[ \t]*\|.*\n[ \t]*\|(?=[^\n]*-)[ \t:|-]+$", " ", text)
    return words(text)


def section(body, name):
    m = re.search(r"(?ims)^##[ \t]+%s[ \t]*:?[ \t]*$(.*?)(?=^##[ \t]|\Z)" % name, body)
    return m.group(1) if m else ""


def missing(path, thinking=True):
    """The parts of the job sheet with nothing in them. A small order that only reads needs no thinking."""
    body = lib.read(path)
    parts = ("Goal", "Files", "Limit", "Done looks like", "May not") + (("Thought through",) if thinking else ())
    return [n for n in parts
            if not words(line(body, n) if n == "Limit" else section(body, n))]


def small(ti, order, s):
    """A helper that needs no ticket: see "Which helpers need no ticket" in the pack's page."""
    kind = str(ti.get("subagent_type") or ti.get("agent_type") or "").lower()
    if kind and kind in [str(k).lower() for k in s.get("free_kinds") or []]:
        return True
    text = str(ti.get("prompt") or ti.get("message") or ti.get("task") or order)
    return (len(text) <= (s.get("small_order_chars") or 0) and bool(ASKS.search(text))
            and not CHANGES.search(TOLD_NOT.sub(" ", text)))


def start(ti, earlier=""):
    """earlier is the order an ended helper was started with: its ticket holds when the new words name none."""
    s = packs.settings(NAME)
    order = "\n".join(v for _, v in shell.strings(ti))
    found, gone = named(order)
    if not found and not gone:
        found, gone = named(earlier)
    if not found and not gone and small(ti, order, s):
        return []
    fix = ("Write %s/NN-short-name.md (Status: claimed, Owner, Limit, Goal, Files, Done looks like, May not) and "
           "name it in the order." % folder())
    if not found:
        why = ("its order names %s, which is not there." % ", ".join(gone[:3]) if gone
               else "its order names no ticket, so nothing says what this helper is for.")
        return [("start", "Action", why, fix)]
    why = [not_ready(p) for p in found]
    # the ticket the order gives as the helper's own has to be ready: a ready one only mentioned does not stand in
    own = [] if small(ti, order, s) else [no for no in map(not_ready, given(order)) if no]
    if own:
        return [("start", "Action", own[0] + ".", "Claim it with an owner, finish what blocks it, or name a ticket that is ready.")]
    # a ticket that is named and not finished has to be ready, however the order speaks of it
    bad = [no for p, no in zip(found, why) if no and not over(lib.read(p))]
    if all(why) or bad and not small(ti, order, s):
        return [("start", "Action", (bad or why)[0] + ".", "Leave its number out of the order, or finish what the ticket "
                 "waits for (give it an owner, claim it, close what blocks it).")]
    unsure = [] if small(ti, order, s) or not any(why) or ONE_LINE.search(order) else [
        p for p, no in zip(found, why) if no and not only_read(order, p)]
    if unsure:
        return [("start", "Action", "it cannot be told which ticket this helper is given: the order also names %s, and %s."
                 % (short(unsure[0]), not_ready(unsure[0])[len(short(unsure[0])) + 1:]),
                 'Put one line of its own in the order: "Ticket: %s/NN-name.md", with the ticket it is to do.' % folder())]
    ready = [p for p, no in zip(found, why) if not no]
    thinking = not small(ti, order, s)
    gaps = [missing(p, thinking) for p in ready]
    if all(gaps):
        return [("job-sheet", "Action", "the job sheet in %s is missing: %s." % (short(ready[0]), ", ".join(gaps[0])),
                 'Write them in the ticket ("Limit:" at the top, the others under their ## headings), then start the helper.')]
    return []


def by_line(cmd, cwd):
    """The same for a helper started by another tool's command line."""
    try:
        found = shell.commands(cmd, cwd)
    except ValueError:
        return []
    out = []
    for verb, args, *_ in found:
        if beside.line_starts_agent(verb, args):
            said = [x for x in args if not x.startswith("-")]
            order = max((x for x in said if " " in x), key=len, default=" ".join(said))
            out += start({"prompt": order, "description": " ".join(said)})
    return out


def ticket_path(path, cwd):
    """The ticket a file tool is writing, or None."""
    full = shell.abspath(path, cwd) if path else ""
    if not TICKET.match(os.path.basename(full)):
        return None
    where = os.path.dirname(os.path.realpath(full))
    top = os.path.realpath(lib.project())
    rel = os.path.relpath(where, top).replace("\\", "/")
    return full if rel == folder() or re.fullmatch(r"\.scratch/[^/]+/issues", rel) else None


def after_write(tool, ti, old):
    if tool == "Write":
        return str(ti.get("content") or "")
    new = old
    for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
        o, n = str(e.get("old_string") or ""), str(e.get("new_string") or "")
        new = new.replace(o, n, -1 if e.get("replace_all") else 1) if o else new + n
    return new


def unproved(old, new):
    return status(new) == "resolved" and status(old) != "resolved" and not proof(new)


def swapped(cmd, old, perl):
    """The Status line as the replacements of a sed or perl would leave it."""
    extended = perl or re.search(r"\s-\w*[Er]|--regexp-extended", cmd)
    for mark, find, put, flags in SWAP.findall(cmd):
        find = find.replace("[:space:]", r"\s")
        if not extended:                     # plain sed: \( groups and ( is a bracket; in Python the other way
            find = re.sub(r"\\([(){}+?|])|([(){}+?|])", lambda m: m.group(1) or "\\" + m.group(2), find)
        put = put.replace("\\" + mark, mark)
        put = re.sub(r"\$(\d)", r"\\g<\1>", put) if perl else re.sub(r"(?<!\\)&", r"\\g<0>", put)
        try:
            old = re.sub(find, put, old, count=0 if "g" in flags else 1, flags=re.I if "i" in flags.lower() else 0)
        except (re.error, IndexError):
            pass
    return old


def written_to(cmd, cwd):
    """{ticket: True when sed or perl changes it in place} for the tickets a command writes into: named as they
    stand, or from the folder a cd led to, or by a wildcard."""
    out = {}
    for m in re.finditer(r"[\w./-]*\b\d+[-_][\w.-]*?\.md\b", cmd):
        before = cmd[:m.start()]
        program = re.search(r"\b(sed|perl)\b.*\s-\w*i", re.split(r"[;&\n]", before)[-1])
        if program or re.search(r">\s*[\"']?$|\btee\b[^>]*$", re.split(r"[;&|\n]", before)[-1]):
            path = ticket_path(m.group(0), cwd)
            if path:
                out[path] = bool(program) or out.get(path, False)
    try:
        found = shell.commands(cmd, cwd)
    except ValueError:
        return out
    for verb, args, targets, where, *_ in found:
        edits = verb in ("sed", "perl") and any(re.match(r"-\w*i|--in-place", a) for a in args)
        words = [t for t, *_ in targets] + (args if edits or verb == "tee" else [])
        for word in words:
            full = shell.abspath(word, where) if word and not word.startswith("-") else ""
            for one in (glob.glob(full) if re.search(r"[*?\[]", full) else [full]):
                path = ticket_path(one, where)
                if path:
                    out[path] = edits or out.get(path, False)
    return out


def by_command(cmd, cwd):
    """The unproved tickets a shell command would set to resolved: it writes into the ticket (sed or perl in
    place, a redirect, tee) a status that says finished, or swaps words so that the Status line does,
    and brings no Proof section of its own."""
    written = cmd.replace("\\n", "\n")
    ends = set(re.findall(r"<<-?\s*['\"]?(\w+)", cmd))
    written = "\n".join(x for x in written.split("\n") if x.strip() not in ends)
    if words(re.split(r"[\"']\s*[>|]", section(written, "Proof"))[0]):
        return []
    said = bool(SETS.search(cmd))
    out = []
    for path, program in written_to(cmd, cwd).items():
        body = lib.read(path)
        if status(body) == "resolved" or proof(body):
            continue
        now = re.search(r"(?im)^.*\bstatus\**[ \t]*:.*$", body.split("\n## ")[0])
        perl = bool(re.search(r"\bperl\b", cmd))
        over = re.search(r"""(?:(?<![>&\d])>\|?(?!>)|\btee\b(?![^;&|\n]*\s-a))\s*["']?[^\s;&|"'>]*%s""" % re.escape(os.path.basename(path)), cmd)
        said = said or bool(over and WRITTEN.search(written) or program and NUMBERED.search(cmd))
        added = any(os.path.basename(m.group(2)) == os.path.basename(path) for m in ADDS.finditer(cmd))
        if said or added or (program and now and status(swapped(cmd, now.group(0), perl)) == "resolved"):
            out.append(path)
    try:
        found = shell.commands(cmd, cwd)
    except ValueError:
        return out
    for verb, args, _, where, *_ in found:                 # a finished file copied or moved onto the ticket
        two = [a for a in args if not a.startswith("-")]
        if verb in ("cp", "mv") and len(two) == 2:
            path = ticket_path(two[1], where)
            if path and unproved(lib.read(path), lib.read(shell.abspath(two[0], where))):
                out.append(path)
    return out


def by_powershell(cmd, cwd):
    """The same for PowerShell's own ways of writing: a command, a redirect or a .NET call writes into the ticket a
    status that says finished, or its -replace makes the Status line say so."""
    if re.search(r"(?m)##[ \t]+Proof", cmd):
        return []
    targets, texts, swaps = shell.ps_writes(cmd, cwd)
    out = []
    for path in targets:
        path = ticket_path(path, cwd)
        body = lib.read(path) if path else ""
        if not path or status(body) == "resolved" or proof(body):
            continue
        now = re.search(r"(?im)^.*\bstatus\**[ \t]*:.*$", body.split("\n## ")[0])
        if any(status(t.strip()) == "resolved" for t in texts) or (
                now and status(shell.ps_swapped(now.group(0), swaps)) == "resolved"):
            out.append(path)
    return out


# the fields a connected tool's write holds its file, its whole text and its replacements in
WHERE = ("file_path", "path", "filePath", "filename", "file", "uri", "target_file")
WHOLE = ("content", "contents", "text", "file_text", "data")
SWAPPED = (("old_string", "new_string"), ("old_str", "new_str"), ("oldText", "newText"), ("old_text", "new_text"))


def connected_write(tool, ti, cwd):
    """(ticket, its text before, after) for a connected tool's write into a ticket, else None."""
    if not tool.startswith("mcp__") or beside.sort(tool) == "reads":
        return None
    named = next((ti[k] for k in WHERE if isinstance(ti.get(k), str)), "")
    path = ticket_path(re.sub(r"^file://", "", named), cwd)
    if not path:
        return None
    old = new = lib.read(path)
    whole = next((ti[k] for k in WHOLE if isinstance(ti.get(k), str)), None)
    if whole is not None:
        return path, old, whole
    edits = ti.get("edits") if isinstance(ti.get("edits"), list) else [ti]
    for e in edits:
        for o, n in SWAPPED:
            if isinstance(e, dict) and isinstance(e.get(o), str) and e[o]:
                new = new.replace(e[o], str(e.get(n) or ""), 1)
    return path, old, new


def braced(word):
    """The names a shell makes of one with {a,b} in it."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    return [w for one in m.group(1).split(",") for w in braced(word[:m.start()] + one + word[m.end():])] if m else [word]


def held_by(word, where):
    """The ticket files a name stands for: the file, what a wildcard finds, or all that a folder holds."""
    full = shell.abspath(word, where) if word else ""
    out = []
    for one in (glob.glob(full) if re.search(r"[*?\[]", full) else [full]):
        if os.path.isdir(one):
            top = os.path.join(os.path.realpath(one), "")
            out += [p for p in every() if os.path.realpath(p).startswith(top)]
        elif os.path.isfile(one) and ticket_path(one, where):
            out.append(one)
    return out


def unfinished(names, to, where):
    """The tickets that are not resolved, have no proof, and would leave the ticket folders (to None: removed)."""
    if to:
        full = shell.abspath(to, where)
        if ticket_path(os.path.join(full, "1-a.md") if os.path.isdir(full) else full, where):
            return []                                        # renamed, or moved between ticket folders
        rel = os.path.relpath(full, lib.project()).replace("\\", "/")
        if rel == folder() or re.fullmatch(r"\.scratch/[^/]+/issues", rel):
            return []                                        # a ticket folder the same command makes
    out = []
    for path in (p for name in names for n in braced(name) for p in held_by(n, where)):
        body = lib.read(path)
        if status(body) != "resolved" and not proof(body):
            out.append(path)
    return out


def taken_out(tool, ti, cwd):
    """Unfinished tickets that rm, mv, git rm or git mv would take away."""
    if tool != "Bash":
        return []
    try:
        found = shell.commands(str(ti.get("command") or ""), cwd)
    except ValueError:
        return []
    out = []
    for verb, args, _, where, *_ in found:
        if verb == "git":
            verb, args = shell.git_parts(args)
            if verb not in ("rm", "mv") or {"--cached", "-n", "--dry-run"} & set(args):
                continue
        if verb not in ("rm", "unlink", "shred", "mv"):
            continue
        names = [a for a in args if not a.startswith("-")]
        into = None                                          # mv -t FOLDER names where to, before what
        for k, a in enumerate(args if verb == "mv" else []):
            if a in ("-t", "--target-directory") and args[k + 1:]:
                into = args[k + 1]
                names = [n for n in names if n != into]
            elif a.startswith("--target-directory="):
                into = a.split("=", 1)[1]
        if into:
            out += unfinished(names, into, where)
        elif verb != "mv":
            out += unfinished(names, None, where)
        elif len(names) > 1:
            out += unfinished(names[:-1], names[-1], where)
    return out


def finish(d, tool, ti):
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        hit = by_command(cmd, d["cwd"])
        if d.get("powershell") or os.name == "nt":      # on Windows a tool may call its PowerShell "Bash"
            hit = hit or by_powershell(cmd, d["cwd"])
        hit = hit[:1]
    elif tool.startswith("mcp__"):
        found = connected_write(tool, ti, d["cwd"])
        hit = [found[0]] if found and unproved(found[1], found[2]) else []
    else:
        path = ticket_path(ti.get("file_path"), d["cwd"])
        old = lib.read(path) if path else ""
        hit = [path] if path and unproved(old, after_write(tool, ti, old)) else []
    out = [("proof", "Edit", "it would set %s to resolved with nothing under Proof." % short(p),
            'Write under "## Proof" what shows it is done (what was run or looked at, and what it said), then resolve it.')
           for p in hit]
    return out + [("proof", "Action", "it would take %s, which is not resolved, out of the tickets." % short(p),
                   'Finish it with words under "## Proof" first. To drop it, write there who said so and why.')
                  for p in taken_out(tool, ti, d["cwd"])[:1]]


def state(d):
    return lib.State(NAME + "-" + str(d.get("session_id") or "none"))


def git(where, *args):
    r = lib.git(where, *args, timeout=5)
    return r.stdout.strip() if r.returncode == 0 else ""


# the flags of gh pr merge that take the next word, alone or last in a group like -sdR
GH_WORDS = later(r"-[sdmr]*[RbFtA]|--(?:repo|body|body-file|subject|author-email|match-head-commit)")
GH_REPO = later(r"-R.*|--repo(?:=.*)?")
# the same for git merge and git pull
GIT_WORDS = later(r"-[nqve]*[mFXs]|--(?:message|file|strategy|strategy-option|cleanup|into-name|depth)")


def gh_words(args):
    """gh's words without the repository it was told, which may stand before "pr" or before the verb."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif len(out) < 2 and GH_REPO.fullmatch(a):
            skip = a in ("-R", "--repo")
        else:
            out.append(a)
    return out


def brings_in(tool, ti, cwd):
    """[(the branch brought in, or "" when not named, main, folder)] for each merge into the main branch."""
    if tool != "Bash":
        return [("", merge.main_branch(cwd) or "main", cwd)] if beside.gated(tool) == ["merge"] else []
    out, switched = [], None
    try:
        found = shell.commands(str(ti.get("command") or ""), cwd)
    except ValueError:
        return []
    for verb, args, targets, where, *_ in found:
        if verb == "gh" and gh_words(args)[:2] == ["pr", "merge"]:
            args = gh_words(args)
            left = [a for k, a in enumerate(args[2:], 2) if not a.startswith("-") and not GH_WORDS.fullmatch(args[k - 1])]
            name = left[0] if left else ""
            out.append(("" if re.fullmatch(r"#?\d+|https?://.*", name) else name, merge.main_branch(where) or "main", where))
            continue
        if verb != "git":
            continue
        sub, rest = shell.git_parts(args)
        for k, a in enumerate(args[:-1]):
            if a == "-C":
                where = shell.abspath(args[k + 1], where)
        if sub in ("switch", "checkout"):
            switched = merge.switches_to(where, sub, rest, set(merge.MAIN)) or switched
            continue
        if sub not in ("merge", "pull") or {"--abort", "--quit", "--continue"} & set(rest):
            continue
        main = merge.main_branch(where) or "main"
        if (switched or git(where, "symbolic-ref", "--short", "-q", "HEAD")) != main:
            continue
        names, skip = [], False
        for a in rest:
            if not skip and not a.startswith("-"):
                names.append(a)
            skip = bool(GIT_WORDS.fullmatch(a))
        if sub == "pull":
            names = names[1:]
        out += [(n, main, where) for n in names if n != main and not n.endswith("/" + main)
                and not re.fullmatch(r"(?i)(?:%s)?@\{u(?:pstream)?\}" % re.escape(main), n)]
    return out


def brought(d, branch, main, where):
    """The tickets the work is for: numbered in the branch's name, else changed on the branch, else the ones
    this session claimed."""
    held = every()
    numbers = [int(n) for n in re.findall(r"(?:^|[/_-])(\d+)(?=$|[/_-])", branch)]
    hit = [p for p in held if number(p) in numbers]
    if not hit and branch:
        for name in git(where, "diff", "--name-only", "--relative", "%s...%s" % (main, branch)).split("\n"):
            path = ticket_path(name, where) if name else None
            if path:                                         # it may be on that branch only
                hit.append(path)
    if not hit:
        with state(d) as st:
            hit = [p for p in st.get("mine", []) if os.path.isfile(p)]
    return list(dict.fromkeys(hit))


def plain(who):
    """A name without case, marks or what stands in brackets: "Ann." and "ann (builder)" are ann."""
    return " ".join(re.sub(r"[^\w@ -]", "", re.sub(r"\(.*?\)", "", who)).casefold().split())


def judged(path, branch, where):
    """Why this ticket has no good verdict, or None. Read from the folder, else from the branch coming in."""
    name = "%s-verdict.md" % TICKET.match(os.path.basename(path)).group(1)
    local = os.path.join(os.path.dirname(path), name)

    def read(p):
        return lib.read(p) or (git(where, "show", "%s:./%s" % (branch, os.path.relpath(p, where))) if branch else "")
    body = read(local)
    lines = [x.strip() for x in body.split("\n") if x.strip()]
    if not lines:
        return "%s has no verdict (%s is not there)" % (short(path), name)
    if not re.fullmatch(r"\**PASS\**\.?", lines[0]):
        return "the first line of %s is not PASS and nothing else" % name
    by = line(body, "By")
    if not plain(by):
        return '%s has no "By:" line saying who judged' % name
    if plain(by) == plain(line(read(path), "Owner")):
        return "%s is by %s, its own owner" % (name, by)
    return None


def second_opinion(d, tool, ti):
    if packs.settings(NAME).get("verdict_before_merge") is not True:
        return []
    for branch, main, where in brings_in(tool, ti, d["cwd"]):
        found = brought(d, branch, main, where)
        why = ([w for w in (judged(p, branch, where) for p in found) if w] if found
               else ["it cannot be told which ticket this work is for"])
        if why and not found and not branch:
            return [("verdict", "Merge", why[0] + ": the call names no branch.",
                     "Merge it by its branch: gh pr merge <branch>, or git merge <branch>. The ticket's number in the "
                     "branch name tells which verdict is read.")]
        if why:
            return [("verdict", "Merge", why[0] + ".",
                     "Have someone who did not build it write %s/NN-verdict.md (PASS or FAIL, then By: their name)%s."
                     % (folder(), "" if found else ", and put the ticket's number in the branch name"))]
    return []


def claimed_here(d, tool, ti):
    """Keep the tickets this session set to claimed: they are its own."""
    if tool not in ("Write", "Edit", "MultiEdit"):
        return
    path = ticket_path(ti.get("file_path"), d["cwd"])
    if path and status(after_write(tool, ti, lib.read(path))) == "claimed":
        with state(d) as st:
            if path not in st.get("mine", []):
                st["mine"] = st.get("mine", []) + [path]


def pre(d, tool, ti):
    out = []
    if beside.starts_helper(tool, ti, d.get("transcript_path")):
        known = beside.helpers(d.get("transcript_path")) if tool == "SendMessage" else None
        out += start(ti, known[1].get(str(ti.get("to") or ti.get("recipient") or ""), "") if known else "")
    if tool == "Bash":
        out += by_line(str(ti.get("command") or ""), d["cwd"])
    if tool in ("Write", "Edit", "MultiEdit", "Bash") or tool.startswith("mcp__"):
        out += finish(d, tool, ti)
    if tool == "Bash" or tool.startswith("mcp__"):
        out += second_opinion(d, tool, ti)
    claimed_here(d, tool, ti)
    noted(d, tool, ti)
    return out


ASKING = later(r"(?i)\?|\b(?:tell me|let me know|your (?:call|answer|ok|yes|go.ahead)|waiting (?:for|on) (?:you|your)|"
                    r"(?:needs?|needed) (?:from )?you|up to you|over to you|say the word|blocked on (?:you|your)|reply with|"
                    r"please (?:confirm|choose|pick|reply|say|send|approve|check|decide|answer|give|paste|tell))\b|"
                    r"(?:^|[.!:]\s+)(?:choose|pick|confirm|decide)\b")
PROMISE = later(r"(?i)\b(?:next,? I(?:'ll| will)|I(?:'ll| will) (?:now|next|then|continue)|still to do|left to do|"
                     r"remaining|next step|not yet done)\b")
SHORT = 300
# one test run and nothing else: it may stand after a cd, and its output may be cut down by a reader
TESTS = later(r"\s*(?:cd [^;&|<>\n`$]+&&\s*)?(?:python3? -m (?:pytest|unittest)|pytest|(?:npm|pnpm|yarn|bun) (?:run )?test[\w:-]*|"
                   r"go test|cargo test|make (?:test|check)|npx (?:jest|vitest run)|bundle exec rspec|rspec)(?![\w-])"
                   r"[^;&|<>\n`$]*(?:2>&1\s*)?(?:\|\s*(?:tail|head|grep)\b[^;&|<>\n`$]*)?")


def noted(d, tool, ti):
    """Count what a turn does, for its end: a change to files, or work left running in the background."""
    changes = tool in ("Write", "Edit", "MultiEdit", "NotebookEdit") or (
        tool == "Bash" and not shell.only_reads(str(ti.get("command") or ""), d["cwd"])
        and not TESTS.fullmatch(str(ti.get("command") or "")))
    behind = ti.get("run_in_background") is True
    if changes or behind:
        with state(d) as st:
            st["changes"] = st.get("changes", 0) + 1
            st["background"] = behind or st.get("background", False)


def mine(d, st):
    """The claimed tickets of this session that are not waiting for the person."""
    session = str(d.get("session_id") or "none")
    out = []
    for path in every():
        body = lib.read(path)
        if status(body) == "claimed" and (path in st.get("mine", []) or line(body, "Owner") == session) \
                and "person" not in line(body, "Waiting for").lower():
            out.append(path)
    return out


def work_left(d, text):
    with state(d) as st:
        changed = st.get("changes", 0) > st.get("seen", 0)
        behind = st.get("background", False)
        st["seen"], st["background"] = st.get("changes", 0), False
        again = bool(d.get("stop_hook_active"))
        if changed or not again:
            st["held"] = 0
        going = changed or (again and st.get("held", 0)) or (len(text) >= SHORT and PROMISE.search(text))
        if not going or behind or ASKING.search(text[-SHORT:]) or st.get("held", 0) >= 2:
            return []
        left = mine(d, st)
        if not left:
            return []
        st["held"] = st.get("held", 0) + 1
    names = ", ".join(short(p) for p in left[:3])
    return [("work-left", "%s still claimed by this session and not waiting for the person"
             % (names + (" is" if len(left) == 1 else " are")), None,
             'Go on with it; or write its Proof and set it to resolved; or set "Waiting for: person" and ask.')]


WHAT = (r"(?:build|deploy(?:ment)?|tests?|server|job|run|site|page|app|service|process|agent|helper|builder|PR|pull request|"
        r"branch|change|fix|release|pipeline|script|upload|migration|download|export|import|backup|report|worker)s?")
# said at the start of a sentence or of a part of one, not inside "checks that the server is running"
NEWS = later(r"(?i)(?:^|[,;:]\s+|\band\s+)(?:\W*(?:yes|done|ok|now|also)\s+)?\W*"
                  r"(?:(?:the|your|our|my|this|that|both|all)\s+(?:[\w-]+\s+){0,2}?" + WHAT + r"|\b(?:it|everything|they))"
                  r"(?:(?:'s|\s+(?:is|are|has|have|was|were))\s+(?:(?:still|now|already|been|all)\s+){0,2}"
                  r"(?:running|finished|merged|live|deployed|online|completed?|done|ready|in progress|up(?! (?:to|for|next|from)\b))"
                  r"|\s+(?:completed|finished))\b(?! (?:above|below|here)\b)")
# a sentence that asks, supposes or quotes is no news
NOT_NEWS = later(r"\b(not (?:all|every)|will|would|should|shall|can|could|may|might|if(?!\s+anything\b)|once|"
                  r"when(?!\s+(?:run|ran)\s+(?:here|locally)\b)(?!\s+(?:I|we)\s+(?:was\s+|had\s+)?(?:finished|done|ran|\w+ed)\b)|whether|before|until|after you|"
                  r"need|needs|want|let me|going to|how|yesterday|previous(ly)?|last (week|session|run)|earlier session|fail\w*|says?|said|reports|reported|states|claims?|according to)\b|\?", re.I)
FROM_BEFORE = later(r"(?i)\b(?:last (?:I )?(?:looked|checked)|I last|earlier|as of)\b")


# commands that only print, wait or move: whatever is said after one of these alone, nothing was looked at
EMPTY = {"echo", "printf", "true", "false", ":", "date", "sleep", "pwd", "cd", "clear"}


def shows_nothing(call):
    """True for a shell call made of nothing but such commands."""
    if call.get("name") not in ("Bash", "PowerShell"):
        return False
    try:
        verbs = [os.path.basename(v) for v, *_ in shell.commands(str((call.get("input") or {}).get("command") or ""), lib.project())]
    except ValueError:
        return False
    return bool(verbs) and set(verbs) <= EMPTY


def looked(path):
    """True when anything was looked at since the person last spoke, None when there is no record to tell."""
    seen, read = False, False
    for one in lib.read(path or "").split("\n"):
        try:
            entry = json.loads(one)
            content = entry["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        read = True
        blocks = [c for c in content if isinstance(c, dict)] if isinstance(content, list) else []
        if entry.get("type") == "user" and not entry.get("isMeta") and not any(c.get("type") == "tool_result" for c in blocks):
            said = content if isinstance(content, str) else " ".join(str(c.get("text", "")) for c in blocks)
            seen = "<task-notification>" in said          # news that has just come in
        elif any(c.get("type") == "tool_use" and c.get("name") not in ("Write", "Edit", "MultiEdit", "TodoWrite")
                 and not shows_nothing(c) for c in blocks):
            seen = True
    return seen if read else None


# a helper of these kinds judges or reads another's work: the ticket is not its own to finish
JUDGES = later(r"(?i)check|review|verif|audit|explore|guide|test|\bqa\b")


# one ticket as an order writes it: "ticket 2" or a ticket's file
MENTION = later(r"(?i)\bticket\s+#?\d+\b|(?:[\w./-]*/)?\b\d+[-_][\w.-]*?\.md\b")
# the words right before a ticket that give it to the helper: a label, "your ticket is", or a request to do it
GIVES = later(r"(?i)(?:(?:^\s*(?:[-*#>]+\s*)?|\byour\s+)(?:ticket|job|task)s?\s*(?:is|:|=)?|\btickets?\s*:|"
              r"(?:^\s*(?:(?:[-*>]|\d+\.)\s*)?|[,:]\s*|\b(?:and|then|please|now|you(?:\s+(?:will|should|must|are to))?)\s+)"
              r"(?:(?:please|now)\s+)?(?:work on|take(?: on)?|claim|do|finish|resolve|complete|implement|build|fix|handle|"
              r"redo|reopen|re-open|update|carry out|start|continue|you own)(?:\s+(?:with\s+)?(?:the|your))?(?:\s+(?:work|job|ticket)(?:\s+(?:in|of|on|at))?)?)"
              r"(?:\s+ticket)?[\s`*\"'(\[]*$")
# said before it in the same part of a sentence, or just after it: it is not the helper's
NOT_GIVEN = later(r"(?i)\b(?:not|never|don't|another|other|skip)\b")
TAKEN = later(r"(?i)^[^,;]{0,20}[,\s(]*(?:(?:is|belongs to)\s+)?(?:\(\S+\)\s+)?(?:another|someone else|somebody else|not yours|"
              r"belongs to|is taken)\b")
# words that show a ticket is named to be read or waited on, not to be done: before it, or right after it
BEFORE_READ = later(r"(?i)\b(?:see(?!\s+to\b)|read|like|after|follow(?:s|ing)?(?!\s+up\b)|compare|mirror|builds? on|built on|based on|depends on|"
                    r"blocked by|reference|context|background|style of)\b[^,;()]{0,30}$")
AFTER_READ = later(r"(?i)^[\s`*\"')\]]*[(,]?\s*(?:which\s+)?(?:(?:is|was|has been)\s+)?(?:already\s+)?"
                   r"(?:resolved|done|finished|closed|merged|for reference|for context|not yours)\b")
DO_IT = later(r"(?i)\b(?:do|finish|resolve|complete|implement|fix|redo|handle) (?:it|that|this|them|both)\b")
# a line of its own that says which ticket is given
ONE_LINE = later(r"(?im)^[ \t]*(?:[-*][ \t]+)?(?:your[ \t]+)?ticket[ \t]*:[ \t]*[`*]*(?:(?:[\w./-]*/)?\d+[-_][\w.-]*?\.md|#?\d+)"
                 r"[`*]*[ \t]*\.?[ \t]*$")


def sentences(order):
    """The order's sentences, with each line of a list under "tickets:" given its own label."""
    order = re.sub(r"(?im)(?:\btickets?[ \t]*:|^#+[ \t]*(?:your[ \t]+)?tickets?)[ \t]*\n"
                   r"((?:[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?[`*]*(?:[\w./-]*/)?(?:ticket[ \t]+)?#?\d+[^\n]*(?:\n|$))+)",
                   lambda m: "".join("Ticket: %s\n" % re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", x)
                                     for x in m.group(1).strip().split("\n")), order.strip())
    order = re.sub(r"(?im)(?:\btickets?[ \t]*:|^#+[ \t]*(?:your[ \t]+)?tickets?)[ \t]*\n\s*", "Ticket: ", order)
    return re.split(r"(?<=[.!?;])(?<!\d\.)\s+|\n+", order)


def only_read(order, path):
    """True when every place the order names this ticket shows that it is not to be done."""
    seen = False
    for sentence in sentences(order):
        for m in MENTION.finditer(sentence):
            if path not in named(m.group(0))[0]:
                continue
            seen = True
            before, after = sentence[:m.start()], sentence[m.end():]
            clause = re.split(r",|\bbut\b", before)[-1]
            if not (NOT_GIVEN.search(clause) or TAKEN.search(after) or AFTER_READ.search(after)
                    or BEFORE_READ.search(before) and not DO_IT.search(sentence)):
                return False
    return seen


def given(order):
    """The tickets the order gives as the helper's own: not one it only mentions, forbids or names for reading."""
    out = []
    for n, sentence in enumerate(sentences(order)):
        last = None                                          # where the ticket given just before ends
        for m in MENTION.finditer(sentence):
            before = sentence[:m.start()]
            opens = n == 0 and not before.strip(DRESS + " ")
            listed = last is not None and re.fullmatch(r"[\s`*\"')\]]*(?:,|and|&|, and|and then|, then)[\s`*\"'(\[]*", before[last:])
            clause = re.split(r",|\bbut\b", before)[-1]
            after = sentence[m.end():]
            if (opens or listed or GIVES.search(before)) and not NOT_GIVEN.search(clause) and not TAKEN.search(after):
                out += named(m.group(0))[0]
                last = m.end()
            else:
                last = None
    return list(dict.fromkeys(out))


def did_work(path, cwd):
    """(the order the helper was given, whether it changed anything but a ticket or a verdict), from its record."""
    order, changed = None, False
    for one in lib.read(path or "").split("\n"):
        try:
            entry = json.loads(one)
            content = entry["message"]["content"]
            if order is None and entry.get("type") == "user" and not entry.get("isMeta"):
                order = content if isinstance(content, str) else " ".join(str(c.get("text", "")) for c in content)
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict) or c.get("type") != "tool_use":
                    continue
                name, ti = c.get("name"), c.get("input") or {}
                if name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                    changed |= not ticket_path(ti.get("file_path"), cwd) \
                        and not str(ti.get("file_path") or "").endswith("-verdict.md")
                elif name == "Bash":
                    cmd = str(ti.get("command") or "")
                    changed |= not shell.only_reads(cmd, cwd) and not TESTS.fullmatch(cmd)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return order or "", changed


def helper_left(d, text):
    """A helper's end: the ticket its order gave it is still claimed and it has work of its own behind it."""
    if JUDGES.search(str(d.get("agent_type") or "")) or ASKING.search(text[-SHORT:]):
        return []
    order, changed = did_work(d.get("agent_transcript_path"), d.get("cwd") or lib.project())
    if not changed and not (len(text) >= SHORT and PROMISE.search(text)):
        return []
    left = []
    for path in given(order):
        body = lib.read(path)
        judged_later = packs.settings(NAME).get("verdict_before_merge") is True and words(section(body, "Proof"))
        if status(body) == "claimed" and "person" not in line(body, "Waiting for").lower() and not judged_later:
            left.append(path)
    if not left:
        return []
    with state(d) as st:
        held = st.setdefault("helpers", {})
        agent = str(d.get("agent_id") or "")
        if held.get(agent, 0) >= 2:
            return []
        held[agent] = held.get(agent, 0) + 1
    names = ", ".join(short(p) for p in left[:3])
    return [("work-left", "%s still claimed and not waiting for the person" % (names + (" is" if len(left) == 1 else " are")),
             None, 'Go on with it; or write its Proof and set it to resolved; or set "Waiting for: person" and ask.')]


def old_news(d, text):
    helper = d.get("hook_event_name") == "SubagentStop"
    if d.get("stop_hook_active"):
        return []
    text = claims.unquoted(re.sub(r"```.*?```|`[^`\n]*`", "x", text, flags=re.S))
    reports = packs.module("honest-reports")
    sentence = next((x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", text) if NEWS.search(x)
                     and not NOT_NEWS.search(x) and not FROM_BEFORE.search(x)), None)
    if not sentence or looked(d.get("agent_transcript_path" if helper else "transcript_path")) is not False:
        return []
    if "honest-reports" in packs.on() and packs.mode("honest-reports") != "off" and reports.stop(d, text):
        return []                                            # that pack is already saying something about this reply
    with state(d) as st:
        if sentence[:80] in st.get("news", []):
            return []
        st["news"] = (st.get("news", []) + [sentence[:80]])[-20:]
    return [("old-news", "nothing was looked at in this turn", sentence[:80],
             "Look at it now (run the command or read the file) and say what you saw, or say when you last looked.")]


def stop(d, text):
    """[(check, reason, the sentence, what to do)]"""
    out = old_news(d, text)
    out += helper_left(d, text) if d.get("hook_event_name") == "SubagentStop" else work_left(d, text)
    return out
# rulestop: whole
