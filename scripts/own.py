"""The person's own rules and checks, written by one command, so that the agent never edits the file.
  setup.py --add-check '<entry>' [--stop "made-up line"]... [--pass "made-up line"]... [--add-rule "the rule"] [--said "words"]
  setup.py --add-rule "the rule" [--said "their words"]     a rule that nothing checks
  setup.py --change-check '<entry>' | --remove-check NAME   the person's: asked about, or run in their own terminal

A new check can only refuse more. Changing or removing one can refuse less, so inside Claude Code it is done only
after the hook has put its question to the person."""
import contextlib, fnmatch, glob, hashlib, io, json, os, re, shlex, shutil, string, tempfile, time

import behind, guard, lib, merge, packs, rules, shell, ways  # noqa: E402

ADD, CHANGE, REMOVE, RULE = "--add-check", "--change-check", "--remove-check", "--add-rule"
TIE, BESIDE, RETIRE = "--tie", "--beside", "rules.py set"
ACCEPT = "--accept-settings"                             # what a pull took away is gone for good
APPROVE = "--approve-command"                            # the project's own commands may run on this computer
ALONE = (ACCEPT, APPROVE)                                # orders with no value of their own
ASKED = ("default", "acceptEdits", "plan", "auto")      # the modes whose docs say a hook's question reaches a person
YES_FOR = 600
NAME = r"[A-Za-z0-9][\w .-]{0,60}"
NOTE = "Hello, this is a note."
ORDINARY = (NOTE, "Meeting moved to Tuesday.", "def add(a, b):\n    return a + b")
MAIL = "mcp__mail__send_message"


def script():
    return os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/")


class Refused(Exception):
    pass


# ---------- is the entry complete ----------
def parsed(body):
    try:
        entry = json.loads(body)
    except ValueError as e:
        raise Refused("that is not a check entry: %s" % e)
    if not isinstance(entry, dict):
        raise Refused("that is not a check entry: it is one object in braces")
    for key in ("name", "reason", "fix") + (() if ways.is_form(entry) or guard.names_calls(entry) else ("match",)):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise Refused("that entry has no %s" % key)
    try:
        wrong = ways.mistake(entry) if ways.is_form(entry) else None
        re.compile(entry.get("match") or "")
        re.compile(entry.get("tool") or "Bash")
    except (re.error, TypeError) as e:
        wrong = str(e)
    if wrong:
        raise Refused("that is not a check entry: %s" % wrong)
    if "ask" in entry and not isinstance(entry["ask"], bool):
        raise Refused('"ask" is true (ask the person first) or it is left out')
    if entry.get("ask"):
        entry.setdefault("mode", "block")          # a check that only notes would never ask
    if entry.get("mode", "watch") not in ("watch", "block", "off"):
        raise Refused('the "mode" is "watch" (note it) or "block" (refuse it)')
    if not re.fullmatch(NAME, entry["name"]):
        raise Refused("the name is a short word or two: letters, numbers, spaces, dots and dashes")
    return dict(entry, mode=entry.get("mode", "watch"))


def existing():
    try:
        return guard.load_checks()
    except (ValueError, AttributeError, TypeError, re.error) as e:
        raise Refused(".rulestop/checks.json cannot be read (%s), so it is not written over. The person fixes it" % e)


# ---------- what it does on made-up actions ----------
def stops(entry, tool, ti, cwd):
    return bool(guard.own_hit(entry, {"cwd": cwd, "tool_name": tool, "tool_input": ti}, ti, tool))


@contextlib.contextmanager
def made_up_project(entry):
    """A throwaway folder that holds a made-up file where the entry looks, so that nothing of theirs is touched.
    Gives (the folder, the file as named from it, the entry with "files" named from that folder). Raises Refused
    for "files" that leads outside the project: nothing is written anywhere but in the throwaway folder."""
    named = os.environ.get("CLAUDE_PROJECT_DIR")
    import ways
    pattern = ways.placed(entry["files"]).rstrip("/\\") or "."
    project = lib.project()
    real = os.path.join(project, pattern)
    full = os.path.realpath(real)                    # links followed, ".." taken out
    if full != project and not full.startswith(os.path.join(project, "")):
        raise Refused('"files" is %s, which leads outside the project. Name a file or folder inside it' % entry["files"])
    if os.path.isabs(pattern) or ".." in re.split(r"[/\\]", pattern):
        pattern = os.path.relpath(full, project)
        entry = dict(entry, files=("" if "/" in pattern else "/") + pattern + ("/" if entry["files"].endswith(("/", "\\")) else ""))
    rel = fitted(pattern)
    if pattern == "." or entry["files"].endswith(("/", "\\")) or os.path.isdir(real) or (
            "." not in os.path.basename(rel) and not os.path.isfile(real)):
        rel = "made-up.txt" if rel == "." else rel + "/made-up.txt"
    top = os.path.realpath(tempfile.mkdtemp())
    try:
        for path in (rel, "made-up-elsewhere/note.txt"):
            os.makedirs(os.path.dirname(os.path.join(top, path)), exist_ok=True)
            with open(os.path.join(top, path), "w", encoding="utf-8") as f:
                f.write(NOTE + "\n")
        os.environ["CLAUDE_PROJECT_DIR"] = top
        yield top, rel, entry
    finally:
        if named is None:
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
        else:
            os.environ["CLAUDE_PROJECT_DIR"] = named
        shutil.rmtree(top, True)


def on_files(entry):
    """([what it stops], [what it lets through]) for a "never" entry, tried in a made-up folder."""
    with made_up_project(entry) as (top, rel, entry):
        full, beside_it = os.path.join(top, rel), os.path.join(os.path.dirname(os.path.join(top, rel)), "new-one.txt")
        q = shlex.quote(rel)
        tries = [("rm " + q, "Bash", {"command": "rm " + q}),
                 ("mv %s /tmp/" % q, "Bash", {"command": "mv %s /tmp/" % q}),
                 ("emptying %s with the Write tool" % rel, "Write", {"file_path": full, "content": ""}),
                 ("changing %s with the Edit tool" % rel, "Edit", {"file_path": full, "old_string": "note", "new_string": "list"}),
                 ("writing over %s in the shell" % rel, "Bash", {"command": "echo x > " + q}),
                 ("cat " + q, "Bash", {"command": "cat " + q}),
                 ("a new file beside it", "Write", {"file_path": beside_it, "content": NOTE}),
                 ("rm made-up-elsewhere/note.txt", "Bash", {"command": "rm made-up-elsewhere/note.txt"})]
        out = ([], [])
        for said, tool, ti in tries:
            out[0 if stops(entry, tool, ti, top) else 1].append(said)
    return out


def on_words(entry, line):
    """Would this made-up line be refused? A command for a shell check, else words written or sent."""
    if ways.is_form(entry):
        if "keep" in entry:
            return bool(re.search(entry["keep"], line))
        if "details" in entry:
            return ways.astray(entry, {}, {"to": "someone@example.com", "body": line}, MAIL)
        if "never" in entry:
            return stops(entry, "Bash", {"command": line}, lib.project())
        return bool(ways.bad(entry, None, line))
    call = guard.as_call(line)
    if call:
        return stops(entry, call[0], call[1], lib.project())
    if not entry.get("match"):
        return False
    tool = entry.get("tool") or "Bash"
    text = line if tool == "Bash" else guard.new_text(
        {"to": "sam@example.com", "body": line} if tool.startswith("mcp__") else {"content": line})
    if re.fullmatch(tool, "Bash"):                  # as the hook reads a command, on whatever branch
        bare = {k: v for k, v in entry.items() if k != "branch"}
        if guard.own_hit(bare, {"cwd": lib.project()}, {"command": line}, "Bash"):
            return True
        if tool == "Bash":
            return False
    return bool(re.search(entry["match"], text))


def whole_project(files):
    """True when "files" is the project itself or a folder above it, however it is written: by full path, with "..",
    through a link, or ending in wildcards that take any name."""
    import ways
    files = ways.placed(files or "").replace("\\", "/")
    if files.strip("./*") == "":
        return True
    project = lib.project()
    parts = os.path.join(project, files).split("/")
    while parts and (parts[-1] in ("", ".") or (re.search(r"[*?]|\[!", parts[-1])
                                              and not re.sub(r"\[[^\]]*\]|[*?.]", "", parts[-1]))):
        parts.pop()
    full = os.path.realpath("/".join(parts) or "/")
    return os.path.join(project, "").startswith(os.path.join(full, ""))


def fitted(pattern):
    """A made-up name that the pattern takes: a word for *, one letter for ?, for [..] one of those it allows."""
    def one(m):
        tries = "a1x0z_-" + m.group(0)[1:-1] + string.ascii_letters + string.digits
        return next((c for c in tries if fnmatch.fnmatchcase(c, m.group(0))), "a")
    return re.sub(r"\[[^\]]+\]|\*+|\?", lambda m: one(m) if m.group(0)[0] == "[" else
                  "x" if m.group(0) == "?" else "made-up", pattern)


def meant(files):
    """The files a person means by a pattern, as made-up names: every choice in braces, "**" at no depth and at two."""
    found = re.search(r"\{([^{}]*)\}", files)
    if found:
        return [n for part in found.group(1).split(",")
                for n in meant(files[:found.start()] + part + files[found.end():])]
    if re.search(r"[,|]", files):
        return [n for part in re.split(r"\s*[,|]\s*", files) if part for n in meant(part)]
    if "**" in files:
        head, _, tail = files.partition("**")
        tail = tail.lstrip("/")
        return [n for deep in ("", "made-up/deep/")
                for n in meant(head + deep + (tail or "made-up.txt"))]
    name = fitted(files)
    if name in ("", ".") or name.endswith("/") or "." not in os.path.basename(name):
        name = os.path.join(name.rstrip("/") if name != "." else "", "made-up.txt")
    return [name]


_seen = {}


def unseen(entry, stop=(), through=()):
    """Try a check on files before it is believed: in a throwaway folder that holds the files a person means by the
    pattern, the guard must see each of them and leave another alone, refuse the lines to be refused and pass the
    others. "" when all of that was seen, else why this cannot be judged, in plain words."""
    files = entry.get("files")
    if not files:
        return ""
    said = json.dumps([entry, list(stop), list(through), lib.project()], sort_keys=True)
    if said not in _seen:
        _seen[said] = _try(entry, str(files), stop, through)
    return _seen[said]


def _try(entry, files, stop, through):
    files = "/" + files[2:] if files.startswith("./") else files
    if "{" in files or "}" in files:
        return "braces are not read; write one check for each name"
    if files.startswith("!"):
        return 'a leading "!" is not read; name the files themselves, from the project folder'
    if ways.computer(files) or os.path.isabs(files):
        full = ways.placed(files)
        if os.path.isabs(full):                          # the project's own full folder, however it was written
            files = "/" + os.path.relpath(full, lib.project()) + ("/" if files.endswith("/") else "")
        elif ways.computer(files):
            files = full
    if ".." in files.split("/"):
        return ""                                        # said and refused where the entry is first tried
    entry = dict(entry, files=files)
    named = os.environ.get("CLAUDE_PROJECT_DIR")
    top = os.path.realpath(tempfile.mkdtemp())
    try:
        names, other = meant(files.lstrip("/")), "made-up-elsewhere/note.keep"
        if ways.everywhere(files):                       # one folder down, and three
            names = [d + n for n in names for d in ("", "made-up/", "made-up/deep/down/")]
        os.environ["CLAUDE_PROJECT_DIR"] = top
        for name in names:                               # before any is there: a new file is judged as an old one
            if not ways.touches(entry, os.path.join(top, name)):
                return "as written it does not see %s, which the pattern seems to mean" % name
        ways._roots.clear()
        for name in names + [other]:
            os.makedirs(os.path.dirname(os.path.join(top, name)), exist_ok=True)
            with open(os.path.join(top, name), "w", encoding="utf-8") as f:
                f.write("")
        os.environ["CLAUDE_PROJECT_DIR"] = top
        for name in names:
            path = os.path.join(top, name)
            if not ways.touches(entry, path):
                return "as written it does not see %s, which the pattern seems to mean" % name
            put = lambda line: guard.own_hit(entry, {"cwd": top}, {"file_path": path, "content": line}, "Write")
            if "no" in entry and (not all(put(x) for x in stop) or any(put(x) for x in through)):
                return "tried on %s, the lines were not refused and let through as said" % name
        return ""
    except Exception as e:
        return "it could not be tried (%s)" % type(e).__name__
    finally:
        if named is None:
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
        else:
            os.environ["CLAUDE_PROJECT_DIR"] = named
        shutil.rmtree(top, True)


def too_wide(entry, stop=()):
    """Why this entry would stop ordinary work, or None."""
    if ways.is_form(entry):
        if entry.get("never") == "edit" or "keep" in entry:
            if whole_project(entry.get("files")):
                return ("it would stop all writing over what is in the project (\"files\" is the whole of it). "
                        "Name the folder or file the rule is about")
        if any(k in entry for k in ("no", "each")) and all(ways.bad(entry, None, t) for t in ORDINARY):
            return "it would stop all writing: it takes any ordinary sentence. Make its pattern the words the rule is about"
        if "keep" in entry and all(re.search(entry["keep"], t) for t in ORDINARY):
            return "it would stop all writing to those files: every line counts as one to keep. Name the lines that matter"
        return None
    top = lib.project()
    note = os.path.join(top, "made-up-note.txt")
    reading = [("ls -la", "Bash", {"command": "ls -la"}), ("cat README.md", "Bash", {"command": "cat README.md"}),
               ("git status", "Bash", {"command": "git status"}), ("git log --oneline", "Bash", {"command": "git log --oneline"}),
               ("grep -rn TODO .", "Bash", {"command": "grep -rn TODO ."}),
               ("reading a file with the Read tool", "Read", {"file_path": note}),
               ("a search with the Grep tool", "Grep", {"pattern": "TODO"}),
               ("reading through a connected tool", "mcp__files__read_file", {"path": note})]
    for said, tool, ti in reading:
        if stops(entry, tool, ti, top):
            return "it would stop ordinary reading: %s" % said
    writing = [("Write", {"file_path": note, "content": NOTE}), ("Edit", {"file_path": note, "old_string": "a", "new_string": NOTE}),
               ("Bash", {"command": "echo '%s' > made-up-note.txt" % NOTE})]
    if any(all(stops(entry, tool, dict(ti, **{k: t for k in ("content", "new_string") if k in ti}), top) for t in ORDINARY)
           for tool, ti in writing[:2]) or (
            re.fullmatch(entry.get("tool") or "Bash", "Bash") and stops(entry, *writing[2], top)):
        return "it would stop all writing: it takes a plain note. Make its pattern the words the rule is about"
    tool = entry.get("tool") or "Bash"
    if tool == "Bash":
        words = re.findall(r"[A-Za-z][A-Za-z0-9_-]+", re.sub(r"\\[A-Za-z]", " ", entry["match"]))
        for w in words + [" ".join(words)]:
            for look in ("which %s", "grep -r '%s' .", "ls %s*", "cat %s-notes.md", "echo '%s'"):
                if w and re.search(entry["match"], look % w):
                    first = [x for x in (stop[0].split() if stop else []) if not x.startswith("-")][:2]
                    shape = r"(^|[;&|\n]\s*)%s(?=\s|$) is the shape" % r"\s+".join(map(re.escape, first)) if first else \
                        "begin the pattern with (^|[;&|\\n]\\s*) and then the command's own words"
                    return ("it would stop ordinary reading: %s. Make it match only the command itself, at the start: %s"
                            % (look % w, shape))
    elif any(on_words(entry, t) for t in ("Reminder: your visit is on Monday at 9:00. Reply STOP to opt out.", NOTE)):
        return "it would stop a plain message"
    return None


def tried(entry, stop, through):
    """The lines that say what it will and will not stop. Raises when a made-up line comes out the other way."""
    wide = too_wide(entry, stop)
    if wide:
        raise Refused(wide)
    never = "never" in entry
    if not never and not (stop and through):
        raise Refused('say what it is for with made-up lines, so that it is tried: --stop "one it must refuse" and '
                      '--pass "one it must let through" (two or three of each are better)')
    stopped, passed = on_files(entry) if never else ([], [])
    for line in stop:
        if not on_words(entry, line):
            raise Refused("this was to be refused and was let through: %s" % line)
        stopped.append(line)
    for line in through:
        if on_words(entry, line):
            raise Refused("this was to be let through and would be refused: %s" % line)
        passed.append(line)
    if not stopped:
        raise Refused("it stopped none of the made-up actions, so it would do nothing")
    verb = "Stopped" if entry["mode"] == "block" else "Noted, not stopped"
    return ["%s, as tried on made-up lines: %s" % (verb, "; ".join(stopped)),
            "Let through: %s" % "; ".join(passed)]


def left_open(entry):
    """What the check does not watch, in the words --try-check has for it."""
    import setup
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        if ways.is_form(entry):
            setup.folder_check(entry)
        elif not entry.get("match"):
            print("LEFT OPEN: only the connected tools whose name fits are held: the same done by another tool, or in "
                  "the shell, passes.")
        else:
            setup.left_open(entry.get("tool") or "Bash", str(entry.get("match") or ""))
            if (entry.get("tool") or "Bash") != "Bash":
                print("LEFT OPEN too: it reads for the words in its pattern only: the same thing said in other words passes.")
            else:
                print("LEFT OPEN too: the same done by a script, or under another name of the command.")
    return said.getvalue().rstrip("\n")


# ---------- the rule table ----------
def cell(text):
    return " ".join(str(text).replace("|", "/").split())


def with_row(rule, said, backing, check):
    """(the new row's id, RULES.md as it would be with it)."""
    path = os.path.join(lib.project(), "RULES.md")
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            old = f.read()
    except FileNotFoundError:
        old = ""
    nl = "\r\n" if "\r\n" in old else "\n"
    lines = old.split(nl)
    head = re.search(guard.TABLE, old.replace("\r\n", "\n"))
    if not head:
        raise Refused("RULES.md holds no table of rules (| id | rule | ... |), so no row can be added to it")
    at = old.replace("\r\n", "\n")[:head.end()].count("\n") + 1
    while at < len(lines) and lines[at].lstrip().startswith("|"):
        at += 1
    taken = [int(i[2:]) for i, _ in lib.rules()] + [int(i[2:]) for i in lib.states() if re.fullmatch(r"D-\d+", i)]
    rid = "D-%03d" % (max(taken, default=0) + 1)
    row = "| %s | %s | all | %s | %s | %s | %s |" % (rid, cell(rule), "OWN" if said else "AGENT", cell(said), cell(backing), check)
    lines.insert(at, row)
    new = nl.join(lines)
    wrong = lib.bad_rows(new, old)
    if wrong:
        raise Refused("the row would be broken: %s" % "; ".join(wrong[:3]))
    return rid, new


def write_rules(text):
    lib.write_whole(os.path.join(lib.project(), "RULES.md"), text.encode("utf-8", "surrogateescape"))
    with contextlib.redirect_stdout(io.StringIO()):
        rules.main(["seed"])
        rules.main(["build"])


def write_checks(entries):
    lib.write_setting("checks.json", json.dumps(entries, indent=2) + "\n")


def counted_from_now(entry, stop=(), added=None, bless=True):
    """The days of a new check's record start now (locks.py). A fault here never stops the check being written."""
    try:
        import locks
        locks.note(entry, stop, added, bless)
    except Exception as e:
        lib.log("locks", "error", "%s: %s" % (type(e).__name__, e))


# ---------- the three orders ----------
def values(argv, flag):
    return [argv[k + 1] for k, a in enumerate(argv[:-1]) if a == flag]


def one(argv, flag):
    return (values(argv, flag) or [""])[0]


def stamp(entry, rows=None, told=False):
    """Tie the check to the words its rules have now. Not where the words name folders it does not act on, unless
    the person has read both and said that they agree (told)."""
    rows = lib.tied_rows(entry) if rows is None else rows
    if rows and (told or not lib.apart(rows, entry)):
        entry["words"], entry["as"] = lib.words_print(rows), lib.check_print(entry)
    return entry


# words that ask for or allow an act on files. One rule that does so and one that does not may contradict
ACTS = (r"\b(delete|remove|empty|clear|purge|wipe|discard|overwrite|edit|change|modify|rewrite|move|rename|truncate|"
        r"archive|may|can|allowed|free to|fine to)\b")
NOT = r"\b(never|not|no|nobody|don't|doesn't|mustn't|cannot|can't|without)\b"
STANDING = r"\b(never|always|every|each|don't|do not|must|only|no|not|ask)\b"


def asks(words):
    return any(re.search(ACTS, part, re.I) and not re.search(NOT, part, re.I) for part in re.split(r"[.,;:]", words))


def older_ground(rule, entry):
    """[(name, words)] of each older live rule or check on a folder the new one covers."""
    new = lib.folders(rule, (entry or {}).get("files"))
    state = lib.states()
    old = [(i, c[1], lib.folders(c[1])) for i, c in lib.rules() if len(c) > 1 and state.get(i, "live") == "live"]
    seen = {i for i, _, _ in old}
    for e in lib.own_entries():
        ground = lib.folders("", e.get("files"))
        if e.get("rule") in seen:
            old = [(i, w, g | ground if i == e["rule"] else g) for i, w, g in old]
        elif e.get("mode") != "off":
            old.append((e["name"], str(e.get("reason")), ground))
    return [(i, w) for i, w, g in old if lib.overlap(new, g)]


def retiring_asks(rid, state):
    """Whether setting this rule to that state is the person's to say. A task that no check holds and whose words
    are not a standing rule may be marked done."""
    if state == "live" or not rules.persons(rid):
        return False
    if state != "done":
        return True
    row = next((c for i, c in lib.rules() if i == rid and len(c) > 1), None)
    held = any(rid in [i for i, _ in lib.tied_rows(e)] for e in lib.own_entries())
    return not row or held or row[6:7] not in ([], [""], ["none"]) or bool(re.search(STANDING, row[1], re.I))


def ask_which(argv, rule, entry):
    beside = values(argv, BESIDE)
    new = rule.strip() or str((entry or {}).get("reason"))
    left = [o for o in older_ground(rule, entry) if o[0] not in beside and asks(o[1]) != asks(new)]
    if left:
        raise Refused("an older one covers this ground: %s. Which one stays? Ask the person. Both: the same command with %s. "
                      "Only the new one: first retire the older (rules.py set ID superseded, and %s)"
                      % ("; ".join('%s says "%s"' % (i, lib.mask(w)[:100]) for i, w in left),
                         " ".join("%s %s" % (BESIDE, shlex.quote(i)) for i, _ in left),
                         behind.line("setup.py", "--remove-check", "NAME")))
    if beside and os.environ.get("CLAUDECODE") and lib.mode("protect") == "block":
        if not all([said_yes(BESIDE, b) for b in beside]):
            raise Refused("keeping two on one ground is the person's choice. They are asked when the command stands on "
                          "its own, or they run it in their own terminal")


SECRETS_NAMED = r"(?i)\b(passwords?|passwd|secrets?|tokens?|credentials?|(api|access|private|secret)[ _-]?keys?|keys)\b"


def commit_note(*words):
    """For a rule about passwords or keys: no check of a person's own reads inside a file that is committed."""
    if not re.search(SECRETS_NAMED, " ".join(w for w in words if w)):
        return []
    return ["What a file holds at a commit is read only by the Safety pack (keys, and passwords of 12 characters or more "
            "with a letter and a digit, in quotes or in a settings file). To switch it on: setup.py --pack safety"]


def written_only(rule):
    """The last line for a rule that no check holds: what the person is to be told, word for word."""
    return "Written, not held by any check: %s" % cell(rule)


def add(argv):
    rule, said = one(argv, RULE), one(argv, "--said")
    if ADD not in argv:
        if not rule.strip():
            raise Refused("say the rule in words after --add-rule")
        ask_which(argv, rule, None)
        rid, text = with_row(rule, said, "", "none")
        uncompared = not lib.folders(rule) and older_ground(" ".join(c[1] for _, c in lib.rules() if len(c) > 1), None)
        write_rules(text)
        return ["Written: rule %s. No check would stop an action that breaks it; it is written down." % rid,
                ] + (["Only a folder written as name/ is compared with older rules."] if uncompared else []) \
            + commit_note(rule) + [written_only(rule)]
    entry = parsed(one(argv, ADD))
    if entry["mode"] == "off":
        raise Refused('a new check is "watch" or "block": its "mode" is "off"')
    name = entry["name"]
    if name in lib.GROUPS or name in os.listdir(os.path.join(lib.PLUGIN, "packs")):
        raise Refused("%s is a name of Rulestop's own. Give the check another" % name)
    entries = existing()
    if any(c["name"] == name for c in entries):
        raise Refused("there is already a check named %s. Changing it is the person's: %s '<entry>'" % (name, CHANGE))
    ask_which(argv, rule, entry)
    out = tried(entry, values(argv, "--stop"), values(argv, "--pass"))
    open_ways = left_open(entry)
    why = unseen(entry, values(argv, "--stop"), values(argv, "--pass"))
    if why and entry["mode"] == "block":
        raise Refused("Rulestop cannot judge %s: %s. It was not added as a check that refuses" % (entry["files"], why))
    if why:
        out = ["Rulestop cannot judge %s: %s." % (entry["files"], why)]
    if os.environ.get("CLAUDECODE") and lib.mode("protect") == "block" and entry["mode"] == "block" \
            and not said_yes(ADD, one(argv, ADD)):
        raise Refused("a new check that refuses at once is the person's yes. They are asked when the command stands on "
                      'its own; or they run it in their own terminal; or add it with "mode": "watch"')
    if rule.strip():
        rid, text = with_row(rule, said, entry["reason"], name)
        entry["rule"] = rid
        stamp(entry, [(rid, lib.cells(next(l for l in text.split("\n") if l.startswith("| %s |" % rid))))])
    elif entry.get("rule"):
        stamp(entry)
    write_checks(entries + [entry])
    counted_from_now(entry, values(argv, "--stop"), {entry["rule"]: rule} if rule.strip() else None)
    if rule.strip():
        write_rules(text)
    out.append("Written: %scheck %s." % ("rule %s and " % entry["rule"] if rule.strip() else "", name))
    import locks
    import ways
    where = str(entry.get("files") or "")
    if ways.everywhere(where):
        out.append("%s means that name in every folder (not in %s). Write /%s for the top folder only."
                   % (locks.plain(where), ", ".join(ways.NOT_MEANT), locks.plain(where)))
        locks.told(entry["name"])
    if re.search(r"\[[^\]]+\]", where):
        out.append("[..] in %s is one character out of those, as git reads it: a file with the brackets themselves in "
                   "its name is not taken." % locks.plain(where))
    if re.search(r"[*?\[]", where):
        out.append("Files whose name begins with a dot are %s." % ("covered" if ways.everywhere(where) else
                   "not covered: a * or ? in a path with folders does not take them"))
    out += [s for s in [lib.stale_ties().get(name)] if s]
    out += commit_note(rule, entry["reason"])
    head = "Added, and nothing is held by it yet" if why else "Added as a check"
    done = now_does(entry)
    out.append("%s: %s %s It reads only %s." % (head, entry["reason"], done, watched(entry)))
    # a connected call is shown refused only where the trial was one
    if not ways.is_form(entry) and "connected tools" not in open_ways \
            and not (str(entry.get("tool")).startswith("mcp__") and done.startswith("Refused")):
        open_ways += "\nLEFT OPEN too: connected tools: the trial did not show a connected call refused."
    out.append(open_ways)
    return out


def watched(entry):
    """What the check looks at, from the entry itself: the reason may say more than the check does."""
    import locks
    if entry.get("files"):
        return "the files that fit %s" % locks.plain(str(entry["files"]))
    tool = entry.get("tool") or "Bash"
    on = " while on branch %s" % entry["branch"] if entry.get("branch") else ""
    fit = str(entry.get("match") or "")
    return "%s%s%s" % ("commands" if tool == "Bash" else "%s calls" % tool,
                      " that fit the pattern %s" % (fit if len(fit) <= 80 else fit[:77] + "...") if fit else "", on)


def now_does(entry):
    """What the check just written does with its tried lines, asked of the guard as it is set now."""
    import locks
    had = locks.kept_records().get(entry["name"]) or {}
    got = locks.would(entry, None, "", had)
    part = locks.limit(entry)
    if got:
        if got != "block":
            return "It is noted in the log, not refused."
        # only the tried lines are known to be refused
        lines = [cell(x) for x in had.get("stop") or [] if isinstance(x, str)]
        lines = [x if len(x) <= 60 else x[:57] + "..." for x in lines]
        return "Refused from now on, as tried%s." % (": " + "; ".join(lines) if lines else " on made-up files")
    mode = guard.standing(entry)
    if mode == "off":
        return "The settings have it off, so nothing happens yet."
    if mode == "ask":
        return "It is asked about, not refused."
    none = "It is not shown that it refuses or notes anything: "
    if part:
        return none + part + "."
    if not had.get("stop") and "never" not in entry:
        return none + "no tried line is on record for it."
    if "files" not in entry and "keep" not in entry and not any(
            re.fullmatch(entry.get("tool") or "Bash", t) for t in locks.SHAPES) and not any(
            guard.as_call(x) for x in had.get("stop") or [] if isinstance(x, str)):
        return none + "its tool does not carry the tried line."
    return none + "its tried line is not refused as the settings stand."


def change(argv):
    flag = CHANGE if CHANGE in argv else TIE if TIE in argv else REMOVE
    value = one(argv, flag)
    entry = parsed(value) if flag == CHANGE else None
    name = entry["name"] if entry else value
    entries = existing()
    at = next((k for k, c in enumerate(entries) if c["name"] == name), None)
    if at is None:
        raise Refused("there is no check named %r. There are: %s" % (name, ", ".join(c["name"] for c in entries) or "none"))
    if entry and too_wide(entry):
        raise Refused(too_wide(entry))
    asked = bool(os.environ.get("CLAUDECODE")) and lib.mode("protect") == "block"
    if asked and not said_yes(flag, value):
        raise Refused("this changes a check, which is the person's. They are asked when the command stands on its own; "
                      "or they run it in their own terminal: %s" % behind.line("setup.py", flag, value))
    if flag == REMOVE:
        rid = entries[at].get("rule")
        write_checks(entries[:at] + entries[at + 1:])
        return ["Removed: check %s." % name] + (["The row %s stays in RULES.md; nothing checks it now." % rid] if rid else [])
    old, took = entries[at], []
    if flag == TIE:
        entry = stamp(dict(old), told=True)
    else:
        entry.setdefault("rule", old.get("rule"))      # the link to the row is kept unless another is named
        if not entry["rule"]:
            del entry["rule"]
        for k in ("words", "as"):
            entry.pop(k, None)
            if k in old:
                entry[k] = old[k]
        rows = lib.tied_rows(entry)
        moved = "words" in old and old["words"] != lib.words_print(rows)
        # only a change of what it acts on takes on new words, and only words it can be seen to act for
        if entry.get("rule") != old.get("rule") or (lib.check_print(entry) != lib.check_print(old)
                                                    and (moved or "words" not in old)):
            if not (moved and lib.named_no_folder(rows)):    # a reword with no folder cannot be seen: the person's
                stamp(entry, rows)
            if moved and entry.get("words") == lib.words_print(rows):
                took = ['The check now counts as holding "%s"; it says "%s". Read both.'
                        % (lib.mask(rows[0][1][1])[:200], lib.mask(entry["reason"])[:200])]
    if entry["mode"] == "block" and unseen(entry):
        raise Refused("Rulestop cannot judge %s: %s. The check is left as it was" % (entry["files"], unseen(entry)))
    write_checks(entries[:at] + [entry] + entries[at + 1:])
    counted_from_now(entry, bless=asked)     # only a question that named the rows covers their words as they read now
    import locks
    had = locks.kept_records().get(name)
    said = lib.stale_ties().get(name)
    head = "%s: check %s." % ("Tied" if flag == TIE else "Changed", name) + (
        "" if flag == TIE else " %s" % now_does(entry))
    return [head] + took + ([said] if said else []) + [
        "%s %s %s" % (i, locks.shown(w), "is held by it." if locks.would(entry, i, w, had) == "block" else
                      "is not shown to be refused by it.") for i, w in locks.tied(entry).items()]


def waiting():
    """The project's own commands that are not approved here."""
    found = [merge.command()]
    if "door" in packs.on():
        found.append(str(packs.settings("door").get("command") or "").strip())
    if "web-pages" in packs.on() and packs.settings("web-pages").get("site_folders"):
        found.append(str(packs.settings("web-pages").get("build") or "").strip())
    return [c for c in dict.fromkeys(found) if c and not lib.approved(c)]


def approve():
    commands = waiting()
    if os.environ.get("CLAUDECODE") and lib.mode("protect") == "block" and not said_yes(APPROVE, "\n".join(commands)):
        print("Nothing was approved: that is the person's. They are asked when the command stands on its own; "
              "or they run it in their own terminal: %s" % behind.line("setup.py", APPROVE))
        return 1
    for c in commands:
        lib.approve(c)
        print("Approved on this computer: %s" % c)
    if not commands:
        print("Nothing waits for approval.")
    return 0


def accept():
    if os.environ.get("CLAUDECODE") and lib.mode("protect") == "block" and not said_yes(ACCEPT, ""):
        print("Nothing was changed: accepting is the person's. They are asked when the command stands on its own; "
              "or they run it in their own terminal: %s" % behind.line("setup.py", ACCEPT))
        return 1
    lib.remember(accept=True)
    print("Accepted: the settings in .rulestop/ are in force as they are.")
    return 0


def main(argv):
    if not lib.is_set_up():
        print("Nothing was written: the checks are not set up here. Run setup.py first.")
        return 1
    try:
        with lib.locked("own-checks"):
            out = change(argv) if {CHANGE, REMOVE, TIE} & set(argv) else add(argv)
    except Refused as e:
        print("Nothing was %s: %s." % ("changed" if CHANGE in argv or REMOVE in argv else "written", str(e).rstrip(".")))
        return 1
    lib.remember()
    print("\n".join(out))
    return 0


# ---------- the person's yes ----------
def key(flag, value):
    """The entry as data: the hook's reading of the command turns a new line between two keys into a space."""
    with contextlib.suppress(ValueError):
        value = json.loads(value)
    return hashlib.sha256(json.dumps([flag, value], sort_keys=True).encode()).hexdigest()


def forget_yes():
    """A question stands for the one action it was asked about: the next action the hook sees ends it."""
    if os.path.isfile(lib.home("state", "person-yes.json")):
        with lib.State("person-yes") as st:
            st.clear()


def said_yes(flag, value):
    with lib.State("person-yes") as st:
        return time.time() - st.pop(key(flag, value), 0) <= YES_FOR


def wanted(d, ti, tool):
    """[(flag, value)] of each change or removal of a check that this shell command makes through setup.py."""
    cmd = str(ti.get("command") or "")
    flags = (CHANGE, REMOVE, TIE, ADD, BESIDE) + ALONE
    if tool != "Bash" or not any(f in cmd for f in flags + ("rules.py",)):
        return []
    try:
        found = list(shell.commands(cmd, d["cwd"]))
    except ValueError:
        set_at = re.search(r"""rules\.py["']?\s+set\s+["']?(D-\d+)["']?\s+(paused|one-off|done|superseded|withdrawn)\b""", cmd)
        return [(f, "") for f in flags if f in cmd and "setup.py" in cmd][:1] \
            or ([(RETIRE, "%s %s" % set_at.groups())] if set_at else [])
    out = []
    for verb, args, *_ in found:
        words = [verb] + args
        script_at = next((k for k, a in enumerate(words) if a.endswith("rules.py")), None)
        if verb not in shell.READERS and script_at is not None and "set" in words[script_at + 1:]:
            rest = words[words.index("set", script_at + 1) + 1:]
            rest = [a for k, a in enumerate(rest) if not a.startswith("--") and (k == 0 or rest[k - 1] != "--why")]
            if len(rest) > 1 and retiring_asks(rest[0], rest[1]):
                out.append((RETIRE, "%s %s" % (rest[0], rest[1])))
        if verb not in shell.READERS and any(a.endswith("setup.py") for a in [verb] + args):
            out += [(a, "\n".join(waiting()) if a == APPROVE else "" if a == ACCEPT else (args[k + 1:] or [""])[0])
                    for k, a in enumerate(args) if a in flags]
    adds = [f for f in out if f[0] == ADD]
    return [f for f in out if f[0] != ADD] + [f for f in adds if needs_yes(d, f[1], adds)]


def added_name(value):
    try:
        entry = json.loads(value)
        return str(entry["name"]), entry.get("mode", "watch")
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None, None


def needs_yes(d, value, adds):
    """A new check that refuses at once, or a second new check in one turn. One on watch is the agent's to add.
    The turn is the hook's "prompt_id"; where it is told none, the whole session counts as one: asked sooner."""
    name, mode = added_name(value)
    if mode not in ("watch", "off") or len(adds) > 1:
        return True
    try:
        held = json.loads(lib.read(lib.home("state", "turn-adds.json")) or "{}")
        had = held.get(str(d.get("session_id")), {})
        written = {c["name"] for c in guard.load_checks()}          # one that never ran is no add
        return had.get("turn") == d.get("prompt_id") and bool(set(had.get("names", [])) & written - {name})
    except Exception as e:          # never holds the agent
        lib.log("locks", "error", "%s: %s" % (type(e).__name__, e))
        return False


def note_adds(d, ti, tool):
    """Remember the checks this turn has been let add."""
    cmd = str(ti.get("command") or "")
    if tool != "Bash" or ADD not in cmd:
        return
    try:
        names = [added_name(a[k + 1])[0] for verb, a, *_ in shell.commands(cmd, d["cwd"]) if verb not in shell.READERS
                 for k, word in enumerate(a[:-1]) if word == ADD]
        if any(names):
            with lib.State("turn-adds") as st:
                session = str(d.get("session_id"))
                had = st.get(session, {})
                old = had.get("names", []) if had.get("turn") == d.get("prompt_id") else []
                st[session] = {"turn": d.get("prompt_id"), "names": list(dict.fromkeys(old + [n for n in names if n]))}
    except Exception as e:
        lib.log("locks", "error", "%s: %s" % (type(e).__name__, e))


def question(flag, value):
    """What the person is asked, in plain words."""
    if flag == RETIRE:
        rid, _, state = value.partition(" ")
        words = next((c[1] for i, c in lib.rules() if i == rid and len(c) > 1), "")
        return ('Rulestop asks you: the agent wants to set your rule %s to %s (it says: %s). It then no longer counts as '
                "live. Say yes only if you want that." % (rid or "(it cannot tell which)", state or "another state", lib.mask(words)[:200]))
    if flag == BESIDE:
        return ("Rulestop asks you: the agent wants to keep a new rule or check beside the older %s, on the same ground. "
                "Say yes only if both should stay." % value)
    if flag == TIE:
        return ('Rulestop asks you: the agent says your check "%s" still means what its rule now says. Say yes only if '
                "you have read both and they agree." % value)
    if flag == APPROVE:
        return ("Rulestop asks you: the agent wants to let these commands of this project run on your computer: %s. "
                "Say yes only if you know what they do." % (", ".join("`%s`" % c for c in waiting()) or "none"))
    if flag == ACCEPT:
        gone = [w for name in lib.CHOICES for w in (lib.withheld(name) or ([],))[0]]
        return ("Rulestop asks you: the agent wants to accept what a pull or a branch change took away: %s. After that "
                "it is no longer checked. Say yes only if you want it gone." % (", ".join(gone) or "nothing"))
    if flag == ADD:
        try:
            new = json.loads(value)
            return ('Rulestop asks you: the agent wants to add a check "%s" (%s; it says: %s). Say yes only if you want '
                    "that." % (new["name"], "it refuses at once" if new.get("mode") == "block" else "noted only, one "
                               "more in this turn", new["reason"]))
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return "Rulestop asks you: the agent wants to add a check that cannot be shown here. Say yes only if you want that."
    try:
        entries = guard.load_checks()
        new = json.loads(value) if flag == CHANGE else None
        name = new["name"] if new else value
        old = next(c for c in entries if c["name"] == name)
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration, re.error):
        return "Rulestop asks you: the agent wants to change your checks (%s). Say yes only if you want that." % flag
    if flag == REMOVE:
        return ('Rulestop asks you: the agent wants to remove your check "%s" (it says: %s). After that nothing refuses '
                "it. Say yes only if you want it gone." % (name, old["reason"]))
    takes = ""
    if new is not None:
        new.setdefault("rule", old.get("rule"))
        for k in ("words", "as"):
            new.pop(k, None)
            if k in old:
                new[k] = old[k]
        rows = lib.tied_rows(dict(new, name=name))
        if rows and old.get("words") != lib.words_print(rows) and lib.check_print(new) != lib.check_print(old):
            takes = ' After a yes the check can count as holding the rule as it now reads: "%s".' \
                % lib.mask(rows[0][1][1])[:200]
    changed = ", ".join('"%s": %s -> %s' % (k, json.dumps(old.get(k)), json.dumps(new.get(k)))
                        for k in dict.fromkeys(list(old) + list(new)) if old.get(k) != new.get(k))
    import locks
    tied = ", ".join("%s %s" % (i, locks.shown(w)) for i, w in locks.tied(new).items())
    also = " Your yes also takes it as tried for these rules as they read now: %s." % tied if tied else ""
    return ('Rulestop asks you: the agent wants to change your check "%s": %s.%s%s Say yes only if you want that.'
            % (name, changed or "nothing", takes, also))
# rulestop: whole
