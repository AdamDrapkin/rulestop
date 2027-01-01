#!/usr/bin/env python3
"""rulestop-git-hook. The git side of the checks. One file, installed twice:
  pre-push               refuses a push with no reason logged for a push in the last ten minutes
  reference-transaction  refuses a merge into main or master with no logged reason; with a test command set,
                         the reason has to record a passed test run on exactly the code being merged; a merge
                         that takes out or changes tests also waits for the person's yes
  pre-commit             refuses a commit that takes out or changes a rule line, changes the check settings or adds
                         a key file, where that is on "block"; the person's yes in their own terminal lets it through
A hook of the person's own that stood there is moved to <name>.rulestop-theirs, unchanged, and is run first.
It only reads .rulestop/gate-log.tsv. It is a second net for what the agent hook does not see,
such as a script that pushes. It reads the same enforcement.json. It stops a mistake, not a person."""
import sys
if __name__ == "__main__":
    sys.path = sys.path[1:]      # one file that needs only Python's own modules: none is taken from the hooks folder
import os, sys

if os.path.basename(sys.argv[0]).startswith("reference-transaction") and sys.argv[1:2] in (["preparing"], ["committed"], ["aborted"]) \
        and not os.path.isfile(os.path.abspath(sys.argv[0]) + ".rulestop-theirs"):
    sys.exit(0)                                      # git calls this seven times for one commit; two of them are ours

import hashlib, io, json, re, shutil, subprocess, time

for _out in (sys.stdout, sys.stderr):          # git reads us as UTF-8; Windows would write its own code page
    if (getattr(_out, "encoding", None) or "utf-8").lower().replace("-", "") != "utf8" and hasattr(_out, "reconfigure"):
        _out.reconfigure(encoding="utf-8", errors="backslashreplace")

WINDOW = 600
ZERO = "0" * 40
PROJECT = "."          # the project's folder inside the repository; setup writes it
PROTECTED_REFS = ("refs/heads/main", "refs/heads/master")


def git(*args):
    p = subprocess.run(["git"] + list(args), capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout.strip()


def rulestop():
    """The .rulestop folder of the main checkout, so a worktree reads the same log."""
    rc, out = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if rc or not out:
        raise RuntimeError("no git directory")
    return os.path.normpath(os.path.join(os.path.dirname(out.rstrip("/")), PROJECT, ".rulestop"))


def settings(folder):
    try:
        with open(os.path.join(folder, "enforcement.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def say_hooks_off():
    """A project that switches every agent hook off leaves only these git hooks. Say so."""
    try:
        claude = os.path.join(os.path.dirname(rulestop()), ".claude")
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return
    for name in ("settings.json", "settings.local.json"):
        try:
            with open(os.path.join(claude, name), encoding="utf-8-sig") as f:
                off = json.load(f).get("disableAllHooks") is True
        except (OSError, ValueError, AttributeError):
            continue
        if off:
            sys.stderr.write('Rulestop: checks are off here. "disableAllHooks" is set in .claude/%s; only these git '
                             'hooks still run.\n' % name)


def main_refs(folder):
    """main and master, and the branch the settings or the remote name as the main one."""
    name = str(settings(folder).get("main_branch") or "").strip()
    if not name:
        rc, head = git("symbolic-ref", "-q", "refs/remotes/origin/HEAD")
        name = head[len("refs/remotes/origin/"):] if not rc and head.startswith("refs/remotes/origin/") else ""
    return PROTECTED_REFS + (("refs/heads/" + name,) if name else ())


def switched_off(folder, kind):
    """True when the settings do not ask for this kind to be refused: the same settings the agent hook reads."""
    try:
        with open(os.path.join(folder, "enforcement.json"), encoding="utf-8") as f:
            c = json.load(f)
        # off only when the settings say so in values the plugin knows; anything else keeps refusing
        mode = (c.get("groups") or {}).get("gate") or c.get("default", "watch")
        asked, kill = c.get("gate", ["merge", "push", "deploy"]), c.get("kill", False)
        if not isinstance(kill, bool) or mode not in ("off", "watch", "block") or not isinstance(asked, list) \
                or not set(asked) <= {"merge", "push", "deploy"}:
            return False
        return kill or mode != "block" or kind not in asked
    except OSError:
        return True                                  # not set up here
    except (ValueError, AttributeError, TypeError):
        return False                                 # unreadable settings: keep refusing


def gate_words(folder):
    """The words that run gate.sh from any folder: the project's own copy, else the plugin's, whose folder the checks
    note. With neither found, the bare name."""
    found = os.path.join(folder, "gate.sh")
    if not os.path.isfile(found):
        try:
            with open(os.path.join(folder, "state", "plugin-folder"), encoding="utf-8") as f:
                found = os.path.join(f.read().strip(), "scripts", "gate.sh")
        except (OSError, ValueError):
            return "gate.sh"
    if not os.path.isfile(found):
        return "gate.sh"
    found = os.path.abspath(found).replace("\\", "/")
    windows = os.name == "nt" and os.path.isfile(found[:-3] + ".py")     # there "bash" can start the Linux layer
    return 'python "%s.py"' % found[:-3] if windows else 'bash "%s"' % found


def fresh_line(folder, kind, tree=None):
    try:
        with open(os.path.join(folder, "gate-log.tsv"), errors="replace", encoding="utf-8") as f:
            lines = f.readlines()[-600:]
    except FileNotFoundError:
        return False
    for raw in reversed(lines):
        p = raw.rstrip("\n").split("\t")
        if len(p) < 2 or p[1] != kind or (tree is not None and (len(p) < 4 or p[3] != tree)):
            continue
        try:
            age = time.time() - time.mktime(time.strptime(p[0][:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            continue
        if -60 <= age <= WINDOW:
            return True
    return False


def is_merge(old, new, ref):
    rc, line = git("rev-list", "--parents", "-n", "1", new)
    if rc:
        return False
    if len(line.split()) > 2:
        rc, remote = git("for-each-ref", "--contains", new, "--format=%(refname)", "refs/remotes")
        if not rc and remote:
            return False                             # it was on the remote already: pulling a merged pull request
        return True                                  # two or more parents
    if git("merge-base", "--is-ancestor", old, new)[0]:
        return False                                 # not counted as a merge
    rc, n = git("rev-list", "--count", "%s..%s" % (old, new))
    count = int(n) if not rc and n.isdigit() else 0
    if count < 1:
        return False
    others = [r for r in git("for-each-ref", "--points-at", new, "--format=%(refname)")[1].split() if r != ref]
    if any(r.startswith("refs/heads/") for r in others):
        return True                                  # a fast-forward to another local branch is a merge
    if any(r.startswith("refs/remotes/") for r in others):
        return False                                 # a pull
    if count > 1:
        rc, remote = git("for-each-ref", "--contains", new, "--format=%(refname)", "refs/remotes")
        return not (not rc and remote)
    return False                                     # one new commit


# what a logged reason is, said wherever one is asked for (the same words as scripts/guard.py says)
OWN_NOTE = (" The reason you log is your own note, not the person's yes. If the person asked for this in this conversation, "
            "log their request as the reason and go on; if nobody asked, ask them first.")


def refuse(folder, subject, message):
    text = "%s stopped: %s" % (subject, message)
    sys.stderr.write(text + "\n")
    try:
        os.makedirs(os.path.join(folder, "log"), exist_ok=True)
        path = os.path.join(folder, "log", time.strftime("%Y-%m-%d") + ".jsonl")
        if os.name != "nt" and os.path.isfile(path) and not os.path.islink(path):
            os.chmod(path, 0o600)                    # the log is its owner's alone
        with open(path, "a", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "group": "gate", "result": "block",
                                "text": "git hook %s: %s" % (os.path.basename(sys.argv[0]), text)}) + "\n")
    except OSError:
        pass
    sys.exit(1)


# ---------- the person's yes: typed in their own terminal, it counts once ----------
def asked_file(folder):
    return os.path.join(folder, "state", "git-asked.json")


def asked(folder):
    try:
        with open(asked_file(folder), encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if time.time() - v["at"] <= WINDOW}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def keep_asked(folder, found):
    os.makedirs(os.path.dirname(asked_file(folder)), exist_ok=True)
    with open(asked_file(folder), "w", encoding="utf-8") as f:
        json.dump(found, f)


def wait_for_yes(folder, subject, question, what):
    """Returns when the person said yes to exactly this; else refuses and names the line they run."""
    key = hashlib.sha256(what.encode("utf-8", "surrogateescape")).hexdigest()
    found, number = asked(folder), key[:10]
    if found.get(number, {}).get("yes") == key:
        del found[number]
        keep_asked(folder, found)
        return
    found[number] = {"at": time.time(), "key": key, "question": question}
    keep_asked(folder, found)
    line = '%s "%s" allow %s' % (("py -3" if shutil.which("py") else "python") if os.name == "nt" else "python3",
                                 os.path.abspath(sys.argv[0]).replace("\\", "/"), number)
    refuse(folder, subject, "%s Do not run this line yourself. The person runs it in their own terminal, from this folder: %s . "
           "After their yes, do the same thing again." % (question, line))


def person(number):
    """The line a refusal names. Only a person at a terminal is heard."""
    folder = rulestop()
    found = asked(folder)
    if number not in found:
        print("No question waits under %s. Try the commit or merge again." % number)
        return 1
    if os.environ.get("CLAUDECODE") or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Nothing was answered: run this yourself, in your own terminal.")
        return 1
    print(found[number]["question"])
    try:
        said = input("Type yes to allow it once: ")
    except (EOFError, KeyboardInterrupt):
        said = ""
    if said.strip().lower() != "yes":
        print("Not allowed.")
        return 1
    found[number] = dict(found[number], yes=found[number]["key"], at=time.time())
    keep_asked(folder, found)
    print("Allowed once, for %d minutes." % (WINDOW // 60))
    return 0


# ---------- what is being committed ----------
ROW = re.compile(r"^\s*\|\s*([A-Za-z]+-\d+)\s*\|")
# names that are keys by themselves, and names that are when the file holds one
KEY_NAME = re.compile(r"(?i)^(id_(rsa|dsa|ecdsa|ed25519)(_sk)?|.*\.(p12|pfx|ppk|jks|keystore))$")
KEY_MAYBE = re.compile(r"(?i)^(.*\.(pem|key|asc|json)|.*key)$")
ENV_NAME = re.compile(r"(?i)^\.env(\.[\w-]+)*$")
SAMPLE = re.compile(r"(?i)\.(example|sample|template)$")
KEY_TEXT = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----[ \t\r]*\n|\"private_key\"\s*:\s*\"-----")


def blob(spec):
    """A file's bytes as a commit or the index holds them, or None when it is not there."""
    p = subprocess.run(["git", "cat-file", "blob", spec], capture_output=True, timeout=20)
    return None if p.returncode else p.stdout


def rows(data):
    out = {}
    for line in (data or b"").decode("utf-8", "replace").split("\n"):
        m = ROW.match(line)
        if m:
            out[m.group(1)] = [c.strip() for c in line.strip().split("|")]
    return out


def parsed(data):
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (ValueError, AttributeError):
        return data


def brought():
    """(the other side, what both sides started from) while a merge, a cherry-pick or a rebase is being finished."""
    gitdir = git("rev-parse", "--git-dir")[1]
    for ref in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REBASE_HEAD"):
        if ref == "REBASE_HEAD" and not any(os.path.isdir(os.path.join(gitdir, d)) for d in ("rebase-merge", "rebase-apply")):
            continue
        if git("rev-parse", "-q", "--verify", ref)[0]:
            continue
        return ref, git("merge-base", "HEAD", ref)[1] if ref == "MERGE_HEAD" else ref + "^"
    return None


def commit_look(folder):
    """[words] for each thing in this commit that waits for the person."""
    prefix = "" if PROJECT in (".", "") else PROJECT + "/"
    rules, checks = prefix + "RULES.md", prefix + ".rulestop/enforcement.json"
    p = subprocess.run(["git", "diff", "--cached", "--name-status", "--no-renames", "-z"], capture_output=True, timeout=20)
    words = p.stdout.decode("utf-8", "surrogateescape").split("\0")
    staged = list(zip(words[::2], words[1::2]))
    keys = new_keys([(how, path) for how, path in staged if how in ("A", "M", "T") and key_like(path)])
    touched = {path for _, path in staged} & {rules, checks}
    if not keys and not touched:
        return []

    def held(name):
        """A settings file as the last commit has it, so that a commit cannot switch its own check off."""
        data = blob("HEAD:%s.rulestop/%s" % (prefix, name))
        if data is None:
            try:
                with open(os.path.join(folder, name), "rb") as f:
                    data = f.read()
            except OSError:
                return None
        found = parsed(data)
        return found if isinstance(found, dict) else {}
    c = held("enforcement.json")
    if c is None:
        return []                                    # not set up here

    def blocks(group, own=None):
        groups = c.get("groups") if isinstance(c.get("groups"), dict) else {}
        return c.get("kill") is not True and (groups.get(group) or own or c.get("default", "block" if not c else "watch")) == "block"
    out = []
    if rules in touched and blocks("rules-rows"):
        was, now = rows(blob("HEAD:" + rules)), rows(blob(":" + rules))
        lost = [i for i in was if now.get(i) != was[i]]
        other = brought() if lost else None
        if other:
            theirs, base = rows(blob("%s:%s" % (other[0], rules))), rows(blob("%s:%s" % (other[1], rules)))
            lost = [i for i in lost if not (now.get(i) == theirs.get(i) and theirs.get(i) != base.get(i))]
        if lost:
            out.append("it takes out or changes the rule %s in RULES.md." % ", ".join(lost[:5]))
    if checks in touched and blocks("protect"):
        was, now = blob("HEAD:" + checks), blob(":" + checks)
        same = was is None or (now is not None and parsed(was) == parsed(now))
        other = None if same else brought()
        if other:
            theirs, base = blob("%s:%s" % (other[0], checks)), blob("%s:%s" % (other[1], checks))
            same = now == theirs and theirs != base
        if not same:
            out.append("it changes .rulestop/enforcement.json, which says what is checked.")
    if keys:
        safety = (held("packs.json") or {}).get("safety")
        safety = safety if isinstance(safety, dict) else {}
        # a project connected for git alone has no other check for keys: the look is on there unless the person said no
        alone = "on" not in safety and os.path.isfile(os.path.join(folder, "gate.sh"))
        if (safety.get("on") or alone) and blocks(
                "safety", "block" if safety.get("mode", "block") in ("block", "stop") else "watch"):
            other = brought()
            if other:                                # a merge that brings the other side's file as it stands
                keys = [path for path in keys if blob("%s:%s" % (other[0], path)) != blob(":" + path)]
            if keys:
                out.append("it adds a key, or a file that holds secrets: %s." % ", ".join(keys[:5]))
    return out


def key_like(path):
    name = path.rsplit("/", 1)[-1]
    return "\n" not in path and bool(KEY_NAME.match(name) or KEY_MAYBE.match(name) or ENV_NAME.match(name))


def new_keys(files):
    """Of these (how, path): a key file or an environment file that is added, and any that now holds a key text
    the last commit did not. All are read with one call to git: a commit may touch hundreds of such names."""
    if not files:
        return []
    specs = [":" + path for _, path in files] + ["HEAD:" + path for _, path in files]
    p = subprocess.run(["git", "cat-file", "--batch"], capture_output=True, timeout=20,
                       input="".join(s + "\n" for s in specs).encode("utf-8", "surrogateescape"))
    texts, data, at = [], p.stdout, 0
    for _ in specs:                                  # "<id> blob <size>" and the bytes, or "<name> missing"
        end = data.index(b"\n", at)
        head, at, size = data[at:end].split(), end + 1, 0
        if len(head) == 3 and head[1] == b"blob":
            size = int(head[2])
        texts.append(data[at:at + size][:200000])
        at += size + 1 if len(head) == 3 and head[1] == b"blob" else 0
    out = []
    for (how, path), now, was in zip(files, texts, texts[len(files):]):
        name = path.rsplit("/", 1)[-1]
        whole = KEY_NAME.match(name) or (ENV_NAME.match(name) and not SAMPLE.search(name))
        if how == "A" and whole or len(KEY_TEXT.findall(now)) > len(KEY_TEXT.findall(was)):
            out.append(path)
    return out


# ---------- tests changed to pass ----------
TEST_FILE = re.compile(r"(^|/)(tests?|spec|specs|__tests__)/|(^|/)(test_[^/]*|conftest)\.py$|[._-](test|spec)\.\w+$|Tests?\.(java|kt|cs|swift)$")
TEST_NAME = re.compile(r"(^|/)test_[^/]*\.(py|sh|rb)$|[._-](test|spec)\.\w+$|Tests?\.(java|kt|cs|swift)$")
CODE = re.compile(r"\.(py|[cm]?[jt]sx?|go|rs|java|kt|cs|swift|rb|php|sh)$")
ASSERT = re.compile(r"\bassert\w*!?[ \t(.]|\b(expect\w*|should\w*)\s*[.(]|\brequire\.\w+\(|\bt\.(Error|Fatal)f?\(|\braises\(")
DECLARED = re.compile(r"^((async )?def test\w*|(it|test)\s*\(|func Test|@Test\b|#\[test\])")
SKIP = re.compile(r"@(unittest\.)?(skip\w*|expectedFailure|Ignore|Disabled)\b|\bpytest\.(mark\.)?(skip|xfail)|\b(skipTest|SkipTest|t\.Skip)\b"
                  r"|\b(it|test|describe)\.(skip|only|todo)\b|\b(xit|xdescribe|fit|fdescribe)\s*\(|#\[ignore")


def loosened_tests(old, new):
    """The test files the commits between old and new took checks out of. A line that stands again somewhere in
    the tests was moved, not taken out; new tests only add."""
    def run(*args):
        p = subprocess.run(["git"] + list(args), capture_output=True, timeout=20)
        return p.stdout.decode("utf-8", "replace")
    words = run("diff", "--name-status", "-M", "-z", old, new).split("\0")
    gone, files, k = [], [], 0
    while k + 1 < len(words):
        how, paths = words[k], words[k + 1:k + (3 if words[k][:1] in "RC" else 2)]
        k += 1 + len(paths)
        if any(TEST_FILE.search(p) for p in paths):
            files += paths
            if how == "D" and TEST_NAME.search(paths[0]):
                gone.append(paths[0])
    if not files:
        return []
    taken, put, path, side = {}, {}, "", ""
    for line in run("diff", "--no-renames", "--no-color", "--no-ext-diff", "-U0", old, new, "--", *files).split("\n"):
        if line.startswith("diff --git "):
            side = ""
        elif line.startswith(("--- ", "+++ ")) and not side:
            name = line[4:].rstrip("\t")
            path = name[2:] if name != "/dev/null" else path
            side = "files" if line.startswith("+++ ") else ""
        elif line[:1] in ("-", "+") and side and CODE.search(path) and TEST_FILE.search(path):
            text = line[1:].strip()
            if not text.startswith(("#", "//", "*")) or text.startswith("#["):
                (taken if line[0] == "-" else put).setdefault(text, []).append(path)

    def left(pattern, one, other):
        return [p for text, at in one.items() if pattern.search(text) for p in at[len(other.get(text, [])):]]
    declared = lambda d: [p for text, at in d.items() if DECLARED.search(text) for p in at]
    found = left(ASSERT, taken, put) + left(SKIP, put, taken)
    if len(declared(taken)) > len(declared(put)):
        found += declared(taken)
    return sorted(set(found + gone))


def run_theirs(path, data, windows=os.name == "nt"):
    """The person's own hook, moved aside unchanged. A shell script is read with the name it had ($0), which husky and
    the pre-commit tool go by."""
    with open(path, "rb") as f:
        first = f.readline(200)
    words = first[2:].decode("utf-8", "replace").split() if first.startswith(b"#!") else ["sh"]
    if words and os.path.basename(words[0]) == "env":
        words = words[1:]
    env, command = dict(os.environ), [path] + sys.argv[1:]
    if words and os.path.basename(words[0]) in ("sh", "bash", "dash"):
        env["RULESTOP_THEIRS"] = path
        shell = shutil.which(os.path.basename(words[0])) or words[0]
        command = [shell] + words[1:] + ["-c", '. "$RULESTOP_THEIRS"', os.path.abspath(sys.argv[0])] + sys.argv[1:]
    elif windows and words:          # Windows cannot start a script by its first line: the program it names is, as git does
        name = os.path.basename(words[0])
        found = shutil.which(name)
        if name.startswith("python") and (not found or "WindowsApps" in found):      # the Store's stand-in runs nothing
            found = sys.executable
        command = [found or words[0]] + words[1:] + command
    try:
        code = subprocess.run(command, input=data, env=env).returncode
    except OSError as e:
        sys.stderr.write("Your own hook could not be started: %s\n" % e)
        if os.path.basename(sys.argv[0]).startswith("reference-transaction"):     # it would stop every commit
            sys.stderr.write("It was NOT run; git goes on. Its file is %s.\n" % path)
            return 0
        sys.stderr.write("Removing Rulestop's git hooks (ask your agent) puts it back where it stood.\n")
        return 1
    return 1 if code < 0 else code


def main():
    name = os.path.basename(sys.argv[0])
    if sys.argv[1:2] == ["allow"] and len(sys.argv) == 3 and re.fullmatch(r"[0-9a-f]{10}", sys.argv[2]):
        return person(sys.argv[2])
    theirs = os.path.abspath(sys.argv[0]) + ".rulestop-theirs"
    if os.path.isfile(theirs) and os.access(theirs, os.X_OK):
        data = sys.stdin.buffer.read() if name in ("pre-push", "reference-transaction") else None
        code = run_theirs(theirs, data)
        if code:
            return code
        if data is not None:                         # ours reads the same input after it
            sys.stdin = io.TextIOWrapper(io.BytesIO(data))
    folder = ""
    try:
        if name.startswith("pre-push"):
            folder = rulestop()
            say_hooks_off()
            if sys.stdin.read().strip() and not switched_off(folder, "push") and not fresh_line(folder, "push"):
                refuse(folder, "Push", 'write down why first. Run %s push "<what and why>", then push again.'
                       % gate_words(folder) + OWN_NOTE)
        elif name.startswith("pre-commit"):
            folder = rulestop()
            found = commit_look(folder)
            if found:
                say_hooks_off()
                wait_for_yes(folder, "Commit", "This commit waits for the person's yes: %s" % " ".join(found),
                             git("write-tree")[1] + " ".join(found))
        elif name.startswith("reference-transaction") and sys.argv[1:2] == ["prepared"]:
            updates = [l.split() for l in sys.stdin.read().splitlines() if l.strip()]
            hits = [u for u in updates if len(u) >= 3 and u[2].startswith("refs/heads/") and ZERO not in u[:2] and u[0] != u[1]]
            if hits:
                wanted = main_refs(rulestop())
                hits = [u for u in hits if u[2] in wanted]
            if hits:
                say_hooks_off()
            for u in hits:
                if not is_merge(u[0], u[1], u[2]):
                    continue
                folder = rulestop()
                if switched_off(folder, "merge"):
                    continue
                tree = None
                if str(settings(folder).get("test_command") or "").strip():
                    tree = git("rev-parse", u[1] + "^{tree}")[1]
                if not fresh_line(folder, "merge", tree):
                    need = ("your tests have not passed on the code this merge would bring in" if tree
                            else "write down why first")
                    refuse(folder, "Merge", need + '. Git has already put the other branch\'s files in place: undo that with '
                           'git reset --merge, run %s merge "<what and why>"%s, and merge again.'
                           % (gate_words(folder), " on the branch you are merging" if tree else "") + OWN_NOTE)
                changed = loosened_tests(u[0], u[1])
                if changed:
                    wait_for_yes(folder, "Merge", "The commits being merged take out or change tests (%s), so this merge "
                                 "waits for the person's yes. Git has already put the files in place: undo that with git "
                                 "reset --merge." % ", ".join(changed[:5]), git("rev-parse", u[1] + "^{tree}")[1] + u[0])
    except SystemExit:
        raise
    except Exception as e:
        if name.startswith("pre-push"):
            refuse(folder, "Push", "the check itself failed (%s: %s); a push waits until it runs." % (type(e).__name__, e))
        sys.stderr.write("gate_check: %s: %s (passed)\n" % (type(e).__name__, e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
