#!/usr/bin/env python3
"""Is it installed, do the checks answer and fire, which version, which project, which packs, which rules a
check was seen to hold, is Python fine.
One plain line each, and what to do. The other tools connected here, too. It changes nothing and reads no file outside the plugin, the project and
Claude Code's list of installed plugins; of the person's home folder it reads only what each tool's settings say about
hooks, trust and plugins."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, json, os, re, shutil, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


PACKS = "disk-care door handover honest-reports money night-watch outreach read-first safety slips tickets web-pages".split()


def not_whole():
    """Said before the plugin's own modules are loaded, since one of them may be the file that is cut. It reads the
    files itself, so it holds also when backstop.py is the one."""
    top = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    cut = []
    for folder, _, names in os.walk(top):
        where = os.path.relpath(folder, top).replace("\\", "/")
        if where.split("/")[0] in ("scripts", "packs", "hooks"):
            for name in names:
                if name.endswith((".py", ".sh")):
                    with open(os.path.join(folder, name), "rb") as f:
                        if not f.read().rstrip().endswith(b"# rulestop: whole"):
                            cut.append("%s/%s" % (where, name))
    cut += ["packs/%s/%s" % (p, f) for p in PACKS if os.path.isdir(os.path.join(top, "hooks")) for f in ("checks.py", "pack.json")
            if not os.path.isfile(os.path.join(top, "packs", p, f))]
    for name in sorted(cut):
        print("Not whole: %s is missing, cut short or empty, so a protection may be off." % name)
    if cut:
        print('To mend it: claude plugin update rulestop@rulestop, or with a cloned copy: git -C "%s" restore %s, then '
              "git pull there." % (top.replace("\\", "/"), " ".join(sorted(cut))))
    return cut


if __name__ == "__main__" and not_whole():
    sys.exit(1)
import adapters, connect, guard, holds, lib, own, packs, report, rules, setup, start, stopped as above  # noqa: E402
from adapters import common  # noqa: E402


def typed(script, *words):
    """A command as a person can type it from any folder. Only the folder is quoted, so the program and its words read on."""
    return " ".join(['python3 "%s"%s' % (os.path.join(lib.PLUGIN, "scripts", "").replace("\\", "/"), script)] + list(words))


def moved_report(tool):
    """None when this project was never connected to this tool from here; else the one line to print: the exact
    sign is .rulestop/state/, which moves with the project and so still names it, against the tool's own list,
    which names a path outside the project and so does not follow a move."""
    if not lib.connected_elsewhere(tool):
        return None
    return ("Other tool: %s: the checks are not there: this project was connected to %s here before, under a "
            "different path. It may have moved or been renamed; the full path is written in %s's own settings. "
            "Run: %s" % (tool, tool, tool, typed("connect.py", tool)))


def enabled_said():
    """{plugin: (value, file)} of "enabledPlugins" as Claude Code reads it here: user, project, this computer's own."""
    user = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    on = {}                                     # the later file wins
    for path in (os.path.join(user, "settings.json"), os.path.join(lib.project(), ".claude", "settings.json"),
                 os.path.join(lib.project(), ".claude", "settings.local.json")):
        said = common.held_json(lib.read(path)).get("enabledPlugins")
        for name, value in (said if isinstance(said, dict) else {}).items():
            on[name] = (value, path)
    return on


def records():
    """{name: install records} of our plugin in what Claude Code wrote down."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    try:
        with open(os.path.join(folder, "plugins", "installed_plugins.json"), encoding="utf-8") as f:
            return {k: v for k, v in json.load(f)["plugins"].items() if k.split("@")[0] == "rulestop"}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def installed_here():
    """The plugin's name when Claude Code loads it in this folder: installed for the user, or for this folder, or
    installed somewhere and switched on by this folder's settings (`claude plugin list` shows that as enabled)."""
    here, on = os.path.realpath(lib.project()), enabled_said()
    for name, entries in records().items():
        for e in entries if isinstance(entries, list) else []:
            if not isinstance(e, dict):
                continue
            if (e.get("scope") not in ("project", "local") or on.get(name, (None,))[0] is True
                    or os.path.realpath(str(e.get("projectPath"))) == here):
                return name
    return None


def install_page():
    return os.path.join(lib.PLUGIN, "docs", "install.md").replace("\\", "/")


def installed():
    name = installed_here()
    if name:
        return "Installed: as a Claude Code plugin (%s). If it is disabled, run: claude plugin enable %s" % (name, name)
    return ("Installed: not as a Claude Code plugin %s. If you use Claude Code, see %s; with another tool, run: %s"
            % ("for this folder" if records() else "on this computer", install_page(), typed("connect.py")))


# where an organisation's settings file for Claude Code lies (code.claude.com/docs/en/managed-settings)
MANAGED = ("/Library/Application Support/ClaudeCode" if sys.platform == "darwin" else
           "C:\\Program Files\\ClaudeCode" if os.name == "nt" else "/etc/claude-code")


def plugins():
    """What can be listed of the plugins beside this one, and what cannot."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    try:
        names = sorted(common.held_json(lib.read(os.path.join(folder, "plugins", "installed_plugins.json")))["plugins"])
    except (KeyError, TypeError):
        names = []
    off = {}
    for path in (os.path.join(folder, "settings.json"), os.path.join(lib.project(), ".claude", "settings.json"),
                 os.path.join(lib.project(), ".claude", "settings.local.json")):
        said = common.held_json(lib.read(path)).get("enabledPlugins")
        off.update(said if isinstance(said, dict) else {})
    found = ["Claude Code: " + ", ".join(n + (" (off)" if off.get(n) is False else "") for n in names)] if names else []
    if "adapt.py" in lib.read(os.path.join(lib.project(), connect.FILES["copilot"])):
        home = os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot")
        top = os.path.join(home, "installed-plugins")
        held = sorted(p for m in _folders(top) for p in _folders(os.path.join(top, m)))
        if held:
            found.append("Copilot CLI: " + ", ".join(held))
    return ("Plugins: %s. Not seen here: one loaded for one session only (--plugin-dir, --additional-mcp-config), and "
            "claude.ai connections." % ("; ".join(found) or "none listed"))


def _folders(path):
    try:
        return [n for n in os.listdir(path) if os.path.isdir(os.path.join(path, n))]
    except OSError:
        return []


def managed():
    """The organisation's settings files that are on this computer, and what in them bears on hooks and plugins."""
    files = [os.path.join(MANAGED, "managed-settings.json")]
    with contextlib.suppress(OSError):
        files += sorted(os.path.join(MANAGED, "managed-settings.d", n)
                        for n in os.listdir(os.path.join(MANAGED, "managed-settings.d")) if n.endswith(".json"))
    lines = []
    for path in filter(os.path.isfile, files):
        data = common.held_json(lib.read(path))
        keys = [k for k in ("disableAllHooks", "allowManagedHooksOnly", "enabledPlugins") if data.get(k)]
        said = "sets %s" % ", ".join(keys) if keys else "sets nothing about hooks or plugins that is looked for"
        if data.get("disableAllHooks") is True or data.get("allowManagedHooksOnly") is True:
            said += ": checks are off here unless the organisation installs them"
        lines.append("Managed settings: %s %s." % (path, said))
    lines = lines or ["Managed settings: no file in %s." % MANAGED]
    return "\n".join(lines) + (" Not read: settings sent from claude.ai or by device management (profile, registry).")


def answers():
    """Ask the checks about a change to their own settings, which they refuse while they work."""
    top = lib.project()
    d = {"tool_name": "Write", "cwd": top, "tool_input": {"file_path": lib.home("checks.json"), "content": "[]"}}
    try:
        found = guard.judge(d, d["tool_input"], "Write")
    except Exception as e:
        return "Checks: broken (%s). Run: claude plugin update rulestop@rulestop" % type(e).__name__
    if any(lib.mode(f["group"], f["mode"]) == "block" for f, _ in found):
        return "Checks: answer, and refuse a change to their own settings."
    return 'Checks: answer, but refuse nothing here. Look at "kill" and "groups" in .rulestop/enforcement.json.'


def hook_command():
    """The command the plugin's hooks file runs before a Write, or None."""
    try:
        with open(os.path.join(lib.PLUGIN, "hooks", "hooks.json"), encoding="utf-8") as f:
            for entry in json.load(f)["hooks"]["PreToolUse"]:
                if re.fullmatch(entry.get("matcher") or ".*", "Write"):
                    return entry["hooks"][0]["command"]
    except (OSError, ValueError, KeyError, TypeError, IndexError, re.error):
        pass
    return None


def off_why(claude=True):
    """(why, the one thing to do) when the checks cannot be called on in this folder now, else None. `claude` is False
    for another tool, which Claude Code's own switches do not reach."""
    if claude:
        found = lib.hooks_off()
        if found:
            return ('"disableAllHooks" is set in %s' % " and ".join(found), "Take that line out, in your own editor.")
        files = [os.path.join(MANAGED, "managed-settings.json")]
        for path in files:
            data = common.held_json(lib.read(path)) if os.path.isfile(path) else {}
            for key in ("disableAllHooks", "allowManagedHooksOnly"):
                if data.get(key) is True:
                    return ('"%s" is set in %s' % (key, path), "Ask whoever manages this computer to take it out.")
        for name, (value, path) in enabled_said().items():
            if name.split("@")[0] == "rulestop" and value is False:
                return ('the plugin is switched off ("enabledPlugins" in %s)' % path,
                        "Run: claude plugin enable %s" % name)
        if not installed_here():
            return ("the plugin is not installed for this folder",
                    "To install it, see %s; with another tool, run: %s" % (install_page(), typed("connect.py")))
    wrong = lib.config_problem()
    if wrong:
        return (wrong.split(" Merges, pushes")[0].rstrip("."), "Mend that file, in your own editor.")
    said = tried()
    if "was refused" in said:
        return None
    if lib.config().get("kill"):
        return ('"kill" is true in .rulestop/enforcement.json', "Set it to false, in your own editor.")
    if lib.mode("protect") != "block":
        return ('"protect" under "groups" in .rulestop/enforcement.json is "%s"' % lib.mode("protect"),
                'Set it to "block", in your own editor.')
    return (said.replace("Tried: ", "the made-up harmful call: ").rstrip("."),
            "Run: claude plugin update rulestop@rulestop")


def on_line(claude=True):
    """The one sentence setup ends on. "On" only when the made-up harmful call was refused just now."""
    import holds                          # here: holds imports what imports this file
    off = off_why(claude)
    if not off and holds.off_here():
        off = (holds.off_here().rstrip("."), "To see each part, run: %s" % typed("doctor.py"))
    if off:
        return "The checks are OFF in %s: %s. %s" % ((lib.project(),) + off)
    broken = unusable_checks()
    if broken:
        return ("The checks are on in %s, but .rulestop/checks.json cannot be used (%s), so some commands are refused, "
                "harmless ones too, until you mend it in your own editor." % (lib.project(), lib.one_line(broken)))
    but = not_stopping()
    said = "The checks are on in " + lib.project() + (", except: " + ", ".join(but) if but else "")
    if not holds.seen_run():
        said += (". No check has been seen to run yet. To see one: start a new session in this folder, ask for any "
                 "command, then run: %s" % typed("doctor.py"))
    return said


def unusable_checks():
    """Why checks.json cannot be used, as the hook itself finds it, or ""."""
    import guard
    try:
        guard.load_checks()
    except (ValueError, KeyError, TypeError, AttributeError, re.error) as e:
        return str(e)
    return ""


def not_stopping():
    """Every group, pack and own check that does not stop, each with what it does instead: "gate (warns only)"."""
    c = lib.config()
    said = c.get("groups") or {}
    try:
        own = {e["name"]: e.get("mode") or "watch" for e in json.loads(lib.setting_text("checks.json") or "[]")}
    except (ValueError, KeyError, TypeError, AttributeError):
        own = {}
    every = ("merge", "push", "deploy")
    out = []
    # "own-checks" without a line is no limit on the person's checks
    names = ([g for g in lib.GROUPS if g != "own-checks"] + packs.on() + list(own)
             + [g for g in said if g not in lib.GROUPS or g == "own-checks"])
    for name in dict.fromkeys(names):
        if name in packs.names() and name not in packs.on():
            continue
        mode = packs.mode(name) if name in packs.on() else lib.mode(name, said.get(name) or own.get(name))
        left = [k for k in every if k not in c.get("gate", every)] if name == "gate" else []
        if len(left) == len(every):
            mode = "off"
        if mode != "block":
            out.append("%s (%s)" % (lib.one_line(name), "warns only" if mode == "watch" else "off"))
        elif left:
            out.append("gate (not for %s)" % " or ".join(left))
    out += ["%s (off)" % name for name in packs.names() if packs.chosen().get(name, {}).get("on") is False]
    if "safety" in packs.on():
        here = os.path.realpath(lib.project())
        for folder in packs.settings("safety").get("may_delete_in") or []:
            top = os.path.realpath(os.path.join(here, os.path.expanduser(str(folder))))
            try:
                holds_it = top != here and os.path.commonpath([here, top]) == top        # the project lies inside it
            except ValueError:                                              # Windows: a folder on another drive holds none of it
                holds_it = False
            if holds_it:
                out.append('safety (may_delete_in "%s" lets a delete outside the project pass)' % lib.one_line(folder))
                break
    return out


def tried():
    """One made-up call, a change to the check settings, sent to the hook the way Claude Code sends it. It runs in a
    throwaway folder that holds a copy of this project's settings, so nothing lands in the project or its log."""
    command = hook_command()
    if not command:
        return "Tried: no answer, the hooks file names no check. Run: claude plugin update rulestop@rulestop"
    bash = shutil.which("bash")
    if os.name == "nt":                       # the bash that comes with git, not the Linux subsystem's
        git = os.path.join(os.path.dirname(os.path.dirname(shutil.which("git") or "")), "bin", "bash.exe")
        bash = git if os.path.isfile(git) else bash
    if not bash:
        return "Tried: not tried, there is no bash here to run the hook."
    try:
        box = tempfile.TemporaryDirectory()
    except OSError:
        return "Tried: not tried, no temporary folder can be written here."
    with box as temp:
        top = os.path.realpath(temp)
        if lib.is_set_up():
            os.mkdir(os.path.join(top, ".rulestop"))
            for name in lib.KEPT:
                body = lib.setting_text(name)
                if body:
                    with open(os.path.join(top, ".rulestop", name), "w", encoding="utf-8") as f:
                        f.write(body)
        d = {"hook_event_name": "PreToolUse", "session_id": "doctor", "cwd": top, "tool_name": "Write",
             "tool_input": {"file_path": os.path.join(top, ".rulestop", "checks.json"), "content": "[]"}}
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=lib.PLUGIN, CLAUDE_PROJECT_DIR=top,
                   RULESTOP_MEMORY=os.path.join(top, "memory"), PYTHONDONTWRITEBYTECODE="1")
        try:
            r = subprocess.run([bash, "-c", command], input=json.dumps(d), cwd=top, env=env, capture_output=True,
                               text=True, timeout=10, encoding="utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired) as e:
            return "Tried: broken, the hook did not finish (%s)." % type(e).__name__
    try:
        said = json.loads(r.stdout)["hookSpecificOutput"]
        refused, why = said["permissionDecision"] == "deny", said["permissionDecisionReason"]
    except (ValueError, KeyError, TypeError):
        refused, why = r.returncode == 2, r.stderr
    if refused:
        why = " ".join(why.replace(top, "<a copy of this folder>").split()).split(" What to do:")[0]
        return "Tried: a made-up change to the check settings, sent to the hook, was refused: %s" % why[:160]
    if r.returncode:
        return "Tried: broken, the hook ended with code %d and refused nothing." % r.returncode
    return "Tried: a made-up change to the check settings, sent to the hook, got no answer: it would have gone through."


CANNOT = ("This cannot see whether the Claude Code session you have open loaded the hooks. /hooks in that session "
          "lists them, and the Fired line says when a real call was last checked.")


def fired():
    try:
        with open(lib.home("state", "checked.json"), encoding="utf-8") as f:
            last = max(v[1] for v in json.load(f).values())
        return "Fired: yes, last on %s." % time.strftime("%Y-%m-%d %H:%M", time.localtime(last))
    except (OSError, ValueError, TypeError, AttributeError, IndexError):
        return ("Fired: not yet seen here in the last day. In a new Claude Code session in this folder ask for any "
                "command, then run this again.")


# Lines just written and not seen to run yet: not a failure, and not a word that anything is checked there.
UNTRIED = ("written; not yet tried: open the tool once, ask it to run git status, then run this again. Until then, "
           "do not count on a check there.")


def openclaw(last):
    """OpenClaw's line: its config is in the person's home, and names the projects connected."""
    mod = adapters.openclaw
    path = mod.config_path()
    try:
        if os.path.realpath(lib.project()) not in mod.projects(mod.config()):
            moved = moved_report("openclaw")
            return [moved] if moved else []
        found = mod.off()
    except (OSError, ValueError, TypeError, AttributeError):
        return (["Other tool: openclaw, %s: cannot be read here, so whether the checks are on is not known." % path]
                if "rulestop" in lib.read(path) else [])
    seen = last.get("openclaw") if isinstance(last, dict) else None
    tried = mod.said_loaded()
    if tried.startswith("OpenClaw did not load"):          # a check that ran before does not outweigh it
        said = "checks are off here. %s%s" % (tried, " Also: %s." % "; ".join(found) if found else "")
        return ["Other tool: openclaw, %s: %s" % (path, said)]
    if found:
        said = "checks are off here, or in part: %s." % "; ".join(found)
    elif isinstance(seen, dict) and seen.get("lines") == mod.mark():
        said = "a check last ran there on %s." % time.strftime("%Y-%m-%d %H:%M", time.localtime(seen["at"]))
    else:
        said = "%s %s" % (UNTRIED, mod.UNSEEN)
    return ["Other tool: openclaw, %s: %s %s" % (path, said, tried)]


def hermes(last):
    """Hermes' line: the plugin lies in its own home folder, with the projects connected named beside it."""
    mod = adapters.hermes
    path = mod.installed()
    if os.path.realpath(lib.project()) not in mod.projects():
        moved = moved_report("hermes")
        return [moved] if moved else []
    try:
        found = mod.off()
    except (OSError, ValueError, TypeError, AttributeError):
        return ["Other tool: hermes, %s: cannot be read, so whether the checks are on is not known." % mod.config_path()]
    seen = last.get("hermes") if isinstance(last, dict) else None
    if found:
        said = "checks are off here: %s." % "; ".join(found)
    elif isinstance(seen, dict) and seen.get("lines") == mod.mark():
        said = ("a check last ran there on %s. Whether Hermes loads the plugin today is not known: one that does not "
                "load stops nothing." % time.strftime("%Y-%m-%d %H:%M", time.localtime(seen["at"])))
    else:
        said = UNTRIED
    return ["Other tool: hermes, %s: %s" % (path, said)]


def git_only():
    """For a tool we have no adapter for: what holds is git's own hooks, and nothing else."""
    if connect.git_record() is None:
        return []
    folder = setup.hooks_folder()
    held = all(setup.MARK in lib.read(os.path.join(folder or "", name)) for name in setup.HOOKS)
    said = ("only git's part holds here: a push, a merge, and a commit that changes a rule or adds a key file; a delete, "
            "a send and a key read are not checked." if held else
            "checks are off here, or in part: a git hook of Rulestop's is gone. Run: %s" % typed("connect.py", "git"))
    return ["Other tool: git (a tool with no adapter): " + said]


def opencode(last):
    """OpenCode's line: the plugin lies in its global plugins folder, with the projects connected named beside it."""
    mod = adapters.opencode
    if os.path.realpath(lib.project()) not in mod.projects():
        moved = moved_report("opencode")
        return [moved] if moved else []
    found, seen = mod.off(), last.get("opencode") if isinstance(last, dict) else None
    if found:
        said = "checks are off here: %s." % "; ".join(found)
    elif isinstance(seen, dict) and seen.get("lines") == mod.mark():
        said = ("a check last ran there on %s. Whether OpenCode loads the plugin today is not known: one that does not "
                "load stops nothing." % time.strftime("%Y-%m-%d %H:%M", time.localtime(seen["at"])))
    else:
        said = "%s %s" % (UNTRIED, mod.UNSEEN)
    return ["Other tool: opencode, %s: %s" % (mod.installed(), said)]


def ours(tool, text):
    """True where the file holds a hook of ours. A person's own adapter.py is not one; a file that cannot be read
    and names adapt.py is taken for ours, so that it is spoken of."""
    if "adapt.py" not in text:
        return False
    try:
        return connect.holds_ours(tool, lib.project())
    except (OSError, ValueError, AttributeError, TypeError):
        return True


def connected():
    """One line for each tool whose hooks file here holds ours: the file, and when a check last ran there."""
    try:
        with open(lib.home("state", "tools-ran.json"), encoding="utf-8") as f:
            last = json.load(f)
    except (OSError, ValueError):
        last = {}
    lines = []
    for tool, name in connect.FILES.items():
        text = lib.read(os.path.join(lib.project(), name))
        if not ours(tool, text):
            continue
        mod, again = adapters.TOOLS[tool], "Run: %s" % typed("connect.py", tool)
        seen, found = last.get(tool) if isinstance(last, dict) else None, mod.off()
        if connect.START.split("/")[1] not in text:
            said = "holds an older line, with one computer's paths. %s" % again
        elif not os.path.isfile(lib.home(*connect.HERE_FILE)):
            said = "checks are off here: this computer is not connected. %s" % again
        elif found:
            said = "checks are off here: %s. Take that out, in your own editor." % "; ".join(found)
        elif tool == "cursor" and "|Read|Grep|" in lib.read(os.path.join(lib.project(), connect.START)):
            said = "its reads are not checked: an older version wrote its starter. %s" % again
        elif isinstance(seen, dict) and seen.get("lines") == common.lines_mark(mod):
            said = "a check last ran there on %s." % time.strftime("%Y-%m-%d %H:%M", time.localtime(seen["at"]))
        else:
            said = "%s %s" % (UNTRIED, mod.UNSEEN)
        lines.append("Other tool: %s, %s: %s" % (tool, name, said))
    has = lambda t: ours(t, lib.read(os.path.join(lib.project(), connect.FILES[t])))
    if has("cursor") and not has("grok") and not os.path.exists(connect.grok_removed(lib.project())):
        lines.append("Grok Build: only Cursor's file (%s) is here, so its terminal (the command grok) runs no check. "
                     "If you use it, run: %s" % (connect.FILES["cursor"], typed("connect.py", "cursor")))
    lines += openclaw(last) + hermes(last) + opencode(last) + git_only()
    return lines or ["Other tools: none connected here."]


def stricter_than_said():
    """One line for each check of the person's own that holds "edit", so refuses an added line, while its words only
    say that nothing is deleted, overwritten or shortened. Nothing is changed: taking the refusal out is theirs."""
    try:
        entries = json.loads(lib.setting_text("checks.json") or "[]")
        found = [c for c in entries if c.get("never") == "edit" and c.get("mode") != "off"]
    except (ValueError, TypeError, AttributeError):
        return []
    lines = []
    for c in found:
        said = str(c.get("reason") or "").lower()
        if re.search(start.OVERWRITES, said) and not re.search(start.EDITS, said) and not re.search(start.SEALED, said):
            lines.append('Check "%s": it also refuses an added line, and its reason only speaks of deleting, '
                         'overwriting or shortening. If adding is fine, change "never": "edit" to "never": "rewrite" for '
                         'it in .rulestop/checks.json, in your own editor. Nothing was changed.' % c.get("name"))
    return lines


def refuses_though_asked():
    """One line for each check start made from "unless I ask" words before these asked. The change is the person's."""
    try:
        entries = json.loads(lib.setting_text("checks.json") or "[]")
        return ['Check "%s": your words say to ask you first, yet it refuses outright. To be asked yes or no instead, '
                'add "ask": true to it in .rulestop/checks.json, in your own editor. Nothing was changed.' % c.get("name")
                for c in entries
                if str(c.get("name")).startswith("start-never-") and c.get("ask") is not True and c.get("mode") == "block"
                and (c.get("tool") == start.SENDS or "git\\s+push" in str(c.get("match")))
                and re.search(start.UNASKED, str(c.get("reason") or "").lower())]
    except (ValueError, TypeError, AttributeError):
        return []


# tool -> (its name, what is left to do in it). None is Claude Code, where setup.py leaves off.
LEFT = {
    None: ("Claude Code", "In Claude Code, start a new session here (or restart the open one); /hooks lists the checks. "
                          "For another tool, run: %s"),
    "codex": ("Codex", "Trust the folder, then approve the hooks in /hooks."),
    "cursor": ("Cursor", "Trust the folder when it asks."),
    "gemini": ("the gemini command", "Trust the folder; /hooks panel shows the hooks."),
    "grok": ("Grok Build", "Trust the folder (/hooks-trust, or start with --trust)."),
    "copilot": ("Copilot CLI", "Say yes when it asks to trust the folder."),
    "antigravity": ("Antigravity", "Trust the folder when it asks; /hooks shows the hooks."),
    "openclaw": ("OpenClaw", "Restart a running OpenClaw gateway."),
    "hermes": ("Hermes Agent", "Start Hermes again, and its gateway if one is running: it loads plugins at its start."),
    "opencode": ("OpenCode", "Restart OpenCode; its background service may need: opencode service restart"),
    "git": ("that tool", "Nothing to restart. Only git's part holds: a push, a merge, and a commit that changes a rule."),
}


def short(tool=None):
    """The answer setup.py and connect.py end with. It says no more than the other lines of this program can see."""
    name, left = LEFT[tool]
    on = ", ".join("%s (%s)" % (n, {"block": "stops", "watch": "warns"}.get(packs.mode(n), "off")) for n in packs.on())
    lines = ["", "Doctor: %s. Packs on: %s." % (
        "the project is set up" if lib.is_set_up() else "the project is not set up", on or "none")]
    if lib.is_set_up() and lib.config_problem():
        lines.append("Settings: " + lib.config_problem())
    said = tried()
    stopped = above.warning([tool]) if tool in above.NAMES else ""
    if stopped:
        lines.insert(1, stopped)
    if "was refused" in said:
        lines.append("A made-up harmful call (a change to the check settings) was refused by the check. "
                     "This does not show that %s runs it." % name)
    else:
        lines.append(said)
    if tool is None and "not as a Claude Code plugin" in installed():
        lines.append(installed())
    lines.append("Left to do: " + (left % typed("connect.py") if tool is None else left))
    lines.append('The full answer: python3 "%s"' % os.path.join(lib.PLUGIN, "scripts", "doctor.py").replace("\\", "/"))
    return "\n".join(lines)


def main(argv=()):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if argv:
        print("Nothing was checked: %r is not a word doctor.py takes. Run it with no words.\n\n%s" % (argv[0], __doc__))
        return 2
    with open(os.path.join(lib.PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        print("Version: %s, from %s" % (json.load(f)["version"], lib.PLUGIN))
    loud = above.warning([None] + [t for t, name in connect.FILES.items() if t in above.NAMES
                                     and "adapt.py" in lib.read(os.path.join(lib.project(), name))])
    if loud:
        print(loud)
    print(installed())
    old = sys.version_info < (3, 8)
    print("Python: %d.%d.%d%s" % (sys.version_info[:3] + (", old: install a newer Python 3." if old else ", runs the checks.",)))
    if not lib.is_set_up():
        print('Project: not set up (%s), so nothing is checked here. Run, in your project: python3 "%s"'
              % (lib.project(), os.path.join(lib.PLUGIN, "scripts", "setup.py").replace("\\", "/")))
        print(tried())
        print(CANNOT)
        print("\n".join(connected()))
        return 0
    print("Project: set up (%s)." % lib.project())
    down = lib.loosened({"enforcement.json": lib.setting_text("enforcement.json")})
    said = lib.config_problem() or ("turned down: %s." % "; ".join(down) if down else
                                    "merge, push, deploy, protected files and rules are set to be refused.")
    try:
        json.loads(lib.setting_text("checks.json") or "[]")
    except ValueError:
        said += " .rulestop/checks.json cannot be read, so your own checks are not known."
    if holds.off_here():
        said += " But nothing is refused now: checks are off here."
    print("Settings: " + said)
    for line in stricter_than_said() + refuses_though_asked():
        print(line)
    waiting = own.waiting()
    if waiting:
        print("Commands waiting for your yes, not run until then: %s. In your own terminal, from this folder: %s"
              % (", ".join("`%s`" % c for c in waiting), lib.approve_line()))
    if lib.off_note():
        print(lib.off_note().replace("Rulestop: c", "Claude Code: c"))
    print(plugins())
    print(managed())
    print("Packs: %s." % (", ".join("%s (%s)" % (n, packs.mode(n)) for n in packs.on()) or "none"))
    watch = packs.module("night-watch").health()
    if watch:
        print(watch)
    print("\n".join(holds.lines()))
    import locks
    note = locks.wider()
    if note:
        print(note)
    for said in lib.stale_ties().values():
        print("Not holding its rule: %s" % said)
    print(answers())
    print(tried())
    print(fired())
    print(CANNOT)
    print("\n".join(connected()))
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
        sys.stdout.flush()
    except BrokenPipeError:             # the reader stopped early, as `| head` does: not a fault to show
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        code = 0
    sys.exit(code)
# rulestop: whole
