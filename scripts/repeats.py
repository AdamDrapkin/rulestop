#!/usr/bin/env python3
"""What you corrected more than once and which written rules were broken anyway, with a check drafted for each and
tried on the past sessions Claude Code kept of this project, on this computer. It asks before it reads. Nothing is
sent anywhere, no model is asked and no file is written.

    python3 repeats.py           asks first
    python3 repeats.py --yes     for a person who already said yes"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, json, os, re, shlex, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard, lib, lookback, packs, shell, would  # noqa: E402

ASK = ("May I read the past Claude Code sessions of this project and your CLAUDE.md and AGENTS.md? They are read on "
       "this computer and nothing is sent, but if an agent runs this, what it prints goes to the company that makes it.")
RULES = ("CLAUDE.md", "AGENTS.md")
SHOWN = 8
PROGRAMS = frozenset("""git npm npx pnpm yarn pip pip3 uv poetry conda rm mv cp chmod chown curl wget ssh scp rsync
docker kubectl terraform make sudo brew apt apt-get cargo go gh python python3 node deno bun sed awk kill pkill dd
psql mysql sqlite3 vercel netlify firebase aws gcloud az twine gem bundle rails helm systemctl""".split())
ENDS = frozenset("""a an the any this that these those it them from here there on in to into for of with without again commands command
anymore ever yet please now or and nor but because since when if so at by as is be was were my your our not never
use instead unless before after""".split())
# only these may stand between the "no" and the command: "never skip npm test" asks for the command
FILLERS = frozenset("a an the to ever even more do run running use using call calling try".split())
# a bare "not" or "no" is no prohibition: "you did not run it" wants it run
PROHIBITS = re.compile(r"(?i)\b(never|don'?t|do not|must not|should not|shouldn'?t|stop|avoid|instead of|no more|"
                       r"(?:told you|asked you|said) not to)\b")
IS_RULE = re.compile(r"(?i)\b(never|always|must|do not|don'?t|should|avoid)\b")
ASKS = re.compile(r"(?i)^\W*(please|go ahead|yes|yeah|ok|okay|now|can you|could you|you (?:can|may)|let'?s|run|do)\b")
ACCEPTS = re.compile(r"(?i)^\W*(thanks|thank you|good|great|perfect|nice|yes|yep|that works|that'?s (?:fine|right)|"
                     r"looks good|lgtm)\b")
NEGATED = re.compile(r"(?i)\b(not|never|don'?t|no|why|wrong|stop|shouldn'?t|but)\b|\?")


def clauses(text):
    """A sentence or a part of one. A full stop inside a word (a file name, a version) ends nothing."""
    return [c for c in re.split(r"[;!?\n]+|\.(?=\s|$)|,\s+|\s+but\s+", text.replace("\u2019", "'")) if c.strip()]


def command_at(text):
    """The command the words start with: a known program, one subcommand and its flags. Else None."""
    words = text.strip(" `'\":").split()
    at = 0
    while at < len(words) and words[at].strip("`'\"").lower() in FILLERS:
        at += 1
    if at == len(words) or words[at].strip("`'\"").lower() not in PROGRAMS:
        return None
    out, sub = [words[at].strip("`'\"").lower()], False
    for word in words[at + 1:]:
        word = word.strip("`'\",:)(")
        if re.fullmatch(r"--?[A-Za-z][\w-]*", word):
            out.append(word)
        elif not sub and re.fullmatch(r"[a-z][a-z0-9_-]*", word) and word not in ENDS:
            out.append(word)
            sub = True
        else:
            break
    if len(out) == 1:                               # a program by its name alone would stop far too much
        return None
    return " ".join(out)


def prohibitions(text):
    """What follows each real "do not" in the text. A question, a complaint and a double "no" are none."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text.replace("\u2019", "'")):
        if sentence.rstrip().endswith("?") or re.search(r"(?i)\bwhy\b", sentence):
            continue
        told = re.search(r"(?i)\b(ran|used|did|called)\b", sentence)          # "you ran x instead of y" wants y
        for clause in clauses(sentence):
            for no in PROHIBITS.finditer(clause):
                before, rest, word = clause[:no.start()], clause[no.end():], no.group(1).lower()
                if re.search(r"(?i)\b(if|unless|when|never|don'?t|do not)\b", before) \
                        or word == "instead of" and told or word == "stop" and re.match(r"\s+to\b", rest):
                    continue
                if re.search(r"(?i)\byou( just| still| again)? $", before) and word in ("never", "don't", "dont", "do not") \
                        and not re.match(r"\s+to\b", rest):
                    continue                                    # "you never run it" is a complaint
                yield rest


def forbidden(text):
    """The command this text says not to run, else None. Only what stands after a real "do not" counts."""
    return next(filter(None, map(command_at, prohibitions(text))), None)


# these are everyday words too: "don't make it long" names no program, "do not run make" does
EVERYDAY = frozenset("make go kill node gem bundle cargo rails brew helm twine sed bun apt".split())
OF_ONESELF = re.compile(r"(?i)\b(i|we|they)\s+((just|still|also|really)\s+)?(don'?t|do not|never|stop)\b[^,.;!?\n]*")


def told_not(text):
    """True when the message says not to use a program, by its name alone or with more: "don't use yarn"."""
    slips = packs.module("slips")
    text = str(text or "").strip().replace("\u2019", "'")
    if len(text) > slips.PASTE or text.startswith("/"):
        return False
    for pattern in slips.NOT_SAID[:2] + slips.NOT_SAID[3:-1]:      # inline code and file names may be the command
        text = re.sub(pattern, " ", text)
    for rest in prohibitions(OF_ONESELF.sub(" ", text)):
        words, at = [w.strip("`'\",:)(.").lower() for w in rest.split()], 0
        while at < len(words) and words[at] in FILLERS:
            at += 1
        if at < len(words) and words[at] in PROGRAMS \
                and (words[at] not in EVERYDAY or {"run", "running", "use", "using"} & set(words[:at])):
            return True
    return False


def pattern_of(phrase):
    return r"(?<![\w-])%s(?![\w-])" % r"\s+".join(re.escape(w) for w in phrase.split())


def entry(name, phrase):
    at_start = r"(^|[;&|\n]\s*)%s(?![\w-])" % r"\s+".join(re.escape(w) for w in phrase.split())
    return {"name": name, "tool": "Bash", "match": at_start, "reason": "You said not to run %s." % phrase,
            "fix": "Ask first.", "mode": "block"}


# ---------- the history, oldest first ----------
class Stamped(lookback.Past):
    """lookback's reading, which also keeps when and in which session each thing was."""

    def entries(self):
        for e in super().entries():
            self.now = e
            yield e

    def timeline(self):
        out = []
        for n, item in enumerate(self.read()):
            out.append((str(self.now.get("timestamp") or ""), -n, str(self.now.get("sessionId") or ""), item))
        return [(session, item) for _, _, session, item in sorted(out, key=lambda x: x[:2])]


def before_each(line):
    """{place of a message: the command last run before it in the same session}."""
    last, out = {}, {}
    for n, (session, item) in enumerate(line):
        if item[0] == "did" and item[3] == "Bash":
            last[session] = item[4].get("command")
        elif item[0] == "said" and session in last:
            out[n] = str(last[session])
    return out


def from_actions(group, line, run_before):
    """The command the agent ran before two of these corrections, when they say to stop something."""
    seen = {}
    for n in group:
        text = line[n][1][2]
        if next(prohibitions(text), None) is None or n not in run_before:
            continue
        cmd = run_before[n]
        found = command_at(cmd)
        # a command the words name and forbidden() did not take is one the person may well want
        if found and not re.search(pattern_of(found), text) and not shell.only_reads(cmd, lib.project()):
            seen.setdefault(found, set()).add(n)
    best = max(seen, key=lambda k: len(seen[k]), default=None)
    return best if best and len(seen[best]) > 1 else None


# ---------- a drafted check on the past ----------
def asked(phrase, text):
    """The person asks for the command: a request, not a complaint and not a "do not"."""
    wanted = pattern_of(phrase)
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text.replace("\u2019", "'")):
        found = re.search(wanted, sentence)
        if found and ASKS.search(sentence) and not NEGATED.search(sentence):
            return True
    return False


def accepted(n, line):
    """The person's next message in that session welcomes what was done, with nothing else run in between."""
    session = line[n][0]
    for other, item in line[n + 1:]:
        if other != session:
            continue
        if item[0] == "did":
            return False
        text = item[2].strip()
        return bool(ACCEPTS.search(text)) and not NEGATED.search(text)
    return False


def stops(c, phrase, line, results):
    """([(date, state, action, why it looks wrong or None)], actions judged)"""
    hits, judged = [], 0
    for n, (_, item) in enumerate(line):
        if item[0] != "did":
            continue
        _, day, ident, tool, ti, cwd = item
        d = {"tool_name": tool, "tool_input": ti, "cwd": cwd}
        judged += 1
        try:
            if not any(guard.own_hit(c, *call) for call in [(d, ti, tool)] + guard.forms(d, ti, tool)):
                continue
            state = results.get(ident, ("result not given",))[0]
            why = lookback.doubt(c, tool, ti, cwd)
            if not why and any(i[0] == "said" and asked(phrase, i[2]) for _, i in line[n + 1:]):
                why = "you later asked for it"
            if not why and state == "ran" and accepted(n, line):
                why = "you accepted it"
            what = ti.get("command") if tool in ("Bash", "PowerShell") else json.dumps(ti)
            hits.append((day, state, "%s: %s" % (lookback.clean(tool, 40), lookback.clean(what)), why))
        except Exception:                       # one action that cannot be judged does not end the run
            continue
    return hits, judged


def checks_there():
    try:
        return [c for c in json.loads(lib.read(lib.home("checks.json")) or "[]") if c.get("mode") != "off"]
    except (ValueError, TypeError, AttributeError):
        return None


def covered(phrase, checks):
    """The name of the person's check that is already against this command."""
    ti = {"command": phrase}
    for c in checks or []:
        try:
            if guard.own_hit(c, {"tool_name": "Bash", "tool_input": ti, "cwd": lib.project()}, ti, "Bash"):
                return str(c.get("name"))
        except Exception:
            continue
    return None


def drafted(name, phrase, tried, checks):
    c = entry(name, phrase)
    hits, judged = tried(c, phrase)
    wrong = sum(1 for h in hits if h[3])
    out = ["   Drafted check: %s" % json.dumps(c)]
    has = covered(phrase, checks)
    if has:
        out.append("   It already has a check: %s" % lookback.clean(has, 80))
    elif wrong == 0:
        script = os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/")
        out.append('   To take it: python3 "%s" --add-check %s --stop %s --pass "ls -la"'
                   % (script, shlex.quote(json.dumps(c)), shlex.quote(phrase)))
    out.append("   It would have stopped %d of %d past actions, %d look%s wrong."
               % (len(hits), judged, wrong, "s" if wrong == 1 else ""))
    for day, state, what, why in sorted(hits, key=lambda h: not h[3])[:SHOWN]:
        out.append("     - %s%s, %s: %s" % ("looks wrong, %s: " % why if why else "", day, state, what))
    if len(hits) > SHOWN:
        out.append("     %d more are not shown." % (len(hits) - SHOWN))
    return out, len(hits) - wrong


# ---------- the written rules ----------
def rules():
    """[(file, the line)] that read like a rule, each once. Text in code blocks is left out."""
    out, seen = [], set()
    for name in RULES:
        fenced = False
        for raw in lib.read(os.path.join(lib.project(), name)).split("\n"):
            if raw.lstrip().startswith("```"):
                fenced = not fenced
                continue
            text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", raw).strip()
            if fenced or text.startswith("#") or not IS_RULE.search(text) or text in seen:
                continue
            seen.add(text)
            out.append((name, text))
    return out


def report(past):
    words = packs.settings("slips").get("correction_words") or []
    correction = packs.module("slips").correction
    line = past.timeline()
    said = []
    for n, (_, item) in enumerate(line):
        if item[0] == "said" and correction(item[2], words):
            said.append((n, item[2], lookback.about(item[2], words)))
        elif item[0] == "said" and told_not(item[2]):
            # without the telling words, or "don't use yarn" and "don't use docker" would be one correction
            said.append((n, item[2], lookback.about(item[2], words) - set("don't dont do use using run stop".split())))
    groups = [g for g in lookback.group(said) if len(g) > 1]
    run_before, checks, done = before_each(line), checks_there(), {}

    def tried(c, phrase):
        if phrase not in done:
            done[phrase] = stops(c, phrase, line, past.results)
        return done[phrase]

    out = past.head() + ["", "Corrected more than once (%d):" % len(groups)]
    for n, g in enumerate(groups[:lookback.LISTED], 1):
        days = sorted(line[x[0]][1][1] for x in g)
        out.append("%d. %d times, %s to %s" % (n, len(g), days[0], days[-1]))
        out += ['   "%s"' % x for x in list(dict.fromkeys(lookback.clean(x[1], 160) for x in g))[:3]]
        phrase = next(filter(None, (forbidden(x[1]) for x in g)), None) \
            or from_actions([x[0] for x in g], line, run_before)
        if phrase:
            out += drafted("repeat-%d" % n, phrase, tried, checks)[0]
        else:
            out.append("   No check drafted: the words name no command not to run, and no one command was run before "
                       "these corrections.")
    if not groups:
        out.append("None.")
    if len(groups) > lookback.LISTED:
        out.append("%d more repeated corrections are not listed." % (len(groups) - lookback.LISTED))

    broken, quiet, unread = [], [], []
    for n, (name, text) in enumerate(rules(), 1):
        shown = '%s: "%s"' % (name, lookback.clean(text, 160))
        phrase = forbidden(text)
        if not phrase:
            unread.append("- %s: no command not to run is named in it." % shown)
            continue
        block, real = drafted("rule-%d" % n, phrase, tried, checks)
        if real:
            broken.append([shown] + block)
        else:
            quiet += ["- " + shown] + block
    out += ["", "Written rules broken anyway:"]
    for n, block in enumerate(broken, 1):
        out += ["%d. %s" % (n, block[0])] + block[1:]
    if not broken:
        out.append("None.")
    out += ["", "Written rules not seen broken:"] + (quiet or ["None."])
    out += ["", "Written rules with no pattern, so not checked:"] + (unread or ["None."])
    if checks is None:
        out += ["", "checks.json cannot be read, so it is not said which of these already have a check."]
    out += ["", "A draft is made from the words alone: read each one and its stops before you take it. The rules are "
                "read as they are today, also against sessions from before they were written. No check was written."]
    return out + past.not_read() + lookback.FOOT


def agreed(yes):
    if yes:
        return True
    if not sys.stdin.isatty():
        print(ASK + " Run again with --yes once they said yes.")
        return False
    print(ASK + " [y/N] ", end="", flush=True)
    return sys.stdin.readline().strip().lower() in ("y", "yes")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--yes", action="store_true", help="the person already said yes to reading their sessions")
    ap.add_argument("--seconds", type=float, default=lookback.SECONDS, help="time limit (default %d)" % lookback.SECONDS)
    a = ap.parse_args(argv)
    if not agreed(a.yes):
        return 2
    would.change_nothing()
    text = "\n".join(report(Stamped(a.seconds)))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print(text)
    return 0


if __name__ == "__main__":
    lib.climb()
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
