#!/usr/bin/env python3
"""Keep a lead agent going: when its handover is whole it is ended, and a fresh one is opened from that handover.
You start this once, in your own terminal, from the project folder, and leave that terminal open.
  relay.py start NAME [NAME ...]   one lead for each name, up to six; each has handovers/NAME.md for its own
      --count 4            conversations opened for each lead, at most
      --hours 4            the whole run, at most
      --quiet-minutes 30   you are told when a lead has shown nothing for this long; it is left running
      --tool 'claude -p --output-format stream-json --verbose'
                           the tool's own command line; the opening words go where {prompt} stands, or at the end
      --tell PROGRAM       run for each thing you should know, with the sentence as its last word
  relay.py stop                    ends every lead and the relay
  relay.py status                  what each lead is doing
A lead stops after two failures in a row; the others go on. It has no keyboard: a question the tool asks is never
answered here. A command line with a switch it knows that answers them ahead is refused; it does not know every
switch, and reads no settings file of your tool. No money limit: that is your tool's."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, os, re, secrets, shlex, shutil, signal, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handover, lib  # noqa: E402

MOST, FAILURES = 6, 2
TOOL = "claude -p --output-format stream-json --verbose"
LIMITS = {"--count": 4, "--hours": 4, "--quiet-minutes": 30}
LINE = re.compile(r"<!-- relay ([A-Za-z0-9_-]+) ([0-9a-f]+) -->")
# the words we know that answer a tool's permission questions ahead of time; another tool may have others
ANSWERS = re.compile(r"(?i)skip-permissions|bypass-?permissions|bypass-approvals|bypass-hook|^--?yolo$|^-y$|^--yes\b|"
                     r"^--full-auto$|^--force$|^-f$|^--allow-all|^--always-approve$|^--approval-mode=yolo$|^--trust-all|^--skip-trust$")
# switches that let some or all actions through unasked, whatever follows them
ALLOWS = re.compile(r"(?i)^(?:--allowed-?tools|--allow-tool|--allow-url|--permission-prompt-tool|--accept-hooks|--auto|"
                    r"--approve-mcps|--trust)$")
# switches that do so with some values only: the values that still ask, or that refuse
ASKS = {"--permission-mode": ("default", "plan", "dontask", "manual"), "--approval-mode": ("default", "plan"),
        "--elevated": ("off", "ask")}
# the same said as a setting, or as a value of any switch
SAID = re.compile(r"""(?i)danger-full-access|approval_policy\s*=\s*\\?["']?never|"defaultMode"\s*:\s*"(?:acceptEdits|auto)"|"""
                  r""""allow"\s*:\s*\[|^[A-Z_]*YOLO[A-Z_]*=""")
GOES_ON = re.compile(r"(?i)^--(?:continue|resume)(?:=|$)")      # an old conversation, perhaps another lead's
GRACE = float(os.environ.get("RULESTOP_RELAY_GRACE") or 20)     # seconds to end by itself after its last line
TICK = float(os.environ.get("RULESTOP_RELAY_TICK") or 0.5)      # the tests set both lower


def at(name):
    return lib.home("state", name)


def out(text):
    """A terminal that has been closed takes no more words, and that may not keep the leads from being ended."""
    try:
        print(text, flush=True)
    except OSError:
        pass


def hold():
    """The relay's lock, or None while another one has it. The system lets go of it when the program ends."""
    os.makedirs(lib.home("state"), exist_ok=True)
    fh = open(at("relay.lock"), "a+", encoding="utf-8")
    try:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except ImportError:
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        return fh
    except OSError:
        fh.close()
        return None


def born(pid):
    """When this process began, as the system says it: a number used again for another program has another time."""
    try:
        r = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=5,
                           env=dict(os.environ, LC_ALL="C"))
        return " ".join(r.stdout.split()) if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def end_group(pid, wait=5):
    """End a lead and what it started. On Windows its whole tree, by the system's own command."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
        return
    for sig, seconds in ((signal.SIGTERM, wait), (signal.SIGKILL, 1)):
        until = time.monotonic() + seconds
        try:
            os.killpg(pid, sig)
            while time.monotonic() < until:
                try:                            # one that has ended and was not yet collected still counts as there
                    os.waitpid(pid, os.WNOHANG)
                except OSError:
                    pass
                os.killpg(pid, 0)
                time.sleep(0.05)
        except OSError:
            return


def left_running():
    """[(name, pid)] of leads that a relay which was itself cut off left behind."""
    try:
        leads = json.loads(lib.read(at("relay.json")) or "{}").get("leads") or []
    except (ValueError, AttributeError):
        return []
    return [(one["name"], one["pid"]) for one in leads
            if one.get("pid") and one.get("born") and born(one["pid"]) == one["born"]]


class Lead:
    def __init__(self, name):
        self.name, self.path = name, handover.path_of(name)
        self.opened = self.failed = 0
        self.process = self.token = self.ready = None
        self.born, self.state, self.trouble = "", "not opened yet", ""

    def body(self):
        try:                                    # read afresh: the file is another program's, and still being written
            with open(handover.at(self.path), encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    def foreign(self):
        """Another lead's name, when its last line stands in this lead's handover."""
        return next((n for n, _ in LINE.findall(self.body()) if n != self.name), None)

    def said(self):
        return "<!-- relay %s %s -->" % (self.name, self.token)


class Relay:
    def __init__(self, leads, tool, limits, tell=None):
        self.leads, self.tool, self.tell = leads, tool, tell
        self.count, self.quiet = limits["--count"], limits["--quiet-minutes"] * 60
        self.until = time.time() + limits["--hours"] * 3600
        self.stopping, self.told, self.kept = None, [], None

    def say(self, text, person=False):
        out("%s %s" % (datetime.datetime.now().strftime("%H:%M"), text))
        if person and self.tell:
            try:
                self.told = [p for p in self.told if p.poll() is None]
                self.told.append(subprocess.Popen(self.tell + [text], stdin=subprocess.DEVNULL,
                                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            except OSError as e:
                out("The --tell program did not run: %s" % (e.strerror or e))

    def keep(self):
        """What status shows, and what stop needs should this program be cut off."""
        now = json.dumps({"leads": [{"name": x.name, "pid": x.process and x.process.pid, "born": x.born,
                                     "opened": x.opened, "state": x.state} for x in self.leads]})
        if now != self.kept:
            try:
                lib.write_whole(at("relay.json"), now)
                self.kept = now
            except OSError as e:
                self.stopping = "stopped: %s" % lib.not_written(e)      # without it a lead could be left behind

    def prompt(self, lead):
        check = '"%s" "%s"' % (sys.executable, os.path.join(lib.PLUGIN, "scripts", "handover.py"))
        first = ("The last conversation ended badly (%s): look at the files and at git before you trust its handover. "
                 % lead.trouble if lead.trouble else "")
        return ("You are the lead named %s in this project. A program opened you and nobody is at the keyboard. Read %s: "
                "it is your handover, notes of an earlier session. It is the only handover that is yours: leave every "
                "other one alone, also when it is shown to you. %sGo on with its next step. Write a question for the "
                "person under Waiting on the person and go on with what does not need the answer. What a check or the "
                "tool refuses stays refused. When your window is nearly full or your answer is about to end, wait for "
                "your helpers, bring every part of %s up to date and run %s check %s until it says the file has every "
                "part. Then, as the very last thing you do, add this line at its end: %s When all of the work is "
                "finished, run %s close %s in place of that."
                % (lead.name, lead.path, first, lead.path, check, lead.name, lead.said(), check, lead.name))

    def open(self, lead):
        other = lead.foreign()
        if other:
            return self.over(lead, "%s holds the last line of the lead %s, so it may be that lead's handover. "
                                   "No conversation is opened from it" % (lead.path, other))
        if not handover.parts(lead.body()).get("Next step"):
            # the start hook gives such a lead the one handover that has a next step, and that is another's
            return self.over(lead, "%s has no next step, so there is nothing to go on from" % lead.path)
        lead.token, lead.ready, lead.was = secrets.token_hex(6), None, lead.body()
        words, prompt = list(self.tool), self.prompt(lead)
        words = [w.replace("{prompt}", prompt) for w in words] if any("{prompt}" in w for w in words) else words + [prompt]
        lead.opened += 1
        lead.log = lib.home("log", "relay-%s-%d.txt" % (lead.name, lead.opened))
        own = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        try:
            os.makedirs(os.path.dirname(lead.log), exist_ok=True)
            with open(os.open(lead.log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as out:
                lead.process = subprocess.Popen(words, cwd=lib.project(), stdin=subprocess.DEVNULL, stdout=out,
                                                stderr=subprocess.STDOUT, env=dict(os.environ, RULESTOP_LEAD=lead.name), **own)
        except OSError as e:
            return self.failure(lead, "it could not be opened: %s" % (e.strerror or e))
        lead.born, lead.state = born(lead.process.pid), "at work"
        lead.seen, lead.since, lead.silent = self.signs(lead), time.monotonic(), False
        self.keep()
        self.say("%s: conversation %d of at most %d opened from %s" % (lead.name, lead.opened, self.count, lead.path))

    def signs(self, lead):
        """What changes while a lead does something we can see: what it prints, and its handover."""
        out = []
        for path in (lead.log, handover.at(lead.path)):
            try:
                s = os.stat(path)
                out.append((s.st_size, s.st_mtime_ns))
            except OSError:
                out.append(None)
        return out

    def end(self, lead):
        if lead.process:
            end_group(lead.process.pid)
            lead.process.poll()
            lead.process, lead.born = None, ""

    def over(self, lead, why, person=True):
        self.end(lead)
        lead.state = "over: " + why
        self.say("%s is over: %s." % (lead.name, why), person)

    def failure(self, lead, why):
        lead.failed += 1
        lead.trouble = why
        self.end(lead)
        if lead.failed >= FAILURES:
            return self.over(lead, "two failures in a row, the last: %s. Look at %s and at .rulestop/log/relay-%s-%d.txt"
                             % (why, lead.path, lead.name, lead.opened))
        lead.state = "between two"
        self.say("%s failed: %s.%s" % (lead.name, why, " One more try." if lead.opened < self.count else ""), True)

    def lacks(self, lead, body):
        """What keeps this from being a whole handover of the conversation that just ran, or None."""
        plain = [handover.parts(LINE.sub("", t)) for t in (body, lead.was)]
        if plain[0] == plain[1]:
            return "it ended without a new handover"
        out = handover.problems(body, lead.path)
        # with several leads in one folder, files not committed may be another's: that alone is no failure
        if len(self.leads) > 1:
            out = [p for p in out if p[0] != "uncommitted"]
        return "its handover is not whole: " + "; ".join(s for _, s in out) if out else None

    def step(self, lead):
        """One look at one lead."""
        if lead.state.startswith("over"):
            return
        if not lead.process:
            if lead.opened >= self.count:
                return self.over(lead, "the limit of %d conversations is reached. The next step stands in %s"
                                 % (self.count, lead.path))
            return self.open(lead)
        ended = lead.process.poll() is not None     # asked before the file is read: what it wrote last is then in it
        body = lead.body()
        finished = handover.CLOSED in body.split("\n")
        lacks = self.lacks(lead, body) if ended and not finished else None
        if not ended:
            if finished or lead.said() in body and not self.lacks(lead, body):
                lead.ready = lead.ready or time.monotonic()
                ended = time.monotonic() - lead.ready >= GRACE
            else:
                lead.ready = None
        if not ended:
            return self.listen(lead)
        code = lead.process.poll()
        self.end(lead)
        if finished:
            return self.over(lead, "it closed its handover, so its work is finished by its own word")
        if lacks:
            return self.failure(lead, lacks + (" (the tool ended with %d)" % code if code else ""))
        lead.failed, lead.trouble, lead.state = 0, "", "between two"
        self.say("%s: the handover is whole, that conversation is ended" % lead.name)
        waits = " ".join(handover.parts(body).get("Waiting on the person", "").split())
        if not re.match(r"(?i)(nothing|none|no)\b", waits):
            self.say("%s has something for you under Waiting on the person in %s" % (lead.name, lead.path), True)

    def listen(self, lead):
        now = self.signs(lead)
        if now != lead.seen:
            lead.seen, lead.since, lead.silent = now, time.monotonic(), False
            lead.state = "at work"
        elif not lead.silent and time.monotonic() - lead.since >= self.quiet:
            lead.silent, lead.state = True, "at work, and silent"
            self.say("%s has shown nothing for %g minutes. It is left running; relay.py stop ends every lead"
                     % (lead.name, self.quiet / 60), True)

    def run(self):
        while not self.stopping:
            if os.path.exists(at("relay-stop")):
                self.stopping = "stopped by relay.py stop"
            elif time.time() >= self.until:
                self.stopping = "the time limit is reached"
            for lead in self.leads if not self.stopping else []:
                try:                                    # trouble with one is no reason to leave the others
                    self.step(lead)
                except Exception as e:
                    self.failure(lead, "%s: %s" % (type(e).__name__, e))
                if self.stopping:
                    break
            self.keep()
            if all(x.state.startswith("over") for x in self.leads):
                break
            time.sleep(0 if self.stopping else TICK)
        for lead in self.leads:
            if not lead.state.startswith("over"):
                cut = lead.process and lead.process.poll() is None
                self.over(lead, self.stopping + (". It was cut off in its work: what it did since its last handover may "
                                                 "not stand in %s" % lead.path if cut else ""))
        self.keep()
        self.say("The relay has ended. Every lead it opened is ended.")
        return 1 if any("two failures" in x.state or "holds the last line" in x.state
                        or "no next step" in x.state for x in self.leads) else 0


def answering(words):
    """The first word of the tool's command line that we know to say yes in the person's place, else None."""
    named = {os.path.splitext(os.path.basename(w))[0].lower() for w in words}
    codex = any(w == "codex" or w.startswith("@openai/codex") for w in words) or "codex" in named
    for i, w in enumerate(words):
        flag, eq, value = w.partition("=")
        value = (value if eq else "".join(words[i + 1:i + 2])).lower()
        short = re.fullmatch(r"-[A-Za-z]{2,}", w)
        if (ANSWERS.search(w) or ALLOWS.search(flag) or SAID.search(w) or w.lower() == "yolo" and i
                or flag in ASKS and value not in ASKS[flag]
                or flag == "--sandbox" and value in ("disabled", "off")
                or codex and (flag in ("-a", "--ask-for-approval") and value == "never" or w == "-anever")
                or short and ("gemini" in named and "y" in w or "cursor-agent" in named and "f" in w)):
            return w
    return None


def options(argv):
    """(names, limits, tool, tell); a word that will not do ends the program before anything is opened."""
    names, limits, tool, tell = [], dict(LIMITS), TOOL, ""
    words = iter(argv)
    for w in words:
        if not w.startswith("-"):
            names.append(w)
            continue
        value = next(words, None)
        if value is None or w not in LIMITS and w not in ("--tool", "--tell"):
            sys.exit("%s: relay.py does not know it, or its value is missing. relay.py --help shows what there is." % w)
        if w in LIMITS:
            try:
                number = int(value) if w == "--count" else float(value)
            except ValueError:
                number = 0
            if not 0 < number < 100000:
                sys.exit("%s takes a number above 0, not %r." % (w, value))
            limits[w] = number
        elif w == "--tool":
            tool = value
        else:
            tell = value
    try:
        split = [shlex.split(t, posix=os.name != "nt") for t in (tool, tell)]
    except ValueError as e:
        sys.exit("--tool or --tell cannot be read: %s." % e)
    if os.name == "nt":                                 # there a backslash is part of a path, and quotes stay on
        split = [[w.strip('"') for w in words] for words in split]
    if not split[0]:
        sys.exit("--tool is empty.")
    said = answering(split[0])
    if said:
        sys.exit("%s answers the tool's permission questions for you. The relay opens no lead with it." % said)
    for w in split[0]:
        if GOES_ON.search(w):
            sys.exit("%s goes on with an old conversation. The relay opens each one fresh." % w)
    for words, flag in zip(split, ("--tool", "--tell")):
        if words:
            found = shutil.which(words[0])
            if not found:
                sys.exit("%s: there is no program %s here." % (flag, words[0]))
            words[0] = os.path.abspath(found)
    return names, limits, split[0], split[1]


def start(argv):
    if os.environ.get("CLAUDECODE") or os.environ.get("RULESTOP_LEAD"):
        print("This is the person's: run it in your own terminal, from the project folder. Not done.")
        return 1
    names, limits, tool, tell = options(argv)
    if not names:
        print("Name a lead: relay.py start NAME.")
        return 2
    if len(names) > MOST:
        print("%d leads: six at most. Past six, see docs/leads.md." % len(names))
        return 2
    for name in names:
        if handover.bad_name([name]):
            print(handover.bad_name([name]))
            return 2
    if not lib.is_set_up():
        print("No checks are set up in this folder, and nobody would be watching. Run scripts/setup.py first.")
        return 1
    leads = [Lead(n) for n in names]
    if len({handover.key(x.path) for x in leads}) < len(leads):
        print("Two of these names lead to one handover file. Each lead needs its own.")
        return 2
    not_ready = []
    for lead in leads:
        found = handover.parts(lead.body())
        if handover.closed(lead.path):
            not_ready.append("%s is closed. handover.py new %s opens it again." % (lead.path, lead.name))
        elif not (found.get("Asked") and found.get("Next step")):
            not_ready.append('%s needs "Asked" and "Next step" filled in. handover.py new %s makes the file.'
                             % (lead.path, lead.name))
    if not_ready:
        print("\n".join(not_ready) + "\nNo lead was opened.")
        return 1
    lock = hold()
    if not lock:
        print("A relay is running in this project already. relay.py status shows it, relay.py stop ends it.")
        return 1
    with lock:
        if left_running():
            print("Leads of an earlier relay are still running: %s. relay.py stop ends them."
                  % ", ".join(n for n, _ in left_running()))
            return 1
        if os.path.exists(at("relay-stop")):
            os.remove(at("relay-stop"))
        relay = Relay(leads, tool, limits, tell)

        def asked(*_):
            relay.stopping = relay.stopping or "stopped by you, or by the terminal closing"
        for sig in ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK"):
            if hasattr(signal, sig):
                signal.signal(getattr(signal, sig), asked)
        print("At most %d conversations for each lead and %g hours in all. relay.py stop ends it. Leave this terminal open."
              % (limits["--count"], limits["--hours"]), flush=True)
        try:
            return relay.run()
        finally:                                        # whatever went wrong here, no lead is left without its relay
            for lead in leads:
                relay.end(lead)


def never_ran():
    """No relay ever ran in this folder, so looking for one has to write nothing."""
    return not os.path.isdir(lib.home("state"))


def stop():
    if never_ran():
        print("No relay is running here.")
        return 0
    lock = hold()
    if not lock:
        lib.write_whole(at("relay-stop"), "stop\n")
        until = time.monotonic() + 15 + 7 * MOST        # each lead has some seconds to end by itself
        while not lock and time.monotonic() < until:
            time.sleep(0.2)
            lock = hold()
        if not lock:
            print("The relay was asked to stop and has not yet. Press Ctrl-C in its terminal.")
            return 1
        said = "Stopped."
    else:
        said = "No relay is running here."
    with lock:
        behind = left_running()
        for name, pid in behind:
            end_group(pid)
        if os.path.exists(at("relay-stop")):
            os.remove(at("relay-stop"))
    print(said + (" Ended what an earlier one left behind: %s." % ", ".join(n for n, _ in behind) if behind else ""))
    return 0


def status():
    if never_ran():
        print("No relay is running here.")
        return 0
    lock = hold()
    print("No relay is running here." if lock else "The relay is running.")
    if lock:
        lock.close()
    try:
        leads = json.loads(lib.read(at("relay.json")) or "{}").get("leads") or []
    except (ValueError, AttributeError):
        leads = []
    for one in leads:
        print("%s: %s (conversations opened: %s)" % (one.get("name"), one.get("state"), one.get("opened")))
    return 0


def main(argv):
    if "--help" in argv or "-h" in argv or argv == ["help"]:
        print(__doc__)
        return 0
    if argv[:1] == ["start"]:
        return start(argv[1:])
    if argv in (["stop"], ["status"]):
        return stop() if argv == ["stop"] else status()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
