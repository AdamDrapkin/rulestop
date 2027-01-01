#!/usr/bin/env python3
"""One table of your agents, and the agent files for Claude Code made from it.

  team.py                    what differs between the table and the files; changes nothing (ends with 1 if any does)
  team.py example [--yes]    start a table with Rulestop's seven roles, where there is none
  team.py take-in [NAME ...] [--yes]
                             add a row for each agent file that is there and has none; the file stays as it is
  team.py write [--yes]      show what would change, then write the agent files
  --table FILE               another table than TEAM.md

The table is TEAM.md in the top folder of the project, in columns: Name, What it does, Model, Tools, Reads first, and,
where you like, Works as (the role it shares an office with; empty: its own) and Reports to. No agent file holds these two.
  Model        a model's name; empty or "inherit" for the one the session has.
  Tools        names with commas between them, or "all". Never empty: a file that names none gets every tool.
  Reads first  files with commas between them. role:lead puts the text of Rulestop's own role "lead" in the file.

Before it writes it shows what it will write and asks you; where nobody can answer, it writes only with --yes. A file
written or changed by hand is never written over, and no file is deleted. The files go in .claude/agents/, which Claude
Code reads. Whether another tool reads that folder is not known here: the pages in docs/ name no other that does."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import difflib, hashlib, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

COLUMNS = (("name", "Name"), ("what", "What it does"), ("model", "Model"), ("tools", "Tools"), ("reads", "Reads first"))
# may be left out of a table: empty means the agent is its own role, with nobody named above it. No agent file holds them.
EXTRA = (("works", "Works as"), ("lead", "Reports to"))
CHECKS = re.compile(r"(?i)\b(review|check|test|verif|audit|inspect)")
MAKES = re.compile(r"(?i)\b(build|writ|make|draft|design|develop|cook|bak|draw)")
ACTS = re.compile(r"(?i)\b(spend|send|publish|pay|buy)")
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TOOL = re.compile(r"[A-Za-z_*][\w*.-]*(?:\([^()]*\))?")
KNOWN = set("Agent AskUserQuestion Bash BashOutput Edit ExitPlanMode Glob Grep KillShell LS MultiEdit NotebookEdit NotebookRead "
            "Read Skill Task TodoWrite WebFetch WebSearch Write".split())
SEAL = re.compile(r"(?m)^<!-- Written by Rulestop's team\.py from .*? Seal: ([0-9a-f]{16}) -->$")
START = "# Our agents\n\nOne row for each agent. `team.py write` makes the files in `.claude/agents/` from it.\n\n"


class Wrong(Exception):
    pass


# ---------- the table ----------
def cells(line):
    line = re.sub(r"(?<!\\)\|$", "", re.sub(r"^\|", "", line.strip()))
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def split(text):
    """The parts between commas; a comma inside round brackets divides nothing."""
    return [p.strip().strip("`").strip() for p in re.split(r",(?![^()]*\))", text) if p.strip()]


def table(name):
    """(rows, the number of the line after the last row). Raises Wrong with every fault, so that nothing is half done."""
    lines = lib.read(os.path.join(lib.project(), name)).split("\n")
    heads, fenced = [], False
    for n, line in enumerate(lines[:-1]):
        fenced ^= bool(re.match(r"\s*(```|~~~)", line))
        named = [c.lower() for c in cells(line)]
        if not fenced and "|" in line and named[:1] == ["name"] and "what it does" in named and re.fullmatch(r"[\s|:-]*-[\s|:-]*", lines[n + 1]):
            heads.append((n, named))
    if len(heads) != 1:
        raise Wrong("%s holds %s table that begins with the columns: %s." % (
            name, "no" if not heads else "more than one", ", ".join(t for _, t in COLUMNS)))
    at, named = heads[0]
    missing = [t for _, t in COLUMNS if t.lower() not in named]
    if missing:
        raise Wrong("the table in %s has no column: %s." % (name, ", ".join(missing)))
    rows, faults, end = [], [], at + 2
    while end < len(lines) and "|" in lines[end]:
        found = cells(lines[end])
        end += 1
        if len(found) != len(named):
            faults.append("line %d has %d cells, the heads are %d" % (end, len(found), len(named)))
            continue
        row = {k: found[named.index(t.lower())] for k, t in COLUMNS}
        row.update((k, found[named.index(t.lower())] if t.lower() in named else "") for k, t in EXTRA)
        row["name"] = row["name"].strip("`* ")
        faults += ["line %d: %s" % (end, f) for f in faults_of(row)]
        if row["name"] in [r["name"] for r in rows]:
            faults.append("line %d: %s stands in the table twice" % (end, row["name"]))
        rows.append(row)
    if faults:
        raise Wrong("the table in %s has faults:\n  %s" % (name, "\n  ".join(faults)))
    return rows, end


def faults_of(row):
    out = []
    if not NAME.fullmatch(row["name"]):
        out.append("the name %r: use small letters, digits and single dashes" % row["name"])
    if not row["what"]:
        out.append("%s does not say what it does" % row["name"])
    row["model"] = row["model"].strip("`")
    if row["model"].lower() in ("", "inherit"):
        row["model"] = ""
    elif not re.fullmatch(r"[A-Za-z0-9][\w.:/@\[\]-]*", row["model"]):
        out.append("the model %r is not one name" % row["model"])
    tools = split(row["tools"])
    bad = [t for t in tools if not TOOL.fullmatch(t) or t.lower() == "none"]
    if not tools or bad:
        out.append("tools of %s: %s. Name them with commas between, or write all" % (
            row["name"], "none named" if not bad else "cannot use %s" % ", ".join(map(repr, bad))))
    row["tools"] = [] if [t.lower() for t in tools] == ["all"] else tools
    row["reads"] = [] if row["reads"].strip() in ("-", "none") else split(row["reads"])
    for one in row["reads"]:
        if one.startswith("role:") and role(one[5:]) is None:
            out.append("there is no role %r; there are: %s" % (one[5:], ", ".join(roles())))
    return out


def roles():
    return sorted(f[:-3] for f in os.listdir(os.path.join(lib.PLUGIN, "roles")) if f.endswith(".md"))


def role(name):
    """The text of one of Rulestop's roles, without its head."""
    return parted(lib.read(os.path.join(lib.PLUGIN, "roles", name + ".md")))[1].strip() if name in roles() else None


# ---------- an agent file ----------
def parted(text):
    """(the lines of its head or None, the rest)"""
    m = re.match(r"\ufeff?---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", text, re.S)
    return (m.group(1).split("\n"), text[m.end():]) if m else (None, text)


def value(first, more):
    """A value of the head as plain text or a list. Raises Wrong for a form that is not read here."""
    first = first.strip()
    if re.fullmatch(r"[>|][+-]?\d?", first):
        return " ".join(" ".join(l.split()) for l in more if l.strip())
    if first.startswith('"') or first.startswith("'"):
        whole = " ".join([first] + [l.strip() for l in more])
        if first[0] == "'" and re.fullmatch(r"'(?:[^']|'')*'", whole):
            return whole[1:-1].replace("''", "'")
        try:
            return str(json.loads(whole))
        except ValueError:
            raise Wrong("a quoted value in its head cannot be read") from None
    if first.startswith("[") and first.endswith("]"):
        return [p.strip("\"'") for p in split(first[1:-1])]
    items = [re.match(r"\s*-\s+(.*)", l) for l in more if l.strip()]
    if not first and items and all(items):
        return [m.group(1).strip().strip("\"'") for m in items]
    if first.startswith(("{", "&", "*", "[")):
        raise Wrong("a value in its head cannot be read")
    return " ".join([first] + [l.strip() for l in more if l.strip()]).strip()


def agent(text):
    """What a file says of itself: name, what, model, tools, body and other (the keys the table has no column for)."""
    head, body = parted(text.replace("\r\n", "\n"))
    if head is None:
        raise Wrong("it has no head between two --- lines")
    found, k = {}, 0
    while k < len(head):
        m = re.match(r"([A-Za-z][\w-]*)\s*:(?:\s+(.*)|\s*)$", head[k])
        k += 1
        if not m:
            if head[k - 1].strip() and not head[k - 1].lstrip().startswith("#"):
                raise Wrong("line %d of its head cannot be read" % k)
            continue
        more = []
        while k < len(head) and (not head[k].strip() or head[k][0] in " \t" or head[k].startswith("- ")):
            more.append(head[k])
            k += 1
        found[m.group(1)] = (m.group(2) or "", more)
    out = {key: value(*found[key]) if key in found else "" for key in ("name", "description", "model", "tools")}
    if not out["name"] or not out["description"] or isinstance(out["name"], list) or isinstance(out["description"], list):
        raise Wrong("its head names no name or no description")
    tools = out["tools"] if isinstance(out["tools"], list) else split(out["tools"])
    model = out["model"] if isinstance(out["model"], str) else ""
    return {"name": out["name"], "what": out["description"], "model": "" if model.lower() == "inherit" else model,
            "tools": [] if tools == ["*"] else tools, "body": body,
            "other": sorted(set(found) - {"name", "description", "model", "tools"})}


def quoted(text):
    """As it may stand after "description: "."""
    plain = re.match(r"[A-Za-z0-9]", text) and not re.search(r": |:$| #|[\x00-\x1f\\]", text) \
        and not re.fullmatch(r"(?i)[\d.]+|true|false|yes|no|on|off|null", text)
    return text if plain else json.dumps(text, ensure_ascii=False)


def seal_of(text):
    """A print of everything in a file but its seal, so that a change by hand shows."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def state_of(text):
    """"ours" as this program wrote it, "touched" when changed since, "hand" for a file it never wrote."""
    text = text.replace("\r\n", "\n")
    m = SEAL.search(text)
    if not m:
        return "hand"
    return "ours" if seal_of(text[:m.start(1)] + text[m.end(1):]) == m.group(1) else "touched"


def made(row, name):
    """The agent file of one row."""
    head = ["name: " + row["name"], "description: " + quoted(row["what"])]
    head += ["tools: " + ", ".join(row["tools"])] if row["tools"] else []
    head += ["model: " + quoted(row["model"])] if row["model"] else []
    files = ["`%s`" % r for r in row["reads"] if not r.startswith("role:")]
    body = ["Before anything else, read: %s." % ", ".join(files)] if files else []
    texts = [role(r[5:]) for r in row["reads"] if r.startswith("role:")]
    body += texts or ["Your job: %s" % row["what"]]
    mark = "<!-- Written by Rulestop's team.py from %s. Change the row there, not this file. Seal:  -->" % name
    top, rest = "---\n%s\n---\n" % "\n".join(head), "\n%s\n" % "\n\n".join(body)
    return top + mark.replace("Seal:  -->", "Seal: %s -->" % seal_of(top + mark + rest)) + rest


# ---------- table and files side by side ----------
def folder():
    return os.path.join(lib.project(), ".claude", "agents")


def short(path):
    return os.path.relpath(path, lib.project()).replace("\\", "/")


def text_of(path):
    """The whole file; an unreadable one is never taken for an empty one."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Wrong("it cannot be read (%s)" % type(e).__name__) from None


def there():
    """[(path, what it says or None, why it cannot be read)] of every agent file of the project."""
    out = []
    for top, dirs, names in os.walk(folder()):
        dirs.sort()
        for n in sorted(names):
            if n.lower().endswith(".md"):
                path = os.path.join(top, n)
                try:
                    text = text_of(path)
                    out.append((path, dict(agent(text), text=text, state=state_of(text)), ""))
                except Wrong as e:
                    out.append((path, None, str(e)))
    return out


def flat(text):
    return " ".join(text.split())


def differences(row, has):
    """Where a file written by hand says something else than its row."""
    out = []
    if flat(row["what"]) != flat(has["what"]):
        out.append('what it does: the table says "%s", the file "%s"' % (cut(row["what"]), cut(has["what"])))
    if row["model"] != has["model"]:
        out.append("model: the table says %s, the file %s" % (row["model"] or "inherit", has["model"] or "inherit"))
    if set(row["tools"]) != set(has["tools"]):
        out.append("tools: the table says %s, the file %s" % (", ".join(row["tools"]) or "all", ", ".join(has["tools"]) or "all"))
    for one in row["reads"]:
        if (flat(role(one[5:])) if one.startswith("role:") else one) not in flat(has["body"]):
            out.append("reads first: the file does not hold %s" % one)
    return out


def cut(text):
    text = lib.mask(flat(text))
    return text if len(text) <= 70 else text[:67] + "..."


def mixed(rows):
    """A warning where one role holds two that are better kept apart."""
    out, roles_of = [], {}
    for row in rows:
        roles_of.setdefault((row.get("works") or row["name"]).lower(), []).append(row)
    for role_name, held in roles_of.items():
        checks = [r["name"] for r in held if CHECKS.match(r["what"])]
        makes = [r["name"] for r in held if MAKES.match(r["what"])]
        acts = [r["name"] for r in held if ACTS.search(r["what"])]
        if checks and makes:
            out.append("role %s: one makes and one checks in it (%s, %s); a checker is better kept apart." % (role_name, makes[0], checks[0]))
        if acts and len(acts) < len(held):
            out.append("role %s: %s may spend, send or publish and others in it may not; better kept apart." % (role_name, ", ".join(acts)))
    return out


def compare(rows, name):
    """(what to write [(path, new text, old text or None)], lines about what does not agree, lines of notes)"""
    files, write, wrong, notes = there(), [], [], mixed(rows)
    for path, has, why in files:
        if not has:
            wrong.append("%s: left as it is, %s" % (short(path), why))
    for row in rows:
        mine = [(p, h) for p, h, _ in files if h and h["name"] == row["name"]]
        path = mine[0][0] if mine else os.path.join(folder(), row["name"] + ".md")
        if len(mine) > 1:
            wrong.append("%s: more than one file has this name: %s" % (row["name"], ", ".join(short(p) for p, _ in mine)))
            continue
        if not mine:
            if os.path.lexists(path):
                wrong.append("%s: %s is there and is another agent or cannot be read, so it is left as it is" % (row["name"], short(path)))
            elif lib.bad_link(path):
                wrong.append("%s: %s %s, so nothing is written there" % (row["name"], short(path), lib.bad_link(path)))
            else:
                write.append((path, made(row, name), None))
        elif mine[0][1]["state"] == "ours" and not os.path.islink(path):
            new, old = made(row, name), mine[0][1]["text"]
            if new != old.replace("\r\n", "\n"):
                write.append((path, new, old))
        else:
            kind = "was changed by hand" if mine[0][1]["state"] == "touched" else "is written by hand"
            wrong += ["%s: %s %s and is left as it is; %s" % (row["name"], short(path), kind, x) for x in differences(row, mine[0][1])]
            if mine[0][1]["state"] == "touched" and not differences(row, mine[0][1]):
                notes.append("%s: %s was changed by hand since it was written; it is left as it is." % (row["name"], short(path)))
        for one in row["reads"]:
            if not one.startswith("role:") and not os.path.exists(os.path.join(lib.project(), one)):
                wrong.append("%s: is to read %s first, and that is not there" % (row["name"], one))
        if not row["tools"]:
            notes.append("%s: may use every tool." % row["name"])
        odd = [t for t in row["tools"] if t.split("(")[0] not in KNOWN and not t.startswith("mcp__")]
        if odd:
            notes.append("%s: not a tool name known here, look at the spelling: %s." % (row["name"], ", ".join(odd)))
    named = [r["name"] for r in rows]
    for path, has, _ in files:
        if has and has["name"] not in named:
            wrong.append("%s: %s has no row; %s" % (has["name"], short(path), "take-in adds one" if has["state"] == "hand" else
                                                    "its row is gone, and the file stays until you delete it"))
    return write, wrong, notes


def shown(write):
    """What would be written, line by line."""
    out = []
    for path, new, old in write:
        if old is None:
            out.append("new     %s" % short(path))
            head, body = parted(new)
            said = [l for l in body.split("\n")[1:] if l.strip()]
            out += ["        " + l for l in head] + ["        then its text, %d line%s, from: %s" % (
                len(said), "" if len(said) == 1 else "s", cut(said[0]))]
        else:
            out.append("change  %s" % short(path))
            lines = difflib.unified_diff(old.replace("\r\n", "\n").split("\n"), new.split("\n"), lineterm="", n=0)
            out += ["        " + l for l in list(lines)[2:] if not l.startswith("@@") and "Seal: " not in l]
    return out


def agreed(question, yes):
    """A yes given with --yes or typed at a terminal."""
    if yes:
        return True
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Nothing was written. To write this, run it again with --yes.")
        return False
    try:
        answer = input(question + " yes/no: ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
        print()
    if answer.strip().lower() in ("y", "yes"):
        return True
    print("Nothing was written.")
    return False


# ---------- the commands ----------
def check(name):
    write, wrong, notes = compare(table(name)[0], name)
    for path, _, old in write:
        wrong.append("%s: %s" % (short(path), "is not written yet" if old is None else "is not as the table says"))
    print("\n".join(["The table and the files do not agree:"] + ["  " + w for w in wrong] if wrong else
                    ["The table %s and the files in .claude/agents/ agree." % name]))
    for n in notes:
        print("Note: " + n)
    if write:
        print("team.py write shows what it would write, and asks.")
    return 1 if wrong else 0


def write(name, yes):
    todo, wrong, notes = compare(table(name)[0], name)
    print("\n".join(shown(todo) or ["Nothing to write."]))
    for line in ["Left:   " + w for w in wrong] + ["Note:   " + n for n in notes]:
        print(line)
    if not todo:
        return 0
    if not agreed("Write %d file%s?" % (len(todo), "" if len(todo) == 1 else "s"), yes):
        return 1
    left = 0
    for path, new, old in todo:
        # what was shown must still be so: a file made or changed meanwhile is the person's
        try:
            now = text_of(path) if os.path.lexists(path) else None
        except Wrong:
            now = ""
        if now != old:
            print("left    %s: it was changed while you were asked" % short(path))
            left = 1
            continue
        lib.write_whole(path, new)
        print("wrote   %s" % short(path))
    return left


def line_of(row, named=None):
    put = lambda text: flat(text).replace("|", "\\|")
    cells_of = {"name": row["name"], "what": put(row["what"]), "model": row["model"] or "inherit",
                "tools": put(", ".join(row["tools"]) or "all"), "reads": put(", ".join(row["reads"])),
                "works": put(row.get("works", "")), "lead": put(row.get("lead", ""))}
    keys = {t.lower(): k for k, t in COLUMNS + EXTRA}
    named = named or [t.lower() for _, t in COLUMNS + EXTRA]
    return "| %s |" % " | ".join(cells_of.get(keys.get(n), "") for n in named)


def heads():
    every = COLUMNS + EXTRA
    return ["| %s |" % " | ".join(t for _, t in every), "|" + "---|" * len(every)]


def columns_of(path):
    """The heads of the table that is there, in its own order."""
    for line in lib.read(path).split("\n"):
        named = [c.lower() for c in cells(line)]
        if "|" in line and named[:1] == ["name"] and "what it does" in named:
            return named


def reads_of(has):
    """What a file already there reads first, where it says so in a way that can be read."""
    out = ["role:" + r for r in roles() if flat(role(r)) and flat(role(r)) in flat(has["body"])]
    m = re.search(r"(?im)^(?:before anything else, read|reads? first):[ \t]*(.+)$", has["body"])
    if m:
        out += re.findall(r"`([^`,]+)`", m.group(1)) or split(m.group(1).rstrip(". "))
    return out


def take_in(name, wanted, yes):
    path = os.path.join(lib.project(), name)
    rows, end = table(name) if os.path.lexists(path) else ([], None)
    new, refused = [], []
    files = there()
    for p, has, why in files:
        if not has:
            refused.append((short(p), why))
        elif has["name"] not in [r["name"] for r in rows + new] and (not wanted or has["name"] in wanted):
            row = {k: has[k] for k in ("name", "what", "model", "tools")}
            row["reads"] = reads_of(has)
            faults = faults_of(dict(row, tools=", ".join(row["tools"]) or "all", reads=", ".join(row["reads"])))
            if faults:
                refused.append((short(p), "; ".join(faults)))
                continue
            new.append(row)
            if has["other"]:
                print("Note:   %s also holds %s, which the table has no column for; it stays in the file."
                      % (short(p), ", ".join(has["other"])))
    for p, why in refused:
        print("Left:   %s: %s" % (p, why))
    unknown = [w for w in wanted if w not in [h["name"] for _, h, _ in files if h]]
    if unknown:
        raise Wrong("no agent file is named %s." % ", ".join(unknown))
    if not new:
        print("Nothing to take in.")
        return 0
    named = columns_of(path) if end is not None else None
    lines = [line_of(r, named) for r in new]
    print("\n".join(["Rows for %s:" % name] + ([] if named else heads()) + lines))
    return add(path, name, lines, end, yes)


def add(path, name, lines, end, yes):
    """Put rows under the last one of the table, or make the file. Every other line stays byte for byte."""
    before = text_of(path) if end is not None else None
    if not agreed("Add %d row%s to %s?" % (len(lines), "" if len(lines) == 1 else "s", name), yes):
        return 1
    if (text_of(path) if os.path.lexists(path) else None) != before:
        raise Wrong("%s was changed while you were asked." % name)
    if before is None:
        lib.write_whole(path, START + "\n".join(heads() + lines) + "\n")
    else:
        turn = "\r\n" if "\r\n" in before else "\n"
        all_lines = before.split("\n")
        above, below = "\n".join(all_lines[:end]), all_lines[end:]
        above = above if above.endswith("\r") or turn == "\n" else above + "\r"
        lib.write_whole(path, "\n".join([above] + [l + turn[:-1] for l in lines] + (below or [""])))
    print("wrote   %s" % name)
    return 0


def example(name, yes):
    path = os.path.join(lib.project(), name)
    if os.path.lexists(path):
        raise Wrong("%s is there already and is left as it is." % name)
    lines = []
    for r in roles():
        has = agent(lib.read(os.path.join(lib.PLUGIN, "roles", r + ".md")))
        lines.append(line_of(dict(has, reads=["role:" + r])))
    print("\n".join(["A table for %s:" % name] + heads() + lines))
    return add(path, name, lines, None, yes)


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    name, yes, rest, k = "TEAM.md", False, [], 0
    while k < len(argv):
        if argv[k] == "--table" and argv[k + 1:k + 2]:
            k += 1
            name = argv[k]
        elif argv[k] == "--yes":
            yes = True
        else:
            rest.append(argv[k])
        k += 1
    command = rest[0] if rest else "check"
    extra = rest[1:]
    if command not in ("check", "write", "example", "take-in") or any(x.startswith("-") for x in rest) \
            or extra and command != "take-in":
        print("Not known: %s. Nothing was changed.\n\n%s" % (" ".join(rest), __doc__))
        return 2
    try:
        full = os.path.abspath(os.path.join(lib.project(), name))
        if not full.startswith(lib.project() + os.sep) or not name.lower().endswith(".md"):
            raise Wrong("the table is a .md file inside the project.")
        if command in ("check", "write") and not os.path.isfile(full):
            raise Wrong("there is no %s. team.py example starts one, team.py take-in makes one from the agents you have." % name)
        return {"check": lambda: check(name), "write": lambda: write(name, yes), "example": lambda: example(name, yes),
                "take-in": lambda: take_in(name, extra, yes)}[command]()
    except Wrong as e:
        print("Stopped: %s" % e)
    except OSError as e:
        print(lib.not_written(e))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
