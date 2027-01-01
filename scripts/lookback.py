#!/usr/bin/env python3
"""Looks back over the past sessions Claude Code kept of this project, on this computer. It reads them and no
more: nothing is sent anywhere, no model is asked, and no file is written unless you name one with --out.

    python3 lookback.py                      what you corrected, and what was refused, more than once
    python3 lookback.py --try '<a check>'    which past actions that check would have stopped"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, builtins, functools, json, os, re, stat, sys, time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard, lib, packs, shell, ways, would  # noqa: E402

SECONDS = 30
CHUNK, LONGEST = 64 << 10, 4 << 20          # a longer line is left unread, and counted
SHOWN, LISTED = 40, 10
DENIED = ("permission-rule", "user-rejected", "automode-blocked")
DENIED_TEXT = re.compile(r"(PreToolUse:\S+ hook (blocking )?error|The user doesn't want to proceed with this tool use|"
                         r"Permission to use [^\n]{0,400}has been denied|[A-Z]\w+ stopped: [^\n]*What to do:)")
STOPPED = re.compile(r"[A-Z]\w+ stopped: .*?(?=\s*What to do:|\n|$)")
COMMON = frozenset("""a again all already an and are as at be but did do does don't dont for from have i if in is it
its just me my no not now of on once or please said so still that the them this to told use was we were what when with
wrong you your""".split())


def clean(text, most=200):
    """One line with keys and passwords blanked and nothing that steers a terminal."""
    lines = [lib.shown(x) for x in lib.mask(str(text)[:20000]).split("\n")]
    text = " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", " ", " ; ".join(lines)).split())
    return text if len(text) <= most else text[:most - 3] + "..."


# ---------- the files ----------
def claude_home():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def folders():
    top = lib.project()
    names = {re.sub(r"[^a-zA-Z0-9]", "-", p) for p in (top, os.path.realpath(top))}
    return [os.path.join(claude_home(), "projects", n) for n in sorted(names)]


def files():
    """[(last written, size, path)] of this project's sessions and their helpers', newest first. No links."""
    out = []
    for top in folders():
        for folder, _, names in os.walk(top):
            for name in names:
                path = os.path.join(folder, name)
                try:
                    s = os.lstat(path)
                except OSError:
                    continue
                if name.endswith(".jsonl") and stat.S_ISREG(s.st_mode):
                    out.append((s.st_mtime, s.st_size, path))
    return sorted(out, reverse=True)


def backwards(path, late, skipped):
    """The file's lines, last first. Gives up, saying None, when the time is over."""
    with open(path, "rb") as f:
        at, rest, long = f.seek(0, os.SEEK_END), b"", False
        while at > 0:
            if late():
                yield None
                return
            n = min(CHUNK, at)
            at -= n
            f.seek(at)
            parts = (f.read(n) + rest).split(b"\n")
            if long and len(parts) > 1:                  # the start of the long line is here: leave all of it out
                parts.pop()
                long = False
            rest = parts.pop(0)
            for part in reversed(parts):
                if late():
                    yield None
                    return
                yield part
            if long or len(rest) > LONGEST:
                skipped[0] += not long
                rest, long = b"", True
        if not long:
            yield rest


@functools.lru_cache(maxsize=4096)                # asked once for each folder, not once for each line
def inside(cwd):
    if not isinstance(cwd, str) or not cwd:
        return True
    a, b = (os.path.normcase(os.path.realpath(x)) for x in (cwd, lib.project()))
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


class Past:
    """What the sessions hold, newest first, each thing once however many files copy it."""

    def __init__(self, seconds):
        self.end = time.monotonic() + seconds
        self.seen, self.results, self.unmatched = set(), {}, {}
        self.files, self.unread, self.size_unread, self.total, self.bad = 0, 0, 0, 0, 0
        self.long = [0]

    def late(self):
        return time.monotonic() >= self.end

    def entries(self):
        found = files()
        self.total = len(found)
        for _, size, path in found:
            done = not self.late()
            if done:
                try:
                    for raw in backwards(path, self.late, self.long):
                        if raw is None:
                            done = False
                            break
                        if b'"user"' not in raw and b'"assistant"' not in raw:
                            continue
                        try:
                            e = json.loads(raw.decode("utf-8", "replace"))
                            cwd = e.get("cwd")
                            if e["type"] in ("user", "assistant") and (not isinstance(cwd, str) or inside(cwd)):
                                yield e
                        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                            self.bad += 1
                except OSError:
                    done = False
            if done:
                self.files += 1
            else:
                self.unread += 1
                self.size_unread += size

    def once(self, *key):
        if key in self.seen:
            return False
        self.seen.add(key)
        return True

    def read(self):
        """("said", date, text) for a message of the person's, ("did", date, id, tool, input, cwd) for an action.
        self.results holds how each action ended: read before the action itself, as the file goes backwards."""
        for e in self.entries():
            message = e.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
            day = str(e.get("timestamp") or "")[:10] or "no date"
            for b in blocks:
                ident = b.get("tool_use_id") if b.get("type") == "tool_result" else None
                if isinstance(ident, str) and ident not in self.results:
                    body = b.get("content")
                    if isinstance(body, list):
                        body = " ".join(str(x.get("text") or "") for x in body[:3] if isinstance(x, dict))
                    body, kind, state = str(body or "")[:2000], e.get("toolDenialKind"), "ran"
                    if b.get("is_error") is True:
                        refused = kind in DENIED if kind else DENIED_TEXT.match(body)
                        state = "refused then" if refused else "failed"
                    self.results[ident] = (state, body if state == "refused then" else "", kind, day)
            if e["type"] == "assistant":
                for b in blocks:
                    name, ti = b.get("name"), b.get("input")
                    if b.get("type") == "tool_use" and isinstance(name, str) and isinstance(ti, dict):
                        ident = b.get("id") if isinstance(b.get("id"), str) else None
                        if self.once("did", ident or (day, name, json.dumps(ti, sort_keys=True))):
                            yield "did", day, ident, name, ti, e.get("cwd") or lib.project()
                continue
            if any(e.get(k) for k in ("isSidechain", "isMeta", "isCompactSummary", "toolUseResult")) \
                    or any(b.get("type") == "tool_result" for b in blocks):
                continue
            text = content if isinstance(content, str) else "\n".join(
                str(b.get("text") or "") for b in blocks if b.get("type") == "text")
            stamp = e.get("timestamp")
            if text and self.once("said", stamp or e.get("uuid"), text):
                yield "said", day, text

    def not_read(self):
        out = []
        if self.unread:
            out.append("Not read: the time limit was reached or a file would not open, leaving %d of %d files "
                       "(%.1f MB) unread or read only in part, the oldest last. --seconds N gives more time."
                       % (self.unread, self.total, self.size_unread / 1e6))
        if self.long[0]:
            out.append("Not read: %d lines longer than %d MB." % (self.long[0], LONGEST >> 20))
        if self.bad:
            out.append("Left out: %d lines that could not be read." % self.bad)
        return out

    def head(self):
        if not self.total:
            return ["No past sessions of this project were found under %s." % clean(folders()[0])]
        return ["Read: %d of %d session files of this project, newest first." % (self.files, self.total)]


FOOT = ["Claude Code's records of this folder only: Codex's and other tools' sessions are not read, nor are sessions "
        "started in a folder inside this one. Nothing was sent anywhere."]


# ---------- what was corrected and refused ----------
def about(text, words):
    """The words that say what a correction is about."""
    text = lib.mask(text).lower().replace("\u2019", "'")
    for w in words:
        text = text.replace(str(w).lower(), " ")
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w
            for w in re.findall(r"[a-z0-9']{2,}", text) if w not in COMMON}


def group(items):
    """[[(date, text, words)]]: put together when half or more of their words are shared, or they are the same message
    but for capitals and spaces."""
    out = []
    for item in items:
        for g in out:
            a, b = item[2], g[0][2]
            if " ".join(item[1].lower().split()) == " ".join(g[0][1].lower().split()) or \
                    a and b and len(a & b) >= min(2, len(a), len(b)) and len(a & b) * 2 >= len(a | b):
                g.append(item)
                break
        else:
            out.append([item])
    return sorted(out, key=len, reverse=True)


def head_of(tool, ti):
    what = ti.get("command") if tool in ("Bash", "PowerShell") else ti.get("file_path")
    return " ".join([tool] + str(what or "").split()[:3])


def report(past):
    words = packs.settings("slips").get("correction_words") or []
    correction = packs.module("slips").correction
    said, refused, heads = [], {}, {}
    for item in past.read():
        if item[0] == "said":
            if correction(item[2], words):
                said.append((item[1], clean(item[2], 160), about(item[2], words)))
        elif item[2] in past.results and past.results[item[2]][0] == "refused then":
            heads[item[2]] = head_of(item[3], item[4])
    for ident, (state, body, kind, day) in past.results.items():
        if state != "refused then":
            continue
        found = STOPPED.search(body)
        if found and kind != "user-rejected":
            key = clean(found.group(0), 160)
        else:
            who = "you said no to" if kind == "user-rejected" or "doesn't want to proceed" in body else "refused"
            key = "%s: %s" % (who, clean(heads.get(ident, "an action that was not read"), 100))
        refused.setdefault(key, []).append(day)
    groups = group(said)
    out = past.head() + ["", "Corrected more than once (messages with the slips pack's correction words, put together "
                             "when they share words):"]
    many = [g for g in groups if len(g) > 1]
    for n, g in enumerate(many[:LISTED], 1):
        days = sorted(x[0] for x in g)
        out.append("%d. %d times, %s to %s" % (n, len(g), days[0], days[-1]))
        out += ['   "%s"' % x for x in list(dict.fromkeys(x[1] for x in g))[:3]]
    if not many:
        out.append("None.")
    single = [g[0] for g in groups if len(g) == 1]
    if single:
        out.append("Said once in these words (%d; the same thing may be here in other words):" % len(single))
        out += ['- %s "%s"' % (d, t) for d, t, _ in single[:LISTED]]
    out += ["", "Refused more than once:"]
    again = sorted((v for v in refused.items() if len(v[1]) > 1), key=lambda v: len(v[1]), reverse=True)
    for n, (key, days) in enumerate(again[:LISTED], 1):
        out.append("%d. %d times, %s to %s: %s" % (n, len(days), min(days), max(days), key))
    if not again:
        out.append("None.")
    for name, total in (("corrections", len(many)), ("refusals", len(again))):
        if total > LISTED:
            out.append("%d more repeated %s are not listed." % (total - LISTED, name))
    return out + [""] + past.not_read() + FOOT


# ---------- a check, tried on the past ----------
def entry_of(text):
    c = json.loads(text)
    if not isinstance(c, dict) or not (ways.is_form(c) or isinstance(c.get("match"), str) and c["match"]
                                       or guard.names_calls(c)):
        raise ValueError('it needs a "match", or one of the plain forms')
    if ways.is_form(c) and ways.mistake(c):
        raise ValueError(ways.mistake(c))
    re.compile(c.get("match") or "")
    re.compile(c.get("tool") or "Bash")
    return dict({"name": "tried", "reason": "-", "fix": "-"}, **c)


def doubt(c, tool, ti, cwd):
    """Why this stop looks wrong, or None."""
    if tool in ("Read", "Grep", "Glob"):
        return "it only reads"
    if tool != "Bash":
        return None
    cmd = str(ti.get("command") or "")
    if shell.only_reads(cmd, cwd):
        return "it only reads"
    bare = re.sub(r"\"(?:\\.|[^\"\\])*\"|'[^']*'", '""', cmd)
    if not ways.is_form(c) and bare != cmd and not re.search(c["match"], bare):
        return "the words are only inside quoted text"


def tried(past, c):
    hits, judged, failed = [], 0, 0
    for item in past.read():
        if item[0] != "did":
            continue
        _, day, ident, tool, ti, cwd = item
        d = {"tool_name": tool, "tool_input": ti, "cwd": cwd}
        try:
            judged += 1
            calls = [(d, ti, tool)] + guard.forms(d, ti, tool)
            if any(guard.own_hit(c, *call) for call in calls):
                state = past.results.get(ident, ("result not given",))[0]
                what = ti.get("command") if tool in ("Bash", "PowerShell") else json.dumps(ti)
                hits.append((day, state, "%s: %s" % (clean(tool, 40), clean(what)), doubt(c, tool, ti, cwd)))
        except Exception:                       # one action that cannot be judged does not end the try
            failed += 1
    wrong = sum(1 for h in hits if h[3])
    out = ["This check would have stopped %d of %d past actions (%d look wrong)." % (len(hits), judged, wrong)]
    for n, (day, state, what, why) in enumerate(sorted(hits, key=lambda h: not h[3])[:SHOWN], 1):
        out.append("%d. %s%s, %s" % (n, "looks wrong, %s: " % why if why else "", day, state))
        out.append("   " + what)
    if len(hits) > SHOWN:
        out.append("%d more are not shown." % (len(hits) - SHOWN))
    if failed:
        out.append("%d actions could not be judged." % failed)
    out.append("Read each one: only two kinds of wrong stop are marked. Files are looked at as they are today. "
               "No check was written.")
    return out + past.head() + past.not_read() + FOOT


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--try", dest="entry", metavar="ENTRY", help="a checks.json entry, tried on past actions")
    def seconds(text):
        value = float(text)
        if not value >= 0:                  # also refuses "nan", which would never run out
            raise argparse.ArgumentTypeError("a time limit cannot be below 0: %s" % text)
        return value

    ap.add_argument("--seconds", type=seconds, default=SECONDS, help="time limit (default %d)" % SECONDS)
    ap.add_argument("--out", metavar="FILE", help="also write the result to this new file")
    a = ap.parse_args(argv)
    write = builtins.open                       # kept for --out: everything else writes nowhere from here on
    would.change_nothing()
    if a.entry is not None:
        try:
            c = entry_of(a.entry)
        except (ValueError, TypeError, re.error, RecursionError) as e:
            print("This entry cannot be tried: %s" % clean(e))
            return 2
    past = Past(a.seconds)
    text = "\n".join(report(past) if a.entry is None else tried(past, c))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print(text)
    if a.out:
        try:
            with write(a.out, "x", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError as e:
            why = {FileExistsError: "a file of that name is there already, and none is written over. Give a new name",
                   FileNotFoundError: "the folder it would go in is not there"}.get(type(e), type(e).__name__)
            print("Not written to %s: %s." % (clean(a.out), why))
            return 2
    return 0


if __name__ == "__main__":
    lib.climb()
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
