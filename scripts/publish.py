#!/usr/bin/env python3
"""Takes the work out of a locked copy (lock.py). The person runs it, outside the lock, at a terminal.

  publish.py <locked copy> [--branch NAME] [--remote origin]

Nothing the copy holds is run: its hooks and git settings are never read, only its commits are copied out. It shows
them, points out changes to rules, checks, hooks and workflows, and keys, and puts them on a new branch of the real
project after a typed yes. It pushes that branch only after a second yes. The project's tests are NOT run: they are
the tool's code, and running them here would run it outside the lock."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "githooks"))
import gate_check  # noqa: E402

LOOSE = re.compile(r"^[0-9a-f]{2}/[0-9a-f]{38}([0-9a-f]{24})?$")
PACK = re.compile(r"^pack/pack-[0-9a-f]+\.(pack|idx)$")
SHA = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")
NOTED = (("Rules", re.compile(r"(^|/)(RULES|AGENTS|CLAUDE)\.md$")),
         ("Checks", re.compile(r"(^|/)\.rulestop/")),
         ("Workflow", re.compile(r"(^|/)\.github/")),
         ("Hooks or tool settings", re.compile(
             r"(^|/)(\.(claude|codex|gemini|cursor|grok|agents|githooks|husky|vscode)/"
             r"|\.(pre-commit-config\.yaml|gitattributes|gitmodules|mcp\.json)$)")))


class Stop(Exception):
    pass


def clean(text):
    """Without anything that steers a terminal or turns the reading order around."""
    return "".join(c if c in "\n\t" or unicodedata.category(c)[0] != "C" else "?" for c in text)


def say(text=""):
    print(clean(text))


def git(folder, *args, check=True):
    r = subprocess.run(["git", "-C", folder] + list(args), capture_output=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise Stop("git %s did not work: %s" % (args[0], r.stderr.strip()))
    return r.stdout if check else r


def plain(top, name):
    """The bytes of top/name, or None when it is not there. A link anywhere on the way is refused."""
    path = top
    for part in name.split("/"):
        path = os.path.join(path, part)
        if os.path.islink(path):
            raise Stop("%s is a link. Nothing was taken." % path)
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        return f.read()


def tip_of(copy):
    """The commit the copy stands on, read from its files as text."""
    head = (plain(copy, ".git/HEAD") or b"").decode("utf-8", "replace").strip()
    if head.startswith("ref: "):
        ref = head[5:]
        if not ref.startswith("refs/heads/") or subprocess.run(["git", "check-ref-format", ref]).returncode:
            raise Stop("The copy's HEAD names no branch.")
        head = (plain(copy, ".git/" + ref) or b"").decode("utf-8", "replace").strip()
        if not head:
            for line in (plain(copy, ".git/packed-refs") or b"").decode("utf-8", "replace").splitlines():
                if line.endswith(" " + ref):
                    head = line.split(" ")[0]
    if not SHA.match(head):
        raise Stop("The copy's HEAD names no commit.")
    return head


def copy_objects(copy, into):
    """Only loose objects and packs, only plain files: no hook, no setting and no borrowed store comes with them."""
    for name in (".git", ".git/objects"):
        path = os.path.join(copy, *name.split("/"))
        if os.path.islink(path) or not os.path.isdir(path):
            raise Stop("%s is a link or no folder. Nothing was taken." % path)
    store = os.path.join(copy, ".git", "objects")
    for folder, folders, files in os.walk(store):
        for name in folders + files:
            path = os.path.join(folder, name)
            if os.path.islink(path):
                raise Stop("%s is a link. Nothing was taken." % path)
        for name in files:
            path = os.path.join(folder, name)
            inside = os.path.relpath(path, store).replace(os.sep, "/")
            if (LOOSE.match(inside) or PACK.match(inside)) and os.path.isfile(path):
                target = os.path.join(into, "objects", *inside.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copyfile(path, target)


def fetch(project, copy, run):
    """The copy's commit, now among the project's objects, by way of a bare repository that is wholly ours.
    No ref of the project moves here."""
    tip = tip_of(copy)
    with tempfile.TemporaryDirectory(dir=run) as box:
        empty, bare = os.path.join(box, "empty"), os.path.join(box, "bare.git")
        os.makedirs(empty)
        made = ["git", "init", "-q", "--bare", "--template=" + empty]
        if len(tip) == 64:
            made.append("--object-format=sha256")
        subprocess.run(made + [bare], check=True, capture_output=True)
        copy_objects(copy, bare)
        git(bare, "update-ref", "refs/heads/from-copy", tip)
        git(project, "-c", "transfer.fsckObjects=true", "-c", "fetch.fsckObjects=true",
            "fetch", "-q", "--no-tags", "--no-recurse-submodules", bare, "refs/heads/from-copy")
    return tip


def changes(project, commit):
    """[(new mode, how, path)] of one commit, a merge against each of its parents."""
    words = git(project, "diff-tree", "-r", "-z", "--raw", "--no-renames", "--no-commit-id", "--root", "-m", commit).split("\0")
    return [(meta.split()[1], meta.split()[4], path) for meta, path in zip(words[::2], words[1::2])]


def blob(project, spec):
    r = subprocess.run(["git", "-C", project, "cat-file", "blob", spec], capture_output=True)
    return b"" if r.returncode else r.stdout


def look(project, base, tip, commits):
    """Shows the work and returns what the person should look at, one line each."""
    found, noted = [], {}
    for commit in commits:
        say(git(project, "log", "-1", "--format=%h  %an <%ae>%n    %s", commit).rstrip("\n"))
        for mode, how, path in changes(project, commit):
            say("      %s  %s" % (how, path.replace("\n", "?")))
            for kind, pattern in NOTED:
                if pattern.search(path):
                    noted.setdefault((kind, path), True)
            if mode in ("120000", "160000") and how != "D":
                found.append("A %s is added or changed: %s" % ("link" if mode == "120000" else "submodule", path))
            name = path.rsplit("/", 1)[-1]
            env = gate_check.ENV_NAME.match(name)
            if how != "D" and (env or gate_check.KEY_NAME.match(name) or gate_check.KEY_MAYBE.match(name)):
                now, was = blob(project, "%s:%s" % (commit, path)), blob(project, "%s^:%s" % (commit, path))
                whole = gate_check.KEY_NAME.match(name) or (env and not gate_check.SAMPLE.search(name))
                if how == "A" and whole or len(gate_check.KEY_TEXT.findall(now)) > len(gate_check.KEY_TEXT.findall(was)):
                    found.append("It adds a key, or a file that holds secrets, in commit %s: %s" % (commit[:8], path))
    was = gate_check.rows(blob(project, base + ":RULES.md"))
    now = gate_check.rows(blob(project, tip + ":RULES.md"))
    lost = [i for i in was if now.get(i) != was[i]]
    if lost:
        found.insert(0, "It takes out or changes the rule %s in RULES.md." % ", ".join(lost[:10]))
    here = os.getcwd()
    try:
        os.chdir(project)
        weaker = gate_check.loosened_tests(base, tip)
    finally:
        os.chdir(here)
    if weaker:
        found.append("It takes checks out of the tests: %s" % ", ".join(weaker))
    found += ["%s changed: %s" % key for key in noted]
    if noted:
        say("\nThe changes to rules, checks, hooks and workflows:")
        say(git(project, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", base, tip, "--",
                *sorted({":(literal)" + path for _, path in noted})))
    return found


def publish(options, ask):
    copy = os.path.realpath(options.copy)
    run = copy[:-len(".locked")] + ".lock-run"
    try:
        with open(os.path.join(run, "lock.json"), encoding="utf-8") as f:
            record = json.load(f)
        assert copy.endswith(".locked") and record["clone"] == copy and not os.path.islink(options.copy.rstrip(os.sep))
        project, base = record["project"], record["base"]
    except (OSError, ValueError, KeyError, AssertionError):
        raise Stop("%s is no copy made by lock.py." % options.copy)
    branch = options.branch or time.strftime("lock/%Y%m%d-%H%M%S")
    ref = "refs/heads/" + branch
    if branch in ("main", "master") or branch.startswith("-") or git(project, "check-ref-format", ref, check=False).returncode \
            or not git(project, "rev-parse", "-q", "--verify", ref, check=False).returncode:
        raise Stop("The work goes onto a new branch: %s is main, is there already, or is no branch name." % branch)
    tip = fetch(project, copy, run)
    commits = git(project, "rev-list", "--reverse", tip, "--not", "--all").split()
    if not commits:
        say("Nothing to publish: the project has every commit of the copy already. Commit inside the copy first.")
        return 0
    common = git(project, "merge-base", "HEAD", tip, check=False)
    base = common.stdout.strip() if not common.returncode else base
    say("The work in the copy, %d commit(s), for %s:\n" % (len(commits), project))
    found = look(project, base, tip, commits)
    say("\nLook at these:" if found else "\nNo change to rules, checks, hooks or workflows, and no key, was seen.")
    for line in found:
        say("  - " + line)
    say("The project's tests were not run: that would run the tool's code outside the lock.")
    if str(ask(clean("\nType yes to put these on the new branch %s: " % branch))).strip().lower() != "yes":
        say("Nothing was changed.")
        return 1
    git(project, "update-ref", ref, tip, "0" * len(tip))
    say("The branch %s is in the project. Your own branch and files are as they were." % branch)

    address = git(project, "remote", "get-url", "--push", "--all", options.remote, check=False)
    if address.returncode:
        say("There is no remote named %s: nothing was pushed." % options.remote)
        return 0
    if str(ask(clean("Type yes to push %s to %s: " % (branch, address.stdout.strip())))).strip().lower() != "yes":
        say("Not pushed.")
        return 0
    if os.path.isfile(os.path.join(project, ".rulestop", "enforcement.json")):       # the reason the push check asks for
        subprocess.run([sys.executable, "-BEsS", os.path.join(HERE, "gate.py"), "push", "work from the locked copy, branch "
                        + branch], cwd=project, env=dict(os.environ, CLAUDE_PROJECT_DIR=project))
    if subprocess.run(["git", "-C", project, "push", options.remote, ref + ":" + ref]).returncode:
        say("The push did not go through. The branch stays in the project. To push it later, in the project: "
            "git push %s %s:%s" % (options.remote, ref, ref))
        return 1
    say("Pushed.")
    return 0


def at_terminal():
    return sys.stdin.isatty() and sys.stdout.isatty() and not os.environ.get("CLAUDECODE")


def main(argv, ask=input, terminal=at_terminal):
    parser = argparse.ArgumentParser(prog="publish.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("copy", help="the folder lock.py made, its name ends with .locked")
    parser.add_argument("--branch", help="the new branch (default: lock/ and the date and time)")
    parser.add_argument("--remote", default="origin", help="where the second yes pushes to (default: origin)")
    options = parser.parse_args(argv)
    if not terminal():
        print("Nothing was done: run this yourself, in your own terminal. Its yes cannot come from a tool or a script.")
        return 2
    try:
        return publish(options, ask)
    except Stop as e:
        say(str(e))
        return 2
    except (EOFError, KeyboardInterrupt):
        say("\nStopped.")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
