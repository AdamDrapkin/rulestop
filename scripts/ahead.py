"""What is looked at before an action beyond the words of the command itself."""
import json, os, re, shlex

import beside, lib, merge, packs, shell
from backstop import later

# ---------- a delete on another computer: its path says nothing here, so the person is asked ----------
CLOUD = {"aws": r"(rm|rb|delete(-.*)?|terminate(-.*)?)", "gsutil": r"(rm|rb)", "gcloud": r"delete", "az": r"(delete|purge)",
         "kubectl": r"delete", "rclone": r"(delete|deletefile|purge|rmdir)", "heroku": r".*:destroy", "gh": r"delete",
         "supabase": r"delete", "wrangler": r"delete"}
SSH_VALUES = "-b -c -D -E -e -F -I -i -J -L -l -m -O -o -p -Q -R -S -W -w".split()
EXEC_VALUES = ("-u", "--user", "-w", "--workdir", "-e", "--env", "--env-file", "-n", "--namespace", "--context", "--container")


def after_options(args, values):
    k = 0
    while k < len(args) and args[k].startswith("-"):
        k += 2 if args[k] in values else 1
    return args[k:]


FAR_SHELL = later(r"(sudo\s+)?(ba|z|da)?sh(\s+-[a-z]+)*(\s+--(\s+[^\s;&|<>]+)*)?")
# "< file", not "<<" or "<("
FED_FILE = later(r"""(?<![<>&])<(?![<(&>=])\s*("[^"]+"|'[^']+'|[^\s;&|<>()]+)""")


def far_command(verb, args):
    """The command line this would run on another computer or in a container, or ""."""
    if verb == "ssh":
        rest = after_options(args, SSH_VALUES)[1:]
        return " ".join(rest[1:] if rest[:1] == ["--"] else rest)
    if verb == "kubectl" and "exec" in args and "--" in args:
        return " ".join(shlex.quote(a) for a in args[args.index("--") + 1:])
    if verb in ("docker", "podman", "docker-compose", "kubectl") and "exec" in args:
        rest = after_options(args[args.index("exec") + 1:], EXEC_VALUES)
        return " ".join(shlex.quote(a) for a in rest[1:])
    return ""


def fed_file(path, where):
    """The words of a file that is handed to another computer, or "" where it cannot be read."""
    full = shell.abspath(path, where)
    try:
        return lib.read(full) if os.path.isfile(full) and os.path.getsize(full) < 200000 else ""
    except (OSError, ValueError):
        return ""


# ---------- what destroys data or stops everything, asked about first ----------
SQL_CLIENTS = ("psql", "mysql", "mariadb", "sqlite3", "duckdb", "cockroach", "clickhouse-client", "sqlcmd")
SQL_DROP = later(r"(?i)\b(drop\s+(database|schema|table)|truncate\s+(table\s+)?[\w\"`.]+)")
SQL_DELETE = later(r"(?i)\bdelete\s+from\b[^;]*")
EVERYTHING = ("node", "python", "python3", "java", "ruby", "bash", "sh", "zsh", ".", ".*")


def all_rows(text):
    return bool(SQL_DROP.search(text)) or any(not re.search(r"(?i)\bwhere\b", m) for m in SQL_DELETE.findall(text))


def destroys(verb, args, text):
    """True when this takes away a database, a volume, a cloud resource, the scheduled jobs or every process.
    "text" is what a pipe or a here-document hands it."""
    if verb in ("npx", "bunx", "pnpm", "yarn"):
        k = next((k for k, a in enumerate(args) if not a.startswith("-") and a not in ("exec", "dlx")), None)
        if k is None:
            return False
        verb, args = re.sub(r"(?<=.)@[^@/]*$", "", args[k]), args[k + 1:]
    if {"--help", "-h", "--dry-run", "--version"} & set(args) and verb not in ("redis-cli", "psql", "mysql", "mariadb"):
        return False
    words = [a for a in args if not a.startswith("-")]
    flags = [a for a in args if a.startswith("-")]
    every = " ".join(args) + "\n" + text
    if verb in ("terraform", "tofu", "pulumi", "terragrunt"):
        return "destroy" in words or words[:1] == ["apply"] and "-destroy" in flags
    if verb in SQL_CLIENTS:
        return all_rows(every)
    if verb in ("mongosh", "mongo"):
        return bool(re.search(r"dropDatabase|\.drop\(|deleteMany\(\s*\{\s*\}", every))
    if verb == "redis-cli":
        return any(a.lower() in ("flushall", "flushdb") for a in args)
    if verb == "dropdb" or verb == "mysqladmin" and "drop" in words:
        return True
    if verb == "prisma":
        return words[:2] == ["migrate", "reset"] or words[:2] == ["db", "push"] and bool(
            {"--force-reset", "--accept-data-loss"} & set(flags))
    if verb == "drizzle-kit":
        return words[:1] == ["drop"] or words[:1] == ["push"] and "--force" in flags
    if verb == "supabase":
        return words[:2] == ["db", "reset"] and any(a == "--linked" or a.startswith("--db-url") for a in flags)
    if verb in ("rails", "rake"):
        return any(a.split("[")[0] in ("db:drop", "db:reset", "db:purge", "db:drop:all") for a in words)
    if verb.startswith("python") or verb == "manage.py":
        named = ([verb] if verb == "manage.py" else []) + words
        return any(a.endswith("manage.py") for a in named) and bool({"flush", "reset_db"} & set(named))
    if verb in ("docker", "podman", "docker-compose"):
        volumes = any(a == "--volumes" or re.match(r"-[A-Za-z]*v", a) for a in flags)
        if "down" in words and (verb == "docker-compose" or "compose" in words):
            return volumes
        return words[:2] in (["volume", "rm"], ["volume", "prune"]) or words[:2] == ["system", "prune"] and "--volumes" in flags
    if verb == "firebase":
        return any(a.startswith("firestore:delete") or a.startswith("database:remove") for a in words)
    if verb == "wrangler":
        return "delete" in words or words[:2] == ["d1", "execute"] and all_rows(every)
    if verb == "curl":
        address = " ".join(words)
        local = re.search(r"//(localhost|127\.0\.0\.1|\[::1\]|0\.0\.0\.0|[\w-]+\.(test|localhost))(?=[:/]|$)", address)
        method = (shell.flag_values(args, "X", "--request") or [""])[0].upper()
        return not local and (method == "DELETE" or bool(re.search(r"mutation\b[^\n]*?\w*(?:[Dd]elete|[Dd]estroy)\w*\s*[({]", every)))
    if verb == "crontab":
        return "-r" in args
    if verb == "kill":
        return any(a == "-1" and (k or "--" in args) for k, a in enumerate(args))
    if verb in ("pkill", "killall"):
        hard = {"-9", "-KILL", "-SIGKILL"} & set(args)
        return "-u" in args or bool(hard) and any(os.path.basename(a) in EVERYTHING for a in words)
    return False


PATH_KEY = later(r"(?i)path|^files?$|source|folder|dir(ectory)?$")


def deletes(line, cwd):
    try:
        found = list(shell.commands(line, cwd))
    except ValueError:
        return bool(re.search(r"\b(rm|rmdir|unlink|shred)\s", line))
    for verb, args, *_ in found:
        if verb in shell.REMOVERS or (verb == "find" and "-delete" in args) or (
                verb == "git" and shell.git_parts(args)[0] == "clean"):
            return True
    return False


REMOTE = r"(rsync://|([\w.-]+@)?[\w.-]{2,}::?)"


def mirrors_away(verb, args, here):
    """True when this makes a place on another computer or in a store the same as this one, deleting the rest, or
    hands lftp an order that deletes."""
    words = [a for a in args if not a.startswith("-")]
    if {"--dry-run", "--dryrun", "--help"} & set(args):
        return False
    if verb == "rsync":
        return len(words) > 1 and any(a.startswith("--del") for a in args) and bool(re.match(REMOTE, words[-1])) \
            and not any(re.match(r"-[A-Za-z]*n", a) for a in args)
    store = [w for w in words if re.match(r"(s3|gs)://", w)]
    if verb == "aws":
        at = next((k for k in range(len(args) - 1) if args[k:k + 2] == ["s3", "sync"]), None)
        ends = [a for a in args[at + 2:] if not a.startswith("-")] if at is not None else []
        return "--delete" in args and len(ends) > 1 and ends[1].startswith("s3://")
    if verb == "gsutil":
        return "rsync" in args and "-d" in args and bool(store) and words[-1] == store[-1]
    if verb == "gcloud":
        return "rsync" in args and "--delete-unmatched-destination-objects" in args and bool(store) and words[-1] == store[-1]
    if verb == "lftp":
        orders = "\n".join([args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-e", "-c")] + [here or ""])
        return bool(re.search(r"(?:^|[;&\n]\s*)(?:m?rm|rmdir|glob\s+(?:-\S+\s+)*rm)\b|\bmirror\b[^;\n]*--delete", orders))
    return False


def far_delete(d, ti, tool):
    """What would be deleted somewhere this computer cannot look, or ""."""
    if tool.startswith("mcp__"):
        if beside.sort(tool) != "deletes":
            return ""
        # a path is judged by the path checks; a thing named only by an id lives in a service, out of sight
        for key, v in shell.strings(ti):
            if PATH_KEY.search(str(key)) or (0 < len(v) < 500 and "\n" not in v and os.path.lexists(shell.abspath(v, d["cwd"]))):
                return ""
        return tool.split("__")[-1]
    if tool != "Bash":
        return ""
    cmd = str(ti.get("command") or "")
    try:
        found = list(shell.commands(cmd, d["cwd"]))
    except ValueError:
        return ""
    said = ""                                    # what an echo, printf or cat hands on through a pipe
    inputs = [w.strip("\"'") for w in FED_FILE.findall(cmd)]
    for verb, args, targets, where, here, *_ in found:
        line, computer = "", ""
        if verb == "ssh":
            fed = [a for a in args if a in inputs]           # "< file" arrives as a plain word
            args = [a for a in args if a not in fed]
            here = "\n".join(filter(None, [here] + [fed_file(a, where or d["cwd"]) for a in fed]))
        line = far_command(verb, args)
        if verb == "ssh":
            rest = after_options(args, SSH_VALUES)
            computer = rest[0].rsplit("@", 1)[-1] if rest else ""
            # with no command, or a bare shell, the other computer runs what it is fed
            if not line or FAR_SHELL.fullmatch(line):
                line = "\n".join(filter(None, [here, said]))
        said = " ".join(args) if verb == "echo" else ""
        if verb == "printf" and args:                    # its "\n" ends a line, and "%s" takes the words after it
            words = args[1:] if "%" in args[0] and len(args) > 1 else args
            said = "\n".join(words).replace("\\n", "\n")
        elif verb == "cat" and "|" in cmd:
            said = "\n".join(filter(None, [here] + [fed_file(a, where or d["cwd"]) for a in args if not a.startswith("-")]))
        cloud = verb in CLOUD and any(re.fullmatch(CLOUD[verb], a) for a in args) and not {"--dry-run", "--help", "-h"} & set(args)
        if cloud or (line and deletes(line, d["cwd"])) or shell.api_kind(verb, args) == "delete" \
                or mirrors_away(verb, args, here):
            words = " ".join([verb] + args)
            return ("on the computer %s: %s" % (computer, words) if computer else words)[:120]
    return ""


# the folders whose files a computer runs by itself later
JOB_FOLDERS = later(r"(^|/)(Library/Launch(Agents|Daemons)|\.config/systemd|etc/systemd|etc/cron[^/]*|etc/periodic|"
                         r"var/spool/cron|var/at|\.husky|\.githooks)(/|$)")
JOB_WRITERS = ("cp", "mv", "ln", "install", "rsync", "tee", "ditto", "touch", "sed", "dd", "curl", "wget")


def makes_job(verb, args, here):
    """True when this command itself sets up something to run later. Looking at the jobs does not."""
    words = [a for a in args if not a.startswith(("-", "/"))]
    if {"--help", "-h", "--version"} & set(args):
        return False
    if verb == "launchctl":
        return words[:1] != [] and words[0] in ("load", "bootstrap", "submit", "enable", "kickstart", "start")
    if verb == "crontab":                                  # "-r" takes all away, and is asked about as that
        return "-l" not in args and "-r" not in args
    if verb in ("at", "batch"):
        return not {"-l", "-c", "-d", "-r"} & set(args) and bool(args or here)
    if verb == "schtasks":
        return any(a.lower() in ("/create", "/change", "/run", "-create") for a in args)
    if verb == "systemd-run":
        return True
    if verb == "systemctl":
        return words[:1] in (["enable"], ["start"], ["reenable"], ["link"]) and any(w.endswith(".timer") for w in words[1:])
    return False


def scheduled(d, ti, tool):
    """The job an action sets up to run later, or ""."""
    def in_jobs(path):
        return bool(JOB_FOLDERS.search(shell.abspath(path, d["cwd"]).replace("\\", "/")))
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = str(ti.get("file_path") or ti.get("notebook_path") or "")
        return path if path and in_jobs(path) else ""
    if tool != "Bash":
        return ""
    try:
        found = list(shell.commands(str(ti.get("command") or ""), d["cwd"]))
    except ValueError:
        return ""
    for verb, args, targets, where, here, *_ in found:
        line = " ".join([verb] + [a for a in args if not isinstance(a, shell.Script)])[:120]
        if makes_job(verb, args, here):
            return line
        named = [t for t, _ in targets]
        if verb in JOB_WRITERS:
            named += [a.split("=", 1)[-1] for a in (args[-1:] if verb in ("cp", "mv", "ln", "install", "rsync", "ditto")
                                                    else args)]
        script = next((a for a in args if isinstance(a, shell.Script)), None)
        if script and (shell.CODE_WRITES.search(script) or shell.OPENS_TO_WRITE.search(script)):
            named += [w for w in re.findall(r"""["'`]([^"'`\n]+)["'`]""", shell.uncommented(script, script.kind)[0])]
        hit = next((n for n in named if JOB_FOLDERS.search(shell.abspath(shell.drive(n), where).replace("\\", "/"))), None)
        if hit:
            return "%s %s" % (verb.rstrip("0123456789."), hit[:100])
    return ""


def live_rows(text):
    """{id: the cells} of the rows that are not inside a comment."""
    text = re.sub(r"(?s)<!--.*?(?:-->|\Z)", "", text)
    out = {}
    for line in text.split("\n"):
        m = lib.ROW.match(line)
        if m:
            out[m.group(1)] = [" ".join(c.split()) for c in line.strip().strip("|").split("|")]
    return out


RETIRED = later(r"(?i)\b(superseded|retired|reversed|cancelled|revoked|void|obsolete|no longer)\b")


def rules_changed(d, ti, tool):
    """The rules an edit of RULES.md rewords, hides or retires. Adding one, or a note on it, does not count."""
    path = os.path.join(lib.project(), "RULES.md")
    if tool not in ("Write", "Edit", "MultiEdit") or shell.abspath(ti.get("file_path") or "", d["cwd"]) != path:
        return []
    old = new = lib.read(path)
    if tool == "Write":
        new = str(ti.get("content") or "")
    else:
        for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
            o, n = e.get("old_string") or "", e.get("new_string") or ""
            new = new.replace(o, n, -1 if e.get("replace_all") else 1) if o else new + n
    now, out = live_rows(new), []
    for rid, was in live_rows(old).items():
        cells = now.get(rid)
        if cells is None or cells[1:2] != was[1:2] or len(RETIRED.findall("|".join(cells))) > len(RETIRED.findall("|".join(was))):
            out.append(rid)
    return out


# orders kept in a file: psql -f, "mysql shop < file", ".read file" and the like
FILE_FLAGS = {"psql": ("-f", "--file"), "cockroach": ("-f", "--file"), "duckdb": ("-f", "-init"), "sqlite3": ("-init",),
              "sqlcmd": ("-i",), "clickhouse-client": ("--queries-file",)}
SOURCED = later(r"(?i)(?:^|;|\n)\s*(?:source\s+|\\\.\s*|\\ir?\s+|\.read\s+)['\"]?([^\s'\";]+)")
FROM_FILE = later(r"""(?<!<)<(?![<(&])\s*(?:"([^"]*)"|'([^']*)'|([^\s;&|<>()"']+))""")
TAKES_VALUE = ("-c", "--command", "-e", "--execute", "-U", "--username", "-u", "--user", "-o", "--output", "-v",
               "--set", "--variable", "-P", "-S", "-F", "-R", "-T", "-L", "--log-file", "--port", "--password")
NAMES_ONE = ("-d", "--dbname", "-D", "--database", "-h", "--host", "--url")
ORDERS_LIMIT = 5000000


def names_database(verb, args, files):
    if any(a.split("=")[0] in NAMES_ONE or a[:2] in ("-d", "-D", "-h") and len(a) > 2 and not a.startswith("--")
           for a in args):
        return True
    taken = TAKES_VALUE + FILE_FLAGS.get(verb, ()) + (("-p",) if verb not in ("mysql", "mariadb") else ())
    return any(a not in files and a != ":memory:" and not a.startswith(("-", ".", "\\")) and not (k and args[k - 1] in taken)
               and not SOURCED.search(a) for k, a in enumerate(args))


def orders(cmd, cwd):
    """(command, file, its text or None when it cannot be read, whether a database is named) for each file of
    database orders a line hands to a database program."""
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return
    from_file = {m.group(1) or m.group(2) or m.group(3) for m in FROM_FILE.finditer(cmd)}
    piped = []
    for verb, args, targets, where, here, *_ in found:
        if verb in SQL_CLIENTS:
            flags = FILE_FLAGS.get(verb, ())
            files = [a for a in args if a in from_file] + piped
            for k, a in enumerate(args):
                if a in flags:
                    files += args[k + 1:k + 2]
                for f in flags:
                    if a.startswith(f + "=") and f.startswith("--") or len(f) == 2 and a.startswith(f) and len(a) > 2:
                        files.append(a[len(f):].lstrip("="))
            for text in args + [here]:
                files += SOURCED.findall(text)
            for name in dict.fromkeys(files):
                path = shell.abspath(os.path.expanduser(name), where)
                body = None
                if "$" not in name and os.path.isfile(path) and os.path.getsize(path) <= ORDERS_LIMIT:
                    body = lib.read(path)
                    body = None if "\0" in body else body
                yield " ".join([verb] + args), name, body, names_database(verb, args, files)
        piped = [a for a in args if not a.startswith("-")] if verb == "cat" else []


def unread_orders(d, ti, tool):
    """The command whose file of orders cannot be read while it names a database, or ""."""
    if tool != "Bash":
        return ""
    for line, _, body, named_one in orders(str(ti.get("command") or ""), d["cwd"]):
        if body is None and named_one:
            return line[:120]
    return ""


def destroyed(d, ti, tool):
    """The part of a command that destroys data or stops everything, or ""."""
    if tool != "Bash":
        return ""
    try:
        found = list(shell.commands(str(ti.get("command") or ""), d["cwd"]))
    except ValueError:
        return ""
    before = ""
    for verb, args, targets, where, here, *_ in found:
        if destroys(verb, args, "\n".join([here, before])):
            return " ".join([verb] + args)[:120]
        before = " ".join(args) if verb in ("echo", "printf") else ""
    for line, name, body, _ in orders(str(ti.get("command") or ""), d["cwd"]):
        if body and all_rows(body):
            return ("%s, with the orders in %s" % (line[:100], name[-60:]))
    return ""


# ---------- reset, cherry-pick, rebase and am that put code on main ----------
def puts_on_main(cmd, cwd):
    """One entry, "merge", for each such part of a command."""
    try:
        found = [f for f in shell.commands(cmd, cwd) if f[0] == "git"]
    except ValueError:
        return []
    switched, out = None, []
    for _, args, _, where, *_ in found:
        sub, rest = shell.git_parts(args)
        where = shell.git_where(args, where)
        if sub in ("switch", "checkout"):
            switched = merge.switches_to(where, sub, rest, set(shell.MAINS)) or switched
            continue
        if sub not in ("reset", "cherry-pick", "rebase", "am") or {"--abort", "--quit", "--skip", "--help", "-h"} & set(rest):
            continue
        main = merge.main_branch(where)
        if not main:
            continue
        names = [a for k, a in enumerate(rest) if not a.startswith("-") and not (k and rest[k - 1] == "--onto")]
        into = merge.git(where, "symbolic-ref", "--short", "-q", "HEAD")[1] if switched in (None, "-") else switched
        if sub == "rebase" and len(names) > 1:
            into = names[1]
        if into != main:
            continue
        if sub in ("cherry-pick", "am") or "--onto" in rest:
            out.append("merge")
        elif names and "--" not in rest and brings_new(where, names[0], main):
            out.append("merge")
    return out


def brings_new(where, ref, main):
    """True when the ref holds commits that neither the main branch nor its remote copy has."""
    if merge.git(where, "rev-parse", "--verify", "-q", ref + "^{commit}")[0]:
        return False                  # a file name, or nothing git knows: the command does not move main to it
    return all(merge.git(where, "merge-base", "--is-ancestor", ref, m)[0]
               for m in ("refs/heads/" + main, "refs/remotes/origin/" + main))


# ---------- a pull request merge: the logged test pass of that exact code ----------
GH_VALUES = ("-b", "--body", "-F", "--body-file", "-t", "--subject", "-A", "--author-email", "--match-head-commit")
HEAD_KEYS = ("head", "branch", "source", "source_branch", "sourcebranch", "head_branch", "sha", "expected_head_sha", "expectedheadsha")
BY_BRANCH = ('Switch to the branch of the pull request, run bash "%s" merge "<what and why>" (it runs the tests), '
             "then run gh pr merge <branch>.")


def merge_heads(d, ti, tool):
    """[(folder, what names the code, or None when nothing here does)] for each pull request merge."""
    if tool.startswith("mcp__"):
        if "merge" not in beside.gated(tool):
            return []
        named = [v for k, v in shell.strings(ti) if str(k).lower() in HEAD_KEYS and v]
        return [(d["cwd"], named[0] if named else None)]
    if tool != "Bash":
        return []
    try:
        found = list(shell.commands(str(ti.get("command") or ""), d["cwd"]))
    except ValueError:
        return []
    out = []
    for verb, args, _, where, *_ in found:
        if shell.api_kind(verb, args) == "merge":
            out.append((where, None))           # an address names no code a test run could be matched to
        if verb != "gh" or args[:2] != ["pr", "merge"] or {"--help", "-h", "--disable-auto"} & set(args):
            continue
        names, skip = [], False
        for a in args[2:]:
            if not skip and not a.startswith("-"):
                names.append(a)
            skip = a in GH_VALUES
        elsewhere = any(a in ("-R", "--repo") or a.startswith("--repo=") for a in args)
        out.append((where, None if elsewhere else names[0] if names else "HEAD"))
    return out


def head_tree(folder, name):
    """(tree, None) of the code a merge of this name brings in, else (None, why it cannot be matched)."""
    if name is None or re.fullmatch(r"#?\d+", name) or "://" in name:
        return None, "it does not name the code, so no test run can be matched to it"
    code, head = merge.git(folder, "rev-parse", "--verify", "-q", name + "^{commit}")
    if code:
        return None, "git here does not know %s, so no test run can be matched to it" % name[:60]
    branch = merge.git(folder, "symbolic-ref", "--short", "-q", "HEAD")[1] if name == "HEAD" else name
    code, remote = merge.git(folder, "rev-parse", "--verify", "-q", "refs/remotes/origin/%s^{commit}" % branch)
    if not code and remote != head:
        return None, "what the remote holds of %s is not the code here, so your tests have not passed on it" % branch
    return merge.git(folder, "rev-parse", head + "^{tree}")[1], None


def tests_wanted():
    return bool(merge.command()) and "merge" in lib.config().get("gate", ["merge", "push", "deploy"])


def untested(d, ti, tool, take_lines):
    """(why, what to do) when a pull request merge has no test pass for its code, else None."""
    if not tests_wanted():
        return None
    script = os.path.join(lib.PLUGIN, "scripts", "gate.sh").replace("\\", "/")
    for folder, name in merge_heads(d, ti, tool):
        tree, why = head_tree(folder, name)
        if tree and take_lines([("merge", tree)], False):
            why = "your tests have not passed on the code this merge would bring in"
        if why:
            return why + ".", BY_BRANCH % script
    return None


def used_up(d, ti, tool, take_lines):
    """One test pass covers one merge."""
    if tests_wanted():
        for folder, name in merge_heads(d, ti, tool):
            tree = head_tree(folder, name)[0]
            if tree:
                take_lines([("merge", tree)])


# ---------- test files changed since main: a pass of changed tests says less, so the person is asked ----------
TEST_FILE = later(r"(^|/)(tests?|spec|specs|__tests__)/|(^|/)(test_[^/]*|conftest)\.py$|[._-](test|spec)\.\w+$|Tests?\.(java|kt|cs|swift)$")


def test_files_changed(folder, ref):
    """The test files that differ between where the ref left main and the ref."""
    main = merge.main_branch(folder)
    if not main:
        return []
    code, out = merge.git(folder, "diff", "--name-only", "--no-renames", "%s...%s" % (main, ref))
    return [] if code else [f for f in out.split("\n") if f and TEST_FILE.search(f)]


def named(files):
    return ", ".join(files[:8]) + (" and %d more" % (len(files) - 8) if len(files) > 8 else "")


def brought_in(d, ti, tool):
    """[(folder, ref)] of the code an action merges."""
    out = [(folder, name) for folder, name in merge_heads(d, ti, tool) if name]
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        whole = merge.switch_and_merge(cmd, d["cwd"])
        if whole:
            return out + [(d["cwd"], whole[1])]
        for verb, args, _, where, *_ in shell.commands(cmd, d["cwd"]):
            sub, rest = shell.git_parts(args) if verb == "git" else ("", [])
            if sub == "merge" and not {"--abort", "--quit", "--continue"} & set(rest):
                out += [(where, a) for k, a in enumerate(rest) if not a.startswith("-") and rest[k - 1 if k else 0] not in ("-m", "-F")]
    return out


def changed_tests_question(d, ti, tool):
    if not tests_wanted():
        return ""
    files = [f for folder, ref in brought_in(d, ti, tool) for f in test_files_changed(folder, ref)]
    if not files:
        return ""
    return ("Rulestop asks you: Test files changed since main: %s. A pass of tests that were changed says less. "
            "Say yes only if those changes are what you want." % named(list(dict.fromkeys(files))))


def questions(d, ti, tool):
    """Lines to put to the person before an action that is otherwise allowed."""
    out = []
    if lib.config().get("kill"):
        return out
    try:
        on = "safety" in packs.on() and packs.mode("safety") == "block"
        gone = destroyed(d, ti, tool) if on else ""
        if gone:
            out.append("Rulestop asks you: this destroys what may not come back, or stops everything (%s). "
                       "Say yes only if you want that." % lib.mask(gone))
        unseen = unread_orders(d, ti, tool) if on and not gone else ""
        if unseen:
            out.append("Rulestop asks you: this hands a database a file of orders that it could not read (%s). "
                       "Say yes only if you know what is in it." % lib.mask(unseen))
        far = far_delete(d, ti, tool) if on and not gone else ""
        if far:
            out.append("Rulestop asks you: this deletes on another computer or service (%s), where it cannot look at the path. "
                       "Say yes only if you want that gone." % lib.mask(far))
    except Exception as e:
        lib.log("safety", "error", "%s: %s" % (type(e).__name__, e))
        out.append("Rulestop asks you: it could not tell whether this deletes on another computer.")
    try:
        job = scheduled(d, ti, tool) if lib.mode("protect") == "block" else ""
        if job:
            out.append("Rulestop asks you: this sets up something that runs later by itself (%s), where no check sees "
                       "it run. Say yes only if you want that job." % lib.mask(job))
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
    try:
        rows = rules_changed(d, ti, tool) if lib.mode("rules-rows") == "block" else []
        if rows:
            out.append("Rulestop asks you: this changes what the rule %s says, or hides or retires it. "
                       "Say yes only if you want that." % ", ".join(rows[:5]))
            tied = [e["name"] for e in lib.own_entries() if {i for i, _ in lib.tied_rows(e)} & set(rows)]
            if tied:
                out[-1] += (" Held by check %s, which keeps the old words: after this, run rules.py check and do what "
                            "it says." % ", ".join(tied[:5]))
    except Exception as e:
        lib.log("rules-rows", "error", "%s: %s" % (type(e).__name__, e))
    if unknown_tool(tool):
        out.append("Rulestop asks you: it does not know what the connected tool %s does. Say yes to let it run; "
                   "it is then kept in .rulestop/tools.json and not asked about again." % tool[:120])
    if tool == "Bash" and re.search(r"setup\.py\b.*\s--tool\s", str(ti.get("command") or "")):
        out.append("Rulestop asks you: this changes what it takes a connected tool to do.")
    try:
        asked = changed_tests_question(d, ti, tool)
        if asked:
            out.append(asked)
    except Exception as e:
        lib.log("gate", "error", "%s: %s" % (type(e).__name__, e))
        out.append("Rulestop asks you: it could not tell whether the test files changed since main.")
    return out


# ---------- variables set in the same command ----------
def fill(words, known):
    out = []
    for k, w in enumerate(words):
        whole = re.fullmatch(r"\$\{?(\w+)\}?", w)
        parts = known.get(whole.group(1), "").split() if whole else []
        flags = out[:1] and os.path.basename(out[0]) in ("rm", "curl", "scp", "mv", "cp", "git", "python3", "python") \
            and (any(p.startswith("-") for p in parts) or out[0] == "scp")      # "rm $A" with flags and a place in A
        if whole and whole.group(1) in known and (not out or out[-1] == "git" or flags):
            out += known[whole.group(1)].split()      # where a command stands, the value's words are its words
            continue
        out.append(re.sub(r"\$(?:\{(\w+)\}|([A-Za-z_]\w*))",
                          lambda m: known.get(m.group(1) or m.group(2), m.group(0)), w))
    return out


SURE = later(r"\$(?:\{(?:HOME|TMPDIR)\}|(?:HOME|TMPDIR)(?![A-Za-z0-9_]))")   # the check knows these two


def sets_only(words):
    """The pairs of a part that only sets variables, else None."""
    rest = words[1:] if words[:1] in (["export"], ["local"], ["readonly"], ["declare"]) else words
    pairs = [re.match(r"(?s)([A-Za-z_]\w*)=(.*)$", w) for w in rest]
    return pairs if rest and all(pairs) else None


def learn(words, known, sure):
    """Keep what a part that only sets variables set. A value made while running is unknown, and forgotten.
    sure: the part is certain to run. A folder's own name is taken from the line only then; else it stays what it was."""
    pairs = sets_only(words)
    if not pairs:
        return
    for m in pairs:
        if m.group(1) in ("HOME", "TMPDIR"):
            known["!moved"] = "1"        # from here on "$HOME" and "$TMPDIR" are not what the check takes them for
        value = m.group(2) if "!moved" in known else shell.by_name(m.group(2))   # "D=$CODEX_HOME" is that folder
        rest = value if "!moved" in known else SURE.sub("", value)
        if m.group(1) in shell.PLACE_NAMES and not sure:
            known.pop(m.group(1), None)
            continue
        if m.group(1) in shell.PLACE_NAMES and m.group(1) != "HOME":     # "$PWD" is read where used; the shell
                                                                         # reads HOME itself, so that one is not
            rest = re.sub(r"\$(?:\{PWD\}|PWD(?![A-Za-z0-9_]))", "", rest)
        if re.search(r"[$`]", rest):
            known.pop(m.group(1), None)
        else:
            known[m.group(1)] = value


# ---------- one level down: a script, a make target, an npm script, a git alias ----------
UNREAD = []
LIMIT = 200000
GIT_OWN = set(shell.GIT_READS) | set(
    "add am apply archive bisect branch checkout cherry-pick clean clone commit config describe fetch gc init merge mv "
    "pull push rebase reflog remote reset restore revert rm stash submodule switch tag worktree subtree update-ref "
    "symbolic-ref for-each-ref cat-file count-objects shortlog name-rev ls-remote ls-tree check-ignore version help "
    "format-patch notes prune fsck mergetool difftool lfs sparse-checkout maintenance".split())


def unread(what):
    UNREAD.append(what[:120])
    return []


def script_text(path, must):
    """The text of a shell script, or None. "must": it was handed to a shell, so failing to read it is said."""
    if shell.under(path, lib.PLUGIN):
        return None
    if not os.path.isfile(path) or os.path.getsize(path) > LIMIT:
        if must:
            unread(os.path.basename(path))
        return None
    body = lib.read(path)
    if "\0" in body:
        if must:
            unread(os.path.basename(path))
        return None
    if must or path.endswith(".sh") or re.match(r"#!.*\b(ba|z|da)?sh\b", body):
        return body
    return None


def option(args, names, start):
    for k, a in enumerate(args[:-1]):
        if a in names:
            start = shell.abspath(args[k + 1], start)
    return start


def made(args, cwd):
    """The recipe lines of the targets a make call names, and of what they depend on, one step."""
    folder = option(args, ("-C", "--directory"), cwd)
    files = [shell.abspath(args[k + 1], folder) for k, a in enumerate(args[:-1]) if a in ("-f", "--file")]
    files = files or [os.path.join(folder, n) for n in ("GNUmakefile", "makefile", "Makefile") if os.path.isfile(os.path.join(folder, n))]
    if not files or not os.path.isfile(files[0]) or os.path.getsize(files[0]) > LIMIT:
        return unread("the Makefile")
    rules, values, now, first = {}, {}, [], None
    for line in lib.read(files[0]).replace("\\\n", " ").split("\n"):
        if line.startswith("\t"):
            for t in now:
                rules[t][1].append(line.strip().lstrip("@-+").replace("$$", "$"))
            continue
        v = re.match(r"\s*(?:export\s+)?([\w.-]+)\s*[:?+]?=\s*(.*)$", line)
        m = re.match(r"([^\s#=:][^#=:]*)::?(?![:=])(.*)$", line)
        if v:
            values[v.group(1)] = v.group(2).strip()
            now = []
        elif m:
            now = m.group(1).split()
            for t in now:
                deps, body = rules.setdefault(t, ([], []))
                head, _, tail = m.group(2).partition(";")
                deps += head.split()
                if tail.strip():
                    body.append(tail.strip())
                first = first or (None if t.startswith(".") else t)
        elif line.strip() and not line.startswith("#"):
            now = []
    wanted = [a for k, a in enumerate(args) if not a.startswith("-") and "=" not in a
              and not (k and args[k - 1] in ("-C", "-f", "--file", "--directory", "-j"))] or ([first] if first else [])
    lines = []
    for target in wanted:
        if target not in rules:
            unread("the make target %s" % target)
            continue
        for t in rules[target][0] + [target]:
            lines += rules.get(t, ([], []))[1]
    body = "\n".join(lines)
    body = re.sub(r"\$[({]([\w.-]+)[)}]", lambda m: values.get(m.group(1), m.group(0)), body)
    return [(body, folder)] if body else []


def packaged(verb, args, cwd):
    folder = option(args, ("--prefix", "-C", "--cwd", "--dir"), cwd)
    words = [a for k, a in enumerate(args) if not a.startswith("-") and not (k and args[k - 1] in ("--prefix", "-C", "--cwd", "--dir"))]
    if words[:1] and words[0] in ("run", "run-script"):
        name = words[1] if len(words) > 1 else ""
    elif words[:1] and (words[0] in ("test", "start", "stop", "restart") or (verb != "npm" and words[0] not in NOT_SCRIPTS)):
        name = words[0]
    else:
        return []
    try:
        scripts = json.loads(lib.read(os.path.join(folder, "package.json")))["scripts"]
        return [(str(scripts[n]), folder) for n in ("pre" + name, name, "post" + name) if n in scripts]
    except (ValueError, KeyError, TypeError):
        return unread("package.json") if words[0] in ("run", "run-script") else []


NOT_SCRIPTS = ("add", "install", "i", "remove", "exec", "dlx", "why", "info", "init", "create", "up", "upgrade", "link", "x")


def alias(args, cwd):
    sub, rest = shell.git_parts(args)
    if not sub or sub in GIT_OWN or not re.fullmatch(r"[\w-]+", sub):
        return []
    folder = option(args, ("-C",), cwd)
    if not os.path.isdir(folder):
        return []
    code, value = merge.git(folder, "config", "--get", "alias." + sub)
    if code or not value:
        return []
    tail = " ".join(shlex.quote(a) for a in rest)
    return [((value[1:] if value.startswith("!") else "git " + value) + " " + tail, folder)]


def inside(words, cwd):
    """[(command text, folder)] that this command would run out of a file or a setting."""
    if not words:
        return []
    verb, args = os.path.basename(words[0].lstrip("`$")), words[1:]
    if verb in ("make", "gmake"):
        return [] if {"-n", "--dry-run", "--help", "--version"} & set(args) else made(args, cwd)
    if verb in ("npm", "pnpm", "yarn", "bun"):
        return packaged(verb, args, cwd)
    if verb == "git":
        return alias(args, cwd)
    name, must = None, False
    if verb in shell.SHELLS or verb in ("source", "."):
        if any(re.fullmatch(r"-[a-z]*[cn]", a) for a in args):
            return []
        name, must = next((a for a in args if not a.startswith("-")), None), True
    elif "/" in words[0] or words[0] == ".":
        name = words[0]
    if not name or name.startswith(("$", "<")):
        return []
    path = shell.abspath(name, cwd)
    body = script_text(path, must)
    return [(body, cwd, path)] if body else []


def below(words, cwd):
    """What those would run, read as commands. What cannot be read is noted, never guessed."""
    out = []
    try:
        for text, folder, *script in inside(words, cwd):
            try:
                out += list(shell.commands(text, folder, 1, *script))
            except ValueError:
                unread(" ".join(words))
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
        unread(" ".join(words))
    return out


def texts(cmd, cwd):
    """The texts read one level down for a whole command."""
    out = []
    try:
        for verb, args, *_ in list(shell.commands(cmd, cwd, 1)):
            out += [t for t, *_ in inside([verb] + args, cwd)]
    except Exception:
        pass
    return out


def notes():
    found = list(dict.fromkeys(UNREAD))
    return ["rulestop note: it could not read %s, so what that would run was not checked." % ", ".join(found[:4])] if found else []


# ---------- a connected tool nobody knows: asked once, and kept in the project's own list ----------
def own_tools():
    try:
        d = json.loads(lib.setting_text("tools.json") or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def keep_tool(tool, kind):
    d = own_tools()
    d[tool] = kind
    with open(lib.home("tools.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(d, indent=2) + "\n")
    lib.remember()


def unknown_tool(tool):
    if set(beside.words(tool)) & {"status", "log", "logs", "generate"}:      # these say enough: a look, or a thing made
        return False
    return tool.startswith("mcp__") and beside.sort(tool) == "unknown" and not beside.gated(tool) and tool not in own_tools()


def ran(tool):
    """It ran, so the person said yes (or runs it without being asked)."""
    try:
        if unknown_tool(tool):
            keep_tool(tool, "unknown")
    except Exception as e:
        lib.log("connected", "error", "%s: %s" % (type(e).__name__, e))
# rulestop: whole
