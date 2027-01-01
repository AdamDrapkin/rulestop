"""Tests before a merge. With "test_command" set in enforcement.json:
  * a reason to merge is logged only after that command passes, and it records the exact code tested
    (git's id for the files of the commit);
  * a merge into the main branch (or one named main or master) goes through only when the code it would produce is that tested code.
That holds when the branch being merged already contains main, so the tests are run on that branch."""
import os, re, shutil, signal, subprocess, time

import lib, shell
from backstop import later

MAIN = ("main", "master")
# Flags that do not change which files the merge produces.
SAFE = {"--no-ff", "--ff", "--ff-only", "--squash", "--no-commit", "--no-edit", "--edit", "-e", "-q", "--quiet", "-v", "--verbose",
        "--stat", "--no-stat", "-n", "--log", "--no-log", "--signoff", "--no-signoff", "--progress", "--no-progress"}


_PLAIN = r"""(?:[ \t]+(?:--no-ff|--ff|--ff-only|--no-edit|-q|--quiet|--stat|--no-stat)|[ \t]+-m[ \t]+(?:"[^"$`\\\n]*"|'[^'\n]*'))*"""
# The one combined line that can be matched to a test run, as the whole command and nothing else.
ONE_LINE = later(r"[ \t]*git (?:switch|checkout)(?: -q| --quiet)? (?P<main>[A-Za-z0-9_][\w./-]*)[ \t]*&&[ \t]*git merge"
                      + _PLAIN + r"[ \t]+(?P<name>[A-Za-z0-9_][\w./-]*)" + _PLAIN + r"[ \t]*")


def one_line(main, branch):
    return "git switch %s && git merge %s" % (main, branch)


def switch_and_merge(cmd, cwd):
    """For exactly "switch to main && merge one branch": (main, branch, (tree, commit) or None, why it cannot
    be matched or None). None when the command is anything else; it is then judged like any other line."""
    m = ONE_LINE.fullmatch(cmd)
    if not m:
        return None
    main, name = m.group("main"), m.group("name")
    if main != main_branch(cwd) or name == main:
        return None

    def commit(ref):
        code, out = git(cwd, "rev-parse", "--verify", "-q", ref + "^{commit}")
        return "" if code else out
    head = commit("refs/heads/" + name)
    if not head or not commit("refs/heads/" + main) or commit(name) != head:      # a tag of the same name wins in git
        return None
    for ref in ("refs/heads/" + main, "refs/remotes/origin/" + main):
        if commit(ref) and git(cwd, "merge-base", "--is-ancestor", ref, head)[0]:
            return main, name, None, "%s has commits that %s does not: merge %s into it first, then test there" % (main, name, main)
    return main, name, (git(cwd, "rev-parse", head + "^{tree}")[1], head), None


def command():
    return str(lib.config().get("test_command") or "").strip()


def git(folder, *args):
    p = lib.git(folder, *args, timeout=5)
    return p.returncode, p.stdout.strip()


def has_branch(folder, name, remote=False):
    refs = ["refs/heads/" + name] + (["refs/remotes/origin/" + name] if remote else [])
    return any(not git(folder, "rev-parse", "--verify", "-q", r)[0] for r in refs)


def main_branch(folder):
    """The project's main branch, or None when it cannot be told: the "main_branch" setting if the branch
    exists, else what the remote calls its default, else main or master when it is the only one of main, master, develop and trunk here."""
    named = str(lib.config().get("main_branch") or "").strip()
    if named:
        return named if has_branch(folder, named, True) else None
    code, head = git(folder, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    if not code and head.startswith("refs/remotes/origin/"):
        return head[len("refs/remotes/origin/"):]
    found = [m for m in MAIN + ("develop", "trunk") if has_branch(folder, m)]
    return found[0] if len(found) == 1 and found[0] in MAIN else None


UNKNOWN = "I cannot tell which branch is your main one, so a test run cannot be matched to a merge into it"
NAME_IT = 'Ask the person to set "main_branch" in .rulestop/enforcement.json, in their own editor.'


def switches_to(folder, sub, rest, targets):
    """The branch "git switch" or "git checkout" moves to, or None when it only restores files."""
    if "--" in rest:
        return None
    for k, a in enumerate(rest[:-1]):
        if a in ("-b", "-B", "-c", "-C", "--orphan", "--create", "--force-create"):
            return rest[k + 1]
    names = [a for a in rest if a == "-" or not a.startswith("-")]
    if len(names) != 1:
        return None                      # more than one name: files taken from somewhere
    if sub == "switch" or names[0] == "-" or names[0] in targets or has_branch(folder, names[0]):
        return names[0]
    return "-" if {"-t", "--track"} & set(rest) else None


def changes(folder):
    """Uncommitted files, leaving out the rule files themselves."""
    p = lib.git(folder, "status", "--porcelain", "--", ".", ":(exclude,top).rulestop", ":(exclude,top)RULES.md",
                ":(exclude,top).claude/rules/rulestop-tickets.md", timeout=60)
    if p.returncode == lib.NOT_ASKED:
        raise RuntimeError(p.stderr)
    if p.returncode:
        raise RuntimeError("git status failed")
    return p.stdout.rstrip()


def needed_tree(cmd, cwd):
    """For a command that merges: (tree, None) when a logged reason must record that tested code,
    (None, None) when any logged reason will do, (None, (why, branch, main)) when no reason can cover it."""
    if not command():
        return None, None
    whole = switch_and_merge(cmd, cwd)
    if whole:
        main, name, tested, why = whole
        return tested, (why, name, main) if why else None
    try:
        found = [f for f in shell.commands(cmd, cwd) if f[0]]
    except ValueError:
        return None, ("the command cannot be read", "", main_branch(cwd))
    import ahead
    if ahead.puts_on_main(cmd, cwd):
        main = main_branch(cwd) or "main"
        return None, ("it puts other code on %s without the tests" % main, "", main)
    switched = None          # the branch an earlier part of the command changes to
    tested = None            # what the first merge into main would produce
    for index, (verb, args, targets, where, *_) in enumerate(found):
        if verb != "git":
            continue
        sub, rest = shell.git_parts(args)
        where = shell.git_where(args, where)
        merges = sub == "merge" or (sub == "pull" and shell.pulls_own(rest, where))
        jumps = shell.moves_main(sub, rest) or sub == "push"
        if sub not in ("switch", "checkout", "update-ref") and not merges and not jumps:
            continue
        main = main_branch(where)
        targets = set(MAIN) | ({main} if main else set())
        if sub in ("switch", "checkout"):
            switched = switches_to(where, sub, rest, targets) or switched
            continue
        if sub == "update-ref":
            if not main:
                return None, (UNKNOWN, "", None)
            if any((a[len("refs/heads/"):] if a.startswith("refs/heads/") else a) in targets for a in rest):
                return None, ("it moves %s directly, past the tests" % main, "", main)
        if jumps and not merges:
            # "git push origin feature:main" and the like put code on main that no test run was matched to
            branch = git(where, "symbolic-ref", "--short", "-q", "HEAD")[1]
            own = targets | ({"HEAD"} if branch in targets else set())
            specs = [a.lstrip("+").replace("refs/heads/", "").partition(":") for a in rest if ":" in a]
            if shell.moves_main(sub, rest) or (sub == "push" and any(d in targets and s not in own for s, _, d in specs)):
                return None, ("it puts another branch on %s without the tests" % (main or "your main branch"), "", main or "main")
            continue
        if not merges:
            continue
        if {"--abort", "--quit"} & set(rest):
            continue
        if not main:
            return None, (UNKNOWN, "", None)
        branch = git(where, "symbolic-ref", "--short", "-q", "HEAD")[1]
        into = branch if switched in (None, "-") else switched
        if switched != "-" and into and into not in targets:
            continue
        refs, odd, skip = [], [], False
        for a in rest:
            if skip:
                skip = False
            elif a in ("-m", "--message", "-F", "--file"):
                skip = True
            elif a.startswith("--message=") or (a.startswith("-m") and len(a) > 2) or a.startswith("-S"):
                pass
            elif a.startswith("-"):
                if a not in SAFE:
                    odd.append(a)
            else:
                refs.append(a)
        if sub == "pull":
            refs = [r for r in refs if r != shell.pulls_own(rest, where)]
        name = refs[0] if refs else ""
        if any(f[0] != "cd" for f in found[:index]):      # what comes after cannot change what is merged
            return None, ("a merge into %s has to be a command of its own, so that nothing changes between the tests and the merge" % main, name, main)
        if odd or len(refs) != 1:
            return None, ("only a plain merge of one branch can be matched to the tests", name, main)
        if git(where, "rev-parse", "--verify", "-q", name + "^{commit}")[0]:
            return None, ("git does not know %s" % name, name, main)
        if git(where, "merge-base", "--is-ancestor", "HEAD", name)[0]:
            return None, ("%s has commits that %s does not: merge %s into it first, then test there" % (main, name, main), name, main)
        code, tree = git(where, "rev-parse", name + "^{tree}")
        if code:
            return None, ("git does not know %s" % name, name, main)
        tested = tree
    return tested, None


def changes_nothing(cmd, cwd):
    """True when the command is one plain merge of something that is already in: nothing can change."""
    try:
        found = [f for f in shell.commands(cmd, cwd) if f[0]]
    except ValueError:
        return False
    if len(found) != 1 or found[0][0] != "git" or found[0][2]:
        return False
    args = found[0][1]
    if args[:1] != ["merge"]:
        return False
    names = [a for a in args[1:] if not a.startswith("-")]
    if len(names) != 1 or any(a.startswith("-") and a not in SAFE for a in args[1:]):
        return False
    return not git(cwd, "merge-base", "--is-ancestor", names[0], "HEAD")[0]


def behind(cwd):
    """The main branch's name, on a branch that does not yet contain it. A reason logged there records no
    test run, so it can never cover a merge into main; it lets main be brought into the branch first."""
    branch, main = git(cwd, "symbolic-ref", "--short", "-q", "HEAD")[1], main_branch(cwd)
    if not branch or not main or branch in MAIN + (main,) or not has_branch(cwd, main):
        return None
    return main if git(cwd, "merge-base", "--is-ancestor", main, "HEAD")[0] else None


# A name that is safe to put in a command a refusal names: no space, quote or shell sign.
PLAIN_NAME = later(r"[A-Za-z0-9_][\w./-]*")


def steps(cwd, main, branch, script):
    """The words that get a branch into main, each of which passes when run as written; None when
    the branch cannot be named safely."""
    def commit(ref):
        code, out = git(cwd, "rev-parse", "--verify", "-q", ref + "^{commit}")
        return "" if code else out
    if not main or branch == main or not PLAIN_NAME.fullmatch(branch or "") or not commit(branch):
        return None
    if commit("refs/heads/" + branch) == commit(branch):
        local, out = branch, ["git switch %s" % branch]
    else:                                   # from another computer, a tag or a commit: it needs a local branch
        base = re.sub(r"[^A-Za-z0-9_-]+", "-", branch).strip("-") or "incoming"
        local, k = base, 1
        while local in MAIN + (main,) or commit(local) or git(cwd, "for-each-ref", "refs/heads/" + local)[1]:
            k += 1
            local = "%s-%d" % (base, k)
        out = ["git switch -c %s %s" % (local, branch)]
    reason = 'bash "%s" merge "<what and why>"' % script
    for ref, name in (("refs/heads/" + main, main), ("refs/remotes/origin/" + main, "origin/" + main)):
        if commit(ref) and git(cwd, "merge-base", "--is-ancestor", ref, commit(branch))[0]:
            out += [reason, "git merge --no-edit %s" % name]
    out += [reason + " (it runs your tests)", "run this one line and nothing else: %s" % one_line(main, local)]
    return "Run " + ", then ".join(out)


def git_bash():
    """Git's own bash on Windows, where the plain name "bash" can start the Linux subsystem."""
    folder = os.path.dirname(shutil.which("git") or "")
    for _ in range(3):
        found = os.path.join(folder, "bin", "bash.exe")
        if os.path.isfile(found):
            return found
        folder = os.path.dirname(folder)
    return None


def launch(cmd, folder):
    keep = dict(cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if os.name == "nt":
        bash = git_bash()           # the shell Claude Code runs commands in; without it, the system's own
        return subprocess.Popen([bash, "-c", cmd] if bash else cmd, shell=not bash, **keep)
    return subprocess.Popen(cmd, shell=True, start_new_session=True, **keep)


def kill(p):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        os.killpg(p.pid, signal.SIGKILL)


def run_tests(cwd):
    """tested_tree(), with a git that may not be asked turned into its message."""
    try:
        return tested_tree(cwd)
    except RuntimeError as e:
        return None, str(e)


def tested_tree(cwd):
    """Runs the test command on the code checked out in cwd. Returns (tree, None) when it passed
    and nothing changed meanwhile, else (None, message)."""
    code, top = git(cwd, "rev-parse", "--show-toplevel")
    if code:
        return None, "this folder is not a git repository."
    main = main_branch(top)
    if not main:
        return None, UNKNOWN + ". " + NAME_IT
    current = git(top, "symbolic-ref", "--short", "-q", "HEAD")[1]
    if current in MAIN + (main,):
        return None, ("you are on %s. The tests have to run on the code you are bringing in: "
                      "switch to the branch you want to merge, run this again there, then switch back and merge." % current)
    before = git(top, "rev-parse", "HEAD", "HEAD^{tree}")[1].split()
    dirty = changes(top)
    if dirty and all(line.startswith("??") for line in dirty.split("\n")):
        return None, ("there are files here that are new and not in git, and they can change what the tests do:\n%s\n"
                      "Commit them, list them in .gitignore when a build or a deploy makes them, or move them out, "
                      "then run this again." % dirty[:600])
    if dirty:
        return None, "there are changes that are not committed, so the tests would not be testing what gets merged:\n%s\nCommit or remove them, then run this again." % dirty[:600]
    cmd, limit, start = command(), float(lib.config().get("test_seconds") or 600), time.time()
    if not lib.approved(cmd):
        return None, ("the test command `%s` is not approved on this computer, so it did not run. The person, if it is "
                      "theirs, runs in their own terminal, from the project folder: %s" % (cmd, lib.approve_line()))
    print("Running your tests: %s" % cmd, flush=True)
    p = launch(cmd, top)
    try:
        out, late = p.communicate(timeout=limit)[0], False
    except subprocess.TimeoutExpired:
        kill(p)
        out, late = p.communicate()[0], True
    took = time.time() - start
    tail = "\n".join(out.decode("utf-8", "replace").rstrip().split("\n")[-20:])
    why = None
    if late:
        why = "the tests did not finish within %d seconds." % limit
    elif p.returncode:
        why = "the tests failed (exit %d)." % p.returncode
    elif git(top, "rev-parse", "HEAD", "HEAD^{tree}")[1].split() != before or changes(top):
        why = "the tests passed but changed files or commits, so the result cannot be trusted."
    lib.log("tests", "failed" if why else "passed", "%s | %.1f s | commit %s" % (cmd, took, before[0][:12]))
    if why:
        return None, why + ("\nThe last lines of the output:\n" + tail if tail else "")
    print("Tests passed in %.1f seconds, on commit %s." % (took, before[0][:12]))
    return before[1], None
# rulestop: whole
