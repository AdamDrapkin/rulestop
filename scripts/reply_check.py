#!/usr/bin/env python3
"""Stop and SubagentStop. Reads the reply that just ended the turn and can send the agent back
to fix it, at most twice per turn. The first reply is already on screen: this corrects, it does
not prevent. It never stops a session: any error here is logged and passes."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import claims, lib, packs  # noqa: E402

FIX = {"attachment": ("The reply says something is attached, and no file was attached in this session.", None),
       "draft": ("A draft still says a file is attached, and no file was attached in this session.", None),
       "unmatched": ("The reply cites a file that does not hold a figure it quotes.", "Correct the figure or name its real source.")}
GROUP = {"attachment": "attachment", "draft": "attachment", "unmatched": "figures"}


def sent_names(reports, calls):
    """The base names of the files that did go out, None for one whose name cannot be read from the call."""
    out = []
    def name(v):
        if isinstance(v, list):
            for one in v:
                name(one)
            return
        if isinstance(v, dict):
            v = next((v[k] for k in ("filename", "name", "path", "file_path", "file") if isinstance(v.get(k), str)), None)
        base = os.path.basename(v.replace("\\", "/")).lower() if isinstance(v, str) else ""
        out.append(base if re.search(r"\.[a-z0-9]{1,5}$", base) else None)
    for one in calls:
        if reports.carried([one]):
            for k in reports.FILE_KEYS:
                if one[1].get(k):
                    name(one[1][k])
    return out


def covered(found, real, names):
    """A real attachment covers the claim, unless the claim is clearly about another file."""
    return real and not claims.another(found["block"], names)


def last_typed(path):
    """The last thing the person typed in this session, or ""."""
    last = ""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    content = d["message"]["content"]
                    if d.get("type") != "user" or d.get("isMeta"):
                        continue
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if isinstance(content, list):
                    content = " ".join(str(c.get("text", "")) for c in content if isinstance(c, dict) and c.get("type") == "text")
                last = str(content) if str(content).strip() else last
    except (OSError, TypeError):
        pass
    return last


def dictated(said, reply, found):
    """True when the person asked for a draft and wrote, word for word, the whole sentence of the reply that says
    something is attached."""
    if not re.search(r"(?i)\b(draft|write|compose)\b", said):
        return False
    flat = lambda t: " ".join(t.split()).lower()
    hits = [s for s in re.split(r"(?<=[.!?])\s+|\n+", reply)
            if any(f["kind"] == "attachment" for f in claims.check(s, []))]
    return bool(hits) and all(flat(s) in flat(said) for s in hits)


def drafts(d, text, real, claimed, names):
    """Drafts written in this session that still say "attached": each stays listed until it is changed, a
    real attachment is made, or the reply tells the person to attach the file by hand. One that was named
    while the reply itself was sent back stays until the reply that tells the person names it too."""
    out = []
    with lib.State("drafts-" + str(d.get("session_id") or "none")) as st:
        for path in list(st):
            body = lib.read(path)
            found = [f for f in claims.check(body, [lib.project(), os.path.dirname(path)]) if f["kind"] == "attachment"]
            told = claims.TOLD.search(text) and (st[path] != "named" or os.path.basename(path) in text)
            if told or all(covered(f, real, names) for f in found):
                del st[path]
            else:
                if claimed:
                    st[path] = "named"
                out.append({"kind": "draft", "what": os.path.relpath(path, lib.project()).replace("\\", "/"),
                            "detail": found[0]["detail"], "path": found[0]["path"]})
    return out


def failed(name, e):
    """One part of the reply check broke: logged, and told to the person. The other parts go on."""
    lib.log("reply", "error", "%s: %s: %s" % (name, type(e).__name__, e))
    return "the %s pack broke (%s) and did not check this reply; the others did." % (name, type(e).__name__)


def main():
    lib.REPLY_ENDS = time.monotonic() + lib.REPLY_SECONDS
    lib.climb()
    if not lib.is_set_up():
        return 0
    try:
        d = json.loads(lib.hook_text(sys.stdin.buffer.read()))
        text = (d.get("last_assistant_message") or "").strip()
        hard, warned, broke = [], [], []          # hard: (is it a claim, what is said)
        found, theirs, ours, real, names = [], None, None, False, []
        try:
            reports = packs.module("honest-reports")
            theirs, ours = reports.session_calls(d)
            real = any(c and reports.carried(c) for c in (theirs, ours))    # a message did go out with a file on it
            names = sent_names(reports, (theirs or []) + (ours or []))
        except Exception as e:
            broke.append(failed("honest-reports", e))
        try:
            roots = [lib.project(), d.get("cwd") or lib.project()]
            opened = [os.path.join(roots[1], str(ti.get("file_path"))) for n, ti, bad in (theirs or []) + (ours or [])
                      if n == "Read" and not bad and ti.get("file_path")]
            found = claims.check(claims.unquoted(text), roots, opened[-50:])
            found = [f for f in found if f["kind"] != "attachment"
                     or not (claims.TOLD.search(text) or covered(f, real, names))]
            if found:                                        # words the person gave for a draft are theirs
                said = last_typed(d.get("transcript_path"))
                found = [f for f in found if f["kind"] != "attachment" or not dictated(said, text, f)]
            if d.get("hook_event_name") != "SubagentStop":        # a helper's answer is not told to the person
                found += drafts(d, text, real, any(f["kind"] == "attachment" for f in found), names)
        except Exception as e:
            broke.append(failed("attachment and figures", e))
        for f in found:
            group = GROUP[f["kind"]]
            m = lib.mode(group)
            if m == "off":
                continue
            reason, fix = FIX[f["kind"]]
            if real and group == "attachment":
                reason = "It says a file is attached that is not among the files that went out."
            if f["kind"] == "attachment":
                fix = claims.honest(f.get("path"))
            elif f["kind"] == "draft":
                fix = ("Change %s so it no longer says so, and correct your answer too; or tell the person, naming that "
                       "file, to attach by hand. " % f["what"]) + claims.honest(f.get("path"))
            lib.log(group, "block" if m == "block" else "would-block", "%s (%s: %s)" % (reason, f["what"], f["detail"]))
            if m == "block":
                hard.append((True, "[%s] %s (%s) Fix: %s" % (group, reason, f["what"], fix)))
        # one try for each pack: a fault in one leaves the others working. Claims are read first, the door last
        for name in sorted(packs.on(), key=lambda n: (n != "honest-reports", n == "door", n)):
            try:
                m = packs.mode(name)
                stop = getattr(packs.module(name), "stop", None) if m != "off" else None
                with packs.guarded(name):
                    rows = list(stop(d, text)) if stop else []
                for check, reason, sentence, fix in rows:
                    said = ("[%s/%s] the reply says \"%s\" but %s." % (name, check, sentence, reason) if sentence
                            else "[%s/%s] %s." % (name, check, reason))      # a note that quotes nothing
                    # start's own setting: a decision in no file is said back once, though the pack only warns
                    even = {"decision": "decisions_even_on_warn", "kept": "kept_even_on_warn"}.get(check)
                    how = "block" if name == "handover" and even and packs.settings(name).get(even) is True else m
                    lib.log(name, "block" if how == "block" else "would-block", said, "%s/%s" % (name, check))
                    if how == "block":
                        hard.append((name == "honest-reports", said + " Fix: " + fix))
                    else:
                        warned.append(said + " Fix: " + fix)
            except Exception as e:
                broke.append(failed(name, e))
        told = []                      # what ran unchecked is told to the person with the final reply, once
        if d.get("hook_event_name") != "SubagentStop":
            with lib.State("unchecked-" + str(d.get("session_id") or "none")) as st:
                told = st.pop("notes", [])
        with lib.State("reply-" + str(d.get("session_id") or "none")) as st:
            if not hard or d.get("stop_hook_active") is False:
                st["sent_back"] = st["claims_back"] = 0
            # the tag in front names the check for the agent and the log; to the person it says nothing
            said = ["rulestop warning: " + " ".join(re.sub(r"^\[[\w/-]+\] ", "", w) for w in warned[:4])] if warned else []
            said += ["rulestop: " + n for n in broke + told[:5]]
            note = {"systemMessage": " ".join(said)} if said else {}
            if not hard:
                if note:
                    print(json.dumps(note))
                return 0
            # false claims and work left each have a count of their own, so one cannot use up the other's
            shown = []
            for claim, key in ((True, "claims_back"), (False, "sent_back")):
                these = [h for c, h in hard if c == claim]
                if these and st.get(key, 0) < 2:
                    st[key] = st.get(key, 0) + 1
                    shown += these[:4]
            if not shown:
                lib.log("reply", "uncorrected", hard[0][1])
                if note:
                    print(json.dumps(note))
                return 0
        if all(h.startswith(("[money/", "[tickets/", "[handover/window]", "[handover/parts]", "[handover/next-step]",
                             "[handover/uncommitted]", "[handover/kept]", "[handover/decision]",
                             "[door/waiting]", "[slips/correction]", "[web-pages/"))
               for h in shown):   # work left, not words to correct
            reason = "Before you end: " + " ".join(shown)
        else:
            again = "the whole answer again" if any(h.startswith("[door/shape]") for h in shown) else "only the corrected lines"
            reason = "This reply breaks written rules. " + " ".join(shown) + " The person has already seen the reply: send %s." % again
        print(json.dumps(dict(note, decision="block", reason=reason)))
    except Exception as e:
        lib.log("reply", "error", "%s: %s" % (type(e).__name__, e))
    return 0


if __name__ == "__main__":
    sys.exit(packs.watched(main))
# rulestop: whole
