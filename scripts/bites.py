#!/usr/bin/env python3
"""Proof that a test bites. In a private copy of the project one Python file is changed in small ways, one at a time: a
comparison turned round, a returned value changed, a line left out. The tests are run there each time, and the changes
that no test noticed are listed. The project itself is only read, and the copy is removed at the end.
    python3 bites.py FILE.py [--test "COMMAND"] [--minutes 5]
Without --test it takes "test_command" of .rulestop/enforcement.json. It runs only a command that the person approved on
this computer (setup.py --approve-command).
Exit: 0 every change tried was noticed, 1 some were not, 2 nothing could be proved."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import sys

sys.dont_write_bytecode = True               # nothing is left behind, not even beside this file
import argparse, ast, os, random, re, shutil, signal, stat, tempfile, time, tokenize, warnings  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, merge, prove  # noqa: E402
from prove import No  # noqa: E402

# what each comparison becomes: its opposite, and for an order also the same one with the edge moved
TURNED = {ast.Lt: ("<", (">=", "<=")), ast.LtE: ("<=", (">", "<")), ast.Gt: (">", ("<=", ">=")), ast.GtE: (">=", ("<", ">")),
          ast.Eq: ("==", ("!=",)), ast.NotEq: ("!=", ("==",)), ast.Is: ("is", ("is not",)), ast.IsNot: (r"is\s+not", ("is",)),
          ast.In: ("in", ("not in",)), ast.NotIn: (r"not\s+in", ("in",))}
LEFT_OUT = (ast.Assign, ast.AugAssign, ast.Expr, ast.Raise, ast.Delete, ast.Assert, ast.Break, ast.Continue)


def changed_value(node):
    """What a returned value becomes: (the new text, in words)."""
    if isinstance(node, ast.Constant):
        value = node.value
        if value is None:
            return None
        if isinstance(value, bool):
            return str(not value), "%s was returned as %s" % (value, not value)
        if isinstance(value, (int, float)):
            return "(%r + 1)" % value, "the returned number was made one more"
        if isinstance(value, str):
            return "''" if value else "'changed'", "the returned text was changed"
    return "None", "None was returned in place of the value"


def changes(source):
    """[(line, what was done, the changed source)] for a program's text as utf-8 bytes, in the order of the lines."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source)
    starts = [0]
    for line in source.splitlines(True):
        starts.append(starts[-1] + len(line))

    def span(node):
        return starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset
    found, texts = [], set()

    def put(node, a, b, new, what):
        found.append((node.lineno, a, what, source[:a] + new.encode() + source[b:]))
    for node in ast.walk(tree):
        docs = getattr(node, "body", None)
        if isinstance(docs, list) and docs and isinstance(docs[0], ast.Expr) and isinstance(docs[0].value, ast.Constant):
            texts.add(docs[0])
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            left = node.left
            for op, right in zip(node.ops, node.comparators):
                a, b = span(left)[1], span(right)[0]
                sign, others = TURNED[type(op)]
                gap, left = source[a:b], right
                word = r"(?<![A-Za-z])%s(?![A-Za-z])" if sign[0].isalpha() else "%s"
                m = None if b"#" in gap else re.search((word % sign).encode(), gap)
                for other in others if m else ():
                    put(right, a + m.start(), a + m.end(), other,
                        "`%s` became `%s`" % (re.sub(r"\s+", " ", m.group(0).decode()), other))
        tests = [node.test] if isinstance(node, (ast.If, ast.While, ast.IfExp)) else getattr(node, "ifs", [])
        for test in tests:
            if not isinstance(test, ast.Compare):
                a, b = span(test)
                put(test, a, b, " not (%s) " % source[a:b].decode(), "the condition was turned round")
        if isinstance(node, ast.Return) and node.value is not None:
            new = changed_value(node.value)
            if new:
                put(node, *span(node.value), new[0], new[1])
        if isinstance(node, LEFT_OUT) and node not in texts and not (
                isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            many = node.end_lineno > node.lineno
            put(node, *span(node), "pass", "the lines %d to %d were left out" % (node.lineno, node.end_lineno) if many
                else "the line was left out")
    out, seen = [], {source}
    for line, _, what, text in sorted(found, key=lambda f: f[:3]):
        if text in seen:
            continue
        seen.add(text)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                compile(text, "<changed>", "exec")
        except (SyntaxError, ValueError):
            continue
        out.append((line, what, text))
    return out


def listing(folder):
    """{file: (size, time of change)} of the project, to say it when the tests changed something there after all."""
    out = {}
    for where, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in names:
            try:
                s = os.lstat(os.path.join(where, name))
                out[os.path.relpath(os.path.join(where, name), folder)] = (s.st_size, s.st_mtime_ns)
            except OSError:
                pass
    return out


def remove(top):
    """The private copy goes, also what a test made read-only in it. A linked environment is not followed."""
    shutil.rmtree(top, ignore_errors=True)
    if os.path.isdir(top):
        for where, dirs, _ in os.walk(top):
            for d in [where] + [os.path.join(where, d) for d in dirs]:
                if not os.path.islink(d):
                    try:
                        os.chmod(d, stat.S_IRWXU)
                    except OSError:
                        pass
        shutil.rmtree(top, ignore_errors=True)
    if os.path.lexists(top):
        print("Could not remove the private copy. Take it away yourself: %s" % top)


def allowed(command):
    """The command itself when the person approved it here; otherwise it is said what to do, and nothing runs."""
    own = merge.command()
    command = (command or own).strip()
    if not command and lib.config_problem():
        raise No('%s Or name the tests with --test "COMMAND".' % lib.config_problem().split(" Merges,")[0])
    if not command:
        raise No('Name the tests with --test "COMMAND", or set "test_command" in .rulestop/enforcement.json.')
    if not lib.approved(command):
        raise No("The test command `%s` is not approved on this computer, so it did not run. The person, if it is theirs, %s"
                 "runs in their own terminal, from the project folder: %s"
                 % (command, "" if command == own else 'sets it as "test_command" in .rulestop/enforcement.json and ', lib.approve_line()))
    return command


def bites(program, command, minutes):
    end = time.monotonic() + minutes * 60
    command, folder, path = allowed(command), lib.project(), os.path.realpath(program)
    if not program.lower().endswith((".py", ".pyw")):
        raise No("bites.py can only change Python files for now. It cannot do this for %s." % os.path.basename(program))
    if not os.path.isfile(path):
        raise No("There is no file %s." % program)
    rel = prove.inside(path, folder)
    if rel is None:
        raise No("The file has to be inside the project (%s)." % folder)
    try:
        with open(path, "rb") as f:
            encoding = tokenize.detect_encoding(f.readline)[0]
        with open(path, "rb") as f:
            source = f.read().decode(encoding).encode("utf-8")
        every = changes(source)
    except (SyntaxError, ValueError, LookupError, RecursionError) as e:
        raise No("%s cannot be read as Python: %s" % (rel, e))
    if not every:
        raise No("%s holds no comparison, no returned value and no line that could be left out." % rel)
    before, top = listing(folder), tempfile.mkdtemp(prefix="rulestop-bites-")          # only its owner can open it
    try:
        missed, done = tried(every, source, encoding, command, folder, rel, top, end, minutes)
    finally:
        remove(top)
    say(every, missed, done, rel.replace(os.sep, "/"), source.decode("utf-8").splitlines(), minutes)
    after = listing(folder)
    moved = sorted(n for n in set(before) | set(after) if before.get(n) != after.get(n))
    if moved:
        print("While this ran, files of the project itself changed (by you, or by what the tests do outside their folder): %s%s"
              % (", ".join(moved[:5]), " and %d more" % (len(moved) - 5) if len(moved) > 5 else ""))
    return 1 if missed else 0 if done else 2


def tried(every, source, encoding, command, folder, rel, top, end, minutes):
    """(the changes no test noticed, how many were tried)"""
    twin, out, temp = os.path.join(top, "copy"), os.path.join(top, "output"), os.path.join(top, "tmp")
    os.mkdir(temp)
    prove.copy(folder, twin)
    target = os.path.join(twin, rel)
    if os.path.realpath(target) != os.path.join(os.path.realpath(twin), rel):
        raise No("%s is reached through a link, so a copy of it cannot be changed safely." % rel)
    os.chmod(target, stat.S_IMODE(os.stat(target).st_mode) | stat.S_IWUSR)
    command = prove.pointed(command, folder, twin)
    env = {k: prove.pointed(v, folder, twin) for k, v in os.environ.items()}
    env.update(PYTHONDONTWRITEBYTECODE="1", TMPDIR=temp, TEMP=temp, TMP=temp)

    def run(text, seconds):
        """The tests with this text in the file. Whatever happens, the file is whole again afterwards."""
        try:
            with open(target, "wb") as f:
                f.write(text)
            return prove.run(command, twin, env, seconds, out)
        finally:
            with open(target, "wb") as f:
                f.write(whole)
    whole, began = source.decode("utf-8").encode(encoding), time.monotonic()
    if began >= end:
        raise No("Copying the project took longer than the %g minutes. Give --minutes more." % minutes)
    passed = run(whole, end - began)
    took = time.monotonic() - began
    if passed is None:
        raise No("The tests did not finish within %g minutes with nothing changed. Give --minutes more." % minutes)
    if not passed:
        raise No("The tests fail or do not run in the copy, with nothing changed. The copy leaves out %s. What they "
                 "printed last:\n%s" % (", ".join(prove.LEFT_OUT), prove.tail(out)))
    each = max(5, 3 * took + 3)               # a change can make a loop that never ends: that counts as noticed
    if run(b'raise SystemExit("rulestop: is this file loaded?")\n', max(1, min(each, end - time.monotonic()))) is True:
        raise No("The tests pass even when %s stops at once, so they do not load the copy of it (no test imports it, an "
                 "installed package points at the original, or the command hides a failure, as a pipe does)." % rel.replace(os.sep, "/"))
    order, missed, done = list(range(len(every))), [], 0
    random.Random(1).shuffle(order)            # spread over the file, so that a short limit does not only try its top
    for k in order:
        left = end - time.monotonic()
        if left <= 2 * took:                       # one more run is kept for the look at the end
            break
        line, what, text = every[k]
        passed = run(text.decode("utf-8").encode(encoding), min(each, left))
        if passed is None and left < each:         # cut off by the limit: it could still have passed
            break
        done += 1
        if passed:
            missed.append((line, what))
    if done and run(whole, max(1, end - time.monotonic() + took)) is not True:
        raise No("With nothing changed, the tests passed at first and not at the end. They do not give the same answer each "
                 "time, or leave something in their folder that breaks the next run, so a failure says nothing here.")
    return sorted(missed), done


def say(every, missed, done, name, lines, minutes):
    total = len(every)
    if missed:
        print("%d of %d changes were noticed by no test:" % (len(missed), done))
        for line, what in missed:
            print("  %s:%d: %s    %s" % (name, line, what, lib.mask(lines[line - 1].strip())[:80]))
    elif done:
        print("%s %d changes %swere noticed by a test (%s)." % ("All" if done < total else "Every one of the",
                                                               done, "tried " if done < total else "", name))
    else:
        print("No change was tried: one run of the tests takes too long for the limit. Give --minutes more.")
    if done < total:
        print("%d of %d changes were not reached within %g minutes; nothing is known about them." % (total - done, total, minutes))


def stopped(number, _):
    raise SystemExit(128 + number)                 # so that what is below in "finally" still happens


def positive(text):
    value = float(text)
    if not 0 < value < 100000:
        raise argparse.ArgumentTypeError("a number above 0")
    return value


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="one Python file of the project")
    ap.add_argument("--test", metavar="COMMAND", help='the approved command that runs the tests (default: "test_command")')
    ap.add_argument("--minutes", type=positive, default=5.0, help="stop after this long (default 5)")
    a = ap.parse_args(argv)
    for name in ("SIGTERM", "SIGHUP"):
        # what the one who started us set to be ignored stays ignored, as under nohup; Python does so for SIGINT itself
        if hasattr(signal, name) and signal.getsignal(getattr(signal, name)) != signal.SIG_IGN:
            signal.signal(getattr(signal, name), stopped)
    try:
        return bites(a.file, a.test, a.minutes)
    except No as e:
        print("Nothing is proved. %s" % e)
        return 2
    except KeyboardInterrupt:
        print("Stopped. The private copy is gone.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
