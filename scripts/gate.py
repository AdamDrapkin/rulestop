#!/usr/bin/env python3
"""gate.sh <merge|push|deploy> "<what and why>"
Prints the rules on file for the action and logs your reason. One logged reason covers one action,
for ten minutes. Before a merge it also runs the project's test command, if one is set, and logs
nothing unless the tests pass. A logged reason is a record, not an approval."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import os, re, shlex, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ahead, lib, merge, shell  # noqa: E402
from backstop import later  # noqa: E402

WORDS = {"merge": r"\bmerg(e|es|ed|ing)\b", "push": r"\bpush(es|ed|ing)?\b", "deploy": r"\bdeploy(s|ed|ing|ment|ments)?\b"}


# ---------- a check of the person's own, chained so that its refusal is lost ----------
# "check; git push" and "check | tail; git push" push whatever the check says. The line is read as a shell would run it
# with the check refusing: when the action it guards would still run, and nothing looked at the answer, it is lost.
# A check is the test command, or a program whose file (or make/npm target) is named check, verify, guard or gate.
CHECK = later(r"(?i)(?:^|[-_.])(?:pre-?)?(?:checks?|verify|guard|preflight|gate)(?=[-_.]|$)")
ASKERS = ("test", "[", "[[", "grep", "egrep", "fgrep", "rg", "jq", "awk", "diff", "cmp", "wait")     # they answer by their status
TARGETS = ("make", "just", "task", "yarn", "npm", "pnpm", "bun")
RUNS_FILES = shell.SHELLS + shell.INTERPRETERS + ("deno", "bun", "source", ".")
SUB = later(r"__SUB(\d+)__")
OPENS = ("if", "while", "until", "for", "select", "{", "(")
ENDS = ("then", "elif", "else", "fi", "do", "done", "}", ")", ";;")


class Leaves(Exception):
    """exit or return, with the status it leaves behind."""


class Breaks(Exception):
    """break or continue."""


def cut_out(line):
    """(the line with a mark for each $( ... ) and ` ... ` that runs, [what they run])"""
    out, subs, i, quote = [], [], 0, ""
    while i < len(line):
        c = line[i]
        if c == "\\" and quote != "'":
            out.append(line[i:i + 2])
            i += 2
            continue
        if c in "'\"" and quote in ("", c):
            quote = "" if quote else c
        end = -1
        if quote != "'" and c == "`":
            end, inner = line.find("`", i + 1), i + 1
        elif quote != "'" and line.startswith("$(", i):
            depth, end, inner = 0, i + 1, i + 2
            while end < len(line):
                depth += {"(": 1, ")": -1}.get(line[end], 0)
                if not depth:
                    break
                end += 1
        if end > 0:
            out.append("__SUB%d__" % len(subs))
            subs.append(line[inner:end])
            i = end + 1
            continue
        out.append(c)
        i += 1
    return "".join(out), subs


class Reader:
    """One line, read as the lists, groups and single commands a shell makes of it."""

    def __init__(self, line):
        line, self.subs = cut_out(line)
        lex = shlex.shlex(shell.hide(line), posix=True, punctuation_chars=True)
        lex.whitespace_split, lex.commenters = True, ""
        self.items, self.at, redirect = [], 0, False            # ("op", sign), ("word", text) or ("into", file)
        for t in lex:
            if t and set(t) <= set("<>&|;()"):
                if set(t) & set("<>"):
                    if self.items and self.items[-1] in (("word", "1"), ("word", "2")):
                        self.items.pop()
                    redirect = True
                    continue
                self.items += [("op", s) for s in re.findall(r"&&|\|\||;;|\|&|[;|&()]", t)]
            else:
                self.items.append(("into" if redirect else "word", t.translate(shell.SHOW_T)))
            redirect = False

    def next(self, *signs):
        """Take the next item when it is one of these signs or words."""
        if self.at < len(self.items) and self.items[self.at][1] in signs and self.items[self.at][0] != "into":
            self.at += 1
            return self.items[self.at - 1][1]
        return None

    def want(self, sign):
        if not self.next(sign):
            raise ValueError("no %s" % sign)

    def sees(self, *signs):
        return self.at < len(self.items) and self.items[self.at][1] in signs

    def list(self):
        """[([(sign before it, pipeline)], the sign that ends it)] up to a closing word."""
        out = []
        while self.at < len(self.items) and not self.sees(*ENDS):
            if self.next(";", "&"):
                continue
            chain = [("", self.pipeline())]
            while self.sees("&&", "||"):
                sign = self.next("&&", "||")
                while self.next(";"):                        # a new line may stand after && and ||
                    pass
                chain.append((sign, self.pipeline()))
            out.append((chain, self.next(";", "&") or ""))
        return out

    def pipeline(self):
        turned = False
        while self.sees("!", "time"):
            turned ^= self.next("!", "time") == "!"
        parts = [self.command()]
        while self.next("|", "|&"):
            while self.next(";"):
                pass
            parts.append(self.command())
        return turned, parts

    def command(self):
        word, made = self.next(*OPENS), None
        if word == "(":
            made = ("sub", self.list())
            self.want(")")
        elif word == "{":
            made = ("group", self.list())
            self.want("}")
        elif word == "if":
            arms, other = [], []
            while True:
                cond = self.list()
                self.want("then")
                arms.append((cond, self.list()))
                if not self.next("elif"):
                    break
            if self.next("else"):
                other = self.list()
            self.want("fi")
            made = ("if", arms, other)
        elif word:
            cond = self.list() if word in ("while", "until") else self.words() and []
            while self.next(";"):
                pass
            self.want("do")
            made = ("loop", cond, self.list())
            self.want("done")
        words, into = self.words()
        if made:
            return made
        if words[:1] in (["case"], ["function"]) or not words and not into or self.sees("("):
            raise ValueError("not read")
        return "one", words, into

    def words(self):
        words, into = [], []
        while self.at < len(self.items) and self.items[self.at][0] != "op":
            kind, text = self.items[self.at]
            (into if kind == "into" else words).append(text)
            self.at += 1
        return words, into


class Run:
    """The line as it goes when every check in it refuses and everything else works. A status is (code, is it certain);
    the code is None where it answers a question about the check."""

    def __init__(self, acts, letters=False):
        self.acts, self.subs, self.depth, self.letters = acts, [], 0, letters
        self.refused = self.found = None        # the check whose refusal nobody has looked at; the one that was lost
        self.checks, self.stop_on, self.pipefail = 0, False, False
        self.names, self.files = set(), set()                   # where the check's answer may have been put
        try:
            self.tests = shlex.split(merge.command())
        except ValueError:
            self.tests = []

    def text(self, line, own=False):
        """A line inside the line: in a shell of its own, unless eval runs it."""
        reader, before = Reader(shell.clean(line, self.letters)[0]), (self.subs, self.depth)
        parts = reader.list()
        if reader.at < len(reader.items) or self.depth > 5:
            raise ValueError("not read")
        self.subs, self.depth = reader.subs, self.depth + 1
        try:
            return self.list(parts) if own else self.apart(parts)
        finally:
            self.subs, self.depth = before

    def apart(self, parts):
        """In a shell of its own: what it sets, and an exit in it, stay there."""
        before = self.stop_on, self.pipefail
        try:
            return self.list(parts)
        except Leaves as e:
            return e.args[0], True
        except Breaks:
            return 0, False
        finally:
            self.stop_on, self.pipefail = before

    def list(self, parts):
        code = 0, False
        for chain, sign in parts:
            if sign == "&":
                self.apart([(chain, "")])
                code = 0, False
                continue
            code, whole = self.chain(chain)
            if self.stop_on and whole:
                if code[0] is None:
                    self.refused = None
                elif code[0] and code[1]:
                    raise Leaves(code[0])
        return code

    def chain(self, chain):
        """(the status, whether set -e acts on it: only the last command of a chain counts)"""
        code, whole = (0, False), True
        for k, (sign, part) in enumerate(chain):
            whole = False
            if sign and code[0] is None:             # the answer decides what goes on, so it was looked at
                self.refused, code = None, (0, False)
            if sign == "&&" and code == (1, True) or sign == "||" and not code[0]:
                continue
            code = self.aside(lambda: self.pipeline(*part)) if sign == "||" else self.pipeline(*part)
            whole = k == len(chain) - 1 and not part[0]
        return code, whole

    def aside(self, what):
        """What is run because of the refusal is no loss of it."""
        held, self.refused = self.refused, None
        code = what()
        self.refused = self.refused or held
        return code

    def pipeline(self, turned, parts):
        if len(parts) == 1:
            code = self.command(parts[0])
        else:
            before = self.checks
            codes = [self.apart([([("", (False, [one]))], "")]) for one in parts]
            code, last = codes[-1], parts[-1]
            if last[0] == "one" and last[1] and os.path.basename(last[1][0]) in ASKERS and (
                    self.checks > before or any(p[0] == "one" and self.speaks_of_it(self.shown(p[1])) for p in parts)):
                code = None, False
            elif self.pipefail and (1, True) in codes:
                code = 1, True
        return (int(not code[0]), code[1]) if turned and code[0] is not None else code

    def command(self, one):
        if one[0] == "one":
            return self.single(*one[1:])
        if one[0] == "sub":
            return self.apart(one[1])
        if one[0] == "group":
            return self.list(one[1])
        return self.choice(*one[1:]) if one[0] == "if" else self.loop(*one[1:])

    def asked(self, parts):
        """A condition: set -e does not act in it."""
        before, self.stop_on = self.stop_on, False
        code = self.list(parts)
        self.stop_on = before
        if code[0] is None:
            self.refused = None
        return code

    def choice(self, arms, other):
        code = self.asked(arms[0][0])

        def no():
            return self.choice(arms[1:], other) if arms[1:] else self.list(other)
        if code[0] is not None and code[1]:
            return self.aside(no if code[0] else lambda: self.list(arms[0][1]))
        left = []
        for branch in (lambda: self.list(arms[0][1]), no):          # which one is not known: both are read
            try:
                branch()
            except (Leaves, Breaks) as e:
                left.append(e)
        if len(left) == 2:
            raise left[0]
        return 0, False

    def loop(self, cond, body):
        before, held = self.checks, self.refused
        code = self.asked(cond)
        try:
            if self.checks > before:                 # it goes round until the check says the other thing: looked at
                self.refused = None
                code = self.list(body) if code[0] == 0 else code
                self.refused, code = held, (0, False)
            else:
                code = self.list(body)
        except Breaks:
            code = 0, False
        return code

    def shown(self, words):
        """The words with each $( ... ) back in its place."""
        return [SUB.sub(lambda m: "$(%s)" % self.subs[int(m.group(1))], w) for w in words]

    def speaks_of_it(self, words):
        text = " ".join(words)
        return bool(re.search(r"\$(?:[?!]|\{?PIPESTATUS\b)", text) or any(f and f in text for f in self.files)
                    or any(re.search(r"\$\{?%s\b" % n, text) for n in self.names))

    def single(self, words, into):
        before, status = self.checks, (0, False)
        shown = self.shown(words)
        for word in words:
            for m in SUB.finditer(word):
                status = self.text(self.subs[int(m.group(1))])
        code = self.does(shown, status, self.checks > before)
        if self.checks:
            self.files |= set(into)
        return code

    def does(self, words, status, held_one):
        """The status of one command. status and held_one: what the $( ... ) in it left, and whether a check ran there."""
        words = list(words)
        while words:
            m, w = re.match(r"([A-Za-z_]\w*)\+?=", words[0]), os.path.basename(words[0])
            if m:
                self.names |= {m.group(1)} if self.checks else set()
                words.pop(0)
                if not words:
                    return status
            elif w in shell.WRAPPERS:
                words.pop(0)
                while words and words[0].startswith("-"):
                    if words.pop(0) in shell.VALUE_FLAGS.get(w, ()) and words:
                        words.pop(0)
                if w in ("timeout", "gtimeout") and words:
                    words.pop(0)
            else:
                break
        if not words:
            return 0, False
        verb, args = os.path.basename(words[0]), words[1:]
        if verb in ("exit", "return"):
            raise Leaves(int(args[:1] != ["0"]))
        if verb in ("break", "continue"):
            raise Breaks
        if verb == "set":
            for k, a in enumerate(args):
                named = args[k + 1] if a[1:].endswith("o") and k + 1 < len(args) else ""
                if re.match(r"[-+][a-z]*e", a) or named == "errexit":
                    self.stop_on = a[0] == "-"
                if named == "pipefail":
                    self.pipefail = a[0] == "-"
        elif verb in ("true", ":", "false"):
            return int(verb == "false"), True
        elif verb in ("export", "declare", "local", "readonly", "typeset", "read"):
            self.names |= {m.group(0) for a in args for m in [re.match(r"[A-Za-z_]\w*", a)] if m and self.checks}
        elif verb in ASKERS and (held_one or self.speaks_of_it(args)) or self.checks and (
                verb in self.names or self.speaks_of_it(words[:1])):
            return None, False
        elif verb == "eval":
            return self.text(" ".join(args), own=True)
        elif verb == "tee" and self.checks:
            self.files |= {a for a in args if not a.startswith("-")}
        flag = next((k for k, a in enumerate(args[:-1]) if re.fullmatch(r"-[a-z]*c", a)), None) if verb in shell.SHELLS else None
        if flag is not None:
            before = self.stop_on, self.pipefail
            self.stop_on, self.pipefail = "e" in args[flag], False
            try:
                return self.text(args[flag + 1])
            finally:
                self.stop_on, self.pipefail = before
        if self.refused and not self.found and self.acts(shlex.join(words)):
            self.found = self.refused
        name = self.check(verb, args, words)
        if name:
            self.checks += 1
            self.refused = name
            return 1, True
        return 0, False

    def check(self, verb, args, words):
        """The name of the person's check this command runs, or None."""
        if self.tests and words[:len(self.tests)] == self.tests:
            return " ".join(self.tests)
        if {"--help", "-h", "--version"} & set(args):
            return None
        plain = [a for a in args if not a.startswith("-")]
        if verb in TARGETS:
            plain = plain[1:] if plain[:1] == ["run"] else plain
            return "%s %s" % (verb, plain[0]) if plain and CHECK.search(plain[0]) else None
        if verb in RUNS_FILES:
            if any(re.fullmatch(r"-[a-z]*[nmce]", a) for a in args[:args.index(plain[0])] if verb != ".") if plain else True:
                return None                                       # -n only reads it, -m and -c run something else
            verb = os.path.basename(plain[0])
        return verb if CHECK.search(verb) else None


def lost(cmd, cwd, acts=None):
    """The name of the check in this line whose refusal would not stop the action after it, or None. acts(text) says
    whether one command is such an action; without it, a merge, a push or a deploy that asks for a reason. A line that
    cannot be read this way gives None: every other check still reads it."""
    if not re.search(r"(?i)check|verify|guard|preflight|gate", cmd) and not (merge.command() and merge.command().split()[0] in cmd):
        return None                                                    # most lines: nothing more is read
    asked = set(lib.config().get("gate", ["merge", "push", "deploy"]))
    for letters in (False, True) if "#" in cmd else (False,):     # a line inside the line may hold the arithmetic
        run = Run(acts or (lambda text: bool(asked & set(shell.gate_kinds(text, cwd)))), letters)
        try:
            run.text(cmd, own=True)
        except (Leaves, Breaks, ValueError, RecursionError):
            pass
        if run.found:
            break
    return run.found


def lost_words(name, action):
    """(reason, what to do) for a finding."""
    return ("%s stands before it in the same line, and the action would run even when that check refuses." % name,
            "Run the check as a command of its own and read what it says, then the action. Or join the two with && and "
            "nothing between them: <check> && %s. Behind a pipe, put set -o pipefail && in front." % action)


def main(argv):
    if "--help" in argv or "-h" in argv:
        sys.stdout.write('usage: gate.sh <%s> "<what and why>"\n' % "|".join(WORDS))
        return 0
    if len(argv) != 2 or argv[0] not in WORDS or len(argv[1].strip()) < 3:
        if argv and argv[0] not in WORDS:
            sys.stderr.write('"%s" is not merge, push or deploy. Nothing was logged.\n' % argv[0])
        elif len(argv) == 2:
            sys.stderr.write("The reason is too short: say what you do and why. Nothing was logged.\n")
        elif argv:
            sys.stderr.write("Give one action and one reason, the reason in quotes. Nothing was logged.\n")
        sys.stderr.write('usage: gate.sh <%s> "<what and why>"\n' % "|".join(WORDS))
        return 2
    if not lib.is_set_up():
        sys.stderr.write("No rules are set up in this project. Run setup.py first.\n")
        return 1
    kind, why = argv[0], " ".join(argv[1].split())
    print("Rules on file for a %s:" % kind)
    section = lib.read(lib.home("gate.md")).split("\n## " + kind)
    for line in (section[1].split("\n## ")[0].strip().split("\n") if len(section) > 1 else []):
        print(line)
    for rid, c in lib.live_rules():
        if len(c) > 2 and re.search(WORDS[kind], c[1] + " " + c[2], re.I):
            print("- %s: %s" % (rid, c[1]))
    tree = commit = bring = ""
    if kind == "merge":
        main = merge.command() and merge.behind(os.getcwd())
        if main:
            print("This branch does not have everything on %s yet, so no tests were run. This reason covers bringing %s "
                  "into this branch. Run this again afterwards: the merge into %s needs a test run." % (main, main, main))
        elif merge.command():
            tree, problem = merge.run_tests(os.getcwd())
            if problem:
                print("Merge stopped: %s\nNo reason was logged." % problem)
                return 1
            commit = merge.git(os.getcwd(), "rev-parse", "HEAD")[1]      # run_tests saw that it did not move
            files = ahead.test_files_changed(os.getcwd(), "HEAD")
            if files:
                print("Test files changed since main: %s. The person is asked before this is merged." % ahead.named(files))
            branch = merge.git(os.getcwd(), "symbolic-ref", "--short", "-q", "HEAD")[1]
            bring = merge.one_line(merge.main_branch(os.getcwd()), branch) if branch else ""
        else:
            print("No test command is set: this merge is not tested.")
    try:
        os.makedirs(os.path.dirname(lib.gate_log()), exist_ok=True)
        with lib.append_private(lib.gate_log()) as f:
            f.write("%s\t%s\t%s\t%s\t%s\t%s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S%z"), kind, lib.mask(why), tree, commit,
                                                    os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CODEX_THREAD_ID", "")))
    except OSError as e:
        print("No reason was logged. " + lib.not_written(e))
        return 1
    broken = lib.config_problem()
    if broken:                                       # the reason is kept, but it opens nothing
        print("Reason logged, but it opens nothing yet. %s" % broken)
    else:
        print("Reason logged. It is your own note, not the person's yes. It covers one %s in the next ten minutes." % kind)
    if bring:
        print("To bring it in, run this one line and nothing else: %s\nPush afterwards, as a command of its own." % bring)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
