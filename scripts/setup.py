#!/usr/bin/env python3
"""Create the rule files in this project. It never overwrites a file.
  setup.py               RULES.md and the .rulestop/ folder
  setup.py --git-hooks   the same, plus git hooks for pushes and for merges into main or master
  setup.py --ask                       be asked yes or no before each merge, push or deploy
  setup.py --test-command "npm test"   the command that has to pass before a merge (only if none is set yet)
  setup.py --remove-git-hooks          delete the git hooks setup installed; hooks you already had stay
  setup.py --remove-git-hooks --yes    the same in a hooks folder outside this repository, which others may share
  setup.py --here                      set up in this folder although it is inside a larger repository
  setup.py --try-check '<entry>'       try a check of your own on harmless looks before adding it
    --try-text "words"                 for a check on messages: would it refuse a message with these words
  setup.py --forget                    switch off on purpose: other tools' hooks go, this computer forgets the project and its copies
  setup.py --remove-roles              delete the role files that are still as they were copied
  setup.py --tool NAME=KIND            say what a connected tool does (sends, deletes, changes or reads)
  setup.py --connections [TOOL...]     name other hooks and your connections, and sort their tools
  setup.py --roles                     list the ready-made agent roles
  setup.py --agents [keep|ours|mix NAME...] [--yes]   keep your own agents, take ours, or a mix
  setup.py --role NAME [--role NAME]   copy those agent files into .claude/agents/ ("all" for every one)
  setup.py --packs                     list the packs and whether each is on
  setup.py --pack NAME [--mode stop|warn]   switch a pack on (sets the project up first if needed)
  setup.py --pack-off NAME             switch a pack off; your choices for it are kept
  setup.py --work 1 3 [--yes]          what the agents do here (1 code, 2 websites, 3 messages to people, 4 paid tools,
                                       5 long jobs with handovers, or none): names the packs that fit; --yes switches them on
  setup.py --archive-first FOLDER...   Safety: files in these folders are not removed or emptied ("." is all);
           [--archive-to NAME]         folders are only added. The archive folder is "archive" unless named
  setup.py --add-check '<entry>'       try a new check of yours on made-up lines, then write it
    --stop "line" --pass "line"          made-up lines it must refuse and must let through
    --add-rule "the rule" [--said "their words"]   also write the rule in RULES.md (alone: a rule with no check)
  setup.py --change-check '<entry>'    change or turn off a check of yours: the person's yes, or their own terminal
  setup.py --remove-check NAME         remove a check of yours: the same
  setup.py --tie NAME                  say a check still means its rule's words: the same
  setup.py --accept-settings           a pull took away a pack or a check: accept it, the same
  setup.py --switch-on-again           shows what was on and is now off or gone, and puts it back after your yes:
                                       in your own terminal
  setup.py --approve-command           let this project's own commands (test, door) run on this computer: the same"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, select, shlex, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ahead, behind, beside, guard, lib, packs, rules, screen, ways  # noqa: E402

MARK = "rulestop-git-hook"
HOOKS = ("pre-push", "reference-transaction", "pre-commit")
THEIRS = ".rulestop-theirs"                 # the person's own hook, moved beside ours, which runs it
FILES = (("RULES.md", "RULES.md"), ("enforcement.json", ".rulestop/enforcement.json"), ("gate.md", ".rulestop/gate.md"),
         ("checks.json", ".rulestop/checks.json"), ("gitignore", ".rulestop/.gitignore"))


TICKET_RULE = ".claude/rules/rulestop-tickets.md"


def ticket_rule():
    """A new project only: Claude Code reads this file at each start and writes tickets unasked. Deleting it stops that."""
    path = os.path.join(lib.project(), TICKET_RULE)
    why = lib.bad_link(path)
    if why or os.path.exists(path):
        print("kept    %s%s" % (TICKET_RULE, ": not written, it %s" % why if why else ""))
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    copy(os.path.join(lib.PLUGIN, "templates", "ticket-rule.md"), path)
    print("created %s (your agent writes a ticket for each job; delete this file to stop that)" % TICKET_RULE)


def hooks_folder():
    r = subprocess.run(["git", "rev-parse", "--git-path", "hooks"], cwd=lib.project(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return None if r.returncode else os.path.join(lib.project(), r.stdout.strip())


def copy(source, path):
    """A new file whole or not at all."""
    with open(source, "rb") as f:
        lib.write_whole(path, f.read())


def hook_body():
    """The git hook as setup writes it for this project."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=lib.project(), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    inside = os.path.relpath(lib.project(), os.path.realpath(top)).replace("\\", "/") if top else "."
    with open(os.path.join(lib.PLUGIN, "scripts", "githooks", "gate_check.py"), encoding="utf-8") as f:
        return f.read().replace('PROJECT = "."', "PROJECT = %r" % inside)


def remove_git_hooks(names=None, yes=False, again=None):
    """Returns False when nothing was removed because the folder is shared and there was no yes."""
    folder = hooks_folder()
    if folder and not yes and not in_repository(folder) and any(
            os.path.isfile(p) and MARK in lib.read(p)
            for p in (os.path.join(folder, n) for n in (HOOKS if names is None else names))):
        print("Nothing was removed from %s: that hooks folder is outside this repository, so other repositories may use "
              "the same hooks. If none of them needs them, the person runs: %s"
              % (folder, again or behind.line("setup.py", "--remove-git-hooks", "--yes")))
        return False
    for name in HOOKS if names is None else names:
        target = os.path.join(folder or "", name)
        if not folder or not os.path.lexists(target):
            continue
        now, ours = b"", hook_body().encode("utf-8")
        if os.path.isfile(target) and not os.path.islink(target):
            with open(target, "rb") as f:
                now = f.read()
        rest = ours.partition(b"\n")[2]           # all but the first line, which theirs may stand above
        if now == ours:
            os.remove(target)
            print("removed %s" % target)
            if os.path.lexists(target + THEIRS):
                os.replace(target + THEIRS, target)
                print("put your own %s hook back" % name)
        elif rest in now:
            left = now.replace(rest, b"", 1)      # the first line stays, so their lines run as they did
            lib.write_whole(target, left)
            print("kept your lines in %s and took Rulestop's part out" % target)
        elif b'"""' + MARK.encode() + b". " in now:
            print("%s holds Rulestop's hook with changes, so it is left as it is. Take Rulestop's part out in your editor." % target)
        else:
            print("kept your own %s hook" % name)
    return True


def forget_approvals():
    """The yes to this project's own commands, and no other project's: its file has this folder's name."""
    path = os.path.join(lib.memory_folder(), "approved", os.path.basename(lib.memory_file(lib.project())))
    try:
        os.remove(path)
    except FileNotFoundError:
        return
    try:
        os.rmdir(os.path.dirname(path))         # only when no other project has one
    except OSError:
        pass


def forget_words():
    """This project's switch for keeping what is typed (words_kept.py): a file of ours, so it goes with the project."""
    path = os.path.join(lib.memory_folder(), "words", os.path.basename(lib.memory_file(lib.project()))[:-len(".json")])
    for remove, what in ((os.remove, path), (os.rmdir, os.path.dirname(path))):   # the folder only when it is empty
        try:
            remove(what)
        except OSError:
            pass


def still_on():
    """The other folders on this computer that are still switched on, from the copies kept of their settings."""
    found, here = set(), os.path.normcase(lib.project())
    try:
        names = os.listdir(lib.memory_folder())
    except OSError:
        return []
    for name in names:
        if not name.endswith(".json"):
            continue
        try:
            folder = json.loads(lib.read(os.path.join(lib.memory_folder(), name)))["project"]
            if os.path.normcase(folder) != here and os.path.isdir(folder):
                found.add(folder)
        except (ValueError, KeyError, TypeError):
            pass                              # not a project's copy
    return sorted(found)


def role_files():
    """(name, the project's file, True when it is still as the plugin wrote it) for each role file in the project."""
    folder = os.path.join(lib.PLUGIN, "roles")
    out = []
    for name in sorted(f[:-3] for f in os.listdir(folder) if f.endswith(".md")):
        path = os.path.join(lib.project(), ".claude", "agents", name + ".md")
        if os.path.isfile(path):
            same = lib.role_unchanged(name, path)
            out.append((name, path, same))
    return out


def left_behind():
    found = [".claude/agents/%s.md" % n for n, _, _ in role_files()]
    if found:
        print("Role files stay when Rulestop is removed: %s. Before you uninstall, this removes only those still unchanged:"
              % ", ".join(found))
        print("  " + behind.line("setup.py", "--remove-roles"))


def remove_roles():
    for name, path, same in role_files():
        if same:
            os.remove(path)
            print("removed .claude/agents/%s.md" % name)
        else:
            print("kept    .claude/agents/%s.md (it is not as it was copied)" % name)
    return 0


def roles(argv):
    """Copy ready-made agent files into the project. A file that is already there is left as it is."""
    folder = os.path.join(lib.PLUGIN, "roles")
    names = sorted(f[:-3] for f in os.listdir(folder) if f.endswith(".md"))
    if "--roles" in argv:
        for name in names:
            line = next(l for l in lib.read(os.path.join(folder, name + ".md")).split("\n") if l.startswith("description:"))
            print("%s: %s" % (name, line.split(":", 1)[1].strip()))
        return 0
    wanted = [(argv[k + 1:k + 2] or [""])[0] for k, a in enumerate(argv) if a == "--role"]
    if "all" in wanted:
        wanted = names
    unknown = [n for n in wanted if n not in names]
    if unknown:
        print("no role named %r, so nothing was copied. There are: %s" % (unknown[0], ", ".join(names)))
        return 1
    target = os.path.join(lib.project(), ".claude", "agents")
    os.makedirs(target, exist_ok=True)
    for name in wanted:
        path = os.path.join(target, name + ".md")
        if os.path.lexists(path):
            print("kept    .claude/agents/%s.md" % name)
        else:
            copy(os.path.join(folder, name + ".md"), path)
            print("created .claude/agents/%s.md" % name)
    left_behind()
    return 0


def unreadable():
    """The plain line for the first settings file of ours that would lose something if written back, or ""."""
    for name in ("enforcement.json", "packs.json"):
        if os.path.isfile(lib.home(name)):
            try:
                lib.strict_json(lib.home(name))
            except ValueError as e:
                return ".rulestop/%s: %s" % (name, e)
    return ""


def test_command(value):
    """Set the test command if one was given and none is set, and say where things stand."""
    path = lib.home("enforcement.json")
    try:
        settings = json.loads(lib.read(path))
        now = str(settings.get("test_command") or "").strip()
    except (ValueError, AttributeError):
        print("could not read .rulestop/enforcement.json, so the test command was not set")
        return
    if value and now:
        print("The test command is already %r, so it was not changed. Edit .rulestop/enforcement.json to change it." % now)
    elif value:
        settings["test_command"] = now = value
        lib.write_setting("enforcement.json", json.dumps(settings, indent=2) + "\n")
        lib.approve(value)              # typed here: the agent's own call with --test-command is refused by the hook
    if now:
        print("Before a merge, this has to pass: " + now)
    else:
        print('No test command is set, so merges are not tested. To set one, put it in "test_command" '
              "in .rulestop/enforcement.json (in your own editor), then run setup.py --approve-command.")


def ask_reasons():
    """Plain setup: switch the reasons on where only a pack had been asked for; what the person left out stays out."""
    path = lib.home("enforcement.json")
    try:
        settings = json.loads(lib.read(path))
        gate = settings.get("gate", ["merge", "push", "deploy"])
        if not isinstance(gate, list):
            return
    except (ValueError, AttributeError):
        return
    every = ["merge", "push", "deploy"]
    if "gate_not_asked" in settings:
        if settings.pop("gate_not_asked") is True and gate == []:
            settings["gate"] = gate = list(every)
            print("Merges, pushes and deploys now need a logged reason.")
        lib.write_setting("enforcement.json", json.dumps(settings, indent=2) + "\n")
    off = [k for k in every if k not in gate]
    if off:
        print('No logged reason is asked for: %s. It is left out of "gate" in .rulestop/enforcement.json, '
              "and setup does not put it back." % ", ".join(off))
    elif lib.mode("gate") != "block":
        print("A missing reason is only noted, not stopped: .rulestop/enforcement.json is set that way.")


def in_repository(folder):
    """False for a hooks folder outside this repository, which other projects may share: nothing there is moved."""
    r = subprocess.run(["git", "rev-parse", "--show-toplevel", "--git-common-dir"], cwd=lib.project(), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    real = os.path.realpath(folder) + os.sep
    return any(real.startswith(os.path.realpath(os.path.join(lib.project(), top)) + os.sep) for top in r.stdout.split("\n") if top)


def git_hooks():
    """Returns the names of the hooks this call installed."""
    folder, new = hooks_folder(), []
    if not folder:
        print("not a git repository: no git hooks installed")
        return new
    os.makedirs(folder, exist_ok=True)
    if not in_repository(folder):
        print("Note: %s is outside this repository, so other repositories may use it, and hooks installed there run for "
              "their commits and pushes too." % folder)
    for name in HOOKS:
        target = os.path.join(folder, name)
        if os.path.isfile(target) and lib.read(target) == hook_body():
            print("already installed %s" % target)
            continue
        beside_theirs = os.path.isfile(target) and os.access(target, os.X_OK) and in_repository(folder) \
            and MARK not in lib.read(target)
        if beside_theirs:
            os.replace(target, target + THEIRS)          # moved, not changed: removal moves it back
        elif os.path.lexists(target):
            print("kept your own %s hook; not installed" % name)
            continue
        if lib.bad_link(target):
            print("not installed: %s %s" % (target, lib.bad_link(target)))
            continue
        lib.write_whole(target, hook_body(), 0o755)
        new.append(name)
        print("installed %s" % target)
        if beside_theirs:
            print("your own %s hook still runs, first: it is now %s%s" % (name, name, THEIRS))
    return new


def not_in_place():
    """The git hooks of ours that git would not run: not there, holding no part of ours, or not allowed to run."""
    folder = hooks_folder()
    paths = [(name, os.path.join(folder or "", name)) for name in HOOKS]
    return [name for name, p in paths if not (folder and os.access(p, os.X_OK) and os.path.isfile(p) and MARK in lib.read(p))]


def host_lines():
    """What git never sees, and where the host's own stop for its merge button is switched on. Nothing is changed there."""
    r = subprocess.run(["git", "remote", "get-url", "origin"], cwd=lib.project(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    found = re.search(r"(github\.com|gitlab\.com)(?::\d+)?[:/]+([\w.-]+(?:/[\w.-]+)+?)/?$", re.sub(r"(\.git)?/*$", "", r.stdout.strip()))
    if found and found.group(1) == "github.com":
        where = "https://github.com/%s/settings/branches" % found.group(2)
    elif found:
        where = "https://gitlab.com/%s/-/settings/repository, under Protected branches" % found.group(2)
    else:
        where = "your host's settings for the repository (GitHub: Settings, Branches; GitLab: Settings, Repository)"
    print("Git does not see the merge button on a website: switch on branch protection for your main branch at %s." % where)
    print("Git sees no deploy: nothing in git stops one, so only your coding tool's own check can.")


FOLDER_FORM = ('{"name": "old-migrations", "files": "migrations/", "never": "edit", "reason": "...", "fix": "...", '
               '"mode": "watch"}')
UNSEEN = ("LEFT OPEN: a script or program that changes a file by itself, a connected tool whose name does not say it "
          "writes or deletes or that names no path, and anything done outside this agent.")


def ask_first():
    path = lib.home("enforcement.json")
    try:
        settings = json.loads(lib.read(path))
        settings["ask"] = True
    except (ValueError, TypeError):
        print("could not read .rulestop/enforcement.json, so the question was not switched on")
        return
    lib.write_setting("enforcement.json", json.dumps(settings, indent=2) + "\n")
    print("You are now asked yes or no before each merge, push or deploy that the checks can read.")


def second_nets():
    """The two things that hold where reading a command cannot: offered, never switched on unasked."""
    offers, folder = [], hooks_folder()
    if folder and not any(MARK in lib.read(os.path.join(folder, n)) for n in ("pre-push", "reference-transaction")):
        offers.append(("Shall git itself refuse a push, or a merge into main, that has no logged reason? That also holds "
                       "one made by a script or another program, which reading the command can miss. It does nothing "
                       "for a delete, and someone at a terminal can skip it.", "--git-hooks"))
    if lib.config().get("ask") is not True:
        offers.append(("Do you want to be asked yes or no before each merge, push or deploy? A reason the agent logs is "
                       "its own note; this answer is yours. A command the checks cannot read is not asked about, and "
                       "with nobody there to answer the action does not go through.", "--ask"))
    for question, flag in offers:
        print('Ask the person, once: "%s" Only on their yes, run: %s' % (question, behind.line("setup.py", flag)))
    host_lines()


def folder_check(entry):
    """What a "files" entry watches. Returns 1 when the entry is not complete."""
    try:
        wrong = ways.mistake(entry)
    except (re.error, TypeError) as e:
        wrong = str(e)
    wrong = wrong or next(("an entry has no %s" % k for k in ("name", "reason", "fix") if not isinstance(entry.get(k), str)), None)
    if wrong:
        print("that is not a check entry: %s" % wrong)
        return 1
    if "files" in entry and not any(os.path.exists(p) for p in ways.roots(entry)):
        print("Nothing is at %s in this project now, so look at the spelling." % entry["files"])
    if "files" in entry and re.search(r"[|\\]", entry["files"]):
        print('that is not a check entry: "files" is a file, a folder or a * wildcard, not a pattern. Write one '
              "entry for each, such as \"prices.md\" and \"price-lists/\".")
        return 1
    new = next((k for k in ("max_amount", "each", "names_of", "details") if k in entry), None)
    if new:
        where = entry.get("files")
        sends = "messages sent by connected tools (%s)" % (entry.get("tool") or "send, reply, forward, draft")
        seen = ", ".join(([("what Write, Edit, the shell and connected tools put into %s" % where)] if where else [])
                         + ([sends] if new in ways.WHOLE and (not where or "tool" in entry or new == "max_amount") else []))
        print({"max_amount": "It stops an amount over %s with a currency sign or word, commas and k included; a bare "
                             "number or an amount in words passes. Watched: %s." % (entry.get("max_amount"), seen),
               "each": "It stops what matches %s unless it stands in %s. Watched: %s." % (entry.get("each"), entry.get("stands_in"), seen),
               "names_of": "It stops the names of what is in %s (file and folder names, not what they hold) in each "
                           "other's files. Watched: %s." % (entry.get("names_of"), seen),
               "details": "It stops a name or detail listed in %s from going to another address. One person a line: "
                          "Name <address> | detail. You keep that file. Watched: %s." % (entry.get("details"), seen)}[new])
        if new == "each" and entry.get("sum"):
            print("A figure that is not there also passes when the figures written beside it that stand there add up "
                  "to it, all of them. A quantity times a rate on one line passes; no percentages are worked out.")
        elif new == "each" and re.search(r"(?i)\b(sums?|totals?|add(ed|s)? up)\b", "%s %s" % (entry.get("reason"), entry.get("fix"))):
            print('This entry does not add up: a right total is refused too. Add "sum": true to it, or take sums out '
                  "of its words.")
        for name in [entry.get("stands_in"), entry.get("details")]:
            if name and not os.path.isfile(os.path.join(lib.project(), name)):
                print("%s is not there now, so look at the spelling." % name)
        print("LEFT OPEN: the same thing said in other words, what an attached file holds, mail sent through the shell, "
              "a script or program that writes by itself.")
        return 0
    if "no" in entry:
        print("It stops %s being written into %s. Watched: Write, Edit, MultiEdit, NotebookEdit; shell commands that write "
              "there with echo, printf, cat or tee, or copy or move a file in; connected tools that write a named path."
              % (entry["no"], entry["files"]))
        print(UNSEEN)
        return 0
    what = ("keeps the lines matching %s" % entry["keep"] if "keep" in entry else
            "stops removing a line, or removing or emptying" if entry.get("rows") else
            {"delete": "stops removing or emptying", "edit": "stops changing or removing (new files pass)",
             "rewrite": "stops changing or removing a line (new lines and files pass)"}[entry["never"]])
    print("It %s in %s. Watched: Write, Edit, MultiEdit, NotebookEdit; shell commands (rm, mv, cp, >, tee, sed -i, "
          "find -delete, git rm, checkout and restore); connected tools that write, move or delete a named path."
          % (what, entry["files"]))
    print(UNSEEN)
    return 0


SENDING = ("send_message", "send_email", "reply", "forward", "create_draft", "update_draft")
PLAIN = "Reminder: your visit is on Monday at 9:00. Reply STOP to opt out."


def message_check(entry, found, text):
    """A rule about what a message holds, tried on made-up send calls. Nothing is sent."""
    tool = entry.get("tool") or "Bash"
    taken = [n for n in SENDING if re.fullmatch(tool, "mcp__mail__" + n)]
    if not taken:
        print("Only shell commands and send tools can be tried this way. Not tried.")
        return 0
    print("Takes connected tools named like: %s. Look at what yours are called." % ", ".join(taken))
    hit = lambda words: bool(found.search(guard.new_text({"to": "sam@example.com", "body": words})))
    bad = 0
    if hit(PLAIN):
        print("It would also refuse a plain message: %s" % PLAIN)
        bad = 1
    if text:
        print("It %s a message that says: %s" % ("would refuse" if hit(text) else "would let through", text))
        bad = bad or (0 if hit(text) else 1)
    else:
        print('Try your own words too: add --try-text "a sentence that must be refused".')
    print("It reads for the words in its pattern only: the same thing said in other words passes, and so does "
          "what is inside an attached file.")
    return bad


NAMES_A_FILE = re.compile(r"/|\\\.[A-Za-z0-9]+")       # a folder, or a file's ending, in a pattern


def left_open(tool, match=""):
    """The ways of changing a file that an entry with a pattern does not watch."""
    takes = lambda name: bool(re.fullmatch(tool, name))
    written = takes("Write") or takes("Edit")          # guard.own_hit reads the other ways of writing for it too
    gaps = [] if takes("Bash") else [
        "the shell, except what echo, printf, cat with a here-document and tee write" if written else "the shell"]
    if not written:
        gaps += [", ".join(w for w in ways.WRITERS if not takes(w))]
    if not (takes("mcp__files__write_file") and takes("mcp__files__delete_file")):
        gaps.append("connected tools")
    if gaps:
        # the form for files is no advice for a check of a command, unless its pattern names a file or a folder
        print("LEFT OPEN: %s." % ", ".join(gaps) + ("" if takes("Bash") and not NAMES_A_FILE.search(match) else
              " If the rule is about a file or a folder, use this form, which watches them all: %s" % FOLDER_FORM))


def try_check(body, text=""):
    """What would this check watch, and would it also stop a command that only looks? Returns 1 when it would."""
    try:
        entry = json.loads(body)
        if ways.is_form(entry):
            return folder_check(entry)
        import guard
        pattern = entry.get("match") or ("" if guard.names_calls(entry) else entry["match"])
        found = re.compile(pattern)
    except (ValueError, KeyError, TypeError, re.error) as e:
        print("that is not a check entry: %s" % e)
        return 1
    left_open(entry.get("tool") or "Bash", str(entry.get("match") or ""))
    if (entry.get("tool") or "Bash") != "Bash":
        return message_check(entry, found, text)
    words = re.findall(r"[A-Za-z][A-Za-z0-9_-]+", re.sub(r"\\[A-Za-z]", " ", pattern))
    looks = [look % w for w in words + [" ".join(words)] if w
             for look in ("which %s", "grep -r '%s' .", "ls %s*", "cat %s-notes.md", "echo '%s'")]
    hit = next((look for look in looks if found.search(look)), None)
    if not hit:
        print("It let %d harmless looks through. Try it on watch first all the same." % len(looks))
        return 0
    print("This check would also stop a harmless look: %s" % hit)
    if re.fullmatch(r"(\\b)?[A-Za-z0-9_ -]+(\\b)?", pattern):
        narrow = dict(entry, match=r"(^|[;&|\n]\s*)(sudo\s+)?" + r"\s+".join(words) + r"(?=\s|$)")
        print("The narrower one below only matches at the start of a command, so it misses one run through env, xargs or a script.")
        print("Narrower: " + json.dumps(narrow))
    else:
        print("Make it match only the command itself, then try again.")
    return 1


ADDING = ("--add-check", "--add-rule", "--stop", "--pass", "--said", "--beside")
ONE_VALUE = ("--tool", "--test-command", "--try-check", "--try-text", "--role", "--pack", "--pack-off", "--mode", "--archive-to",
             "--change-check", "--remove-check", "--tie") + ADDING
MANY_VALUES = ("--connections", "--archive-first", "--agents", "--work")
NO_VALUE = ("--ask", "--git-hooks", "--remove-git-hooks", "--here", "--forget", "--yes", "--remove-roles", "--roles", "--packs", "--no-look", "--no-rules", "--accept-settings", "--approve-command", "--switch-on-again", "--every-message")


def unknown_word(argv):
    """The first word that is neither an option nor an option's value, or None."""
    k, open_list = 0, False
    while k < len(argv):
        word = argv[k]
        if word in ONE_VALUE:
            k, open_list = k + 2, False
            continue
        if word in MANY_VALUES or word in NO_VALUE:
            open_list = word in MANY_VALUES
        elif word.startswith("-") or not open_list:
            return word
        k += 1
    return None


# orders that are carried out alone: another one beside them would be skipped without a word
ALONE = {"--role": ("--role",), "--roles": ("--roles",), "--packs": ("--packs",), "--forget": ("--forget",),
         "--try-check": ("--try-check", "--try-text"), "--tool": ("--tool",), "--connections": ("--connections",),
         "--remove-roles": ("--remove-roles",), "--remove-git-hooks": ("--remove-git-hooks", "--yes"),
         "--work": ("--work", "--yes"), "--every-message": ("--every-message",),
         "--add-check": ADDING, "--add-rule": ADDING, "--change-check": ("--change-check",),
         "--remove-check": ("--remove-check",), "--tie": ("--tie",), "--accept-settings": ("--accept-settings",),
         "--switch-on-again": ("--switch-on-again",),
         "--approve-command": ("--approve-command",), "--agents": ("--agents", "--yes")}
ALONG = ("--here", "--no-look", "--no-rules")
# an option that only says more about another: alone it would run a whole set-up and be read by nothing
GOES_WITH = {"--mode": ("--pack", "--pack-off", "--archive-first"), "--archive-to": ("--archive-first",),
             "--try-text": ("--try-check",)}
NEEDS_NAME = ("--pack", "--pack-off", "--role")


def half_said(argv):
    """The line for an order with a part missing, or ""."""
    for word, others in GOES_WITH.items():
        if word in argv and not any(o in argv for o in others):
            return "%s goes with %s." % (word, " or ".join(others))
    for k, word in enumerate(argv):
        next_one = (argv[k + 1:k + 2] or [""])[0]
        if next_one and not next_one.startswith("--"):
            continue
        if word in NEEDS_NAME:
            return "%s needs a name after it. %s lists them." % (word, "--roles" if word == "--role" else "--packs")
        if word == "--test-command":
            return '--test-command needs the command after it, in quotes, such as --test-command "npm test".'
        if word == "--try-check":
            return ("--try-check needs a check entry after it, in quotes, such as "
                    "--try-check '{\"match\": \"npm publish\"}'.")
    return ""


def skipped(argv):
    """(the order that runs alone, one that would be skipped beside it), or None."""
    given, k = [], 0
    while k < len(argv):
        if argv[k] in ONE_VALUE + MANY_VALUES + NO_VALUE and argv[k] not in ALONG:
            given.append(argv[k])
        k += 2 if argv[k] in ONE_VALUE else 1
    for first in given:
        other = next((w for w in given if first in ALONE and w not in ALONE[first]), None)
        if other:
            return first, other
    return None


# what the agents do here -> the packs that fit; Safety is offered to everyone
WORK = (("code", ("honest-reports", "tickets", "slips", "read-first")), ("websites", ("web-pages",)),
        ("messages to people", ("outreach",)), ("paid tools", ("money",)),
        ("long jobs with handovers", ("handover", "door", "disk-care")))
NEEDS = {"web-pages": 'needs your facts file named: "facts"', "handover": 'needs your handover file named: "handover_file"',
         "read-first": 'needs the files to open first: "files"'}


def at_terminal():
    """A person is there to answer: not a program, and not an agent's call."""
    # a program started with its input closed has no sys.stdin at all
    return bool(sys.stdin and sys.stdin.isatty()) and sys.stdout.isatty() and not screen.held_by_an_agent()


# An agent can hold a terminal and not say so, and then nobody will ever type. Every question here takes only a yes
# that was typed, so no answer is safe: nothing is switched on, and no further question is asked.
NO_ANSWER, SILENT = 90, []      # seconds


def answer(question):
    if SILENT:
        return ""
    try:
        if os.name != "nt":                 # Windows cannot wait on its console this way
            print(question, end="", flush=True)
            if not select.select([sys.stdin], [], [], NO_ANSWER)[0]:
                SILENT.append(True)
                print("\nNo answer in %d seconds, so nothing is taken as a yes." % NO_ANSWER)
                return ""
            question = ""
        return input(question).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def fitting(numbers):
    """The packs for the kinds of work with these numbers. Safety is offered to everyone."""
    return {"safety"}.union(*(names for k, (_, names) in enumerate(WORK, 1) if str(k) in numbers))


def name_fits(fits):
    print("\nPacks that fit:")
    for name, what in screen.PACKS:
        if name in fits:
            print("  %-16s%s" % (name, what))
            if name in NEEDS:
                print("  %-16s(%s in .rulestop/packs.json)" % ("", NEEDS[name]))
    warn = only_warn(fits)
    if warn:
        print("\nThese will only warn: they stop nothing: %s. Stopping is recommended. To have one stop, after the yes "
              "run its line:" % ", ".join(warn))
        stop_lines(warn)


def only_warn(fits):
    """The packs among these that, switched on, only warn."""
    return [name for name, _ in screen.PACKS if name in fits and packs.mode(name) == "watch"]


def stop_lines(names):
    for name in names:
        print("  " + behind.line("setup.py", "--pack", name, "--mode", "stop"))


def switch_on(fits):
    for name, _ in screen.PACKS:
        if name in fits:
            packs.switch(name, value=True)
    lib.remember()
    print("Switched on: %s." % ", ".join(name for name, _ in screen.PACKS if name in fits))
    warn = only_warn(fits)
    if warn:
        print("Only warn, stopping nothing: %s. To have one stop:" % ", ".join(warn))
        stop_lines(warn)


EVERY = ("After each of your messages, shall your agent ask itself whether you corrected it? "
         "It costs a little of your plan each time.")


def ask_every():
    """The one question about every message, where Slips is on and it is off. Off unless the answer is yes."""
    if "slips" not in packs.on() or packs.settings("slips").get("every_message") is True:
        return
    if at_terminal():
        if answer(EVERY + " yes or no: ") in ("y", "yes"):
            every_message()
        return
    script = os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/")
    print('Ask the person, once: "%s" Only on a yes run: python3 "%s" --every-message' % (EVERY, script))


def every_message():
    packs.keep("slips", every_message=True)
    lib.remember()
    print('ON: after each message you type, your agent asks itself whether you corrected it (in Claude Code). The record '
          'keeps no words of your messages: number, time, length and the answer. To switch it off, set '
          '"every_message": false for slips in .rulestop/packs.json.')


def ask_packs():
    """One question, the packs that fit, one yes. Only those are switched on."""
    print("\nWhat do your agents do here? Type the numbers, several are fine (such as 1 3), or press Enter for none.")
    for k, (what, _) in enumerate(WORK, 1):
        print("  %d  %s" % (k, what))
    fits = fitting(re.findall(r"\d", answer("> ")))
    name_fits(fits)
    if answer("Switch these on? yes or no: ") not in ("y", "yes"):
        print("No pack was switched on.")
        return
    switch_on(fits)
    ask_every()


def ask_through_the_agent():
    """Nobody is at a terminal, so the same one question goes to whoever runs this, with what to run on the answer."""
    script = os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/")
    print('Ask the person, once: "In this project, what do the agents do here: code, websites, messages to people, paid '
          'tools, long jobs?" Then run, with the numbers of their answer (1 code, 2 websites, 3 messages to people, '
          '4 paid tools, 5 long jobs; none for none): python3 "%s" --work 1 3' % script)


def work(argv):
    """--work: name the packs that fit the answer. With --yes, the person's one yes, switch those on."""
    words = []
    for word in argv[argv.index("--work") + 1:]:
        if word.startswith("--"):
            break
        words += word.split(",")
    numbers = [str(k) for k in range(1, len(WORK) + 1)]
    if words != ["none"] and (not words or any(w not in numbers for w in words)):
        print("Nothing was changed: --work needs the numbers of what the agents do, such as --work 1 3, or --work none.")
        return 2
    fits = fitting(words)
    if "--yes" not in argv:
        name_fits(fits)
        print("Ask the person for one yes to these. Only on it, run: %s"
              % behind.line("setup.py", "--work", *words, "--yes"))
        return 0
    if not lib.is_set_up():
        print("Nothing was changed: the checks are not set up here. Run setup.py first.")
        return 1
    if unreadable():
        print("Nothing was changed: %s. Mend that file first." % unreadable())
        return 1
    switch_on(fits)
    deletes_said()
    ask_every()
    import doctor                       # here: doctor imports this file
    print(doctor.short())
    return 0


def only_sets_up(argv):
    """Is this a set-up of the whole project, and not an order for one thing? Then the question belongs to it."""
    k = 0
    while k < len(argv):
        if argv[k] not in ("--here", "--git-hooks", "--test-command"):
            return False
        k += 2 if argv[k] == "--test-command" else 1
    return True


def see_packs():
    print('To see the packs: python3 "%s" --packs' % os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/"))


def deletes_said():
    """One line, so that nobody takes setup for a stop on deleting."""
    if "safety" not in packs.on():
        print("No delete is stopped until the Safety pack is switched on: %s" % behind.line("setup.py", "--pack", "safety"))
    elif packs.mode("safety") != "block":
        print("The Safety pack only warns, so it stops no delete.")


def pack_said(name):
    """The last lines after a pack is switched on: what stays off, then what is on, what it does and how to end it."""
    script = os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/")
    off = [n for n in packs.names() if n not in packs.on()]
    if off:
        print("Off: %s." % ", ".join(off))
    how = packs.mode(name)
    if name not in packs.on() or how == "off":
        print('NOT on: %s. .rulestop/enforcement.json turns it off, so nothing of it is checked. All packs: python3 "%s" '
              "--packs" % (name, script))
        return
    print('ON: %s, %s. %s Switch it off: %s . Each check of every pack: python3 "%s" --packs'
          % (name, "stops" if how == "block" else "warns only and holds nothing", packs.meta(name)["title"],
             behind.line("setup.py", "--pack-off", name), script))
    if name == "slips":
        ask_every()


SAY_ON = True        # connect.py says it itself where it first has to ask the other tool whether it loads us


def main(argv):
    try:
        argv, elsewhere = behind.only_here(argv, lib.project())
        if elsewhere:
            print(elsewhere)
            return 2
        code = run(argv)
        if code == 0 and lib.is_set_up() and not {"--forget", "--help", "-h"} & set(argv):
            behind.project_id(outside=os.path.isfile(lib.memory_file(lib.project())))   # connect.py sets up inside the project only
        if lib.off_note():                  # said after whatever was asked for: the hooks cannot say it
            print(lib.off_note())
        return code
    except OSError as e:
        if not e.filename:
            raise
        print(lib.not_written(e))
        return 1


def run(argv):
    # asked for help, or a word it does not know: say the options and change nothing
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    word = unknown_word(argv)
    if word is not None:
        print("Nothing was changed: %r is not an option of setup.py.\n\n%s" % (word, __doc__))
        return 2
    both = skipped(argv)
    if both:
        print("Nothing was changed: %s and %s are not done in one call. Run each on its own." % both)
        return 2
    if half_said(argv):
        print("Nothing was changed: " + half_said(argv))
        return 2
    if any(a in argv for a in ADDING + ("--change-check", "--remove-check", "--tie")):
        import own
        if not any(a in argv for a in ("--add-check", "--add-rule", "--change-check", "--remove-check", "--tie")):
            print("Nothing was changed: --stop, --pass and --said go with --add-check or --add-rule.")
            return 2
        if unreadable():
            print("Nothing was changed: %s. Mend that file first." % unreadable())
            return 1
        return own.main(argv)
    if "--accept-settings" in argv or "--approve-command" in argv:
        import own
        if not lib.is_set_up():
            print("Nothing was changed: the checks are not set up here. Run setup.py first.")
            return 1
        if unreadable():
            print("Nothing was changed: %s. Mend that file first." % unreadable())
            return 1
        return own.accept() if "--accept-settings" in argv else own.approve()
    if "--switch-on-again" in argv:
        if not lib.is_set_up():
            print("Nothing was changed: the checks are not set up here. Run setup.py first.")
            return 1
        if lib.settings_gone():
            print("Nothing to switch on: the settings in .rulestop/ are gone from the folder, and the ones seen last are "
                  "still in force. Take the files back from git to have them again, or switch off with --forget.")
            return 0
        lib.remember()                                  # a change made by hand since the last call is read first
        back = lib.switch_on_again(write=False)
        if not back:
            print("Nothing that was on is off now.")
            return 0
        print("This would switch on again: %s." % ", ".join(back))
        if not at_terminal():
            print("Nothing was changed: the yes is typed by you, in your own terminal.")
            return 1
        if answer("Type yes to switch these on again: ") != "yes":
            print("Nothing was changed.")
            return 1
        print("Switched on again: %s." % ", ".join(lib.switch_on_again()))
        lib.remember()
        return 0
    if "--agents" in argv:
        import agents_choice
        return agents_choice.main(argv[argv.index("--agents") + 1:])
    if "--yes" in argv and "--remove-git-hooks" not in argv and "--work" not in argv:
        print("Nothing was changed: --yes goes with --remove-git-hooks or --work.")
        return 2
    if "--work" in argv:
        return work(argv)
    if "--remove-git-hooks" in argv:
        folder = hooks_folder()
        if not folder or not any(os.path.lexists(os.path.join(folder, n)) for n in HOOKS):
            print("No git hooks here, so nothing was changed.")
        return 0 if remove_git_hooks(yes="--yes" in argv) else 1
    if "--remove-roles" in argv:
        if not role_files():
            print("No role files in .claude/agents/ here, so nothing was changed.")
        return remove_roles()
    if "--connections" in argv:
        tools = argv[argv.index("--connections") + 1:]
        lines = beside.hook_lines() + beside.connection_lines(tools)
        unknown = [t for t in dict.fromkeys(tools) if ahead.unknown_tool(t)]
        if unknown:
            lines.append("Ask the person now what each of these does, as the name does not say (sends, deletes, changes or "
                         "reads): %s. One left unanswered is asked about at its first use." % ", ".join(unknown))
        print("\n".join(lines) if lines else "No other hooks before actions and no connections were found in the files here.")
        return 0
    if "--tool" in argv:
        name, _, kind = (argv[argv.index("--tool") + 1:] or [""])[0].partition("=")
        if not name.startswith("mcp__") or kind not in beside.KINDS or not lib.is_set_up():
            print("Use --tool mcp__server__name=sends (or deletes, changes, reads), after setup. Nothing was changed.")
            return 1
        if unreadable():
            print("Nothing was changed: %s. Mend that file first." % unreadable())
            return 1
        ahead.keep_tool(name, kind)
        print("Kept in .rulestop/tools.json: %s %s" % (name, kind))
        return 0
    if "--forget" in argv:
        was_there = os.path.isfile(lib.home("enforcement.json"))
        import connect                      # first: a hook of another tool left behind refuses every action
        left = []
        for line in connect.remove_all(lib.project(), left):
            print(line)
        lib.forget()
        forget_approvals()
        forget_words()
        kept, earlier = behind.forget()
        for path in earlier:
            print("Kept before, for this project or one that stood at this path, and not in any line printed now: %s" % path)
        for path in kept:
            print("Text of yours that was kept is not deleted: %s. Delete it yourself when you do not need it." % path)
        if kept:
            # A printed line may be run much later: it names the folder this call made and no other; the folders
            # above it go only while they are empty.
            run = os.path.dirname(kept[0])
            above = [os.path.dirname(run), os.path.dirname(os.path.dirname(run))]
            empty = [p for p, only in zip(above, (run, above[0])) if os.listdir(p) == [os.path.basename(only)]]
            if len(empty) == 1 and empty[0] != above[0]:
                empty = []
            line = behind.delete_line(run, empty)
            print("To delete it, run: " + line)
        print("Forgotten." + (" The settings are still in .rulestop/, so the checks stay on: set \"kill\": true there, "
                              "or remove the folder and run this again." if was_there else
                              " This project may still be connected in %s: see above." % " and ".join(left) if left
                              else " The checks are off in this folder."))
        others = still_on()
        if others:
            print("Still switched on, in other folders on this computer. To switch one off, open a terminal in it, delete "
                  "its .rulestop/ folder and run its line:")
            for folder in others:
                print("  %s: %s" % (folder, behind.line("setup.py", "--forget", folder=folder)))
        return 0
    if "--try-check" in argv:
        text = (argv[argv.index("--try-text") + 1:] or [""])[0] if "--try-text" in argv else ""
        return try_check((argv[argv.index("--try-check") + 1:] or [""])[0], text)
    if "--roles" in argv or "--role" in argv:
        return roles(argv)
    if "--packs" in argv:
        print(packs.listing())
        return 0
    pack = None
    for flag in ("--pack", "--pack-off"):
        if flag in argv:
            pack = (argv[argv.index(flag) + 1:] or [""])[0]
            if pack not in packs.names():
                print("no pack named %r. There are: %s" % (pack, ", ".join(packs.names())))
                return 1
    keep, missing, archive = [], [], None
    if "--archive-to" in argv:
        archive = (argv[argv.index("--archive-to") + 1:] or [""])[0].strip("/")
    if "--archive-first" in argv:
        for word in argv[argv.index("--archive-first") + 1:]:
            if word.startswith("--"):
                break
            keep.append(word.rstrip("/") or ".")
        missing = [f for f in keep if not os.path.isdir(os.path.join(lib.project(), f))]
        keep = [f for f in keep if f not in missing]
        if not keep:
            print("Name folders that exist. Nothing was changed%s." % (": no folder %s" % ", ".join(missing) if missing else ""))
            return 1
        now = packs.settings("safety") if lib.is_set_up() else {}
        if now.get("archive_first") and archive and archive != now.get("archive_to"):
            print("The archive folder is already %s/, so nothing was changed. The person can edit .rulestop/packs.json." % now.get("archive_to"))
            return 1
        if archive is not None and (not archive or os.path.isabs(archive) or ".." in archive.split("/")):
            print("The archive folder has to be inside the project. Nothing was changed.")
            return 1
        pack = "safety"
    how = (argv[argv.index("--mode") + 1:] or [""])[0] if "--mode" in argv else None
    if how is not None and how not in packs.MODES:
        print("--mode is stop or warn")
        return 1
    if "--every-message" in argv:
        if unreadable() or not lib.is_set_up() or "slips" not in packs.on():
            print("Nothing was changed: it needs the Slips pack on first: setup.py --pack slips")
            return 1
        every_message()
        return 0
    if "--pack-off" in argv:
        if unreadable():
            print("Nothing was changed: %s." % unreadable())
            return 1
        if lib.is_set_up():
            packs.switch(pack, value=False)
            lib.remember()
        print("The %s pack is off." % pack)
        return 0
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=lib.project(), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    if top and os.path.realpath(top) != lib.project() and not os.environ.get("CLAUDE_PROJECT_DIR") and "--here" not in argv \
            and not os.path.isfile(lib.home("enforcement.json")):
        print("Nothing was set up. This folder is inside the repository %s, and a Claude Code session started there would not "
              "see rules set up here. Run this from that folder, or add --here if you start Claude Code in this one." % top)
        return 1
    wrong = unreadable()
    if wrong:
        name, _, error = wrong.partition(": ")
        print("Nothing was changed: %s cannot be read (%s). Mend it in your own editor, or delete the file and run setup again "
              "(what it set is then set anew)." % (os.path.join(lib.project(), name), error))
        return 1
    for _, target in FILES:                  # before anything is made: would a file be written outside?
        path = os.path.join(lib.project(), target)
        why = lib.bad_link(path)
        if why and (not os.path.exists(path) or target.startswith(".rulestop/")):
            print("Nothing was set up: %s %s. Put a real file or folder there and run this again." % (target, why))
            return 1
    fresh = not lib.is_set_up()
    os.makedirs(lib.home(), exist_ok=True)
    for source, target in FILES:
        path = os.path.join(lib.project(), target)
        if source == "RULES.md" and "--no-rules" in sys.argv:      # start: their rules file has another name
            continue
        if os.path.exists(path):
            print("kept    " + target)
        else:
            copy(os.path.join(lib.PLUGIN, "templates", source), path)
            print("created " + target)
    # no memory of the project: no setup here ran to its end, so nobody can have declined the ticket rule by deleting it
    if "--no-look" not in argv and lib.memory() is None:     # --no-look is connect.py: the other tools do not read .claude/rules/
        ticket_rule()
    lib.keep_private()
    if pack and fresh:
        path = lib.home("enforcement.json")
        settings = json.loads(lib.read(path))
        settings["gate"] = []      # asked for a pack only: no merge, push or deploy waits for a reason
        settings["gate_not_asked"] = True        # so that a later plain setup can tell this from a choice of the person's
        lib.write_setting("enforcement.json", json.dumps(settings, indent=2) + "\n")
        print('Merges, pushes and deploys need no logged reason. To ask for one, list them under "gate" in .rulestop/enforcement.json.')
    elif not pack:
        ask_reasons()
    rules.main(["seed"])
    rules.main(["build"])
    value = argv[argv.index("--test-command") + 1].strip() if "--test-command" in argv[:-1] else ""
    test_command(value)
    if "--git-hooks" in argv:
        git_hooks()
    if "--ask" in argv:
        ask_first()
    if pack:
        packs.switch(pack, value=True, how=how)
        if keep:
            now = packs.settings("safety")
            folders = list(dict.fromkeys((now.get("archive_first") or []) + keep))
            packs.keep("safety", archive_first=folders, archive_to=now.get("archive_to") if now.get("archive_first") else archive or "archive")
            print("Archive-first is on for: %s" % ", ".join(folders))
            if missing:
                print("Not switched on: there is no folder %s. When it exists, add it from the project folder: %s"
                      % (", ".join(missing), behind.line("setup.py", "--archive-first", *missing)))
    lib.remember()
    asking = only_sets_up(argv) and at_terminal() and not packs.on()
    if not asking:                             # else said after the answer, which may switch Safety on
        deletes_said()
    for line in rules.unchecked() + rules.offer():
        print(line)
    try:                                  # an older form of a check that stops harmless work: named once
        for line in ways.to_tell(guard.load_checks()):
            print(line)
    except (ValueError, AttributeError, TypeError, re.error):
        pass                              # a checks.json that cannot be read is said where it is read
    if "--no-look" not in argv:
        for line in beside.hook_lines("--git-hooks" in argv) + beside.connection_lines():
            print(line)
        left_behind()
    if not pack:
        second_nets()
    import organize                      # here, so that setup works when that script does not
    question = organize.offer(lib.project())
    if question:
        print('Ask the person, once, at the end: "%s"' % question)
    import locks
    note = locks.wider()
    if note:
        print(note)
    if SAY_ON:
        import doctor                       # here: doctor imports this file
        print(doctor.on_line("--no-look" not in argv))
        import holds
        print("\n".join(holds.lines()))
    if fresh and "--no-look" not in argv:      # connect.py, which passes it, shows the picture at its own end
        screen.show()
    if asking:
        ask_packs()
        deletes_said()
    elif not pack and "--no-look" not in argv:
        if not at_terminal() and not packs.on():
            ask_through_the_agent()
        see_packs()
    if "--no-look" not in argv:
        import doctor                       # here: doctor imports this file
        print(doctor.short())
    if pack:
        pack_said(pack)
    if "--git-hooks" not in argv:
        return 0
    missing = not_in_place()
    if missing and hooks_folder():
        print("Rulestop's git check is NOT in place: %s. git does not run it there. See the lines above, then put your own "
              "hook aside or make it one that can run, and run setup.py --git-hooks again." % ", ".join(missing))
    return 1 if missing else 0                    # asked for and not installed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
