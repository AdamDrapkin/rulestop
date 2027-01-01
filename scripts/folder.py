"""Where a shell command stands after its cd, pushd and popd. A folder is plain text while it is known.
After a change this reading cannot follow it is Unknown: it still holds a best guess, which the other checks
use, and a delete of a relative name from it is refused."""
import glob, os, re, tempfile

import lib
from backstop import later

SIGN = later(r"&&|\|\||\|&|;;|[;&|()]")
MOVES = ("cd", "chdir", "pushd", "popd")
OPENS, CLOSES = ("if", "while", "until", "for", "case", "select"), ("fi", "done", "esac")


class Unknown(str):
    pass


class Each(str):
    """Any one of the folders in .each, after a cd into the name a loop sets."""
    each = ()


class Typed(str):
    """Where `dirname "$0"` leads when it is typed with no script file. It is taken as here for a plain name
    only: the real shell goes to its own folder."""


class Sourced(str):
    """A folder a sourced file or a function may have left: a delete by $PWD from it is refused."""


class Fresh(str):
    """A temporary folder this same command made."""


# Three things a script writes to say where it goes, each put in as one plain word before the line is read.
DIRNAME = r"""\$\(\s*dirname\s+(?:--\s+)?"?\$(?:0|\{0\}|BASH_SOURCE|\{BASH_SOURCE(?:\[0\])?\})"?\s*\)"""
RUNS = (("__SCRIPTDIR__", r"""\$\(\s*cd\s+"?""" + DIRNAME + r"""(?P<up>(?:/\.\.)*)"?\s*&&\s*pwd\s*\)"""),
        ("__SCRIPTDIR__", DIRNAME),
        ("__TOP__", r"(?:\$\(|`)\s*git\s+rev-parse\s+--show-toplevel\s*(?:\)|`)"),
        ("__MADE__", r"\$\(\s*mktemp(?:\s+-[dqt]+)+(?:\s+[\w.-]+)?\s*\)"))


def marked(line):
    """(the line with those words put in where a cd names them, {variable: the word it was set to}). A variable
    counts only when the line sets it once; the line keeps its own text, so a delete sees what it saw before."""
    named = {}
    for mark, run in RUNS:
        for m in re.finditer(r"""(?:^|[;&|(\s])([A-Za-z_]\w*)="?""" + run, line):
            if len(re.findall(r"(?<![\w$])%s=" % m.group(1), line)) == 1:
                named.setdefault(m.group(1), mark + (m.groupdict().get("up") or ""))
    for mark, run in RUNS:
        line = re.sub(r"""(?P<cd>\b(?:cd|chdir|pushd)\s+(?:-[LP]\s+|--\s+)?"?)""" + run,
                      lambda m: m.group("cd") + mark + (m.groupdict().get("up") or ""), line)
    return line, named


# these make no folder, whatever they name; an archive unpacked may make any
NO_MAKERS = MOVES + ("echo", "printf", "ls", "cat", "test", "[", "[[", "rm", "rmdir", "touch", "true", "false", ":",
                     "pwd", "sleep", "export", "set", "unset", "head", "tail", "grep", "rg", "wc", "stat", "du", "exit",
                     "return", "local", "read",
                     "file", "sort", "diff", "cmp", "comm", "uniq", "cut", "tr", "nl", "od", "xxd", "strings", "less", "more",
                     "tree", "realpath", "readlink", "basename", "dirname", "shasum", "sha256sum", "md5", "md5sum", "jq",
                     "which", "type", "sed", "chmod", "chown", "pytest", "ruff", "mypy", "flake8", "eslint", "shellcheck")
GIT_NO_MAKERS = ("status", "log", "diff", "add", "stage", "commit", "show", "blame", "shortlog", "describe", "rev-parse",
                 "rev-list", "ls-files", "ls-tree", "ls-remote", "cat-file", "grep", "config", "branch", "tag", "remote",
                 "fetch", "push", "reflog", "for-each-ref", "merge-base", "show-ref", "check-ignore", "clean")
INTERPRETERS = later(r"(?:python[0-9.]*|node|ruby|perl|bash|sh|zsh)$")     # their first plain word is a script, a file
UNPACKERS = ("tar", "bsdtar", "gtar", "unzip", "7z", "7za", "unrar", "ditto", "cpio", "xar")


def extracts(verb, args):
    """False when this unpacker only lists, tests or packs, and so makes no folder."""
    if verb in ("tar", "bsdtar", "gtar", "xar"):
        return any(a in ("--extract", "--get") or re.match(r"-[A-Za-z]*x", a) for a in args) \
            or verb != "xar" and bool(args) and not args[0].startswith("-") and "x" in args[0]
    if verb == "unzip":
        return not any(re.match(r"-[A-Za-z]*[ltvZpc]", a) for a in args)
    if verb in ("7z", "7za", "unrar"):
        return next((a for a in args if not a.startswith("-")), "") in ("x", "e")
    if verb == "cpio":
        return any(a == "--extract" or re.match(r"-[A-Za-z]*[ip]", a) for a in args) \
            and not any(a == "--list" or re.match(r"-[A-Za-z]*t", a) for a in args)
    return True

# source and eval can set any variable out of sight; "." is source only where a command can begin
UNSEEN = later(r"""(?<![\w./-])(?:source|eval)(?![\w./-])|(?:^|[;&|({!\n]|=\S*[ \t]|\b(?:then|do|else|command|builtin)[ \t])[ \t]*\\?\.[ \t]""")


def leaves(name, *texts, unseen=True):
    """True when these lines cannot have set this variable (TMPDIR, HOME): the name stands in them only as $NAME or
    ${NAME}, and nothing in them is sourced or eval'd (unseen=False: only the name is looked at). Otherwise what it
    holds is not known."""
    kept = r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (name, name)
    word = re.compile(r"(?<![A-Za-z0-9_])(?:-[A-Za-z]+)?%s(?![A-Za-z0-9_])" % name)      # "printf -vHOME" sets it too
    return not any(unseen and UNSEEN.search(t) or word.search(re.sub(kept, "", t)) for t in texts)


def sets_home(words):
    """True when this simple command is seen to set HOME for what follows it. "HOME=x program" holds for that
    program only; a sourced file is read, and counts by what it holds."""
    k = next((n for n, w in enumerate(words) if w not in ("do", "then", "else", "elif", "if", "while", "until", "{",
                                                          "!", "time", "command", "builtin")), len(words))
    words = words[k:]
    if not words:
        return False
    verb, args = words[0], words[1:]
    assigns = re.compile(r"HOME\+?=")
    if all(re.match(r"[A-Za-z_]\w*\+?=", w) for w in words):
        return any(assigns.match(w) for w in words)
    if verb in ("export", "declare", "typeset", "local", "readonly"):
        return any(assigns.match(w) for w in args)
    if verb in ("for", "select"):
        return args[:1] == ["HOME"]
    if verb in ("read", "mapfile", "readarray", "unset", "getopts"):
        return any(re.fullmatch(r"(-[A-Za-z]*)?HOME", w) for w in args)
    if verb == "printf":
        return "-vHOME" in args or ("-v", "HOME") in zip(args, args[1:])
    return verb == "eval" and not leaves("HOME", " ".join(args), unseen=False)


def top(path):
    """The top of the repository a folder stands in, or None."""
    while not os.path.exists(os.path.join(path, ".git")):
        if path == os.path.dirname(path):
            return None
        path = os.path.dirname(path)
    return path


def relative(word):
    """True when the word names something that depends on the folder the command stands in."""
    if re.match(r"\$(?:\{PWD\}|PWD(?![A-Za-z0-9_]))", word):
        return True
    if re.match(r"\$(?:\{(?:HOME|TMPDIR|CLAUDE_PROJECT_DIR)\}|(?:HOME|TMPDIR|CLAUDE_PROJECT_DIR)(?![A-Za-z0-9_]))", word):
        return False
    if re.search(r"\$\{?PWD(?![A-Za-z0-9_])", word):
        return True
    return not word.startswith(("$", "`")) and not os.path.isabs(os.path.expanduser(word))


def doubtful(where, word):
    """True when this folder is not known well enough to delete the word from it."""
    if isinstance(where, Unknown):
        return relative(word)
    if isinstance(where, Typed):
        rest = re.sub(r"^(\./)+", "", word)
        return relative(word) and bool(re.search(r"[$`*?\[{~]", rest) or {".", ".."} & set(rest.split("/")))
    return isinstance(where, Sourced) and bool(re.search(r"\$\{?PWD(?![A-Za-z0-9_])", word))


def inside_project(path):
    import shell
    return shell.under(path, lib.project())


def merge(before, now):
    """The folder when the change from before to now may or may not have happened."""
    if before == now and type(before) is type(now):
        return now
    kind = next((type(x) for x in (now, before) if type(x) in (Typed, Sourced)), None)
    unknown = isinstance(before, Unknown) or isinstance(now, Unknown)
    if not unknown and inside_project(before) and inside_project(now):
        return kind(now) if kind else now
    return Unknown(now if inside_project(now) else before if inside_project(before) else now)


class Walk:
    """Fed the simple commands of one line in order: word(), then move() for a cd, then sign()."""

    def __init__(self, cwd, script=None, named=None, tmp=False, home=True, also=()):
        self.script, self.named = script, named or {}
        self.now = self.start = cwd          # start: the folder where this chain of && began
        self.prev, self.doubt, self.before = None, False, ""
        self.dirs, self.saved, self.blocks = [], [], []
        self.home = home                     # False once the line is seen to set HOME (sets_home)
        self.tmp = tmp                       # True when the line leaves TMPDIR alone (leaves)
        # "cd" into a folder that is not there leaves the shell where it was. "also": the other folders it may stand
        # in, judged beside "now". "missed": those of this chain of &&, where the rest runs only if the cd worked.
        self.also, self.missed = list(also), []
        self.made, self.unpacked = set(), False    # what this line may have made so far
        self.also_prev, self.also_dirs = [], []    # the "also" that "cd -" and each "popd" go back to
        self.strict = self.was_strict = False    # after "set -e" a cd that fails ends the script
        # but not before "&&", after "!" or in a condition
        self.chained, self.negated, self.asked = False, False, 0
        self.gone = set()                    # folders an earlier word of the line removed or moved away
        self.cdpath, self.once = "", None    # CDPATH as the line sets it; "once": set before this one cd

    def assigned(self, words):
        """The line sets a variable the shell keeps its folders in."""
        for name in (w.partition("=")[0] for w in words if "=" in w):
            if name == "CDPATH":
                self.cdpath = next(w.partition("=")[2] for w in words if w.startswith("CDPATH="))
            if name in ("PWD", "OLDPWD"):
                self.now, self.prev = Unknown(self.now), None

    def left(self):
        """A sourced file or a function ran: it may have moved."""
        if type(self.now) is str:
            self.now = Sourced(self.now)

    def makes(self, verb, args, where):
        """Notes what this command may make, so that a cd into it is not taken to fail; and reads "set -e"."""
        import shell
        if verb == "unset" and "CDPATH" in args:
            self.cdpath = ""
        if verb == "set":
            value = False                    # the word after "-o" is the option's name
            for a in args[:8]:
                if value:
                    value = False
                elif a in ("-", "--") or not re.match(r"[-+][A-Za-z]+$", a):
                    break                    # what follows is what "$1" holds, no option
                else:
                    value = a.endswith("o")
                    if "e" in a:
                        self.strict = a[0] == "-"
        sub, rest = shell.git_parts(args) if verb == "git" else ("", [])
        left = []                            # what this command takes away
        if verb == "rmdir" or verb == "rm" and any(a == "--recursive" or re.match(r"-[A-Za-z]*[rR]", a) for a in args):
            left = args
        elif sub == "rm" and "--cached" not in rest:
            left = rest
        elif verb == "mv" or sub == "mv":
            left = [a for a in (rest if sub else args) if not a.startswith("-")][:-1]
        left = {p for a, p in self.paths(left, where) if not re.search(r"[*?\[]", a)}
        self.makes_new(verb, args, where, left)
        self.gone |= left
        self.made = {m for m in self.made if not self.removed(m)}

    def makes_new(self, verb, args, where, left):
        """Notes what this command may make; a folder made again is no longer gone."""
        import shell
        if not verb or verb in NO_MAKERS or verb in UNPACKERS and not extracts(verb, args):
            return
        if verb == "git" and shell.git_parts(args)[0] in GIT_NO_MAKERS:
            return
        if verb == "find" and not {"-exec", "-execdir", "-ok", "-okdir"} & set(args):
            return
        if verb in ("awk", "gawk") and not any("system" in a or "|" in a for a in args):
            return
        if args and not args[0].startswith("-") and INTERPRETERS.match(verb):
            args = args[1:]
        self.unpacked = self.unpacked or verb in UNPACKERS
        # a program, a build or git may bring back any folder; these make only what they name
        if verb not in ("mkdir", "cp", "mv", "ln", "install", "rsync"):
            self.gone.clear()
        for a, path in self.paths(args, where):
            if path in left:
                continue
            names = [path]
            if "/" in a or ":" in a:             # git clone: the last name of the address
                name = re.sub(r"\.git$", "", re.split(r"[/:]", a.rstrip("/"))[-1])
                names.append(shell.abspath(name or ".", where))
            self.made.update(names)
            self.gone = {g for g in self.gone if not any(m == g or m.startswith(g + "/") for m in names)}

    def paths(self, args, where):
        """(word, the path it names) for each word of a command that names one as it is written."""
        import shell
        known = {"PWD": str(where), "HOME": os.path.expanduser("~"), "CLAUDE_PROJECT_DIR": lib.project(),
                 "TMPDIR": os.environ.get("TMPDIR") or "$"}
        for a in [b for a in args[:40] for b in (shell.braces(a)[:40] if "{" in a and "${" not in a else [a])]:
            a = re.sub(r"\$(?:\{(\w+)\}|(\w+))", lambda m: known.get(m.group(1) or m.group(2), m.group(0)), a)
            if not a.startswith("-") and "$" not in a and len(a) < 500:
                yield a, shell.abspath(os.path.expanduser(a), where)

    def removed(self, path):
        return any(path == g or path.startswith(g + "/") for g in self.gone)

    def is_made(self, path):
        """True when something before on the line may have made this folder."""
        return self.unpacked or any(m == path or m.startswith(path + "/") or path.startswith(m + "/")
                                    and not os.path.isdir(m) for m in self.made)

    def stands(self, folder):
        """True when the shell can stand in this folder."""
        return isinstance(folder, Unknown) or os.path.isdir(folder) or self.is_made(folder)

    def may_stand(self, folders):
        for folder in folders:
            if self.stands(folder) and not any(folder == x and type(folder) is type(x) for x in self.also):
                self.also.append(folder)

    def word(self, first):
        self.was_strict, self.negated = self.strict, first == "!"
        if first in ("if", "elif", "while", "until"):
            self.asked += 1
        elif first in ("then", "do"):
            self.asked = max(self.asked - 1, 0)
        if first in OPENS:
            self.blocks.append(self.now)
        elif first in ("else", "elif") and self.blocks:
            self.now = merge(self.blocks[-1], self.now)
        elif first in CLOSES and self.blocks:
            self.now = self.start = merge(self.blocks.pop(), self.now)

    def target(self, args):
        """The folder a cd with these arguments goes to, or None when the words do not say."""
        words = [a for a in args if a not in ("-L", "-P", "-e", "-@", "--")]
        if not self.home and (not words or re.match(r"~|\$\{?HOME\b", words[0])):
            return None
        if not words:
            return os.path.realpath(os.path.expanduser("~"))
        if len(words) > 1:
            return None
        word = words[0]
        if word == "-":
            return self.prev
        known = not isinstance(self.now, Unknown)
        m = re.match(r"\$\{?([A-Za-z_]\w*)\}?(?=/|$)", word)
        if m and m.group(1) in self.named:
            word = self.named[m.group(1)] + word[m.end():]
        mark, _, rest = word.partition("/")
        if mark == "__MADE__" and ".." not in rest:
            return Fresh(os.path.join(os.path.realpath(tempfile.gettempdir()), "made-by-this-command", rest))
        if mark == "__SCRIPTDIR__" and self.script:
            return os.path.realpath(os.path.join(os.path.dirname(self.script), rest))
        if mark == "__SCRIPTDIR__" and known:
            # Typed with no script file: taken for a script one folder down, as in scripts/x.sh, so one ".."
            # leads back to where the command stands.
            steps = rest.split("/")
            return Typed(os.path.realpath(os.path.join(self.now, *(steps[1:] if steps[0] == ".." else steps))))
        if mark == "__TOP__":
            found = top(self.now) if known else None
            return found and os.path.realpath(os.path.join(found, rest))
        if mark in ("__SCRIPTDIR__", "__MADE__"):
            return None
        values = {"HOME": os.path.expanduser("~"), "CLAUDE_PROJECT_DIR": lib.project()}
        if self.tmp and os.environ.get("TMPDIR"):        # unset or empty, the shell would go somewhere else
            values["TMPDIR"] = os.environ["TMPDIR"]
        if known and not isinstance(self.now, Typed):
            values["PWD"] = self.now
        for name, value in values.items():
            word = re.sub(r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (name, name), lambda m: value, word)
        word = os.path.expanduser(word)
        if not word or word.startswith("~") or "$" in word or "`" in word:
            return None
        import shell
        word = shell.drive(word)
        if not os.path.isabs(word) and not known:
            return None
        if re.search(r"[*?\[{]", word):
            found = glob.glob(os.path.join(self.now, word))
            if len(found) != 1:
                return None
            word = found[0]
        cdpath = self.cdpath if self.once is None else self.once
        if cdpath and known and not os.path.isabs(word) and word.split("/")[0] not in (".", ".."):
            for entry in cdpath.split(":"):          # the first folder of CDPATH that holds it is where cd goes
                under = shell.abspath(os.path.join(entry or ".", word), self.now)
                if os.path.isdir(under):
                    return under
        found = shell.abspath(word, self.now)
        if isinstance(self.now, (Typed, Sourced)) and not os.path.isabs(args[-1]) and not args[-1].startswith(("~", "$", "_")):
            if isinstance(self.now, Typed) and ".." in word.split("/"):
                return None
            return type(self.now)(found)
        return Fresh(found) if isinstance(self.now, Fresh) and ".." not in word else found

    def move(self, verb, args, lead=()):
        self.once = next((w.partition("=")[2] for w in lead if w.startswith("CDPATH=")), None)
        old, was = self.now, self.prev
        here, older, swaps = list(self.also), self.dirs[-1:], not args or bool(re.match(r"[+-]\d", args[0]))
        if verb == "popd" or verb == "pushd" and swaps:        # back to a folder put by, and the others with it
            self.also = []
            self.may_stand(self.also_dirs.pop() if self.also_dirs else here)
        elif [a for a in args if a != "--"] == ["-"]:
            self.also = []
            self.may_stand(self.also_prev)
        else:
            self.also = [self.from_there(folder, args) for folder in self.also]
        if verb == "popd":
            new = self.dirs.pop() if self.dirs and not args else None
        elif verb == "pushd" and (not args or re.match(r"[+-]\d", args[0])):
            new = self.dirs.pop() if self.dirs and not args else None
            if new is not None:
                self.dirs.append(old)
        else:
            new = self.target(args)
            if verb == "pushd":
                self.dirs.append(old)
        if new is None:
            import shell
            guess = shell.abspath(args[-1], old) if args and isinstance(old, Unknown) else old
            new = Unknown(guess)
        # It may fail (the folder is not there now) or not run (after || or && or in a block).
        if not isinstance(new, (Unknown, Fresh)) and (not os.path.isdir(new) or self.before in ("&&", "||") or self.blocks):
            self.doubt = True
        if verb != "popd" and not isinstance(new, (Unknown, Fresh)) and (self.removed(new)
                or not os.path.isdir(new) and not self.is_made(new)):
            self.missed.append(old)
            # a cd that fails leaves what "cd -" and "popd" go back to as it was
            here_back = here + [was] if was is not None else here
            if verb == "pushd":
                self.also_dirs.append(here + older)
        else:
            here_back = here
            if verb == "pushd":
                self.also_dirs.append(here)
        if verb != "popd":
            self.also_prev = here_back
        self.now, self.prev = new, old

    def from_there(self, folder, args):
        """Where the same cd leads from another folder the shell may stand in; that folder when it cannot."""
        now, self.now = self.now, folder
        new = self.target(args)
        self.now = now
        return new if new is not None and os.path.isdir(new) else folder

    def sign(self, sign, piped_move, leaves):
        """The sign after a command. piped_move is the state before a cd that stands in a pipe, and leaves
        says that what follows a || ends the script."""
        for op in SIGN.findall(sign) or [""]:
            if piped_move is not None and op in ("|", "|&") or piped_move is not None and self.before in ("|", "|&"):
                self.now, self.prev = piped_move
                self.missed, self.chained = [], False
            if op in ("|", "|&", "&") or self.before in ("|", "|&"):
                self.strict = self.was_strict    # "set" in a pipe or behind "&" ends with it
            if op == "&&" and self.missed:
                self.chained = True
            if op in ("||", ";", ";;", "&", ""):          # what follows runs also when a cd failed, or not at all
                if not (op == "&" or op == "||" and leaves):
                    if not (self.strict and op in (";", ";;", "")) or self.chained or self.negated or self.asked:
                        self.may_stand(self.missed)
                self.missed, self.chained = [], False
            if op == "(":
                self.saved.append((self.now, self.prev, self.start, self.doubt, list(self.dirs), list(self.also),
                                   list(self.missed), self.also_prev, list(self.also_dirs), self.strict, self.chained, self.cdpath))
                self.start, self.doubt = self.now, False
            elif op == ")":
                if self.saved:
                    (self.now, self.prev, self.start, self.doubt, self.dirs, self.also, self.missed, self.also_prev,
                     self.also_dirs, self.strict, self.chained, self.cdpath) = self.saved.pop()
            elif op == "||":
                if leaves:
                    self.doubt = False
                elif self.doubt:
                    self.now = merge(self.start, self.now)
            elif op in (";", ";;", "&", ""):
                if op == "&":
                    self.now = self.start
                elif self.doubt:
                    self.now = merge(self.start, self.now)
                self.start, self.doubt = self.now, False
            self.before = op
# rulestop: whole
