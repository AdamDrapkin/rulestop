#!/usr/bin/env python3
"""Start a project, in the folder you are in. It never changes or removes a file that is there.
  start.py                 look at the folder and print the questions; nothing is written
  start.py --what W --for F --never N [--never N2] --proof P --cost C
                           answer all five; "decide" for any one means "decide for me"
  start.py --answers FILE  the same from a JSON file: what, for, never (text or list), proof, cost
  --decide                 decide every question you did not answer"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import behind, handover, lib, organize, packs, setup  # noqa: E402

QUESTIONS = (("what", "What are you making?"), ("for", "For whom?"), ("never", "What must never happen?"),
             ("proof", "How do you know it works?"), ("cost", "What may it cost?"))
DONE = "start.json"


def script(name):
    return os.path.join(lib.PLUGIN, "scripts", name).replace("\\", "/")


def as_setup_wrote(rel):
    """setup's rules file with nothing of the person's in it yet."""
    return rel == "RULES.md" and lib.read(os.path.join(lib.project(), rel)) == lib.read(os.path.join(lib.PLUGIN, "templates", rel))


def material():
    """The person's own files: what start makes itself is left out on a second run."""
    # setup's rules file, still as setup wrote it, is not the person's: the README sets up first and starts after
    return [f for f in organize.walk(500) if not f.startswith(".claude/") and not as_setup_wrote(f)]


def ask():
    found = material()
    if found:
        print("This folder has material (%d file%s%s)." % (len(found), "s" * (len(found) != 1), " or more" * (len(found) >= 500)))
        print("Put what is there in order first; the organiser changes nothing without your yes:\n"
              '  python3 "%s" look\n  (then plan and apply: the organize skill)' % script("organize.py"))
        print("After that, answer the questions: start adds only what is still missing.")
    else:
        print("This folder is empty: nothing is here yet.")
    print("\nFive questions. Each may be answered \"decide for me\" (write: decide).")
    for key, question in QUESTIONS:
        print("  --%s   %s" % (key, question))
    print('\nAll at once:\n  python3 "%s" --what "..." --for "..." --never "..." --proof "..." --cost "..."'
          % script("start.py"))
    print("(--never may be given more than once. --decide answers the rest for you.)")


def answers(argv):
    """({key: text or list}, "") or (None, what is wrong)."""
    out, never, decide, k = {}, [], False, 0
    names = [key for key, _ in QUESTIONS]
    while k < len(argv):
        word, value = argv[k], argv[k + 1] if k + 1 < len(argv) else None
        if word == "--decide":
            decide, k = True, k + 1
            continue
        if word[2:] not in names + ["answers"] or not word.startswith("--") or value is None or value in ["--" + n for n in names + ["answers", "decide"]]:
            return None, "%r is not an option of start.py, or has no value" % word
        if word == "--answers":
            try:
                given = json.loads(lib.read(value))
                if not isinstance(given, dict):
                    raise ValueError
                unknown = [key for key in given if key not in names]
                if unknown:
                    return None, ('%s holds "%s", which is none of the five questions (%s)'
                                  % (value, unknown[0], ", ".join(names)))
                for key in names:
                    if key in given:
                        if key == "never":
                            never += given[key] if isinstance(given[key], list) else [given[key]]
                        else:
                            out[key] = given[key]
            except (ValueError, TypeError):
                return None, "%s could not be read as a JSON object" % value
        elif word == "--never":
            never.append(value)
        else:
            out[word[2:]] = value
        k += 2
    clean = lambda v: " ".join(str(v).split())
    out = {key: clean(v) for key, v in out.items() if clean(v)}
    if never:
        out["never"] = [clean(n) for n in never if clean(n)]
    missing = [key for key in names if key not in out]
    if missing and not decide:
        return None, "these questions have no answer: %s. Answer each, or add --decide" % ", ".join("--" + m for m in missing)
    for key in names:
        given = out.get(key)
        first = (given[0] if isinstance(given, list) and given else given) or ""
        if not first or first.lower().rstrip(".") in ("decide", "decide for me"):
            out[key] = None              # decided for the person, and said so wherever it is written
    return out, ""


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    print("Folder: " + lib.project())
    if organize.forbidden(lib.project()):
        print("Nothing was done: start does not run in your home folder, the top of the disk or an agent's own folder.")
        return 1
    if not argv and os.path.isfile(lib.home(DONE)):
        return again()
    if not argv:
        ask()
        return 0
    sys.stdout.reconfigure(line_buffering=True)
    given, wrong = answers(argv)
    if wrong:
        print("Nothing was written: %s.\n\n%s" % (wrong, __doc__))
        return 2
    return run(given)


DELETES = r"\b(delet\w+|remov\w+|lose[sn]?|losing|lost|wipe\w*|overwrit\w+|thrown? (away|out))\b"
# a change as a thing done, not as a thing: "my changes" and "the change log" are no rule against changing
EDITS = (r"(?<!\bmy )(?<!\bthe )(?<!\ba )(?<!\bour )(?<!\byour )(?<!\bany )(?<!\bof )(?<!\blose )(?<!\buncommitted )"
         r"\b(edit\w*|chang\w+|touch\w*|rewrit\w+|rewrote|modif\w+|alter\w*)\b(?! ?(?:log|request|order|folder|director|histor))")
REWRITES = r"\b(rewrit\w+|rewrote)\b"
OVERWRITES = r"\b(overwrit\w+|written over|shorten\w*)\b"
ROWS = r"\b(rows?|lines?|entry|entries)\b"
SEALED = r"\b(signed|sent|final|executed|agreed|filed)\b"
# "an allergy line", "allergy lines": the rule is about such lines, not about the whole file
A_LINE = r"(?i)\b([a-z][a-z-]{2,}) (?:line|entry|entries|note)s?\b"
# only a sentence about the act itself: "never send a wrong price" must not stop every message
UNASKED = (r"\bwithout (asking|me\b|my (yes|ok|approval|permission|say)|a yes|approval|permission|being asked)"
           r"|\b(unless|before|until) i(?:'ve| have)? (say|said|ask|approve|agree|tell|told|confirm)")
WHOM = r"(a |any |the |my |our )?(customers?|clients?|people)|anyone|anybody|someone"
BARE = (r"^(never |do not |don't |no )?(%%s)( any| anything)?( (emails?|messages?|money|%s))?"
        r"( to (%s))?\.?$" % (WHOM, WHOM))
# a connected tool whose name says send, reply or forward, in any spelling. One that starts by reading or
# drafting passes, unless it goes on: "find_and_send". "send_draft" does not pass, a draft of a reply does.
# "and" and "then" count as words of their own, not as letters inside "brand" or "command".
SENDS = (r"mcp__(?:(?!__).)+__(?:(?:[A-Za-z0-9_.-]*(?:(?<=[_.-])|(?<=[A-Za-z0-9])(?=[AT][a-z])|(?<=[a-z0-9])(?=[AT])))?"
         r"(?i:and|then)(?:[_.-]|(?=[A-Z]))(?i:send|reply|forward)(?![a-z])[A-Za-z0-9_.-]*|"
         r"(?!(?:(?!(?i:send))[A-Za-z0-9]+[_-]){0,2}?(?i:get|list|search|read|fetch|find|draft)(?![a-z]))"
         r"(?:[A-Za-z0-9_.-]*?(?:[_.-]|(?<=[a-z0-9])(?=[A-Z])))??"
         r"(?:(?i:send(?:s|e?mail|message|sms|text)?)(?![a-z])"
         r"|(?i:reply|forward)s?(?![a-z])(?![A-Za-z0-9_-]*(?i:draft)))"
         r"[A-Za-z0-9_.-]*)")
ASKS = ("Where your tool can put the question you are asked yes or no first; elsewhere it is refused, a yes typed in "
        "the chat does not open it, and you do it yourself.")
NO_YES = "It cannot hear your yes: you do it yourself."
ASKED_FIX = ("No question could be put to the person here, and a yes typed in the chat does not open this. Leave it: "
             "the person does it themselves.")
NEVER_FIX = "Leave it. A yes typed in the chat does not open this: tell the person, who does it themselves."
DECIDED = ["Delete or overwrite work without keeping a copy", "Send, publish or spend without a yes"]
FIRST = os.path.join("tickets", "01-first-step.md").replace("\\", "/")


# the agent's own settings, however they are said: the files meant are in .claude/, never CLAUDE.md
# "the project folder" names no folder of theirs
NO_NAME = ("a an any the this that my our your his her its their whole every each same project current home work working root main top "
           "file files folder in of").split()
SETTINGS = r"(\.claude|\bclaude( code)?('s)?)( folder)?('s)?[ /]settings(\.local)?(\.json)?( files?)?"


def named(text, lose=False):
    """The files and folders the sentence names: a path that is there, "the orders folder" (there or not yet), and
    the top files and folders by name. For a delete, "a quote" also names the folder quotes."""
    out = []

    def path(m):
        # a path that is not there counts when it starts in a folder that is: the folder itself is not meant
        if not os.path.exists(os.path.join(lib.project(), m.group(0))) and not os.path.isdir(
                os.path.join(lib.project(), m.group(0).split("/")[0])):
            return m.group(0)
        out.append(m.group(0).rstrip("/"))
        return " "

    def folder(m):
        word = m.group(1).lower()
        if word not in NO_NAME:
            same = (word, word + "s") if lose else (word,)
            out.append(next((n for w in same for n in os.listdir(lib.project()) if n.lower() == w), m.group(1)))
        return " "
    low = re.sub(r"(?<![\w./:-])[\w-]+(?:/[\w.-]*\w)+/?", path, text)
    low = re.sub(r"(?i)(?<![\w./'’-])([\w-]+)(?:/(?!\w)| (?:folder|directory)\b)", folder, low).lower()
    for name in sorted(os.listdir(lib.project())):
        stem = os.path.splitext(name)[0].lower()
        one = "?" if lose and len(stem) >= 4 and stem.endswith("s") else ""
        if not name.startswith(".") and len(stem) >= 3 and re.search(r"\b%s%s\b" % (re.escape(stem), one), low):
            out.append(name)
    return list(dict.fromkeys(out))


def line_word(text):
    """The word that marks the lines a rule is about ("allerg" for "an allergy line"), or ""."""
    for m in re.finditer(A_LINE, text):
        word = m.group(1).lower()
        if word not in NO_NAME + ["one", "first", "last", "next", "new", "old", "single", "such", "added"]:
            return word[:-1] if len(word) > 4 and word[-1] in "ys" else word
    return ""


def state_folders(text):
    """"a signed contract", with contracts/signed there: the folder of the ones in that state."""
    words, out = re.findall(r"[a-z]+", text.lower()), []
    for a, b in zip(words, words[1:]):
        if a in NO_NAME:
            continue
        for rel in (b + "s/" + a, b + "/" + a, a + "/" + b + "s", a + "-" + b + "s", a + "_" + b + "s"):
            if os.path.isdir(os.path.join(lib.project(), rel)) and rel not in out:
                out.append(rel)
    return out


def weaker(name, what):
    """None when the pack will stop once start is done, else the sentence that says it does not stop `what`.
    A pack the person turned off or set to warn stays so."""
    theirs = packs.chosen().get(name)
    held = (lib.config().get("groups") or {}).get(name)
    if theirs is None:      # start switches it on: to stop, as it is named here
        now = lib.mode(name, held or "block")
    else:
        now = packs.mode(name) if theirs.get("on") else "off"
    if now == "block":
        return None
    said = "The %s pack %s, so it does not stop: %s." % (name, "only warns" if now == "watch" else "is off", what)
    if theirs is not None and not theirs.get("on"):
        said += " To switch it on, run this: `%s`." % behind.line("setup.py", "--pack", name, "--mode", "stop")
    if held in ("off", "watch"):      # the command does not change this file, and this file wins
        said += (' In .rulestop/enforcement.json, under "groups", change "%s": "%s" to "block", in your own editor.'
                 % (name, held))
    return said


def safety(what, short=""):
    return weaker("safety", what) or "The safety pack stops%s %s." % (short, what)


def hold(text):
    """What can hold one "never": (check entries, packs to set to stop, the plain sentence)."""
    low, entries, stops, says = text.lower(), [], [], []
    unasked = re.search(UNASKED, low)
    act = lambda words: re.search(r"\b(%s)\b" % words, low) and (unasked or re.search(BARE % words, low))
    # "unless I ask" is not never: you are asked first. A plain never stays a refusal, and says a yes does not open it
    def held(fix_never, **entry):
        return dict(why, **entry, **({"ask": True, "fix": ASKED_FIX} if unasked else {"fix": fix_never}))
    why = {"reason": "You said: " + text, "fix": "Leave it, and ask the person.", "mode": "block"}
    lose, change = re.search(DELETES, low), re.search(EDITS, low)
    if lose or change:
        names = [".claude/settings*.json"] if re.search(SETTINGS, low) else []
        word, listed = line_word(text), bool(re.search(ROWS, low))
        theirs = state_folders(text) or named(re.sub("(?i)" + SETTINGS, " ", text), bool(lose or word))
        # a word before "folder" may be no name at all ("the old folder"): then the general stop must stay
        absent = [n for n in theirs if not os.path.exists(os.path.join(lib.project(), n))]
        how = " by the agent's file tools and by plain shell commands we know; a script, or a way we do not know, is not seen."
        for name in names + theirs:
            # "an attendance line" of attendance.csv is every line of it, not the lines holding that word
            if word and name in theirs and word not in os.path.basename(name).lower():
                entries.append(dict(why, files=name, keep="(?i)" + word))
                says.append('A check stops any line holding "%s" in %s being removed or altered,%s The rest of a file may '
                            "change, and a line that says it another way is not held." % (word, name, how.rstrip(".") + "."))
                continue
            # "never rewritten", or a rule about lines: a new line is no change. A signed or sent one takes none
            # "overwrite" and "shorten" are about what is already written: adding a line is neither
            adds = not change and re.search(OVERWRITES, low)
            if (adds or change and (re.search(REWRITES, low) or re.search(ROWS, low))) and not re.search(SEALED, low):
                entries.append(dict(why, files=name, never="rewrite"))
                says.append("A check stops a line of %s being changed or removed, and %s being removed, %s A new line "
                            "may be added." % (name, name, how.strip()))
                continue
            # "never changed or removed" needs the check that holds both
            entries.append(dict(why, files=name, never="edit" if change else "delete"))
            if listed and not change and name in theirs:
                entries[-1].update(rows=True, fix="Keep every row; change or add rows with your edit tool.")
                says.append("A check stops a row (line) of %s being removed, and %s being removed or emptied, %s A row "
                            "may be added and a field of one changed; a command that writes over the file is stopped."
                            % (name, name, how.strip()))
                continue
            says.append("A check stops %s %s%s" % ("changing or removing" if change else "removing or emptying", name, how))
        if absent:
            says.append("There is no %s here yet; the check holds once there is." % " or ".join(absent))
        if lose and (absent or not entries):
            stops.append("safety")
            says.append(safety("deleting outside the project, wiping uncommitted work, force pushes", ":") + (
                        "" if entries else " A delete inside the project is not stopped; name the folder to have it checked."))
    if act("send|sending|email|e-mail|message|text|contact|contacting"):
        entries.append(held(NEVER_FIX, tool=SENDS, match="(?s)"))
        says.append("A check stops every connected tool whose name says send, reply or forward as a word of its own. "
                    "Let through: a name that begins with the word get, list, search, read, fetch, find or draft, or has one "
                    "as its second or third word where the words are parted by _ or - and none before it begins with send; "
                    "also a reply or forward with draft later in its name; not when \"and\" or \"then\" stands right before "
                    "send, reply or forward. %s Mail sent by a script is not seen." % (ASKS if unasked else NO_YES))
    if act("push|pushing"):
        entries.append(held(NEVER_FIX, match=r"(^|[;&|\n]\s*)(sudo\s+)?git\s+push(?=\s|$)"))
        says.append("A check stops git push typed as a command. %s A push from a script is not seen."
                    % (ASKS if unasked else NO_YES))
    if act("spend|spending|buy|buying|pay|paying|purchase"):
        stops.append("money")
        says.append((weaker("money", "a helper agent, claude -p or claude --print with no approved line") or
                     "With no approved line, the money pack stops a helper agent, claude -p or claude --print, and a "
                     "connected tool whose name starts with generate_, buy_, purchase, checkout, create_checkout or "
                     "create_order.") + " Other ways of paying are not seen.")
    if re.search(r"force.?push|uncommitted|\b(passwords?|secrets?|api keys?|tokens?|credentials?)\b", low):
        stops.append("safety")
        says.append(safety("keys put into files or commits, and force pushes", "") + " It knows keys by their "
                    "shape and misses some.")
    if not says:
        says.append("No check can hold this one: it stays a written rule your agent reads.")
    return entries, stops, " ".join(says)


def decided():
    """The nevers start chose: what each needs from a pack, and what holds it. The first is a promise of ours, so the
    Safety pack stops for it, unless the person chose otherwise before. Nothing holds the second."""
    kept = weaker("safety", "deleting outside the project, wiping uncommitted work, force pushes")
    said = kept or ("The safety pack stops deleting outside the project, wiping uncommitted work, force pushes. Inside "
                    "the project it only stops throwing away changes git has not committed; a new file can be deleted "
                    "and a file written over, and no copy is made.")
    holder = "safety pack" + (" (off)" if "The safety pack is off" in said else "")
    lines = ["- %s:\n  %s" % (DECIDED[0], said),
             "- %s:\n  Not held: nothing waits for your yes here. A push or a deploy needs only a reason the agent "
             "writes itself." % DECIDED[1]]
    return ["safety"], {DECIDED[0]: holder}, lines


def marks():
    """What stands behind each line start chose, written beside it in the files the person reads again."""
    off = weaker("safety", "deleting outside the project, wiping uncommitted work, force pushes")
    return ["decided for you; " + ("no check stops it now, it is asked of the agent" if off else
                                   "a check holds part of this, the rest is asked of the agent"),
            "decided for you; no check holds this, it is asked of the agent"]


def decisions_place():
    """Their file or folder of decisions, or None."""
    for folder in ("", "docs"):
        top = os.path.join(lib.project(), folder)
        for name in sorted(os.listdir(top) if os.path.isdir(top) else []):
            path, rel = os.path.join(top, name), (folder + "/" if folder else "") + name
            if (os.path.isfile(path) and re.match(r"(?i)decisions?([-_ ]?log)?\.(md|txt)$", name)
                    or os.path.isdir(path) and re.match(r"(?i)(adrs?|decisions)$", name)):
                return rel
    return None


def theirs(pattern, first=()):
    """The file of this kind the project has, under whichever name, at the top or in docs/; else None. The names in
    `first` are looked for before the pattern."""
    found = []
    for folder in ("", "docs"):
        top = os.path.join(lib.project(), folder)
        for name in sorted(os.listdir(top) if os.path.isdir(top) else []):
            if os.path.isfile(os.path.join(top, name)):
                found.append((name.lower(), (folder + "/" if folder else "") + name))
    for wanted in first:
        for name, rel in found:
            if rel.lower() == wanted.lower():
                return rel
    return next((rel for name, rel in found if re.fullmatch(pattern, name)), None)


def notes():
    """{kind: (the file's name here, theirs or ours)}."""
    return {"rules": theirs(r"(house[-_ ]?)?(rules|conventions|guidelines)\.(md|txt)", ("RULES.md",)) or "RULES.md",
            "next": theirs(r"(next([-_ ]?steps?)?|todo)\.(md|txt)", ("NEXT.md",)) or "NEXT.md",
            "log": theirs(r"(progress|worklog|status|journal|devlog)\.(md|txt)", ("PROGRESS.md", "WORKLOG.md"))
                   or theirs(r"changelog\.md") or ("docs/log.md" if organize.present("docs/log.md") else "PROGRESS.md"),
            "handover": theirs(r"hand[-_ ]?(off|over)\.(md|txt)", ("HANDOFF.md", "HANDOVER.md")) or "HANDOVER.md"}


def when(decisions, at):
    """What the agent is told about the five files that keep the project's notes."""
    return ["", "## The five notes, and when to write in each",
            "- %s: when they give a rule that holds from now on: a new %s, in their words."
            % (at["rules"], "row" if at["rules"] == "RULES.md" else "line"),
            "- %s: as soon as something is decided: date, what, who said it, why. Small talk is no decision." % decisions,
            "- %s: when a piece of work is done: one line." % at["log"],
            "- %s: before you stop: the one next step." % at["next"],
            "- %s: when you stop with work half done, or hand it on: where it stands." % at["handover"]]


def put(rel, text):
    """A new file only: what is there is never changed."""
    path = os.path.join(lib.project(), *rel.split("/"))
    if organize.present(rel):
        print("kept    " + rel)
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lib.write_whole(path, text)
    print("created " + rel)
    return True


DECIDING = ("decisions_said_back", "decisions_even_on_warn")


def decision_settings():
    """A project set up by an earlier version lacks these two, so a decision nobody wrote down is not asked for.
    Only what is missing is written, into the file as it is. A pack that is off gets nothing. The line to print."""
    path = lib.home("packs.json")
    if not os.path.isfile(path) or "handover" not in packs.on() or packs.mode("handover") == "off":
        return ""
    try:
        with lib.locked("packs"):
            d = lib.strict_json(path)         # not packs.chosen: writing that back would drop what it cannot use
            if not isinstance(d, dict) or not isinstance(d.get("handover", {}), dict):
                return "Left alone: .rulestop/packs.json cannot be read as settings. Mend it, then run start again."
            entry = d.get("handover")
            # only an entry start wrote, which holds all three: a pack the person switched on stays as they left it
            ours = entry and entry.get("give_at_start") is True and entry.get("notes_file") and entry.get("handover_file")
            missing = [k for k in DECIDING if k not in entry] if ours else []
            if not missing:
                return ""
            entry.update(dict.fromkeys(missing, True))
            lib.write_whole(path, json.dumps(d, indent=2) + "\n")
    except ValueError:
        return ""                             # not JSON: setup.unreadable names it
    except OSError as e:
        return lib.not_written(e)
    lib.remember()
    said = "Added to .rulestop/packs.json, under handover: %s." % ", ".join(missing)
    if all(entry.get(k) is True for k in DECIDING):
        said += " In Claude Code, a decision you type that no file holds is now asked for once."
        if not decisions_place():
            said += " That needs a decisions file, and this project has none: make DECISIONS.md."
    return said


def switch_packs(given, stops, at, ours=False):
    words = " ".join(str(v) for v in given.values() if v).lower()
    want = ["safety", "handover", "honest-reports", "money", "door", "tickets", "slips"]
    if re.search(r"\b(e-?mails?|messages?|newsletters?|outreach|send\w*|sms)\b", words):
        want.append("outreach")
    if re.search(r"\b(web ?sites?|web ?pages?|pages?|site|landing|html|blog)\b", words):
        want.append("web-pages")
    before = packs.chosen()
    for name in want:
        if name in packs.names() and name not in before:      # a choice of theirs is left as it is
            if name == "handover":      # in one write, so that a run cut off here never leaves it half set up
                packs.keep(name, **dict(packs.meta(name).get("settings") or {}, on=True, mode="watch",
                                        notes_file=at["next"], give_at_start=True, handover_file=at["handover"],
                                        decisions_said_back=True, decisions_even_on_warn=True,
                                        kept_current=[at["log"], at["next"]], kept_even_on_warn=True))
            else:
                packs.switch(name, value=True, how="stop" if name in stops else "warn")
    added = decision_settings() if "handover" in before else ""
    if added:
        print("\n" + added)
    if "web-pages" in want and "web-pages" in packs.on() and not packs.settings("web-pages").get("facts"):
        print("\nA website: make a fact sheet before any design, from every message, attachment, picture in an e-mail "
              "signature and form. One line a fact: the fact | who said it | when | confirmed or open. Then, in "
              '.rulestop/packs.json under web-pages, name it under "facts" and add "also": ["open"].')
    print("\nPacks (they warn unless one says it stops):" if ours else
          "\nPacks (they warn; they stop only where you said never):")
    for name in packs.on():
        print("  %s: %s" % (name, {"block": "stops", "watch": "warns", "off": "off"}[packs.mode(name)]))


def money(cost):
    """A line with the limit from the cost answer. It counts nothing until the person approves it.
    False when the line was asked for and could not be made."""
    low = (cost or "").lower()
    m = re.search(r"(\$\s*)?(\d[\d,]*(?:\.\d+)?)\s*([km]\b)?\s*(tokens?|dollars?|usd)?", low)
    kind = m and ("tokens" if (m.group(4) or "").startswith("token") else "dollars" if m.group(1) or m.group(4) else None)
    number = m and float(m.group(2).replace(",", "")) * {"k": 1000, "m": 1000000}.get(m.group(3), 1)
    if not kind or not number or (kind == "tokens" and number < 1):
        print("\nMoney: no limit was asked for, as the answer names no sum in dollars or tokens. It is written as said.")
        return True
    if "this project: " in lib.read(lib.home("budget.json")):
        return True
    days = 1 if "a day" in low else 7 if "week" in low else 30
    until = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
    print("\nMoney: a line for %d days (%s)." % (days, "from your words" if re.search("day|week|month", low) else "assumed"))
    sys.stdout.flush()
    return not subprocess.run([sys.executable, script("budget.py"), "ask", "--for", "this project: " + cost, "--" + kind,
                               str(int(number)) if kind == "tokens" else str(number), "--until", until],
                              cwd=lib.project()).returncode


def untouched():
    """True when RULES.md is still the empty one set-up writes: no row of anyone's is in it."""
    path = os.path.join(lib.project(), "RULES.md")
    return os.path.isfile(path) and lib.read(path) == lib.read(os.path.join(lib.PLUGIN, "templates", "RULES.md"))


def rows(nevers, holders, fresh, at, ours=False):
    text = lib.read(os.path.join(lib.project(), "RULES.md"))
    top = max([int(n) for n in re.findall(r"(?m)^\s*\|\s*D-(\d+)", text)] or [0])
    origin = "decided for you" if ours else "yours"
    out = ["| D-%03d | %s | all | %s | your answer to start | not recorded | %s |"
           % (top + k, n.replace("|", "\\|"), origin, holders.get(n, "none yet")) for k, n in enumerate(nevers, 1)]
    if fresh:
        lib.write_whole(os.path.join(lib.project(), "RULES.md"), text.rstrip("\n") + "\n" + "".join(r + "\n" for r in out))
    elif [r for r, n in zip(out, nevers) if "| %s |" % n.replace("|", "\\|") not in text]:     # not there from an earlier run
        out = [r for r, n in zip(out, nevers) if "| %s |" % n.replace("|", "\\|") not in text]
        print("\nYour %s was left as it is. These rows are not in it; add them if you want them:" % at)
        print("\n".join(out))


def add_checks(entries):
    path = lib.home("checks.json")
    try:
        now = lib.strict_json(path) if os.path.isfile(path) else []
        names = {c.get("name") for c in now}
    except (ValueError, AttributeError, TypeError):
        print(".rulestop/checks.json could not be read, so no check of yours was added to it.")
        return
    new = [e for e in entries if e["name"] not in names]
    if new and now:
        lib.write_whole(path + ".before-start", lib.read(path))
    if new:
        lib.write_whole(path, json.dumps(now + new, indent=2) + "\n")


def there():
    """The files start makes that are there now, in the order it makes them."""
    at = notes()
    out = [at["rules"], ".rulestop/enforcement.json", "CLAUDE.md", "AGENTS.md", FIRST, at["next"], at["log"],
           at["handover"], "DECISIONS.md", ".rulestop/start.json"]
    if decisions_place() not in (None, "DECISIONS.md"):
        out.remove("DECISIONS.md")
    return out, {rel for rel in out if os.path.lexists(os.path.join(lib.project(), *rel.split("/")))}


def stopped(said, before):
    """A write failed: what failed, what this run wrote, what is missing, and how to finish."""
    names, now = there()
    print(said)
    print("Written by this run: %s." % (", ".join(n for n in names if n in now - before) or "nothing"))
    print("Not written: %s." % (", ".join(n for n in names if n not in now) or "none of the main files; a later step was"))
    print("Run start again with the same answers to finish. What is there is kept; rows for RULES.md are then "
          "printed for you to add, if it is there by now.")
    return 1


def run(given):
    before = there()[1]
    try:                                    # the one place: whatever could not be written is said here
        return build(given, before)
    except OSError as e:
        if not e.filename:
            raise
        return stopped(lib.not_written(e), before)


def build(given, before):
    if os.path.isfile(lib.home(DONE)):
        return again()
    tickets_at = os.path.join(lib.project(), "tickets")
    if os.path.lexists(tickets_at) and not (os.path.isdir(tickets_at) and os.path.realpath(tickets_at)
                                            .startswith(os.path.realpath(lib.project()) + os.sep)):
        print('Nothing was made: "tickets" is a file, or a link leading out of this folder, and start keeps the first '
              "task there. Rename or move it, then run start again.")
        return 1
    full = bool(material())
    at = notes()
    mine = {rel: organize.present(rel) for rel in ("CLAUDE.md", "AGENTS.md", at["rules"], at["next"])}
    blank = untouched()
    if as_setup_wrote("RULES.md"):
        mine["RULES.md"] = False
    tickets = os.path.isdir(os.path.join(lib.project(), "tickets")) and any(
        re.match(r"\d+-.*\.md$", n) for n in os.listdir(os.path.join(lib.project(), "tickets")))
    tickets = tickets or any("/issues/" in f for f in organize.walk(2000) if f.startswith(".scratch/"))
    elsewhere = ["--no-rules"] * (at["rules"].lower() != "rules.md" or (mine[at["rules"]] and at["rules"] != "RULES.md"))
    r = subprocess.run([sys.executable, script("setup.py"), "--no-look"] + elsewhere, cwd=lib.project(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        said = (r.stdout + r.stderr).strip()
        if "was not written" in said:
            return stopped(said, before)
        print(said)
        return 1
    print("\n".join(l for l in r.stdout.split("\n") if l.startswith(("created", "kept"))))

    said = given.get("never")
    nevers = said or DECIDED
    entries, stops, holders, lines = [], [], {}, []
    for k, text in enumerate(said or [], 1):
        found, stop, sentence = hold(text)
        for j, entry in enumerate(found):
            entries.append(dict(entry, name="start-never-%d%s" % (k, "abcdefgh"[j % 8] if j else "")))
        stops += stop
        names = [e["name"] for e in entries if e["reason"] == "You said: " + text] + [
            "%s pack" % s + (" (off)" if "The %s pack is off" % s in sentence else "") for s in stop]
        holders[text] = ", ".join(names) or "none yet"
        lines.append("- %s:\n  %s" % (text, sentence))
    if not said:
        stops, holders, lines = decided()

    what, whom = given.get("what"), given.get("for")
    proof, cost = given.get("proof"), given.get("cost")
    log, next_at = at["log"], at["next"]
    value = lambda v, default: v if v else default + " (decided for you)"
    # a file their done test names and nobody has made yet is not named as the test; their words are kept below
    gone = any(not os.path.exists(os.path.join(lib.project(), os.path.expanduser(n)))
               for n in organize.FILE_NAME.findall(proof or ""))
    test = "the check you named at start passes (its file is not there yet: write it first)" if gone else proof
    today = datetime.date.today().isoformat()
    # decisions are kept in a file of their own: the instruction files are read at every start and stay short
    theirs_at = decisions_place()
    decisions_at = theirs_at or "DECISIONS.md"
    told = [t % v for t, v in (("making %s", what), ("for %s", whom), ("done means %s", proof), ("may cost %s", cost),
                               ("never: %s", "; ".join(said or []))) if v]
    entry = "- %s: %s. Reason: not given." % (today, "Set at start, your answers: " + "; ".join(told) + ". Said by: you, at start"
                                              if told else "Started with no answers of yours; the rest was decided for you")
    listed = ["- " + n for n in nevers] if said else ["- %s (%s)" % pair for pair in zip(nevers, marks())]
    about = "\n".join([
        "## What this is",
        "- Making: " + (what or "Not said yet. The first task is to write it down."),
        "- For: " + value(whom, "the person who runs this project"),
        "- Done means: " + value(test, "it is tried once and the person sees the result"),
        "- May cost: " + value(cost, "nothing beyond what is already paid; ask before any paid action"),
        "", "## Never"] + listed + [
        "", "## Every session",
        "1. Read %s, then the ticket it names in tickets/." % next_at,
        "2. One ticket at a time: Status claimed when you start it, resolved once its Proof says what showed it works.",
        "3. Before you stop: add a line to %s and put the one next step in %s." % (log, next_at),
        "4. Keys, passwords and customer data stay out of every file and log."]
        + when(decisions_at, at) + [""])
    head = "# %s\n\n" % (what or "This project")
    print("")
    put("CLAUDE.md", head + ("@AGENTS.md\n\n" if mine["AGENTS.md"] else "") + about)
    put("AGENTS.md", head + ("Read CLAUDE.md first, then %s.\n\n" % next_at if mine["CLAUDE.md"] else "") + about)

    if not what:
        title = "Write down what this project is, for whom, and how you will know it works."
    elif full:
        title = "Read what is already here and write in ten lines what exists toward %s and what is missing." % what
    else:
        # their words in quotation marks, as written: fitted into a sentence, a capital or a full stop reads wrong
        title = 'Make the first small piece of this: "%s". %s' % (what.rstrip(". "), 'It is checked this way: "%s".' % test.rstrip(". ") if test else "It is done when you see it work.")
    step = "Take the next open ticket in your tickets." if tickets else "Do %s: %s" % (FIRST, title)
    if not tickets:
        put(FIRST, "Status: open\nOwner:\nSkill:\nLimit: one session; if not done by then, stop and say where you are\n"
                   "Blocked by:\nWaiting for:%s\n\n## Goal\n%s\n\n## Files\nCLAUDE.md, %s, %s\n\n"
                   "## Done looks like\n%s\n\n## May not\n%s\n\n## Thought through\nWritten from the answers to start "
                   "on %s; not thought through further.\n\n## Proof\n<!-- what showed it works: what was run or looked at, and what it said -->\n"
                   % ("" if what else " person", title, next_at, log,
                      value(test, "The result is in a file and the person has seen it"),
                      "\n".join(listed), datetime.date.today().isoformat()))
    put(next_at, "# Next\n\nRead first in a new session. One step only.\n\n## The next step\n%s\n" % step)
    put(log, "# Progress\n\nThe work log: one line for each thing done, newest last.\n\n%s, project started.\n"
             % datetime.date.today().isoformat())
    put(at["handover"], handover.template())
    if not theirs_at:
        put(decisions_at, "# Decisions\n\nOne line each, newest last: date, what, who said it, why.\n\n%s\n" % entry)

    rows(nevers, holders, (not mine[at["rules"]] or blank) and at["rules"] == "RULES.md", at["rules"], not said)
    add_checks(entries)
    if lines and lib.config().get("kill"):
        lines.insert(0, '"kill": true is set in .rulestop/enforcement.json, so every check only warns now and stops nothing, '
                        "whatever a line below says is stopped. To have them stop again, set it to false there, in your own editor.")
    if lines:
        head = "Your \"never\"" if said else "The \"never\" decided for you"
        print("\n%s, and what holds each:\n%s" % (head, "\n".join(lines)))
    switch_packs(given, stops, at, not said)
    if not money(cost):
        lib.remember()
        return stopped("The money line was not made: see what is said above, and fix that.", before)
    left = team()
    recommended(what)
    print(LOGS % log)
    if theirs_at:
        print("\n%s is where your decisions are; it was left as it is. To keep the start in it, add this line:\n  %s"
              % (theirs_at, entry))
    kept = [n for n in ("CLAUDE.md", "AGENTS.md") if mine[n]]
    if kept:
        print("\n%s. To point the way, add this line yourself: Read %s before you start, and add a "
              "line to %s before you stop." % (" and ".join(kept) + (" was left as it is" if len(kept) == 1 else " were left as they are"), next_at, log))
    if mine[next_at]:
        step = "the step your own %s names." % next_at
    ending(step, next_at)
    done = {"date": datetime.date.today().isoformat(), "answers": given, "step": step, "next": next_at}
    if left:
        done["left"] = left
        print("\n" + left_line(left))
    lib.write_whole(lib.home(DONE), json.dumps(done, indent=2) + "\n")
    lib.remember()
    return 0


# the role, the words that show an agent of theirs already does its job
TEAM = (("lead", r"lead|manager|orchestrat|planner"), ("money-keeper", r"money|budget|finance|spend"),
        ("door-keeper", r"door|gatekeep"), ("checker", r"check|review|verif|\bqa\b|tester"))
KINDS = ((r"\b(web ?sites?|web ?pages?|pages?|site|landing|html|blog)\b",
          ("frontend-design", "landing-page-design", "playwright-cli", "humanizer")),
         (r"\b(app|code|api|script|program|tool|bot|library|software|tracker|game)\b",
          ("superpowers", "Matt Pocock's skills", "context7", "pr-review-toolkit", "playwright-cli")),
         (r"\b(write|writing|book|newsletter|post|e-?mails?|marketing|shop|business|customers?|clients?|invoices?)\b",
          ("humanizer", "boring-marketing-skills", "last30days", "claude-md-management")),
         ("", ("Matt Pocock's skills", "claude-md-management", "humanizer", "claude-code-setup")))
LOGS = """\nLogs: what is kept, where, and how long.
- What was stopped or noted: .rulestop/log/<date>.jsonl, on this computer, left out of git, kept until you delete it.
- What may be spent: .rulestop/budget.json. A copy of the check settings: the rulestop folder in ~/.claude.
- What was done: %s in your project, for as long as you keep the file.
- Keys: what is shaped like a key or password is hidden in the log, by patterns that miss some. Customer data is not
  recognised: keep it out of commands and files."""


def team():
    have = sorted(n[:-3] for n in os.listdir(os.path.join(lib.PLUGIN, "roles")) if n.endswith(".md"))
    folder = os.path.join(lib.project(), ".claude", "agents")
    theirs = {}
    for name in sorted(os.listdir(folder) if os.path.isdir(folder) else []):
        if name.endswith(".md") and lib.read(os.path.join(folder, name)) != lib.read(os.path.join(lib.PLUGIN, "roles", name)):
            found = re.search(r"(?m)^description:(.*)$", lib.read(os.path.join(folder, name)))
            theirs[name[:-3]] = (name[:-3] + " " + (found.group(1) if found else "")).lower()
    print("\nYour team:")
    wanted = []
    for role, words in TEAM:
        own = next((n for n, text in theirs.items() if re.search(words, role if n == role else text)), None)
        if own:
            print("  %s: your own agent %s does this and stays." % (role, own))
        elif role in have:
            wanted += ["--role", role]
    left = roles(wanted[1::2])
    print("What does not hold yet:\n"
          "- Lead: you start each session; nothing here starts or restarts one.\n"
          "- Money keeper: its own approval did not work in two live tries, so you approve%s.\n"
          "- Door keeper: it is a pack. It keeps your questions and can run one command you set; it does not talk "
          "or restart anyone.\n"
          "- Checker: it reads and reports. Setting up the team does not make work wait for its verdict."
          % (": budget.py approve J-1" if '"J-1"' in lib.read(lib.home("budget.json")) else " each money line yourself"))
    return left


def roles(names):
    """Write these role files. Returns those that could not be written: a sandbox may refuse .claude/agents."""
    if not names:
        return []
    r = subprocess.run([sys.executable, script("setup.py")] + [w for n in names for w in ("--role", n)],
                       cwd=lib.project(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("\n".join("  " + l for l in r.stdout.split("\n") if l.startswith(("created", "kept"))))
    if not r.returncode:
        return []
    return [n for n in names if not os.path.isfile(os.path.join(lib.project(), ".claude", "agents", n + ".md"))]


def left_line(names):
    return ('Left to do: the role files (.claude/agents) could not be written from here; in your own terminal, in this '
            'folder, run: %s' % behind.line("setup.py", *[w for n in names for w in ("--role", n)]))


def recommended(what):
    """Entries of RECOMMENDED.md for this kind of work: names, makers, licences and links are that file's."""
    entries = {}
    for block in re.split(r"(?m)^### ", lib.read(os.path.join(lib.PLUGIN, "RECOMMENDED.md")))[1:]:
        lines = block.split("\n")
        get = lambda label: next((l.split(":", 1)[1].strip() for l in lines if l.startswith("- %s:" % label)), "")
        code = re.search(r"(?s)```text\n(.*?)\n```", block)
        entries[lines[0].strip()] = (get("Maker"), get("License"), get("Link").strip("<>"), get("Careful"),
                                     get("Used by us"), code.group(1) if code else "")
    names = next(names for words, names in KINDS if re.search(words, (what or "").lower()))
    print("\nSkills and tools for this kind of work (from RECOMMENDED.md; we vouch for none; install lines are for "
          "Claude Code):")
    for name in [n for n in names if n in entries][:5]:
        maker, licence, link, careful, used, line = entries[name]
        print("- %s. Maker: %s. Licence: %s. Price: nothing to get the files; your own plan pays for what it uses.\n"
              "  %s\n  %s %s\n  %s" % (name, maker, licence, link, careful,
                                       "not used by us" if used == "no" else "used by us: " + used.partition(": ")[2],
                                       line.replace("\n", "\n  ")))
    print("Nothing was installed. To install one, run its maker's line yourself.")


def ending(step, next_at="NEXT.md"):
    print("\nIn a tool other than Claude Code, nothing is checked until you have run, here, once:\n"
          '  %s\n  (in place of TOOL write codex, cursor, antigravity, grok or copilot)' % behind.line("connect.py", "TOOL"))
    print("\nFirst small task: %s\nType this: Read %s and do the step in it." % (step, next_at))


def again():
    try:
        was = json.loads(lib.read(lib.home(DONE)))
    except ValueError:
        was = {}
    # a project started before start made a handover file gets one now; one that is there is left as it is
    kept = handover.name() if str(packs.settings("handover").get("handover_file") or "").strip() else notes()["handover"]
    changed = "Nothing was changed."
    if not organize.present(kept):
        try:
            put(kept, handover.template())
            changed = "It had no handover file, so one was made; nothing else was changed."
        except OSError as e:
            print(lib.not_written(e))
    added = decision_settings()
    if added and changed == "Nothing was changed.":
        changed = added
    elif added:
        changed = changed.replace("; nothing else was changed.", ".") + " " + added
    if was.get("left"):
        changed = " ".join(filter(None, ("What was left is tried again.", added)))
    print("This project was started on %s. %s To change it, edit the files; to run start again, delete "
          ".rulestop/start.json." % (was.get("date", "an earlier day"), changed))
    if setup.unreadable():                   # else a broken file looks like a project that is fine
        print("But a settings file cannot be read: %s. Mend that file first." % setup.unreadable())
    if was.get("left"):                      # what could not be written the first time is tried again
        left = roles([n for n in was["left"] if re.fullmatch(r"[a-z-]+", str(n))])
        if left:
            print(left_line(left))
        else:
            del was["left"]
            try:
                lib.write_whole(lib.home(DONE), json.dumps(was, indent=2) + "\n")
            except OSError as e:
                print(lib.not_written(e))
    ending(was.get("step", "the step your NEXT.md names."), was.get("next", "NEXT.md"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
