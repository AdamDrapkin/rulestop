"""The Night watch pack: the look for work that stands still, the proof that the look can still tell you, and the
note of when it last looked. scripts/watch.py is the command; the command it tells through, and the yes for it, are
the Door pack's. Nothing here starts by itself."""
import contextlib, datetime, glob, json, os, re, shutil, subprocess, tempfile, time

import lib, packs, record

NAME = "night-watch"
MINUTES = 30                     # idle minutes when the door pack names none; assumed
DEAD = 300                       # seconds without a look after which a watch that was not stopped is dead
WAIT, PROVE_WAIT = 30, 20        # seconds for the person's command
TEST = "Test from the watch: "
AGAIN = (60, 300, 900)           # seconds until a command that failed is tried again; the last one repeats
AHEAD = 300                      # seconds a time of the record may lie ahead of the clock


def active():
    return NAME in packs.on() and packs.mode(NAME) != "off"


def ticket_files():
    """{name under the project: path} of every ticket: the project's own, and from its other git worktrees those
    whose name the project's folder does not have (a worktree's copy of a ticket is often an old one)."""
    tickets = packs.module("tickets")
    out = {os.path.relpath(p, lib.project()): p for p in tickets.every()}
    listed = lib.git(lib.project(), "worktree", "list", "--porcelain")
    if listed.returncode:
        return out                                  # no git here, or git was not asked: lib.git says so itself
    prefix = lib.git(lib.project(), "rev-parse", "--show-prefix").stdout.strip()
    for row in listed.stdout.splitlines():
        if not row.startswith("worktree "):
            continue
        top = os.path.join(row[9:], prefix)
        for where in (tickets.folder(), os.path.join(".scratch", "*", "issues")):
            for path in sorted(glob.glob(os.path.join(glob.escape(top), where, "*.md"))):
                if tickets.TICKET.match(os.path.basename(path)):
                    out.setdefault(os.path.relpath(path, top), path)
    return out


def blockers(tickets, body):
    """The numbers the watch holds a ticket behind. A "Blocked by" line that begins with "none" or "nothing" names
    none. Else a number counts only when it stands alone, as "#N" or as "ticket N". A list under an empty line, or
    under one that says "below" or ends in ":", is read as the tickets pack reads it."""
    line = re.sub(r"\d{4}-\d\d-\d\d", " ", tickets.line(body, "Blocked by"))
    said = line.strip(tickets.DRESS + " ")
    if re.match(r"(?i)(?:none|nothing)\b", said):
        return []
    if not said or said.endswith(":") or re.search(r"(?i)\bbelow\b", said):
        return tickets.blockers(body)
    named = re.findall(r"(?i)(?<!\w)#(\d+)|\btickets?\b[\s*:#]*(\d+(?:\s*(?:,|and|&)\s*#?\d+)*)", said)
    found = [n for pair in named for one in pair for n in re.findall(r"\d+", one)]
    for item in re.split(r"[,;&+]|\band\b", re.sub(r"\([^()]*\)", " ", line)):      # not of said: its ")" may be gone
        alone = re.fullmatch(r"#?(\d+)\.?", item.strip(tickets.DRESS + " "))
        if alone:
            found.append(alone.group(1))
    return sorted({int(n) for n in found})


def standing(paths=None):
    """The open tickets that do not wait for the person, nor behind one that can still move things on. Only a
    "Waiting for" that begins with the word "person" waits for them. A blocker holds only when it is another ticket
    that exists, is not finished or cancelled, and is itself told, waits for the person or is held in this way: in a
    circle nothing is, so every ticket of it is told."""
    tickets = packs.module("tickets")
    every = ticket_files()
    asked = list(every.values() if paths is None else paths)
    names = {path: name for name, path in every.items()}
    beside = {}
    for name, path in every.items():
        beside.setdefault((os.path.dirname(name), tickets.number(path)), []).append(path)
    bodies = {path: lib.read(path) for path in set(every.values()) | set(asked)}

    def finished(path):
        return tickets.status(bodies[path]) == "resolved" or tickets.over(bodies[path])

    def cancelled(path):
        said = tickets.line(bodies[path], "Status").lower().strip(tickets.DRESS + " ")
        return bool(re.match(r"cancell?ed\b", said))

    def waits(path):
        said = tickets.line(bodies[path], "Waiting for").lower().strip(tickets.DRESS + " ")
        return bool(re.match(r"(?:the )?person(?![\w-])", said))

    def behind(path):
        folder = os.path.dirname(names.get(path, ""))
        out = []
        for n in blockers(tickets, bodies[path]):
            found = beside.get((folder, n), [])      # two can carry one number: a finished one of them frees it
            if not any(finished(b) or cancelled(b) for b in found if b != path):
                out += [b for b in found if b != path]
        return out

    before = {path: behind(path) for path in bodies}
    # those that wait for the person or for nothing, then whatever stands behind one of them
    moving = {p for p in bodies if not finished(p) and not cancelled(p) and (waits(p) or not before[p])}
    while True:
        more = {p for p in bodies if p not in moving and not finished(p) and not cancelled(p)
                and any(b in moving for b in before[p])}
        if not more:
            break
        moving |= more
    return [p for p in asked if not finished(p) and not waits(p) and not any(b in moving for b in before[p])]


def read_record(path):
    """(time of the last action or None, how many whole lines cannot be read, how many lie ahead of the clock and
    are left out). A last line with no end is one still being written."""
    last, bad, ahead, latest = None, 0, 0, time.time() + AHEAD
    for line in lib.read(path).split("\n")[:-1]:
        if not line.strip():
            continue
        try:
            t = json.loads(line)["t"]
            if type(t) is not int:
                raise ValueError(t)
            if t > latest:
                ahead += 1
            else:
                last = t if last is None else max(last, t)
        except (ValueError, KeyError, TypeError):
            bad += 1
    return last, bad, ahead


def minutes_unusable():
    """The "idle_minutes" that is written and cannot be used, as it is written; None when there is none such."""
    try:                                    # as written: packs.settings() has put 30 in its place already
        minutes = json.loads(lib.setting_text("packs.json"))["door"].get("idle_minutes")
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return None if minutes is None or type(minutes) is int and minutes > 0 else json.dumps(minutes)


def minutes_set():
    minutes = packs.settings("door").get("idle_minutes")
    return minutes if type(minutes) is int and minutes > 0 else MINUTES


def judge(last, now, minutes, left):
    """The one sentence, or None while there is nothing to tell."""
    idle = int((now - last) // 60)
    if idle < minutes or not left:
        return None
    return "Work stands still: %d ticket%s open and nothing done for %d minutes." % (
        len(left), "" if len(left) == 1 else "s", idle)


def cannot_read(path, settings=False):
    """True when the file is there and cannot be read, or is settings that are no JSON."""
    if not os.path.lexists(path):
        return False
    if not os.path.isfile(path):                    # a folder, a pipe, a link to nowhere
        return True
    try:
        with open(path, "rb") as f:
            if settings:
                json.loads(f.read().decode("utf-8-sig"))
        return False
    except (OSError, ValueError):
        return True


def look(now=None, record_file=None, tickets=None, memory=None, tell=None):
    """One look. Returns what there is to say to whoever runs this. The proof runs this same look on a copy of the
    record, with the clock moved on, a memory of its own and its own way of telling."""
    if not lib.is_set_up():
        return "Rulestop is not set up in %s." % lib.project()
    if cannot_read(lib.home("packs.json"), settings=True):
        return "The settings file %s cannot be read, so nothing would be told." % lib.home("packs.json")
    if "door" not in packs.on() or packs.mode("door") == "off":
        return "The door pack is off, so there is no command to run."
    door = packs.module("door")
    command = str(packs.settings("door").get("command") or "").strip()
    if not command:
        return "There is no command in the door pack's settings, so nothing would be told."
    if not lib.approved(command):
        return "The door command has had no yes on this computer. In the project folder: %s" % lib.approve_line()
    source = record_file or record.path()
    if cannot_read(source):
        return "The record cannot be read, so there is no last action to count from: %s" % source
    last, _, ahead = read_record(source)
    if last is None:
        return ("Every time in the record lies ahead of the clock, so there is no last action to count from."
                if ahead else "The record holds no action of a session yet.")
    now = time.time() if now is None else now
    said = judge(last, now, minutes_set(), standing(tickets))
    if said is None:
        return "Nothing to tell."
    state = (lambda: lib.State("watch")) if memory is None else (lambda: contextlib.nullcontext(memory))
    with state() as st:
        if st.get("told") == last:
            return "Told already; nothing has moved since."
        tried = st.get("try")
        if not tried or tried["for"] != last:
            tried = {"n": 0, "next": 0}
        # A next try further off than the longest wait was noted by a clock that was wrong.
        if now < tried["next"] <= now + AGAIN[-1]:
            return "Not told yet: your command has not ended well so far; it will be tried again."
        # Noted before the command runs, so that a second watch does not send while this one is sending.
        st["try"] = {"for": last, "n": tried["n"] + 1, "next": now + AGAIN[min(tried["n"], len(AGAIN) - 1)]}
    try:
        code = (tell or (lambda argv, words: door.tell(argv, words, WAIT)))(door.words(command), said)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return "Your command did not work (%s). It will be tried again." % type(e).__name__
    if code:
        return "Your command ended with code %d. It will be tried again." % code
    with state() as st:
        st["told"] = last
        st.pop("try", None)
    return "Told: %s" % said


# ---------- the proof ----------
def advice(said):
    """What to do about what the look answered when it told nothing."""
    if "not set up" in said:
        return "run setup.py in the project, or name the project with --project."
    if "door pack is off" in said:
        return "switch it on: setup.py --pack door."
    if "no command" in said:
        return 'write "command" for door in .rulestop/packs.json, in your own editor, and approve it.'
    if "no yes" in said:
        return "approve the command in your own terminal with the line above."
    if "cannot be read" in said:
        return "open the file named above and mend it, or give yourself the right to read it."
    if "did not work" in said:
        return "run the command by hand in the project folder; its quotes may not close."
    return "nothing will be told until this is mended: update Rulestop, or report it."


def prove(run=True):
    """[(held, sentence)]. A fault is planted in a temporary copy and followed to the end. With run the person's
    approved command is run with a test sentence; without, only that its program is there. Neither the record nor
    the memory of what was told is changed."""
    if not lib.is_set_up():
        return [(False, "Rulestop is not set up in %s. Do: %s" % (lib.project(), advice("not set up")))]
    out = []
    source = record.path()
    try:
        with open(source, "rb"):
            pass
    except FileNotFoundError:
        pass
    except OSError as e:
        return [(False, "The record cannot be opened (%s): %s. Do: give yourself the right to read it."
                 % (type(e).__name__, source))]
    with tempfile.TemporaryDirectory(prefix="rulestop-proof-") as folder:
        copy = os.path.join(folder, record.NAME)
        if os.path.isfile(source):
            shutil.copyfile(source, copy)
        last, bad, ahead = read_record(copy)
        if bad:
            out.append((False, "%d line%s of the record cannot be read, so an action may be missed. Do: look at %s "
                        "and remove the broken line%s." % (bad, "" if bad == 1 else "s", source, "" if bad == 1 else "s")))
        else:
            out.append((True, "every line of the record can be read."))
        unusable = minutes_unusable() if "door" in packs.on() else None
        if unusable:
            out.append((False, '"idle_minutes" is %s, which is not a whole number above 0, so %d is used. Do: write a '
                        "plain number without quotes in .rulestop/packs.json." % (unusable, MINUTES)))
        if ahead and last is None:
            return out + [(False, "Every action in the record carries a time more than 5 minutes ahead of the clock "
                           "(%d line%s), so there is no last action to count from. Do: check the computer's clock, let "
                           "a session do one action, then prove again." % (ahead, "" if ahead == 1 else "s"))]
        if ahead:
            out.append((True, "%d line%s of the record %s a time more than 5 minutes ahead of the clock; left out, "
                        "and the watch works without %s." % ((ahead, "", "carries", "it") if ahead == 1 else
                                                             (ahead, "s", "carry", "them"))))
        if last is None:
            return out + [(False, "The record holds no action of a session yet, so nothing can stand still. Do: let a "
                           "session do one action in this project, then prove again.")]
        planted = os.path.join(folder, "99999-planted-by-the-watch.md")
        with open(planted, "w", encoding="utf-8") as f:
            f.write("Status: open\nBlocked by: none\nWaiting for:\n")
        minutes = minutes_set() if "door" in packs.on() else MINUTES
        left = standing() or [planted]                 # a ticket is planted only where none is standing
        early, seen = [], []
        look(now=last + minutes * 60 - 60, record_file=copy, tickets=left, memory={},
             tell=lambda argv, words: early.append(words) or 0)
        if early:
            out.append((False, "The look told before the idle limit of %d minutes was reached. Do: update Rulestop, or "
                        "report it." % minutes))

        def command(argv, words):
            if not run:
                program = argv[0] if argv else ""
                if shutil.which(program) or os.path.isfile(os.path.join(lib.project(), program)):
                    seen.append((True, "your command has had your yes and its program is there (it was not run)."))
                else:
                    seen.append((False, "Your command's program is not there: %s. Do: correct the path in "
                                 '.rulestop/packs.json and approve the new line.' % program))
                return 0
            sentence = TEST + words
            try:
                code = packs.module("door").tell(argv, sentence, PROVE_WAIT)
            except subprocess.TimeoutExpired:
                seen.append((False, "Your command did not end within %d seconds. Do: make it send and end, without "
                             "waiting for anyone." % PROVE_WAIT))
                return 1
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                seen.append((False, "Your command could not be started (%s). Do: run it by hand in the project folder "
                             "and correct its path." % type(e).__name__))
                return 1
            seen.append((not code, 'your command ran and ended with code 0. It was given: "%s"' % sentence if not code
                         else "Your command ended with code %d. Do: run it by hand in the project folder and read what "
                         "it says." % code))
            return code

        said = look(now=last + minutes * 60 + 60, record_file=copy, tickets=left, memory={}, tell=command)
        if not seen:
            out.append((False, "The look did not find the stillness that was planted, or could not tell it. It "
                        "answered: %s Do: %s" % (said, advice(said))))
        else:
            if not early:
                out.append((True, "the look stayed quiet before the idle limit of %d minutes." % minutes))
            out.append((True, "the look found the planted stillness."))
            out += seen
    return out


def told_lines(results):
    return ["%s: %s" % ("Held" if held else "Did not hold", words) for held, words in results]


def self_proof():
    """The running watch's own proof. Returns the lines to print: the failures, and lines of the record left out
    for lying ahead of the clock. A failure is told through the person's command, when that can still be done; one
    whose message did not go out is told again at the next proof."""
    results = prove(run=False)
    failed = [words for held, words in results if not held]
    what, now = " ".join(failed), time.time()
    with lib.State("watch") as st:
        sending = st.get("proof_sending")               # [what, when]: a second watch leaves it to the first
        send = bool(failed) and st.get("proof_told") != what and not (
            sending and sending[0] == what and 0 <= now - sending[1] < PROVE_WAIT * 3)
        if send:
            st["proof_sending"] = [what, now]
        if send or not failed:
            st["proof_told"] = ""
    if send:
        sent = False
        command = str(packs.settings("door").get("command") or "").strip() if "door" in packs.on() else ""
        if command and packs.mode("door") != "off" and lib.approved(command):
            try:
                door = packs.module("door")
                sent = door.tell(door.words(command), "Watch: its own proof failed: " + failed[0], PROVE_WAIT) == 0
            except (OSError, ValueError, subprocess.SubprocessError):
                pass                                    # printed below in any case
        with lib.State("watch") as st:
            st.pop("proof_sending", None)
            if sent:
                st["proof_told"] = what
    noted = told_lines([r for r in results if r[0] and "ahead of the clock" in r[1]])
    return noted + (["The watch's own proof did not pass."] + ["Did not hold: " + w for w in failed] if failed else [])


# ---------- who watches the watch ----------
def unreadable():
    """True when the note of the last look is there and makes no sense."""
    path = lib.home("state", "watch.json")
    try:
        with open(path, "rb") as f:
            st = json.loads(f.read().decode("utf-8"))
        return not (isinstance(st, dict) and all(type(st.get(k, 0)) in (int, float) for k in ("last_look", "since")))
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True


def beat(running=None, looked=True):
    """Note that a look was made now. running: True while the watch runs, False once the person stopped it. A look
    that threw (looked False) is no look: only since when none has worked is kept, for a watch that never looked."""
    with lib.State("watch") as st:
        if looked:
            st["last_look"] = int(time.time())
            st.pop("since", None)
        else:
            st.setdefault("since", int(time.time()))
        if running is not None:
            st["running"] = running


def last_look():
    """(time of the last look or None, whether it was started and not stopped and is dead)."""
    try:
        st = json.loads(lib.read(lib.home("state", "watch.json")))
        at = st.get("last_look")
        age = time.time() - (st["since"] if at is None else at) if st.get("running") is True else 0
        return at, age > DEAD or age < -AHEAD        # a time ahead of the clock says nothing about a living watch
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, False


def health(only_dead=False):
    """One line for the doctor, or at a session's start only when the watch is dead. "" where there is nothing
    to say: the pack off, or the watch never started."""
    again = 'python3 "%s" --project "%s"' % (os.path.join(lib.PLUGIN, "scripts", "watch.py").replace("\\", "/"),
                                             lib.project().replace("\\", "/"))
    if active() and unreadable():
        return ("Watch: its note of the last look cannot be read, so it cannot say whether a watch runs. If you use "
                "the watch: delete %s and start it again in a terminal of your own: %s"
                % (lib.home("state", "watch.json"), again))
    at, dead = last_look() if active() else (None, False)
    if at is None and not dead or only_dead and not dead:
        return ""
    when = None if at is None else datetime.datetime.fromtimestamp(at).strftime("%Y-%m-%d %H:%M")
    if not dead:
        return "Watch: last looked %s." % when
    return ("Watch: not running. %s and was not stopped with Ctrl+C. Start it again in a terminal of your own: %s"
            % ("No look of it has worked" if when is None else "It last looked %s" % when, again))
# rulestop: whole
