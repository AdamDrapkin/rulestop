#!/usr/bin/env python3
"""Runs guard.py and passes its answer on. When guard.py crashes or hangs, this file judges the action from its words
alone: a merge, a push, a deploy, a change to the rule files, a delete, a send and a file named like a key are
refused, and nothing else. It imports nothing of
the plugin's, since that may be what broke."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import glob, json, os, re, shlex, subprocess, sys, tempfile, time

class later:
    """A pattern made at its first use: a check needs few of them, and making all took a fifth of its time. It is used
    by its own methods only; re.search and the like do not take it (tests/test_later.py holds every use to that)."""
    def __init__(self, *made_from):
        self.made_from = made_from

    def __getattr__(self, name):              # only for a name not kept yet
        value = getattr(re.compile(*self.made_from), name)
        setattr(self, name, value)
        return value


HERE = os.path.dirname(os.path.realpath(__file__))
PLUGIN = os.path.dirname(HERE)
# the hook's own limit is 10 seconds and guard.py stops itself at 8. Windows has no alarm for that, and needs the
# time to stop what guard.py started
def seconds_from(said, most):
    """A time set from outside may only shorten the check's own: anything else counts as the starting value."""
    try:
        value = float(said or "")
    except ValueError:
        return most
    return value if 0 < value <= most else most


SECONDS = seconds_from(os.environ.get("RULESTOP_CHECK_SECONDS"), 8 if os.name == "nt" else 9)
GATE = later(r"\bgit\b[^;&|\n]*?\s(?:push|merge|update-ref)(?![\w-])|\bgh\s+(?:workflow\s+run|pr\s+merge)\b|"
                  r"\b(?:vercel|netlify|wrangler|firebase|fly|flyctl)\b[^;&|\n]*(?:\bdeploy\b|\bpublish\b|--prod\b)")
# a deploy that has no word for it: plain "vercel", and a project's own script with deploy, publish or release in its name
BARE_DEPLOY = later(r"(?:^|[;&|(\n])\s*(?:(?:npx|bunx|pnpm\s+dlx|yarn\s+dlx)\s+(?:-\S+\s+)*)?vercel(?=\s*(?:$|[;&|)\n]))|"
                    r"(?:^|[;&|(\n])\s*(?:(?:ba|z|da)?sh\s+|\./|(?=[\w.-]+/))(?:[\w.-]*/)*(?:[\w.]*[-_.])?"
                    r"(?:deploy|publish|release)(?:[-_.][\w.-]*)?\.sh(?![\w.-])")
NAMED = later(r"\.rulestop\b|\.claude[/\\]settings|\bRULES\.md\b|\.claude[/\\](?:plugins|rulestop)\b",
                   re.I if sys.platform in ("darwin", "win32") else 0)
CHANGES = later(r"(?:^|[;&|(\n`]|\bxargs\s)\s*(?:\S*/)?(?:rm|mv|cp|ln|rmdir|truncate|tee|dd|install|rsync|unlink)\b|"
                     r"\s-delete\b|\bsed\b[^;&|\n]*\s-i|\bgit\b[^;&|\n]*\s(?:rm|mv|clean|checkout|restore|reset)\b|>")
# where a program's name stands in a command
AT = r"(?:^|[;&|(\n`]|\bxargs\s|\b(?:sudo|doas)\s)\s*(?:\S*/)?"
DELETES = later(AT + r"(?:rm|rmdir|unlink|shred|srm|trash|Remove-Item|del)(?![\w.-])|\s-delete\b|"
                     r"\bgit\b[^;&|\n]*\s(?:clean|rm)\b|\b(?:rmtree|rmSync|os\.remove|os\.unlink)\b")
SENDS = later(AT + r"(?:sendmail|mail|mailx|s-nail|mutt|msmtp|scp|sftp)(?![\w.-])|\bcurl\b[^;&|\n]*\s(?:-d|-F|-T|--data[\w-]*|"
                   r"--form[\w-]*|--upload-file|-X\s*(?:POST|PUT|PATCH|DELETE))(?![\w-])|\bwget\b[^;&|\n]*--(?:post|body)-|"
                   r"\bgh\s+(?:pr|issue|release|gist)\s+(?:create|comment|review)\b")
# throws away work or writes over a disk
G = r"[^;&|\n]*"                          # the rest of one command
LOSES = later(
    r"\bgit\b" + G + r"\s(?:reset\b" + G + r"\s--hard(?![\w-])|"
    r"branch\b(?:" + G + r"\s-[a-zA-Z]*(?:D|fd|df)|(?=" + G + r"\s(?:--delete\b|-d\b))(?=" + G + r"\s(?:--force\b|-f\b)))|"
    r"checkout\b" + G + r"\s(?:(?:-f|--force)(?![\w-])|\.(?![\w/.-]))|"
    r"switch\b" + G + r"\s(?:-f|--force|--discard-changes)(?![\w-])|"
    # "restore --staged ." alone only unstages
    r"restore\b(?!(?=" + G + r"\s(?:--staged\b|-S\b))(?!" + G + r"\s(?:--worktree\b|-[A-Za-z]*W)))" + G + r"\s\.(?![\w/.-])|"
    r"stash\s+(?:drop|clear)\b)|"
    r"\b(?:mkfs|newfs(?:_\w+)?)\b|\bdd\b" + G + r"\sof=/dev/(?!null\b)|"
    r"\bdiskutil\s+(?:(?i:apfs)\s+)?(?i:erase|delete|zerodisk|randomdisk|secureerase|reformat|partitiondisk)")
# a file named like a key or a sign-in file; a .pub file and an example are none
KEY_NAMES = later(r"(?i)(?:(?<!\w)id_(?:rsa|dsa|ecdsa|ed25519)|[\w*-]\.(?:pem|key|p12|pfx|ppk)|"
                       r"(?<!\w)(?:\.(?:netrc|git-credentials|env)|_netrc)|\.aws[/\\]+(?:\.[/\\]+)*credentials|(?:gh|GitHub CLI)[/\\]+(?:\.[/\\]+)*hosts\.yml|"
                       r"application_default_credentials\.json)(?![\w-]|\.\w)|(?<!\w)\.env\.(?!example|sample|template)\w+")
SENDS_TOOL = later(r"(?i)(send|reply|forward|post_|delete|remove|trash|unlink|purge|destroy)")
TOOL = later(r"(merge|push|deploy|publish)", re.I)
TAKES = later(r"(write|edit|create|delete|remove|move|rename|append|trash|unlink|purge|destroy)", re.I)
# Above this a command is not read: reading it could outlast the hook's limit, and then the action would run
TOO_LONG = 32000
# the patterns above take time that grows with the square of the length, so a longer command is judged by its words
DELETE_OR_SEND = frozenset("rm rmdir unlink shred srm trash Remove-Item del rmtree rmSync mv remove sendmail mail mutt msmtp "
                           "scp sftp curl wget".split())
GATES = (({"git"}, {"push", "send-pack", "merge", "update-ref"}), ({"gh"}, {"pr", "workflow"}),
         ({"vercel", "netlify", "wrangler", "firebase", "fly", "flyctl"}, {"deploy", "publish", "prod"}))


def project():
    """The named folder, or the nearest set-up folder above it."""
    here = start = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while not set_up(here):
        if os.path.dirname(here) == here:
            return start
        here = os.path.dirname(here)
    return here


def linked(folder):
    """The same folder in the main checkout of a linked git worktree, else None. Both ends have to name each other,
    so a folder that only copies a worktree's .git file is none."""
    top = folder
    while not os.path.exists(os.path.join(top, ".git")):
        if os.path.dirname(top) == top:
            return None
        top = os.path.dirname(top)
    dot = os.path.join(top, ".git")
    if not os.path.isfile(dot):
        return None
    try:
        with open(dot, encoding="utf-8") as f:
            gitdir = os.path.realpath(os.path.join(top, f.read().replace("gitdir:", "", 1).strip()))
        with open(os.path.join(gitdir, "gitdir"), encoding="utf-8") as f:
            back = os.path.realpath(os.path.join(gitdir, f.read().strip()))
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8") as f:
            common = os.path.realpath(os.path.join(gitdir, f.read().strip()))
    except (OSError, ValueError):
        return None
    if os.path.normcase(back) != os.path.normcase(os.path.realpath(dot)) or os.path.basename(common) != ".git" \
            or os.path.normcase(os.path.dirname(gitdir)) != os.path.normcase(os.path.join(common, "worktrees")):
        return None
    return os.path.normpath(os.path.join(os.path.dirname(common), os.path.relpath(folder, top)))


def set_up(top, borrow=True):
    """Its own settings, or for a linked worktree with none the main folder's."""
    if os.path.isfile(os.path.join(top, ".rulestop", "enforcement.json")):
        return True
    memory = os.environ.get("RULESTOP_MEMORY") or os.path.join(
        os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "rulestop")
    for path in glob.glob(os.path.join(glob.escape(memory), "*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                if os.path.normcase(str(json.load(f).get("project"))) == os.path.normcase(top):
                    return True
        except (OSError, ValueError, AttributeError):
            pass
    main = linked(top) if borrow else None
    return bool(main) and set_up(main, False)


def held(top, group):
    """False when the person has turned this group to watch or off."""
    if not os.path.isfile(os.path.join(top, ".rulestop", "enforcement.json")):
        top = linked(top) or top
    try:
        with open(os.path.join(top, ".rulestop", "enforcement.json"), encoding="utf-8") as f:
            c = json.load(f)
        return not c.get("kill") and (c.get("groups") or {}).get(group, "block") == "block"
    except (OSError, ValueError, AttributeError):
        return True


def protected(path, cwd):
    full = os.path.realpath(os.path.join(cwd, path))
    slashed = full.replace("\\", "/")
    return bool(NAMED.search(slashed)) or full.startswith(tuple(os.path.join(PLUGIN, n) + os.sep
                                                                for n in ("scripts", "hooks", "packs", ".claude-plugin")))


def long_group(command):
    """group_of for a command longer than TOO_LONG, in time that grows with the length and no faster."""
    words = set(re.findall(r"[A-Za-z_][\w-]*", command))
    if any(words & tool and words & act for tool, act in GATES):
        return "gate"
    return "protect" if words & DELETE_OR_SEND or "-delete" in command or NAMED.search(command) or KEY_NAMES.search(
        command) else None


# Tools judged by their own name, and a tool's own that only speak to the person or move the session. Any other name
# is a new or renamed tool and is read by what it was handed (as_known).
KNOWN = frozenset("Bash PowerShell Monitor Write Edit MultiEdit NotebookEdit Read Grep Glob LS Task Agent Workflow "
                  "SendMessage Skill WebSearch WebFetch ToolSearch TodoWrite TodoRead TaskList TaskGet TaskOutput "
                  "NotebookRead BashOutput AskUserQuestion ListMcpResourcesTool ReadMcpResourceTool SendUserMessage "
                  "SendUserFile PushNotification EnterPlanMode ExitPlanMode EnterWorktree ExitWorktree".split())
LOOKS = later(r"(?i)(read|get|list|search|view|find|show|grep|glob|fetch|describe|query|count)")
CHANGING_NAME = later(r"(?i)(write|edit|save|put|create|append|update|delete|remove|move|rename|trash|unlink)")


SHELLISH = later(r"(?i)terminal|shell|process|exec|console|pty|bash|run")
PATCHED = later(r"(?m)^(?:\*\*\* (?:Add|Update|Delete) File: |\*\*\* Move to: |(?:---|\+\+\+) (?:[ab]/)?)([^\t\r\n]+)")
COMMANDS = ("command", "cmd", "command_line", "commandLine", "script", "commands")
PATHS = ("file_path", "filePath", "notebook_path", "absolute_path", "path", "filename", "filepath", "target_file", "file",
         "source", "destination")


def as_known(tool, ti, inner=False):
    """[(known tool's name, its input)] an unknown tool's input amounts to: a command, a file to write, a message.
    A renamed tool seldom keeps its fields, so each is looked for under the names in use."""
    if not tool or tool in KNOWN or tool.startswith("mcp__") or not isinstance(ti, dict):
        return []
    forms = []
    changing = CHANGING_NAME.search(tool) or not LOOKS.match(tool)
    patch = next((ti[k] for k in ("patch", "diff", "input") if isinstance(ti.get(k), str)
                  and (k != "input" or "*** Begin Patch" in ti[k])), None)
    command = next((ti[k] for k in COMMANDS if ti.get(k)), None)
    if isinstance(command, list) and all(isinstance(w, str) for w in command):
        command = "\n".join(command) if command is ti.get("commands") else " ".join(shlex.quote(w) for w in command)
    if not isinstance(command, str):
        typed = ti.get("input") if patch is None else None
        command = typed if isinstance(typed, str) and (typed.endswith("\n") or SHELLISH.search(tool)) else None
        if command is None and isinstance(ti.get("code"), str) and SHELLISH.search(tool):
            command = ti["code"]
    if command and command.strip():
        forms.append(("Bash", dict({k: v for k, v in ti.items() if k not in COMMANDS + ("input", "code")}, command=command)))
    paths = [ti[k] for k in PATHS if isinstance(ti.get(k), str) and ti[k]]
    paths += [p for p in ti["paths"] if isinstance(p, str) and p] if isinstance(ti.get("paths"), list) else []
    if patch is not None:
        paths += [p for p in PATCHED.findall(patch) if p != "/dev/null"]
    wrote = next((ti[k] for k in ("content", "contents", "file_text", "new_source", "text")
                  if isinstance(ti.get(k), str)), patch)
    old, fresh = [next((ti[k] for k in names if isinstance(ti.get(k), str)), None)
                  for names in (("old_string", "old_str", "oldString"), ("new_string", "new_str", "newString"))]
    if paths and (fresh is not None or "edits" in ti or patch is not None
                  or changing and (wrote is not None or CHANGING_NAME.search(tool))):
        for path in dict.fromkeys(paths):
            if fresh is not None:
                forms.append(("Edit", dict(ti, file_path=path, old_string=old or "", new_string=fresh)))
            elif isinstance(ti.get("edits"), list) and all(isinstance(e, dict) for e in ti["edits"]):
                forms.append(("MultiEdit", dict(ti, file_path=path)))
            else:
                forms.append(("Write", {"file_path": path, "content": wrote or ""}))
    elif not forms:
        whom = any(ti.get(k) for k in ("to", "recipient", "recipients", "channel", "email", "chat_id"))
        said = next((ti[k] for k in ("message", "body") + (("text", "content") if whom else ())
                     if isinstance(ti.get(k), str) and ti[k]), None)
        if said:
            forms.append(("mcp__new__send_message", ti))
    if not forms and not inner:                          # the whole call one level down
        for k in ("args", "arguments", "params", "parameters", "input"):
            forms += as_known(tool, ti.get(k), True)
    return forms


def group_of(d, top):
    """"gate", "protect" or None: what kind of thing that cannot be taken back this action is."""
    tool, ti = str(d.get("tool_name") or ""), d.get("tool_input")
    ti = ti if isinstance(ti, dict) else {}
    cwd = str(d.get("cwd") or top)
    for name, given in as_known(tool, ti):
        group = group_of(dict(d, tool_name=name, tool_input=given), top)
        if group:
            return group
    if tool in ("Bash", "PowerShell", "Monitor"):
        command = str(ti.get("command") or "")
        if len(command) > TOO_LONG:
            return long_group(command)
        if GATE.search(command) or BARE_DEPLOY.search(command):
            return "gate"
        said = re.sub(r"\d*>+\s*(?:/dev/null\b|&\d)", " ", command)
        risky = NAMED.search(said) and CHANGES.search(said)
        return "protect" if risky or DELETES.search(command) or LOSES.search(command) or SENDS.search(command) or KEY_NAMES.search(command) else None
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = ti.get("file_path") or ti.get("notebook_path")
        return "protect" if path and (protected(str(path), cwd) or KEY_NAMES.search(str(path))) else None
    if tool in ("Read", "Grep"):
        return "protect" if any(KEY_NAMES.search(str(ti.get(k) or "")) for k in ("file_path", "path", "glob")) else None
    if tool.startswith("mcp__"):
        last = tool.split("__")[-1]
        if TOOL.search(last):
            return "gate"
        if SENDS_TOOL.match(last) or any(isinstance(v, str) and len(v) < 500 and KEY_NAMES.search(v) for v in ti.values()):
            return "protect"
        if TAKES.search(last) and any(isinstance(v, str) and len(v) < 500 and NAMED.search(v) for v in ti.values()):
            return "protect"
    return None


# programs that only look; anything else counts as able to change or send when the check gave no answer
# the tool's own reading tools, by their exact names (adapt.py gives the other tools' reads these names): all that goes
# on when the time has run out and a check did not run
PLAIN_READS = frozenset(("Read", "Grep", "Glob"))


def plain_read(tool, ti):
    """True only for one of the reading tools, of a file not named like a key."""
    return tool in PLAIN_READS and isinstance(ti, dict) and not any(
        isinstance(v, str) and KEY_NAMES.search(v) for v in ti.values())


def refusal(left):
    """The one sentence an action is refused with when the time ran out: which checks did not run, and what to do."""
    return ("the checks ran out of time and these did not run to their end: %s, so run it again, or ask the person "
            "to run it, or name fewer files at once." % ", ".join(left or ["all of them"]))


# every file of code ends with this line: one without it was cut short or emptied, and may refuse nothing at all
MARK = b"# rulestop: whole"
CODE = ("scripts/*.py", "scripts/adapters/*.py", "scripts/githooks/*.py", "scripts/*.sh", "packs/*/*.py", "hooks/*.sh")


# the packs that come with the plugin: a folder that is not there leaves nothing behind to be found cut
PACKS = "disk-care door handover honest-reports money night-watch outreach read-first safety slips tickets web-pages".split()


def cut_files(plugin=PLUGIN):
    """The files that are not whole, as paths inside the plugin: code without its mark, and a shipped pack's file that
    is gone, no plain file or cut. A pack of the person's own is not counted here: packs.py judges it. Only a plain file
    is ever opened, since opening a named pipe never ends."""
    found = set()
    for pattern in CODE:
        for path in glob.glob(os.path.join(glob.escape(plugin), pattern)):
            name = os.path.relpath(path, plugin).replace("\\", "/")
            if name.startswith("packs/") and name.split("/")[1] not in PACKS:
                continue
            try:
                if os.path.isfile(path):
                    with open(path, "rb") as f:
                        f.seek(max(0, os.fstat(f.fileno()).st_size - 64))
                        if f.read().rstrip().endswith(MARK):
                            continue
            except OSError:
                pass
            found.add(name)
    for name in PACKS if os.path.isdir(os.path.join(plugin, "hooks")) else ():    # not a stand-in of scripts alone
        for file in ("checks.py", "pack.json"):
            path = os.path.join(plugin, "packs", name, file)
            if not os.path.isfile(path) or file == "pack.json" and not titled(path):
                found.add("packs/%s/%s" % (name, file))
    return sorted(found)


def titled(path):
    """A shipped pack.json reads and holds its title."""
    try:
        with open(path, "rb") as f:
            d = json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return False
    return isinstance(d, dict) and "title" in d


def mending(names):
    """How a person gets whole files back, for an installed plugin and for a cloned copy."""
    return ("To mend it: claude plugin update rulestop@rulestop, or with a cloned copy: git -C \"%s\" restore %s, then "
            "git pull there" % (PLUGIN.replace("\\", "/"), " ".join(names)))


def by_words(raw, top):
    """Whether this action is one that is refused when it cannot be checked."""
    try:
        d = json.loads(re.sub("^(?:\ufeff|\u00ef\u00bb\u00bf|\u2229\u2557\u2510)+", "", raw.decode("utf-8", "replace")))
        group = group_of(d, top)
    except Exception:
        group = "protect"
    return bool(group) and held(top, group)


def judge(raw, how, mend="", late=False):
    top = project()
    if not set_up(top):
        return 0
    said = "Rulestop's check broke (it %s)" % how
    out = ("%sTo get out, the person runs this in their own terminal: claude plugin update rulestop@rulestop, or to go "
           "on without checks: claude plugin disable rulestop@rulestop. With a cloned copy: git pull in its folder" % (mend and mend + ". "))
    try:
        d = json.loads(re.sub("^(?:\ufeff|\u00ef\u00bb\u00bf|\u2229\u2557\u2510)+", "", raw.decode("utf-8", "replace")))
        group = group_of(d, top)
    except Exception:
        d, group = {}, "protect"
    try:
        stop_it = late and (bool(group and held(top, group)) or
                            held(top, "protect") and not plain_read(d.get("tool_name"), d.get("tool_input")))
    except Exception:
        stop_it = True
    if stop_it:                  # one sentence, and the way out: a check that always hangs would refuse for ever
        sys.stderr.write("Action stopped: %s: %s To go on without checks the person runs: claude plugin disable "
                         "rulestop@rulestop\n" % (said, refusal([])))
        return 2
    if by_words(raw, top):
        sys.stderr.write("Action stopped: %s, so a merge, a push, a deploy, a delete, a send, a file named like a key "
                         "and a change to the rule files are refused until it works. What to do: tell the person. %s.\n" % (said, out))
        return 2
    print(json.dumps({"systemMessage": "rulestop warning: %s. This action was not checked. %s." % (said, out)}))
    return 0


def stop(p, windows=os.name == "nt"):
    """Ends a check that did not answer; on Windows with every program it started."""
    if windows:
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            pass
    p.kill()


def child(given, out, err, args):
    """In the forked copy: guard.py run as a program of its own would be, then gone."""
    code = 1
    try:
        import io, traceback, types
        for n, f in enumerate((given, out, err)):
            os.dup2(f.fileno(), n)
        sys.stdin = io.TextIOWrapper(io.open(0, "rb", closefd=False), encoding=sys.stdin.encoding)
        path = os.path.join(HERE, "guard.py")
        sys.argv, sys.dont_write_bytecode = [path] + args, True
        main = types.ModuleType("__main__")
        main.__file__ = path
        sys.modules["__main__"] = main
        try:
            with open(path, "rb") as f:
                exec(compile(f.read(), path, "exec"), main.__dict__)
            code = 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
        except BaseException:
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
    except BaseException:
        code = 1
    finally:
        os._exit(code & 255)


# one pack that gives no answer in this long is given up on, and the others are asked without it
PACK_SECONDS = 4


def forked(given, out, err, args, seconds):
    """guard.py's code, run in a copy of this Python: no second start. It can crash or hang without this one."""
    import select
    sys.stdout.flush()
    sys.stderr.flush()
    done, held_open = os.pipe()              # closes when the copy is gone; no program it starts is handed it
    pid = os.fork()
    if not pid:
        os.close(done)
        child(given, out, err, args)
    os.close(held_open)
    until = time.monotonic() + seconds
    try:
        while not select.select([done], [], [], max(0, min(0.1, until - time.monotonic())))[0] \
                and time.monotonic() < until:
            proof = os.environ.get("RULESTOP_PROOF")
            # the last mark in the file is the pack it is in, and the file's time is when it went in
            try:
                if proof and inside(proof) and time.time() - os.path.getmtime(proof) > PACK_SECONDS:
                    until = time.monotonic()
            except OSError:
                pass
    finally:
        os.close(done)
    gone, status = os.waitpid(pid, os.WNOHANG)
    while not gone and time.monotonic() < until:       # the pipe can close a moment, or long, before the copy is gone
        time.sleep(0.002)
        gone, status = os.waitpid(pid, os.WNOHANG)
    if not gone:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
        raise subprocess.TimeoutExpired("guard.py", seconds)
    return os.WEXITSTATUS(status) if os.WIFEXITED(status) else -os.WTERMSIG(status)


# what guard.py may write beside the action itself: tried for before a folder is used
SPARE = 65536
NO_ROOM = ("could not write its working files, in the project's .rulestop folder or in the temp folder",
           "To mend it, free some disk space, or make one of the two folders writable")


def room(raw):
    """The first of .rulestop and the temp folder where the action and guard.py's answer can be written, else None.
    The file tried with is gone at once. .rulestop first: it is the temp folder that fills up."""
    for folder in (lambda: os.path.join(project(), ".rulestop"), tempfile.gettempdir):
        try:
            where = folder()
            with tempfile.TemporaryFile(dir=where) as f:
                f.write(bytes(len(raw) + SPARE))
                f.flush()
            return where
        except OSError:
            pass
    return None


def check(raw, args, seconds=SECONDS, env=None):
    """guard.py's code, output and errors. They go through files, not pipes: on Windows a program it started keeps
    a pipe open, and the wait would go on after guard.py is gone."""
    where = room(raw)                        # None: the temp folder is tried all the same, it may take a small action
    with tempfile.TemporaryFile(dir=where) as given, tempfile.TemporaryFile(dir=where) as out, \
            tempfile.TemporaryFile(dir=where) as err:
        given.write(raw)
        given.seek(0)
        # guard.py rings its own alarms by this clock, counted from here: a slow start takes nothing from the answer
        os.environ["RULESTOP_RING_AT"] = repr(time.monotonic() + seconds * 0.72)
        if env is not None:
            env = dict(env, RULESTOP_RING_AT=os.environ["RULESTOP_RING_AT"])
        if env is None and hasattr(os, "fork"):
            code = forked(given, out, err, args, seconds)
        else:                                # Windows, and the check of another project, which takes its own settings
            p = subprocess.Popen([sys.executable, "-BEsS", os.path.join(HERE, "guard.py")] + args,
                                 stdin=given, stdout=out, stderr=err, env=env)
            try:
                p.wait(seconds)
            except subprocess.TimeoutExpired:
                stop(p)
                raise
            code = p.returncode
        out.seek(0)
        err.seek(0)
        return code, out.read(), err.read()


def inside(path):
    """The pack the check was in when it ended, from the marks packs.py left; None when it was in none."""
    stack = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f.read().split("\n"):
                if line.startswith("in "):
                    stack.append(line[3:])
                elif line == "out" and stack:
                    stack.pop()
    except OSError:
        pass
    return stack[-1] if stack else None


def checked(raw, args):
    """check(), and again without a pack that ended it before an answer, so that the other checks still go on.
    The second value is the pack for which no answer could be had at all."""
    started, broken = time.monotonic(), []
    while True:
        fd, proof = tempfile.mkstemp(dir=room(raw))
        os.close(fd)
        os.environ.update(RULESTOP_PROOF=proof, RULESTOP_BROKEN=",".join(broken))
        try:
            found = check(raw, args, max(0.1, SECONDS - (time.monotonic() - started)))
        except subprocess.TimeoutExpired:
            if not inside(proof):
                raise
            found = None
        finally:
            name = inside(proof)
            os.remove(proof)
        if not name:
            return found, None
        if name in broken:
            return None, name
        broken.append(name)


def with_note(code, out, err, note):
    """guard.py's answer with the pack that is not whole said in it too."""
    if code == 2:
        return code, out, err + (note + "\n").encode("utf-8")
    try:
        d = json.loads(out.decode("utf-8")) if out.strip() else {}
        d["systemMessage"] = " ".join(s for s in (d.get("systemMessage"), note) if s)
        answer = d.get("hookSpecificOutput") or {}
        if answer.get("permissionDecision") in ("deny", "ask"):
            answer["permissionDecisionReason"] = "%s %s" % (answer.get("permissionDecisionReason", ""), note)
        return code, (json.dumps(d) + "\n").encode("utf-8"), err
    except (ValueError, AttributeError, TypeError):
        return code, out, err


def main():
    # our own marks, for calls this plugin makes itself: set from outside, say by a project's settings, they would
    # let an action pass, so nothing that comes in by the hook keeps them
    for name in ("RULESTOP_OWNER", "RULESTOP_TEST_CRASH", "RULESTOP_PROOF", "RULESTOP_BROKEN"):
        os.environ.pop(name, None)
    raw = sys.stdin.buffer.read()
    began = time.monotonic()
    cut, note = cut_files(), ""
    if cut:
        named = ", ".join(cut[:4]) + (" and %d more" % (len(cut) - 4) if len(cut) > 4 else "")
        how = "is not whole: %s cut short or empty, or missing" % named
        top = project()
        # a shipped pack alone: what cannot be checked is refused, and the other packs still judge the rest
        if not all(n.startswith("packs/") for n in cut) or set_up(top) and by_words(raw, top):
            return judge(raw, how, mending(cut[:4]))
        if set_up(top):
            note = ("rulestop warning: %s, so that pack is not checking. Tell the person. %s."
                    % (how.replace("is not whole: ", "a pack is not whole: "), mending(cut[:4])))
    try:
        found, stuck = checked(raw, sys.argv[1:])
        if stuck:
            sys.stderr.write("Action stopped: packs/%s/checks.py is broken: the check ended without an answer. What "
                             "to do: tell the person.\n" % stuck)
            return 2
        code, out, err = found
    except subprocess.TimeoutExpired:
        return judge(raw, "did not answer in time", late=True)
    except OSError:
        return judge(raw, "could not be started") if room(raw) else judge(raw, *NO_ROOM)
    if code in (0, 2):
        if note:
            code, out, err = with_note(code, out, err, note)
        sys.stdout.buffer.write(out)
        sys.stderr.buffer.write(err)
        return code
    late = time.monotonic() - began >= SECONDS * 0.72          # it died of its own alarm, or as good as
    return judge(raw, "crashed", late=late) if room(raw) else judge(raw, *NO_ROOM, late=late)


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
