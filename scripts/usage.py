"""What was used, read from Claude Code's and Codex's own session records. A script reads them; no model is asked.
One message is written to a record several times as it streams, and a resumed session can copy it into
another file, so each message id is counted once.
Codex: ~/.codex/sessions/**/rollout-*.jsonl (or under CODEX_HOME). Its first line names the project folder, and
each token_count line holds what the last answer took; the field names are those of Codex 0.179.0's records.
The records of other tools are not read."""
import datetime, glob, itertools, json, os, re

import lib

KINDS = ("input", "cache_write", "cache_read", "output")
NOT_COUNTED = "Cursor's old command line, Antigravity, the gemini command, Grok Build, Copilot CLI, OpenClaw, Hermes Agent, OpenCode"
PRICE_PAGE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICE_KEYS = ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read")


def folders(transcript=None):
    """The folders that hold this project's records: the one Claude Code names after the project, those of
    its worktrees, and the one the given record is in."""
    base = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "projects",
                        re.sub(r"[^A-Za-z0-9]", "-", lib.project()))
    out = [base] + sorted(glob.glob(glob.escape(base) + "--claude-worktrees-*"))
    if transcript:
        out.append(os.path.dirname(os.path.abspath(transcript)))
    return [f for f in dict.fromkeys(os.path.realpath(x) for x in out) if os.path.isdir(f)]


def files(found):
    """[(session, helper or "", path)]"""
    out = []
    for folder in found:
        for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.jsonl"))):
            out.append((os.path.basename(path)[:-6], "", path))
        for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*", "subagents", "**", "*.jsonl"), recursive=True)):
            session = os.path.relpath(path, folder).split(os.sep)[0]
            out.append((session, os.path.basename(path)[:-6].replace("agent-", "", 1), path))
    return out


def when(text):
    try:
        t = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def number(value):
    return value if type(value) is int and value > 0 else 0


def messages(path):
    """(message id, time, model, counts) for each line of a record that holds usage; broken lines are passed over."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"usage"' not in line:
                    continue
                try:
                    o = json.loads(line)
                    m = o["message"]
                    u = m["usage"]
                    t = when(o.get("timestamp"))
                    if o.get("type") != "assistant" or not t or str(m.get("model")) == "<synthetic>":
                        continue
                    split = u.get("cache_creation") or {}
                    write = number(u.get("cache_creation_input_tokens"))
                    long = number(split.get("ephemeral_1h_input_tokens"))
                    counts = {"input": number(u.get("input_tokens")), "cache_write": max(write, long), "write_1h": long,
                              "cache_read": number(u.get("cache_read_input_tokens")), "output": number(u.get("output_tokens"))}
                    yield str(m.get("id") or o.get("uuid")), t, str(m.get("model") or "unknown"), counts
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
    except OSError:
        return


def order(path):
    """The first words a helper of Claude Code was given, from the top of its own record; "" when they are not there."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in itertools.islice(f, 20):
                try:
                    o = json.loads(line)
                    said = o["message"]["content"] if o.get("type") == "user" else None
                    if isinstance(said, list):
                        said = "\n".join(c["text"] for c in said if c.get("type") == "text")
                    if isinstance(said, str) and said.strip():
                        return said
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
    except OSError:
        pass
    return ""


def codex_home():
    return os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")


def meta(path):
    """The first line of a Codex record, or {}."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            first = json.loads(f.readline())
        return first["payload"] if first.get("type") == "session_meta" else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def rollouts(since=None):
    """[(path, its first line's content)] for this project's Codex records."""
    project, out = lib.project(), []
    pattern = os.path.join(glob.escape(codex_home()), "sessions", "**", "rollout-*.jsonl")
    for path in sorted(glob.glob(pattern, recursive=True)):
        try:
            if since and os.path.getmtime(path) < since.timestamp() - 1:
                continue
        except OSError:
            continue
        head = meta(path)
        cwd = head.get("cwd")
        if isinstance(cwd, str) and cwd:
            cwd = os.path.realpath(cwd)
            if cwd == project or cwd.startswith(project + os.sep):
                out.append((path, head))
    return out


def codex_counts(u):
    """Codex's "input" holds what was read from the cache too."""
    read_, write = number(u.get("cached_input_tokens")), number(u.get("cache_write_input_tokens"))
    return {"input": max(number(u.get("input_tokens")) - read_ - write, 0), "cache_write": write, "write_1h": 0,
            "cache_read": read_, "output": number(u.get("output_tokens"))}


def codex_messages(path):
    """(id, time, model, counts) for each answer. A token_usage_record names the answer, so a copy of it is
    known; a record without those lines is read from its token_count lines, which repeat when nothing new was used."""
    named, counted, model, before = [], [], "unknown", None
    for line in lib.read(path).split("\n"):
        if '"turn_context"' not in line and "token" not in line:
            continue
        try:
            o = json.loads(line)
            p, t = o["payload"], when(o.get("timestamp"))
            if o.get("type") == "turn_context":
                model = str(p.get("model") or model)
            elif o.get("type") == "token_usage_record" and t:
                named.append(("codex " + str(p["response_id"]), t, str(p.get("model") or model), codex_counts(p["usage"])))
            elif p.get("type") == "token_count" and t:
                total = p["info"]["total_token_usage"]
                if total != before:
                    before = total
                    mid = "codex %s %s" % (o.get("timestamp"), json.dumps(total, sort_keys=True))
                    counted.append((mid, t, model, codex_counts(p["info"]["last_token_usage"])))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return named or counted


def found(transcript=None):
    """Whether any record of this project is here."""
    return bool(files(folders(transcript)) or rollouts())        # an empty folder is no record


def read(transcript=None, since=None):
    """One row per message: {session, helper, type, order, model, time, the four counts}. The order is what a helper
    of Claude Code was asked to do; a Codex helper's is not read, because its record can open with its parent's words."""
    best = {}
    for session, helper, path in files(folders(transcript)):
        try:
            if since and os.path.getmtime(path) < since.timestamp() - 1:
                continue
        except OSError:
            continue
        kind, asked = "", order(path) if helper else ""
        if helper:
            try:
                kind = str(json.loads(lib.read(path[:-6] + ".meta.json")).get("agentType") or "")
            except (ValueError, AttributeError):
                pass
        for mid, t, model, counts in messages(path):
            if mid not in best or counts["output"] > best[mid]["output"]:
                best[mid] = dict(counts, session=session, helper=helper, type=kind, order=asked, model=model, time=t,
                                 tool="Claude Code")
    for path, head in rollouts(since):
        session = str(head.get("id") or os.path.basename(path)[8:-6])
        source = head.get("source")
        helper = session if isinstance(source, dict) and "subagent" in source else ""
        for mid, t, model, counts in codex_messages(path):
            best.setdefault(mid, dict(counts, session=session, helper=helper, type="Codex helper" if helper else "", order="",
                                      model=model, time=t, tool="Codex"))
    return [r for r in best.values() if not since or r["time"] >= since]


def tokens(rows):
    return sum(r[k] for r in rows for k in KINDS)


def prices():
    """({part of a model's name: its five prices}, why none) from the person's own .rulestop/prices.json."""
    body = lib.read(lib.home("prices.json"))
    if not body:
        return {}, "there is no .rulestop/prices.json"
    try:
        table = json.loads(body)["per_million_tokens"]
        out = {name: p for name, p in table.items()
               if all(type(p.get(k)) in (int, float) and p[k] >= 0 for k in PRICE_KEYS)}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}, ".rulestop/prices.json cannot be read"
    return out, None if out else "no model in .rulestop/prices.json has all five prices filled in"


def dollars(rows, table):
    """(the sum for the rows with a price, the models that have none)"""
    total, missing = 0.0, set()
    for r in rows:
        names = sorted((n for n in table if n.lower() in r["model"].lower()), key=len)
        if not names:
            missing.add(r["model"])
            continue
        p = table[names[-1]]
        total += (r["input"] * p["input"] + r["output"] * p["output"] + r["cache_read"] * p["cache_read"]
                  + r["write_1h"] * p["cache_write_1h"] + (r["cache_write"] - r["write_1h"]) * p["cache_write_5m"]) / 1e6
    return total, missing


def capacity(path):
    """(tokens the session holds, the most its model takes) from a Codex record; (0, 0) from another."""
    held = most = 0
    for line in lib.read(path or "").split("\n"):
        if '"token_count"' not in line:
            continue
        try:
            o = json.loads(line)
            info = o["payload"]["info"]
            held = number(info["last_token_usage"]["total_tokens"]) or held
            most = number(info.get("model_context_window")) or most
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return held, most


def window(path):
    """About how many tokens the session holds now: what the last answer of the main session was sent and wrote."""
    size = 0
    for line in lib.read(path or "").split("\n"):
        if '"usage"' not in line:
            continue
        try:
            o = json.loads(line)
            u = o["message"]["usage"]
            if o.get("type") == "assistant" and not o.get("isSidechain"):
                got = sum(number(u.get(k)) for k in ("input_tokens", "cache_creation_input_tokens",
                                                      "cache_read_input_tokens", "output_tokens"))
                size = got or size
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return size
# rulestop: whole
