#!/usr/bin/env python3
"""Jobs for many agents at once: one taker for each job, orders in one file for each helper, and a lead that clears
its window only when told.

  company.py init [--yes]        ask a few questions and write company/ into the project; writes over nothing
  company.py team [--yes]        the whole team with one command; shows what it will write, writes after a yes
  company.py claim JOB --by NAME          take a job; of several at once, one gets it (the others end with 1)
  company.py claims                       every claim, with its age; old ones are marked and stay
  company.py free JOB                     give a claim back: a person at a terminal, who is asked first
  company.py order NAME JOB TEXT          add an order to NAME's file
  company.py next NAME                    NAME's first open order, from NAME's file alone
  company.py take NAME JOB                claim the job of an order and mark it taken
  company.py done NAME JOB --proof TEXT   mark it done, with what was run and seen
  company.py may-clear NAME --by WHO      tell a lead that it may clear its window: a person at a terminal, or the
                                          member it answers to, from that member's marked worktree
  company.py iam NAME                     mark this worktree as NAME's
  company.py clear NAME                   the lead's last step: checks, then prints READY TO CLEAR
  company.py member                       set up one new member and print the first message to give
  company.py check                        name what each member still lacks
  company.py report JOB FILE              keep a job's report with its claim
  company.py reports                      show every report
  company.py share REMOTE                 keep the records on branches of this remote, for separate clones

The folder company/ lies in the top folder of the project's first checkout, so all worktrees of one clone share it.
Separate clones, or computers, do only after share. Nothing here starts, ends or clears anything. A name has letters, digits, dots,
dashes and underlines; capitals and small letters are the same name."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, json, os, re, stat, subprocess, sys, time

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "company")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
DEFAULTS = {"leads": ["lead"], "helpers": ["helper-1", "helper-2"], "old_after_hours": 4, "pushed_first": True}
QUESTIONS = (("leads", "Names of your leads"), ("helpers", "Names of your helpers"),
             ("old_after_hours", "After how many hours is a claim called old"),
             ("pushed_first", "Must a lead's work be pushed before it clears (yes or no)"))
LAST = "READY TO CLEAR"


class Wrong(Exception):
    pass


def git(*args):
    """What git printed, or None where there is no git or it said no. No program named by the folder is run."""
    try:
        r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull] + list(args),
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def top():
    common = git("rev-parse", "--git-common-dir")
    if common and os.path.basename(os.path.abspath(common)) == ".git":
        return os.path.dirname(os.path.abspath(common))
    return git("rev-parse", "--show-toplevel") or os.getcwd()


def folder(*parts):
    return os.path.join(top(), "company", *parts)


def name(word):
    low = word.lower()
    if not NAME.fullmatch(low):
        raise Wrong("Not a name: %r. Use letters, digits, dots, dashes and underlines." % word)
    return low


def plain(text):
    """Words another agent wrote, without control signs, so that none reaches the terminal."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", str(text))


def settings():
    try:
        with open(folder("company.json"), encoding="utf-8") as f:
            return dict(DEFAULTS, **json.load(f))
    except FileNotFoundError:
        return DEFAULTS
    except (ValueError, TypeError):
        raise Wrong("company/company.json cannot be read. Mend it, or move it away and run init.")


def new_file(path, text):
    """Make the file whole, only where there is none. False: it was there."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part = "%s.%d.part" % (path, os.getpid())
    with open(part, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        os.link(part, path)              # takes the name in one step, and fails where it is taken
    except FileExistsError:
        return False
    except OSError:                      # a disk without hard links
        try:
            with open(path, "x", encoding="utf-8") as f:
                f.write(text)
        except FileExistsError:
            return False
        except OSError:
            with contextlib.suppress(OSError):
                os.remove(path)          # half a file is never left to be read as a whole one
            raise
    finally:
        os.remove(part)
    return True


def write_whole(path, text):
    """All of the new text or none of it: it is written beside the file and only then put in its place, so on a full
    disk what was there stays. This program runs with no other of ours beside it, so it has its own."""
    real = os.path.realpath(path)
    os.makedirs(os.path.dirname(real), exist_ok=True)
    part = "%s.%d.part" % (real, os.getpid())
    try:
        with open(part, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(real):
            os.chmod(part, stat.S_IMODE(os.stat(real).st_mode))
        os.replace(part, real)
    finally:
        with contextlib.suppress(OSError):
            os.remove(part)


def template(file):
    with open(os.path.join(TEMPLATES, file), encoding="utf-8") as f:
        return f.read()


def command():
    """This program as one line to paste: a helper in another tool has no $R."""
    return 'python3 "%s"' % os.path.abspath(__file__).replace("\\", "/")


def orders_head(who):
    return template("orders.md").replace("{name}", who).replace("{run}", command())


def named_command(text):
    """The command an orders file gives: its last such line. Lines of an order or a proof do not count."""
    found = None
    for line in text.splitlines():
        if not line.startswith((">", "done: ")):
            said = re.search(r"short for: `([^`]+)`", line)
            found = said.group(1) if said else found
    return found


def company_files(got):
    """(name under company/, text) of every file a new company has."""
    files = [("company.json", json.dumps(got, indent=2) + "\n"), ("LEAD-WINDOW.md", template("lead-window.md")),
             (".gitignore", "claims/\norders/\nmembers/\nreports/\nmay-clear-*\nPROGRAM.txt\n")]
    return files + [("orders/%s.md" % h, orders_head(h)) for h in got["helpers"]]


def write_company(got):
    """Write company/, over nothing. The names of the files it made that belong in a commit."""
    made_here = []
    for path, text in company_files(got):
        made = new_file(folder(*path.split("/")), text)
        print("%s company/%s" % ("wrote" if made else "kept, it was there:", path))
        if made and not path.startswith("orders/"):
            made_here.append(path)
    # a file from before the program moved: a later line replaces the earlier, and nothing in it is written over
    for file in list_records("orders"):
        if file.endswith(".md"):
            old = named_command(read_record("orders/%s" % file) or "")
            if old != command():
                add(file[:-3], "\n`company.py` is now short for: `%s` (this replaces the line before).\n" % command())
                print("told company/orders/%s where the program is now." % file)
    # this computer's own path, so it is kept out of git and written anew each time
    write_whole(folder("PROGRAM.txt"), "`company.py` in these files is short for: `%s`\n" % command())
    return made_here


def init(yes):
    if not yes and not sys.stdin.isatty():
        raise Wrong("Nobody to ask here, so nothing is written. Run it in your own terminal, or add --yes to take %s."
                    % json.dumps(dict(DEFAULTS, pushed_first=git("remote") != "")))
    # a project of git with no remote has nowhere to push to, so there the answer chosen beforehand is no
    start = dict(DEFAULTS, pushed_first=git("remote") != "")
    got = dict(start)
    if not yes:
        for key, question in QUESTIONS:
            old = start[key]
            shown = ", ".join(old) if isinstance(old, list) else ("no", "yes")[old] if isinstance(old, bool) else old
            word = input("%s [%s]: " % (question, shown)).strip()
            if not word:
                continue
            if isinstance(old, list):
                got[key] = [name(w) for w in re.split(r"[,\s]+", word) if w]
            elif isinstance(old, bool):
                if word.lower() not in ("yes", "no", "y", "n"):
                    raise Wrong("Say yes or no. Nothing is written.")
                got[key] = word.lower().startswith("y")
            elif word.isdigit() and int(word):
                got[key] = int(word)
            else:
                raise Wrong("Hours are a whole number above 0. Nothing is written.")
    write_company(got)
    print("Read company/LEAD-WINDOW.md to each lead: %s." % ", ".join(got["leads"]))


# The storage seam: everything the company keeps goes through these, by a name under company/ with "/" between parts.
def shared():
    """Where company.json says "shared": the records on that remote's branches, in place of the files here."""
    remote = settings().get("shared")
    if not remote:
        return None
    import company_shared
    return company_shared.Shared(remote, Wrong)


def read_record(rel):
    """The text of a record, or None where there is none."""
    if shared():
        return shared().read(rel)
    try:
        with open(folder(*rel.split("/")), encoding="utf-8", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return None


def write_record(rel, text, only_new=True):
    """Write a record whole. With only_new, only where there is none; False: it was there."""
    if shared():
        return shared().write(rel, text, only_new)
    path = folder(*rel.split("/"))
    if only_new:
        return new_file(path, text)
    write_whole(path, text)
    return True


HOLDING = []                             # not empty while this run holds the records


@contextlib.contextmanager
def held():
    """One run at a time between reading a record and writing it, among all who use this company/ folder."""
    if HOLDING:
        yield
        return
    # shared records leave nothing in company/, so the lock goes into git's own folder, which all worktrees have
    path = os.path.abspath(os.path.join(git("rev-parse", "--git-common-dir"), "rulestop-held")) if shared() \
        else folder("claims", ".held")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "ab") as f:          # held until the file is closed
        try:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        except ImportError:              # Windows: one byte is locked; after ten seconds it says so and writes nothing
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        HOLDING.append(True)
        try:
            yield
        finally:
            HOLDING.pop()


def change_record(rel, edit, head=""):
    """Write edit(old text) in place of a record, made from head when there is none. The new text is there whole or
    the old one stays, and nobody else's change comes between the reading and the writing."""
    if shared():
        return shared().change_text(rel, edit, head)
    with held():
        old = read_record(rel)
        write_whole(folder(*rel.split("/")), edit(head if old is None else old))


def append_record(rel, text, head=""):
    """Add to a record, made with head when there is none. Only ever added to, so nobody's lines are written over."""
    change_record(rel, lambda old: grown(old, text), head)


# an orders file that stops in the middle of an order's line lost its end: the order there is not handed out, and
# this line keeps saying so after more is added below it
CUT = "cut: the order above lost its end"


def mid_line(text):
    return bool(text) and not text.endswith("\n") and text.splitlines()[-1].startswith((">", "## "))


def grown(old, text):
    """old with text on lines of its own after it."""
    if old and not old.endswith("\n"):
        old += "\n" + (CUT + "\n" if mid_line(old) else "")
    return old + text


def list_records(sub):
    """The file names in one part of company/, sorted."""
    if shared():
        return shared().list(sub)
    try:
        return sorted(f for f in os.listdir(folder(sub)) if not f.endswith(".part"))
    except FileNotFoundError:
        return []


def remove_record(rel):
    """False: it was not there, so somebody else took it away first."""
    if shared():
        return shared().remove(rel)
    try:
        os.remove(folder(*rel.split("/")))
    except FileNotFoundError:
        return False
    return True


def claim_of(job):
    """The claim, or None where there is none. A damaged one still holds the job, by "?"."""
    try:
        text = read_record("claims/%s.json" % job)
        if text is None:
            return None
        had = json.loads(text)
        by = " ".join(plain(had["by"]).split())
        return dict(had, by=by, at=float(had["at"]), done=bool(had["done"]))
    except (ValueError, KeyError, TypeError):
        return {"by": "?", "at": 0, "done": False}


def claim_jobs():
    return [f[:-5] for f in list_records("claims") if f.endswith(".json")]


def claim(job, by):
    if not write_record("claims/%s.json" % job, json.dumps({"by": by, "at": time.time(), "done": False})):
        had = claim_of(job) or {}
        raise Wrong("%s is %s by %s. Take another job." % (job, "done" if had.get("done") else "taken", had.get("by")))


def claims():
    jobs = claim_jobs()
    limit = settings()["old_after_hours"]
    for job in jobs:
        had = claim_of(job)
        if had is None:
            continue
        hours = (time.time() - had["at"]) / 3600
        mark = "done" if had["done"] else ("OLD, ask before you free it" if hours > limit else "taken")
        print("%s  %s  %.1f h  %s" % (job, had["by"], hours, mark))
    if not jobs:
        print("No claims.")


def free(job):
    had = claim_of(job)
    if had is None:
        raise Wrong("Nobody holds %s." % job)
    if not sys.stdin.isatty():
        raise Wrong("Only a person at a terminal frees a claim. %s holds %s." % (had["by"], job))
    print("%s holds %s%s. If that agent is still at work, two will do this job." %
          (had["by"], job, " and marked it done" if had["done"] else ""))
    if input("Type yes to free it: ").strip().lower() != "yes":
        raise Wrong("Left as it was.")
    with held():
        if claim_of(job) != had:
            raise Wrong("Left as it is: the claim on %s changed while you were asked. Look again: company.py claims" % job)
        # before the claim goes, so that whoever takes the job next writes its own "done:" after this line
        for file in list_records("orders"):
            if file.endswith(".md") and job in orders(file[:-3])[0]:
                add(file[:-3], "freed: %s | %s\n" % (job, now()))
        remove_record("claims/%s.json" % job)
    print("Freed %s." % job)


def orders(who):
    """(jobs in the order given, the text of each, jobs marked done, jobs cut off) from one helper's file."""
    return parse(read_record("orders/%s.md" % who) or "")


def parse(text):
    lines = text.splitlines()
    jobs, texts, done, cut, now = [], {}, set(), set(), None
    for line in lines:
        if line.startswith("## "):
            now = line[3:].strip().lower()
            jobs.append(now)
            texts[now] = []
        elif line.startswith(">") and now:
            texts[now].append(line[1:].strip())
        elif line.startswith("done: "):
            done.add(line[6:].split("|")[0].strip().lower())
        elif line.startswith("freed: "):
            done.discard(line[7:].split("|")[0].strip().lower())
        elif line == CUT and now:
            cut.add(now)
    if now and mid_line(text):
        cut.add(now)
    return jobs, texts, done, cut


def add(who, text):
    append_record("orders/%s.md" % who, text, orders_head(who))


def order(who, job, text):
    taken = "Not added: %s already has an order %s. Give a new one a new name." % (who, job)
    if job in orders(who)[0]:
        raise Wrong(taken)
    had = claim_of(job)
    if had is not None:
        raise Wrong("Not added: %s is %s by %s, so next would never offer it. Give it a new name, or a person frees it "
                    "first: company.py free %s" % (job, "done" if had.get("done") else "taken", had.get("by"), job))
    block = "\n## %s\n%s\n" % (job, "\n".join("> " + line for line in text.splitlines()))

    def with_it(old):
        if job in parse(old)[0]:              # somebody added it since the look above
            raise Wrong(taken)
        return grown(old, block)
    change_record("orders/%s.md" % who, with_it, orders_head(who))
    print("Added %s to company/orders/%s.md." % (job, who))


def next_order(who):
    offer(who)
    named = named_command(read_record("orders/%s.md" % who) or "")
    if named and named != command():       # said last: the first line is the job
        print("Note: company/orders/%s.md gives the command `%s`, but this is `%s`. After an update, run the new one "
              "once: %s init --yes" % (who, named, command(), command()))


def offer(who):
    jobs, texts, done, cut = orders(who)
    lost = ["%s is cut off in company/orders/%s.md, so it is not handed out. The lead gives it again under a new name."
            % (j, who) for j in jobs if j in cut and j not in done]
    for job in jobs:
        if job not in done and job not in cut and claim_of(job) is None:
            print(plain("\n".join([job] + texts[job] + lost)))
            return
    for line in lost:
        print(plain(line))
    mine = [j for j in jobs if j not in done and (claim_of(j) or {}).get("by") == who]
    print("No open order.%s" % (" You still hold: %s." % ", ".join(mine) if mine else ""))


def now():
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())


def note(who, line, stands):
    """The line in the orders file that follows a claim. Shared, it is a second push: say what stands if it fails."""
    try:
        add(who, line)
    except Wrong:
        if not shared():
            raise
        print("%s. Only the note in the orders file could not be written; do not repeat this." % stands)


def report(job, file):
    if claim_of(job) is None:
        raise Wrong("Nobody holds %s. Take it first, then report." % job)
    try:
        with open(file, encoding="utf-8") as f:
            text = f.read(200001)
    except UnicodeDecodeError:
        raise Wrong("%s is not text. Nothing is written." % file)
    if not text.strip() or len(text) > 200000:
        raise Wrong("A report has some text, and at most 200000 letters. Nothing is written.")
    write_record("reports/%s.md" % job, text, only_new=False)
    print("The report on %s is kept." % job)


def reports():
    found = [f[:-3] for f in list_records("reports") if f.endswith(".md")]
    for job in found:
        text = read_record("reports/%s.md" % job) or ""
        # another agent wrote it: no control signs reach the terminal
        print("== %s, by %s\n%s" % (job, (claim_of(job) or {}).get("by", "?"), plain(text).rstrip()))
    if not found:
        print("No reports.")


def share(remote):
    if remote and (remote.startswith("-") or remote not in (git("remote") or "").split()):
        raise Wrong("This clone has no remote called %r. Nothing is written." % remote)
    got = dict(settings(), shared=remote)
    os.makedirs(folder(), exist_ok=True)
    write_whole(folder("company.json"), json.dumps(got, indent=2) + "\n")
    print("Shared through %s." % remote if remote else "No longer shared.")
    print("Commit and push company/company.json: a clone without it claims for itself alone. Records made before "
          "this are not moved.")


def take(who, job):
    jobs, _, _, cut = orders(who)
    if job not in jobs:
        raise Wrong("%s has no order %s." % (who, job))
    if job in cut:
        raise Wrong("%s is cut off in company/orders/%s.md, so it is not taken. Ask the lead for it again, under a new "
                    "name." % (job, who))
    claim(job, who)
    note(who, "taken: %s | %s\n" % (job, now()), "%s is claimed for you" % job)
    print("%s is yours." % job)


def done(who, job, proof):
    proof = " ".join(proof.split())
    if len(proof) < 8 or proof.lower().strip(" .!") in ("all done", "finished", "it works", "completed"):
        raise Wrong("That is no proof. Say what you ran and what you saw, or name the commit.")
    with held():
        had = claim_of(job)
        if not had or had["by"] != who or had["done"]:
            raise Wrong("%s does not hold %s open. Take it first." % (who, job))
        write_record("claims/%s.json" % job, json.dumps(dict(had, done=True, proof=proof)), only_new=False)
    note(who, "done: %s | %s | %s\n" % (job, now(), proof), "%s is marked done on its claim, with the proof" % job)
    print("%s is done. The claim stays, so the job is not given out again." % job)


def mark_file():
    """This worktree's own note of whose it is, in its own git dir. None where there is no git."""
    where = git("rev-parse", "--git-dir")
    return os.path.join(os.path.abspath(where), "rulestop-member") if where else None


def marked():
    path = mark_file()
    if path is None:
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def iam(who):
    path = mark_file()
    if path is None:
        raise Wrong("This folder is not in a git project, so it cannot be marked.")
    had = marked()
    if had is not None and had != who:
        if not sys.stdin.isatty():
            raise Wrong("This worktree is marked as %s. Only a person at a terminal changes that." % had)
        print("This worktree is marked as %s." % had)
        if input("Type yes to make it %s: " % who).strip().lower() != "yes":
            raise Wrong("Left as it was.")
    write_whole(path, who + "\n")
    print("This worktree is %s's." % who)


def answers_to(who):
    """Whom NAME's member record says it answers to, or None."""
    try:
        return str(json.loads(read_record("members/%s.json" % who) or "")["answers_to"]).lower()
    except (ValueError, KeyError, TypeError):
        return None


def may_clear(who, by):
    if who == by:
        raise Wrong("A lead does not tell itself. The person or the lead above it does.")
    if sys.stdin.isatty():
        print("This lets %s clear its window, in the name of %s." % (who, by))
        if input("Type yes to say so: ").strip().lower() != "yes":
            raise Wrong("Nothing was told.")
    elif marked() != by or answers_to(who) != by:
        raise Wrong("Not told. A person runs this in their own terminal; or %s runs it from its own worktree (marked "
                    "there with company.py iam %s), and company/members/%s.json must say that %s answers to %s."
                    % (by, by, who, who, by))
    write_record("may-clear-" + who, "%s, %s\n" % (by, now()))
    print("%s may clear its window once its work is written down." % who)


def clear(who):
    if read_record("may-clear-" + who) is None:
        raise Wrong("Nobody told %s to clear its window. Go on, and keep your notes up to date." % who)
    pushed = settings()["pushed_first"]
    if pushed or git("rev-parse", "--git-dir"):    # commits are asked for in any project of git
        # --no-optional-locks and no submodules: status is only asked, and runs no program of a submodule
        changed = git("--no-optional-locks", "status", "--porcelain", "--untracked-files=normal",
                      "--ignore-submodules=all")
        named = git("config", "--show-scope", "--get-regexp", r"^filter\..*\.(clean|process)$") or ""
        if any(line.split()[0] in ("local", "worktree") for line in named.splitlines()):
            raise Wrong("This folder's own git settings name filter programs, so git is not asked what is committed. Look yourself and "
                        "push; the person can then clear you by saying so.")
        if changed is None:
            raise Wrong("Git cannot say what is committed here. Nothing is known to be pushed.")
        if changed:
            raise Wrong("Not ready: commit first.\n" + changed)
        # an upstream that is a branch of this clone has been pushed nowhere
        upstream = git("rev-parse", "--symbolic-full-name", "@{upstream}") or ""
        if pushed and not (upstream.startswith("refs/remotes/") and git("rev-list", "--count", "@{upstream}..HEAD") == "0"):
            raise Wrong("Not ready: push first. This branch has commits its upstream has not, or has no upstream.")
    if not remove_record("may-clear-" + who):
        raise Wrong("The word to clear %s was used just now. Go on." % who)
    print("Checked. End your answer with the next line and nothing after it.\n" + LAST)


# command: (the words it takes, the option it must have, what runs it)
COMMANDS = {"claim": ("n", "--by", claim), "claims": ("", None, claims), "free": ("n", None, free),
            "order": ("nnt", None, order), "next": ("n", None, next_order), "take": ("nn", None, take),
            "done": ("nn", "--proof", done), "report": ("nt", None, report),
            "reports": ("", None, reports), "share": ("t", None, share),
            "may-clear": ("n", "--by", may_clear), "clear": ("n", None, clear), "iam": ("n", None, iam)}


def run(argv):
    if not argv or "-h" in argv[:3] or "--help" in argv[:3]:
        print(__doc__)
        return
    command, rest = argv[0], argv[1:]
    if command == "init" and rest in ([], ["--yes"]):
        return init(bool(rest))
    if command == "team":
        sys.modules.setdefault("company", sys.modules[__name__])
        import company_team
        return company_team.team(rest)
    if command in ("member", "check"):
        sys.modules.setdefault("company", sys.modules[__name__])    # so that both know one Wrong
        import company_members
        if command == "member":
            return company_members.member(rest)
        if not rest:
            return company_members.check()
    if command not in COMMANDS:
        raise Wrong("Not known: %s. See company.py --help." % " ".join(argv))
    kinds, option, call = COMMANDS[command]
    value = None
    if option:
        if len(rest) != len(kinds) + 2 or rest[-2] != option:
            raise Wrong("%s wants %s at the end, with its value. See company.py --help." % (command, option))
        rest, value = rest[:-2], rest[-1]
    if len(rest) != len(kinds):
        raise Wrong("%s takes %d words. See company.py --help." % (command, len(kinds)))
    words = [name(w) if k == "n" else w for k, w in zip(kinds, rest)]
    if option:
        words.append(name(value) if option == "--by" else value)
    call(*words)


if __name__ == "__main__":
    try:
        run(sys.argv[1:])
    except Wrong as e:
        print(e)
        sys.exit(1)
    except (OSError, EOFError) as e:
        print("Could not do it: %s" % e)
        sys.exit(1)
# rulestop: whole
