"""Reading a shell command as a shell would: quotes, comments, here-documents and cd are respected.
Two questions are answered from it: which gated actions does the command take, and does it change or
remove something that protects the checks. It reads the text of a command only, so it does not see every
way of acting: docs/limits.md says which."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import contextlib, bisect
import base64, filecmp, fnmatch, glob, itertools, os, re, shlex, subprocess, tempfile

import backstop, findread, folder, lib
from backstop import later

WRAPPERS = ("sudo", "doas", "env", "command", "builtin", "exec", "time", "nohup", "nice", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "}",
            "timeout", "gtimeout", "stdbuf", "ionice", "caffeinate",
            "watch", "setsid", "chronic", "unbuffer",
            "flock", "taskset", "chrt", "busybox",
            "unshare", "nsenter", "strace", "ltrace", "valgrind", "xvfb-run", "systemd-run", "dbus-run-session", "coproc",
            "setarch", "linux32", "linux64", "chroot", "fakeroot", "proot", "firejail", "numactl", "eatmydata", "faketime",
            "torsocks", "proxychains", "proxychains4", "prlimit", "setpriv", "catchsegv", "nocache", "rlwrap", "ssh-agent")
VALUE_FLAGS = {"timeout": ("-k", "-s", "--kill-after", "--signal"), "gtimeout": ("-k", "-s", "--kill-after", "--signal"), "nice": ("-n",), "sudo": ("-u", "-g", "-C", "-h", "-p"),
               "env": ("-u", "-C"), "exec": ("-a",), "flock": ("-w", "-E", "--timeout", "--conflict-exit-code"), "doas": ("-u", "-C", "-a"), "watch": ("-n", "--interval"), "stdbuf": ("-i", "-o", "-e"), "ionice": ("-c", "-n"),
               "strace": ("-o", "-e", "-p", "-s", "-u"), "ltrace": ("-o", "-e", "-p", "-s", "-u"), "systemd-run": ("-p", "-u", "-E"), "nsenter": ("-t",)}
XARGS_VALUES = ("-a", "--arg-file", "-d", "--delimiter", "-E", "-I", "-L", "-n", "-P", "-s", "--max-args", "--max-procs")
LONG_FLAGS = {"sudo": ("-D", "--chdir", "--user", "--group"), "env": ("--chdir", "-S", "--split-string", "--unset")}
MOVES = {"sudo": ("-D", "--chdir"), "env": ("-C", "--chdir")}
TOOLS = ("vercel", "netlify", "netlify-cli", "vc", "ntl", "wrangler", "firebase", "firebase-tools", "fly", "flyctl")
ALIASES = {"netlify-cli": "netlify", "vc": "vercel", "ntl": "netlify", "firebase-tools": "firebase"}
SHELLS = ("bash", "sh", "zsh")
INTERPRETERS = ("python", "python3", "node", "ruby", "perl")
READERS = ("cat", "head", "tail", "grep", "rg", "ls", "wc", "less", "more", "diff", "stat", "file", "echo", "printf", "jq", "find",
           "sed", "pwd", "cd", "du", "sort", "uniq", "cut", "which", "test", "true")
GIT_READS = ("status", "diff", "log", "show", "blame", "ls-files", "grep", "merge-base", "rev-parse")
REMOVERS = ("rm", "rmdir", "unlink", "shred", "trash")
# Only used when a command cannot be read at all (an unclosed quote), and to decide what a crashed check refuses.
ROUGH_GIT = later(r"\bgit\b[^;&|\n]*?\s(push|send-pack|merge|update-ref)(?![\w-])")
ROUGH_DEPLOY = later(r"\b(?:vercel|netlify|wrangler|firebase|fly|flyctl)\b[^;&|\n]*(?:\bdeploy\b|\bpublish\b|--prod\b)|\bgh\s+(?:workflow\s+run|pr\s+merge)\b")
CODE_WRITES = later(r"""open\s*\([^)]*,\s*(?:mode\s*=\s*)?['"][wax]|\.write\w*\s*\(|\bwrite_(?:text|bytes)\b|os\.(?:replace|rename|remove|unlink|rmdir)|shutil|writeFile|appendFile|fs\.(?:write|rename|unlink|rm|copy|append)|\.(?:unlink|rename)\s*\(""")
CODE_NAMES = r"\.rulestop|\.claude/settings|RULES\.md"


# the GNU programs under the names a Mac gives them
GNU = {"gsed": "sed", "gtruncate": "truncate", "grm": "rm", "gmv": "mv", "gcp": "cp"}
CHANGERS = REMOVERS + ("mv", "cp", "ln", "install", "rsync", "truncate", "tee", "dd", "sed", "perl")


def loop_names(words, before, line, cwd):
    """(the name a loop sets, what it stands for, whether that is all of it), when the words show a name:
    "for f in dir/*", "find dir | while read f". The values are None when the words do not show them."""
    if words[:1] == ["for"] and len(words) > 1:
        name, values, whole = words[1], [], words[2:3] == ["in"]
        for word in words[3:] if whole else []:
            for w in braces(word):
                hidden = re.search(r"[*?\[]", w) and re.search(r"(^|/)\.", w)      # .* takes in ".." too
                # unquoted, a value with a space is two; "~-" and "~+" are folders not named here
                whole = whole and not hidden and not re.search(r"\s", w) and not re.match(r"~(?![/]|$)", w)
                found = [os.path.relpath(p, cwd) for p in sorted(glob.glob(os.path.join(cwd, w)))] if re.search(r"[*?\[]", w) else []
                values += found or [w]
    elif words[:1] == ["while"] and "read" in words and before:
        name, (verb, args), whole = words[-1], before, False
        if verb == "find":
            values = [a for a in args[:next((k for k, a in enumerate(args) if a.startswith(("-", "(", "!"))), len(args))]]
        else:
            values = ["*"] if verb == "ls" else [a for a in args if not a.startswith("-")] if verb == "echo" else []
    else:
        return None
    n = re.escape(name)
    if re.search(r"(?<![\w$])%s\+?=" % n, line) or any(re.search(r"[$`]", v) for v in values):
        return name, None, False     # given another value on the way, or a value made while running
    # anything else on the line that can give the name another value
    if re.search(r"(?<![\w$])%s\[|\$\{%s:?=|\(\([^)]*\b%s\b|\b(?:readarray|mapfile|unset|getopts|let|printf\s+-v)\b[^;&|]*\b%s\b"
                 % (n, n, n, n), line) or re.search(r"\b(?:eval|shopt)\b|\bIFS=|\b(?:declare|local|typeset)\s+-\w*n", line) \
            or re.search(r"(?:^|[;&|({]|\b(?:do|then|else)\s)\s*(?:source|\.)\s", line) or (words[0] == "for" and re.search(r"\bread\b[^;&|]*\b%s\b" % n, line)):
        whole = False
    return name, (values[:200] or None), whole and len(values) <= 200


def loop_folders(verb, args, walk, loops, inside):
    """For "cd $d" in a loop whose every value is known: the folder, holding all of them in .each, when each
    is a plain name of a folder below the one stood in. Else None."""
    words = [a for a in args if a not in ("-L", "-P", "--")]
    m = re.fullmatch(r"\$\{?([A-Za-z_]\w*)\}?(/[\w./-]*)?", words[0]) if verb == "cd" and len(words) == 1 else None
    old = walk.prev
    if not m or m.group(1) not in inside or not isinstance(old, str) or isinstance(old, folder.Unknown):
        return None
    found = []
    for value in loops.get(m.group(1)) or []:
        word = (value.rstrip("/") or value) + (m.group(2) or "")       # "/" stays the root
        if re.search(r"[$`*?\[{~]", word) or os.path.isabs(word) or {".", ".."} & set(word.split("/")):
            return None
        found.append(abspath(word, old))
    if not found or len(found) > 50 or not all(under(f, old) and under(f, lib.project()) for f in found):
        return None
    out = folder.Each(found[0])
    out.each = found
    return out


LISTED = later(r"\bfor\s+([A-Za-z_]\w*)\s+in\s+\$\(\s*(ls|find)\b([^()$`;&|<>]*)\)")


def listings(line, cwd):
    """(the line, {word put in: names}) for a loop over what ls or find prints here now. A listing that is
    empty or longer than 200 is left as it is."""
    listed = {}

    def put(m):
        try:
            words = shlex.split(m.group(3))
        except ValueError:
            return m.group(0)
        names = listing(m.group(2), words, cwd)
        if not names or len(names) > 200:
            return m.group(0)
        word = "__LIST%d__" % len(listed)
        listed[word] = names
        return "for %s in %s" % (m.group(1), word)
    return LISTED.sub(put, line), listed


def listing(verb, words, cwd):
    out = []
    if verb == "ls":
        for w in [w for w in words if not w.startswith("-")] or ["."]:
            for path in paths([w], cwd):
                if os.path.isdir(path):
                    out += sorted(n for n in os.listdir(path) if not n.startswith("."))[:201]
                elif os.path.exists(path):
                    out.append(w)
        return out
    starts = words[:next((k for k, w in enumerate(words) if w.startswith(("-", "!"))), len(words))] or ["."]
    plain = not {"-o", "!", "-not"} & set(words)
    named = [words[k + 1] for k, w in enumerate(words[:-1]) if w == "-name"] if plain else []
    kind = words[words.index("-type") + 1:][:1] if "-type" in words else []
    for start in starts:
        for top, folders_, files in os.walk(abspath(start, cwd)):
            found = [] if kind == ["d"] else files
            for n in found + ([] if kind == ["f"] else folders_):
                if all(fnmatch.fnmatchcase(n, p) for p in named):
                    out.append(os.path.join(start, os.path.relpath(os.path.join(top, n), abspath(start, cwd))))
            if len(out) > 200:
                return out
    return out


def each_round(verb, args, targets, loops):
    """(arguments, targets) once for each set of values of the loop names the command uses, both loops filled in."""
    if verb not in CHANGERS + ("find",) and not targets:
        return [], []
    words = args + [t for t, _ in targets]
    used = [(n, re.compile(r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (n, n))) for n in loops]
    used = [(n, p) for n, p in used if any(p.search(w) for w in words)]
    if not used:
        return [], []
    rounds, cut = [(args, targets)], False
    for name, pattern in used:
        cut = cut or len(rounds) * len(loops[name]) > 1000
        rounds = [([pattern.sub(lambda m: v, a) for a in some], [(pattern.sub(lambda m: v, t), x) for t, x in to])
                  for some, to in rounds for v in loops[name]][:1000]
    return rounds, ([] if cut else [n for n, _ in used])


# ---------- reading ----------
SIGNS = "<>&|;()"
HIDE = {ord(c): chr(0xE000 + k) for k, c in enumerate(SIGNS)}
SHOW_T = {ord(v): chr(k) for k, v in HIDE.items()}


def hide(line):
    """Stand-ins for shell signs that are quoted or escaped, so that splitting does not take them for real."""
    out, quote, i = [], "", 0
    while i < len(line):
        c = line[i]
        if c == "\\" and quote != "'" and i + 1 < len(line):
            n = line[i + 1]
            out.append(n.translate(HIDE) if n in SIGNS else c + n)
            i += 2
            continue
        if quote:
            quote = "" if c == quote else quote
            out.append(c.translate(HIDE))
        else:
            quote = c if c in "'\"" else ""
            out.append(c)
        i += 1
    return "".join(out)


def substitutions(line):
    """The commands run by $( ) and backticks, also inside double quotes; single quotes run nothing."""
    out, i, single, double = [], 0, False, False
    while i < len(line):
        c = line[i]
        if c == "\\" and not single:
            i += 2
            continue
        if c == "'" and not double:
            single = not single
        elif c == '"' and not single:
            double = not double
        elif not single and c == "`":
            j = line.find("`", i + 1)
            if j > 0:
                out.append(line[i + 1:j])
                i = j
        elif not single and not double and line[i:i + 2] in ("<(", ">("):
            depth, j = 1, i + 2
            while j < len(line) and depth:
                depth += {"(": 1, ")": -1}.get(line[j], 0)
                j += 1
            out.append(line[i + 2:j - 1])
        elif not single and line[i:i + 2] == "$(":
            depth, j = 1, i + 2
            while j < len(line) and depth:
                depth += {"(": 1, ")": -1}.get(line[j], 0)
                j += 1
            if double:                # unquoted ones are already split out by the reading below
                out.append(line[i + 2:j - 1])
            i = j - 1
        i += 1
    return out


# bash's $'...': unlike '...', a backslash hides the next sign, also a quote
ANSI = later(r"\$'((?:\\.|[^'\\])*)'", re.S)
ESCAPE = later(r"\\(x[0-9A-Fa-f]{1,2}|[0-7]{1,3}|u[0-9A-Fa-f]{1,4}|U[0-9A-Fa-f]{1,8}|c.|.)", re.S)
LETTERS = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "v": "\v"}


def ordinary(body):
    """The inside of $'...' written as a '...' string. A new line becomes ";", which is what it is to a shell."""
    def one(m):
        e = m.group(1)
        if e[0] in "xuU" and len(e) > 1:
            return chr(min(int(e[1:], 16), 0x10FFFF))
        if e[0] in "01234567":
            return chr(int(e, 8))
        return LETTERS.get(e, e if e in "'\"\\?" else "\\" + e)
    text = ESCAPE.sub(one, body).replace("\n", ";")
    return "'" + text.replace("'", "'\\''") + "'"


def word_starts(text, i, signs, esc="\\"):
    """Does a word start at text[i], so that a "#" there opens a comment? A blank or sign the shell was told to take
    as it stands (by "\\", in PowerShell by "`") is a letter of the word, and a line taken up with it joins the two."""
    def escaped(at):
        k = at
        while k and text[k - 1] == esc:
            k -= 1
        return (at - k) % 2
    while i > 1 and text[i - 1] == "\n" and escaped(i - 1):
        i -= 2
    return not i or text[i - 1] in signs and not escaped(i - 1)


def sums(cmd):
    """[(start, end)] of what may be arithmetic in a line, by start: "(( ))", the old "$[ ]" and "name[ ]". The scan is raw and also
    takes a bracket inside quotes or a comment, so it only ever adds a second reading (ways) and never takes one away."""
    spans, open_ = [], []
    for k, c in enumerate(cmd):
        if c in "([":
            open_.append(k)
        elif c in ")]" and open_:
            a = open_.pop()
            if cmd.startswith("((", a) and c == ")" == cmd[k - 1] or re.match(r"[$\w]\[", cmd[max(a - 1, 0):a + 1]):
                spans.append((a, k))
    return sorted(spans)


def ways(cmd):
    """The readings a line is given, for clean's "letters". A "#" opens a comment and "<<" a here-document. In arithmetic
    they are a letter and a shift, and a here-document in "$( )" may end at "END)". Where that reads differently the line
    is read both ways: what either reading finds counts."""
    return (False, True) if ("<<" in cmd or "#" in cmd and sums(cmd)) and clean(cmd, True) != clean(cmd) else (False,)


def either(cmd, look):
    """look(letters) for each reading of the line: the first true answer, else the last one. A reading that cannot be
    read does not end the others."""
    found, failed = None, None
    for letters in ways(cmd):
        try:
            found = look(letters)
        except ValueError as e:
            failed = e
            continue
        if found:
            return found
    if failed:
        raise failed
    return found


# a here-document's end word as bash and zsh take it: the whole word, every run of '..', "..", `..`, \x and signs
# that are no blank and none of ; & | < > ( ). HERE_WORD is the word; END_WORD leaves out the numbers of a sum
HERE_WORD = r"""(?:'[^'\n]*'|"(?:\\.|[^"\\\n])*"|`[^`\n]*`|\\[\s\S]|[^ \t\r\n;&|<>()'"`\\])+"""
END_WORD = r"""(?!-)(?!(?:\d+|=[^\s;&|<>()]*)(?![^\s;&|<>()]))""" + HERE_WORD


def end_word(raw):
    """The word with its quotes and backslashes taken off, as the line that ends the here-document has it."""
    return re.sub(r"""\\\n|\$?'([^']*)'|\$?"((?:\\.|[^"\\])*)"|\\(.)""", lambda m: "".join(filter(None, m.groups())), raw)


def clean(cmd, letters=False):
    """(one line, [here-document bodies]). Newlines outside quotes become ";", comments go, and each
    here-document is replaced by a marker __HDn__, also inside a quoted $( ... ). With "letters" a "#" inside what
    may be arithmetic is kept."""
    out, bodies, waiting, stack = [], [], [], []
    netted = False                  # an end word never came: from there on the lines are read as commands too
    braces, tick = [], False        # "${" still open, each with the depth it was opened at; inside `...`
    i, n = 0, len(cmd)
    spans, next_, sum_end = sums(cmd) if letters else [], 0, 0
    while i < n:
        c, quote = cmd[i], stack[-1] if stack else ""
        if quote == "'":
            if c == "'":
                stack.pop()
            out.append(" " if c == "\n" else c)
        elif c == "\\" and i + 1 < n:
            out.append(" " if cmd[i + 1] == "\n" else c + cmd[i + 1])
            i += 1
        elif c == "$" and cmd[i + 1:i + 2] == "$" and quote != '"':
            out.append("$$")
            i += 1
        elif c == "$" and quote != '"' and ANSI.match(cmd, i):
            m = ANSI.match(cmd, i)
            out.append(ordinary(m.group(1)))
            i = m.end() - 1
        elif c == "$" and cmd[i + 1:i + 2] == "(":
            stack.append("(")
            out.append("$(")
            i += 1
        elif c == "$" and cmd[i + 1:i + 2] == "{":
            braces.append(len(stack))
            out.append("${")
            i += 1
        elif c == "}" and braces and braces[-1] == len(stack):
            braces.pop()
            out.append(c)
        elif c == "`":
            tick = not tick
            out.append(c)
        elif c == '"':
            if quote == '"':
                stack.pop()
            else:
                stack.append('"')
            out.append(c)
        elif quote == '"':
            out.append(" " if c == "\n" else c)
        elif c == "'":
            stack.append("'")
            out.append(c)
        elif c == ")" and quote == "(":
            stack.pop()
            out.append(c)
        # inside ${ } a "#" is a letter, unless a $( opened in there; a comment inside `...` ends with it
        elif c == "#" and word_starts(cmd, i, " \t\n;") and not (braces and len(stack) <= braces[-1]):
            while next_ < len(spans) and spans[next_][0] < i:
                sum_end, next_ = max(sum_end, spans[next_][1]), next_ + 1
            if i < sum_end:
                out.append(c)
                i += 1
                continue
            while i + 1 < n and cmd[i + 1] != "\n" and not (tick and cmd[i + 1] == "`"):
                i += 2 if tick and cmd[i + 1] == "\\" and i + 2 < n and cmd[i + 2] != "\n" else 1
        elif c == "<" and cmd[i:i + 3] == "<<<":
            out.append("<<<")
            i += 2
        # nor does a here-document open inside ${ }: the lines after such a "<<" are run
        elif c == "<" and cmd[i:i + 2] == "<<" and not (netted or braces and len(stack) <= braces[-1]):
            while next_ < len(spans) and spans[next_][0] < i:
                sum_end, next_ = max(sum_end, spans[next_][1]), next_ + 1
            m = re.compile(r"<<-?[ \t]*(%s)" % END_WORD).match(cmd, i) if i >= sum_end else None
            if m:
                out.append(" __HD%d__ " % (len(bodies) + len(waiting)))
                waiting.append((end_word(m.group(1)), letters and "(" in stack))
                i = m.end() - 1
            else:
                out.append(c)
        elif c == "\n":
            start, unended = i, False
            for end, inside in waiting:
                body = []
                while i + 1 < n:
                    j = cmd.find("\n", i + 1)
                    j = n if j < 0 else j
                    line, i = cmd[i + 1:j], j
                    if line.strip() == end:
                        break
                    if inside and end and re.match(r"\s*%s[ \t]*\)" % re.escape(end), line):
                        i -= len(line) - line.index(")") + 1          # on with the bracket
                        break
                    body.append(line)
                else:
                    unended = True
                bodies.append("\n".join(body))
            waiting = []
            out.append(" ; ")
            if unended:             # the shell may have ended it where we did not: this only adds those lines
                try:
                    shlex.split(cmd[start:], comments=True)
                    i, netted = start, True
                except ValueError:
                    pass
        else:
            out.append(c)
        i += 1
    return "".join(out), bodies + [""] * len(waiting)


def segments(line):
    """The simple commands of a line: (words, redirect targets, the sign that ends it or "")."""
    lex = shlex.shlex(hide(line), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    words, targets, redirect = [], [], False
    for t in lex:
        if t and set(t) <= set(";&|()"):
            yield [w.translate(SHOW_T) for w in words], targets, t
            words, targets = [], []
        elif t and set(t) <= set("<>&|") and ">" in t:
            redirect = t
            if words and words[-1] in ("1", "2"):
                words.pop()             # the "2" of 2>&1 is not an argument
        elif redirect:
            if redirect.endswith("&") and re.fullmatch(r"\d+-?|-", t):     # 2>&1 copies a handle: no file is named
                redirect = False
                continue
            targets.append((t.translate(SHOW_T), ">>" in redirect))
            redirect = False
        else:
            words.append(t)
    yield [w.translate(SHOW_T) for w in words], targets, ""


# a path with a drive letter written with backslashes, which the reading below would otherwise swallow
DRIVE = later(r"""(?<![A-Za-z0-9_])[A-Za-z]:\\[^\s;&|<>"']*""")


def drive(path, windows=os.name == "nt"):
    """Git's bash on Windows writes C:\\x as /c/x, and its /tmp is the person's temporary folder."""
    if windows and re.match(r"/tmp(?=/|$)", path):
        return tempfile.gettempdir() + path[4:]
    return re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", path) if windows else path


PWD = later(r"\$(?:\{PWD\}|PWD(?![A-Za-z0-9_]))")       # the folder the command stands in
PWD_RUN = later(r"\$\(\s*pwd(?:\s+-[LP])?\s*\)|`\s*pwd(?:\s+-[LP])?\s*`")
SOURCES = later(r"(?:^|[;&|({]\s*)(?:source|\.)\s")          # a sourced file can change the folder unseen


# a function this line defines, with a change of folder in its body
MOVING = later(r"(?:^|[;&|]\s*)(?:function\s+)?([A-Za-z_]\w*)\s*(?:\(\s*\))?\s*\{[^}]*?\b(?:cd|chdir|pushd|popd)\b")


PATHS = None       # while one check runs, nothing on the disk moves: links are followed once


def followed(path):
    if PATHS is None:
        return os.path.realpath(path)
    if path not in PATHS:
        PATHS[path] = os.path.realpath(path)
    return PATHS[path]


# the folders a protected place can be reached by, under the names the program itself reads them by
PLACE_NAMES = ("HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_PLUGIN_ROOT", "CODEX_HOME", "XDG_CONFIG_HOME", "COPILOT_HOME",
               "GROK_HOME", "HERMES_HOME", "OPENCLAW_HOME", "OPENCLAW_STATE_DIR", "OPENCLAW_CONFIG_PATH", "ZDOTDIR",
               "LOCALAPPDATA", "USERPROFILE")
BY_NAME = re.compile(r"\$(?:\{([A-Za-z_]\w*)(?:(:?[-=?])((?:[^{}]|\$\{[^{}]*\})*))?\}|([A-Za-z_]\w*))")


def by_name(path):
    """A path with the folders it names written out. A name that is not one of ours, or that is not set, stays as it
    is; "${NAME:-other}" is "other" when NAME is not set here."""
    def value(m):
        name, op, other = m.group(1) or m.group(4), m.group(2) or "", m.group(3) or ""
        held = os.environ.get(name)
        if name in PLACE_NAMES and held:
            return held
        if not held and op[-1:] in ("-", "="):
            return by_name(other)
        return m.group(0)
    return BY_NAME.sub(value, path) if "$" in path else path


def abspath(path, cwd):
    path = PWD.sub(lambda m: cwd, path)
    named = (lib.NAMED_AS or [lib.project()])[0]      # what the variable holds in the command's own shell
    path = by_name(path)
    path = os.path.expanduser(path.replace("${CLAUDE_PROJECT_DIR}", named).replace("$CLAUDE_PROJECT_DIR", named))
    path = drive(path)
    return lib.truecase(followed(path if os.path.isabs(path) else os.path.join(cwd, path)))


def ends_script(parts):
    """True when what these begin with, a command or a group in braces, leaves the script."""
    group = bool(parts) and parts[0][0][:1] == ["{"]
    for words, _, _ in parts:
        if {"exit", "return"} & set(words[:2]):
            return True
        if not group or "}" in words:
            return False
    return False


# ---------- opening a program that is about to run ----------
LEVELS = 4           # files deep: a command opens a file, which starts another, and so on
MOST = 30            # files and started lines opened for one command
# (the flags that carry the program in the command itself, the flags that take a value of their own)
LANGUAGES = {"py": (("-c",), ("-W", "-X")), "js": (("-e", "--eval", "-p", "--print"), ("-r", "--require", "--import", "--loader")),
             "rb": (("-e",), ("-r", "-I", "-C", "-E")), "pl": (("-e", "-E"), ("-I", "-M"))}
NAMED_FOR = {"python": "py", "pypy": "py", "node": "js", "nodejs": "js", "bun": "js", "deno": "js", "tsx": "js", "ts-node": "js",
             "ruby": "rb", "perl": "pl"}
ENDINGS = {".py": "py", ".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".rb": "rb", ".pl": "pl"}
READ_AS = {"py": "python3", "js": "node", "rb": "ruby", "pl": "perl"}
HANDED = ("uv", "poetry", "pipenv", "pdm", "rye", "hatch")          # "uv run x.py" runs x.py
UNKNOWN = "$UNKNOWN"             # what a program builds while it runs


class Script(str):
    """The text of a program file, handed on the way code written in the command is; .path says which file and
    .argv the words it was handed."""
    path, kind, argv = "", "", ()


def new_book():
    """What one reading of a command has opened, and what it could not."""
    return {"left": MOST, "opened": [], "shut": [], "made": {}, "written": {}}


TEXTS = {"py": r"""(?P<s>\"\"\"[\s\S]*?\"\"\"|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(?P<c>\#[^\n]*)""",
         "js": r"""(?P<s>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|(?P<c>//[^\n]*|/\*[\s\S]*?\*/)""",
         "rb": r"""(?P<s>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\\n])*`)|(?P<c>(?<![$\\])\#[^\n]*)"""}
TEXTS["pl"] = TEXTS["rb"]


def uncommented(code, kind):
    """(the code with its comments blanked, the places of its strings)."""
    strings = []

    def one(m):
        if m.group("c") is not None:
            return " " * len(m.group(0))
        strings.append(m.span())
        return m.group(0)
    return re.sub(TEXTS.get(kind) or TEXTS["py"], one, code), strings


def quoted_at(strings, at):
    """strings: the places of a program's strings, in the order they stand, none inside another."""
    n = bisect.bisect_left(strings, (at,))
    return n > 0 and strings[n - 1][0] < at < strings[n - 1][1]


STARTS = later(r"""(?<![\w$])(?:os\.(?:system|popen)|subprocess\.(?:run|call|check_call|check_output|Popen|getoutput|getstatusoutput)|"""
                    r"""(?:child_process(?:['"]\))?\.)?(?:execSync|execFileSync|spawnSync|execFile|spawn)|child_process(?:['"]\))?\.exec|"""
                    r"""IO\.popen|Kernel\.system|Open3\.\w+|(?<![.])(?:system|exec|popen|qx|check_output|check_call|Popen))(?![\w])[ \t]*""")
BACKTICKS = later(r"`((?:\\.|[^`\\\n])+)`")
LITERAL = later(r"""\s*[rbuf]{0,2}("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)""", re.I)


def inside_brackets(code, at):
    """What stands between the bracket at this place and the one that closes it."""
    depth, quote, k = 0, "", at
    while k < len(code) and k - at < 4000:
        c = code[k]
        if quote:
            if c == "\\":
                k += 1
            elif c == quote:
                quote = ""
        elif c in "\"'`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if not depth:
                return code[at + 1:k]
        k += 1
    return code[at + 1:k]


def word_of(text):
    """A string literal's value; what is put into it while running is unknown."""
    body = text[1:-1]
    if text[0] == "`" or re.match(r"[^\"']*f", text[:0]):
        body = re.sub(r"\$\{[^}]*\}", UNKNOWN, body)
    return re.sub(r"\\(.)", r"\1", body)


def given(text, code, seen=()):
    """The words of the first argument of a call that starts a program, or None when they cannot be read."""
    m = LITERAL.match(text)
    if m:
        first = word_of(m.group(1))
        if re.match(r"\s*f", text, re.I):
            first = re.sub(r"\{[^}]*\}", UNKNOWN, first)
        rest = text[m.end():]
        if re.match(r"\s*[+%.]\s*[\w\"'$(]", rest):             # joined with something while running
            return [first + " " + UNKNOWN]
        more = re.match(r"\s*,\s*(\[)", rest)
        if more:                                               # spawn("git", ["push"])
            return [first] + listed_words(inside_brackets(rest, more.start(1)))
        words = []
        while True:                                            # system "rm", "-rf", "x"
            n = re.match(r"\s*,", rest)
            v = n and LITERAL.match(rest[n.end():])
            if not v:
                return [first] + words if words else first
            words.append(word_of(v.group(1)))
            rest = rest[n.end() + v.end():]
    text = text.lstrip()
    if text.startswith("["):
        return listed_words(inside_brackets(text, 0))
    name = re.match(r"\*?([A-Za-z_$][\w$]*)\s*(?:$|[,)])", text)
    if name and name.group(1) not in seen:
        found = re.search(r"(?m)(?:^|[;{]\s*)\s*(?:const |let |var |my )?%s\s*=(?!=)\s*(.+)$" % re.escape(name.group(1)), code)
        if found:
            return given(found.group(1), code, seen + (name.group(1),))
    return None


def listed_words(body):
    words = []
    for item in re.findall(r"""(?:[^,"'`\[\](){}]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|\([^()]*(?:\([^()]*\))?\)|\[[^\[\]]*\])+""", body):
        m = LITERAL.match(item)
        if item.strip():
            words.append(word_of(m.group(1)) if m and not item[m.end():].strip() else UNKNOWN)
    return words


def started(code, kind):
    """The command lines a program starts, as far as its text shows them."""
    code, strings = uncommented(code, kind)
    out = []
    for m in STARTS.finditer(code):
        if quoted_at(strings, m.start() + len(m.group(0).rstrip()) - 1):     # "require('child_process').exec" is no string
            continue
        at = m.end()
        if code[at:at + 1] == "(":
            text = inside_brackets(code, at)
        elif code[at:at + 1] in ("\"", "'", "["):
            text = code[at:].split("\n")[0].split(";")[0]
        else:
            continue
        words = given(text, code)
        if words is None:
            out.append(UNKNOWN)
        elif isinstance(words, str):
            out.append(words)
        elif words:
            out.append(" ".join(shlex.quote(w) if w != UNKNOWN else w for w in words))
    if kind in ("rb", "pl"):
        out += [m.group(1) for m in BACKTICKS.finditer(code)
                if not any(a < m.start() < b - 1 for a, b in strings)]
    return out


def language(verb):
    return NAMED_FOR.get(re.sub(r"[\d.]+$", "", verb))


def program_of(verb, words, cwd):
    """(language, path as written, whether it was handed to an interpreter), or None. words[0] is the program."""
    args = words[1:]
    if verb in HANDED and args[:1] == ["run"]:
        rest = args[1:]
        while rest and rest[0].startswith("-"):
            rest = rest[1:]
        if not rest:
            return None
        return program_of(os.path.basename(rest[0]), rest, cwd) or (
            ("py", rest[0], True) if rest[0].endswith(".py") else None)
    if verb in ("npx", "bunx") or verb == "bun" and args[:1] == ["run"]:
        rest = [a for a in args[1 if verb == "bun" else 0:] if not a.startswith("-")]
        if rest and language(rest[0]):
            return program_of(rest[0], args[args.index(rest[0]):], cwd)
        return ("js", rest[0], True) if rest and os.path.splitext(rest[0])[1] in ENDINGS else None
    if verb in ("dash", "ksh"):
        name = next((a for a in args if not a.startswith("-")), None)
        return ("sh", name, True) if name else None
    kind = language(verb)
    if not kind or "/" in words[0] and os.path.splitext(words[0])[1] in ENDINGS:
        if "/" not in words[0]:
            return None
        ending = ENDINGS.get(os.path.splitext(words[0])[1])
        head, path = b"", abspath(words[0], cwd)
        try:
            if os.path.isfile(path):            # a named pipe would be waited on
                with open(path, "rb") as f:
                    head = f.readline(200)
        except OSError:
            pass
        bang = re.match(rb"#!\s*(?:\S*/)?(?:env\s+(?:-\S+\s+)*)?([A-Za-z_-]+)", head)
        found = language(bang.group(1).decode("ascii", "replace")) if bang else ending
        return (found, words[0], True) if found else None
    inline, values = LANGUAGES[kind]
    k = 0
    while k < len(args):
        a = args[k]
        if a in inline or kind != "js" and re.match(r"-[A-Za-z]*%s$" % inline[0][1], a):
            return None                       # the program is in the command itself, and read there
        if kind == "py" and a == "-m":
            name = args[k + 1].replace(".", "/") if len(args) > k + 1 else ""
            for path in (name + ".py", name + "/__main__.py"):
                if name and os.path.isfile(os.path.join(cwd, path)):
                    return kind, path, True
            return None
        if a in values:
            k += 2
            continue
        if a.startswith("-") or a == "run" and verb in ("deno", "bun"):
            k += 1
            continue
        return kind, a, True
    return None


# ---------- a text that cannot be read to its end ----------
# bash runs line by line: with a quote left open in the last line, the lines above it have run before bash complains,
# while the reader gives up on the whole text. So those lines are judged by themselves too. This only adds.
INNER = later(r"\b(?:ba|z|da|k)?sh\b|\beval\b|<<")      # a shell inside the line may hold the open quote
# what a shell pairs up; a quote, or a backslash, with nothing to close it is where it stops
TOKEN = later(r"""(?P<open>\\(?=\r?\n?\Z))|\\[\s\S]|\$'[^'\\]*(?:\\[\s\S][^'\\]*)*'|'[^']*'|"[^"\\]*(?:\\[\s\S][^"\\]*)*"|"""
              r"""(?<![^\s;&|()])#[^\n]*|(?<!<)<<(?!<)-?[ \t]*(?P<until>""" + END_WORD + r""")|(?P<line>\n)|(?P<lone>['"])""")
# the bounds of a second reading, which keeps the check within the hook's time
LONG_LINES, LONG_CHARS = 400, 12000
def reads(text, *how, **more):
    """True when commands() reads the text to its end."""
    try:
        list(commands(text, *how, **more))
        return True
    except ValueError:
        return False


def too_long_to_split(cmd):
    return len(cmd) > LONG_CHARS or cmd.count("\n") > LONG_LINES


def before_the_break(cmd):
    """The whole lines above the first quote or closing backslash that nothing closes, or "". Read once through."""
    at, until = 0, []
    while True:
        m = TOKEN.search(cmd, at)
        if not m:
            return ""
        at = m.end()
        if m.group("open") is not None or m.group("lone"):
            return cmd[:max(cmd.rfind("\n", 0, m.start()), 0)]
        if m.group("until"):
            until.append(end_word(m.group("until")))
        elif m.group("line"):
            for word in until:                  # the here-documents' own text pairs nothing
                end = re.compile(r"(?m)^\t*%s\r?$" % re.escape(word)).search(cmd, at)
                at = end.end() + 1 if end else at
            until = []


RUNS_OF = {}       # (a file's text, its folder): every check opens the file again


def what_runs(cmd, *how, **more):
    """The texts to judge for one that cannot be read: the lines above the break, and where there are none to be
    had, or the reader gives up on the whole text, the text with its quotes taken out."""
    above = before_the_break(cmd)
    if not (above.strip() and reads(above, *how, **more)):
        above = ""
    bare = re.sub(r"""["']|\\+(?=\s*\Z)""", " ", cmd) if not reads(cmd, *how, **more) else ""
    alone = ""
    if not above and bare and not reads(bare, *how, **more) and not too_long_to_split(cmd):
        # nothing else to take: each line that reads by itself is judged, so one odd line hides no other
        alone = "\n".join(line for line in cmd.split("\n") if reads(line, *how, **more))
    return [x for x in (above, bare, alone) if x]


SUBSTITUTED = later(r"\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`")


def opened(words, verb, cwd, depth, level, book, env={}, piped=""):
    """The commands a program file or a recipe would run, one level down."""
    import ahead
    if level >= LEVELS or book["left"] <= 0:
        if program_of(verb, words, cwd) or verb in SHELLS + ("make", "gmake") or "/" in words[0]:
            book["shut"].append((" ".join(words)[:200], "too deep or too many to open", ""))
        return
    handed = ps_handed(words, verb)
    if handed:
        yield from ps_opened(handed, cwd, level, book)
        return
    if book["made"]:                    # a copy this line makes is not there yet: what it is a copy of is read
        at = next((k for k, w in enumerate(words) if k and not w.startswith("-")), 0)
        words = [copy_of(w, cwd, book["made"]) if k in (0, at) else w for k, w in enumerate(words)]
    program = program_of(verb, words, cwd) or run_as_it_is(words, cwd)
    if program and program[0] == "raw":
        path = abspath(program[1], cwd)
        book["shut"].append((program[1], "it is not text" if os.path.isfile(path) else "the file is not there yet", head_of(path)))
        return
    name = program[1] if program else next((w for w in words[1:] if not w.startswith("-")), None) \
        if verb in SHELLS or verb in ("source", ".") else words[0]
    argv = words[words.index(name) + 1:] if name in words else []
    if program and program[0] != "sh":
        yield from open_program(program[0], program[1], cwd, level, book, argv, env, piped)
        return
    try:
        if program:
            path = abspath(program[1], cwd)
            body = ahead.script_text(path, True)
            texts = [(body, cwd, path)] if body else []
        else:
            unread_before = len(ahead.UNREAD)
            texts = ahead.inside(words, cwd)
            if len(ahead.UNREAD) > unread_before:
                book["shut"].append((" ".join(words)[:200], "it could not be read", ""))
        if not texts and (program or verb in SHELLS or verb in ("source", ".")):
            name = program[1] if program else next((a for a in words[1:] if not a.startswith("-")), None)
            if name and not any(re.fullmatch(r"-[a-z]*[cn]", a) for a in words[1:]) and not under(abspath(name, cwd), lib.PLUGIN):
                why = "it could not be read" if os.path.isfile(abspath(name, cwd)) else "the file is not there yet"
                book["shut"].append((name, why, head_of(abspath(name, cwd))))
        for text, folder_, *script in texts:
            if script and argv:
                text = filled(text, argv)
            if script and env:
                text = "".join("%s=%s\n" % (k, shlex.quote(v)) for k, v in env.items()) + text
            book["left"] -= 1
            if script:
                book["opened"].append((script[0], text, "sh"))
            try:
                yield from commands(text, folder_, 1, *script, level=level + 1, book=book)
                # a quote inside "$( )" or `...` may pair with one far below: read once more with each taken for one word
                short, more = text, script and ("$(" in text or "`" in text)
                while more:
                    short, more = SUBSTITUTED.subn("X", short)
                if short != text and not reads(short, folder_, 1, *script, level=level + 1):
                    for part in what_runs(short, folder_, 1, *script, level=level + 1):
                        yield from commands(part, folder_, 1, *script, level=level + 1, book=book)
            except ValueError:
                ahead.unread(" ".join(words))
                book["shut"].append((" ".join(words)[:200], "it cannot be read as shell commands", text))
                if "\n" in text.strip():                     # its upper lines still run; read once, then kept
                    if (text, folder_) not in RUNS_OF:        # by the text itself, so a changed file is read again
                        RUNS_OF[text, folder_] = what_runs(text, folder_, 1, *script, level=level + 1)
                    for part in RUNS_OF[text, folder_]:
                        try:
                            yield from commands(part, folder_, 1, *script, level=level + 1, book=book)
                        except ValueError:
                            pass
    except Exception as e:
        lib.log("guard", "error", "%s: %s" % (type(e).__name__, e))
        ahead.unread(" ".join(words))
        book["shut"].append((" ".join(words)[:200], "it could not be opened", ""))


# in a shell script: a comment, a single-quoted text or a function's body, where "$1" is not the script's own; or "$1"
POSITIONAL = later(r"""(?m)(?P<skip>(?<![^\s;])\#[^\n]*$|'[^'\n]*'|\(\)\s*\{[^{}]*(?:\$\{[^}]*\}[^{}]*)*\})|"""
                        r"""(?P<q>")?\$(?:(?P<n>[1-9@*])|\{(?P<b>[1-9@*])(?::?-[^}]*)?\})(?(q)")""")


def filled(text, argv):
    """A shell script's text with the words it is handed put where it names them."""
    def one(m):
        if m.group("skip") is not None:
            return m.group(0)
        n = m.group("n") or m.group("b")
        if n in "@*":
            return " ".join(shlex.quote(a) for a in argv)
        return shlex.quote(argv[int(n) - 1]) if int(n) <= len(argv) else m.group(0)
    return POSITIONAL.sub(one, text)


ZSH_LINE = later(r"(?<![\w.-])zsh\b[^;|&]*\s-[a-z]*c\b")
TAKES = later(r"sys\.argv|\bargparse\b|\bclick\b|\bfileinput\b|process\.argv|\byargs\b|\bARGV\b")


OPENS_TO_WRITE = later(r"""\bopen\s*\([^\n]*,\s*(?:mode\s*=\s*)?['"][wax]""")


def handed(script, where):
    """The names a program that takes its words from the command may write, move or remove: worked out from its
    code, or else every word it is handed."""
    argv = list(script.argv)
    if not argv:
        return []
    code, _ = uncommented(script, script.kind)
    if not TAKES.search(code) or not (CODE_WRITES.search(code) or DOES.search(code) or OPENS_TO_WRITE.search(code)):
        return []
    if script.kind in ("py", "js"):
        import targets
        found = targets.written(str(script), [script.path] + argv, script.path, script.kind == "py", where)
        if found is not None:
            return found
    return [a.split("=", 1)[1] if a.startswith("-") else a for a in argv if not a.startswith("-") or "=" in a]


# what only passes text along: the files it names are what comes out of it
PASSES = ("cat", "sed", "head", "tail", "awk", "grep", "sort", "tr", "tee")
FROM_CAT = later(r"""(?<![\w.-])(?:(bash|sh|zsh)\s+(?:-c\s+)?|(eval)\s+)"\$\(\s*cat\s+([^()$|;&<>"]+?)\s*\)"|"""
                      r"""(?<![\w.-])(bash|sh|zsh|source|\.|python3?|node|ruby|perl)\s+<\(\s*(?:cat|head|tail|sed\s+(?:'[^']*'|[^'\s]+))\s+([^()$|;&<>]+?)\s*\)""")


def from_cat(line):
    """'bash <(cat x)', 'bash -c "$(cat x)"' and 'eval "$(cat x)"' run x."""
    return FROM_CAT.sub(lambda m: "%s %s" % (m.group(4), m.group(5)) if m.group(4) else
                        "%s %s" % (m.group(1) or "source", m.group(3)), line)


def runs_a_program(word):
    base = os.path.basename(word)
    return base in SHELLS + ("make", "gmake") or bool(language(base)) or "/" in word or os.path.splitext(base)[1] in ENDINGS


def reads_stdin(verb, args):
    """A shell or an interpreter that takes its program from what is piped to it."""
    if not (verb in SHELLS or language(verb)) or {"-c", "-e", "-m"} & set(args):
        return False
    return "-s" in args or all(a.startswith("-") for a in args)


def on_input(verb, args, segment, fed, piped, before):
    """The words as they would run, when Python takes its program from a file put on its input or piped to it."""
    if segment[:1] == ["<"] and len(segment) > 2:          # the file named first, then the command
        verb, args = os.path.basename(segment[2]), segment[3:]
        segment = segment[:2]
    if not re.match(r"(python|pypy|py)[\d.]*(\.exe)?$", verb):
        return None
    files = [segment[k + 1] for k, w in enumerate(segment[:-1]) if w == "<"]
    rest = list(args)
    for f in files:
        with contextlib.suppress(ValueError):
            rest.remove(f)
    if files and "0" in rest:
        rest.remove("0")
    if not files and fed:
        files = [item for kind, item in piped if kind != "text"]
        if not files and before:
            files = [a for a in before[1] if a.endswith(".py")]
    k = 0
    while k < len(rest) and rest[k].startswith("-") and rest[k] not in ("-", "-c", "-m"):
        k += 2 if rest[k] in ("-W", "-X") else 1
    if not files or rest[k:] and rest[k] != "-":
        return None
    return verb, [files[-1]] + rest[k + 1:]


def copy_of(word, cwd, made):
    """The file a word's file will be a copy of, also inside a copied folder; else the word."""
    path = abspath(word, cwd)
    for dest, original in made.items():
        found = original if path == dest else None
        if not found and os.path.isdir(original) and under(path, dest):
            found = os.path.join(original, os.path.relpath(path, dest))
        if found:                     # with "/": a program run by its path is told by it, also on Windows
            return found.replace(os.sep, "/")
    return word


def names_from(before, cwd):
    """The names a pipe hands to xargs: what echo says, what ls or find list."""
    if not before:
        return []
    verb, args = before
    if verb in ("echo", "printf"):
        return [w for a in args for w in a.replace("\\n", " ").split() if not w.startswith("-") and "%" not in w]
    if verb in ("ls", "find"):
        return listing(verb, args, cwd)
    if verb == "cat":                                        # a list of names kept in a file
        return [w for a in args if os.path.isfile(abspath(a, cwd)) and os.path.getsize(abspath(a, cwd)) < 4000
                for w in lib.read(abspath(a, cwd)).split()]
    return []


def piped_on(verb, args, cwd, source):
    """What this command puts into a pipe, as far as it is known: ("text", it) or files that hold it."""
    if verb in ("echo", "printf"):
        return [("text", printed(verb, args))]
    if verb not in PASSES:
        return []
    files = [a for a in args if not a.startswith("-") and os.path.isfile(abspath(a, cwd))]
    return source if verb == "tee" or not files else [("file", f) for f in files]


def copies(verb, args, targets, cwd, source, made, written=None):
    """Keep in "made" which file each copy, move or written-out file of this command will hold."""
    pairs = []
    if verb in ("cp", "mv", "install", "ln", "rsync", "ditto"):
        names_ = [a for a in args if not a.startswith("-")]
        if len(names_) > 1:
            dest = abspath(names_[-1], cwd)
            pairs = [(a, destination(abspath(a, cwd), dest)) for a in names_[:-1]]
    elif targets or verb == "tee":
        found = [f for kind, f in piped_on(verb, args, cwd, source) if kind == "file"][:1]
        outs = [t for t, _ in targets] + ([a for a in args if not a.startswith("-")] if verb == "tee" else [])
        pairs = [(f, abspath(t, cwd)) for f in found for t in outs]
    for name, dest in pairs:
        path = abspath(name, cwd)
        original = made.get(path) or (path if os.path.exists(path) else name if name in PROGRAMS else None)
        if written is not None and path in written:          # a copy of a file this line wrote holds the same
            written[dest] = written[path]
        if original and original != dest:
            made[dest] = original


# a JavaScript file's own files: require("./x"), from "./x", import("./x")
LOADS = later(r"""(?:\brequire\s*\(\s*|\bfrom\s+|\bimport\s*\(?\s*)['"](\.{1,2}/[^'"\n]+)['"]""")


def loaded(body, path):
    code, _ = uncommented(body, "js")
    for name in LOADS.findall(code)[:10]:
        base = os.path.join(os.path.dirname(path), name)
        found = next((base + e for e in ("", ".js", ".mjs", ".cjs", ".ts", "/index.js") if os.path.isfile(base + e)), None)
        if found and os.path.splitext(found)[1] in ENDINGS:
            yield found


def given_in(code, env, piped):
    """The program with what the command itself sets or pipes to it put where it asks for it."""
    for name, value in env.items():
        n, put = re.escape(name), repr(value)
        code = re.sub(r"""os\.(?:environ\.get|getenv)\(\s*['"]%s['"][^()]*\)|os\.environ\[\s*['"]%s['"]\s*\]|"""
                      r"""process\.env\.%s\b|process\.env\[\s*['"]%s['"]\s*\]""" % (n, n, n, n), lambda m: put, code)
    if piped:
        put = repr(piped)
        code = re.sub(r"sys\.stdin\.read(?:line)?\(\)(?:\.r?strip\(\))?|(?<![\w.])input\(\)", lambda m: put, code)
    return code


def head_of(path):
    """The start of a file that could not be read as a program, to look for the names it holds."""
    import ahead
    try:
        if not os.path.isfile(path):
            return ""
        with open(path, "rb") as f:
            return f.read(ahead.LIMIT * 5).decode("utf-8", "replace")
    except OSError:
        return ""


def run_as_it_is(words, cwd):
    """("raw", path, True) for a file run by its own path that is not there, or is not text. A program of the
    system's own is not this project's."""
    if "/" not in words[0] or re.search(r"[$`]", words[0]):
        return None
    path = abspath(words[0], cwd)
    if under(path, lib.PLUGIN) or not any(under(path, r) for r in (lib.project(), os.path.realpath("/tmp"))):
        return None
    return ("raw", words[0], True) if not os.path.isfile(path) or "\0" in head_of(path)[:4000] else None


# besides the rule files and key files, what a program that cannot be followed should not be near
NEAR = later(r"(?<![\w-])\.(?:ssh|aws)(?![\w-])|\.git[/\\]hooks")
AWAY_DELETE = later(r"\brm\s+-\w*[rf]\w*\s+[\"']?(?:/|~|\.\.)")
# a call that removes, moves or writes a file
DOES = later(r"""\b(?:rmtree|os\.(?:remove|unlink|rename|replace|rmdir)|rmSync|unlinkSync|rm_rf|remove_tree|writeFileSync|"""
                  r"""writeFile|unlink)\b[ \t]*(?=[( \t])""")


def names_protected(text):
    return bool(protected_named(text) or backstop.KEY_NAMES.search(text) or NEAR.search(text))


def built_path(code, kind):
    """True when a file is removed, moved or written under a name the program makes while it runs."""
    code, strings = uncommented(code, kind)
    for m in DOES.finditer(code):
        if quoted_at(strings, m.start()):
            continue
        said = inside_brackets(code, m.end()) if code[m.end():m.end() + 1] == "(" else code[m.end():].split("\n")[0]
        first = said.split(",")[0]
        if LITERAL.fullmatch(first.strip()) and not re.search(r"\$\{|^\s*f", first):
            continue
        name = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*", first)
        if name and re.search(r"(?m)\b%s\s*=\s*[\"'][^\"'\n]*[\"']\s*;?\s*$" % name.group(1), code):
            continue
        return True
    return False


# the would-it-stop skill's own line, and nothing beside it: one that sets the variable or goes on to more does not fit
WOULD_LINE = later(r"""\s*python3?[ \t]+"\$\{CLAUDE_PLUGIN_ROOT\}/scripts/would\.py"[ \t]+"""
                        r"""(?:'[^']*'|<<'(?P<m>[A-Za-z_]\w*)'[ \t]*\n(?:(?!(?P=m)\n)[^\n]*\n)*?(?P=m))\s*""")


def unseen(cmd, cwd):
    """(what, why) for a program this command runs that cannot be followed and names something protected, or None."""
    if WOULD_LINE.fullmatch(cmd):        # it runs nothing it is handed
        return None
    book = new_book()
    try:
        list(commands(cmd, cwd, book=book))
    except ValueError:
        return None
    for what, why, text in book["shut"]:
        if why in (PS_ENCODED, MADE):   # asked about whatever it names: none of it can be read
            return what, why
        written_here = "\n".join(a or b for a, b in re.findall(r"""'([^']*)'|"([^"]*)\"""", cmd))
        said = text + "\n" + written_here
        if names_protected(cmd + "\n" + text) or ROUGH_GIT.search(said) or ROUGH_DEPLOY.search(said) \
                or AWAY_DELETE.search(said):
            return what, why
    for path, body, kind in book["opened"]:
        if kind != "sh" and built_path(body, kind) and names_protected(uncommented(body, kind)[0]):
            return os.path.basename(path), "it removes or writes under a name it makes while running"
    return None


# the office skill's command as the skill writes it, alone on its line
OPENS = later(r"""node +(?:"([^"$`\\\n]+)"|([^\s"'$`\\;&|<>(){}*?\[]+)) +(?:open|close|welcome) +(?:"[^"$`\\\n]+"|[^\s"'$`\\;&|<>(){}]+)""")


# every folder the skill's programs import, start or read from (roles/ is read, and lies beside office/)
LOADED_FROM = (("office", "src"), ("office", "bin"), ("office", "skill", "office"), ("office", "assets"), ("roles",))


def shipped_office(line, path, cwd):
    """True when the whole command is the office skill's own and every file it can load holds, byte for byte, what
    this plugin ships, in a copy in another folder (the clone the skill is linked from). Each file and each folder on
    the way to it stands there itself: a link would let the program look for its neighbours somewhere else. The name
    and the path say nothing; one changed byte, or one more word on the line, and it is read like any program."""
    said = OPENS.fullmatch(line.strip())
    real = os.path.realpath(path)
    end = os.sep + os.path.join("office", "skill", "office", "office.mjs")
    if not said or abspath(said.group(1) or said.group(2), cwd) != path or not real.endswith(end):
        return False
    root = real[:-len(end)]

    def itself(rel):
        parts = rel.split(os.sep)
        return not any(os.path.islink(os.path.join(root, *parts[:k + 1])) for k in range(len(parts)))

    def same(rel):
        with open(os.path.join(lib.PLUGIN, rel), "rb") as a, open(os.path.join(root, rel), "rb") as b:
            return itself(rel) and a.read() == b.read()

    try:
        for part in LOADED_FROM:
            if part == ("roles",) and not os.path.lexists(os.path.join(root, "roles")):
                continue            # the README's lines copy office/ alone: nothing there to load
            for top, _, names in os.walk(os.path.join(lib.PLUGIN, *part)):
                if not all(same(os.path.relpath(os.path.join(top, n), lib.PLUGIN)) for n in names):
                    return False
            # a package file of the copy's own would change how node reads the programs beside it
            for top, _, names in os.walk(os.path.join(root, *part)):
                if "package.json" in names:
                    return False
        return same(os.path.join("office", "package.json")) and same(end.lstrip(os.sep))
    except OSError:
        return False


def open_program(kind, name, cwd, level, book, argv=(), env={}, piped=""):
    """A program in Python, JavaScript, Ruby or Perl: its text, read like code written in the command, and
    what it starts."""
    import ahead
    if re.search(r"[$`]", name) or name in ("-", "/dev/stdin"):
        if name != "-":
            book["shut"].append((name, "its path is built while running", ""))
        return
    path = abspath(name, cwd)
    if under(path, lib.PLUGIN) or kind == "js" and not env and shipped_office(book.get("line", ""), path, cwd):
        return
    if not os.path.isfile(path):
        book["shut"].append((name, "the file is not there yet", ""))
        return
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        raw = f.read(ahead.LIMIT * 5)
    if size > ahead.LIMIT or b"\0" in raw:
        ahead.unread(os.path.basename(path))
        book["shut"].append((name, "it is too large or not text", raw.decode("utf-8", "replace")))
        return
    body = Script(given_in(raw.decode("utf-8", "replace"), env, piped))
    body.path, body.kind, body.argv = path, kind, list(argv)
    book["left"] -= 1
    book["opened"].append((path, body, kind))
    yield READ_AS[kind], ["-c" if kind == "py" else "-e", body], [], cwd, "", False, []
    yield from run_lines(body, kind, cwd, level, book)
    for other in loaded(body, path) if kind == "js" else ():
        if level < LEVELS and book["left"] > 0 and other not in [p for p, *_ in book["opened"]]:
            yield from open_program(kind, other, cwd, level + 1, book, (), env)


def run_lines(code, kind, cwd, level, book):
    """The command lines a program starts, read like typed ones. A change or a delete aimed at something the
    program makes up while running is not guessed at."""
    for line in started(code, kind):
        if book["left"] <= 0:
            book["shut"].append((line[:200], "too many to open", code))
            return
        book["left"] -= 1
        head = os.path.basename((line.split() or [""])[0])
        if line.startswith(UNKNOWN) or UNKNOWN in line and (head in CHANGERS + ("find",)):
            book["shut"].append((line[:200].replace(UNKNOWN, "..."), "what it starts is built while running", code))
            continue
        try:
            yield from commands(line, cwd, 1, level=level + 1, book=book)
        except ValueError:
            book["shut"].append((line[:200], "what it starts cannot be read", code))


SEEN = {}          # one check reads the same line many times: what it was found to run, kept until the next check


def commands(cmd, cwd, depth=0, script=None, level=0, book=None):
    """read_line's answer, worked out once for a line that nobody else is inside of. Whatever goes wrong in the reading
    is a ValueError here, so that it counts as "cannot be read"; the time limit's ring goes through as it is."""
    if book is not None or depth or script is not None or level or type(cwd) is not str:
        try:
            yield from read_line(cmd, cwd, depth, script, level, book)
        except Exception as e:
            if isinstance(e, ValueError) or type(e).__name__ == "Late":
                raise
            raise ValueError("%s: %s" % (type(e).__name__, e)) from e
        return
    if (cmd, cwd) not in SEEN:
        found, failed = [], None
        try:
            for one in read_line(cmd, cwd):
                found.append(one)
        except Exception as e:
            if type(e).__name__ == "Late":
                raise
            failed = e
        SEEN[cmd, cwd] = found, failed
    found, failed = SEEN[cmd, cwd]
    for verb, args, targets, where, here, xargs, lead in found:
        yield verb, list(args), list(targets), where, here, xargs, list(lead)
    if failed:
        error = ValueError(*failed.args)
        error.found = [(v, list(a), list(t), w, h, x, list(lead)) for v, a, t, w, h, x, lead in found]
        raise error


# a program's name asked of the shell itself, where the answer is the name: "$(command -v git)", "`which rm`"
NAMED = later(r"""(?<![=])(?<!=")\$\(\s*(?:echo|command\s+-v|which|type\s+-[pP])\s+([\w./-]+)\s*\)|`\s*(?:echo|command\s+-v|which|type\s+-[pP])\s+([\w./-]+)\s*`""")
# "source <(echo x)" and "bash <(printf x)" run what is printed
PRINTED_TO = later(r"""(?<![\w./-])(bash|sh|zsh|source|\.)[ \t]+<\(\s*((?:echo|printf)[ \t]+(?:'[^']*'|"[^"$`]*"|[^'"()<>|;&$`])*)\)""")
RAN_PRINTED = later(r"""(?<![\w./-])(?:eval|(?:bash|sh|zsh)[ \t]+-c)[ \t]+"\$\(\s*((?:echo|printf)[ \t]+(?:'[^']*'|[^'"()<>|;&$`])*)\)\"""")
RAN_DECODED = later(r"""(?<![\w./-])(?:eval|(?:bash|sh|zsh)[ \t]+-c)[ \t]+"?\$\([^()]*\b(?:base64|base32|xxd|rev|uudecode)\b""")
# the words after a program or subcommand that cannot be read which make it worth a question
HARSH = (r"""(?:--force\b|--mirror\b|--delete\s|-D\s|--hard\b|origin\s+(?:main|master)\b|push\b[^;&|\n]*\s(?:-f\b|\+\w)|"""
         r"""branch\s+-D\b|reset\s+--hard\b|checkout\s+(?:\.|--\s)|clean\s+-\w*f|-\w*(?:rf|fr)\w*\s+(?:/|~|\.\.)|~/\.ssh/)""")
UNREAD_WORD = r"""(?:\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|\$\{?[A-Za-z_]\w*\}?)"""
# such a word where a program's name stands, or where git's subcommand stands
UNREAD_RUN = later(r"""(?:^|[;&|({]|\bthen\b|\bdo\b)\s*(?:git\s+)?(""" + UNREAD_WORD + r""")(?=[ \t])[^;&|\n]{0,300}?(?<=[ \t])""" + HARSH)
DECODERS = ("base64", "base32", "xxd", "rev", "tr", "sed", "awk", "openssl", "gpg", "uudecode", "zcat", "gunzip")
DANGER = later(r"""git|push|\brm\b|delete|reset|clean|checkout|restore|merge|deploy|publish|\.ssh|RULES|rulestop|\.claude""")
DECODES = later(r"""b64decode|b32decode|b85decode|fromhex|unhexlify|codecs\.decode|\[::-1\]|\batob\s*\(|Buffer\.from\([^)]*(?:base64|hex)""")
RUNS_IT = later(r"""os\.system|os\.popen|subprocess\.|execSync|execFileSync|spawnSync|(?<![.\w])(?:exec|eval|system)\s*\(""")
AWK_RUNS = later(r"""system\s*\(\s*"((?:\\.|[^"\\])*)"\s*\)|\|\s*"((?:\\.|[^"\\])*)"|"((?:\\.|[^"\\])*)"\s*\|\s*getline""")
SED_RUNS = later(r"""(?:^|;|\n)\s*(?:\d+|\$|/(?:\\.|[^/\\])*/)?\s*e[ \t]+([^;\n]+)""")
SED_PUTS = later(r"""(?:^|;)\s*s([/|#,])(?:\\.|(?!\1)[^\\])*\1((?:\\.|(?!\1)[^\\])*)\1[gpi\d]*e""")     # s///e runs what it puts
# names a copy or a link of which is still that program
PROGRAMS = ("git", "rm", "mv", "cp", "gh", "curl", "bash", "sh") + TOOLS


def made_up(book, what, text=""):
    book["shut"].append((what[:200], MADE, text))


def printed(verb, args):
    """What echo or printf puts out, as far as the words say."""
    if verb == "echo":
        while args and args[0] in ("-e", "-n", "-E", "-ne", "-en"):
            args = args[1:]
        return " ".join(args).replace("\\n", "\n").replace("\\t", "\t")
    args = (args[1:] if args[:1] == ["--"] else args)[:200]
    if not args:
        return ""
    form, rest = args[0].replace("\\n", "\n").replace("\\t", "\t"), list(args[1:])
    holes = len(re.findall(r"%[sbqd]", form))
    out = []
    for _ in range(max(1, -(-len(rest) // holes)) if holes else 1):
        out.append(re.sub(r"%[sbqd]", lambda m: rest.pop(0) if rest else "", form))
    return "".join(out)


def disk_text(path):
    try:
        if os.path.isfile(path) and os.path.getsize(path) < 100000:
            return lib.read(path)
    except (OSError, ValueError):
        pass
    return ""


def keeps(verb, args, targets, here, source, cwd, book):
    """Keep what this command writes into a file, so that running that file later in the line is read."""
    outs = [(t, more) for t, more in targets if t != "/dev/null"]
    if verb == "tee":
        outs += [(a, any(f in args for f in ("-a", "--append"))) for a in args if not a.startswith("-") and a != "/dev/null"]
    if not outs:
        return
    files = [a for a in args if not a.startswith("-")]
    piped_text = "\n".join(item for kind, item in source if kind == "text")
    text = None
    if verb in ("echo", "printf"):
        text = printed(verb, args)
    elif verb == "tee" or verb == "cat" and not files:
        text = here or piped_text or None
    elif verb == "cat":
        text = "\n".join(book["written"].get(abspath(f, cwd)) or disk_text(abspath(f, cwd)) for f in files) or None
    for name, more in outs:
        if re.search(r"[$`*?]", name):
            continue
        path = abspath(name, cwd)
        if text is None:
            book["written"].pop(path, None)
        else:
            before = book["written"].get(path, disk_text(path)) if more else ""
            book["written"][path] = (before + "\n" if before else "") + text


def recipes(text, args):
    """The lines of a written Makefile that the targets asked for would run."""
    rules, names, first = {}, [], None
    for line in text.split("\n"):
        if line.startswith("\t"):
            for n in names:
                rules[n][1].append(line.strip().lstrip("@-+"))
            continue
        m = re.match(r"([^\s:=#][^:=#]*):(?!=)\s*([^;#]*)(?:;(.*))?", line)
        names = m.group(1).split() if m else []
        for n in names:
            entry = rules.setdefault(n, [[], []])
            entry[0] += m.group(2).split()
            if m.group(3):
                entry[1].append(m.group(3).strip())
            first = first or (None if n.startswith(".") else n)
    skip = {k + 1 for k, a in enumerate(args) if a in ("-f", "-C", "--file")}
    todo = [a for k, a in enumerate(args) if k not in skip and not a.startswith("-") and "=" not in a] or [first]
    seen, out = set(), []
    while todo and len(seen) < 50:
        n = todo.pop(0)
        if n in rules and n not in seen:
            seen.add(n)
            todo = rules[n][0] + todo
            out += rules[n][1]
    return "\n".join(out)


def run_written(words, verb, cwd, level, book, env, piped):
    """The commands of a file this same line wrote, when this command runs it; else None."""
    if not book["written"] or not words:
        return None
    make = verb in ("make", "gmake")
    if make:
        name = next(iter(flag_values(words[1:], "f", "--file")), "Makefile")
    elif "/" in words[0] and abspath(words[0], cwd) in book["written"]:
        name = words[0]
    elif verb in SHELLS + ("source", ".") or language(verb):
        if any(re.fullmatch(r"-[a-z]*[ce]", a) for a in words[1:]):
            return None
        name = next((a for a in words[1:] if not a.startswith("-") and a != "run"), None)
    else:
        return None
    path = abspath(name, cwd) if name else None
    if path not in book["written"] or level >= LEVELS or book["left"] <= 0:
        return None
    text, argv = book["written"][path], words[words.index(name) + 1:] if name in words else []
    book["left"] -= 1
    if not os.path.isfile(path):       # reading what the line writes adds to what is asked about it, never takes away
        book["shut"].append((name, "the file is not there yet", ""))
    kind = "sh"
    if make:
        text = recipes(text, words[1:])
    elif language(verb):
        kind = language(verb)
    elif verb not in SHELLS + ("source", "."):
        bang = re.match(r"#!\s*(?:\S*/)?(?:env\s+(?:-\S+\s+)*)?([A-Za-z_-]+)", text)
        kind = (language(bang.group(1)) if bang else ENDINGS.get(os.path.splitext(name)[1])) or "sh"
    return ran_text(kind, path, text, argv, cwd, level, book, env, piped)


def ran_text(kind, path, text, argv, cwd, level, book, env, piped):
    if kind == "sh":
        text = filled(text, argv) if argv else text
        try:
            yield from commands(text, cwd, 1, level=level + 1, book=book)
        except ValueError:
            book["shut"].append((os.path.basename(path), "it cannot be read as shell commands", text))
        return
    body = Script(given_in(text, env, piped))
    body.path, body.kind, body.argv = path, kind, list(argv)
    book["opened"].append((path, body, kind))
    yield READ_AS[kind], ["-c" if kind == "py" else "-e", body], [], cwd, "", False, []
    decoded(body, path, book)
    yield from run_lines(body, kind, cwd, level, book)


def decoded(code, what, book):
    """A program that decodes something and runs what comes out."""
    if DECODES.search(code) and RUNS_IT.search(code):
        made_up(book, os.path.basename(what), code)


def run_inside(verb, args):
    """Shell lines that sed or awk runs from inside their own program."""
    if verb in ("sed", "gsed"):
        said = [a for a in args if not a.startswith("-")]
        return [m for a in said for m in SED_RUNS.findall(a)] + [m.group(2) for a in said for m in SED_PUTS.finditer(a)]
    if verb in ("awk", "gawk", "mawk", "nawk"):
        return [next(x for x in m if x).replace('\\"', '"') for a in args for m in AWK_RUNS.findall(a) if any(m)]
    return []


# ---------- by kind: the ways the words of a line are not what stands in it ----------
# Each rule below covers one way of getting past a reader of the words, whatever the words are.
QUOTED = later(r"""'[^']*'|\\.""", re.S)
IFS = re.compile(r"""\$\{IFS[^}]*\}|\$IFS(?![A-Za-z0-9_])""")
DEFAULT = re.compile(r"""\$\{([A-Za-z_]\w*):?[-=]([^{}$`'"]*)\}""")


def outside_quotes(pattern, put, line):
    """pattern.sub on what stands outside '...' only."""
    out, at = [], 0
    for m in QUOTED.finditer(line):
        out += [pattern.sub(put, line[at:m.start()]), m.group(0)]
        at = m.end()
    return "".join(out + [pattern.sub(put, line[at:])])


def written_out(line):
    """"${IFS}" is a space; "${NAME:-word}" is the word when this line gives NAME no value."""
    if "$" not in line:
        return line
    line = outside_quotes(IFS, " ", line)
    own = ("HOME", "TMPDIR", "PWD")
    return outside_quotes(DEFAULT, lambda m: m.group(0) if m.group(1) in own
                          or m.group(1) in PLACE_NAMES and os.environ.get(m.group(1)) or re.search(
        r"(?<![\w$])%s\+?=" % m.group(1), line) else m.group(2), line)


# a value that is decoded while the line runs, handed to a command that deletes, overwrites, sends or rewrites
DECODED_WORD = later(r"""(?:^|[;&|({]|\bthen\b|\bdo\b)\s*(?:\S*/)?"""
                     r"""(?:rm|rmdir|mv|cp|truncate|shred|unlink|tee|dd|rsync|curl|scp|git\s+(?:push|reset|restore|clean|stash|update-ref|merge|config|branch|send-pack|checkout(?!\s+-b)))"""
                     r"""(?![\w-])[^;&|\n]*?(?:\$\(|`)[^)`]*?(?<![\w.-])(?:(?:base64|base32|openssl)\b[^)`|]*?\s-(?:d|D|-decode)\b|xxd\b[^)`|]*?\s-r|rev(?![\w-])|uudecode\b)""")
ACTING = ("rm", "rmdir", "mv", "cp", "truncate", "shred", "unlink", "curl", "scp")
ACTING_GIT = ("push", "reset", "restore", "clean", "stash", "update-ref", "merge", "branch", "checkout", "send-pack", "config")
JOINED = later(r"""(["'])[ \t]*\+[ \t]*\1""")     # 'ab' + 'cd' in a program is one name


def fed_names(line):
    """The variables that "read" or "mapfile" fill from a pipe or a here-string: their values are not on the line."""
    if not re.search(r"(?:\||<<<)[^;\n]*?\b(?:read|mapfile|readarray)\b|\bwhile\b[^;\n]*\bread\b|\bread\b[^;\n]*<<<", line):
        return set()
    found = set()
    for m in re.finditer(r"\b(?:read|mapfile|readarray)\b((?:[ \t]+(?:-\w+|[A-Za-z_]\w*))*)", line):
        found |= {w for w in m.group(1).split() if not w.startswith("-")} or {"REPLY", "MAPFILE"}
    return found


def unfed(verb, args, fed):
    """An acting command whose words come out of such a variable cannot be read to its end."""
    if not fed or not (verb in ACTING or verb == "git" and git_parts(args)[0] in ACTING_GIT):
        return False
    if verb == "curl" and not any(a.startswith(("--data", "--form", "--json", "--upload-file", "--output", "--config"))
                                  or re.match(r"-[A-Za-z]*[dFToK]", a) for a in args):
        return False                       # a plain fetch sends no data and writes no file
    if verb == "cp":                       # a copy changes only where it goes: the last word
        args = args[-1:]
    return any(re.search(r"\$\{?(?:%s)(?![A-Za-z0-9_])" % "|".join(fed), a) for a in args)


# ---- a name given another meaning on the line ----
FUNCTION = later(r"""(?:^|[;&|{(]\s*)(?:function\s+)?([A-Za-z_][\w-]*)\s*(?:\(\s*\))\s*\{\s([^{}]*(?:\$\{[^{}]*\}[^{}]*)*)\}|"""
                 r"""(?:^|[;&|{(]\s*)function\s+([A-Za-z_][\w-]*)\s*\{\s([^{}]*(?:\$\{[^{}]*\}[^{}]*)*)\}""")
ALIASED = later(r"""(?:^|[;&|{(]\s*)alias\s+(?:-[-\w]*\s+)*([A-Za-z_][\w.-]*)=('[^']*'|"[^"$`]*"|[^\s;&|'"]+)""")


def stands_for(renames, words):
    """What a call of a renamed word runs, also through another of the line's own names."""
    line = None
    for _ in range(4):
        body, is_alias = renames[words[0]]
        line = body + " " + shlex.join(words[1:]) if is_alias else filled(body, words[1:])
        words = line.split()
        if not words or words[0] not in renames:
            break
    return line


def renamed(line):
    """name -> (what it stands for, is it an alias) for each function and alias the line defines."""
    out = {}
    if "{" in line:
        for m in FUNCTION.finditer(line):
            out[m.group(1) or m.group(3)] = (m.group(2) or m.group(4) or "", False)
    if "alias" in line:
        for m in ALIASED.finditer(line):
            value = m.group(2)
            out[m.group(1)] = (value[1:-1] if value[:1] in "'\"" else value, True)
    return out


# ---- a line handed to a program as a value ----
LINE_VARIABLES = later(r"""(?:EDITOR|PAGER|VISUAL|_COMMAND|_ASKPASS|_SSH|^PROMPT_COMMAND|^LESSOPEN|^SHELL)$""")
FILE_VARIABLES = ("BASH_ENV", "ENV")
LINE_FLAGS = later(r"""^--?[\w-]*(?:exec|command|cmd|filter|hook|pager|editor|checkpoint-action)[\w-]*$""")
CALLS = later(r"""(?<![\w.])(?:system|exec|shell_exec|passthru|popen|os\.execute|do shell script)\s*\(?\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""")
CODE_FLAG = {"php": ("-r",), "lua": ("-e",), "luajit": ("-e",), "Rscript": ("-e",), "julia": ("-e", "-E"), "elixir": ("-e",),
             "groovy": ("-e",), "osascript": ("-e",), "tclsh": ("-c",), "swift": ("-e",), "scala": ("-e",)}


# ---- text that a tool types into another terminal, or runs there ----
TMUX_RUNS = ("new-session", "new-window", "split-window", "respawn-pane", "respawn-window")
# tmux's own commands and their short names; it also takes the start of a name when only one command begins so
TMUX_NAMES = """attach-session bind-key break-pane capture-pane choose-buffer choose-client choose-tree clear-history
    clear-prompt-history clock-mode command-prompt confirm-before copy-mode customize-mode delete-buffer detach-client
    display-menu display-message display-popup display-panes find-window has-session if-shell join-pane kill-pane
    kill-server kill-session kill-window last-pane last-window link-window list-buffers list-clients list-commands
    list-keys list-panes list-sessions list-windows load-buffer lock-client lock-server lock-session move-pane
    move-window new-session new-window next-layout next-window paste-buffer pipe-pane previous-layout previous-window
    refresh-client rename-session rename-window resize-pane resize-window respawn-pane respawn-window rotate-window
    run-shell save-buffer select-layout select-pane select-window send-keys send-prefix server-access set-buffer
    set-environment set-hook set-option set-window-option show-buffer show-environment show-hooks show-messages
    show-options show-prompt-history show-window-options source-file split-window start-server suspend-client
    swap-pane swap-window switch-client unbind-key unlink-window wait-for""".split()
TMUX_SHORT = {"new": "new-session", "neww": "new-window", "splitw": "split-window", "respawnp": "respawn-pane",
              "respawnw": "respawn-window", "send": "send-keys", "run": "run-shell", "if": "if-shell",
              "setb": "set-buffer", "pasteb": "paste-buffer", "loadb": "load-buffer", "popup": "display-popup",
              "pipep": "pipe-pane", "source": "source-file", "set": "set-option", "show": "show-options"}
TMUX_VALUES = ("-s", "-n", "-t", "-c", "-e", "-F", "-x", "-y", "-f", "-l", "-p", "-d")
KEY_NAME = later(r"^(?:[CMS]-.+|Enter|Escape|Tab|BTab|BSpace|Up|Down|Left|Right|Home|End|IC|DC|NPage|PPage|PageUp|PageDown|F\d+)$")
SHORT_SCRIPT = 40          # lines: a size bound for expect and AppleScript files
TYPED_WORDS = later(r"""(?<![\w.-])(?:rm|rmdir|unlink|shred|del|delete|git|publish)(?![\w.-])|setup\.py""")
DO_SCRIPT = later(r"""(?:do\s+(?:shell\s+)?script|write\s+text)\b[ \t]*(?:\(\s*)?("(?:\\.|[^"\\])*"|[^\n]*)""")


def options_end(args, values):
    """Where the options stop: the first word that is neither one nor the value of one in "values"."""
    k = 0
    while k < len(args) and args[k].startswith("-") and len(args[k]) > 1:
        if args[k] == "--":
            return k + 1
        k += 2 if args[k] in values else 1
    return k


def as_line(words):
    return words[0] if len(words) == 1 else shlex.join(words)


def tmux_name(word):
    if word in TMUX_SHORT or word in TMUX_NAMES:
        return TMUX_SHORT.get(word, word)
    found = [name for name in TMUX_NAMES if name.startswith(word)]
    return found[0] if len(found) == 1 else word


def flag_value(rest, flag):
    at = rest.index(flag) if flag in rest[:-1] else -1
    return rest[at + 1] if at >= 0 else None


def keys_typed(text):
    return re.sub(r"\\0?15|\\r|\\n|\^M", "\n", text)


def tmux_lines(args, book, cwd, fed="", depth=0):
    parts, out = [[]], []
    at = options_end(args, ("-L", "-S", "-f", "-T", "-c"))
    for a in args[at:]:       # ";" divides tmux's own commands
        if a in (";", "\\;"):
            parts.append([])
        else:
            parts[-1].append(a)
    if "-C" in args[:at] or "-CC" in args[:at]:          # control mode: tmux's commands come on the input
        out += tmux_fed(fed, book, cwd, depth)
    buffers = book.setdefault("buffers", {})
    for part in parts:
        if not part:
            continue
        sub_, rest = tmux_name(part[0]), part[1:]
        if sub_ == "send-keys":
            literal = "-l" in rest
            typed = ""
            for word in rest[options_end(rest, ("-t", "-N", "-c")):]:
                if not literal and word in ("Enter", "C-m", "C-j", "KPEnter"):
                    typed += "\n"
                elif not literal and word == "Space":
                    typed += " "
                elif literal or not KEY_NAME.search(word):
                    typed += word
                else:
                    typed += "\n"
            out.append(typed)
        elif sub_ in TMUX_RUNS:
            words = rest[options_end(rest, TMUX_VALUES[:-1]):]
            out += [as_line(words)] if words else []
        elif sub_ == "run-shell":
            out += rest[options_end(rest, ("-t", "-d", "-c")):][:1]
        elif sub_ == "pipe-pane":
            out += rest[options_end(rest, ("-t",)):][:1]
        elif sub_ == "display-popup":
            words = rest[options_end(rest, ("-b", "-c", "-d", "-e", "-h", "-s", "-S", "-t", "-T", "-w", "-x", "-y")):]
            out += [as_line(words)] if words else []
        elif sub_ in ("set-buffer", "load-buffer"):
            words = rest[options_end(rest, ("-b", "-n", "-t")):][:1]
            if words:
                text = words[0]
                if sub_ == "load-buffer":
                    text = fed if words[0] == "-" else script_text(words[0], cwd, book, [])
                name = flag_value(rest, "-b") or ""
                if "-a" in rest and sub_ == "set-buffer":
                    text = buffers.get(name, "") + text
                buffers[name] = buffers[None] = text          # None: the one set last
        elif sub_ == "paste-buffer":
            out.append(buffers.get(flag_value(rest, "-b"), ""))
        elif sub_ == "source-file" and "-" in rest:
            out += tmux_fed(fed, book, cwd, depth)
        elif sub_ == "if-shell" and depth < 2:
            words = rest[options_end(rest, ("-t",)):]
            out += words[:1]
            for inner in words[1:]:
                try:
                    out += tmux_lines(shlex.split(inner), book, cwd, "", depth + 1)
                except ValueError:
                    out.append(inner)
    return out


def tmux_fed(text, book, cwd, depth):
    out = []
    for line in text.split("\n")[:SHORT_SCRIPT] if depth < 2 else ():
        try:
            out += tmux_lines(shlex.split(line), book, cwd, "", depth + 1)
        except ValueError:
            out.append(line)
    return out


def screen_lines(args, book, depth=0):
    if "-X" in args:
        rest = args[args.index("-X") + 1:]
        buffers = book.setdefault("registers", {})
        if rest[:1] == ["stuff"]:
            return [keys_typed("".join(rest[1:]))]
        if rest[:1] == ["register"]:
            words = rest[1:][options_end(rest[1:], ("-e",)):]
            if len(words) > 1:
                buffers[words[0]] = keys_typed(words[1])
            return []
        if rest[:1] == ["paste"]:
            words = rest[1:][options_end(rest[1:], ("-e",)):]
            return ["".join(buffers.get(key, "") for key in words[0])] if words else list(buffers.values())
        if rest[:1] == ["eval"] and depth < 2:
            out = []
            for one in rest[1:]:
                try:
                    out += screen_lines(["-X"] + shlex.split(one), book, depth + 1)
                except ValueError:
                    out.append(one)
            return out
        return [as_line(rest[1:])] if rest[:1] == ["screen"] and rest[1:] else []
    k = 0
    while k < len(args) and args[k].startswith("-") and len(args[k]) > 1:
        k += 2 if args[k] in ("-c", "-e", "-h", "-p", "-s", "-t", "-T", "-r", "-x") or re.match(r"-[A-Za-z]*S$", args[k]) else 1
    return [as_line(args[k:])] if args[k:] else []


def tcl_commands(text):
    """A script cut into commands, each a list of (word, was it in braces). Enough of Tcl to find what it sends."""
    out, words, k = [], [], 0
    token = re.compile(r'[ \t]+|\\\n|[\n;]|"((?:\\.|[^"\\])*)"|\{|((?:\\.|[^\s;"{}\\])+)|.', re.S)
    while k < len(text):
        m = token.match(text, k)
        k = m.end()
        if m.group(0) in ("\n", ";"):
            out.append(words)
            words = []
        elif m.group(1) is not None:
            words.append((m.group(1), False))
        elif m.group(2) is not None:
            words.append((m.group(2), False))
        elif m.group(0) == "{":
            depth, j = 1, k
            while j < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            words.append((text[k:j - 1] if not depth else text[k:], True))
            k = j
    out.append(words)
    return [w for w in out if w]


def expect_lines(script, unread, depth=0):
    out = []
    for words in tcl_commands(script):
        name, rest = words[0][0], words[1:]
        if name in ("spawn", "exec", "system"):
            while rest and rest[0][0].startswith("-"):
                rest = rest[2 if rest[0][0] in ("-open", "-leaveopen") else 1:]
            said = [w for w, _ in rest]
            if any(not braced and re.search(r"\$|\[", w) for w, braced in rest):
                unread.append(script)
            if said:
                out.append(" ".join(said) if name == "system" else shlex.join(said))
        elif name in ("send", "exp_send"):
            while rest and rest[0][0] in ("-i", "-h", "-s", "--", "-raw", "-null", "-break"):
                rest = rest[2 if rest[0][0] == "-i" else 1:]
            if rest:
                if not rest[0][1] and re.search(r"(?<!\\)(?:\$[\w{(]|\[)", rest[0][0]):
                    unread.append(script)
                out.append(re.sub(r"\\[rn]", "\n", rest[0][0]).replace('\\"', '"'))
        elif depth < 3:
            for word, braced in rest:
                if braced and re.search(r"\b(?:spawn|send|exec|system)\b", word):
                    out += expect_lines(word, unread, depth + 1)
    return out


def script_text(name, cwd, book, unread):
    """A short script file, written earlier in the line or already on the disk; "" when it is not read."""
    path = abspath(name, cwd)
    text = book["written"].get(path) or disk_text(path)
    if len(text.split("\n")) > SHORT_SCRIPT:
        return ""
    return text


def typed_lines(verb, args, book, cwd, fed=""):
    """The command lines a tool is told to run in another terminal. They are read as any other line is."""
    name, unread, out = os.path.basename(verb), [], []
    if name == "tmux":
        out = tmux_lines(args, book, cwd, fed)
    elif name == "screen":
        out = screen_lines(args, book)
    elif name == "expect":
        scripts = [args[k + 1] for k, a in enumerate(args[:-1]) if a == "-c"]
        if not scripts:
            at = options_end(args, ("-c", "-f", "-D"))
            named = args[args.index("-f") + 1:][:1] if "-f" in args else args[at:at + 1]
            scripts = [script_text(n, cwd, book, unread) for n in named]
            if not named or named[0] in ("-", "/dev/stdin"):          # the script comes on its input
                scripts = [fed]
        for script in scripts:
            out += expect_lines(script, unread)
    elif name == "osascript":
        script = "\n".join(args[k + 1] for k, a in enumerate(args[:-1]) if a == "-e")
        if not script:
            at = options_end(args, ("-l", "-s", "-i"))
            script = "\n".join(script_text(n, cwd, book, unread) for n in args[at:at + 1])
        for m in DO_SCRIPT.finditer(script):
            said = m.group(1)
            if said.startswith('"'):
                out.append(re.sub(r"\\(.)", lambda e: "\n" if e.group(1) in "rn" else e.group(1), said[1:-1]))
            else:
                unread.append(script)
    for script in unread[:1]:
        if TYPED_WORDS.search(script):
            made_up(book, "%s %s" % (name, " ".join(args))[:200], script)
    return out


LINE_KEYS = later(r"""^[\w.-]*(?:pager|editor|command|cmd|askpass|hook)[\w.-]*$""", re.I)


def handed_lines(verb, args, lead, book, cwd, raw=(), fed=""):
    """The command lines that this command hands on to be run: in a variable, behind a flag, to an editor."""
    out = []
    for k, a in enumerate(raw):                    # "-c core.pager=LINE", "-o ProxyCommand=LINE"
        key, eq, value = a.partition("=")
        if eq and " " in value and LINE_KEYS.search(key) and k and raw[k - 1] in ("-c", "-o", "--config"):
            out.append(value.lstrip("!"))
    for word in list(lead) + (args if verb in ("export", "declare", "typeset") else []):
        name, eq, value = word.partition("=")
        if eq and LINE_VARIABLES.search(name):
            out.append(value)
        elif eq and name in FILE_VARIABLES:
            path = abspath(re.sub(r"^\$(?:\{PWD\}|PWD\b)/?", "", value) or ".", cwd)
            out.append(book["written"].get(path) or disk_text(path))
    for k, a in enumerate(args):
        flag, eq, value = a.partition("=")
        if flag.startswith("-") and LINE_FLAGS.search(flag):
            value = value if eq else args[k + 1] if k + 1 < len(args) else ""
            value = value[5:] if flag.endswith("checkpoint-action") and value.startswith("exec=") else value
            if " " in value:
                out.append(value)
    after = lambda *flags: [args[k + 1] for k, a in enumerate(args[:-1]) if a in flags]
    if verb in ("mapfile", "readarray"):
        out += after("-C")
    elif verb in ("npx", "bunx") or verb in ("npm", "pnpm", "yarn") and args[:1] in (["exec"], ["x"]):
        out += after("-c", "--call")
    elif verb == "rsync":
        out += after("-e", "--rsh") + [a[6:] for a in args if a.startswith("--rsh=")]
    elif verb in ("vim", "vi", "nvim", "ex", "view", "vimdiff"):
        out += [a.lstrip("+: ")[1:] for a in args if a.lstrip("+: ").startswith("!")]
    elif verb == "git" and "bisect" in args and "run" in args[args.index("bisect"):]:
        rest = args[args.index("run", args.index("bisect")) + 1:]
        out += [shlex.join(rest)] if rest else []
    elif verb in CODE_FLAG:
        out += [m[1:-1].replace('\\"', '"') for code in after(*CODE_FLAG[verb]) for m in CALLS.findall(code)]
    out += typed_lines(verb, args, book, cwd, fed)
    return [one for one in out if one and one.strip()]


# ---- quoted text that the shell expands later ----
EXPANDS_LATER = later(r"""\$\(\(|(?<![\w$])\(\(|\[\[[ \t]+-v\b|\btest[ \t]+-v\b|@P\}|\bprintf[ \t]+-v\b|(?<![\w-])let[ \t]|"""
                      r"""\bdeclare[ \t]+-[a-z]*i|\bPS4=|\$\{![A-Za-z_]|\[\[[^\]\n]*[ \t]-(?:eq|ne|lt|le|gt|ge)[ \t]""")


def later_lines(line):
    """What a quoted $( ) runs once the shell reads the text again (arithmetic, -v, ${x@P})."""
    if "'" not in line or not EXPANDS_LATER.search(line):
        return []
    return [inner for body in re.findall(r"'([^']*)'", line) if "$(" in body or "`" in body for inner in substitutions('"%s"' % body.replace('"', " "))]


# ---- a program in front that nobody listed ----
def in_front(verb, args):
    """A harsh git or rm line that stands behind a word this check does not know."""
    if verb in READERS or verb in ("git", "rm", "man", "which", "type", "apt", "apt-get", "brew", "pip", "npm", "gh"):
        return ""
    for k, a in enumerate(args):
        if a in ("git", "rm"):
            rest = " ".join(args[k:])
            if re.search(HARSH, rest + " ") or a == "rm" and AWAY_DELETE.search(rest):
                return rest
    return ""


# ---- orders that a command reads from a pipe or a text ----
def takes_orders(verb, args, fed, before):
    """git doing what it reads: the line shows that it is fed, not what it will do."""
    if verb != "git" or not fed:
        return False
    sub, rest = git_parts(args)
    if sub == "fast-import" or sub == "update-ref" and "--stdin" in rest:
        return True
    if sub in ("checkout", "restore", "reset", "stash") and any(a in ("-p", "--patch") for a in rest):
        return True
    return sub == "apply" and bool(before) and before[0] == "git" and "diff" in before[1] and "-R" in before[1]


# ---- settings written for a later command of the line ----
SETS_GIT = later(r"""(?:>>?|\btee\b(?:[ \t]+-a)?)[ \t]*[^\s;&|]*(?:\.git/config|\.gitconfig)(?![\w.-])|"""
                 r"""\bgit\b[^;&|\n]*\bconfig\b[^;&|\n]*\binclude(?:If)?\.|\bGIT_CONFIG_(?:COUNT|KEY_\d+|PARAMETERS)=""")
SENDS_GIT = later(r"""\bgit\b[^;&|\n]*\s(?:push|send-pack)(?![\w-])""")


def settings_first(line):
    m = SETS_GIT.search(line)
    return bool(m and SENDS_GIT.search(line, m.start()))


def coproc_named(lead, words):
    """"coproc NAME { cmd": the name is no program."""
    return bool(lead) and lead[-1] == "coproc" and words[1:2] == ["{"] and len(words) > 2


def read_line(cmd, cwd, depth=0, script=None, level=0, book=None):
    """What every reading of the line finds (ways), each finding once for each time one reading has it. Raises
    ValueError after them when a reading could not be read."""
    if book is None:
        book = new_book()
    if not depth and not level:
        book.setdefault("line", cmd)
    had, failed = [], None
    for letters in ways(ps_filled(cmd)):
        before = list(had)
        try:
            for one in one_reading(cmd, cwd, depth, script, level, book, letters):
                key = repr(one)
                if key in before:
                    before.remove(key)
                    continue
                had.append(key)
                yield one
        except ValueError as e:
            if not letters or not had:          # the second reading only adds: its failing takes nothing away
                failed = e
    if failed:
        raise failed


def one_reading(cmd, cwd, depth, script, level, book, letters):
    """(verb, arguments, redirect targets, folder, here-document text, came through xargs, leading words).
    Looks once inside bash -c '...' and inside a here-document fed to a shell. Raises ValueError when unreadable."""
    book["tmp"] = book.get("tmp", True) and folder.leaves("TMPDIR", cmd)    # a line read inside another keeps its doubt
    line, bodies = clean(ps_filled(cmd), letters)
    line = written_out(line)
    line = PS1_PATH.sub(lambda m: m.group(0).replace("\\", "/"), line)
    line = DRIVE.sub(lambda m: m.group(0).replace("\\", "/"), line)
    if "(" in line or "`" in line:          # a name or a text that the shell would write out
        line = from_cat(line)
        line = NAMED.sub(lambda m: m.group(1) or m.group(2), line)
        line = RAN_PRINTED.sub(lambda m: "%s | sh" % m.group(1), line)
        if RAN_DECODED.search(line) or DECODED_WORD.search(line):
            made_up(book, cmd.strip(), cmd)
        line = PRINTED_TO.sub(lambda m: "%s | %s /dev/stdin" % (m.group(2), m.group(1)), line)
    if settings_first(line):
        made_up(book, cmd.strip(), cmd)
    if depth < 3:
        for inner in later_lines(line):
            yield from commands(inner, cwd, depth + 1, level=level, book=book)
        for inner in substitutions(line):
            yield from commands(inner, cwd, depth + 1, level=level, book=book)
    import ahead
    known = {}                   # variables this command set itself
    line, named = folder.marked(line)
    if not SOURCES.search(line):
        line = PWD_RUN.sub("$PWD", line)
    line, listed = listings(line, cwd)
    home = book.get("home", True)        # what the text around this one has left of HOME
    above = book.get("also", [])          # the other folders the line around this one may stand in
    walk, parts = folder.Walk(cwd, script, named, book["tmp"], home, above), list(segments(line))
    moving = {m.group(1) for m in MOVING.finditer(line)}
    loops, before, piped = {}, None, []
    renames, fed_from = renamed(line), fed_names(line)
    open_loops, unsure = [], set()     # [name, inside do ... done] for each loop; names with a value not known
    positional, through, came = None, set(), ""      # "set -- ..."; the programs of this pipeline; the sign before
    opening, set_before = True, ""      # still in the sets that open the line, and so certain to run; the sign before
    for m in UNREAD_RUN.finditer(hide(line)) if "$" in line or "`" in line else ():
        word = m.group(1)
        name = re.fullmatch(r"\$\{?([A-Za-z_]\w*)\}?", word)
        given = name and re.search(r"(?<![\w$])%s=(?![\"']?[$`])" % name.group(1), line)    # written out on this line
        if not given and not (name and name.group(1) in ("@", "HOME")):
            made_up(book, m.group(0).strip(" ;&|({"), m.group(0))
    for at, (words, targets, sign) in enumerate(parts):
        if positional and any(w in ("$@", "$*", "${@}", "${*}") for w in words):
            words = [x for w in words for x in (positional if w in ("$@", "$*", "${@}", "${*}") else [w])]
        words, targets = ahead.fill(words, known), [(ahead.fill([t], known)[0], a) for t, a in targets]
        if words or sign not in (";", ""):
            sets = words[:1] == ["set"] or ahead.sets_only(words)
            opening = opening and sets and set_before in ("", ";", "&&") and sign in ("", ";", "&&")
            set_before = sign
        ahead.learn(words, known, opening)
        walk.word(words[0] if words else "")
        book["home"], segment = walk.home, list(words)
        marks = [] if walk.home else ["!home"]      # told with each command: "~" is not known there
        cwd = walk.now
        for sign_, stands in (("~+", cwd), ("~-", walk.prev)):     # the folder it stands in, and the one before
            if isinstance(stands, str) and any(w.startswith(sign_) for w in words + [t for t, *_ in targets]):
                swap = lambda w: str(stands) + w[2:] if w == sign_ or w.startswith(sign_ + "/") else w
                words, targets = [swap(w) for w in words], [(swap(t), *more_) for t, *more_ in targets]
        k = next((n for n, w in enumerate(words) if w not in ("do", "then", "else", "elif", "if", "{", "!", "time")), len(words))
        if "do" in words[:k] and open_loops:
            open_loops[-1][1] = True
        head = words[k:]
        if head[:1] == ["done"] and open_loops:
            open_loops.pop()
        loop = loop_names(head, before, line, cwd)
        if loop:
            name, values, whole = loop
            if values and len(values) == 1 and values[0] in listed:
                values = listed[values[0]]
            if values:
                loops[name] = values
            if not whole:
                unsure.add(name)
        if head[:1] in (["for"], ["while"], ["until"], ["select"]):
            open_loops.append([loop[0] if loop else None, False])
        if depth < 3 and words[:1] == ["eval"]:
            book["also"] = walk.also          # the eval'd text stands where the line may stand
            yield from commands(" ".join(words[1:]), cwd, depth + 1, level=level, book=book)
        here = "\n".join(bodies[int(m.group(1))] for w in words for m in [re.fullmatch(r"__HD(\d+)__", w)] if m and int(m.group(1)) < len(bodies))
        said = None
        if any(w.startswith("<<<") for w in words):
            marks = marks + ["!fed"]     # told with the command: what it reads may stand among its names
        if "<<<" in words[:-1]:          # "sh <<< 'x'": the word is what the program reads
            k = words.index("<<<")
            here = said = words[k + 1]
            words = words[:k] + words[k + 2:]
            tail = len([w for w in words[k:] if not re.fullmatch(r"__HD\d+__|<+", w)])
        words = [w for w in words if not re.fullmatch(r"__HD\d+__|<+", w)]
        lead, xargs, moved, over = [], False, None, []
        while words:
            w = words[0].lstrip("`$")
            if w.startswith("/") and os.path.basename(w) in WRAPPERS + ("xargs",):
                w = os.path.basename(w)
            if re.match(r"^[A-Za-z_]\w*=", w) or not w:
                lead.append(words.pop(0))
            elif w == "systemd-run" and any(x.startswith("--on-") for x in words):
                break                     # it sets up a job for later: that is its own question
            elif w in WRAPPERS:
                lead.append(words.pop(0))
                if w == "command" and words and words[0] in ("-v", "-V"):
                    words = []          # "command -v tool" only looks the tool up
                # the wrapper's own options, their values, and for timeout the time itself
                while words and words[0].startswith("-"):
                    flag, joined, value = words.pop(0).partition("=")
                    named = w in FRONT_WRITES and re.match(r"-[A-Za-z]*?o(.*)", flag)
                    if named or w in FRONT_WRITES and flag == "--output":
                        value = value if joined else (named and named.group(1)) or (words.pop(0) if words else "")
                        if not set(FRONT_WRITES[w]) & set(lead):
                            over.append(value)
                        continue
                    lead.append(flag) if flag in FRONT_WRITES.get(w, ()) else None
                    if not joined:
                        value = None
                        if flag in VALUE_FLAGS.get(w, ()) + LONG_FLAGS.get(w, ()) and words:
                            value = words.pop(0)
                    if value and flag in MOVES.get(w, ()):
                        moved = value                       # "env -C dir", "sudo --chdir dir": it runs there
                    elif value and w == "env" and flag in ("-S", "--split-string"):
                        words[:0] = shlex.split(value)      # the words are written as one
                if w in ("timeout", "gtimeout") and words and re.fullmatch(r"\d+(\.\d+)?[smhd]?", words[0]):
                    words.pop(0)
                if w in ("flock", "taskset", "chrt", "setarch", "chroot", "faketime") and words:     # the file, mask, folder or time
                    words.pop(0)
                    if w == "flock" and words[:1] == ["-c"] and len(words) > 1:
                        words[:2] = ["sh", "-c", words[1]]
            elif w in HANDED and words[1:2] == ["run"]:
                # "uv run bash <<E": a shell or interpreter behind the runner reads what it is fed
                at = 2
                while at < len(words) and words[at].startswith("-") and words[at] != "-":
                    at += 2 if words[at] in ("--with", "--python", "-p", "--project", "--directory", "--env-file",
                                             "--with-requirements", "--group", "--extra") else 1
                behind = os.path.basename(words[at]) if at < len(words) else ""
                if behind not in SHELLS and not language(behind):
                    break
                lead += words[:at]
                del words[:at]
            elif w == "xargs":
                xargs = True
                words.pop(0)
                put = None
                while words and (words[0].startswith("-") or words[0].isdigit() or words[0] == "{}"):
                    flag = words.pop(0)
                    if flag in XARGS_VALUES and words:
                        value = words.pop(0)
                        put = value if flag == "-I" else put
                if put:                                 # "-I X": X stands where "{}" usually does
                    words = [a.replace(put, "{}") for a in words]
            else:
                break
        if said is not None and tail < len(words):       # only a program that runs or writes out its input loses the word as an argument
            reader = os.path.basename(words[0].lstrip("`$"))
            if xargs or not (reader in SHELLS + ("source", ".", "cat", "tee", "expect") or language(reader)):
                words.insert(max(len(words) - tail, 1), said)
        if words and "{" in words[0] and "," in words[0] and words[0].count("{") <= 4 and len(words[0]) < 200:       # "{git,push} origin": the shell writes the words out
            words[:1] = [w for w in braces(words[0]) if w] or words[:1]
        if words[:2] == ["set", "--"]:
            positional = words[2:]
        book["home"] = walk.home and not any(re.match(r"HOME\+?=", w) for w in lead)
        outer = cwd
        if moved:       # a redirection stays where the shell is; the command itself runs in the folder named
            targets = [(t if "$" in t else abspath(t, cwd), *more_) for t, *more_ in targets]
            moved = re.sub(r"^\$(\{HOME\}|HOME(?![A-Za-z0-9_]))", "~", moved)
            cwd = folder.Unknown(cwd) if "$" in moved or not walk.home and moved.startswith("~") else abspath(os.path.expanduser(moved), cwd)
        verb = os.path.basename(words[0].lstrip("`$")) if words else ""
        if book["made"] and words and "/" in words[0]:          # a copy of git, made on this line, is git
            copied = os.path.basename(book["made"].get(abspath(words[0], cwd), ""))
            verb = copied if copied in PROGRAMS else verb
        verb = GNU.get(verb, verb)
        args = [a.rstrip("`") for a in words[1:]]
        if words and re.search(r"[*?]|\[.+\]", words[0]) and "/" in words[0]:    # "/usr/bin/gi?": the shell finds the name
            verb = next((b for b in map(os.path.basename, glob.glob(words[0])) if b in PROGRAMS), verb)
        if language(verb):                      # a script's name written with a pattern, a name written in pieces
            args = [JOINED.sub("", x) for a in args
                    for x in (sorted(glob.glob(abspath(a, cwd))) or [a] if re.search(r"[*?]", a) and " " not in a else [a])]
        if coproc_named(lead, words):
            continue_at = words[2:]
            words, verb, args = continue_at, os.path.basename(continue_at[0]), continue_at[1:]
        verb, args = as_git(verb, args)
        if unfed(verb, args, fed_from) or takes_orders(verb, args, came in ("|", "|&") or bool(here) or "<" in segment, before):
            made_up(book, cmd.strip(), cmd)
        if in_front(verb, args):
            made_up(book, in_front(verb, args), cmd)
        rounds, looped = each_round(verb, args, targets, loops)
        # the command as written is left out only inside a loop whose every value is filled in
        inside = {name for name, body in open_loops if body} - unsure
        walk.makes(verb, args, cwd)
        # after a cd that may have failed, the folder it was to leave is judged too
        book["also"] = [] if moved else walk.also
        places = list(getattr(cwd, "each", (cwd,)))
        for other in book["also"]:
            if not any(str(other) == str(x) and type(other) is type(x) for x in places):
                places.append(other)
        # after a cd into a loop's name the command stands in each of its folders in turn
        if verb in PATCHERS:            # what stands behind "<" is read, not written
            read = {segment[k + 1] for k, w in enumerate(segment[:-1]) if w == "<"}
            over += patch_out([a for a in args if a not in read])
        if verb == "git" and git_parts(args)[0] == "config" and config_changes(git_parts(args)[1]):
            names = ["GIT_CONFIG"] + ["GIT_CONFIG_GLOBAL"] * ("--global" in args)
            over += [w.partition("=")[2] for w in lead if w.partition("=")[0] in names]
        if over:
            yield OVERWRITTEN, over, [], cwd, "", False, lead + marks
        for folder_ in places:
            if not looped or set(looped) - inside:
                yield verb, args, targets, folder_, here, xargs, lead + marks
            for round_args, round_targets in rounds:
                yield verb, round_args, round_targets, folder_, here, xargs, lead + marks
        given = on_input(verb, args, segment, came in ("|", "|&"), piped, before)
        if given:                    # told beside the command itself, so that an order on standard input is seen
            for folder_ in places:
                yield given[0], given[1], [], folder_, "", False, lead + marks
        source, piped = piped, []
        through = through if came in ("|", "|&") else set()
        fed, came = came in ("|", "|&"), sign
        more = run_inside(verb, args)    # programs that this command starts: (words, or a whole line)
        fed_text = here
        if not here and fed and os.path.basename(verb) in ("tmux", "expect"):     # what a pipe puts on its input
            texts = [item if kind == "text" else script_text(item, cwd, book, []) for kind, item in source[:5]]
            if before and before[0] == "cat":
                texts += [script_text(a, cwd, book, []) for a in before[1][:5] if not a.startswith("-")]
            fed_text = "\n".join(texts)
        more += handed_lines(verb, args, lead, book, cwd, words[1:], fed_text)
        if words and words[0] in renames:
            more.append(stands_for(renames, [words[0]] + args))
        if verb == "trap" and len(args) > 1 and not args[0].startswith("-"):
            more.append(args[0])
        more += by_archiver(verb, args)
        if verb == "git":
            more += git_runs(args, book.setdefault("aliases", {}))
        if words:
            if xargs and verb in SHELLS and args[-1:] == ["-c"]:       # each piped text is a line to run
                more += [item for kind, item in source[:5] if kind == "text"]
            elif xargs and verb == "git" and before and before[0] in ("echo", "printf"):   # its flags are words too
                more.append(shlex.join(words + printed(*before).split()[:20]))
            elif xargs and runs_a_program(words[0]):
                for item in names_from(before, cwd)[:10]:
                    line_ = [a.replace("{}", item) for a in words]
                    more.append(shlex.join(line_ if line_ != words else words + [item]))
            elif reads_stdin(verb, args) or args == ["/dev/stdin"] and verb in SHELLS + ("source", "."):
                texts = [("text", here)] if here and args == ["/dev/stdin"] else source
                if language(verb) and level < LEVELS:          # "echo CODE | python3"
                    for kind, item in texts[:5]:
                        if kind == "text":
                            yield from run_lines(item, language(verb), cwd, level, book)
                for kind, item in texts[:5]:
                    if kind == "file":
                        more.append(shlex.join([words[0], item]))
                    elif verb in SHELLS + ("source", "."):
                        more.append(item)
                # a shell fed by a program that changes or decodes text, or by one whose text is not known
                if fed and "-n" not in args and verb in SHELLS + ("source", ".") and (through & set(DECODERS) or not texts and DANGER.search(cmd)):
                    made_up(book, cmd.strip(), cmd)
            elif verb == "parallel" and ":::" in args:
                cut = args.index(":::")
                start = next((k for k, a in enumerate(args[:cut]) if runs_a_program(a)), cut)
                if start < cut:
                    for item in args[cut + 1:][:10]:
                        line_ = args[start:cut]
                        line_ = [a.replace("{}", item) for a in line_] if any("{}" in a for a in line_) else line_ + [item]
                        more.append(shlex.join(line_))
            elif verb == "find":
                for _, run, _ in findread.commands_in(args):
                    if run and runs_a_program(run[0]):
                        first = next((k for k, a in enumerate(args) if a in findread.RUNS), 0)
                        for item in listing("find", args[:first], cwd)[:10] or ["{}"]:
                            more.append(shlex.join([a.replace("{}", item) for a in run]))
            elif (verb == "prove.py" or verb not in READERS
                  and (any(fnmatch.fnmatchcase("prove.py", re.split(r"[/\\]", w)[-1]) for a in args for w in braces(a))
                       or ("-m", "prove") in zip(args, args[1:])
                       or any(re.fullmatch(r"-[A-Za-z]*mprove", a) for a in args))) \
                    and "--seen" not in args:
                # prove.py runs its --test value as a shell line. It takes no shortened option (allow_abbrev=False)
                more += [value for flag, value in zip(args, args[1:]) if flag == "--test"]
                more += [a[len("--test="):] for a in args if a.startswith("--test=")]
            elif lead and "watch" in lead and len(words) == 1 and " " in words[0]:
                more.append(words[0])
            if sign in ("|", "|&"):
                through.add(verb)
                piped = [("text", here)] if here and verb in ("cat", "tee") else piped_on(verb, args, cwd, source)
            keeps(verb, args, targets, here, source, cwd, book)
            copies(verb, args, targets, cwd, source, book["made"], book["written"])
            if loops and runs_a_program(words[0]):           # "for f in x; do run.py $f": once with each value
                more += [shlex.join([words[0]] + each) for each, _ in each_round("rm", args, [], loops)[0][:10]]
        before = (verb, args)
        for one in more:
            if depth < 3 and book["left"] > 0:
                book["left"] -= 1
                yield from commands(one, cwd, depth + 1, level=level, book=book)
        if words:
            env = dict(known, **dict(w.split("=", 1) for w in lead if re.match(r"[A-Za-z_]\w*=", w)))
            env = {k: v for k, v in env.items() if not re.search(r"[$`]", v)}
            text = " ".join(item.strip() for kind, item in source if kind == "text")
            book["set_home"] = False
            # a script named from a folder that is not there is the one in the folder the shell stayed in
            for stand in [cwd] + ([] if os.path.isdir(cwd) else places[1:]):
                ran = run_written(words, verb, stand, level, book, env, text)
                yield from ran if ran is not None else opened(words, verb, stand, depth, level, book, env, text)
            if verb in ("source", ".") and book["set_home"]:
                walk.home = False
            code = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in LANGUAGES.get(language(verb), ((),))[0]), "")
            if language(verb) and (code or here) and level < LEVELS:          # started by code written in the command
                body = code or here
                if language(verb) in ("pl", "rb"):                  # q{...} is a quoted word
                    body = re.sub(r"\bqq?\{([^{}'\\]*)\}", r"'\1'", body)
                decoded(body, verb, book)
                yield from run_lines(body, language(verb), cwd, level, book)
        held = None
        if verb in folder.MOVES:
            held = (walk.now, walk.prev)
            walk.move(verb, args, lead)
            each = loop_folders(verb, args, walk, loops, {name for name, body in open_loops if body} - unsure)
            if each:
                walk.now = each
        elif verb == "eval" and re.search(r"\b(cd|chdir|pushd|popd)\b", " ".join(args)):
            walk.now = folder.Unknown(walk.now)
        walk.assigned(lead if not words else args if verb in ("export", "declare", "typeset") else [])
        if folder.sets_home(segment):
            walk.home = False
        if verb in ("source", ".") or words and words[0] == "." or verb in moving:
            walk.left()
        walk.sign(sign, held, sign.endswith("||") and ends_script(parts[at + 1:]))
        if depth < 3 and verb in ("su", "runuser", "script"):      # "su -c LINE": the line is run
            flag = next((k for k, a in enumerate(args[:-1]) if re.fullmatch(r"-[a-z]*c|--command", a)), None)
            if flag is not None:
                yield from commands(args[flag + 1], cwd, depth + 1, level=level, book=book)
        if depth < 3 and verb in SHELLS:
            flag = next((k for k, a in enumerate(args) if re.fullmatch(r"-[a-z]*c", a)), None)
            inner = args[flag + 1] if flag is not None and len(args) > flag + 1 else here
            if inner:
                yield from commands(inner, cwd, depth + 1, level=level, book=book)
    book["home"], book["set_home"], book["also"] = home, home and not walk.home, above

def as_git(verb, args):
    """"git.exe", and git's own programs by name ("git-push"), are git."""
    if verb.lower() == "git.exe":
        return "git", args
    m = re.fullmatch(r"git-(push|send-pack|reset|clean|branch|checkout|switch|restore|update-ref)(\.exe)?", verb)
    return ("git", [m.group(1)] + args) if m else (verb, args)


def git_runs(args, aliases):
    """Lines this git command starts: an alias given with -c or set earlier in the same command, "submodule
    foreach" and "rebase -x". What "git config alias.x" sets is kept in `aliases`."""
    sub, rest = git_parts(args)
    given_ = dict(aliases)
    for k, a in enumerate(args[:-1]):
        if a == "-c" and args[k + 1].startswith("alias.") and "=" in args[k + 1]:
            name, _, value = args[k + 1][6:].partition("=")
            given_[name] = value
    if sub == "config":
        words = [a for a in rest if not a.startswith("-") and a != "set"]
        if len(words) == 2 and words[0].startswith("alias."):
            aliases[words[0][6:]] = words[1]
    if sub in given_:
        value = given_[sub]
        line = value[1:] if value.startswith("!") else "git " + value
        return [line + " " + shlex.join(rest)]
    if sub == "submodule" and "foreach" in rest:
        words = [a for a in rest[rest.index("foreach") + 1:] if a != "--recursive"]
        return [words[0] if len(words) == 1 else shlex.join(words)] if words else []
    if sub == "rebase":
        return [rest[k + 1] for k, a in enumerate(rest[:-1]) if a in ("-x", "--exec")]
    return []


def by_archiver(verb, args):
    """An archive command that also removes what it packs (tar --remove-files, zip -m) or prints it (tar -O),
    as the delete or the read it is."""
    if verb in ("tar", "bsdtar"):
        folder_, names_, skip, old = "", [], None, bool(args) and not args[0].startswith("-")
        first = args[0] if args else ""
        for k, a in enumerate(args):
            if skip:
                folder_ = a if skip == "-C" else folder_
                skip = None
            elif a in ("-C", "--directory", "-f", "--file", "-T", "--files-from", "--exclude"):
                skip = "-C" if a in ("-C", "--directory") else a
            elif k == 0 and old or a.startswith("-"):
                skip = "-f" if re.fullmatch(r"-?[A-Za-z]*f", a) else None
            else:
                names_.append(os.path.join(folder_, a) if folder_ else a)
        bundle = first if old else " ".join(a for a in args if re.match(r"-[A-Za-z]+$", a))
        makes = "c" in bundle or "--create" in args
        out = []
        if names_ and "--remove-files" in args and makes:
            out.append(shlex.join(["rm", "-r", "--"] + names_))
        if names_ and makes and ("O" in bundle or "--to-stdout" in args):
            out.append(shlex.join(["cat", "--"] + names_))
        return out
    if verb == "zip" and any(a == "--move" or re.match(r"-[A-Za-z]*m", a) for a in args):
        names_ = [a for a in args if not a.startswith("-")][1:]
        return [shlex.join(["rm", "-r", "--"] + names_)] if names_ else []
    return []


def git_parts(args):
    """(subcommand, its arguments) after git's own options."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env") else 1
    return ({"stage": "add"}.get(args[i], args[i]), whole_options(args[i], args[i + 1:])) if i < len(args) else ("", [])


def whole_options(sub, rest):
    """git takes the start of a long option for all of it: "reset --har", "clean --forc"."""
    word = {"reset": "--hard", "clean": "--force", "checkout": "--force", "switch": "--force", "branch": "--force",
            "push": "--force", "worktree": "--force"}.get(sub)
    if not word:
        return rest
    end = rest.index("--") if "--" in rest else len(rest)
    return [word if k < end and len(a) > 2 and word.startswith(a) else a for k, a in enumerate(rest)]


# ---------- which gated actions ----------
RUNNERS = ("npx", "bunx", "npm", "pnpm", "yarn", "bun")
NOT_RUNNING = ("add", "install", "i", "remove", "uninstall", "view", "info", "ls", "why", "outdated", "update", "up", "rm", "link")
VERCEL_OTHER = ("build", "dev", "ls", "list", "inspect", "logs", "env", "link", "login", "logout", "whoami", "pull", "init",
                "domains", "dns", "certs", "project", "projects", "teams", "switch", "help", "secrets", "git", "install",
                "integration", "telemetry", "bisect", "blob", "cache", "alias", "remove", "rm")
VERCEL_VALUES = ("--token", "-t", "--scope", "-S", "--team", "--cwd", "--target", "-A", "--local-config", "-Q", "--global-config")


def deploys(verb, args):
    if verb in RUNNERS:
        # whatever stands between the runner and the tool (filters, workspaces, folders), the tool's name decides
        at = next((k for k, a in enumerate(args) if not a.startswith("-") and a.split("@")[0] in TOOLS), None)
        if at is None or {a for a in args[:at] if not a.startswith("-")} & set(NOT_RUNNING):
            return False
        verb, args = args[at].split("@")[0], args[at + 1:]
    verb = ALIASES.get(verb, verb)
    if {"--help", "-h", "--version", "--dry-run"} & set(args):
        return False
    if verb == "vercel" and args[:2] == ["alias", "set"]:
        return True
    plain = [a for k, a in enumerate(args) if not a.startswith("-") and not (k and args[k - 1] in VERCEL_VALUES)]
    if verb == "vercel":
        if "-v" in args:
            return False
        return not plain or plain[0] not in VERCEL_OTHER     # plain "vercel", a folder, deploy, promote, redeploy, rollback
    if verb == "wrangler":
        return any(a in ("deploy", "publish", "rollback") for a in plain)
    if verb == "firebase":
        return any(a == "deploy" or a.startswith(("hosting:channel:deploy", "hosting:clone")) for a in plain)
    if verb in ("netlify", "fly", "flyctl"):
        return "deploy" in plain[:3]
    return verb == "gh" and plain[:2] in (["pr", "merge"], ["workflow", "run"])


# A project's own script that says in its name what it does. Its words are not read for this: the name decides
OWN_DEPLOY = later(r"(?i)(^|[-_.])(deploy|publish|release)(?=[-_.]|$)")
NOT_A_DEPLOY = later(r"(?i)(^|[-_.])(tests?|check|spec|lint|verify|notes?|changelog|status|logs?)(?=[-_.]|$)")
SCRIPT_ENDS = (".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1")


def own_deploy(verb, args, where):
    """True when the line runs a script named deploy, publish or release as a program. Reading it is not running it."""
    path = verb
    if verb in SHELLS or verb in (".", "source") or verb.rstrip("0123456789.") in INTERPRETERS:
        at = next((k for k, a in enumerate(args) if not a.startswith("-")), None)
        if at is None or {"-c", "-m", "-e", "--check"} & set(args[:at]) or (
                verb in SHELLS and any(re.fullmatch(r"-[a-z]*[nc][a-z]*", a) for a in args[:at])):
            return False
        path, args = args[at], args[at + 1:]
    elif not verb.lower().endswith(SCRIPT_ENDS) and verb not in ("deploy", "publish", "release"):
        return False
    stem, end = os.path.splitext(os.path.basename(path))
    if end.lower() not in SCRIPT_ENDS:
        stem += end
    if not OWN_DEPLOY.search(stem) or NOT_A_DEPLOY.search(stem) or {"--help", "-h", "--version", "--dry-run"} & set(args):
        return False
    ours = os.path.join(os.path.realpath(lib.PLUGIN), "")
    return not os.path.realpath(os.path.join(where, path)).startswith(ours)


MAINS = ("main", "master")


def git_where(args, where):
    """The folder git runs in: its own -C, before the subcommand. "switch -C x" and "commit -C HEAD" name none."""
    sub, rest = git_parts(args)
    for k, a in enumerate(args[:len(args) - len(rest) - 1] if sub else args):
        if a == "-C" and k + 1 < len(args):
            where = abspath(args[k + 1], where)
    return where


def moves_main(sub, rest):
    """git moves a main branch by hand: fetching from here into it, or forcing the branch onto something."""
    words = [a for a in rest if not a.startswith("-")]
    named = set(MAINS) | {str(lib.config().get("main_branch") or "main")}
    if sub == "fetch" and words[:1] == ["."]:
        return any(a.partition(":")[2].replace("refs/heads/", "") in named for a in words[1:])
    if sub in ("checkout", "switch"):
        for flag in ("-B", "-C", "--force-create"):
            if flag in rest:
                after = [a for a in rest[rest.index(flag) + 1:] if not a.startswith("-")]
                return len(after) > 1 and after[0] in named       # a main branch forced onto a named commit
    if sub == "branch" and any(a in ("-f", "--force", "-C", "-M") for a in rest):
        target = words[-1:] if {"-C", "-M"} & set(rest) else words[:1]
        return bool(target) and target[0] in named
    return False


# ---------- GitHub asked by its addresses, and by gh's own words ----------
GH_API_VALUES = ("-H", "--header", "-f", "-F", "--field", "--raw-field", "--input", "-q", "--jq", "-t", "--template",
                 "--hostname", "--cache", "-p", "--preview", "-X", "--method")
CURL_DATA = ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--json", "-F", "--form")
MUTATIONS = (("delete", r"delete(Ref|Repository)\b"), ("merge", r"(mergePullRequest|enablePullRequestAutoMerge|mergeBranch)\b"),
             ("push", r"(updateRef|createRef|createCommitOnBranch|createRepository|updateRepository|createGist)\b"))


def request(verb, args):
    """(method, address) of a call to GitHub's API by gh or curl, else None."""
    if verb == "gh" and args[:1] == ["api"]:
        body, address, k = ("-f", "-F", "--field", "--raw-field", "--input"), "", 1
        method = None
        while k < len(args):
            a = args[k]
            if a in ("-X", "--method"):
                method = args[k + 1] if len(args) > k + 1 else None
            elif re.match(r"(-X|--method=)", a):
                method = re.sub(r"^(-X=?|--method=)", "", a)
            if a in GH_API_VALUES:
                k += 1
            elif not a.startswith("-"):
                address = address or a
            k += 1
        sends = any(a.split("=")[0] in body or re.match(r"-[fF].", a) for a in args)
        return (method or ("POST" if sends else "GET")).upper(), address
    if verb == "curl":
        address = next((a for a in args if re.search(r"api\.github\.com|/repos/[^/]+/[^/]+|/api/v3/", a) and not a.startswith("-")), None)
        if not address:
            return None
        method = (flag_values(args, "X", "--request") or [None])[0]
        sends = any(a.split("=")[0] in CURL_DATA or re.match(r"-[dF].", a) for a in args)
        put = any(a in ("-T", "--upload-file") for a in args)
        return (method or ("PUT" if put else "POST" if sends else "GET")).upper(), address
    return None


def api_kind(verb, args):
    """"merge", "push" or "delete" for what gh or curl would do on GitHub, else None."""
    found = request(verb, args)
    if found:
        method, address = found
        path = "/" + re.sub(r"^(https?://)?[^/]*\.[^/]*/(api/v3/)?", "", address).lstrip("/").split("?")[0].rstrip("/")
        if path == "/graphql":
            text = " ".join(args)
            return next((kind for kind, words in MUTATIONS if re.search(words, text)), None) if "mutation" in text else None
        if method in ("GET", "HEAD", "OPTIONS"):
            return None
        if re.search(r"/pulls/[^/]+/merge$|/merges$|/merge-upstream$", path):
            return "merge"
        if re.search(r"/git/refs(/|$)|/contents/|/releases(/|$)|^/gists(/|$)|^/(user|orgs/[^/]+)/repos$", path):
            return "push"
        if method == "DELETE" and re.match(r"/?(repos|orgs|gists)/", path):
            return "delete"
        if re.match(r"/repos/[^/]+/[^/]+$", path) and re.search(r"\b(visibility|private)=", " ".join(args)):
            return "push"
        return None
    if verb != "gh" or {"--help", "-h"} & set(args):
        return None
    what, rest = args[:2], args[2:]
    public = "--public" in rest or "--push" in rest or any(a.startswith("--visibility") for a in rest)
    if what == ["repo", "sync"] and (any(not a.startswith("-") for a in rest) or "--force" in rest):
        return "push"
    if what in (["release", "create"], ["gist", "create"]) or (what in (["repo", "create"], ["repo", "edit"]) and public):
        return "push"
    return None


# the files a shell reads at its start, where a person's own aliases are written. They are read, never run
START_FILES = (".zshenv", ".zprofile", ".zshrc", ".bash_profile", ".bashrc", ".bash_aliases", ".profile")


LOADED = later(r"""(?:^\s*|(?:&&|\|\||;|\bthen\b)\s*)(?:source|\.)[ \t]+("[^"]*"|'[^']*'|[^\s;&|<>]+)""")


def shell_aliases():
    """{name: what it stands for} from the person's start files and the files those load by a name written out.
    A file that cannot be read adds nothing."""
    home, found, seen = os.path.expanduser("~"), {}, set()
    zdot = os.environ.get("ZDOTDIR") or home

    def read(path, deep):
        if path in seen or len(seen) >= 40 or deep > LEVELS or not os.path.isfile(path):
            return
        seen.add(path)
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                lines = f.read(200000).split("\n")
        except OSError:
            return
        for line in lines:
            if line.lstrip().startswith("#"):
                continue
            for name in LOADED.findall(line):
                name = name.strip("'\"")
                name = re.sub(r"^~(?=/|$)|\$\{HOME\}|\$HOME(?!\w)", lambda m: home, name)
                name = re.sub(r"\$\{ZDOTDIR\}|\$ZDOTDIR(?!\w)", lambda m: zdot, name)
                if not re.search(r"[$`(*?]", name):       # one that is worked out while running is left
                    read(os.path.join(home, name), deep + 1)
            m = re.match(r"\s*alias\s+(?:-g\s+)?(.*)", line)
            try:
                words = shlex.split(m.group(1), comments=True) if m else []
            except ValueError:
                continue
            found.update(w.split("=", 1) for w in words if re.match(r"[^=\s-][^=\s]*=.", w))
    for name in START_FILES:
        read(os.path.join(zdot if name.startswith(".z") else home, name), 0)
    return found


def pulls_own(rest, where):
    """The word of a "git pull" that names this project's own folder as where it pulls from, or "". A name with no
    ".", "/" or "~" in front is a remote's."""
    word = next((a for a in rest if not a.startswith("-")), "")
    if word == ".":
        return word
    if not word.startswith((".", "/", "~")):
        return ""
    top = os.path.realpath(str(where))
    while not os.path.exists(os.path.join(top, ".git")):
        if os.path.dirname(top) == top:
            return ""
        top = os.path.dirname(top)
    full = os.path.realpath(abspath(word, where))
    return word if full in (top, os.path.join(top, ".git")) else ""


def gate_kinds(cmd, cwd, seen=()):
    kinds, aliases = [], shell_aliases()
    try:
        for verb, args, _, where, *_ in commands(cmd, cwd):
            if verb in aliases and verb not in seen:       # judged as what it stands for, when that is a gate
                more = gate_kinds(aliases[verb] + " " + shlex.join(args), str(where), seen + (verb,))
                kinds += more
                if more:
                    continue
            if verb == "git":
                sub, rest = git_parts(args)
                if {"--abort", "--quit", "--help", "-h"} & set(rest):
                    continue
                if sub == "push" and ("--dry-run" in rest or any(re.match(r"-[A-Za-z]*n", a) for a in rest)):
                    continue
                if sub in ("push", "send-pack") or (sub == "subtree" and rest[:1] == ["push"]):
                    kinds.append("push")
                elif sub in ("merge", "update-ref") or (sub == "pull" and pulls_own(rest, git_where(args, where))) or moves_main(sub, rest):
                    kinds.append("merge")
            elif deploys(verb, args) or own_deploy(verb, args, where):
                kinds.append("deploy")
            elif api_kind(verb, args) in ("merge", "push"):
                kinds.append(api_kind(verb, args))
            elif verb in ("npx", "bunx", "npm", "pnpm") and "-c" in args[:-1]:
                kinds += gate_kinds(args[args.index("-c") + 1], cwd)
    except ValueError:
        rough = ["push" if m.group(1) in ("push", "send-pack") else "merge" for m in ROUGH_GIT.finditer(cmd)]
        rough += ["deploy"] if ROUGH_DEPLOY.search(cmd) else []
        kinds = rough + [k for k in kinds if k not in rough]        # and what the reading that could be read found
    import ahead                 # reset, cherry-pick and rebase onto main count as merges
    kinds += ahead.puts_on_main(cmd, cwd)
    return kinds                 # one entry per action: two merges in one command need two reasons


# ---------- a branch switch that can fail ----------
def changes_branch(sub, rest, where):
    """True for a git switch, or a checkout that is not plainly putting files back."""
    if sub == "switch":
        return not {"--help", "-h"} & set(rest)
    if sub != "checkout" or "--" in rest:
        return False
    if {"-b", "-B", "--orphan"} & set(rest):
        return True
    names = [a for a in rest if a == "-" or not a.startswith("-")]

    def is_branch(name):
        return not lib.git(where, "rev-parse", "--verify", "-q", "refs/heads/" + name).returncode
    return any(a == "-" or is_branch(a) or not os.path.exists(os.path.join(where, a)) for a in names)


def loose_switch(cmd, cwd, depth=0):
    return either(cmd, lambda letters: loose_reading(cmd, cwd, depth, letters))


def loose_reading(cmd, cwd, depth, letters):
    """True when a line changes branch and goes on to a merge or a push that also runs if the change failed:
    anything but && stands between them. The merge or push would then act on the branch one is on."""
    line, bodies = clean(cmd, letters)
    line = DRIVE.sub(lambda m: m.group(0).replace("\\", "/"), line)
    switched = loose = False
    for words, _, sign in segments(line):
        here = "\n".join(bodies[int(m.group(1))] for w in words for m in [re.fullmatch(r"__HD(\d+)__", w)] if m and int(m.group(1)) < len(bodies))
        text = " ".join(shlex.quote(w) for w in words if not re.fullmatch(r"__HD\d+__|<+", w))
        if here:
            text += " <<END_OF_TEXT\n%s\nEND_OF_TEXT" % here
        if loose and {"merge", "push"} & set(gate_kinds(text, cwd)):
            return True
        for verb, args, _, where, inner_here, *_ in commands(text, cwd):
            if verb == "git":
                sub, rest = git_parts(args)
                where = git_where(args, where)
                switched = switched or changes_branch(sub, rest, where)
            elif verb == "cd" and args:
                cwd = abspath(args[-1], where)
            elif verb in SHELLS and depth < 2:
                flag = next((k for k, a in enumerate(args) if re.fullmatch(r"-[a-z]*c", a)), None)
                inner = args[flag + 1] if flag is not None and len(args) > flag + 1 else inner_here
                if inner and loose_switch(inner, where, depth + 1):
                    return True
        loose = loose or bool(switched and sign and sign != "&&")
    return False


# ---------- what protects the checks ----------
def under(path, root):
    path, root = lib.same(path), lib.same(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def names(pattern, text):
    """A search for a protected name, in any capitals where the disk takes them for one."""
    return re.search(pattern, text, re.I if lib.folds() else 0)


SETTINGS = r"(^|/)\.claude/settings(\.local)?\.json$"


def user_claude():
    return followed(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"))


def adapter_files():
    """The hooks files of other tools that hold our entries, and Codex's settings beside them."""
    p, out = lib.project(), []
    for folder, name in ((".codex", "hooks.json"), (".cursor", "hooks.json"), (".agents", "hooks.json"),
                         (".gemini", "settings.json"), (".grok/hooks", "rulestop.json"), (".github/hooks", "rulestop.json")):
        hooks = os.path.join(p, folder, name)
        if "adapt.py" in lib.read(hooks):
            out += [hooks] + ([os.path.join(p, folder, "config.toml")] if folder == ".codex" else [])
            if folder == ".github/hooks":            # where Copilot can be told to run no hooks at all
                out += [os.path.join(p, ".github", "copilot", n) for n in ("settings.json", "settings.local.json")]
    return out + codex_files() + usual_claude_files() + opencode_files() + openclaw_files() + hermes_files()


def codex_files():
    """Codex's folder in the person's home (CODEX_HOME moves it). Its config.toml and hooks.json are held when one of
    them holds our hook lines, switches our plugin on, or keeps the person's yes to this project's hooks of ours."""
    home = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    hooks, config = os.path.join(home, "hooks.json"), os.path.join(home, "config.toml")
    said = lib.read(config).replace(chr(92) * 2, "/").replace(chr(92), "/")      # a Windows path, escaped or not
    project = os.path.join(lib.project(), ".codex", "hooks.json")
    ours = "adapt.py" in lib.read(hooks) or "adapt.py" in said or "rulestop@" in said or (
        project.replace(chr(92), "/") + ":" in said and "adapt.py" in lib.read(project))
    return [hooks, config] if ours else []


def usual_claude_files():
    """$HOME/.claude while CLAUDE_CONFIG_DIR is elsewhere: a session started without it goes by this folder, so what
    of ours is in it is held."""
    usual = os.path.join(os.path.expanduser("~"), ".claude")
    if lib.same(followed(usual)) == lib.same(user_claude()):
        return []
    memory, plugins = os.path.join(usual, "rulestop"), os.path.join(usual, "plugins")
    out = [memory] if os.path.isdir(memory) else []
    if glob.glob(os.path.join(glob.escape(plugins), "cache", "*", "rulestop")):
        out.append(plugins)
    settings = [os.path.join(usual, n) for n in ("settings.json", "settings.local.json")]
    return out + [f for f in settings if re.search(r"rulestop@|adapt[.]py", lib.read(f))]


# The tools connected by a plugin: their files of ours lie in the person's home, where a tool's own variable can move
# them. One is held only when what connect.py wrote there is ours. The paths are worked out here as each adapter does
# (tests/test_heldtools.py holds the two equal): loading the adapters made every check about a tenth slower.
def opencode_files():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    into = os.path.join(base, "opencode", "plugins", "rulestop")
    mine = os.path.join(into, "settings.json")
    if "adapt.py" not in lib.read(mine):
        return []
    return [mine, os.path.join(into, "index.js")]


def openclaw_files():
    """Its own config holds our lines, and it loads the plugin from Rulestop's folder."""
    named = os.environ.get("OPENCLAW_CONFIG_PATH")
    if not named:
        home = os.environ.get("OPENCLAW_HOME") or os.path.expanduser("~")
        named = os.path.join(os.environ.get("OPENCLAW_STATE_DIR") or os.path.join(home, ".openclaw"), "openclaw.json")
    path = os.path.expanduser(named)
    if "adapt.py" not in lib.read(path):
        return []
    return [path, os.path.join(lib.PLUGIN, "openclaw")]


def hermes_files():
    """The plugin, and the config.yaml that switches it on."""
    home = os.environ.get("HERMES_HOME", "").strip()
    if home:
        home = os.path.expanduser(home)
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", "").strip() or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        home = os.path.join(base, "hermes")
    else:
        home = os.path.join(os.path.expanduser("~"), ".hermes")
    into = os.path.join(home, "plugins", "rulestop")
    mine = os.path.join(into, "settings.json")
    if "adapt.py" not in lib.read(mine):
        return []
    return [mine, os.path.join(home, "config.yaml")] + [os.path.join(into, n) for n in ("plugin.yaml", "__init__.py")]


def guarded(path):
    """A file or folder the agent may not change. While one check runs, each path is weighed once."""
    if PATHS is None:
        return is_guarded(path)
    if ("guarded", path) not in PATHS:
        PATHS["guarded", path] = is_guarded(path)
    return PATHS["guarded", path]


def is_guarded(path):
    slashed = path.replace("\\", "/")
    if names(SETTINGS, slashed) or names(r"(^|/)\.rulestop(/|$)", slashed):
        return True
    if PATHS is None:
        return any(under(path, r) for r in guarded_roots())
    if "roots" not in PATHS:                     # the same for every path of one check, and slow to list
        PATHS["roots"] = [lib.same(r) for r in guarded_roots()]
    path = lib.same(path)
    return any(path == r or path.startswith(r.rstrip(os.sep) + os.sep) for r in PATHS["roots"])


def guarded_roots():
    """The files and folders that hold what checks the agent, other than those known by their name."""
    p, user = lib.project(), user_claude()
    roots = [os.path.join(p, ".git", "hooks"), os.path.join(user, "plugins"), lib.memory_folder()]
    roots += [os.path.join(user, n) for n in ("settings.json", "settings.local.json")]
    roots += [os.path.join(lib.PLUGIN, n) for n in ("scripts", "hooks", "packs", ".claude-plugin")] + adapter_files()
    roots += lib.held()
    if lib.borrowed():          # the .git file is what ties a linked worktree to the settings it goes by
        roots.append(os.path.join(p, ".git"))
    return roots


def rules_file():
    return os.path.join(lib.project(), "RULES.md")


def records():
    """RULES.md and, with the Slips pack on, its log: added to, never emptied, moved or written over."""
    out = [rules_file()]
    try:
        import packs
        if "slips" in packs.on():
            out.append(followed(os.path.join(lib.project(), str(packs.settings("slips").get("folder") or "tickets"),
                                             "slips.md")))
    except Exception as e:
        lib.log("protect", "error", "%s: %s" % (type(e).__name__, e))
    return out


def kept():
    """What must stay where it is: removing or moving these, or a folder that holds one, is refused."""
    p = lib.project()
    return records() + [os.path.join(p, ".rulestop"), os.path.join(p, ".claude"),
            os.path.join(p, ".git", "hooks"), user_claude(), lib.PLUGIN] + adapter_files() + lib.held() + (
                [os.path.join(p, ".git")] if lib.borrowed() else [])


def holds(path):
    return any(under(item, path) for item in kept())


INTO = ("to", "into", "dest", "destination", "target", "new_path", "newpath", "new_name", "newname", "destination_path")


def strings(value, key=""):
    """(the name it came under, the text) for every text in a connected tool's input, however deep."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in strings(v, k)]
    if isinstance(value, list):
        return [p for v in value for p in strings(v, key)]
    return [(key, value)] if isinstance(value, str) else []


def takes_away(path):
    return guarded(path) or holds(path)


def braces(word):
    m = re.search(r"\{(?:([^{}]*,[^{}]*)|(\d+)\.\.(\d+)(?:\.\.-?(\d+))?|([A-Za-z])\.\.([A-Za-z]))\}", word)
    if not m:
        return [word]
    parts = (m.group(1) or "").split(",")
    if m.group(5):                                       # {a..e}
        low, high = sorted((ord(m.group(5)), ord(m.group(6))))
        parts = [chr(n) for n in range(low, high + 1) if chr(n).isalpha()]
    elif m.group(1) is None:                             # {01..12}, {01..12..2}
        a, b = m.group(2), m.group(3)
        wide = max(len(a), len(b)) if (len(a) > 1 and a[0] == "0") or (len(b) > 1 and b[0] == "0") else 0
        low, high = sorted((int(a), int(b)))
        step = int(m.group(4) or 1) or 1
        up = range(int(a), int(b) + 1, step) if int(a) <= int(b) else range(int(a), int(b) - 1, -step)
        parts = [str(n).zfill(wide) for n in up[:1000]]
    return [w for part in parts for w in braces(word[:m.start()] + part + word[m.end():])]


def globbed(full):
    """What a wildcard stands for: the files there, else the name in each folder there that fits."""
    if not re.search(r"[*?\[]", full):
        return [full]
    deep = "**" in full                                  # zsh, and bash with globstar, go down every folder
    found = list(itertools.islice(glob.iglob(full, recursive=deep), 5000))
    if os.path.lexists(full):                            # quoted, the word is the name of this very file
        found.append(full)
    if not found:
        top, name = os.path.split(full)
        found = [os.path.join(d, name) for d in glob.glob(top) if os.path.isdir(d)] if re.search(r"[*?\[]", top) else []
    return found or [full]


def meant(word, cwd, follow=False):
    """The one place a word becomes the paths it can mean, expanded in this folder as a shell would: braces,
    wildcards, and a dot pattern that also fits the folder above. Ask here, never abspath, for a word that may
    hold a pattern. follow: the word is written through, so a link at its end counts as what it points to."""
    out = []
    for one in braces(by_name(word)):                    # first: the "?" of "${NAME:?}" is no wildcard
        ways = [""]
        for part in re.split(r"(/)", one):               # Python's glob never matches "..", sh and zsh may
            up = part.startswith(".") and re.search(r"[*?\[]", part) and fnmatch.fnmatchcase("..", part)
            ways = [w + p for w in ways for p in ([part, ".."] if up else [part])][:64]
        for way in ways:
            full = abspath(way, cwd)
            if re.search(r"[*?\[]", way):
                out += [abspath(f, cwd) if follow else
                        os.path.join(followed(os.path.dirname(f)), os.path.basename(f)) for f in globbed(full)]
            else:
                out.append(full)
    return out


# zsh's and extglob's groups, and zsh's ${~...}: which files these name cannot be worked out here
GROUP = later(r"(?<![$<>=\w()])\([^()\s;&<>]+\)(?=/)|(?<=/)\([^()\s;&<>]*\|[^()\s;&<>]*\)|(?<![$<>=(;&|\s])\([^()\s;&<>]*\|[^()\s;&<>]*\)|\$\{~|(?<=\w)\([^()\s;&<>]+\)(?=[\w./*])|(?<![\w.-])(?:rm|rmdir|mv)(?: [^;&|()<>]*)? \([^()\s;&<>]+\)(?=\s|$)")
EXTGLOB = later(r"[@!+?*]\([^()]*\)")
CHANGES_FILES = later(r"(?<![\w.-])(?:rm|mv|cp|ln|tee|dd|truncate|shred|unlink|rmdir|install|rsync|sed|chmod|chown)(?![\w.-])|>")


def unworkable(cmd):
    """True for a line that changes files and names them by a pattern meant() cannot expand."""
    bare = re.sub(r'''\\.|'[^']*'|"(?:\\.|[^"\\])*"''', "Q", clean(cmd)[0])           # no here-document bodies, no comments
    found = GROUP.search(bare) or "extglob" in cmd and EXTGLOB.search(cmd) or ZSH_LINE.search(cmd) and GROUP.search(cmd)
    return bool(found and CHANGES_FILES.search(cmd))


def paths(args, cwd):
    """The path arguments, with braces and wildcards expanded as the shell would."""
    out, options = [], True
    for a in args:
        if a == "--":
            options = False
        elif not (options and a.startswith("-")) and a and not isinstance(a, Script):     # a program's text is no path
            out += meant(a, cwd)
    return out


def protected_files(folder):
    """The protected files inside a folder, for a find that filters by name."""
    p = lib.project()
    roots = [os.path.join(p, ".rulestop"), os.path.join(p, "RULES.md"), os.path.join(p, ".git", "hooks")]
    roots += [os.path.join(p, ".claude", n) for n in ("settings.json", "settings.local.json")]
    roots += [os.path.join(user_claude(), n) for n in ("settings.json", "settings.local.json", "plugins")]
    roots += [os.path.join(lib.PLUGIN, n) for n in ("scripts", "hooks", "packs", ".claude-plugin")]
    for root in roots + adapter_files() + lib.held():
        if under(root, folder) or under(folder, root):
            if os.path.isfile(root):
                yield root
            for top, dirs, names in os.walk(root):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                for name in names:
                    yield os.path.join(top, name)


def takes_protected(args, cwd):
    """True unless find is read through and none of the files it deletes is a protected one."""
    folders, deleted, runs, read_through = findread.read(args, cwd)
    if not read_through:
        return True
    deleted = list(deleted) + [f for *_, found in runs for f in found]
    ours = set()
    for top in folders:
        ours.update(map(lib.same, protected_files(top)))
    memory = lib.memory_folder()
    return any(lib.same(f) in ours or under(f, memory) or os.path.isdir(f) and (guarded(f) or holds(f))
               or names(SETTINGS + r"|(^|/)\.rulestop(/|$)", f.replace("\\", "/"))
               for f in deleted)


def takes_folder(args, cwd):
    """The protected folder a find would take as a whole (by -delete, or rm -r of what it found), else None."""
    if not {"-name", "-iname"} & set(args) or "-empty" in args:
        return None                                  # no folder is named; what an unnamed find takes is read below
    # -delete is asked what it matches: a folder it could not empty is still the folder the person named
    asked = [w for a in args for w in (["-exec", "rm", "-r", "{}", ";"] if a == "-delete" else [a])]
    _, _, runs, _ = findread.read(asked, cwd)
    whole = [f for _, words, _, found in runs if any(
        re.match(r"-[a-zA-Z]*[rR]|--recursive", w) for w in words) for f in found]
    return next((f for f in whole if os.path.isdir(f) and guarded(f)), None)


def find_problem(args, cwd):
    starts = []
    for a in args:
        if a.startswith("-") or a in ("(", "!"):
            break
        starts.append(a)
    runs = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-exec", "-execdir", "-ok")]
    if "-delete" not in args and all(os.path.basename(r) in READERS and os.path.basename(r) not in ("find", "sed") for r in runs):
        return None
    ran = [words for _, words, _ in findread.commands_in(findread.split(args)[3])]
    for words in ran:                        # what is written out in an -exec is judged as typed
        written = [w for w in words if w != "{}"]
        if len(written) > 1 and os.path.basename(written[0]) != "find":
            why = verb_problem(os.path.basename(written[0]), written[1:], cwd)
            if why:
                return why
    # only a plain delete of what was found: find's own tests can be read through and the files looked at
    plain = all(words[:1] and os.path.basename(words[0]) in REMOVERS and "{}" in words
                and all(w == "{}" or w.startswith("-") for w in words[1:]) for words in ran)
    taken = plain and takes_folder(args, cwd)
    if taken:
        return "it can delete or change protected files under %s" % taken
    if (ran or "-delete" in args) and plain and not takes_protected(args, cwd):
        return None
    names = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-name", "-iname")]
    loose = [args[k + 1].lower() for k, a in enumerate(args[:-1]) if a == "-iname"]
    unfiltered = not names or {"-o", "-not", "!"} & set(args)
    for start in paths(starts or ["."], cwd):
        if guarded(start):
            return "it can delete or change protected files under %s" % start
        if holds(start) and (unfiltered or any(fnmatch.fnmatch(os.path.basename(f), n) or n.lower() in loose
                and fnmatch.fnmatchcase(os.path.basename(f).lower(), n.lower()) for f in protected_files(start) for n in names)):
            return "it can delete or change protected files under %s" % start
    return None


def destination(source, dest):
    return os.path.join(dest, os.path.basename(source.rstrip(os.sep))) if os.path.isdir(dest) else dest


OVER = ("sort", "curl", "wget", "ditto", "tar", "bsdtar", "unzip")


def flag_values(args, short, long):
    """What follows -o or --output, joined or apart."""
    out = []
    for k, a in enumerate(args):
        m = re.fullmatch(r"-[A-Za-z]*?%s(.*)" % short, a) if short else None
        if a == long or m and not m.group(1):
            out += args[k + 1:k + 2]
        elif a.startswith(long + "="):
            out.append(a.split("=", 1)[1])
        elif m:                                    # -oNAME, and joined behind other letters: -soNAME
            out.append(m.group(1))
    return out


def unpacking(verb, args, cwd):
    """(the folder unpacked into, the archive or None), or None when nothing is unpacked."""
    if verb == "unzip":
        if {"-l", "-t", "-p", "-Z", "-v", "-z"} & set(args):
            return None
        into = (flag_values(args, "d", "--directory") or ["."])[0]
        archive = next((a for k, a in enumerate(args) if not a.startswith("-") and args[k - 1 if k else 0] != "-d"), None)
    else:
        first = args[0] if args and not args[0].startswith("-") else ""
        letters = first + "".join(a[1:] for a in args if re.match(r"-[A-Za-z]", a))
        if not ("x" in letters or "--extract" in args or "--get" in args) or "O" in letters or "--to-stdout" in args:
            return None
        into = (flag_values(args, "C", "--directory") or ["."])[0]
        archive = (flag_values(args, "f", "--file") or [None])[0]
        if first and "f" in first:
            archive = args[1] if len(args) > 1 else None
    return abspath(into, cwd), archive and abspath(archive, cwd)


def archived(path, whole=False):
    """The names in an archive, or None when they cannot be read here and now. A zip keeps its list in one place, so
    with whole it is read at any size, and no name is left out."""
    if not path or not os.path.isfile(path):
        return None
    large = os.path.getsize(path) > 20000000
    if large and not whole:
        return None
    import tarfile, zipfile                  # here: slow to load, and most commands open no archive
    try:
        if zipfile.is_zipfile(path):
            names = zipfile.ZipFile(path).namelist()
        elif large:
            return None
        else:
            with tarfile.open(path) as t:
                names = t.getnames()
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError):
        return None
    return names if whole else names[:5000]


def unpacked(verb, args, cwd):
    """The files an archive would be unpacked over. The archive's list of names is read, nothing is unpacked."""
    found = unpacking(verb, args, cwd)
    if not found or (verb == "unzip" and "-o" not in args) or any(   # these ask, or keep what is there
            a == "--keep-old-files" or verb != "unzip" and re.match(r"-[A-Za-z]*k", a) for a in args):
        return []
    into, archive = found
    out = [os.path.normpath(os.path.join(into, n)) for n in archived(archive) or []]
    return [f for f in out if os.path.isfile(f)]


def unpack_problem(verb, args, cwd):
    """Why this archive may not be unpacked, or None. New files count too: a settings file need not be there."""
    found = unpacking(verb, args, cwd)
    if not found:
        return None
    into, archive = found
    if guarded(into):
        return "it unpacks into a protected folder"
    listed = archived(archive, whole=True)
    if listed is None:
        if holds(into):
            return ("it unpacks, where protected files are, an archive whose list of names cannot be read first "
                    "(unpack into a folder of its own, with -C or -d)")
        return None
    out = [os.path.normpath(os.path.join(into, n)) for n in listed]
    kept = records()
    if any(guarded(f) or f in kept for f in out):
        return "it unpacks over a protected file"
    return None


def nothing_checked_there(dest):
    """True when dest is a folder outside the project, around it neither, with no file in it that checks an agent:
    no settings and no .rulestop of this project or another. A copy into it then writes over nothing."""
    project, dest = os.path.realpath(lib.project()), os.path.realpath(dest)
    if re.search(r"[$`]", dest) or under(dest, project) or under(project, dest):
        return False
    seen = 0
    for top, dirs, files in os.walk(dest):
        if any(is_guarded(os.path.join(top, n)) for n in dirs + files):
            return False
        seen += len(dirs) + len(files)
        if seen > 5000:
            return False
    return not os.path.isfile(dest)


# rsync's place on another computer, "rsync://host/path" or "host:path"
URL = later(r"(?a)rsync://(?:[\w.-]+@)?([\w.-]+)(?::\d+)?(?:/|$)")
FAR = later(r"(?a)(?:[\w.-]+@)?([\w.-]{2,})::?")
# the options a copy to another computer is read with: none of them writes or removes anything on this one
FAR_SHORT = later(r"-[avzrlptgoDnPhqciuHAXxSWREmbLkKICOJd]*(?:([ef])(.*))?")
FAR_ALONE = frozenset("""archive verbose compress progress stats recursive links times perms no-perms no-owner no-group
    omit-dir-times prune-empty-dirs safe-links copy-links quiet size-only ignore-existing existing update checksum
    partial human-readable itemize-changes dry-run delete delete-after delete-before delete-during delete-delay
    delete-excluded""".split())
FAR_VALUED = frozenset("exclude include exclude-from include-from filter chmod chown timeout bwlimit max-size min-size "
                       "port rsh".split())
PLAIN_SSH = later(r"ssh(?: +-[46Cq]| +-p *\d+| +-[il] +[\w.~/-]+| +-o +(?:StrictHostKeyChecking|BatchMode|ConnectTimeout)=[\w-]+)*")


def this_computer(host):
    """True when a name may mean this computer: then a copy "to a server" is read as one that lands here."""
    host = host.lower().rstrip(".")
    labels = host.split(".")
    if all(re.fullmatch(r"0x[0-9a-f]*|\d+", x) for x in labels):     # a number: only a plain address of another one
        return not (len(labels) == 4 and all(re.fullmatch(r"[1-9]\d{0,2}|0", x) for x in labels)
                    and labels[0] not in ("0", "127"))
    import socket                                 # only a copy to a server asks for the name
    own = socket.gethostname().lower().rstrip(".")
    short = own.split(".")[0]
    return "localhost" in (labels[0], labels[-1]) or host.startswith(("localhost", "ip6-l")) \
        or host in (own, short, short + ".local")


def far_copy(args):
    """True when an rsync line, read whole, sends to another computer. An option that is not listed, a remote shell
    other than a plain ssh, or a value written after the destination gives False: the line is read as before."""
    places, late, k, options = [], False, 0, True
    while k < len(args):
        a, name, value = args[k], None, None
        k += 1
        if options and a == "--":
            options = False
            continue
        if not options or not a.startswith("-") or a == "-":
            places.append(a)
            late = False
            continue
        if a.startswith("--"):
            name, eq, value = a[2:].partition("=")
            if name in FAR_ALONE and not eq:
                continue
            if name not in FAR_VALUED:
                return False
            value = value if eq else None
        else:
            m = FAR_SHORT.fullmatch(a)
            if not m:
                return False
            if not m.group(1):
                continue
            name, value = "rsh" if m.group(1) == "e" else "filter", m.group(2) or None
        if value is None:
            if k >= len(args):
                return False
            value = args[k]
            k += 1
        if name == "rsh" and not PLAIN_SSH.fullmatch(value):
            return False
        late = True
    if len(places) < 2 or late:
        return False
    m = (URL.match if places[-1].startswith("rsync://") else FAR.match)(places[-1])
    return bool(m) and not this_computer(m.group(1))


def poured(verb, args, sources, dest):
    """Why a copy of what is in a folder may not go where it goes, or None. "cp -R new/. here", "rsync -a new/ here"."""
    deep = verb == "ditto" or any(a in ("--recursive", "--archive") or re.match(r"-[A-Za-z]*[rRa]", a) for a in args)
    if not deep or not dest:
        return None
    for given, source in sources:
        if verb != "ditto" and not given.endswith(("/", "/.")):
            continue
        if not os.path.isdir(source):
            if holds(dest):
                return "it copies into a folder with protected files what cannot be looked at first"
            continue
        seen = 0
        free = nothing_checked_there(dest)
        for top, _, files in os.walk(source):
            for n in files:
                final = os.path.normpath(os.path.join(dest, os.path.relpath(os.path.join(top, n), source)))
                if guarded(final) and not (free and not any(under(final, r) for r in guarded_roots())) or final in records():
                    return "it writes over a protected file"
            seen += len(files)
            if seen > 5000:
                break
    return None


# The options by which a program writes over a file, beside ">", tee, cp, -o of sort and curl and -O of wget: one table
# for what is protected, kept, outside the project or holds a key. program: (short letters, long options). An option
# that only adds to a file is no loss and is not here. sed, awk, script, git config and perl are read by their own
# rules in option_writes; strace, ltrace and time stand in front of a program and are read where they are taken off
WRITE_OPTIONS = {"curl": ("Dc", ("--dump-header", "--cookie-jar", "--stderr", "--trace", "--trace-ascii", "--libcurl",
                                 "--etag-save", "--hsts")),
                 "wget": ("o", ("--output-file", "--save-cookies")), "iconv": ("o", ("--output",))}
PATCHERS = ("patch", "gpatch")
COMPILERS = ("cc", "gcc", "clang", "g++", "clang++", "c++")
FRONT_WRITES = {"strace": ("-A", "--output-append-mode"), "ltrace": (), "time": ("-a", "--append")}   # what makes -o add
# the other short options of these that take a value, so that the value is not read as letters
SHORT_VALUES = {"curl": "AbCdEeFHhKmoPQrTtuUwXxYyz", "wget": "aABDeiIlOPQtTUwX", "iconv": "ft"}
NOWHERE = ("", "-", "/dev/null", "/dev/stderr", "/dev/stdout")
OVERWRITTEN = "__over__"                      # the name a file written by a program in front is handed on under


def option_values(args, short, long, takes=""):
    """The values of these options: apart, joined, behind other letters, or after "="."""
    out, k = [], 0
    while k < len(args) and args[k] != "--":
        a = args[k]
        k += 1
        if a.startswith("--"):
            name, joined, value = a.partition("=")
            if name in long:
                out += [value] if joined else args[k:k + 1]
                k += not joined
        elif a.startswith("-"):
            for n, letter in enumerate(a[1:], 2):
                if letter in short or letter in takes:
                    if letter in short:
                        out += [a[n:]] if a[n:] else args[k:k + 1]
                    k += not a[n:]
                    break
    return out


def words_left(args, short, long=()):
    """The words that are no option and no value of one of these options."""
    out, k = [], 0
    while k < len(args):
        a = args[k]
        k += 1
        if a == "--":
            return out + args[k:]
        if a.startswith("--"):
            k += a in long
        elif a.startswith("-") and len(a) > 1:
            n = next((n for n, letter in enumerate(a[1:], 2) if letter in short), 0)
            k += bool(n) and not a[n:]
        else:
            out.append(a)
    return out


def patch_out(args):
    """The files "patch" is told to write: -o FILE, else the file named before the patch."""
    out = option_values(args, "o", ("--output",), "iprBDFgVYzd")
    if "--dry-run" in args:
        return []
    out = out or words_left(args, "iprBDFgVYzdo", ("--input", "--output", "--directory", "--reject-file"))[:1]
    folders = option_values(args, "d", ("--directory",), "iprBDFgVYzo")
    return [os.path.join(folders[-1], n) for n in out] if folders else out


def config_changes(rest):
    """True when these words of "git config" write."""
    words = [a for k, a in enumerate(rest) if not a.startswith("-")
             and not (k and rest[k - 1] in ("-f", "--file", "--type", "--default", "--blob"))]
    change = {"--unset", "--unset-all", "--add", "--replace-all", "--rename-section", "--remove-section"} & set(rest)
    read = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list", "-l"} & set(rest) \
        or words[:1] in (["get"], ["list"])
    return not read and bool(change or len(words) > 1)


def named_more(verb, args):
    """The files these programs write over: an archive, a second name, a key, a command of an editor."""
    if verb == "tar":
        first = args[0] if args and not args[0].startswith("-") else ""
        short = first + "".join(a[1:] for a in args if re.match(r"-[^-]", a))
        if "c" not in short and "--create" not in args:
            return []
        if "f" in first:                    # "tar czf FILE": the values follow in the order of the letters
            return args[1 + sum(c in "bC" for c in first[:first.index("f")]):][:1]
        return option_values(args, "f", ("--file",), "bCTX")
    if verb == "zip":
        return words_left(args, "bnPtx")[:1]
    if verb in ("ex", "vim", "nvim", "vi", "view"):
        if verb != "ex" and not any(re.match(r"-[a-zA-Z]*[es]", a) for a in args):
            return []
        lines = [a[1:] for a in args if a.startswith("+")]
        lines += [args[k + 1] for k, a in enumerate(args[:-1]) if re.fullmatch(r"-[A-Za-z]*c|--cmd", a)]
        return [m for line in lines for m in re.findall(r"(?:^|[|:%$\d\s])(?:w|wq|x|write)!\s+([^\s|]+)", line)]
    if verb == "uniq":
        return words_left(args, "fsw")[1:2]
    if verb == "openssl":
        return [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-out", "-keyout")]
    if verb == "ssh-keygen":            # these read the file that -f names, or edit a list of hosts
        if any(re.match(r"-[ylFRBeiLHsYpcrQkM]", a) for a in args):
            return []
        return option_values(args, "f", (), "abCEmNnPtVzIhOD")
    if verb == "xxd" and any(a.startswith("-r") for a in args):
        return words_left([a for a in args if not a.startswith("-r") and a not in ("-p", "-ps")], "scglon")[1:2]
    if re.fullmatch(r"python[\d.]*", verb) and "json.tool" in args and args[args.index("json.tool") - 1] == "-m":
        return words_left(args[args.index("json.tool") + 1:], "", ("--indent",))[1:2]
    if verb in ("split", "gsplit"):     # the pieces are the prefix with letters behind it
        words = words_left(args, "ablnC", ("--lines", "--bytes", "--suffix-length", "--number", "--line-bytes"))
        return glob.glob(glob.escape(words[1]) + "a[a-z]") if len(words) > 1 else []
    return []


def sed_files(script):
    """The files a sed program writes by "w FILE", as a command or as a flag of "s"."""
    out, i, n = [], 0, len(script)

    def past(end, i, pattern=False):
        while i < n and script[i] != end:
            if pattern and script[i] == "[":        # a bracket holds the sign as a plain letter: "/[/]/"
                m = re.compile(r"\[\^?\]?(?:\[:\w+:\]|[^\]\n])*\]").match(script, i)
                if m:
                    i = m.end()
                    continue
            i += 2 if script[i] == "\\" else 1
        return i + 1

    def line(i):
        end = script.find("\n", i)
        return n if end < 0 else end
    while i < n:
        c = script[i]
        if c in " \t\n;{}!,~+$" or c.isdigit():
            i += 1
        elif c == "/":
            i = past("/", i + 1, True)
            while i < n and script[i] in "IM":
                i += 1
        elif c == "\\":
            i = past(script[i + 1:i + 2], i + 2, True)
        elif c in "sy" and i + 1 < n:
            sign = script[i + 1]
            i = past(sign, past(sign, i + 2, c == "s"))
            while i < n and script[i] not in ";\n}":
                if script[i] == "w":
                    out.append(script[i + 1:line(i)].strip())
                    i = line(i)
                    break
                i += 1
        elif c in "wW":
            out.append(script[i + 1:line(i)].strip())
            i = line(i)
        elif c in "aic":                         # the text runs to the end of the line, and past a line ending in "\"
            end = line(i)
            while end < n and script[:end].endswith("\\"):
                end = line(end + 1)
            i = end
        elif c in "rR#":
            i = line(i)
        elif c in "bt:":
            m = re.compile(r"[^;\n]*").match(script, i + 1)
            i = m.end()
        else:
            i += 1
    return out


# in an awk program: a text, a comment, a pattern between slashes, a name, or one sign
AWK_WORD = later(r"""(?P<text>"(?:\\.|[^"\\\n])*")|(?P<note>\#[^\n]*)|(?P<pattern>(?:(?<=[(,~!{};&|\n])|^)[ \t]*/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n])*/)|(?P<name>\w+)|(?P<sign>>>|>=|\|\||.)""", re.S)


def awk_files(program):
    """The files an awk program writes over: a name in quotes right behind the ">" of a print or printf. A ">" in
    brackets or anywhere else compares."""
    out, depth, printing, words = [], 0, None, [m for m in AWK_WORD.finditer(program) if m.group().strip(" \t")]
    for k, m in enumerate(words):
        kind, word = m.lastgroup, m.group()
        if kind == "name" and word in ("print", "printf"):
            printing = depth
        elif kind == "sign" and word in ("(", "["):
            depth += 1
        elif kind == "sign" and word in (")", "]"):
            depth -= 1
        elif kind == "sign" and word in (";", "{", "}", "\n", "|", "||"):
            printing = None
        elif word == ">" and printing is not None and depth <= printing:
            deep = 0
            while words[k + 1 + deep:k + 2 + deep] and words[k + 1 + deep].group() == "(":
                deep += 1
            after = words[k + 1 + deep:k + 2 + deep]
            after += words[k + 2 + 2 * deep:k + 3 + 2 * deep] if [w.group() for w in
                     words[k + 2 + deep:k + 2 + 2 * deep]] == [")"] * deep else words[k + 2 + deep:k + 3 + deep]
            if after and after[0].lastgroup == "text" and (len(after) < 2 or after[1].group() in (";", "}", "\n")
                                                           or after[1].lastgroup == "note"):
                out.append(after[0].group()[1:-1].replace("\\/", "/"))
            printing = None
    return out


PERL_TAKES = later(r"""(?<![\w$@%>:])(?:truncate|unlink)\b\s*\(?\s*(["'])([^"'$@\\\n]+)\1""")


def option_writes(verb, args, cwd):
    """The files this command writes over by an option of its own, or by a program text that names them."""
    named = []
    if verb == OVERWRITTEN:
        named = list(args)
    elif verb in COMPILERS:            # "-o" begins the word: "-Wno-foo" and "-fopenmp" hold the letter and name nothing
        named = [a[2:] or "".join(args[k + 1:k + 2]) for k, a in enumerate(args) if a.startswith("-o")]
    elif verb in WRITE_OPTIONS:
        short, long = WRITE_OPTIONS[verb]
        named = option_values(args, short, long, SHORT_VALUES.get(verb, ""))
        if verb == "curl":          # "-w" writes into a file named in its text; ">>" adds
            for text in option_values(args, "w", ("--write-out",), SHORT_VALUES["curl"].replace("w", "") + "Dc"):
                named += re.findall(r"%output\{(?!>>)([^}]+)\}", text)
        else:
            named += [f + end for f in option_values(args, "", ("--warc-file",)) for end in (".warc", ".warc.gz")]
    elif verb in ("sed", "gsed"):
        args = [re.sub(r"^--e[a-z]*(?==|$)", lambda m: "--expression" if "--expression".startswith(m.group(0))
                       else m.group(0), a) for a in args]        # "--expr=" is read as the long name
        scripts = option_values(args, "e", ("--expression",), "fl")
        if not scripts and not any(a.startswith(("-f", "--file")) for a in args):
            scripts = [a for a in args if not a.startswith("-") or a == "-"][:1]
        named = sed_files("\n".join(scripts))
    elif verb in ("awk", "gawk", "mawk", "nawk"):
        k = 0
        while k < len(args) and args[k].startswith("-") and args[k] != "-":
            if args[k] == "--":
                k += 1
                break
            if args[k].startswith(("-f", "--file")):
                return []
            k += 2 if args[k] in ("-F", "-v") else 1
        named = awk_files(args[k]) if k < len(args) else []
    elif verb == "script":
        if not any(a == "--append" or re.match(r"-[A-Za-z]*a", a) for a in args):
            k = 0
            while k < len(args) and args[k].startswith("-"):
                k += 2 if re.fullmatch(r"-[A-Za-z]*[cEBIOmo]|--command|--log-(?:in|out|io|timing)", args[k]) else 1
            named = args[k:k + 1]
    elif verb == "git":
        sub_, rest = git_parts(args)
        if sub_ == "config":
            where = git_where(args, cwd)
            files = option_values(rest, "f", ("--file",))
            if files and config_changes(rest):
                cwd, named = where, files[-1:]
    elif verb == "perl":
        code = "\n".join(args[k + 1] for k, a in enumerate(args[:-1]) if re.fullmatch(r"-[A-Za-z0-9]*[eE]", a))
        if code:
            code, strings = uncommented(code, "pl")
            named = [m.group(2) for m in PERL_TAKES.finditer(code) if not quoted_at(strings, m.start())]
    else:
        named = named_more(verb, args)
    return [abspath(n, cwd) for n in named if n not in NOWHERE and not isinstance(n, Script)]


def written_over(verb, args, cwd):
    """The files sort -o, curl -o, wget -O, ditto and unpacking put their own text in."""
    if verb == "sort":
        named = flag_values(args, "o", "--output")
    elif verb == "curl":
        named = flag_values(args, "o", "--output")
    elif verb == "wget":
        named = flag_values(args, "O", "--output-document")
    elif verb == "ditto":
        found = paths(args, cwd)
        if len(found) < 2 or {"-c", "-x"} & set(args):
            return []
        dest = found[-1]
        out = []
        for source in found[:-1]:
            if os.path.isdir(source):
                out += list(overwritten(source, dest))
            else:
                out.append(destination(source, dest))
        return out
    else:
        return unpacked(verb, args, cwd) if verb in OVER else []
    return [abspath(n, cwd) for n in named if n not in ("-", "/dev/null")]


def linked(args, into, cwd):
    """True when ln would make a second way to a protected file, or to a folder that holds one."""
    names_ = [a for a in args if a != into and not a.startswith("-")]
    if not names_:
        return False
    soft = any(a == "--symbolic" or re.match(r"-[A-Za-z]*s", a) for a in args)
    sources = names_ if into or len(names_) == 1 else names_[:-1]
    start = cwd
    if soft:                       # a soft link's words are read from the folder the link lies in
        end = abspath(into, cwd) if into else abspath(names_[-1], cwd) if len(names_) > 1 else cwd
        start = end if into or os.path.isdir(end) else os.path.dirname(end)
    return any(takes_away(x) for x in paths(sources, start))          # a wildcard stands for what it finds


def verb_problem(verb, args, cwd):
    """Why this one command would change or remove something protected, or None."""
    flags = [a for a in args if a.startswith("-")]
    if any(guarded(x) or x in records() for x in option_writes(verb, args, cwd)):
        return "it writes over a protected file"
    # cp -l, link and rsync --link-dest make a second name for the same file, as ln does
    if verb == "link" or verb == "cp" and any(a == "--link" or re.match(r"-[A-Za-z]*l", a) for a in args) \
            or verb == "rsync" and any(a.startswith("--link-dest") for a in args):
        into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        if linked(args, into, cwd):
            return "it makes another way to a protected file (a link)"
    if any(guarded(x) or x in records() for x in edited(verb, args, cwd, False)):     # named, not walked into
        return "it writes to a protected file"
    if verb in REMOVERS:
        gone = [x for x in paths(args, cwd) if takes_away(x)]
        if gone:
            return "it removes a protected file, or a folder that holds one (%s)" % gone[0]
    elif verb in ("mv", "cp", "ln", "install", "rsync"):
        into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        if verb == "ln" and linked(args, into, cwd):
            return "it makes another way to a protected file (a link)"
        if verb in ("cp", "rsync"):
            names_ = [a for a in args if a != into and not a.startswith("-")]
            end = abspath(into or names_[-1], cwd) if names_ else None
            if verb == "rsync" and far_copy(args):
                return None                     # it goes to another computer: nothing here is written over
            why = poured(verb, args, [(a, abspath(a, cwd)) for a in (names_ if into else names_[:-1])], end)
            if why:
                return why
        found = paths([a for a in args if a != into], cwd)
        sources, dest = (found, abspath(into, cwd)) if into else (found[:-1], found[-1] if found else None)
        moved = [s for s in sources if takes_away(s)] if verb == "mv" else []
        if moved:
            return "it moves a protected file, or a folder that holds one (%s)" % moved[0]
        finals = [destination(s, dest) for s in sources] if dest else []
        over = [f for f in finals if guarded(f) or f in records() or f in kept()]
        if not over and dest and "--delete" in flags and takes_away(dest):
            over = [dest]
        if over:
            return "it writes over a protected file (%s)" % over[0]
    elif verb in ("chmod", "chown", "chgrp"):
        operands = [a for a in args if not a.startswith("-") or re.fullmatch(r"-[rwxXst]+", a)]
        mode, found = (operands[:1] or [""])[0], paths(operands[1:], cwd)
        recursive = any(f == "--recursive" or re.fullmatch(r"-[a-zA-Z]*R[a-zA-Z]*", f) for f in flags)
        adds_only = verb == "chmod" and re.fullmatch(r"[ugoa]*\+[rwxX]+(,[ugoa]*\+[rwxX]+)*", mode)
        hit = [x for x in found if guarded(x) or (recursive and not adds_only and holds(x))]
        if hit:
            return "it changes who may use a protected file (%s)" % hit[0]
    elif verb in ("tee", "touch", "truncate") or (verb in ("sed", "perl") and any(re.match(r"-[a-zA-Z]*i|--in-place", f) for f in flags)):
        # RULES.md may be added to, not emptied or rewritten: the edit tools are checked row by row, these are not
        guts = verb in ("truncate", "sed", "perl") or (verb == "tee" and not {"-a", "--append"} & set(args))
        if any(guarded(x) or (guts and x in records()) for x in paths(args, cwd)):
            return "it writes to a protected file"
    elif verb == "dd":
        if any(a.startswith("of=") and (guarded(abspath(a[3:], cwd)) or abspath(a[3:], cwd) in records()) for a in args):
            return "it writes to a protected file"
    elif verb in OVER:
        if any(guarded(x) or x in records() for x in written_over(verb, args, cwd)):
            return "it writes over a protected file"
        if verb == "ditto" and not {"-c", "-x"} & set(args):
            names_ = [a for a in args if not a.startswith("-")]
            if len(names_) > 1:
                return poured(verb, args, [(a, abspath(a, cwd)) for a in names_[:-1]], abspath(names_[-1], cwd))
        if verb in ("tar", "bsdtar", "unzip"):
            return unpack_problem(verb, args, cwd)
    elif verb == "find":
        return find_problem(args, cwd)
    return None


def git_fits(rest, where, cmd):
    """The files git itself would fit to a pattern it is handed: its "*" goes into folders, which a shell's does not.
    A pattern the shell has already filled in never reaches git as a pattern."""
    out = []
    for word in rest:
        if word.startswith("-") or not re.search(r"[*?\[]", word):
            continue
        if not re.search(r"""['"]%s""" % re.escape(word), cmd) and glob.glob(abspath(word, where)):
            continue
        p = lib.git(where, "ls-files", "-z", "--", word)
        out += [abspath(f, where) for f in p.stdout.split("\0") if f] if not p.returncode else []
    return out


def worktree(rest):
    """git restore was told to put back the files themselves; git takes --work for --worktree."""
    return any(a == "-W" or len(a) > 2 and "--worktree".startswith(a) for a in rest)


def loses_rows(sub, rest, operands, where):
    """True when git would put back an older RULES.md over rows that are not committed."""
    if sub == "reset":
        reaches = "--hard" in rest
    elif sub == "restore":
        reaches = not {"--staged", "-S"} & set(rest) or worktree(rest)
        reaches = reaches and any(under(rules_file(), x) for x in operands)
    elif sub == "checkout":
        reaches = any(under(rules_file(), x) for x in operands)
    else:
        return False
    if not reaches or not os.path.isfile(rules_file()):
        return False
    p = lib.git(lib.project(), "status", "--porcelain", "--", "RULES.md")
    return p.returncode == lib.NOT_ASKED or not p.returncode and p.stdout[:2] not in ("", "??")


# the programs that start another agent, and the words that start it with less than the person's checks
AGENTS = {"claude": ("--bare", "--safe-mode", "--dangerously-skip-permissions", "--allow-dangerously-skip-permissions"),
          "codex": ("--dangerously-bypass-approvals-and-sandbox", "--dangerously-bypass-hook-trust", "--yolo"),
          "gemini": ("--yolo", "-y", "--skip-trust"),
          "cursor-agent": ("--force", "-f", "--yolo"),
          "copilot": ("--allow-all", "--allow-all-tools", "--yolo"),            # each as its own --help says, 2026-12-23
          "grok": ("--always-approve",), "agy": ("--dangerously-skip-permissions",),
          "hermes": ("--yolo", "--accept-hooks", "--safe-mode"), "opencode": ("--auto",)}
PACKAGES = {"@anthropic-ai/claude-code": "claude", "@openai/codex": "codex", "@google/gemini-cli": "gemini",
            "@github/copilot": "copilot"}


def unchecked_start(verb, args, cwd, line):
    """True when this starts a second agent with its hooks, trust question or approvals switched off."""
    if verb in ("npx", "bunx", "pnpm", "yarn"):
        for k, a in enumerate(args):
            name = PACKAGES.get(re.sub(r"(?<=.)@[^@/]*$", "", a))
            if name:
                verb, args = name, args[k + 1:]
                break
    if verb not in AGENTS:
        return False
    if verb == "claude" and re.search(r"\bCLAUDE_CODE_SIMPLE=(?![\"']{2}|0\b|false\b|\s|;|$)", line):
        return True
    for k, a in enumerate(args):
        if a == "--":
            break
        flag, eq, value = a.partition("=")
        value = value if eq else (args[k + 1] if len(args) > k + 1 else "")
        if flag in AGENTS[verb] or re.fullmatch(r"-[A-Za-z]{2,}", a) and any("-" + c in AGENTS[verb] for c in a[1:]):
            return True                                          # -y, also written together with others: -yp
        if verb == "grok" and flag == "--permission-mode" and "bypass" in value.lower():
            return True
        if verb == "claude":
            if flag == "--settings":
                text = value if value.lstrip().startswith("{") else lib.read(abspath(value, cwd)) if value else ""
                if re.search(r'"disableAllHooks"\s*:\s*true', text):
                    return True
            if flag == "--setting-sources" and not {"user", "project"} <= {v.strip() for v in value.split(",")}:
                return True
            if flag == "--permission-mode" and value == "bypassPermissions":
                return True
        elif verb == "codex" and (flag == "--disable" and value == "hooks" or re.search(r"hooks[\w.]*=false", a)):
            return True
        elif flag == "--approval-mode" and value == "yolo":
            return True
    return False


# calls of this plugin's own modules that only the person makes: approving, accepting, switching off
OURS = later(r"""\b(?:lib|own)\.(?:approve|accept)\s*\(|\bbudget\.(?:approve|main)\s*\(|\bown\.main\s*\(|"""
                  r"""\bsetup\.main\s*\(\s*\[\s*['"]--|\bfrom\s+(?:budget|own|lib)\s+import\b[^\n;]*\b(?:approve|accept)\b""")


# THE PERSON'S ORDERS: one table, one rule. An order here asks the person for a yes, or is theirs to give. The agent
# is refused it however it is dressed: run plainly, fed a yes, on a made terminal, from a here document, from a file
# or from a program's text. A new order that asks the person goes into this table.
GIT_HOOK = ("pre-commit", "pre-push", "reference-transaction", "gate_check")   # "allow NUMBER" answers its question
ALWAYS = {"words_kept": r"on|off|show|empty", "budget": r"approve|refuse", "publish": r"(?!-h(?!\S)|--help)\S+",
          "relay": r"start", "company": r"free", "adapt": r"ask(?= +[0-9a-f]{10}(?![\w-]))", "connect": r"--remove",
          "setup": r"--switch-on-again|--forget|--remove-git-hooks|--pack-off|--test-command|"
                   r"--mode(?=[ =]+(?!(?:stop|block)(?!\S))\S)",
          **{name: r"allow(?= +[0-9a-f]{10}(?![\w-]))" for name in GIT_HOOK}}
# the agent may run these plainly (a marked worktree, to be told what is missing, or because the hook then asks the
# person: own.wanted); never with an answer fed in
FED = {"company": r"may-clear|iam|member|team", "setup": r"--accept-settings|--approve-command|--remove-check|--change-check"}
FEEDS = later(r"""(?<![\w-])(?:script\s+-\w+|expect|spawn|pexpect|pty|unbuffer|socat|yes)(?![\w-])|\binput\s*=|"""
              # something put on the order's input: a pipe into it, or a file or here text
              r"""(?<!\|)\|(?!\|)[^;&|\n]*(?:company|setup)\.py|(?:company|setup)\.py[^;&|\n]*<""")
RUNS = later(r"""subprocess|os\.(?:system|popen|spawn|exec)|\bpty\b|\bspawn\b|pexpect|child_process|\bsystem\s*\(|"""
             r"""\bexec\w*\s*\(|\bscript\s+-""")
# a script, its words in between, then an order: read in text where quotes, commas and brackets are blanked
ORDERED = later(r"""(?<![\w-])((?:[^\s;|&<>]*[/\\])?(%s))(\.py)?((?:[ \t]+[^\s;|&<>]+){0,6}?)[ \t]+"""
                r"""(?=(--?[\w-]+|[^\s;|&<>]+))""" % "|".join(sorted(set(ALWAYS) | set(FED), key=len, reverse=True)))


def their_own(path, where):
    """True when this is a script of the person's that only has the name of one of ours."""
    full = abspath(path, where)
    return os.path.isfile(full) and not under(os.path.realpath(full), os.path.realpath(lib.PLUGIN))


def copied_order(path, where):
    """The name of the order script of ours that this file is a copy of, to the byte, else ""."""
    full = abspath(path, where)
    if not os.path.isfile(full):
        return ""
    for name in sorted(set(ALWAYS) | set(FED)):
        ours = os.path.join(lib.PLUGIN, "scripts", name + ".py")
        if os.path.isfile(ours) and filecmp.cmp(full, ours, shallow=False):
            return name
    return ""


def order_of(name, rest, fed):
    """The order that rest (the words after a script's name) begins with, when it is the person's. Else ""."""
    said = " ".join(rest)
    for table in (ALWAYS, FED) if fed else (ALWAYS,):
        if name not in table:
            continue
        # these two take their order first; the others take it as a flag or after other words
        lead = r"^" if name in ("words_kept", "budget", "relay", "company", "adapt", "publish") + GIT_HOOK else r"(?:^| )"
        m = re.search(lead + r"(?:%s)(?![\w-])" % table[name], said)
        if m:
            return "%s %s" % (name, m.group().strip())
    return ""


def persons_command(verb, args, where, fed):
    """The person's order this one command gives, or ""."""
    words = [verb] + list(args)
    k = 0
    if re.match(r"(python|pypy|py)[\d.]*(\.exe)?$", os.path.basename(verb)):
        k = 1
        while k < len(words) and words[k].startswith("-") and words[k] != "-m":
            k += 2 if words[k] in ("-W", "-X") else 1
        if words[k:k + 1] == ["-c"]:
            return ""
        module = words[k:k + 1] == ["-m"]
        k += module
    if k >= len(words) or words[0] in READERS:
        return ""
    name = re.sub(r"\.py$", "", re.split(r"[/\\]", words[k])[-1])
    copied = copied_order(words[k], where)
    name, hook = copied or name, name in GIT_HOOK
    if not (words[k].endswith(".py") or copied or hook or k and words[k - 1] == "-m"):
        return ""
    if not (copied or hook or name == "budget" or k and words[k - 1] == "-m") and their_own(words[k], where):
        return ""
    return order_of(name, words[k + 1:], fed)


def persons_text(code, where, fed):
    """The person's order a program's text gives, or "". Only a text that starts programs is read so."""
    if not RUNS.search(code):
        return ""
    plain = re.sub(r"""\\[nrt]|[\[\](){}'",+=`]""", " ", code)
    for m in ORDERED.finditer(plain):
        path, name = m.group(1) + (m.group(3) or ""), m.group(2)
        if not (m.group(3) or name in GIT_HOOK):
            continue
        if not (name in GIT_HOOK or name == "budget") and their_own(path, where):
            continue
        said = order_of(name, plain[m.start(4):].split("\n")[0].split()[:8], fed)
        if said:
            return said
    return ""


def persons_order(cmd, found):
    """The person's order anywhere in what this line runs, or ""."""
    ours = under(os.path.realpath(lib.PLUGIN), os.path.realpath(lib.project()))     # the plugin being worked on
    texts, commands_ = [], []
    for verb, args, _, where, here, _, _ in found:
        commands_.append((verb, args, where))
        base = os.path.basename(verb).rstrip("0123456789.")
        if base == "script":                                    # a Mac's script takes the command after its file
            after = [k for k, a in enumerate(args) if not a.startswith("-")][1:]
            if after:
                commands_.append((args[after[0]], args[after[0] + 1:], where))
        handed_in = [lib.read(a.path) for a in args if isinstance(a, Script)]
        if base in SHELLS + ("source", ".", "expect"):
            named = [abspath(a, where) for a in args if not a.startswith("-") and os.path.isfile(abspath(a, where))]
            for text in handed_in or [lib.read(n) for n in named[:1]]:
                texts.append((text, where))
                if base != "expect" and len(text.split("\n")) <= SHORT_SCRIPT:
                    with contextlib.suppress(ValueError):
                        commands_ += [(v, a, w) for v, a, _, w, _, _, _ in commands(text, str(where))]
            if base == "expect":
                texts.append((here + "\n" + "\n".join(args), where))
        elif base in INTERPRETERS:
            inline = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-c", "-e")), "")
            texts += [(t, where) for t in [inline, here] + handed_in]
    said_line = cmd
    for verb, args, _ in commands_:             # a check's own entry is data: its words feed nothing
        if any(a.endswith("setup.py") for a in [verb] + list(args)):
            for flag, value in zip(args, args[1:]):
                if flag == "--change-check" and value.startswith("{"):
                    said_line = said_line.replace(value, " ")
    fed = bool(FEEDS.search("\n".join([said_line] + [t for t, _ in texts])))
    for verb, args, where in commands_:
        said = persons_command(verb, args, where, fed)
        if said:
            return said
    if not ours:
        for text, where in texts:
            said = persons_text(text, where, fed)
            if said:
                return said
    return ""


# the program that holds Codex's question, imported or run from program text
PERSONS = later(r"""\b(?:adapt\.main|codex\.person)\s*\(|\brun_(?:path|module)\s*\([^)]*adapt""")


def plugin_named(text):
    """True when the text holds this plugin's own folder, with either slash: Windows takes both."""
    def plain(value):
        value = re.sub(r"/+", "/", value.replace("\\", "/"))
        return value.lower() if os.name == "nt" else value
    return plain(lib.PLUGIN) in plain(text)


def feeds_record(verb, args, where, line):
    """True when the command runs one of the plugin's programs that write the session record. Only the hooks do."""
    words = [verb] + args
    if verb in READERS:
        return False
    for k, w in enumerate(words):
        module = w in ("record", "adapt") and k and words[k - 1] == "-m"
        if not (re.search(r"(^|[/\\])(record|adapt)\.py$", w) or module):
            continue
        here = abspath(".", where) if module else abspath(w, where)
        if not (under(here, lib.PLUGIN) or "PLUGIN_ROOT" in w or "rulestop" in w.lower()
                or not k and plugin_named(line)):           # run by its own path: only the name is left in verb
            continue
        # "adapt.py ask NUMBER" carries the person's yes for Codex; with an event it writes the record
        if not w.endswith(("adapt.py", "adapt")) or "".join(words[k + 1:k + 2]) == "ask" \
                or re.match(r"(pre|post|stop|reply|start)", "".join(words[k + 2:k + 3])):
            return True
    return False


def protected_named(text):
    return names(CODE_NAMES, text) or any(
        names(re.escape(os.path.relpath(f, lib.project())), text) for f in adapter_files() + lib.held())


def writes_protected(script, where):
    """In a program file what counts is what it writes to: targets.py shows that for Python and Node, and
    other files are judged by the words below."""
    if any(guarded(abspath(n, where)) or abspath(n, where) == rules_file() for n in handed(script, where)):
        return True
    if script.kind in ("py", "js"):
        import targets
        found = targets.written(str(script), [script.path] + list(script.argv), script.path, script.kind == "py", where)
        if found is not None:
            return any(guarded(abspath(n, where)) or abspath(n, where) == rules_file() for n in found)
    code, strings = uncommented(script, script.kind)
    held_in = set()
    for line in code.split("\n"):
        set_here = re.match(r"\s*(?:const |let |var |my )?\$?([A-Za-z_]\w*)\s*=(?!=)", line)
        if set_here and protected_named(line):
            held_in.add(set_here.group(1))
    for m in CODE_WRITES.finditer(code):
        if quoted_at(strings, m.start()):
            continue
        start = code.rfind("\n", 0, m.start()) + 1
        line = code[start:].split("\n")[0]
        if protected_named(line) or any(re.search(r"\b%s\b" % n, line) for n in held_in):
            return True
    return False


OWN_LOADS = r"(?:\bimport\s+|\bfrom\s+|(?:__import__|import_module|run_module)\(\s*[\"'])(?:scripts\.)?(?:%s)\b|-m\s+(?:scripts\.)?(?:%s)\b"
OWN_BY_PATH = r"\b(?:run_path|spec_from_file_location|SourceFileLoader)\b"


def loads_ours(cmd, found):
    """True when a Python program of the agent's takes one of Rulestop's own scripts in and runs it, which would
    change the record or the settings past every check. A project that holds the plugin is being worked on."""
    plugin = os.path.realpath(lib.PLUGIN)
    if under(plugin, os.path.realpath(lib.project())):
        return False
    scripts = os.path.join(plugin, "scripts")
    mine = "|".join(sorted(re.escape(f[:-3]) for f in os.listdir(scripts) if f.endswith(".py")))
    loads = re.compile(OWN_LOADS % (mine, mine))
    said = cmd.replace("\\", "/")
    near = any(p.replace("\\", "/") in said for p in (plugin, lib.PLUGIN)) or "CLAUDE_PLUGIN_ROOT" in said \
        and not re.search(r"(?<![\w$])CLAUDE_PLUGIN_ROOT=", said) \
        and os.path.realpath(os.environ.get("CLAUDE_PLUGIN_ROOT") or os.sep) == plugin
    for verb, args, _, where, here, _, lead in found:
        if not re.match(r"(python|pypy)[\d.]*(\.exe)?$", os.path.basename(verb)):
            continue
        text = "\n".join([said] + [lib.read(a.path) for a in args if isinstance(a, Script)])
        inside = under(os.path.realpath(str(where)), scripts)
        if (inside or near) and (loads.search(text) or near and re.search(OWN_BY_PATH, text)):
            return True
    return False


def bash_problem(cmd, cwd):
    """Why a shell command may not run, or None."""
    if unworkable(cmd):
        return "it changes files named by a group pattern that this check cannot expand; write the names out"
    try:
        found = list(commands(cmd, cwd))
    except ValueError:
        if names(CODE_NAMES, cmd):
            return "a command this check cannot read names a protected file"
        return None
    through_xargs, named = False, False
    import ahead
    kept_tmp = os.environ.get("TMPDIR") and folder.leaves("TMPDIR", cmd, *ahead.texts(cmd, cwd))
    for verb, args, targets, where, here, xargs, lead in found:
        if any("hookspath" in w.lower() for w in lead):
            return "it points git away from its hooks"
        for t, appends in targets:
            for full in meant(t, where, follow=True):
                if guarded(full):
                    return "it writes to a protected file (%s)" % full
                if not appends and full in records():
                    return "it would overwrite %s" % os.path.basename(full)
        ours = verb not in READERS and any(a.endswith("setup.py") for a in [verb] + args)   # the flags mean nothing elsewhere
        if "--forget" in args and ours:
            return "it would forget that this project is switched on (--forget)"
        if verb in ("echo", "printf"):
            broken = lib.bad_rows("\n".join(a.replace("\\n", "\n") for a in args), lib.read(rules_file()))
            if broken and any(appends and abspath(t, where) == rules_file() for t, appends in targets):
                return "it would add a broken row to RULES.md (%s)" % "; ".join(broken[:3])
        if "--remove" in args and verb not in READERS and any(a.endswith("connect.py") for a in [verb] + args):
            return "it would take the checks out of another tool (connect.py --remove)"
        if "--remove-git-hooks" in args and ours:
            return "it would remove the git hooks"
        if ours and "--switch-on-again" in args:
            return "it would switch on again what was taken off, which is the person's to type (--switch-on-again)"
        if ours and ("--pack-off" in args or ("--mode" in args and args[args.index("--mode") + 1:][:1] not in (["stop"], ["block"]))):
            return "it would switch a pack off or weaken it"
        if "--test-command" in args and ours:
            return "it would set the command that has to pass before a merge"
        named = named or any(a and not a.startswith("-") and guarded(abspath(a, where)) for a in args)
        through_xargs = through_xargs or (xargs and (verb in REMOVERS or verb in ("mv", "tee", "truncate", "chmod")
                                                     or verb == "rsync" and far_copy(args)))   # names land after the server
        if feeds_record(verb, args, where, cmd):
            return "it would write the session record (record.py, adapt.py), which only the checks' own hooks do"
        if unchecked_start(verb, args, where, cmd):
            return "it starts a second agent with its checks, trust question or approvals switched off"
        if verb == "claude" and {"plugin", "plugins"} & set(args) and {"disable", "uninstall", "remove", "rm", "prune"} & set(args):
            return "it would switch a plugin off"
        if verb == "git":
            sub, rest = git_parts(args)
            if any("core.hookspath" in a.lower() for a in args) or (sub in ("push", "merge") and any(a.startswith("--no-v") for a in rest)):
                return "it skips the git hooks"
            if sub in ("commit", "pull", "am", "rebase") and ("--no-verify" in rest or (
                    sub == "commit" and any(re.match(r"-[aqvseipoz]*n", a) and " " not in a for a in rest))):
                return "it skips the git hooks"
            operands = paths(rest, where)
            if sub in ("checkout", "restore", "reset"):
                operands += git_fits(rest, where, cmd)
            if loses_rows(sub, rest, operands, where):
                return "it would throw away changes to RULES.md that are not committed"
            if sub in ("rm", "mv") and any(takes_away(x) for x in operands):
                return "git would remove or move a protected file"
            if sub in ("checkout", "restore", "reset") and any(guarded(x) for x in operands):
                return "git would rewrite a protected file"
            if sub == "clean" and any(re.match(r"-[a-zA-Z]*f|--force", a) for a in rest) and not (
                    "--dry-run" in rest or any(re.match(r"-[a-zA-Z]*n", a) for a in rest)):
                if not operands or any(takes_away(x) for x in operands):
                    return "it can delete the rule settings"
        inline = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-c", "-e")), "")
        if verb.rstrip("0123456789.") in INTERPRETERS:
            code = inline + "\n" + here
            if (under(where, lib.PLUGIN) or plugin_named(code)) and re.search(r"\b(import|from)\s+(record|adapt)\b", code):
                return "the program text writes the session record, which only the checks' own hooks do"
            if (under(where, lib.PLUGIN) or plugin_named(code)) and PERSONS.search(code):
                return "the program text answers Rulestop's own question, which is only the person's to do"
            if OURS.search(code) or under(where, lib.PLUGIN) and re.search(r"\b(import|from)\s+(setup|budget|own)\b", code):
                return "the program text runs this plugin's own orders, which are the person's"
            script = next((a for a in args if isinstance(a, Script)), None)
            if script and writes_protected(script, where) or not script and protected_named(code) and CODE_WRITES.search(code):
                return "the program text writes to a protected file"
        # a copy into "$TMPDIR/..." is judged where it really goes, when the line leaves that variable alone
        if verb in ("cp", "rsync", "ditto") and kept_tmp:
            args = [re.sub(r"^\$(?:\{TMPDIR\}|TMPDIR(?![A-Za-z0-9_]))", lambda m: os.environ["TMPDIR"], a) for a in args]
        if fed_patch(verb, args, where, found):
            return "it writes to a protected file"
        problem = verb_problem(verb, args, where)
        if problem:
            return problem
    said = persons_order(cmd, found)
    if said:
        return "it would give an order that is only the person's, typed in their own terminal (%s)" % said
    if through_xargs and named:
        return "it hands a protected file to xargs"
    if loads_ours(cmd, found):
        return "a program of yours would load Rulestop's own scripts, which write its protected settings; " \
            "run a script by its documented command instead"
    return None



# PowerShell's words for writing, removing and moving, so that a protected file named with one is seen
# (learn.microsoft.com about_aliases; sc is Windows PowerShell's Set-Content, sp and si write properties and items)
PS_WORDS = (("set-content|sc|out-file|clear-content|clc|clear-item|cli|new-item|ni|tee-object|set-item|si|"
             "set-itemproperty|sp|clear-itemproperty|clp|remove-itemproperty|rp|rename-itemproperty|rnp|move-itemproperty|mp|"
             "copy-itemproperty|cpp|export-csv|epcsv|export-clixml", "tee"), ("add-content|ac", "tee -a"),
            ("remove-item|ri|del|erase|rd", "rm"), ("move-item|rename-item|mi|ren|rni|move", "mv"),
            ("copy-item|cpi|copy|xcopy", "cp"), ("set-location|sl|chdir", "cd"), ("push-location", "pushd"))


def slashed(cmd):
    """The line with each backslash that leads to a name turned into "/", as PowerShell and cmd read a path. Bash's own
    "\\;", "\\(" and "\\ " stay: read as "/;" the end of an ordinary find would name the whole drive."""
    return re.sub(r"\\(?=[\w.*$~%{@#+-])", "/", cmd)


# powershell -c "..." and pwsh -Command '...': a whole line of PowerShell, quoted
PS_WRAPPED = later(r"""(?i)(^|[;&|{(\n]\s*)(?:powershell|pwsh)(?:\.exe)?"""
                        r"""(?:\s+-(?!c\s|command\s)\w+(?:\s+(?!-)[^\s"';|]+)?)*\s+-(?:c|command)\s+"""
                        r"""("(?:`.|""|[^"`])*"|'(?:''|[^'])*')""")


# cmd /c "..." and /k: the same for cmd's words; unquoted, the rest of the line is the order
CMD_WRAPPED = later(r"""(?i)(^|[;&|{(\n]\s*)cmd(?:\.exe)?(?:\s+/(?![ck]\b)\w(?::\w+)?)*\s+/[ck](?![\w-])\s*"""
                         r"""(?:"([^"]*)"|'((?:''|[^'])*)')?""")


def ps_unwrap(cmd):
    """The line with each such order written out as the line it is."""
    def inner(m):
        quote, body = m.group(2)[0], m.group(2)[1:-1]
        if quote == '"':
            body = re.sub(r'`(.)|""', lambda x: x.group(1) or '"', body)
        else:
            body = body.replace("''", "'")
        return m.group(1) + body
    for _ in range(2):
        cmd = PS_WRAPPED.sub(inner, cmd)
        cmd = CMD_WRAPPED.sub(lambda m: m.group(1) + (m.group(2) or (m.group(3) or "").replace("''", "'")), cmd)
    return ps_filled(cmd)


def ps_as_bash(cmd):
    cmd = ps_unwrap(cmd)
    cmd = re.sub(r"(?i)(?<=\s)-outfile(?:\s*:\s*|\s+)", "> ", cmd)         # Invoke-WebRequest and its short names
    for words, put in PS_WORDS:
        cmd = re.sub(r"(?i)(^|[;&|{(\n]\s*)(?:microsoft\.powershell\.\w+[\\/])?(?:%s)(?=\s|$)" % words, r"\g<1>" + put, cmd)
    return cmd


# ---------- a PowerShell or cmd line, read as the Bash line that does the same (the Safety pack) ----------
# the names are those of learn.microsoft.com: about_aliases, using-aliases and each command's own page
PS_DOES = {"remove-item": "rm", "ri": "rm", "del": "rm", "erase": "rm", "rd": "rm", "rm": "rm", "rmdir": "rm",
           "clear-content": "clear", "clc": "clear", "move-item": "mv", "mi": "mv", "move": "mv", "mv": "mv",
           "robocopy": "mirror", "robocopy.exe": "mirror", "set-location": "cd", "sl": "cd", "chdir": "cd", "cd": "cd",
           "push-location": "pushd", "get-childitem": "list", "gci": "list", "dir": "list", "ls": "list",
           "get-item": "list", "gi": "list", "cmd": "shell", "cmd.exe": "shell", "powershell": "shell",
           "powershell.exe": "shell", "pwsh": "shell", "pwsh.exe": "shell", "get-content": "cat", "gc": "cat",
           "type": "cat", "cat": "cat", "select-string": "grep", "sls": "grep", "copy-item": "cp", "cpi": "cp",
           "copy": "cp", "cp": "cp"}
BASH_TOO = {"rm", "rmdir", "mv", "cd", "ls", "dir", "cat", "cp", "type"}           # words bash has: left alone in a shell called Bash
PS_VALUES = ("path", "literalpath", "filter", "include", "exclude", "credential", "stream", "erroraction", "errorvariable",
             "warningaction", "informationaction", "outvariable", "outbuffer", "pipelinevariable", "destination",
             "newname", "depth", "attributes", "pattern", "totalcount", "tail", "encoding", "readcount", "delimiter",
             "context", "filepath", "value", "argumentlist")
PS_SWITCHES = ("recurse", "force", "whatif", "confirm", "verbose", "debug", "passthru", "file", "directory", "hidden", "name", "quiet", "list", "append")
PS_SHORT = {"lp": "literalpath", "pspath": "literalpath", "wi": "whatif", "cf": "confirm", "ea": "erroraction",
            "wa": "warningaction", "ev": "errorvariable", "ov": "outvariable", "ob": "outbuffer", "pv": "pipelinevariable"}
DOTNET = later(r"(?i)\[(?:System\.)?IO\.(File|Directory)\]::Delete\(\s*('[^']*'|\"[^\"]*\"|[^,()]+)")


def ps_parts(cmd):
    """[(statement, what follows it)]: split at ; & && || | { } and line ends, outside quotes, here-strings,
    comments and bash heredocs."""
    out, cur, i, quote, depth, docs = [], [], 0, "", 0, []
    n = len(cmd)

    def cut(sep):
        out.append(("".join(cur), sep))
        del cur[:]
    while i < n:
        c = cmd[i]
        if quote:
            if c == "`" and quote == '"' and i + 1 < n:
                cur.append(cmd[i:i + 2])
                i += 2
                continue
            cur.append(c)
            quote = "" if c == quote else quote
        elif cmd[i:i + 2] in ("@'", '@"'):                  # a here-string is words, not commands
            end = cmd.find("\n%s@" % cmd[i + 1], i + 2)
            end = n if end < 0 else end + 3
            cur.append(cmd[i:end])
            i = end
            continue
        elif cmd[i:i + 2] == "<#":
            end = cmd.find("#>", i + 2)
            i = n if end < 0 else end + 2
            continue
        elif c == "#" and word_starts(cmd, i, " \t\n;|{(", "`"):
            end = cmd.find("\n", i)
            i = n if end < 0 else end
            continue
        elif c == "`" and i + 1 < n:
            # a blank or sign it takes as it stands goes on quoted: the line is read again the bash way, where "`"
            # would open a command and what follows it could pass for a comment
            cur.append(" " if cmd[i + 1] == "\n" else "'%s'" % cmd[i + 1] if cmd[i + 1] in " \t;&|()#" else cmd[i:i + 2])
            i += 2
            continue
        elif c in "'\"":
            quote = c
            cur.append(c)
        elif cmd[i:i + 2] == "<<" and re.match(r"<<-?\s*['\"]?[A-Za-z_]", cmd[i:]) and cmd[i + 2:i + 3] != "<":
            m = re.match(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1", cmd[i:])
            docs.append(m.group(2))
            cur.append(m.group(0))
            i += len(m.group(0))
            continue
        elif c == "\n" and docs:                            # the heredoc's body stays with its line
            end = i
            for word in docs:
                m = re.compile(r"(?m)^\t*%s$" % word).search(cmd, end + 1)
                end = m.end() if m else n
            cur.append(cmd[i:end])
            docs, i = [], end
            continue
        elif cmd[i:i + 2] == "{}":                          # find's own word
            cur.append("{}")
            i += 2
            continue
        elif cmd[i:i + 2] == "${":
            end = cmd.find("}", i)
            end = n if end < 0 else end + 1
            cur.append(cmd[i:end])
            i = end
            continue
        elif c in "()":
            depth = max(depth + (1 if c == "(" else -1), 0)
            cur.append(c)
        elif cmd[i:i + 2] in ("&&", "||") and not depth:
            cut(cmd[i:i + 2])
            i += 2
            continue
        elif c in ";|{}\n" and not depth or c == "&" and not depth and cmd[i - 1:i] != ">" and cmd[i + 1:i + 2] != ">":
            cut(c)
        else:
            cur.append(c)
        i += 1
    if quote:
        raise ValueError("a quote is not closed")
    cut("")
    return out


def ps_words(text):
    """The words of one statement, each a list of (value, how it was quoted): a comma joins two into one list."""
    words, part, quote, raw, comma, i = [], [], "", "", False, 0

    def end(sep=False):
        nonlocal raw, quote, comma
        if raw or quote:
            item = (raw, quote)
            if comma and words:
                words[-1].append(item)
            else:
                words.append([item])
            raw, quote, comma = "", "", False
        if sep:
            comma = True
    depth = 0
    while i < len(text):
        c = text[i]
        if c in "'\"":
            j, got = i + 1, ""
            while j < len(text):
                if text[j] == c and text[j + 1:j + 2] == c:        # '' and "" are one quote mark
                    got, j = got + c, j + 2
                elif text[j] == c:
                    break
                elif c == '"' and text[j] == "`" and j + 1 < len(text):
                    got, j = got + text[j + 1], j + 2
                else:
                    got, j = got + text[j], j + 1
            raw, quote, i = raw + got, c if not raw or quote == c else '"', j + 1
            continue
        if c == "`" and i + 1 < len(text):
            raw, i = raw + text[i + 1], i + 2
            continue
        depth += (c == "(") - (c == ")")
        if c in " \t\r" and depth <= 0:
            end()
        elif c == "," and depth <= 0:
            end(True)
        else:
            raw += c
        i += 1
    end()
    return words


def ps_value(value, quote, windows):
    """One word as bash is to read it: the folders PowerShell and cmd name written out, an unknown variable kept."""
    if quote != "'":
        home, temp = os.path.expanduser("~"), tempfile.gettempdir()

        def named(m):
            name = next(g for g in m.groups() if g)
            up = name.upper()
            if up in ("HOME", "USERPROFILE"):
                return home
            if up in ("TEMP", "TMP"):
                return temp
            return "$PWD" if up == "PWD" else "$" + name
        value = re.sub(r"(?i)\$\{env:(\w+)\}|\$env:(\w+)|%(\w+)%|\$\{?(HOME|PWD)\b\}?", named, value)
        value = re.sub(r"^~(?=[/\\]|$)", lambda m: home, value)
        if value.startswith(("(", "@(")) or "$(" in value:
            value = "$EXPR"
        value = re.sub(r"\$_(?:\.\w+)*", "$PIPED", value)
    value = value.replace("\\", "/")
    drive_at = re.match(r"(?i)^(?:filesystem::)?([a-z]):(/|$)", value)
    if drive_at and not windows:                        # a drive is no folder of this system: never inside the project
        value = "/" + value
    elif windows and re.match(r"/tmp(?=/|$)", value):    # PowerShell's and cmd's /tmp is a folder on the drive
        value = (os.path.splitdrive(lib.project())[0] or "C:") + value
    return value


def ps_quoted(value):
    if "$" in value and not value.startswith("'"):
        return '"%s"' % re.sub(r'(["\\`])', r"\\\1", value)
    return shlex.quote(value)


def ps_args(words, windows, cmd_switches=False):
    """(names, values by parameter, switches) of a command's words."""
    plain, given, switches = [], {}, set()
    k = 0
    while k < len(words):
        value, quote = words[k][0]
        items = [ps_value(v, q, windows) for v, q in words[k]]
        k += 1
        if not quote and re.match(r"(?:\d|\*)?>", value):       # a redirect, and the file it names
            k += value.endswith(">")
            continue
        if not quote and cmd_switches and re.match(r"(?i)^(/[a-z](:[\w-]*)?)+$", value):
            switches |= {"recurse"} if "/s" in value.lower() else set()
            continue
        m = not quote and re.match(r"-([A-Za-z]+)(?::(.*))?$", value)
        if not m:
            plain += items
            continue
        if re.match(r"(?i)^(rf|fr)$", m.group(1)):               # git bash's habit, in a tool called PowerShell
            switches.add("recurse")
        name, after = PS_SHORT.get(m.group(1).lower(), m.group(1).lower()), m.group(2)
        fits = [p for p in PS_SWITCHES + PS_VALUES if p.startswith(name)]
        name = name if name in fits else fits[0] if fits else name
        if name in PS_VALUES:
            if after:
                given[name] = [ps_value(after, "", windows)]
            elif k < len(words):
                given[name] = [ps_value(v, q, windows) for v, q in words[k]]
                k += 1
        elif (after or "").lower() not in ("$false", "0"):
            switches.add(name)
    return plain, given, switches


# the commands that put text into a file (about_aliases), and the .NET calls that do
PS_PUTS = {"set-content": "set", "sc": "set", "out-file": "set", "add-content": "add", "ac": "add",
           "tee-object": "set", "tee": "set"}
PS_CALLS = later(r"(?i)\[(?:System\.)?IO\.File\]::(Write|Append)All\w+\(\s*('[^']*'|\"[^\"]*\"|\$\w+)")
PS_QUOTED = r"""('(?:''|[^'])*'|"(?:`.|[^"`])*")"""
PS_SWAPS = ((True, re.compile(r"(?i)-[ci]?replace\s*%s\s*(?:,\s*%s)?" % (PS_QUOTED, PS_QUOTED))),
            (False, re.compile(r"(?i)\.replace\(\s*%s\s*,\s*%s\s*\)" % (PS_QUOTED, PS_QUOTED))))
PS_TEXTS = later(r"""(?s)@(['"])[ \t]*\r?\n(.*?)\r?\n\1@|'((?:''|[^'])*)'|"((?:`.|[^"`])*)\"""")


def ps_writes(cmd, cwd, windows=None):
    """What a PowerShell line writes, and where: ({full path: True when it only adds}, the quoted texts in the line,
    the swaps as (is a pattern, find, put)). A path held in a variable is followed when the line sets it to a plain word."""
    windows = os.name == "nt" if windows is None else windows
    cmd = ps_unwrap(cmd)
    try:
        parts = ps_parts(cmd)
    except ValueError:
        return {}, [], []
    out, names, where = {}, {}, cwd

    def put(value, quote, adds):
        value = ps_value(value, quote, windows)
        if value[:1] == "$":
            value = names.get(value[1:].lower(), value)
        if value and value.lower() not in ("$null", "nul", "$expr", "$piped") and len(value) < 1000:
            full = abspath(value, where)
            for one in (glob.glob(full) if re.search(r"[*?\[]", full) else [full]):
                out[one] = adds and out.get(one, True)
    for text, sep in parts:
        said = re.match(r"""\s*\$(\w+)\s*=\s*('[^']*'|"[^"$`]*")\s*$""", text)
        if said:
            names[said.group(1).lower()] = ps_value(said.group(2)[1:-1], said.group(2)[0], windows)
            continue
        lead = re.match(r"^[\s(]*(?:\$[\w:]+\s*=\s*)?[\s(&.]*(?=\s|[\w\['\"$])", text)
        words = ps_words(text[lead.end() if lead else 0:].rstrip(") \t\r"))
        if not words:
            continue
        verb = "" if words[0][0][1] else re.sub(r"(?i)^microsoft\.powershell\.\w+[\\/]", "", words[0][0][0]).lower()
        if verb not in ("echo", "write-host", "write-output", "git"):
            for how, target in PS_CALLS.findall(text):
                quote = target[0] if target[0] in "'\"" else ""
                put(target.strip("'\""), quote, how.lower() == "append")
        for k, word in enumerate(words):
            m = not word[0][1] and re.match(r"(?:\d|\*)?(>>?)(?![&=])(.*)$", word[0][0])
            if m and (m.group(2) or k + 1 < len(words)):
                put(*((m.group(2), "") if m.group(2) else words[k + 1][0]), m.group(1) == ">>")
        if verb in ("set-location", "sl", "cd", "chdir", "push-location", "pushd") and len(words) > 1:
            where = abspath(ps_value(words[-1][0][0], words[-1][0][1], windows), where)
        elif verb in PS_PUTS:
            plain, given, switches = ps_args(words[1:], windows)
            targets = given.get("literalpath", []) + given.get("path", []) + given.get("filepath", []) or plain[:1]
            for target in targets:
                put(target, "'" if "$" not in target else "", PS_PUTS[verb] == "add" or "append" in switches)
    swaps, rest = [], cmd
    for pattern, rx in PS_SWAPS:
        swaps += [(pattern, a[1:-1], (b or "''")[1:-1]) for a, b in rx.findall(rest)]
        rest = rx.sub(" ", rest)
    return out, [next(g for g in m.groups()[1:] if g is not None) for m in PS_TEXTS.finditer(rest)], swaps


def ps_swapped(text, swaps):
    """The text as the line's -replace and .Replace() would leave it. One that cannot be read changes nothing."""
    for pattern, find, put in swaps:
        try:
            if pattern:
                text = re.sub(find, re.sub(r"\$\{?(\d)\}?", r"\\g<\1>", put), text, flags=re.I)
            else:
                text = text.replace(find, put)
        except (re.error, IndexError):
            pass
    return text


# ---------- PowerShell: what stands in a variable, or for each file found, written out ----------
PS_SET = later(r"(?:^|[;\n{])\s*\$\w+\s*\+?=")
PS_PIECE = later(r"""\s*('(?:''|[^'])*'|"(?:`.|[^"`])*"|\$\{\w+\}|\$\w+)\s*(\+|$)""")
PS_JOINED = later(r"""(?i)^\(?\s*join-path\s+(?:-path\s+)?('[^']*'|"[^"]*"|\$\w+|[^\s'"$()-][^\s'"$()]*)\s+"""
                  r"""(?:-childpath\s+)?('[^']*'|"[^"]*"|\$\w+|[^\s'"$()-][^\s'"$()]*)\s*\)?$""")
PS_REF = later(r"\$\{(\w+)\}|\$(\w+)(?![\w:])")


def ps_put(text, known):
    """The statement with each known variable replaced by what it holds, outside single quotes."""
    if "@'" in text or '@"' in text:
        return text
    out, i, quoted, n = [], 0, False, len(text)
    while i < n:
        c = text[i]
        if c == "`":
            out.append(text[i:i + 2])
            i += 2
            continue
        if c == "'" and not quoted:
            end = text.find("'", i + 1)
            end = n if end < 0 else end + 1
            out.append(text[i:end])
            i = end
            continue
        quoted ^= c == '"'
        m = c == "$" and PS_REF.match(text, i)
        value = known.get((m.group(1) or m.group(2)).lower()) if m else None
        if value is None or not quoted and re.match(r"\s*\+?=|\.\w|\[", text[m.end():]):
            out.append(c)
            i += 1
            continue
        if quoted:
            if re.search(r'["`$]', value):
                value = m.group(0)
        elif not re.fullmatch(r"[\w./\\:~-]+", value):
            value = m.group(0) if re.search(r"['\n]", value) else "'%s'" % value
        value = value.replace("\\", "/")
        i = m.end()
        if re.match(r"\\[\w.*]", text[i:]):           # "$d\x": the rest of a path
            value, i = value + "/", i + 1
        out.append(value)
    return "".join(out)


def ps_literal(expr, known):
    """The text an assignment gives, when it is made of written-out text alone; else None."""
    expr = expr.strip()
    joined = PS_JOINED.match(expr)
    if joined:
        a, b = (ps_literal(x if x[0] in "'\"$" else "'%s'" % x, known) for x in joined.groups())
        return None if a is None or b is None else a.rstrip("/\\") + "/" + b
    out, i = "", 0
    while i < len(expr):
        m = PS_PIECE.match(expr, i)
        if not m or m.group(2) == "+" and m.end() == len(expr):
            return None
        word = m.group(1)
        if word[0] == "'":
            out += word[1:-1].replace("''", "'")
        elif word[0] == '"':
            body = ps_put(word, known)[1:-1]
            if "$" in body or "`" in body:
                return None
            out += body
        else:
            value = known.get(word.strip("${}").lower())
            if value is None:
                return None
            out += value
        i = m.end()
    return out if expr and len(out) < 2000 else None


def ps_variables(cmd):
    """The line with the variables it set from written-out text put where they are used. PowerShell's names take
    no notice of capitals."""
    if "$" not in cmd or not PS_SET.search(cmd):
        return cmd
    try:
        parts = ps_parts(cmd)
    except ValueError:
        return cmd
    known, out, changed = {}, [], False
    for text, sep in parts:
        m = re.match(r"(?s)(\s*\$(\w+)\s*(\+?=)(?!=)\s*)(.*?)(\s*)$", text)
        if m:
            name, value = m.group(2).lower(), ps_literal(m.group(4), known)
            if m.group(3) == "+=":
                value = None if value is None or name not in known else known[name] + value
            new = text if value is not None else m.group(1) + ps_put(m.group(4), known) + m.group(5)
            if value is None:
                known.pop(name, None)
            else:
                known[name] = value
        else:
            each = re.match(r"(?i)\s*foreach\s*\(\s*\$(\w+)", text)
            if each:
                known.pop(each.group(1).lower(), None)
            new = ps_put(text, known)
        changed = changed or new != text
        out.append(new + sep)
    return "".join(out) if changed else cmd


PS_PIPE_LOOP = later(r"""(?i)(?<![\w$.-])(?:get-childitem|gci|dir|ls)(?![\w.-])([^|;{}\n]*)"""
                     r"""(?:\|(?!\s*(?:%|foreach))[^|;{}\n]*(?:\{[^{}]*\}[^|;{}\n]*)?){0,8}\|\s*(?:foreach-object|foreach|%)\s*\{""")
PS_EACH_LOOP = later(r"""(?i)(?<![\w-])foreach\s*\(\s*\$(\w+)\s+in\s+\(?\s*(?:get-childitem|gci|dir|ls)(?![\w.-])"""
                     r"""([^(){}|;\n]*)\)?\s*\)\s*\{""")
PS_CHANGE = (r"(?:set-content|sc|add-content|ac|out-file|clear-content|clc|remove-item|ri|rm|rmdir|rd|del|erase|"
             r"move-item|mi|mv|rename-item|ren|rni)")


def ps_closing(text, at):
    """Where the brace that opens just before `at` is closed, outside quotes; -1 when it is not."""
    depth, quote = 1, ""
    for i in range(at, len(text)):
        c = text[i]
        if quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in "{}":
            depth += 1 if c == "{" else -1
            if not depth:
                return i
    return -1


def ps_quoted_at(text, at):
    """Is that place inside quotes? A comment's apostrophe opens none."""
    quote, i = "", 0
    while i < at:
        c = text[i]
        if quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "#" and word_starts(text, i, " \t\n;|{(", "`"):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        i += 1
    return bool(quote)


def ps_each(body, name, found):
    """The loop's body with the item written as what was listed, where it is what gets changed or deleted."""
    item = r"\$(?:%s)(?:\.(?:FullName|PSPath|Name))?(?![\w.])" % name
    ref = r'(?:"\$\(\s*%s\s*\)"|"%s"|\$\(\s*%s\s*\)|%s)(?=\s|$|[;|})])' % (item, item, item, item)
    body = re.sub(r"(?i)%s\.delete\([^()]*\)" % item, lambda m: "Remove-Item " + found, body)
    target = (r"(?i)((?:(?<![\w$.-])%s(?:[ \t]+-(?:force|recurse|whatif|confirm(?::\$\w+)?))*[ \t]+"
              r"(?:-(?:path|literalpath|filepath|lp)[ \t:]+)?|(?<![\w-])-(?:path|literalpath|filepath|lp)[ \t:]+|"
              r"(?<![=-])>>?[ \t]*))%s") % (PS_CHANGE, ref)
    body = re.sub(target, lambda m: m.group(1) + found, body)
    return re.sub(r"(?i)(^|[;{}\n]\s*)%s(?=\s*\|\s*%s(?![\w-]))" % (ref, PS_CHANGE), lambda m: m.group(1) + found, body)


def ps_loops(cmd):
    """"Get-ChildItem x | ForEach-Object { Set-Content $_ .. }" and its foreach form, written as one change of x/*."""
    if not re.search(r"(?i)foreach\s*\(|(?:foreach-object|foreach|%)\s*\{", cmd):
        return cmd
    for rx in (PS_PIPE_LOOP, PS_EACH_LOOP):
        at = 0
        while True:
            m = rx.search(cmd, at)
            if not m:
                break
            at, end = m.end(), ps_closing(cmd, m.end())
            if end < 0 or ps_quoted_at(cmd, m.start()):       # words in a message are no loop
                continue
            plain, given, _ = ps_args(ps_words(m.group(m.lastindex)), os.name == "nt")
            listed = given.get("literalpath", []) + given.get("path", []) or plain[:1] or ["."]
            only = (given.get("filter") or given.get("include") or plain[1:2] or ["*"])[0]
            if any(re.search(r'[$"`]', x) for x in listed + [only]):
                continue
            found = ",".join('"%s"' % (x if os.path.isfile(x) else x.rstrip("/") + "/" + only) for x in listed)
            body = cmd[m.end():end]
            new = ps_each(body, m.group(1) if m.lastindex == 2 else "_|PSItem", found)
            if new != body:
                cmd = cmd[:m.start()] + new.strip() + " " + cmd[end + 1:]
                at = m.start()
    return cmd


def ps_filled(cmd):
    return ps_loops(ps_variables(cmd))


# ---------- PowerShell started with encoded text or with a script file ----------
MADE = "it runs a command that is made or decoded while the line runs, so it cannot be read"
PS_ENCODED = "it is encoded and cannot be decoded, so it would run code nobody has read"
PS1_PATH = later(r"""(?i)(?<![^\s;&|<>"'()=])[^\s;&|<>"'()=]*\.ps1(?![\w.])""")    # a whole word, so each is tried once


def ps_decoded(value):
    """The text of an -EncodedCommand value (base64 of UTF-16LE), or None."""
    try:
        raw = base64.b64decode(value, validate=True)
        text = raw.decode("utf-16-le") if raw and not len(raw) % 2 else ""
    except ValueError:
        return None
    return text if text and all(c.isprintable() or c in "\r\n\t\ufeff" for c in text) else None


def ps_handed(words, verb):
    """("encoded", value) or ("file", path, its words) that this command hands to PowerShell, or None."""
    if words[0].lower().endswith(".ps1") and "/" in words[0]:
        return "file", words[0], words[1:]
    if verb in ("source", ".") and len(words) > 1 and words[1].lower().endswith(".ps1"):
        return "file", words[1], words[2:]
    if re.sub(r"\.exe$", "", verb.lower()) not in ("powershell", "pwsh"):
        return None
    k = 1
    while k < len(words):
        word = words[k]
        if word[:1] not in "-/" or "/" in word[1:]:
            return ("file", word, words[k + 1:]) if word.lower().endswith(".ps1") else None
        flag = word[1:].lower()
        if flag == "ec" or flag and "encodedcommand".startswith(flag):
            return "encoded", words[k + 1] if k + 1 < len(words) else ""
        if flag and "file".startswith(flag):
            return ("file", words[k + 1], words[k + 2:]) if k + 1 < len(words) else None
        if flag and "command".startswith(flag):
            return None
        takes = flag in ("ex", "ep", "w", "wd", "of", "if") or len(flag) > 2 and any(
            f.startswith(flag) for f in ("executionpolicy", "windowstyle", "workingdirectory", "outputformat", "inputformat"))
        k += 2 if takes else 1
    return None


def ps_read(text):
    """PowerShell text as the lines bash's reading is to see: comments and here-strings left out."""
    text = ps_filled(text.lstrip("\ufeff").replace("\r\n", "\n"))
    try:
        parts = ps_parts(text)
    except ValueError:
        parts = [(text, "")]
    here = r"""(?s)@(['"])[ \t]*\n.*?\n\1@"""
    joined = "".join(re.sub(here, "''", t) + s for t, s in parts)
    return ps_as_bash(ps_line(slashed(joined), True)).replace("{", " ; ").replace("}", " ; ")


def ps_opened(handed, cwd, level, book):
    """The commands in the encoded text or the script file, one level down."""
    import ahead
    path = None
    if handed[0] == "encoded":
        name, body = "the -EncodedCommand text", ps_decoded(handed[1])
        if body is None:
            book["shut"].append((name, PS_ENCODED, ""))
            return
    else:
        name = handed[1]
        if re.search(r"[$`]", name):
            book["shut"].append((name, "its path is built while running", ""))
            return
        path = abspath(name, cwd)
        if under(path, lib.PLUGIN):
            return
        if not os.path.isfile(path):
            book["shut"].append((name, "the file is not there yet", ""))
            return
        body = ahead.script_text(path, True)
        if body is None:
            book["shut"].append((name, "it could not be read", head_of(path)))
            return
        folder_ = os.path.dirname(path).replace("\\", "/")
        body = re.sub(r"(?i)\$\{?PSScriptRoot\b\}?", lambda m: folder_, body)
    text = ps_read(body)
    book["left"] -= 1
    if path:
        book["opened"].append((path, text, "sh"))
    try:
        yield from commands(text, cwd, 1, *([path] if path else []), level=level + 1, book=book)
    except ValueError:
        ahead.unread(name)
        book["shut"].append((name, "it cannot be read as commands", text))


PS_WHOLE = []          # the command ps_line is reading, for what only its other parts can tell


PS_STARTED = later(r"""(?i)(^|[;&|{(\n]\s*)(?:(?:iex|invoke-expression)(?:\s+-command)?\s+('[^'\n]*'|"[^"$`\n]*")|"""
                   r"""(?:start-process|saps)\s+(?:-filepath\s+)?['"]?([\w.-]+)['"]?\s+(?:-argumentlist\s+|-args\s+)?('[^'\n]*'|"[^"$`\n]*")(?!\s*,))""")


def ps_started(cmd):
    """"iex 'LINE'" and "Start-Process PROG -ArgumentList 'WORDS'" as the line they run."""
    return PS_STARTED.sub(lambda m: m.group(1) + (m.group(2)[1:-1] if m.group(2) else m.group(3) + " " + m.group(4)[1:-1]), cmd)


def ps_line(cmd, own=True, windows=None, depth=0):
    """The line with each PowerShell or cmd command put in bash's words; a line with none comes back as it was.
    own: the shell is PowerShell, so rm, mv and cd are PowerShell's too. Else it is called Bash: theirs stay."""
    windows = os.name == "nt" if windows is None else windows
    if not depth:
        cmd = ps_started(cmd) if own else cmd
        cmd = ps_filled(cmd)
    try:
        parts = ps_parts(cmd)
    except ValueError:
        return cmd
    out, changed, source, deep = [], False, [], False
    if not depth:
        PS_WHOLE[:] = [cmd]
    for text, sep in parts:
        new = ps_statement(text, own, windows, depth, source, deep)
        if new is not None:
            made, source, deep = new
            changed = changed or made is not None
            text = text if made is None else made
        elif text.strip():                      # a command of another kind: what it sends on is not known
            first = ps_words(text)
            literal = first and not source and all(q for v, q in first[0]) and len(first) == 1
            if literal:
                source = [ps_value(v, q, windows) for v, q in first[0]]
            elif re.match(r"^\s*\$[\w:]+\s*$", text):
                source = [text.strip()]
            elif not re.match(r"(?i)^\s*(where-object|where|\?|foreach-object|foreach|%|sort-object|sort|select-object|select)\b", text):
                source = ["$PIPED"] if sep == "|" else source         # a block's own lines change nothing
        out.append((text, sep))
        if sep in (";", "\n", "&&", "||", "&"):
            source, deep = [], False
    if not changed:
        return cmd
    return "".join(t + {"{": " ; ", "}": " ; ", "&": " ; "}.get(s, s) for t, s in out)


PS_ITEM = later(r"(?i)^\s*(?:\((?:get-item|gi|get-childitem|gci|dir|ls)\s+([^()]*)\)|\$_)\.delete\(([^()]*)\)")
PS_DELETES = later(r"(?i)(?<![\w-])(?:remove-item|ri|rm|rmdir|rd|del|erase)(?![\w-])|\.delete\(|::delete\(")


def ps_run(words, own, windows, depth, source):
    """Invoke-Expression: a text written in the line is read as a line. One held in a variable cannot be, and is
    refused when the whole command names a delete."""
    given = [w for w in words if not w[0][0].lower().startswith("-c")]
    if given and given[0][0][1]:
        line = given[0][0][0]
    elif not given and source and not source[0].startswith("$"):
        line = source[0]
    elif depth <= 2 and PS_DELETES.search(PS_WHOLE[-1] if PS_WHOLE else ""):
        return 'rm -rf "$EXPR"', [], False
    else:
        return None
    if depth > 2 or not PS_DELETES.search(line):
        return None
    return ps_line(line, True, windows, depth + 1), [], False


def ps_statement(text, own, windows, depth, source, deep):
    """(the bash words, or None to keep it, what it sends down the pipe, whether that is a whole tree), or None for
    a command this does not know."""
    net = DOTNET.search(text)
    if net and not re.match(r"\s*(echo|write-host|write-output|git)\b", text, re.I):
        word = net.group(2).strip()
        value = ps_value(word.strip("'\""), word[:1] if word[:1] in "'\"" else "", windows)
        return "rm %s %s" % ("-rf" if net.group(1).lower() == "directory" else "-f", ps_quoted(value)), source, deep
    item = PS_ITEM.match(text)
    if item:                                    # .Delete() on an item, or on each one sent down the pipe
        if item.group(1) is None:
            paths = list(source) or ["$PIPED"]
        else:
            plain, given, _ = ps_args(ps_words(item.group(1)), windows)
            paths = given.get("literalpath", []) + given.get("path", []) + plain[:1] or ["."]
        flag = "-rf" if "true" in item.group(2).lower() or deep else "-f"
        return "rm %s %s" % (flag, " ".join(ps_quoted(p) for p in paths)), source, deep
    said = re.match(r"""\s*\$(\w+)\s*=\s*('[^']*'|"[^"$`]*")\s*$""", text)
    if said:                                    # a name given to a plain word: bash's reading follows it too
        value = ps_value(said.group(2)[1:-1], said.group(2)[0], windows)
        return "%s=%s" % (said.group(1), ps_quoted(value)), source, deep
    lead = re.match(r"^[\s(]*(?:\$[\w:]+\s*=\s*)?[\s(]*", text).group(0)
    words = ps_words(text[len(lead):].rstrip(") \t\r"))
    if not words or words[0][0][1]:
        return None
    verb = re.sub(r"(?i)^microsoft\.powershell\.\w+[\\/]", "", words[0][0][0]).lower()
    if verb in ("iex", "invoke-expression"):
        return ps_run(words[1:], own, windows, depth, source)
    if verb in ("start-process", "saps", "start") and depth <= 2:
        plain, given, _ = ps_args(words[1:], windows)
        exe = (given.get("filepath") or plain[:1] or [""])[0]
        args = given.get("argumentlist") or (plain if given.get("filepath") else plain[1:])
        if PS_DOES.get(os.path.basename(exe).lower()) != "shell" or not args:
            return None
        line = "%s %s" % (os.path.basename(exe), " ".join(args))
        made = ps_line(line, True, windows, depth + 1)
        return (None if made == line else made), [], False
    does = PS_DOES.get(verb)
    if not does:
        return None
    if not own and verb in BASH_TOO and not any(re.match(r"(?i)-(rec|fo|path|lit)|/[sq]$", w[0][0]) for w in words[1:]):
        return None
    if does == "shell":
        rest = [w[0][0] for w in words[1:]]
        at = next((k for k, a in enumerate(rest) if a.lower() in ("/c", "/k", "-c", "-command")), None)
        if at is None or depth > 2 or at + 1 >= len(rest):
            return None
        line = " ".join(rest[at + 1:])
        made = ps_line(line.replace("\\", "/"), True, windows, depth + 1)
        return (None if made == line.replace("\\", "/") else made), [], False
    plain, given, switches = ps_args(words[1:], windows, verb in ("del", "erase", "rd", "rmdir", "copy", "move"))
    named = given.get("literalpath", []) + given.get("path", [])
    paths = named + plain
    if does == "list":
        listed = named or plain[:1] or ["."]
        made = "ls " + " ".join(ps_quoted(p) for p in listed) if own or verb not in BASH_TOO else None
        return made, listed, "recurse" in switches
    if does == "cat":
        files = paths or source
        if not files:
            return None
        first = given.get("totalcount") == ["1"]
        return "%s %s" % ("head -n 1" if first else "cat", " ".join(ps_quoted(p) for p in files)), ["$PIPED"], False     # what it sends is text
    if does == "grep":
        pattern = given.get("pattern") or plain[:1]
        files = named + (plain if given.get("pattern") else plain[1:]) or source
        if not pattern:
            return None
        flag = "-q " if switches & {"quiet", "list"} else ""
        return "grep %s-e %s %s" % (flag, ps_quoted(pattern[0]), " ".join(ps_quoted(p) for p in files)), source, False
    if "whatif" in switches or "stream" in given:
        return "true", [], False
    if does == "rm":
        paths = [p for p in paths if not re.match(r"(?i)(env|variable|alias|function|hklm|hkcu|cert):", p)]
        if source and (not paths or all(p.startswith("$PIPED") for p in paths)):
            paths = list(source)
        if not paths:
            return "true", [], False
        flag = "-rf" if "recurse" in switches or deep else "-f"
        return "rm %s %s" % (flag, " ".join(ps_quoted(p) for p in paths)), [], False
    if does == "clear":
        return "truncate -s0 %s" % " ".join(ps_quoted(p) for p in paths or source), [], False
    if does in ("mv", "cp"):
        dest = given.get("destination") or (plain[-1:] if len(paths) > 1 or source and plain else [])
        sources = named + (plain[:-1] if dest and dest == plain[-1:] else plain) or list(source)
        if not sources or not dest:
            return None
        return "%s %s %s" % (does, " ".join(ps_quoted(p) for p in sources), ps_quoted(dest[0])), [], False
    if does == "mirror":
        values = [ps_value(v, q, windows) for w in words[1:] for v, q in w]
        flags = {v.lower().split(":")[0] for v in values[2:]}
        if len(values) < 2 or "/l" in flags or not flags & {"/mir", "/purge"}:
            return "true", [], False
        return "rsync -a --delete %s %s" % (ps_quoted(values[0].rstrip("/") + "/"), ps_quoted(values[1].rstrip("/") + "/")), [], False
    if not paths:
        return None
    return "%s %s" % (does, ps_quoted(paths[0])), [], False


def unsaved(where, path):
    """git would lose something by putting this path back."""
    return lib.git(where, "diff", "--quiet", "HEAD", "--", path).returncode in (1, lib.NOT_ASKED)


def overwritten(source, final):
    """The files that lose what they hold when `source` is copied or moved to `final`."""
    if os.path.isdir(source) and os.path.isdir(final):
        for top, _, names in os.walk(source):
            for n in names:
                s = os.path.join(top, n)
                yield from overwritten(s, os.path.join(final, os.path.relpath(s, source)))
    elif os.path.isfile(final) and not (os.path.isfile(source) and filecmp.cmp(source, final, shallow=False)):
        yield final


def grows(args, path):
    """A truncate that leaves everything in the file."""
    size = next((a[2:] if a.startswith("-s") else a.split("=", 1)[1] for a in args
                 if (a.startswith("-s") and a != "-s") or a.startswith("--size=")),
                next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-s", "--size")), ""))
    return size.startswith(("+", ">", "%")) or size.isdigit() and os.path.isfile(path) and int(size) >= os.path.getsize(path)


def mirrored(args, cwd):
    """The files rsync --delete takes out of where it copies to: those no source holds."""
    if not any(a.startswith("--del") for a in args) or any(a == "--dry-run" or re.match(r"-[A-Za-z]*n", a) for a in args):
        return []
    names = [a for a in args if not a.startswith("-")]
    if len(names) < 2:
        return []
    have, dest = {}, abspath(names[-1], cwd)
    for a in names[:-1]:
        for s in paths([a], cwd):
            top = dest if a.endswith(("/", "/.")) else os.path.join(dest, os.path.basename(s))
            have.setdefault(top, set()).update(os.path.relpath(os.path.join(t, n), s) for t, _, ns in os.walk(s) for n in ns)
    return [os.path.join(t, n) for top, held_there in have.items() for t, _, ns in os.walk(top) for n in ns
            if os.path.relpath(os.path.join(t, n), top) not in held_there]


def cleaned(rest, where):
    """What git clean would take, asked of git itself."""
    if not any(re.match(r"-[A-Za-z]*f|--force", a) for a in rest) or any(
            a == "--dry-run" or re.match(r"-[A-Za-z]*n", a) for a in rest):
        return []
    flags = ["-" + c for a in rest if re.match(r"-[A-Za-z]+$", a) for c in a[1:] if c in "dxX"]
    out = lib.git(where, "-c", "core.quotepath=false", "clean", "-n", *flags, "--",
                  *[a for a in rest if not a.startswith("-")]).stdout
    return [abspath(l[len("Would remove "):].strip('"'), where) for l in out.split("\n") if l.startswith("Would remove ")]


# formatters: (the flags that make them write, those that stop it, the endings they touch in a folder)
FORMATTERS = {"prettier": (("--write", "-w"), (), "js jsx ts tsx json css scss md mdx html yaml yml vue"),
              "eslint": (("--fix",), ("--fix-dry-run",), "js jsx ts tsx mjs cjs vue"),
              "black": ((), ("--check", "--diff"), "py"), "isort": ((), ("--check", "--check-only", "-c", "--diff"), "py"),
              "ruff": (("format", "--fix"), ("--check", "--diff"), "py"), "autopep8": (("-i", "--in-place"), ("-d",), "py"),
              "gofmt": (("-w",), (), "go"), "rustfmt": ((), ("--check",), "rs"), "shfmt": (("-w",), ("-d",), "sh bash"),
              "clang-format": (("-i",), ("-n", "--dry-run"), "c h cc cpp hpp"), "dos2unix": ((), (), ""), "sponge": ((), (), "")}


def patched(files, args, where):
    """The files a diff names, as they are found from here."""
    out = []
    for name in files:
        path = abspath(name, where)
        if not os.path.isfile(path) or os.path.getsize(path) > 400000:
            continue
        for m in re.finditer(r"(?m)^(?:\+\+\+|---) ([^\t\n]+)", lib.read(path)):
            parts = m.group(1).strip().split("/")
            found = next((p for p in (abspath("/".join(parts[k:]), where) for k in range(min(3, len(parts)))
                                      if "/".join(parts[k:])) if os.path.isfile(p)), None)
            if found and found != path:
                out.append(found)
            elif not found and m.group(0)[0] == "+" and parts != ["", "dev", "null"]:      # it makes the file: any way
                out += [abspath("/".join(parts[k:]), where) for k in range(min(4, len(parts))) if "/".join(parts[k:])]
    return list(dict.fromkeys(out))


def fed_patch(verb, args, where, found):
    """True when a patch that comes in by a pipe, a heredoc or --input= would change a protected file."""
    if verb == "git":
        sub_, args = git_parts(args)
        if sub_ not in ("apply", "am"):
            return False
    elif verb not in ("patch", "gpatch"):
        return False
    if {"--dry-run", "-C", "--check", "--stat", "--numstat", "--summary", "--cached"} & set(args):
        return False
    files = [a.split("=", 1)[1] for a in args if a.startswith("--input=")]
    files += [a for _, others, *_ in found for a in others if re.search(r"\.(diff|patch)$", a)]
    typed = "\n".join(f[4] for f in found)
    if not [a for a in args if not a.startswith("-")]:      # the patch is piped in: what echo or printf put there
        typed += "".join("\n" + a.replace("\\n", "\n") for said, words, *_ in found if said in ("echo", "printf") for a in words)
    named = [abspath(h.strip(), where) for h in re.findall(r"(?m)^(?:\+\+\+|---) (?:[ab]/)?([^\t\n]+)", typed)]
    return any(guarded(x) for x in patched(files, args, where) + named)


def edited(verb, args, where, walk=True):
    """The files patch, git apply, ex and the formatters would change."""
    if verb in ("npx", "bunx", "pnpm", "yarn"):
        k = next((k for k, a in enumerate(args) if not a.startswith("-") and a not in ("exec", "dlx")), None)
        if k is None:
            return []
        verb, args = re.sub(r"(?<=.)@[^@/]*$", "", args[k]), args[k + 1:]
    flags = {a.split("=")[0] for a in args}
    words = [a for a in args if not a.startswith("-")]
    if {"--help", "-h", "--version"} & flags:
        return []
    if verb == "git":
        sub_, rest = git_parts(args)
        if sub_ not in ("apply", "am") or {"--check", "--stat", "--numstat", "--summary", "--cached"} & set(rest):
            return []
        return patched([a for a in rest if not a.startswith("-")], rest, git_where(args, where))
    if verb in ("patch", "gpatch"):
        if {"--dry-run", "-C", "--check"} & flags:
            return []
        if "-d" in args[:-1]:
            where = abspath(args[args.index("-d") + 1], where)
        diffs = [a for a in words if re.search(r"\.(diff|patch)$", a)] + [a[2:] for a in args if a.startswith("-i") and a[2:]]
        named = [abspath(a, where) for a in words[:1] if a not in diffs and os.path.isfile(abspath(a, where))]
        return named or patched(diffs or words, args, where)
    if verb in ("ex", "ed", "vim", "vi", "nvim"):
        if verb in ("vim", "vi", "nvim") and not {"-c", "-es", "-e"} & flags:
            return []
        return [abspath(a, where) for k, a in enumerate(args) if not a.startswith(("-", "+"))
                and not (k and args[k - 1] in ("-c", "-S", "-u")) and os.path.isfile(abspath(a, where))]
    if verb not in FORMATTERS:
        return []
    on, off, endings = FORMATTERS[verb]
    if set(off) & flags or on and not set(on) & (flags | set(words[:1])):
        return []
    if verb == "ruff" and words[:1] not in (["format"], ["check"]):
        return []
    out = []
    for path in paths(words[1:] if verb == "ruff" else words, where):
        if os.path.isfile(path):
            out.append(path)
        for top, dirs, files in os.walk(path) if walk else ():
            dirs[:] = [d for d in dirs if d != "node_modules" and not d.startswith(".")]     # not the checks' own
            out += [os.path.join(top, n) for n in files if os.path.splitext(n)[1][1:] in endings.split()]
            if len(out) > 200:
                return out
    return out


def changes(cmd, cwd):
    """(how, path, where to) for each file a command changes, as far as its words show. how is "removes",
    "moves", "wipes" (what is there is lost), "writes" (changed in place, or new), "adds" (to the end) or "unread"
    (then path is the text to look in)."""
    try:
        found = list(commands(cmd, cwd))
    except ValueError:
        yield "unread", cmd, None
        return
    moved = []                       # where this line has moved things so far
    for verb, args, targets, where, here, xargs, _ in found:
        for how, path, dest in one_change(cmd, verb, args, targets, where, here, xargs, moved):
            if how == "moves" and dest:
                moved.append((path, dest, False))
            yield how, path, dest
        moved += carried(verb, args, where)


def carried(verb, args, where):
    """(what, where it will be found, True) for rsync --remove-source-files and ln -s: neither is there yet
    to be seen by a find later on the same line."""
    link = verb == "ln" and any(a == "--symbolic" or re.match(r"-[A-Za-z]*s", a) for a in args)
    if not link and not (verb == "rsync" and "--remove-source-files" in args):
        return []
    names = [a for a in args if not a.startswith("-")]
    if len(names) < 2:
        return []
    dest, out = abspath(names[-1], where), []
    for a in names[:-1]:
        if link:
            out.append((abspath(a, os.path.dirname(dest)), destination(a, dest), True))     # a link
        else:
            for s in paths([a], where):
                out.append((s, dest if a.endswith(("/", "/.")) else destination(s, dest), True))
    return out


def spelled(line, where):
    """The line, with what its unquoted patterns stand for written after it, for a reader that looks for names."""
    bare = re.sub(r''''[^']*'|"(?:\\.|[^"\\])*"''', " ", line)
    return " ".join([line] + [p for w in re.findall(r"[^\s;&|<>()]*[*?\[{][^\s;&|<>()]*", bare) for p in meant(w, where)[:200]])


def one_change(cmd, verb, args, targets, where, here, xargs, moved=(), depth=0):
    """What one command of the line changes."""
    for t, appends in targets:
        for p in meant(t, where, follow=True):
            yield "adds" if appends else "wipes", p, None
    flags = [a for a in args if a.startswith("-")]
    for p in edited(verb, args, where):
        yield "writes", p, None
    for p in option_writes(verb, args, where):
        yield "wipes" if os.path.isfile(p) else "writes", p, None
    if verb in REMOVERS:
        for p in paths(args, where):
            yield "removes", p, None
        if xargs:                                    # the names come through a pipe
            yield "unread", spelled(cmd, where), None
    elif verb in ("mv", "cp", "ln", "install", "rsync"):
        for p in mirrored(args, where) if verb == "rsync" else []:
            yield "removes", p, None
        into = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        # (path, only what is in it is copied): "cp -r new/. old" and "rsync new/ old"
        each = [(p, verb in ("cp", "rsync") and a.endswith(("/", "/."))) for a in args if a != into
                for p in paths([a], where)]
        sources, dest = (each, abspath(into, where)) if into else (each[:-1], each[-1][0] if each else None)
        if verb == "mv":
            for s, _ in sources:
                yield "moves", s, dest and destination(s, dest)
        short = [a for a in flags if re.match(r"-[A-Za-z]+$", a)]
        keeps = verb in ("cp", "mv", "rsync") and ({"--no-clobber", "--ignore-existing"} & set(flags)
                                                   or any("n" in a for a in short))
        for s, contents in sources if dest else []:
            final = dest if contents and os.path.isdir(s) else destination(s, dest)
            lost = [] if keeps else list(overwritten(s, final))
            if final not in lost and not (contents and os.path.isdir(s)):
                yield "writes", final, None
            for f in lost:
                yield "wipes", f, None
    elif verb == "tee":
        for p in paths(args, where):
            yield "adds" if any(a.lower() in ("-a", "--append", "-append") for a in args) else "wipes", p, None
    elif verb == "truncate":
        for p in paths(args, where):
            yield "writes" if grows(args, p) else "wipes", p, None
    elif verb in ("sed", "perl") and any(re.match(r"-[a-zA-Z]*i|--in-place", f) for f in flags):
        for p in paths(args, where):
            yield "writes", p, None
    elif verb in OVER:
        for p in written_over(verb, args, where):
            yield "wipes" if os.path.isfile(p) else "writes", p, None
    elif verb == "dd":
        for a in args:
            if a.startswith("of="):
                yield "wipes", abspath(a[3:], where), None
    elif verb == "git":
        sub, rest = git_parts(args)
        where = git_where(args, where)
        if sub == "clean":
            for p in cleaned(rest, where):
                yield "removes", p, None
        elif sub in ("rm", "mv", "checkout", "restore"):
            if sub == "restore" and {"--staged", "-S"} & set(rest) and not worktree(rest):
                return                               # only the list of what goes into the next commit
            named = paths(rest, where)
            for p in named[:-1] if sub == "mv" else named:
                if sub == "mv":
                    yield "moves", p, named[-1]
                    for f in overwritten(p, destination(p, named[-1])):
                        yield "wipes", f, None
                elif sub == "rm":
                    yield "removes", p, None
                else:
                    yield "wipes" if unsaved(where, p) else "writes", p, None
    elif verb.rstrip("0123456789.") in ("python", "node", "ruby", "perl"):
        code = " ".join(args) + "\n" + here
        if CODE_WRITES.search(code):
            yield "unread", code, None
    elif verb == "find" and depth < 2 and ("-delete" in args or set(findread.RUNS) & set(args)):
        def judge(v, a, t, w, h, x):
            return one_change(cmd, v, a, t, w, h, x, depth=depth + 1)
        yield from findread.changes(args, where, judge, moved)


def writes_after_all(verb, args):
    """True where an option or a second name makes one of the reading programs write or run something."""
    short = [a[1:] for a in args if a.startswith("-") and not a.startswith("--")]
    long_ = {a.split("=")[0] for a in args if a.startswith("--")}
    if verb == "find":
        return bool({"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprintf", "-fprint0", "-fls"} & set(args))
    if verb == "sort":
        return "--output" in long_ or any("o" in a for a in short)
    if verb == "sed":
        return "--in-place" in long_ or any("i" in a for a in short) or any(
            re.search(r"(?:^|[;{}\n/,\d$!]|/[gpiIm\d]+)\s*[wW]\s+\S", a) for a in args if not a.startswith("-"))
    if verb == "uniq":
        names = [a for k, a in enumerate(args) if not a.startswith("-") and not (k and args[k - 1] in ("-f", "-s", "-w"))]
        return len(names) > 1
    if verb == "rg":
        return "--pre" in long_
    if verb == "less":
        return bool({"--log-file", "--LOG-FILE"} & long_) or any("o" in a or "O" in a for a in short)
    return False


def only_reads(cmd, cwd):
    """True when every part of the command only reads."""
    try:
        found = list(commands(cmd, cwd))
    except ValueError:
        return False
    for verb, args, targets, _, _, _, lead in found:
        if any(t != "/dev/null" and not t.isdigit() for t, _ in targets) or any(w.startswith("PATH=") for w in lead):
            return False
        if not verb:
            continue
        if verb == "git":
            sub, rest = git_parts(args)
            if sub not in GIT_READS or any(a == "--output" or a.startswith("--output=") for a in rest):
                return False
        elif verb not in READERS or writes_after_all(verb, args):
            return False
    return True
# rulestop: whole
