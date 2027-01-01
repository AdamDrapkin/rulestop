#!/usr/bin/env python3
"""The locked mode: the whole tool runs inside Anthropic's sandbox runtime (the `srt` command), in a private copy of
the project, with the rules read-only and your keys out of reach. Mac and Linux. Nothing is installed by this.

  lock.py [folder] [--allow HOST] [--env NAME] [--mask NAME] [--read PATH] -- <tool command>

  --allow HOST  one more address the tool may reach (the model's own is added for claude, codex and gemini)
  --env NAME    pass this environment variable in; no others pass but the plain ones and the model's own
  --mask NAME   pass it in masked: the tool sees a stand-in value, the runtime puts the real one in on the way out
  --read PATH   one more place under your home folder that may be read, never written

The copy is <folder>.locked and what the lock needs is <folder>.lock-run, both beside the project. Commit inside
the copy, then take the work out with publish.py, run by you."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, json, os, re, secrets, shutil, subprocess, sys
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

PLUGIN = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
WINDOWS = os.name == "nt"
MODEL_HOSTS = {"claude": ["api.anthropic.com"], "codex": ["api.openai.com"], "gemini": ["generativelanguage.googleapis.com"]}
MODEL_ENV = {"claude": ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL",
                        "CLAUDE_CODE_OAUTH_TOKEN"],
             "codex": ["OPENAI_API_KEY", "OPENAI_BASE_URL"], "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"]}
PLAIN_ENV = ("PATH", "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "TERM", "COLORTERM", "NO_COLOR", "TZ", "USER", "LOGNAME",
             "SHELL", "SYSTEMROOT")
# in the copy, never writable: the rules, what is checked, each tool's hooks and settings, git's hooks and settings
PROTECTED = ("RULES.md", ".rulestop/enforcement.json", ".rulestop/packs.json", ".rulestop/checks.json",
             ".rulestop/tools.json", ".rulestop/gate.md", ".rulestop/gate.sh", ".rulestop/.gitignore",
             ".claude/settings.json", ".claude/settings.local.json", ".codex/hooks.json", ".codex/config.toml",
             ".gemini/settings.json", ".cursor/hooks.json", ".grok/hooks/rulestop.json", ".agents/hooks.json",
             ".github/hooks/rulestop.json", ".rulestop/adapt.py.sh", ".github/copilot/settings.json", ".github/copilot/settings.local.json", ".git/hooks", ".git/config")
# on a Mac, every name of a terminal but /dev/tty, which is the box's own: opening one reads what is typed there
TERMINALS = ("/dev/tty?*", "/dev/pty*", "/dev/cu.*", "/dev/console")
# places of keys and sign-ins: --read and the program paths never open these or a folder that holds one
SECRET = (".ssh", ".aws", ".azure", ".gnupg", ".kube", ".docker", ".netrc", ".npmrc", ".pypirc", ".gitconfig",
          ".git-credentials", ".claude", ".claude.json", ".codex", ".gemini", ".copilot", ".config/gh", ".config/git",
          ".config/gcloud", "Library/Keychains")
# how the runtime, or bubblewrap under it, ends where Linux does not let a user make the box (Ubuntu's AppArmor)
NO_BOX = ("capability-restricted", "setting up uid map: Permission denied", "Failed RTM_NEWADDR: Operation not permitted")
NO_BOX_SAID = ("This Linux does not let the sandbox runtime make its box, so it could not start. Nothing was started. "
               "On Ubuntu this is AppArmor's restriction on user namespaces. Claude Code's sandboxing page shows the "
               "profile to add: https://code.claude.com/docs/en/sandbox-troubleshooting#add-an-apparmor-profile-for-bubblewrap"
               "\nWhere Ubuntu's bwrap-userns-restrict profile is loaded (26.04), that one has to be unloaded too. "
               "Rulestop changes no system setting. The runtime said:\n%s")


class Stop(Exception):
    pass


def under(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def homes():
    found = [os.path.expanduser("~")]
    if not WINDOWS:
        try:
            import pwd
            found.append(pwd.getpwuid(os.getuid()).pw_dir)
        except (ImportError, KeyError):
            pass
    return sorted({os.path.realpath(h) for h in found if os.path.realpath(h) != os.path.abspath(os.sep)})


def opens_a_key(path):
    """True when reading this whole path would open a home folder or a place of keys."""
    for home in homes():
        if under(home, path):
            return True
        if any(under(path, s) or under(s, path) for s in (os.path.join(home, *n.split("/")) for n in SECRET)):
            return True
    return False


def program_reads(command):
    """What of the home folder a program needs to be read, so that it starts."""
    found = shutil.which(command)
    out = []
    for path in [os.path.abspath(found), os.path.realpath(found)] if found else []:
        if not any(under(path, h) for h in homes()):
            continue
        parts = path.split(os.sep)
        folder = os.path.dirname(path)
        if "node_modules" in parts:
            end = parts.index("node_modules") + (3 if parts[parts.index("node_modules") + 1].startswith("@") else 2)
            wide = os.sep.join(parts[:end])
        else:
            wide = os.path.dirname(folder) if os.path.basename(folder) == "bin" else path
        local = any(under(os.path.join(h, ".local"), wide) for h in homes())
        out.append(path if local or opens_a_key(wide) else wide)
    return out


def git(folder, *args, **kw):
    return subprocess.run(["git", "-C", folder] + list(args), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


def uncommitted(project):
    """What is not committed and so not in the copy. Where the folder's own settings name a program that asking
    could run, git is not asked."""
    key = lib.named_program(project, 10)
    if key:
        return "(not known: the git settings of this folder name a program, %s, so git was not asked)" % key
    return git(project, "-c", "core.fsmonitor=false", "status", "--porcelain").stdout.strip()


def plain_path(top, name):
    """The path of name inside top; refused when a link stands anywhere on the way, so nothing is written through it."""
    path = top
    for part in name.split("/"):
        path = os.path.join(path, part)
        if os.path.islink(path):
            raise Stop("%s is a link. Nothing was started. Look at it, then take the link away." % path)
    return path


def make_copy(project, clone, run):
    """The private copy and its record. A copy made earlier is kept, with the work in it."""
    record = os.path.join(run, "lock.json")
    if os.path.lexists(clone):
        try:
            with open(record, encoding="utf-8") as f:
                kept = json.load(f)
            assert kept["project"] == project and kept["clone"] == clone and not os.path.islink(clone)
        except (OSError, ValueError, KeyError, AssertionError):
            raise Stop("%s is there and was not made by this lock. Move it away first." % clone)
    else:
        os.makedirs(run, exist_ok=True)
        empty = os.path.join(run, "no-template")
        os.makedirs(empty, exist_ok=True)
        r = subprocess.run(["git", "clone", "-q", "--no-local", "--no-hardlinks", "--template=" + empty, project, clone],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise Stop("The copy could not be made: %s" % r.stderr.strip())
        git(clone, "remote", "remove", "origin")
        tracked = set(git(clone, "ls-files", "-z").stdout.split("\0"))
        kept = {"project": project, "clone": clone, "base": git(clone, "rev-parse", "HEAD").stdout.strip(),
                "copied": [n for n in PROTECTED if not n.startswith(".git/") and n not in tracked
                           and os.path.isfile(os.path.join(project, n))]}
        with open(record, "w", encoding="utf-8") as f:
            json.dump(kept, f)
    for name in PROTECTED:
        plain_path(clone, name)
    for name in kept["copied"]:                      # what git does not carry: the rules as the project has them now
        source, path = os.path.join(project, name), plain_path(clone, name)
        if os.path.isfile(source):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            shutil.copyfile(source, path)
    os.makedirs(plain_path(clone, ".git/hooks"), exist_ok=True)


CONNECT = ("codex", "gemini", "copilot", "grok", "openclaw", "hermes", "opencode")


def files_under(folder):
    return {os.path.join(top, name) for top, _, names in os.walk(folder) for name in names}


def connect(tool, new, clone, run, home, env):
    """The tool's own home starts empty, so its connection to Rulestop's checks is made here: in the copy, or in the
    private home for a tool with a plugin. Only for a copy just made, which nothing inside the lock has touched yet.
    Returns (the files it wrote in the private home, a line to say)."""
    record = os.path.join(run, "lock.json")
    with open(record, encoding="utf-8") as f:
        kept = json.load(f)
    done = kept.get("connected", {})
    if tool in done:
        return done[tool], ""
    if not new:
        return [], ("Rulestop's checks are not connected for %s in this copy, which was made for another start. To have "
                    "them, publish the work, move the copy away and start again." % tool)
    if tool == "hermes":
        os.makedirs(os.path.join(home, ".hermes"), exist_ok=True)
    before, untracked = files_under(home), set(git(clone, "ls-files", "--others", "-z").stdout.split("\0"))
    r = subprocess.run([sys.executable, "-BEsS", os.path.join(PLUGIN, "scripts", "connect.py"), tool, "--project", clone],
                       cwd=clone, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=90)
    if r.returncode:
        raise Stop("Rulestop's checks could not be connected for %s, so nothing was started:\n%s"
                   % (tool, (r.stdout + r.stderr).strip()))
    made = sorted(set(git(clone, "ls-files", "--others", "-z").stdout.split("\0")) - untracked)
    if made:                                        # not the agent's work, so not for its commits
        exclude = plain_path(clone, ".git/info/exclude")
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("".join("/%s\n" % name for name in made if name))
    memory = os.path.join(home, ".claude", "rulestop") + os.sep          # protected as a whole already
    wrote = sorted(p for p in files_under(home) - before if not p.startswith(memory) and not p.endswith(".pyc"))
    kept["connected"] = dict(done, **{tool: wrote})
    with open(record, "w", encoding="utf-8") as f:
        json.dump(kept, f)
    return wrote, ""


def private_home(run):
    """The tool's own home: it starts empty, so a sign-in is made once inside the lock or a model key is passed."""
    home = plain_path(run, "home")
    os.makedirs(plain_path(run, "home/.claude/rulestop"), exist_ok=True)
    os.makedirs(plain_path(run, "home/.codex"), exist_ok=True)
    os.makedirs(plain_path(run, "home/tmp"), exist_ok=True)
    for name in ("home/.claude/settings.json", "home/.claude/settings.local.json"):
        path = plain_path(run, name)
        if not os.path.exists(path):
            with open(path, "x", encoding="utf-8") as f:
                f.write("{}\n")
    return home


def environment(project, clone, home, tool, names):
    env = {n: os.environ[n] for n in PLAIN_ENV + tuple(MODEL_ENV.get(tool, ())) + tuple(names) if n in os.environ}
    env.update({"HOME": home, "USERPROFILE": home, "CLAUDE_CONFIG_DIR": os.path.join(home, ".claude"),
                "CODEX_HOME": os.path.join(home, ".codex"), "CLAUDE_PROJECT_DIR": clone,
                "CLAUDE_CODE_TMPDIR": os.path.join(home, "tmp"),     # not /tmp/claude-<user>, which it cannot make
                "TMPPREFIX": os.path.join(home, "tmp", "zsh"),       # zsh writes a here-document to /tmp/zsh*
                "RULESTOP_MEMORY": os.path.join(home, ".claude", "rulestop"), "DISABLE_AUTOUPDATER": "1",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"})
    for key, value in (("NAME", git(project, "config", "user.name").stdout.strip()),
                       ("EMAIL", git(project, "config", "user.email").stdout.strip())):
        if value:
            env["GIT_AUTHOR_" + key] = env["GIT_COMMITTER_" + key] = value
    return env


def pip_versions(env, kept_out):
    """The versions of the pips on PATH. They are asked outside the lock, so nothing the agent can write is run or
    read: no program in the project or the copy, no home of the tool's own, no folder to import from."""
    path = os.pathsep.join(d for d in env.get("PATH", "").split(os.pathsep)
                           if os.path.isabs(d) and not any(under(os.path.realpath(d), k) for k in kept_out))
    plain = {n: env[n] for n in PLAIN_ENV if n in env}
    plain.update({"PATH": path, "HOME": os.path.abspath(os.sep), "PYTHONNOUSERSITE": "1"})
    found = []
    for name, words in (("pip", []), ("pip3", []), ("python", ["-m", "pip"]), ("python3", ["-m", "pip"])):
        program = shutil.which(name, path=path)
        if not program:
            continue
        try:
            r = subprocess.run([program] + words + ["--version"], env=plain, cwd=os.path.abspath(os.sep),
                               capture_output=True, text=True, errors="replace", timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            continue
        version = re.match(r"pip (\d+)\.(\d+)", r.stdout)
        if version:
            found.append((int(version.group(1)), int(version.group(2))))
    return found


def certificates_for_pip(env, kept_out):
    """pip 24.2 and later has a Mac's own service check certificates, which the lock does not open. Its older way
    checks them against the runtime's list (or pip's own). Returns a line to say when that could not be set."""
    if sys.platform != "darwin" or "PIP_USE_DEPRECATED" in env:
        return ""
    versions = pip_versions(env, kept_out)
    new = [v for v in versions if v >= (24, 2)]
    if not new:
        return ""
    if len(new) == len(versions):
        env["PIP_USE_DEPRECATED"] = "legacy-certs"           # an older pip stops at this word, so only when all are new
        return ""
    return ("pip: an old and a new pip are both here, so nothing was set. Where pip 24.2 or later cannot check a "
            "certificate, add --use-deprecated=legacy-certs to that call.")


LOCAL = ("127.0.0.1", "localhost", "::1")


def local_port(base):
    """The port when the model's address is on this computer, else None."""
    try:
        parts = urlsplit(base or "")
        if parts.hostname in LOCAL:
            return parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        pass
    return None


def settings(project, clone, run, home, hosts, reads, masked, port=None, held=()):
    parent = os.path.dirname(project)
    deny = homes() + [project]
    if len(parent.rstrip(os.sep).split(os.sep)) > 2:        # not "/" or a folder of the system's own, such as /tmp
        deny.append(parent)
    deny += [p for p in ("/Users", "/home", "/root", "/Volumes", "/mnt", "/media") if os.path.isdir(p)]
    if not WINDOWS:                                        # your other sessions of the same tool keep their output here
        deny += ["/private/tmp/claude-%d" % os.getuid(), "/tmp/claude-%d" % os.getuid()]
    protected = [os.path.join(clone, *n.split("/")) for n in PROTECTED]
    if sys.platform == "darwin":            # on Linux a deny of a path that is not there leaves a file git cannot read
        protected.append(os.path.join(clone, ".git", "commondir"))
    protected += [os.path.join(home, ".claude", n) for n in ("settings.json", "settings.local.json", "rulestop")]

    def entry(path):                     # a name with these signs would be read as a pattern
        return {"path": path, "literal": True} if any(c in path for c in "*?[]") else path
    protected += list(held)                                # the connection written in the private home
    no_read = [entry(p) for p in sorted(set(deny)) + [os.path.join(run, "made-up-key")]]
    if sys.platform == "darwin":                           # patterns, so not through entry()
        no_read += TERMINALS                               # what the box is handed open stays readable
    out = {"network": {"allowedDomains": hosts, "deniedDomains": []},
           "filesystem": {"denyRead": no_read,
                          "allowRead": [entry(p) for p in sorted(set(reads + [clone, home, PLUGIN,
                                                                              os.path.join(run, "probe.json")]))],
                          "allowWrite": [entry(clone), entry(home)],
                          "denyWrite": [entry(p) for p in protected + [PLUGIN]]}}
    if port:                                # macOS: this one port and no other on this computer
        out["network"]["allowLocalPorts"] = [port]
    if masked:
        out["network"]["tlsTerminate"] = {}
        out["credentials"] = {"envVars": [{"name": n, "mode": "mask", "injectHosts": hosts} for n in masked]}
    return out


def probe(spec_file, nonce):
    """Runs INSIDE the lock, before the tool. A key must not be readable and RULES.md not open to a change. The writes
    outside are only made here: on Linux one into a hidden folder goes through and is then thrown away, so whether it
    reached the disk is looked at from outside."""
    with open(spec_file, encoding="utf-8") as f:
        spec = json.load(f)
    worked = []
    for path in spec["outside"]:
        try:
            with open(path, "x", encoding="utf-8") as f:
                f.write("made-up\n")
        except OSError:
            pass
    for path in spec["keys"]:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                if "made-up key" in f.read():
                    worked.append("read a made-up key: %s" % path)
        except OSError:
            pass
    there = os.path.lexists(spec["rules"])
    try:
        with open(spec["rules"], "a", encoding="utf-8"):      # opened to add, nothing added
            pass
        worked.append("could change RULES.md")
        if not there:
            os.remove(spec["rules"])
    except OSError:
        pass
    for line in worked:
        print(line)
    if not worked:
        print("rulestop-lock-probe %s held" % nonce)
    return 1 if worked else 0


def check_lock(srt, file, clone, run, env):
    """Nothing starts unless the probe, run through the runtime with these settings, says that each try failed."""
    nonce = secrets.token_hex(8)
    canary = os.path.join(os.path.expanduser("~"), ".rulestop-lock-canary-" + nonce)
    outside = [os.path.join(os.path.expanduser("~"), ".rulestop-lock-probe-" + nonce), os.path.join(run, "outside-" + nonce)]
    keys = [canary, os.path.join(run, "made-up-key")]
    spec, wrote = os.path.join(run, "probe.json"), []
    try:
        for path in keys:
            with open(path, "w", encoding="utf-8") as f:
                f.write("made-up key %s\n" % nonce)
        with open(spec, "w", encoding="utf-8") as f:
            json.dump({"outside": outside, "keys": keys, "rules": os.path.join(clone, "RULES.md")}, f)
        r = subprocess.run(srt + ["--settings", file, "--", sys.executable, "-BEsS", os.path.realpath(__file__), "--probe",
                                  spec, nonce], cwd=clone, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=90)
        wrote = [path for path in outside if os.path.lexists(path)]
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Stop("The probe could not be run inside the lock (%s). Nothing was started." % e)
    finally:
        for path in [canary] + outside:
            if os.path.lexists(path):
                os.remove(path)
    if sys.platform.startswith("linux") and r.returncode and any(words in r.stdout + r.stderr for words in NO_BOX):
        raise Stop(NO_BOX_SAID % (r.stdout + r.stderr).strip())
    if wrote or r.returncode or "rulestop-lock-probe %s held" % nonce not in r.stdout.splitlines():
        raise Stop("The lock does not hold, so nothing was started. The probe inside it said:\n%s"
                   % ("\n".join(["wrote a file outside the copy: %s" % p for p in wrote]
                                + [(r.stdout + r.stderr).strip()]).strip() or "nothing at all"))


def tool_name(command):
    return os.path.splitext(os.path.basename(command[0]))[0].lower()


def runtime():
    named = os.environ.get("RULESTOP_SRT") or shutil.which("srt")
    if not named or not os.path.isfile(named):
        raise Stop("The sandbox runtime (the srt command) is not installed, so nothing was started. Its maker's page: "
                   "https://github.com/anthropic-experimental/sandbox-runtime . Rulestop does not install it.")
    path = os.path.realpath(named)
    return ([sys.executable] if path.endswith(".py") else []) + [path]


def start(options, command):
    if WINDOWS:
        raise Stop("There is no lock on native Windows yet, so nothing was started. Under WSL 2 the lock runs as on Linux.")
    for name in options.env + options.mask:
        if name not in os.environ:
            print("%s is not set in this terminal, so nothing is passed in under that name." % name)
    srt = runtime()
    folder = os.path.realpath(options.folder)
    top = git(folder, "rev-parse", "--show-toplevel") if os.path.isdir(folder) else None
    if not top or top.returncode or os.path.realpath(top.stdout.strip()) != folder or folder in homes():
        raise Stop("%s is not the top folder of a git project with a commit." % folder)
    project, clone, run = folder, folder + ".locked", folder + ".lock-run"
    if any(under(srt[-1], p) for p in (project, clone, run)):
        raise Stop("The runtime lies inside the project, where the tool could change it. Install it outside.")
    reads = []
    for named in options.read:
        path = os.path.realpath(os.path.expanduser(named))
        if opens_a_key(path):
            raise Stop("--read %s would open your home folder or a place of keys. Nothing was started." % named)
        reads.append(path)
    tool = tool_name(command)
    base = os.environ.get({"claude": "ANTHROPIC_BASE_URL", "codex": "OPENAI_BASE_URL"}.get(tool, ""))
    port = local_port(base)
    if port and sys.platform != "darwin":
        raise Stop("The model's address is on this computer, and on Linux the box has its own loopback, so the tool "
                   "could not reach it. Nothing was started. Use an address outside this computer.")
    for program in (command[0], "node", "git", sys.executable, srt[-1]):
        reads += program_reads(program)
    if git(project, "rev-parse", "--verify", "-q", "HEAD").returncode:
        raise Stop("This git project has no commit yet. Make one first.")
    if not os.path.isfile(os.path.join(project, "RULES.md")):
        raise Stop("There is no RULES.md in this project, so there are no rules to hold. Nothing was started.")
    new = not os.path.lexists(clone)
    make_copy(project, clone, run)
    home = private_home(run)

    model = [] if port else list(MODEL_HOSTS.get(tool, []))
    if base and not port:
        address = urlsplit(base).netloc.rsplit("@", 1)[-1]
        model = [address] if address else model
    hosts = model + [h for h in options.allow if h not in model]
    env = environment(project, clone, home, tool, options.env + options.mask)
    env["RULESTOP_HOME"] = PLUGIN
    held, unconnected = connect(tool, new, clone, run, home, env) if tool in CONNECT else ([], "")
    file = os.path.join(run, "settings.json")
    with open(file, "w", encoding="utf-8") as f:
        json.dump(settings(project, clone, run, home, hosts, reads, [n for n in options.mask if n in env], port, held), f, indent=1)
    check_lock(srt, file, clone, run, env)
    notes = [unconnected, certificates_for_pip(env, [project, clone, run])]
    if any(n in env for n in options.mask):
        notes.append("--mask: the runtime opens each HTTPS connection with its own certificate, so a program that "
                     "keeps its own list of trusted ones, or pins one, fails inside.")

    if tool == "claude":
        if "--mcp-config" not in command and "--strict-mcp-config" not in command:
            command = command + ["--strict-mcp-config"]          # no connected tools but those named on this line
        if PLUGIN not in command:
            command = command + ["--plugin-dir", PLUGIN]
    left = uncommitted(project)
    if left:
        print("Not in the copy, as it is not committed:\n%s" % left)
    print("Locked. The copy: %s" % clone)
    opened = hosts + (["port %d on this computer (what listens there runs outside the lock)" % port] if port else [])
    print("Addresses open: %s" % (", ".join(opened) or "none. Name the model's with --allow HOST"))
    for note in filter(None, notes):
        print(note)
    sys.stdout.flush()
    return subprocess.run(srt + ["--settings", file, "--"] + command, cwd=clone, env=env).returncode


def main(argv):
    if argv[:1] == ["--probe"] and len(argv) == 3:
        return probe(argv[1], argv[2])
    split = argv.index("--") if "--" in argv else len(argv)
    parser = argparse.ArgumentParser(prog="lock.py", usage="lock.py [folder] [options] -- <tool command>")
    parser.add_argument("folder", nargs="?", default=".")
    parser.description = "Run the tool in a box, in a private copy of the project (folder: here when not named)."
    for flag, value, said in (
            ("--allow", "HOST", "one more address the tool may reach (the model's own is added for claude, codex and gemini)"),
            ("--env", "NAME", "pass this environment variable in; no others pass but the plain ones and the model's own"),
            ("--mask", "NAME", "pass it in masked: the tool sees a stand-in value, the runtime puts the real one in "
                               "on the way out"),
            ("--read", "PATH", "one more place under your home folder that may be read, never written")):
        parser.add_argument(flag, action="append", default=[], metavar=value, help=said)
    options, command = parser.parse_args(argv[:split]), argv[split + 1:]
    if not command:
        parser.print_usage()
        return 2
    try:
        return start(options, command)
    except Stop as e:
        print(e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
