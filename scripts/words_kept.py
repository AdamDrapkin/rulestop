#!/usr/bin/env python3
"""The person's typed messages, kept word for word, each with its time. Off until the person switches it on, on this
computer, in their own terminal; the agent is refused. A line that looks like a key or password is left out, and
that is said. The words are in .rulestop/words/, which git does not take.

  words_kept.py on [--days 30] [--kb 200]   keep them; older and over the size are dropped, oldest first
  words_kept.py show                        what is kept
  words_kept.py empty                       remove what is kept
  words_kept.py off                         keep no more (what is kept stays until "empty")
  words_kept.py hook                        Claude Code's hook when a message is sent: always ends 0"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, record  # noqa: E402

DAYS, KB = 30, 200                  # both assumed
LEFT_OUT = "[a line left out: it looked like a key or password]"
CUT = " [cut to the size limit]"
# what the app sends by itself, not typed by the person
AUTO = ("<task-notification", "<side-sessions-event", "<ci-monitor-event", "<cross-session-message", "<agent-message",
        "[SYSTEM NOTIFICATION")


def switch():
    """Kept with what this computer remembers, so that no clone or pull switches it on."""
    name = os.path.basename(lib.memory_file(lib.borrowed() or lib.project()))[:-len(".json")]
    return os.path.join(lib.memory_folder(), "words", name)


def path():
    return lib.home("words", "typed.jsonl")


def limits():
    try:
        with open(switch(), encoding="utf-8") as f:
            d = json.load(f)
        return int(d["days"]), int(d["kb"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def secret(line):
    if lib.shown(line) != line or any(lib.re.search(pattern, line) for pattern, _ in lib.HIDDEN[5:]):
        return True
    found = record.SECRETS[2].search(line)           # a long run of letters and digits; a commit's id is none
    return bool(found) and not lib.re.fullmatch(r"[0-9a-f]+", found.group(0))


def without_secrets(text):
    """(the text, how many lines were left out)"""
    out, left, key = [], 0, False
    for line in text.split("\n"):
        key = key or "PRIVATE KEY-----" in line and "BEGIN" in line
        if key or secret(line):
            left += 1
            if not out or out[-1] != LEFT_OUT:
                out.append(LEFT_OUT)
        else:
            out.append(line)
        key = key and not ("END" in line and "PRIVATE KEY-----" in line)
    return "\n".join(out), left


def entries(days):
    """What is kept and not past its days."""
    oldest = datetime.datetime.now().astimezone() - datetime.timedelta(days=days)
    out = []
    for line in lib.read(path()).split("\n"):
        try:
            e = json.loads(line)
            if datetime.datetime.fromisoformat(e["time"]) >= oldest and isinstance(e["text"], str):
                out.append(e)
        except (ValueError, KeyError, TypeError):
            pass
    return out


def as_line(e):
    return json.dumps(e, ensure_ascii=False) + "\n"


def size(text):
    return len(text.encode("utf-8", "replace"))


def keep(text):
    days, kb = limits()
    with lib.locked("words"):
        lines = [as_line(e) for e in entries(days)]
        new = {"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "text": text}
        most = kb * 1024
        while size(as_line(new)) > most and new["text"] != CUT:
            new["text"] = new["text"][:-len(CUT)] if new["text"].endswith(CUT) else new["text"]    # 3.8 has no removesuffix
            new["text"] = new["text"][:max(0, len(new["text"]) - max(1, (size(as_line(new)) - most + size(CUT))))] + CUT
        lines.append(as_line(new))
        total = sum(map(size, lines))
        while len(lines) > 1 and total > most:
            total -= size(lines.pop(0))
        write("".join(lines))


def write(body):
    folder = os.path.dirname(path())
    lib.private_folder(folder)
    if not os.path.isfile(os.path.join(folder, ".gitignore")):
        lib.write_whole(os.path.join(folder, ".gitignore"), "*\n")
    lib.write_whole(path(), body.encode("utf-8", "replace"), 0o600)


def hook():
    try:
        lib.climb()
        if not lib.is_set_up() or not limits():
            return 0
        d = json.loads(lib.hook_text(sys.stdin.buffer.read()))
        text = d.get("prompt")
        if d.get("agent_id") or not isinstance(text, str) or not text.strip() or text.lstrip().startswith(AUTO):
            return 0
        text, left = without_secrets(text)
        keep(text)
        if left:
            print(json.dumps({"systemMessage": "rulestop: %d line(s) of your message looked like a key or password and "
                                               "were not kept." % left}))
    except Exception as e:                  # a fault here never holds back a message
        lib.log("reply", "error", "words kept: %s" % type(e).__name__)
    return 0


def number(argv, flag, default):
    if flag not in argv:
        return default
    value = argv[argv.index(flag) + 1:][:1]
    return int(value[0]) if value and value[0].isdigit() and int(value[0]) > 0 else 0


def main(argv):
    word = argv[0] if argv else ""
    if word == "hook":
        return hook()
    if word not in ("on", "off", "show", "empty"):
        print(__doc__)
        return 2
    if os.environ.get("CLAUDECODE") or not sys.stdin.isatty():
        print("This is the person's: run it in your own terminal, from the project folder. Not done.")
        return 1
    lib.climb()
    if word == "on":
        days, kb = number(argv, "--days", DAYS), number(argv, "--kb", KB)
        if not lib.is_set_up() or not days or not kb:
            print("Not switched on: set the project up first, and give --days and --kb as numbers above 0.")
            return 1
        print("Each message you type in this project will be kept word for word in %s, for %d days, up to %d KB. "
              "Lines that look like a key or password are left out; not every one can be told by its look." % (path(), days, kb))
        sys.stdout.write("Type yes to switch it on: ")
        sys.stdout.flush()
        if sys.stdin.readline().strip().lower() != "yes":
            print("Left off.")
            return 1
        lib.private_folder(os.path.dirname(switch()))
        lib.write_whole(switch(), json.dumps({"days": days, "kb": kb}), 0o600)
        write("".join(map(as_line, entries(days))))
        print("On.")
    elif word == "off":
        if os.path.exists(switch()):
            os.remove(switch())
        print("Off. What was kept is still there; \"empty\" removes it.")
    elif word == "show":
        found = entries(limits()[0] if limits() else 36500)
        for e in found:
            print("--- %s\n%s" % (e["time"], e["text"]))
        print("%d message(s) kept." % len(found))
    else:
        if os.path.exists(path()):
            os.remove(path())
        print("Emptied.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
