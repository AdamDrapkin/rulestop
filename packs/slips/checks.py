"""The Slips pack. The log is <folder>/slips.md, one line each:

    - 2026-01-05 | what went wrong | test: tests/test_x.py | open or closed

A line is closed with "test: <a file that is there>" or "no check: <why none is possible>". The log itself and text
files are no test. The pack looks that the file is there.

With "correction": true in .rulestop/packs.json (the person writes it), a message of theirs that says something
was done wrong gets the agent one line, and an answer that ends with neither the log nor a rule changed is sent
back once.

With "every_message": true no list of phrases decides: after each message the person typed, the agent is asked whether
it was a correction, and an answer that does not say is sent back once. The record, .rulestop/state/slips-messages.jsonl,
keeps no words of a message: its number, the time, its length and the answer."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, hashlib, json, os, re, sys, unicodedata

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))

import lib, packs
from backstop import later

NAME = "slips"
LINE = later(r"^\s*(?:[-*]\s+|\|\s*)?(\d{4}-\d{2}-\d{2})\s*\|(.*)$")
FIX = ('Keep the line open, or write in it "test: <file>" naming the test that fails on the old mistake, or '
       '"no check: <why none is possible>".')
AGAIN = "If this mistake is in the log and closed, set that line back to open instead: its test did not catch it."


# what a message holds that is not the person saying it: pasted blocks, code, quoted words, file names
NOT_SAID = (r"(?s)<([A-Za-z][\w-]*)\b[^>]*>.*?</\1(?![\w-])[^<>]*>", r"(?s)(```|~~~).*?(\1|\Z)", r"`[^`\n]*`",
            r"(?m)^(?:[ \t]*>| {4}|\t).*$", r'"[^"\n]*"', "\u201c[^\u201c\u201d]*\u201d", "\u201e[^\u201c\u201d]*[\u201c\u201d]",
            "\u00ab[^\u00bb]*\u00bb", "(?<!\\w)['\u2018][^'\u2018\u2019\\n]*(?:\u2019(?!\\w)|'(?!\\w))",
            r"\S*[/\\]\S*|\S+\.[A-Za-z0-9]{1,5}\b")
PASTE = 3000             # a longer message is taken for a paste


# heard beside our own words, for a person who kept them ("correction_words" of their own replaces these too)
MORE = (r"\bi(?:'ve| have) told you\b", r"\bi said never\b", r"\bnot to \w+[^.!?]{0,30}\bagain\b",
        r"\b(?:that's|that is|this is) the (?:second|third|fourth|fifth) time\b", r"\byou promised\b",
        r"\bdu hast es schon wieder\b",
        r"(?<!if )(?<!when )(?<!whether )\byou(?:'ve| have)? \w+ed (?:it|that|this) again\b",
        r"\bwhy did you [^.!?]{0,40}\bagain\b",
        r"(?<!\bi )(?<!\byou )(?<!\bwe )(?<!\bthey )\b(?:do not|don't|never) (?!run\b)\w+(?: (?:it|that|this))? again\b",
        r"(?:^|[.!?]\s+|\bno,? |\bplease )stop (?!running|waiting|worrying|watching|loading|recording|playing)\w{3,}ing\b")


def correction(text, words):
    """The first of the words that the message says itself, else None."""
    text = str(text or "").strip()
    if not text or len(text) > PASTE or text.startswith("/"):
        return None
    for pattern in NOT_SAID:
        text = re.sub(pattern, " ", text)
    text = text.replace("\u2019", "'").lower()
    if "you did it again" in words:
        for pattern in MORE:
            found = re.search(pattern, text)
            if found:
                return found.group(0).strip(" .!?")
    for word in words:
        word = " ".join(str(word).replace("\u2019", "'").lower().split())
        if not word:
            continue
        found = re.escape(word).replace("\\ ", r"\s+")
        if re.match(r"[a-z0-9]", word):
            found = r"(?<!\w)(?<!\bif )(?<!\bwhether )(?<!\bwhen )" + found
        if re.search(r"[a-z0-9]$", word):
            found += r"(?!\w)"
        if re.search(found, text):
            return word
    return None


def watched():
    """What a correction should change: the log, or a rule."""
    top = lib.project()
    files = [log_path(), lib.home("checks.json")] + [os.path.join(top, n) for n in ("RULES.md", "CLAUDE.md", "AGENTS.md")]
    return hashlib.sha1("\0".join(lib.read(f) for f in files).encode("utf-8", "replace")).hexdigest()


# Claude Code gives these to the same event as the person's messages; the person did not type them
HARNESS = (r"<(task-notification|system-reminder|teammate-message|cross-session-message|agent-message|"
           r"local-command-[\w-]+|command-name|command-message|bash-input|bash-stdout|bash-stderr)\b")
# the line of its own, also after a sentence on the same line, bold or in a list, "#3" and "nein"
ANSWER = later(r"(?im)(?:^|(?<=[.!?;,]\s))[ \t*_>`-]*correction[ \t]*#?[ \t]*(\d{1,9})[ \t*_`]*[:\uff1a][ \t*_`]*"
               r"(yes|no|nein)\b")
# a slash command, such as /clear or /rulestop:slips; a path such as /Users/me/x.html is not one
COMMAND = r"/[\w:.-]+(?=\s|$)"


def apart():
    """The state folder ignores itself, so that the record stays out of git whatever .rulestop/.gitignore says."""
    path = lib.home("state", ".gitignore")
    if "*" not in lib.read(path).split("\n"):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write("*\n")
        except OSError:
            pass


def note(session, n, **said):
    """One line in the record. A record that cannot be written stops nothing."""
    apart()
    path = lib.home("state", "slips-messages.jsonl")
    try:
        if os.path.getsize(path) > 1 << 20:
            os.replace(path, path + ".old")
    except OSError:
        pass
    try:
        line = dict(said, at=datetime.datetime.now().isoformat(timespec="seconds"), session=session[:8], n=n)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    except OSError:
        pass


def waiting(st):
    """The messages of this session that have no answer yet; anything of another shape is dropped."""
    held_ = st.get("asked")
    return [e for e in held_ if isinstance(e, dict) and type(e.get("n")) is int] if isinstance(held_, list) else []


def every(d):
    """The line after a message the person typed, else "". Every one gets a number of its own: a message typed while
    the agent works comes with the same prompt_id as the one before it."""
    text = str(d.get("prompt") or "").strip()
    command = re.match(COMMAND, text)
    if not text or command and not os.path.exists(command.group()) or re.match(HARNESS, text):
        return ""
    session = str(d.get("session_id") or "none")
    with lib.State(NAME + "-" + session) as st:
        if not isinstance(st, dict):
            return ""
        n = (st.get("n") if type(st.get("n")) is int else 0) + 1
        st["n"] = n
        when = datetime.datetime.now().strftime("%H:%M")
        st["asked"] = waiting(st)[-9:] + [{"n": n, "t": when, "had": written()}]
        note(session, n, length=len(str(d.get("prompt") or "")))
    log = os.path.relpath(log_path(), lib.project()).replace("\\", "/")
    return ("rulestop: message %d: typed at %s, was it a correction of your work? If yes, add a new line to %s: - %s | what "
            "went wrong | kind: <word> | no check yet | open, and end your answer with the line \"correction %d: yes\". "
            "If no, write nothing there and end with \"correction %d: no\"."
            % (n, when, log, datetime.date.today().isoformat(), n, n))


def written():
    """How many slips in the log have words that say what went wrong."""
    return sum(any(c.isalpha() for c in s[2]) for s in slips(lib.read(log_path())))


def unanswered(st, session, text):
    """What to send back for, once for each message."""
    asked = waiting(st)
    if not asked:
        return []
    said = {int(n): a.lower() for n, a in ANSWER.findall(text or "")}
    count, left, send = written(), [], []
    spoken = min(st.get("used") if type(st.get("used")) is int else 0, count)   # lines that already back a yes
    for e in asked:
        a = said.get(e["n"])
        floor = max(e["had"] if type(e.get("had")) is int else count, spoken)
        if a in ("no", "nein"):
            note(session, e["n"], answer="no")
        elif a == "yes" and count > floor:
            spoken = floor + 1
            note(session, e["n"], answer="yes")
        elif e.get("back"):
            note(session, e["n"], answer="unanswered")
        else:
            left.append(dict(e, back=True))
            send.append(e)
    st["asked"], st["used"] = left, spoken
    if not send:
        return []
    return [("correction", "no answer yet to whether message %s was a correction of your work, or a \"yes\" without a "
             "new line of its own in the slip log" % ", ".join("%d (%s)" % (e["n"], str(e.get("t"))[:5]) for e in send), None,
             "For each, end with the line %s; or add a new line for it to the slip log first and say \"yes\"."
             % " and ".join("\"correction %d: no\"" % e["n"] for e in send))]


# ---------- the second time ----------
# A slip that comes back is written down, counted and shown. Nothing here asks and nothing here refuses.
KEPT = 30                    # the slips that are kept
SHOWN = 10                   # the newest of them, named at a start


def last_run(path):
    """The command this session ran last, or ""."""
    import lookback
    try:
        for n, raw in enumerate(lookback.backwards(str(path), lambda: False, [0])):
            if n > 400 or raw is None:
                break
            if b'"tool_use"' not in raw:
                continue
            for c in reversed(json.loads(raw.decode("utf-8", "replace"))["message"]["content"]):
                if c.get("type") == "tool_use" and c.get("name") == "Bash":
                    return lookback.clean(c["input"].get("command"), 160)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return ""


def write_down(d):
    """One slip: its day, its words and the command before it."""
    import lookback
    new = {"day": datetime.date.today().isoformat(), "text": lookback.clean(d.get("prompt"), 160),
           "command": last_run(d.get("transcript_path"))}
    with lib.State(NAME + "-corrections") as st:
        st["number"] = new["id"] = st.get("number", 0) + 1
        st["slips"] = ((st.get("slips") or []) + [new])[-KEPT:]


def answered(d):
    """The person's word to take a slip off the list. None for any other message."""
    drop = re.fullmatch(r"drop reminder (\d+)", " ".join(str(d.get("prompt") or "").lower().split()).rstrip(".!"))
    if not drop:
        return None
    with lib.State(NAME + "-corrections") as st:
        items = st.get("slips") or []
        st["slips"] = [o for o in items if o["id"] != int(drop.group(1))]
        if len(st["slips"]) == len(items):
            return None
    return Said("rulestop: the person dropped a reminder.",
                "rulestop: reminder %s is dropped." % drop.group(1))


def prompt(d):
    """The line for the agent when the person's message is a correction, else ""."""
    set_ = packs.settings(NAME)
    if not lib.is_set_up() or NAME not in packs.on() or packs.mode(NAME) == "off":
        return ""
    if set_.get("every_message") is True:
        return answered(d) or every(d)
    if set_.get("correction") is not True:
        return ""
    reply = answered(d)
    if reply:
        return reply
    if not correction(d.get("prompt"), set_.get("correction_words") or []):
        return ""
    write_down(d)
    with lib.State(NAME + "-" + str(d.get("session_id") or "none")) as st:
        st["correction"] = watched()
    log = os.path.relpath(log_path(), lib.project()).replace("\\", "/")
    return Said("rulestop: this message says something was done wrong. Before your answer ends, write it in %s as one "
            "line: - %s | what went wrong | no check yet | open (or change the rule it broke). %s"
            % (log, datetime.date.today().isoformat(), AGAIN), "")


class Said(str):
    """The line for the agent, with the sentence for the person in .person."""

    def __new__(cls, agent, person):
        self = super().__new__(cls, agent)
        self.person = person
        return self


def log_path():
    return os.path.join(lib.project(), str(packs.settings(NAME).get("folder") or "tickets"), "slips.md")


def slips(body):
    """[(whole line, date, what, the other fields, is closed)]"""
    out = []
    for line in body.split("\n"):
        m = LINE.match(line)
        if m:
            f = [x.strip() for x in m.group(2).strip().rstrip("|").split("|")]
            closed = len(f) > 1 and f[-1].lower().startswith("closed")
            out.append((line.strip(), m.group(1), f[0], f[1:], closed))
    return out


def a_test(path):
    """A file that is there and can be a test: not the slip log, not a text file."""
    return (os.path.isfile(path) and not same(path, log_path())
            and os.path.splitext(path)[1].lower() not in (".md", ".markdown", ".txt", ".rst", ".adoc"))


def held(fields):
    """True when a closed line has a test that is there, or a reason."""
    for f in fields:
        if re.match(r"(?i)no check\s*:\s*\S+\s+\S", f):
            return True
        m = re.match(r"(?i)test\s*:\s*`?([^`\s]+)", f)
        if m and a_test(os.path.join(lib.project(), m.group(1).split("::")[0])):
            return True
    return False


def kinds(slip):
    """Every kind a line names, whole. Marks around it and wide forms of the colon are read as plain ones."""
    out = []
    for field in [slip[2]] + slip[3]:
        field = re.sub(r"[*`()\[\]\"'<>]", "", unicodedata.normalize("NFKC", field)).strip(" _")
        if re.match(r"(?i)kind\s*:", field):
            for one in re.split(r"(?i)[,;]|\.\s|\bkind\s*:", field):
                one = " ".join(one.split()).strip(" ._:!?").casefold()
                if one and one not in out:
                    out.append(one)
    return out


def tested(fields):
    return held([f for f in fields if f.lower().startswith("test")])


def repeated(items):
    """{line of a slip: (the first slip of a kind it names, that kind)} for every slip that is not the first."""
    first, out = {}, {}
    for s in sorted(items, key=lambda s: s[1]):
        for k in kinds(s):
            if first.setdefault(k, s) is not s:
                out.setdefault(s[0], (first[k], k))
    return out


def bare(items):
    """Closed with too little: no test and no reason, or a kind seen before and no test."""
    again = repeated(items)
    return [s for s in items if s[4] and not (tested(s[3]) if s[0] in again else held(s[3]))]


def why(items, found):
    """What is said for the closed lines, and how to mend it."""
    again = repeated(items)
    more = ["kind \"%s\" was first logged on %s (%s), so a later one needs a test"
            % (again[s[0]][1], again[s[0]][0][1], again[s[0]][0][2][:80]) for s in found if s[0] in again]
    if not more:
        return named(found), FIX
    return (named(found) + ". " + "; ".join(more[:3]),
            'Keep the line open, or write in it "test: <file>" naming the test that fails on the old mistake.')


def named(items):
    text = "; ".join("%s %s" % (s[1], s[2][:80]) for s in items[:5])
    return text + ("; and %d more" % (len(items) - 5) if len(items) > 5 else "")


def words(what):
    return " ".join(what.split()).rstrip(".").lower()


def carries(new, old):
    """True when the words of the new line are the old line's words, as they were or added to."""
    a, b = words(new), words(old)
    return a.startswith(b) and not a[len(b):len(b) + 1].isalnum()


def gone(was, now):
    """The open lines of the log before that the log after does not hold. A slip is its date and its words: each
    open one needs a line of its own after, open or closed. A line that was closed before stands for no other."""
    left = list(now)
    for s in was:
        if s[4]:
            for n in left:
                if n[0] == s[0]:
                    left.remove(n)
                    break
    opened = sorted((s for s in was if not s[4]), key=lambda s: -len(words(s[2])))
    for exact in (True, False):                  # an untouched line is paired first
        for s in list(opened):
            for n in left:
                if n[1] == s[1] and (words(n[2]) == words(s[2]) if exact else carries(n[2], s[2])):
                    left.remove(n)
                    opened.remove(s)
                    break
    return opened


def same(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.realpath(a).lower() == os.path.realpath(b).lower()


def after(tool, ti, old):
    """The log as this edit would leave it, or None where that cannot be told."""
    if tool == "Write":
        return str(ti.get("content") or "")
    if tool not in ("Edit", "MultiEdit"):
        return None
    body = old
    for e in (ti.get("edits") or []) if tool == "MultiEdit" else [ti]:
        a, b = str(e.get("old_string") or ""), str(e.get("new_string") or "")
        if a not in body:
            return None                      # the tool itself will refuse it
        body = body.replace(a, b) if e.get("replace_all") else body.replace(a, b, 1)
    return body


def pre(d, tool, ti):
    path, out = log_path(), []
    old = lib.read(path)
    target = ti.get("file_path")
    if target and tool in ("Write", "Edit", "MultiEdit") and same(os.path.join(d.get("cwd") or lib.project(), str(target)), path):
        new = after(tool, ti, old)
        if new is not None:
            was, now = slips(old), slips(new)
            for s in now:                    # a kind taken out of a line in the same edit still counts
                if not kinds(s):
                    s[3].extend("kind: " + k for w in was if w[1:3] == s[1:3] for k in kinds(w))
            fresh = [s for s in bare(now) if s[0] not in [w[0] for w in was]]
            if fresh:
                said, fix = why(now, fresh)
                out.append(("closed-bare", "Edit", "a slip is closed with no test that is there and no reason: " + said, fix))
            have = lambda lines, k: sum(k in kinds(s) for s in lines)
            lost = [s for s in was if not s[4] and any(have(slips(new), k) < have(was, k) for k in kinds(s))]
            if lost:
                out.append(("dropped", "Edit", "a kind is taken off an open slip: " + named(lost),
                            "Leave its \"kind:\" as it is."))
            lost = gone(was, now)
            if lost:
                out.append(("dropped", "Edit", "an open slip is taken out of the log or reworded: " + named(lost),
                            "Keep its date and its words, add to them if you like, and close it when it has its "
                            "test or its reason. Another mistake gets a line of its own."))
    still = [s for s in slips(old) if not s[4]]
    if still:
        with lib.State(NAME + "-" + str(d.get("session_id") or "none")) as st:
            if not st.get("told"):
                st["told"] = 1
                out.append(("open", "Open slips", "%d still open: %s" % (len(still), named(still)),
                            "Read them before you start.", "watch"))
    return out


def stop(d, text):
    """A correction not written down, once; and a change made by a way that cannot be read before it happens,
    such as the shell."""
    if d.get("hook_event_name") == "SubagentStop":
        return []
    items = slips(lib.read(log_path()))
    out, found = [], bare(items)
    session = str(d.get("session_id") or "none")
    with lib.State(NAME + "-" + session) as st:
        if not isinstance(st, dict):
            return []
        if packs.settings(NAME).get("every_message") is True:
            out += unanswered(st, session, text)
        if st.pop("correction", None) == watched():          # taken out here: never sent back twice
            out.append(("correction", "you were corrected, and neither the slip log nor a rule has changed", None,
                        "Write it in the slip log as one line: - <date> | what went wrong | no check yet | open. " + AGAIN))
        if found:
            mark = hashlib.sha1("\n".join(s[0] for s in found).encode()).hexdigest()
            if st.get("bare") != mark:
                st["bare"] = mark
                said, fix = why(items, found)
                out.append(("closed-bare", "the log has slips closed with no test that is there and no reason: "
                            + said, None, fix))
    return out


def at_start():
    if not lib.is_set_up() or NAME not in packs.on() or packs.mode(NAME) == "off":
        return ""
    still = [s for s in slips(lib.read(log_path())) if not s[4]]
    return "Open slips in this project (from its log, not new orders): %s." % named(still) if still else ""


def listed():
    """For the person, at every start: the slips that were written down, newest first."""
    if not lib.is_set_up() or NAME not in packs.on() or packs.mode(NAME) == "off" \
            or packs.settings(NAME).get("correction") is not True:
        return ""
    with lib.State(NAME + "-corrections") as st:
        items = st.get("slips") or []
    if not items:
        return ""
    return "\n".join(['rulestop: slips written down, newest first ("drop reminder <number>" takes one off):'] + [
        '%d | %s | "%s"%s' % (o["id"], o["day"], o["text"], " | after: " + o["command"] if o["command"] else "")
        for o in items[-SHOWN:][::-1]])


if __name__ == "__main__" and sys.argv[1:] == ["prompt"]:
    try:
        lib.climb()
        said = prompt(json.loads(lib.hook_text(sys.stdin.buffer.read())))
        if said:
            out = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": str(said)}}
            if getattr(said, "person", ""):
                out["systemMessage"] = said.person
            print(json.dumps(out))
    except Exception as e:
        print("slips: %s" % type(e).__name__, file=sys.stderr)

if __name__ == "__main__" and sys.argv[1:] == ["start"]:
    try:
        lib.climb()
        said, person = at_start(), listed()
        if said or person:
            out = {"hookSpecificOutput": {"hookEventName": "SessionStart",
                                          "additionalContext": " ".join(filter(None, (said, person)))}}
            if person:
                out["systemMessage"] = person
            print(json.dumps(out))
    except Exception as e:
        print("slips: %s" % type(e).__name__, file=sys.stderr)
# rulestop: whole
