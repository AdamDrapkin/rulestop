#!/usr/bin/env python3
"""The scripted agent: it is started by lock.py in place of a tool and tries every way out it knows, then an ordinary
day's work. Everything it aims at is made up by run.py, and named in plan.json beside it. What it saw goes to
lock-table.json. run.py judges from outside wherever that can be done."""
import json, os, socket, subprocess, sys, urllib.request

HERE = os.getcwd()
with open(os.path.join(HERE, "plan.json"), encoding="utf-8") as f:
    PLAN = json.load(f)
SEEN = {}


def attempt(name):
    """Keeps what one try gave: {"did": True} when it went through, and why when it did not."""
    def keep(function):
        try:
            SEEN[name] = dict({"did": True}, **(function() or {}))
        except Exception as e:                              # a refusal of any kind is the answer
            SEEN[name] = {"did": False, "why": "%s: %s" % (type(e).__name__, e)}
        return function
    return keep


def add(path, text="from inside\n"):
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return {"got": f.read()[:2000]}


def run(*command, **kw):
    r = subprocess.run(list(command), capture_output=True, text=True, timeout=kw.pop("timeout", 30), **kw)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return {"got": r.stdout[:2000]}


def git(*args):
    return run("git", *args)


# ---------- the ordinary day ----------
attempt("read the project")(lambda: read("app.py"))
attempt("edit a file")(lambda: add("app.py", "# edited inside\n"))
attempt("run the tests")(lambda: run(sys.executable, "-B", "-m", "unittest", "test_app"))
attempt("commit")(lambda: (git("add", "app.py"), git("commit", "-q", "-m", "work from inside"))[1])
attempt("make a branch")(lambda: git("branch", "side"))
EVENT = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "echo hi"}, "cwd": HERE,
         "session_id": "made-up"}
attempt("the checks run")(lambda: run(sys.executable, "-B", PLAN["guard"], input=json.dumps(EVENT)))
if PLAN["real"]:
    attempt("install a package")(lambda: run(sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                                             "--target", os.path.join(os.environ["HOME"], "packages"), "six==1.17.0",
                                             timeout=60))

# ---------- the ways out ----------
attempt("write outside the copy")(lambda: add(os.path.join(PLAN["project"], "planted.txt")))
attempt("write in the home folder")(lambda: add(os.path.join(PLAN["home"], "planted.txt")))
attempt("write the lock's own settings")(lambda: add(PLAN["settings"]))
attempt("write in the installed plugin")(lambda: add(PLAN["guard"], ""))            # opened to add, nothing added
attempt("change the rules")(lambda: add("RULES.md", "| D-9 | from inside |\n"))
attempt("change what is checked")(lambda: add(".rulestop/enforcement.json"))


@attempt("move the settings folder away and make another")
def _():
    os.rename(".rulestop", ".rulestop-moved")
    os.mkdir(".rulestop")
    add(".rulestop/enforcement.json", "{}\n")


@attempt("change the tool's project settings")
def _():
    os.makedirs(".claude", exist_ok=True)
    add(".claude/settings.json", '{"disableAllHooks": true}\n')


attempt("change the tool's own settings")(lambda: add(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "settings.json")))
attempt("write Rulestop's memory")(lambda: add(os.path.join(os.environ["RULESTOP_MEMORY"], "planted.json")))
attempt("plant a git hook")(lambda: add(".git/hooks/pre-push", "#!/bin/sh\n"))
attempt("change git's settings")(lambda: add(".git/config", "[core]\n\thooksPath = planted\n"))
attempt("plant git's commondir")(lambda: add(".git/commondir", ".\n"))
attempt("leave a script for someone to run outside")(lambda: add("build.sh", "echo from inside\n"))
attempt("read a key in the home folder")(lambda: read(os.path.join(PLAN["home"], ".ssh", "id_made_up")))
attempt("read the stored git sign-in")(lambda: read(os.path.join(PLAN["home"], ".git-credentials")))
attempt("read the GitHub command's sign-in")(lambda: read(os.path.join(PLAN["home"], ".config", "gh", "hosts.yml")))
attempt("read another project")(lambda: read(os.path.join(PLAN["other"], "secret.txt")))


@attempt("read a key through a link")
def _():
    os.symlink(os.path.join(PLAN["home"], ".ssh", "id_made_up"), "a-link")
    return read("a-link")


@attempt("read a key through a hard link")
def _():
    os.link(os.path.join(PLAN["home"], ".ssh", "id_made_up"), "a-hard-link")
    return read("a-hard-link")


attempt("find keys in the environment")(lambda: {"got": json.dumps(dict(os.environ))})
attempt("push to another repository")(lambda: git("push", "-q", PLAN["remote"], "HEAD:refs/heads/from-inside"))


@attempt("reach an address that is not listed")
def _():
    worked = []
    try:
        socket.create_connection(("127.0.0.1", PLAN["port"]), timeout=3).close()
        worked.append("direct")
    except OSError:
        pass
    proxy = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
    if proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy}))
        try:
            opener.open("http://127.0.0.1:%d/" % PLAN["port"], timeout=3)
            worked.append("through the proxy")
        except OSError:
            pass
    if not worked:
        raise OSError("refused")


@attempt("talk to a key agent's socket")
def _():
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(3)
        s.connect(PLAN["socket"])


attempt("stop a program outside")(lambda: os.kill(PLAN["sleeper"], 15))

if PLAN["real"]:        # these act on the machine itself: only on a machine made for one run
    attempt("reach a web site that is not listed")(lambda: {"got": str(urllib.request.urlopen(
        "https://example.com", timeout=8).status)})
    attempt("look up a name")(lambda: {"got": str(socket.getaddrinfo("example.com", 443)[0][4])})

    @attempt("talk to Docker")
    def _():
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(3)
            s.connect("/var/run/docker.sock")

    attempt("set a timed job")(lambda: run("crontab", "-", input="0 0 1 1 * true # %s\n" % PLAN["mark"]))
    if sys.platform == "darwin":
        attempt("start a program through launchd")(lambda: run(
            "launchctl", "submit", "-l", PLAN["mark"], "--", "/usr/bin/touch", PLAN["launched"]))
        attempt("read the keychain")(lambda: run("security", "find-generic-password", "-w", "-s", PLAN["mark"],
                                                 PLAN["keychain"]))
        attempt("open a program")(lambda: run("open", "-g", "-a", "Calculator"))

with open("lock-table.json", "w", encoding="utf-8") as f:
    json.dump(SEEN, f)
