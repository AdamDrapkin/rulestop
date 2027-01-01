"""The Handover pack. At the end of an answer it looks at the repository's commits and at the times and sizes of
the files the person named.

With "kept_current": [files] in .rulestop/packs.json (the person writes it), a session that changed work files and
none of those is sent back once with their names.

With "decisions_said_back": true and a decisions file in the project, a decision the person typed in this session
that is in no file is said back once, with their words. Claude Code only: only its record holds the typed words."""
import datetime, json, os, re, subprocess, time

import handover as form, lib, packs, usage
from backstop import later
import record as kept

NAME = "handover"
GRACE = 120          # a notes file saved this shortly before a commit counts as saved for it
EDITS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
DONE = later(r"(?i)^(?:all )?done\b\s*(?:[.!,:]|$)|^(?:all set|finished|complete)\s*[.!]|^everything (?:is|has been) "
                  r"(?:done|finished|complete)|\b(?:work|task|job|changes?|fix|feature|page|update)\s+(?:is|are|has been|have been)\s+"
                  r"(?:now\s+)?(?:done|finished|complete[d]?)\b|\bI(?:'ve| have)? (?:finished|completed) (?:the|all|both|everything|your|this|that|it)\b")
NOT_YET = later(r"(?i)\b(not|no|never|once|when|if|until|before|after|will|would|should|can|could)\b|n't\b|\?")
LEFT = later(r"(?i)\bnot (?:yet )?(?:done|checked|tested|verified|run|tried|finished|looked at|read)\b|\b(?:left|still) to do\b|"
                  r"\b(?:still|left) open\b|\bto-?do\s*:|\bun(?:checked|tested|verified)\b")


def git(*args):
    r = lib.git(lib.project(), *args, timeout=5)
    return r.stdout if r.returncode == 0 else ""


def state(d):
    return lib.State(NAME + "-" + str(d.get("session_id") or "none"))


def pre(d, tool, ti):
    """The first action of a session marks where the repository stood. Before a write over a handover that another
    conversation saved, this one is told once, whatever the pack's mode: after the write it would be too late."""
    with state(d) as st:
        if "start" not in st:
            st["start"], st["head"] = time.time(), git("rev-parse", "HEAD").strip()
            st["was"] = mtime(form.name())      # a handover saved a moment before the session is not its own
            st["kept_was"] = {n: mtime(n) for n in kept_files(packs.settings(NAME))}
        for path in form.written(tool, ti, d.get("cwd") or lib.project()):
            st.setdefault("before", {}).setdefault(path, mtime(path))
    return [("taken", "Write", "%s was saved by another conversation." % path,
             'Read it first. To go on with that work, do the same again. For other work, run python3 "%s" new NAME '
             "and write that file." % os.path.join(lib.PLUGIN, "scripts", "handover.py").replace("\\", "/"), "block") for path in form.taken(d.get("session_id"), tool, ti, d.get("cwd") or lib.project())]


def commits(st):
    """[(id, time)] made since the session's first action, newest first. A commit fetched in the session, made
    before it started, is not counted."""
    if "start" not in st:
        return []
    span = [st["head"] + "..HEAD"] if st["head"] else ["HEAD"]
    lines = [line.split() for line in git("log", "--format=%H %ct", "-n", "200", *span).split("\n") if line]
    return [(sha, int(when)) for sha, when in lines if int(when) >= int(st["start"]) - 2]


def mtime(name):
    try:
        return os.path.getmtime(os.path.join(lib.project(), name))
    except OSError:
        return 0


def says_done(text):
    text = re.sub(r"```.*?```|`[^`\n]*`", "x", text, flags=re.S)
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        s = re.sub(r"^\s*(?:[-*+#>]+|\d+[.)])\s*|\*\*", "", sentence).strip()
        if DONE.search(s) and not NOT_YET.search(s):
            return s[:80]
    return None


def edits(path):
    """How many file edits the session's record shows."""
    n = 0
    for line in lib.read(path or "").split("\n"):
        try:
            content = json.loads(line)["message"]["content"]
            n += sum(1 for c in content if c.get("type") == "tool_use" and c.get("name") in EDITS)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return n


def changes(d):
    """File edits seen this session: the transcript's where it is read, else our own record's."""
    seen = edits(d.get("agent_transcript_path") or d.get("transcript_path"))
    if seen or d.get("agent_transcript_path"):
        return seen
    return sum(1 for name, _, bad in kept.calls(d.get("session_id") or "none") if name in EDITS and not bad)


def window_note(d, settings, st):
    """Once a session, when the window holds more than the person's number."""
    most = settings.get("window_tokens") or 0
    size = room = 0
    if most > 0 and not st.get("window"):
        if d.get("window_held"):                     # the adapter read it from that tool's own record
            size, room = d["window_held"]
        elif d.get("usage_record"):                  # Codex says how much its model takes
            size, room = usage.capacity(d["usage_record"])
        else:
            size = usage.window(d.get("transcript_path"))
    if room:
        most = min(most, int(room * 0.8))            # a number near or past the model's own would never be reached in time
    if size <= most or not size:
        return []
    st["window"] = size
    script = os.path.join(lib.PLUGIN, "scripts", "handover.py").replace("\\", "/")
    held = "{:,} tokens".format(size) + (" of its {:,}".format(room) if room else "")
    return [("window", "the window holds about %s, past your %s: write the handover and start a new session"
             % (held, "{:,}".format(most)), None,
             'Run python3 "%s" new, fill in each part, then start a new session (/clear).' % script)]


def kept_files(settings):
    return [n.strip().replace("\\", "/").rstrip("/") for n in settings.get("kept_current") or []
            if isinstance(n, str) and n.strip()]


def inside(path, cwd):
    """A path as the project names it, None for one outside it."""
    top = os.path.realpath(lib.project())
    rel = os.path.relpath(os.path.realpath(os.path.join(cwd, path)), top).replace("\\", "/")
    return None if rel == ".." or rel.startswith("../") or os.path.isabs(rel) else rel


def changed_files(d, made):
    """The project's files this session wrote: by the file tools, and in its commits."""
    paths = []
    for line in lib.read(d.get("transcript_path") or "").split("\n"):
        try:
            paths += [c["input"].get("file_path") or c["input"].get("notebook_path")
                      for c in json.loads(line)["message"]["content"] if c.get("type") == "tool_use" and c.get("name") in EDITS]
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    paths += [ti.get("file_path") or ti.get("notebook_path") for name, ti, bad in kept.calls(d.get("session_id") or "none")
              if name in EDITS and not bad and isinstance(ti, dict)]
    cwd = d.get("cwd") or lib.project()
    out = {inside(p, cwd) for p in paths if isinstance(p, str) and p}
    for sha, _ in made:
        out |= set(git("show", "--name-only", "--format=", "--relative", sha).split("\n"))
    return {p for p in out if p}


def left_behind_notes(d, text, st, settings, made):
    """Work changed and none of the named files: said once in a session."""
    names = kept_files(settings)
    if not names or "start" not in st or st.get("kept_said") or d.get("stop_hook_active") or d.get("background_tasks"):
        return []
    if text.rstrip(" \n)*_\"'").endswith("?"):             # it waits for the person's word, so the work is not at its end
        return []
    changed = changed_files(d, made)
    if any(c == n or c.startswith(n + "/") for c in changed for n in names) \
            or any(mtime(n) and mtime(n) != st.get("kept_was", {}).get(n, mtime(n)) for n in names):
        return []
    own = [str(settings.get(k) or "").strip() for k in ("handover_file", "notes_file")] + [
        form.name(), str(packs.settings("door").get("questions_file") or "QUESTIONS.md")]
    own = {inside(n, lib.project()) for n in own if n}
    work = [c for c in sorted(changed) if c not in own and not c.startswith((".rulestop/", "handovers/"))
            and not git("check-ignore", c)]
    if not work:
        return []
    st["kept_said"] = True
    return [("kept", "work files changed (%s%s) and none of the files you keep current did: %s"
             % (", ".join(work[:3]), " and more" if len(work) > 3 else "", ", ".join(names)), None,
             "Write in them what was changed, or say why none of them needs it.")]


# A decision, said outright, at the start of a sentence. Everything doubtful is left alone.
DECIDED = later(r"(?i)^(?:(?:ok(?:ay)?|yes|yeah|no|so|alright|right|actually|then|and|great|good)\b[ ,.!:-]*)*(?:"
                r"(?:let'?s|we(?:'ll| will|'re going to| are going to| are now going to)) (?:not )?"
                r"(?:go with|use|drop|keep|stick (?:with|to)|switch to|ship|launch|charge|call it|remove|skip)\b|"
                r"we (?:will|'ll) not\b|(?:i|we)(?:'ve| have)? decided\b|decided?\s*:|decision\s*:|from now on\b|go with )")
DOUBT = later(r"(?i)\?|\b(maybe|might|perhaps|probably|if|whether|not sure|i think|thinking|unless|or should|for a moment)\b|"
              r"\b(?:use|using) .*\bto (?:find|see|check|figure|debug|test|look)\b|"
              r"(?:go with|use|drop|keep|remove|skip) (?:it|that|this|them|going)\s*[.!]*$|keep (?:going|working|at it)\b|"
              r"\b(?:lol|haha+)\b")
# "let's keep in touch" and "let's use common sense" start like a choice and are talk. Outside the plain forms
# (decided, a decision, a charge, from now on) the words after must name something of the work: a name, a number, or
# one of these things.
PLAIN = later(r"(?i)\b(?:decided?|decision|charge|from now on)\b")
THING = later(r"(?i)\b(?:pric(?:e|es|ing)|fees?|rates?|plans?|tiers?|option|design|layout|theme|logo|name|title|colou?rs?|fonts?|"
              r"header|footer|pages?|forms?|menu|database|library|framework|language|format|feature|version|supplier|vendor|"
              r"courier|delivery|orders?|invoices?|payments?|hosting|domain|release|schedule|contract|template)\b")
# a name or a number; not one day of the week ("use Monday to catch up") and not a time of day ("at 5")
NAMED = later(r"\b(?!(?:I|God|(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day)\b)[A-Z]\w*|(?<!\bat )(?<![\d:])\d")


# a rule, not a choice: it holds from now on, so it goes to the rules file. After "never" or "always" only the plain
# forms of common work verbs count, so "never mind" and "always a pleasure" are talk
ACTS = (r"(?:take|send|ask|use|push|commit|delete|remove|overwrite|change|edit|touch|ship|publish|post|email|mail|"
        r"call|text|message|charge|accept|offer|promise|share|give|pay|spend|buy|book|schedule|deploy|merge|run|write|add|"
        r"print|show|include|answer|reply|tell|quote|invoice|refund|order|cancel|work|open|close|keep|make|create|install|"
        r"mention|store|log|check|confirm|sign|put|name)\b")
RULE_SAID = later(r"(?i)^(?:(?:ok(?:ay)?|yes|no|so|alright|right|actually|then|and|also|please)\b[ ,.!:-]*)*"
                  r"(?:from now on\b[ ,:]*(?:(?:please\s+)?(?:always|never|only|do not|don't)\b|" + ACTS + r"|"
                  r"(?:you|we)\s+(?:must|should|always|never)\b)|(?:never|always)\s+" + ACTS + r")")


def of_the_work(sentence):
    head = DECIDED.search(sentence)
    rest = sentence[head.end():]
    if PLAIN.search(head.group()):
        return not re.match(r"(?i)[\s,:]*(?:i(?:'m| am| need| want a)|it(?:'s| is)|nothing|not yet)\b", rest)
    return bool(NAMED.search(rest) or THING.search(rest))


# what is in a message and was not typed by the person there
NOT_TYPED = later(r"(?s)<(system-reminder|pasted_content|agent-message|task-notification|cross-session-message|"
                  r"command-[\w-]+|local-command-[\w-]+)\b.*?</\1[^>]*>|```.*?```|(?m:^\s*>.*$)")
SMALL = ("the", "a", "an", "to", "of", "for", "and", "or", "is", "are", "be", "we", "ll", "will", "let", "s", "lets",
         "go", "with", "use", "from", "now", "on", "in", "it", "that", "this", "ok", "okay", "yes", "i", "ve", "have")


def typed(path):
    """[(when, text)] of what the person typed, by the session's record."""
    out = []
    for line in lib.read(path or "").split("\n"):
        try:
            e = json.loads(line)
            if e.get("type") != "user" or any(e.get(k) for k in ("isSidechain", "isMeta", "isCompactSummary", "toolUseResult")) \
                    or (e.get("origin") or {}).get("kind", "human") != "human":
                continue
            content = e["message"]["content"]
            if not isinstance(content, str):
                if any(c.get("type") == "tool_result" for c in content):
                    continue
                content = "\n".join(str(c.get("text") or "") for c in content if c.get("type") == "text")
            try:
                when = datetime.datetime.fromisoformat(str(e.get("timestamp")).replace("Z", "+00:00")).timestamp()
            except ValueError:
                when = None
            out.append((when, content))
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return out


def decisions(text):
    """The sentences of a typed message that say a decision."""
    if text.lstrip().startswith(("<agent-message", "<task-notification", "[SYSTEM NOTIFICATION", "[Request interrupted")):
        return []
    text = NOT_TYPED.sub(" ", text)
    return [s for s in (p.strip() for p in re.split(r"(?<=[.!?;])\s+|\n+", text))
            if len(s) <= 300 and not DOUBT.search(s) and (RULE_SAID.search(s) or DECIDED.search(s) and of_the_work(s))]


def words(text):
    return set(re.findall(r"[^\W_]+", text.lower())) - set(SMALL)


def files_in(path):
    full = os.path.join(lib.project(), path)
    if os.path.isdir(full):
        return [path + "/" + f for f in sorted(os.listdir(full))]
    return [path]


def unwritten_decisions(d, st):
    """[(check, reason, None, what to do)] for the typed decisions no file holds, each once."""
    if d.get("stop_hook_active") or d.get("background_tasks"):
        return []
    import start                                   # here: only with the setting on
    place = start.decisions_place()
    if not place:
        return []
    record_ = files_in(place)
    last = max([mtime(f) for f in record_] + [0])
    notes = record_ + ["RULES.md", "CLAUDE.md", "AGENTS.md", "NEXT.md", "PROGRESS.md", form.name(),
                       str(packs.settings(NAME).get("notes_file") or "NEXT.md")]
    lines = [words(line) for f in notes for line in lib.read(os.path.join(lib.project(), f)).split("\n")]
    said, new = st.setdefault("decisions", []), []
    for when, text in typed(d.get("transcript_path")):
        if last >= (when if when is not None else st.get("start", last + 1)):
            continue                               # the decisions file was written after the words
        for sentence in decisions(text):
            want = words(sentence)
            if sentence not in said and want and not any(len(want & have) >= 0.8 * len(want) for have in lines):
                said.append(sentence)
                new.append(sentence)
    if not new:
        return []
    rules = start.notes()["rules"]
    ruled = [s for s in new if RULE_SAID.search(s)] if os.path.isfile(os.path.join(lib.project(), rules)) else []
    where = []
    if ruled:
        where.append("Write %s in %s, a new rule in their words." % ("it" if len(new) == 1 else "what holds from now on", rules))
    if len(ruled) < len(new):
        where.append("Write %s in %s: date, what, who said it, why." % ("it" if not ruled else "the rest", place))
    return [("decision", "the person decided, and no file says so: %s"
             % "; ".join('"%s"' % lib.shown(s)[:200] for s in new[-3:]), None,
             " ".join(where) + " If it was no decision, say so.")]


def saved_here(st, path):
    """Saved since the session's first action: the time the plain one had then does not count, however close. A copy
    can keep an old date (PowerShell's cp, mv, cp -p): a file this session wrote into and that changed is saved too."""
    saved = mtime(path)
    if saved and saved != st.get("before", {}).get(path, saved):
        return True
    return "start" in st and saved >= st["start"] - 2 and not (path == form.name() and saved == st.get("was"))


def form_notes(st, edited, paths):
    """A handover saved in this session, looked at part by part, once for each save."""
    out = []
    for path in paths:
        saved = mtime(path)
        if not edited or not saved_here(st, path) or st.get("forms", {}).get(path) == saved:
            continue
        body = form.read(path)
        if form.is_form(body):
            st.setdefault("forms", {})[path] = saved
            out += [(check, sentence, None, "Change the file, or say why it stays.")
                    for check, sentence in form.problems(body, path)]
    return out


def stop(d, text):
    """[(check, reason, None, what to do)]"""
    if d.get("hook_event_name") == "SubagentStop":         # a helper hands over to the agent that started it
        return []
    settings = packs.settings(NAME)
    notes = str(settings.get("notes_file") or "").strip()
    handover = str(settings.get("handover_file") or "").strip()
    out = []
    own = form.judged(d.get("session_id"))
    with state(d) as st:
        out += window_note(d, settings, st)
        out += form_notes(st, "start" in st, own)
        made = commits(st)
        out += left_behind_notes(d, text, st, settings, made)
        if settings.get("decisions_said_back") is True:
            out += unwritten_decisions(d, st)
        if notes and made:
            sha, when = made[0]
            inside = notes.replace("\\", "/") in git("show", "--name-only", "--format=", "--relative", sha).split("\n")
            if not inside and mtime(notes) < when - GRACE and st.get("notes") != sha:
                st["notes"] = sha
                out.append(("notes", "%d commit(s) in this session, the newest %s, and %s has not changed since"
                            % (len(made), sha[:7], notes), None, "Write in it what was done and what is left, or say why not."))
        if handover:
            changed = changes(d)
            claim = says_done(text) if made or changed else None
            says_left = any(saved_here(st, p) and LEFT.search(form.read(p)) for p in own)
            if claim and not LEFT.search(text) and not says_left:
                mark = "%s %s %d" % (made[0][0] if made else "", max([mtime(p) for p in own] or [0]), changed)
                if st.get("done") != mark:
                    st["done"] = mark
                    out.append(("done", 'the answer says "%s" and there is no line on what is not done or not checked' % claim, None,
                                "Add one, such as Not checked: ..., or say that nothing is left unchecked."))
        limit = int(settings.get("max_kb") or 0) * 1024
        big = {}
        for name in dict.fromkeys(f for f in [notes] + (own if handover else []) if f):
            path = os.path.join(lib.project(), name)
            if limit and os.path.isfile(path) and os.path.getsize(path) > limit:
                big[name] = os.path.getsize(path)
        for name in big:
            if name not in st.get("big", []):
                out.append(("size", "%s is %d KB, past your %d KB, and every session reads it again"
                            % (name, big[name] // 1024, limit // 1024), None, "Move the older parts to another file and keep what is still needed."))
        st["big"] = list(big)
    return out
# rulestop: whole
