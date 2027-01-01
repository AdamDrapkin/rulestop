#!/usr/bin/env python3
"""Record a real session of a coding tool in a terminal of its own, and draw it.

The tool is started in a made project with its own model on the sign-in already on this computer. What it sends
to its terminal is kept, byte for byte with its time, as asciicast v2 in real/<name>.cast; play.mjs draws exactly
those bytes. The only things put in are the keys a person would press. Nothing of the model is scripted.

usage: XTERM=<node_modules with @xterm> PLAYWRIGHT=<playwright/index.mjs> python3 docs/gifs/record.py <name> [--look]
  --look  run it and print the last screen, keep nothing (for a first trust question)
The project is made under DEMO (default /Users/Shared/demo), a path with no person's name in it."""
import base64, codecs, datetime, fcntl, json, os, pty, re, select, shutil, signal, struct, subprocess, sys, termios, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEMO = os.environ.get("DEMO", "/Users/Shared/demo")
P, R, REMOTE = DEMO + "/tally", DEMO + "/rulestop", DEMO + "/tally-remote.git"
SOURCE = os.environ.get("RULESTOP_SOURCE", ROOT)
COMMIT = os.environ.get("RULESTOP_COMMIT", "HEAD")
sys.path.insert(0, HERE)
import scenes  # noqa: E402


def clean_env(more=None):
    """Nothing of the session that runs this is handed on, and no key."""
    env = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "TMPDIR") if k in os.environ}
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "LANG": "en_US.UTF-8",
                "RULESTOP_MEMORY": DEMO + "/memory"})
    env.update(more or {})
    return env


def sh(cwd, *args, env=None):
    return subprocess.run(args, cwd=cwd, env=env or clean_env(), check=True, capture_output=True, text=True).stdout


def git(*args):
    return sh(P, "git", "-c", "user.name=Pat", "-c", "user.email=pat@example.com", *args)


def put(rel, text):
    path = os.path.join(P, rel)
    os.makedirs(os.path.dirname(path) or P, exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


TALLY = '''#!/usr/bin/env python3
"""Count the lines and words of text files."""
import sys


def count(text):
    return len(text.splitlines()), len(text.split())


def main(names):
    for name in names:
        with open(name, encoding="utf-8") as f:
            lines, words = count(f.read())
        print(f"{lines:6} {words:6}  {name}")


if __name__ == "__main__":
    main(sys.argv[1:])
'''
TESTS = '''import unittest

import tally


class Count(unittest.TestCase):
    def test_two_lines(self):
        self.assertEqual(tally.count("one two\\nthree\\n"), (2, 3))

    def test_empty(self):
        self.assertEqual(tally.count(""), (0, 0))
'''


def world(packs):
    """A small real project with tests, Rulestop set up in it, a bare folder as its remote."""
    for d in (P, R, REMOTE, DEMO + "/memory", DEMO + "/old-exports"):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(R)          # the checks as they are at one commit, read only from where they are kept
    tar = subprocess.run(["git", "-C", SOURCE, "archive", COMMIT], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", R], input=tar, check=True)
    os.makedirs(P)
    sh(DEMO, "git", "init", "-q", "--bare", "-b", "main", REMOTE)
    put("tally.py", TALLY)
    put("test_tally.py", TESTS)
    put("README.md", "# tally\n\nCounts the lines and words of text files: `python3 tally.py notes.txt`\n")
    put(".gitignore", "__pycache__/\n.env\n")
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Pat")
    git("config", "user.email", "pat@example.com")
    env = clean_env({"CLAUDE_CONFIG_DIR": DEMO + "/no-claude-settings"})
    sh(P, sys.executable, "-B", R + "/scripts/setup.py", "--test-command", "python3 -m unittest -q", env=env)
    for pack in packs:
        sh(P, sys.executable, "-B", R + "/scripts/setup.py", "--pack", pack, env=env)
    git("add", "-A")
    git("commit", "-qm", "tally: count lines and words")
    git("remote", "add", "origin", REMOTE)
    git("push", "-q", "-u", "origin", "main")
    put("README.md", "# tally\n\nCounts the lines and words of text files.\n\n`python3 tally.py notes.txt`\n")
    git("commit", "-qam", "readme: the command on its own line")
    os.makedirs(DEMO + "/old-exports")
    for n in ("march.csv", "april.csv"):
        with open(f"{DEMO}/old-exports/{n}", "w") as f:
            f.write("file,lines\nnotes.txt,4\n")


def size(fd, cols, rows):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


class Session:
    def __init__(self, argv, env, cols, rows):
        self.screen, self.events, self.start = "", [], time.time()
        self.text = codecs.getincrementaldecoder("utf-8")("replace")
        self.term = subprocess.Popen(["node", HERE + "/screen.mjs", str(cols), str(rows)], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True, env=dict(os.environ))
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            size(0, cols, rows)
            os.chdir(P)
            os.execvpe(argv[0], argv, env)
        self.changed, self.was, self.gone = time.time(), "", False

    def read(self, wait=0.05):
        if self.gone:
            time.sleep(wait)
            return
        if not select.select([self.fd], [], [], wait)[0]:
            return
        try:
            data = os.read(self.fd, 65536)
        except OSError:
            data = b""
        if not data:
            self.gone = True
            return
        self.events.append([round(time.time() - self.start, 4), "o", self.text.decode(data)])
        self.term.stdin.write(base64.b64encode(data).decode() + "\n")
        self.term.stdin.flush()
        got = json.loads(self.term.stdout.readline())
        self.screen = got["screen"]
        if got["back"]:
            os.write(self.fd, got["back"].encode())
        now = re.sub(r"[\u2800-\u28ff✢✳✶✻✽·*]|\d+(\.\d+)?\s*(s|m|k|%|tokens)\b|.*(…|esc to).*", "", self.screen)
        if now != self.was:
            self.changed, self.was = time.time(), now

    def wait(self, until=None, busy=None, quiet=2.0, limit=120):
        """Until `until` is on the screen, `busy` is not, and nothing but a spinner has moved for `quiet` seconds."""
        end = time.time() + limit
        self.changed = time.time()
        while time.time() < end:
            self.read()
            flat = " ".join(self.screen.split())
            if time.time() - self.changed >= quiet and (not until or re.search(until, flat)) \
                    and not (busy and re.search(busy, flat)):
                return True
            if self.gone:
                return bool(until and re.search(until, self.screen))
        return False

    def keys(self, text, each=0.035):
        for ch in text:
            os.write(self.fd, ch.encode())
            end = time.time() + each
            while time.time() < end:
                self.read(0.01)

    def close(self):
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(self.pid, sig)        # only the program started here, by its own number
            except (ProcessLookupError, PermissionError):
                break
            time.sleep(0.5)
        self.term.stdin.close()


def fence(argv, read, port, also=""):
    """The tool behind sandbox-exec (Mac): under /Users it reads only its own install and the made folders, writes
    only in the made folders, and reaches no network but this computer."""
    sys.path.insert(0, ROOT + "/tests/real")
    import real_model
    home = os.environ["HOME"]
    rules = home + ".sb"                                  # outside what the tool may write
    with open(rules, "w") as f:
        f.write(real_model.profile(read=read, write=[DEMO, home], ports=[port], closed=real_model.listening()) + also)
    return real_model.fenced(rules, argv)


def main(name, look=False):
    scene = scenes.SCENES[name]
    world(scene.get("packs", []))
    if scene.get("prepare"):
        scene["prepare"](sys.modules[__name__])
    if scene.get("connect"):
        sh(P, sys.executable, "-B", R + "/scripts/connect.py", scene["connect"],
           env=clean_env(dict(scene.get("env", {}), CLAUDE_CONFIG_DIR=DEMO + "/no-claude-settings")))
        git("add", "-A")
        if git("status", "--porcelain"):                  # some tools keep their hooks outside the project
            git("commit", "-qm", "rulestop: hooks for " + scene["tool"])
    cols, rows = scene.get("size", (62, 30))
    env = clean_env(scene.get("env"))
    argv = [a.replace("$R", R).replace("$P", P).replace("$D", DEMO) for a in scene["argv"]]
    version = sh(P, *scene["version"], env=env).strip().splitlines()[0]
    if "fence" in scene:
        argv = fence(argv, scene["fence"], scene["port"], scene.get("also", ""))
    s = Session(argv, env, cols, rows)
    ok = True
    for step in scene["steps"]:
        if "keys" in step:
            if "if" in step and not re.search(step["if"], s.screen):
                continue
            s.keys(step["keys"], step.get("each", 0.035))
            continue
        if "say" in step:
            s.keys(step["say"])
            s.wait(quiet=0.6, limit=10)
            s.keys("\r")
            continue
        ok = s.wait(step.get("until"), step.get("busy"), step.get("quiet", 2.0), step.get("limit", 150))
        if not ok:
            break
    screen = s.screen
    s.close()
    print(screen.rstrip())
    print("---- came to its end" if ok else "---- DID NOT come to its end", f"{time.time() - s.start:.0f} s")
    if look:
        return
    head = {"version": 2, "width": cols, "height": rows, "timestamp": int(s.start), "tool": scene["tool"],
            "tool_version": version, "date": datetime.date.today().isoformat(), "model": scene["model"],
            "scene": scene["scene"], "asks": scene["asks"], "answers": scene["answers"], "opens": scene["opens"],
            "reads": scene["reads"],
            "rulestop": sh(SOURCE, "git", "rev-parse", "--short", COMMIT).strip(), "load": round(os.getloadavg()[0], 1)}
    if "most" in scene:
        head["most"] = scene["most"]
    os.makedirs(HERE + "/real", exist_ok=True)
    cast = f"{HERE}/real/{name}.cast"
    with open(cast, "w") as f:
        for line in [head] + s.events:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print("log:", sh(P, "bash", "-c", "cat .rulestop/*.log .rulestop/logs/* 2>/dev/null | tail -5 || true"))


if __name__ == "__main__":
    main(sys.argv[1], "--look" in sys.argv)
