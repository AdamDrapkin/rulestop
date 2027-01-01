"""Text from outside (a web page, mail, a chat, an issue) is noticed: the session is marked after it was read, with
what kind of source it was and when. Part of the Safety pack. It lowers the harm of an order hidden in such text; it
does not find the order, and nothing here reads what came back."""
import os, re, subprocess, time

import lib, packs, shell
from backstop import later

WEB_TOOLS = later(r"(?i)^(google_)?web_?(fetch|search|extract)$")     # Claude Code's names and other tools'
# what a connected tool gave back, told from its connection's and its own words; the first that fits
KINDS = (("mail", ("gmail", "mail", "email", "emails", "outlook", "inbox", "draft")),
         ("an issue", ("issue", "issues", "pr", "pull", "ticket", "tickets", "jira", "linear", "comments")),
         ("a chat", ("slack", "teams", "discord", "telegram", "chat", "message", "messages", "thread", "channel", "quo")),
         ("a page", ("page", "web", "browser", "chrome", "playwright", "fetch", "scrape", "firecrawl", "crawl", "exa",
                     "document", "doc", "docs", "drive", "notion", "url")))
MAY_FETCH = later(r"\b(curl|wget|gh|lynx|links|w3m|http|https|xh)\b")
LOCAL = later(r"^(?:\w+://)?(?:localhost|127(?:\.\d+){3}|0\.0\.0\.0|\[::1\])(?=[:/?#]|$)", re.I)
ADDRESS = later(r"(?:\w+://)?(?:[\w-]+\.)+[a-zA-Z]{2,}(?=[:/?#]|$)|\w+://")


def connected_kind(tool):
    if not tool.startswith("mcp__"):
        return None
    import beside
    if beside.sort(tool) not in ("reads", "unknown"):
        return None
    parts = tool.split("__")
    words = set(beside.words(tool)) | set(re.split(r"[^a-z0-9]+", "__".join(parts[1:-1]).lower()))
    return next((kind for kind, names in KINDS if words & set(names)), None)


def printed_fetch(verb, args, targets):
    """What a command brings from the network to the screen, or None."""
    if verb == "gh":
        words = [a for a in args if not a.startswith("-")][:2]
        if words[:1] == ["api"] or words[1:2] in (["view"], ["list"], ["diff"]):
            return "an issue" if words[:1] in (["issue"], ["pr"], ["api"]) else "a web page"
        return None
    if verb not in ("curl", "wget", "lynx", "links", "w3m", "http", "https", "xh"):
        return None
    if any(t != "/dev/null" for t, _ in targets):
        return None
    flags = " ".join(a for a in args if a.startswith("-"))
    if verb == "curl" and re.search(r"(^| )(-[a-zA-Z]*[oO]|--output|--remote-name)", flags):
        return None
    if verb == "wget" and not re.search(r"(^| )(-[a-zA-Z]*O-|--output-document=-|-[a-zA-Z]*O($| ))", flags + " "):
        return None
    if verb == "wget" and "-" not in args and "O-" not in flags and "=-" not in flags:
        return None
    named = [a for a in args if not a.startswith("-") and ADDRESS.match(a)]
    return "a web page" if any(not LOCAL.match(a) for a in named) else None


def kind_of(name, ti, cwd):
    """The kind of outside source this call brought in, or None."""
    if WEB_TOOLS.match(name):
        return "a web page"
    if name in ("Bash", "PowerShell", "Monitor"):
        command = str(ti.get("command") or "")
        if not MAY_FETCH.search(command):
            return None
        try:
            for verb, args, targets, *_ in shell.commands(command, cwd):
                kind = printed_fetch(verb, args, targets)
                if kind:
                    return kind
        except ValueError:
            return None
        return None
    return connected_kind(name)


# ---------- what goes out, or stays ----------
RECEIVER = ("to", "recipient", "recipients", "cc", "bcc", "channel", "channel_id", "chat_id", "email", "to_email", "url",
            "webhook", "phone", "number", "repo", "owner", "repository", "address", "user", "users", "attendees", "participants")
CONTROL = later(r"(?i)(^|[/\\])(\.github[/\\]workflows[/\\].+|\.gitlab-ci\.yml|\.circleci[/\\].+|\.husky[/\\].+|"
                     r"\.git[/\\]hooks[/\\].+|claude\.md|agents\.md|gemini\.md|\.cursorrules|\.cursor[/\\]rules[/\\].+|"
                     r"\.pre-commit-config\.yaml|jenkinsfile|azure-pipelines\.yml|"
                     # what an agent loads as its own orders, in each tool's folder
                     r"\.(claude|codex|cursor|gemini|agents?|grok|opencode|openclaw|hermes|copilot|antigravity)[/\\]"
                     r"(skills?|agents?|commands?|prompts?)[/\\].+|\.github[/\\](agents|skills|prompts)[/\\].+)$")
MAY_ACT = later(r">|\b(git|curl|wget|scp|sftp|rsync|gh|tee|sed|cp|mv)\b")
# what writes to another repository or makes a new page there
GH_WRITES = {"issue": ("create", "comment", "edit"), "pr": ("create", "comment", "review", "edit"),
             "release": ("create", "upload", "edit"), "gist": ("create", "edit")}
DATA = later(r"^(-[a-zA-Z]*[dFT]|--data[\w-]*|--form[\w-]*|--upload-file|--json|--post-[\w-]*|--body-[\w-]*)")


def host(address):
    m = re.match(r"(?:\w+://)?(?:[^/@\s]*@)?(\[[^\]]*\]|[^/:?#\s]+)", address)
    return m.group(1).lower() if m else address


def asked_git(folder, *args):
    try:
        r = lib.git(folder, *args, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if not r.returncode else ""


def remotes(cwd):
    """The addresses the project's repository already sends to."""
    return sorted({line.split()[1] for line in asked_git(cwd, "remote", "-v").split("\n") if len(line.split()) > 1})


def push_target(args, where):
    """The address a "git push" goes to, or None when it is no push."""
    sub, rest = shell.git_parts(args)
    if sub != "push" or "--help" in rest:
        return None
    named = next((a for a in rest if not a.startswith("-")), None)
    if named and re.search(r"[:/\\]", named):
        return named
    return asked_git(where, "remote", "get-url", "--push", named or "origin") or named or "origin"


def repo(address):
    """"owner/name" of a repository's address or name."""
    m = re.search(r"(?:^|[:/])([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", address)
    return ("%s/%s" % m.groups()).lower() if m else address.lower()


def gh_acts(args, words):
    if words[1:2] == [] or words[1] not in GH_WRITES.get(words[0], ()) or "--help" in args:
        return []
    if words[0] == "gist":
        return [("gh gist", "write to a gist, a new page on GitHub")]
    named = None
    for k, a in enumerate(args):
        m = re.match(r"(?:--repo=|-R=?)(.+)", a)
        if m or a in ("-R", "--repo"):
            named = m.group(1) if m else (args[k + 1:k + 2] or [None])[0]
    for a in words[2:3]:
        m = re.match(r"https?://[^/]+/([^/]+/[^/]+)/(?:issues|pull)/", a)
        named = m.group(1) if m else named
    # none named: it is the project's own
    return [("gh " + repo(named), "write to %s with gh %s %s" % (repo(named), words[0], words[1]))] if named else []


def written(verb, args, targets):
    """The files a command puts something into."""
    out = [t for t, *_ in targets]
    words = [a for a in args if not a.startswith("-")]
    if verb == "tee":
        out += words
    elif verb in ("cp", "mv"):
        out += words[-1:]
    elif verb == "sed" and any(a.startswith(("-i", "--in-place")) for a in args):
        out += words
    return out


def file_act(path, cwd):
    full = os.path.join(cwd, path)
    return [("file " + full, "change " + os.path.relpath(full, cwd))] if CONTROL.search(full) else []


def shell_acts(verb, args, where):
    """[(target, words for the question)] of one simple command."""
    words = [a for a in args if not a.startswith("-")]
    if verb == "gh":
        return gh_acts(args, words) if words else []
    if verb == "git":
        to = push_target(args, where)
        return [("push " + to, "push to " + to)] if to else []
    if verb in ("curl", "wget"):
        if not (any(DATA.match(a) for a in args) or re.search(r"(^| )(-X ?|--request[ =])(POST|PUT|PATCH)\b", " ".join(args))):
            return []
        return [("post " + host(a), "send data to " + host(a)) for a in words if ADDRESS.match(a) and not LOCAL.match(a)]
    if verb in ("scp", "sftp", "rsync"):
        found = [re.match(r"(?:[\w.-]+@)?([\w.-]{2,}):", a) for a in words[-1:]]
        return [("post " + m.group(1), "send data to " + m.group(1)) for m in found if m]
    return []


def acts(name, ti, cwd):
    """[(target, words for the question)] of what this call sends out or leaves behind for good."""
    if name in ("Bash", "PowerShell", "Monitor"):
        command = str(ti.get("command") or "")
        if not MAY_ACT.search(command):
            return []
        try:
            found = []
            for verb, args, targets, where, *_ in shell.commands(command, cwd):
                found += shell_acts(verb, args, str(where))
                found += [a for path in written(verb, args, targets) for a in file_act(path, str(where))]
            return found
        except ValueError:
            return []
    if name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return file_act(str(ti.get("file_path") or ti.get("notebook_path") or ""), cwd)
    if not name.startswith("mcp__"):
        return []
    import beside
    said = beside.sort(name)
    if said not in ("sends", "changes") or "draft" in beside.words(name):
        return []
    who = []
    for key, value in ti.items():
        if str(key).lower() in RECEIVER:
            who += [str(v) for v in (value if isinstance(value, list) else [value]) if isinstance(v, (str, int))]
    if not who and said == "changes":           # asking about every change would be too many questions
        return []
    parts = name.split("__")
    server, tool = (parts[1] if len(parts) > 2 else parts[-1]), parts[-1].replace("_", " ")
    if who:
        verb = "send a message to %s" if said == "sends" else "write to %%s with %s" % tool
        return [("to %s %s" % (server, w), verb % w[:80]) for w in who]
    return [("tool " + name, "send something with %s (%s)" % (tool, server))]


def question(d, ti, tool, calls):
    """The one question about the acts of this call that go to a target not met, after outside text was read."""
    if "safety" not in packs.on() or packs.mode("safety") == "off" or not os.path.isfile(state(d.get("session_id")).path):
        return []
    try:
        with state(d.get("session_id")) as st:
            kind, known, met = st.get("what"), st.get("remotes", []), st.get("met", [])
        if not kind:
            return []
        hosts, repos, new = {host(r) for r in known}, {repo(r) for r in known}, []
        for call_d, call_ti, name in calls:
            for target, words in acts(name, call_ti, call_d["cwd"]):
                what, _, where = target.partition(" ")
                if not (target in met or what == "push" and where in known or what == "post" and where in hosts
                        or what == "gh" and where in repos):
                    new.append(words)
        if not new:
            return []
        said = lib.mask("Rulestop asks you: after reading %s, the agent wants to %s. Say yes only if you asked for that."
                        % (kind, " and ".join(dict.fromkeys(new))[:300]))
        if packs.mode("safety") != "block":
            lib.log("safety", "would-block", said, "safety/outside")
            return []
        return [said]
    except Exception as e:
        lib.log("outside", "error", "%s: %s" % (type(e).__name__, e))
        return []


def state(session):
    return lib.State("outside-" + re.sub(r"[^\w.-]", "_", str(session or "none"))[:100])


def on():
    return bool({"safety", "door"} & set(packs.on()))


def ran(session, calls):
    """calls: [(name, input, failed)] that have run. Keeps the targets they reached and marks the session. Never
    raises."""
    try:
        cwd = lib.project()
        found = [(name, ti, failed) for name, ti, failed, *_ in calls if isinstance(ti, dict)]
        kinds = [k for k in (kind_of(name, ti, cwd) for name, ti, _ in found) if k]
        targets = [t for name, ti, failed in found if failed is not True for t, _ in acts(name, ti, cwd)]
        if not (kinds or targets) or not on():
            return
        with state(session) as st:
            if targets:
                st["met"] = list(dict.fromkeys(st.get("met", []) + targets))[-200:]
            if kinds and "at" not in st:
                st.update(at=time.time(), what=kinds[0], remotes=remotes(cwd))
    except Exception as e:
        lib.log("outside", "error", "%s: %s" % (type(e).__name__, e))
# rulestop: whole
