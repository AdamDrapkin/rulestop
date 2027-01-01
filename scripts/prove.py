#!/usr/bin/env python3
"""Proof that a test can fail. In a copy of the project, one branch of one program file is broken at a time (a
condition turned round, a return emptied) and the test command is run. A break after which the tests still pass is one
no test noticed. The person's files are only read.
    python3 prove.py PROGRAM.py --test "python3 -m pytest -q" [--minutes 5]
    python3 prove.py --seen     which test runs of the session record were seen failing before they passed
Exit: 0 every break noticed, 1 some not, 2 nothing could be proved."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import argparse, ast, os, re, shutil, signal, subprocess, sys, tempfile, time, tokenize, warnings

LEFT_OUT = (".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache")
AS_THEY_ARE = ("node_modules",)          # linked and not copied: large, and a copied environment does not start


class No(Exception):
    """Why nothing can be proved."""


def breaks(source):
    """[(line, what was done, the broken source)], from a program's text as utf-8 bytes."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source)
    lines = source.splitlines(True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            found.append((node.test, "the condition was turned round", True))
        elif isinstance(node, ast.comprehension):
            found.extend((test, "the condition was turned round", True) for test in node.ifs)
        elif isinstance(node, ast.Return) and node.value is not None:
            if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                found.append((node.value, "the return was emptied", False))
    out = []
    for node, what, turn in sorted(found, key=lambda f: (f[0].lineno, f[0].col_offset)):
        a = starts[node.lineno - 1] + node.col_offset
        b = starts[node.end_lineno - 1] + node.end_col_offset
        put = b" not (" + source[a:b] + b") " if turn else b" None"
        broken = source[:a] + put + source[b:]
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                compile(broken, "<broken>", "exec")
        except (SyntaxError, ValueError):
            continue
        out.append((node.lineno, what, broken))
    return out


def copy(folder, to):
    """The project, without its history and caches. An environment or node_modules is linked."""
    def left(where, names):
        out = set()
        for name in names:
            path = os.path.join(where, name)
            if name in LEFT_OUT:
                out.add(name)
            elif os.path.isdir(path) and (name in AS_THEY_ARE or os.path.isfile(os.path.join(path, "pyvenv.cfg"))):
                out.add(name)
                try:
                    link = os.path.join(to, os.path.relpath(path, folder))
                    os.makedirs(os.path.dirname(link), exist_ok=True)      # its folder is not copied yet
                    os.symlink(path, link, target_is_directory=True)
                except OSError:
                    pass
            elif not (os.path.isfile(path) or os.path.isdir(path)):
                out.add(name)                # a socket, a pipe, a link to nothing
        return out
    os.makedirs(to)
    try:
        shutil.copytree(folder, to, ignore=left, dirs_exist_ok=True)
    except (shutil.Error, OSError) as e:
        raise No("The project could not be copied: %s" % str(e)[:300])


def stop(proc):
    """End what this run started, and only that."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


def run(command, folder, env, seconds, out):
    """True when the tests passed, False when they did not, None when they were still running at the limit."""
    with open(out, "wb") as f:
        proc = subprocess.Popen(command, shell=True, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=f,
                                stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
        try:
            return proc.wait(timeout=seconds) == 0
        except subprocess.TimeoutExpired:
            return None
        finally:
            stop(proc)
            proc.wait()


def tail(out):
    with open(out, "rb") as f:
        f.seek(max(0, os.path.getsize(out) - 800))
        return "\n".join(f.read().decode("utf-8", "replace").strip().split("\n")[-6:])


def inside(path, folder):
    rel = os.path.relpath(path, folder)
    return None if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel) else rel


def pointed(text, folder, twin, windows=os.name == "nt"):
    """The text with the project's full path put in place of the copy's. On Windows a path is also written with
    forward slashes, and in any case of letters."""
    if not windows:
        return text.replace(folder, twin)
    pattern = r"[\\/]".join(re.escape(part) for part in re.split(r"[\\/]", folder))

    def put(found):
        slash = "/" if "/" in found.group(0) else "\\"
        return re.sub(r"[\\/]", lambda _: slash, twin)
    return re.sub(pattern, put, text, flags=re.IGNORECASE)


def seen(only=None):
    """[(the command, what the session record says of it)] for each test run on record, oldest first. The record is
    the one record.py writes after each action; only a command whose own status says pass or fail is counted."""
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import importlib.util
    import lib, record
    spec = importlib.util.spec_from_file_location("honest_checks", os.path.join(here, "..", "packs", "honest-reports", "checks.py"))
    honest = importlib.util.module_from_spec(spec)
    exec(compile(spec.loader.get_data(spec.origin), spec.origin, "exec", dont_inherit=True), honest.__dict__)
    own = str(lib.config().get("test_command") or "").strip()
    wanted = None if only is None else record.clean(only)
    states, is_run = {}, {}
    for entry in record.entries():
        command = (entry.get("what") or {}).get("command")
        if not command or entry.get("failed") not in (True, False) or wanted not in (None, command):
            continue
        if command not in is_run:
            is_run[command] = command in (wanted, record.clean(own) if own else None) \
                or honest.found_run(command, honest.runs_tests) is True
        if not is_run[command]:
            continue
        red, state = states.get(command, (False, None))
        if entry["failed"]:
            states[command] = (True, state)
        else:                                          # the first pass decides
            states[command] = (red, state or ("seen failing first" if red else "never seen failing"))
    out = [(c, state or "only seen failing, never passed") for c, (_, state) in states.items()]
    if wanted is not None and not out:
        out = [(wanted, "never seen failing")]
    if lib.is_set_up():
        for command, state in out:
            lib.log("prove", "seen", "%s: %s" % (state, command))
    return out


def said(found):
    for command, state in found:
        print("%s: %s" % (state, command))


def prove(program, command, folder, minutes):
    end = time.monotonic() + minutes * 60
    folder = os.path.realpath(folder)
    path = os.path.realpath(program)
    if not program.lower().endswith((".py", ".pyw")):
        raise No("prove.py can only break Python programs for now. It cannot do this for %s." % os.path.basename(program))
    if not os.path.isfile(path):
        raise No("There is no file %s." % program)
    rel = inside(path, folder)
    if rel is None:
        raise No("The program has to be inside the folder that is copied (%s)." % folder)
    try:
        with open(path, "rb") as f:
            encoding = tokenize.detect_encoding(f.readline)[0]
        with open(path, "rb") as f:
            source = f.read().decode(encoding).encode("utf-8")
        all_breaks = breaks(source)
    except (SyntaxError, ValueError, LookupError) as e:
        raise No("%s cannot be read as Python: %s" % (rel, e))
    if not all_breaks:
        raise No("%s has no condition and no returned value to break." % rel)

    top = tempfile.mkdtemp(prefix="rulestop-prove-")
    try:
        twin, out = os.path.join(top, "copy"), os.path.join(top, "output")
        copy(folder, twin)
        target = os.path.join(twin, rel)
        if os.path.realpath(target) != os.path.join(os.path.realpath(twin), rel):
            raise No("%s is reached through a link, so a copy of it cannot be broken safely." % rel)
        # a command or a setting that names the project by its full path is pointed at the copy
        command = pointed(command, folder, twin)
        env = {k: pointed(v, folder, twin) for k, v in os.environ.items()}
        env["PYTHONDONTWRITEBYTECODE"] = "1"      # or a cached file of the unbroken program could be run

        def write(text):
            with open(target, "wb") as f:
                f.write(text.decode("utf-8").encode(encoding))

        began = time.monotonic()
        passed = run(command, twin, env, end - began, out)
        took = time.monotonic() - began
        if passed is None:
            raise No("The tests did not finish within %g minutes with nothing broken. Give --minutes more." % minutes)
        if not passed:
            raise No("The tests fail or do not run in the copy, with nothing broken. The copy leaves out %s. What "
                     "they printed last:\n%s" % (", ".join(LEFT_OUT), tail(out)))
        # the same command with the file raising at once: tests that still pass never run this copy of it
        write(b'raise SystemExit("rulestop: is this file loaded?")\n')
        try:
            loaded = run(command, twin, env, min(max(10, 3 * took + 5), max(1, end - time.monotonic())), out) is not True
        finally:
            write(source)
        if not loaded:
            raise No("The tests pass even when %s stops at once, so they do not load the copy of it (no test imports "
                     "it, an installed package points at the original, or the command hides a failure, as a pipe does)." % rel.replace(os.sep, "/"))
        each = max(10, 3 * took + 5)

        missed, done = [], 0
        for line, what, broken in all_breaks:
            left = end - time.monotonic()
            if left <= took:
                break
            write(broken)
            try:
                passed = run(command, twin, env, min(each, left), out)
            finally:
                write(source)
            if passed is None and left < each:
                break
            done += 1
            if passed:
                missed.append((line, what))
    finally:
        shutil.rmtree(top, ignore_errors=True)

    total, shown = len(all_breaks), rel.replace(os.sep, "/")
    if missed:
        print("%d of %d breaks were noticed by no test:" % (len(missed), done))
        for line, what in missed:
            print("  %s:%d: %s" % (shown, line, what))
    elif not done:
        print("No break was tried: one run of the tests takes too long for the limit. Give --minutes more.")
    elif done == total:
        print("Every one of the %d breaks was noticed by a test (%s)." % (total, shown))
    else:
        print("All %d breaks tried were noticed by a test (%s)." % (done, shown))
    if done < total:
        print("%d of %d breaks were not reached within %g minutes; nothing is known about them." % (total - done, total, minutes))
    return 1 if missed else 0 if done else 2


def main():
    ap = argparse.ArgumentParser(description="Break one branch of a copy at a time; list what no test noticed.",
                                 allow_abbrev=False)     # the checks read --test from the line, written in full
    ap.add_argument("program", nargs="?", help="one Python file of the project")
    ap.add_argument("--test", metavar="COMMAND", help="the command that runs the tests")
    ap.add_argument("--seen", action="store_true", help="only say which test runs on record were seen failing first")
    ap.add_argument("--folder", default=".", help="the project to copy (default: here)")
    ap.add_argument("--minutes", type=float, default=5.0, help="stop after this long (default 5)")
    a = ap.parse_args()
    if a.seen:
        found = seen(a.test)
        said(found)
        if not found:
            print("No test run is on record. The record is kept where setup was run, for the last 30 days.")
        return 0
    if not a.program or not a.test:
        ap.error("name the program file and --test COMMAND, or give --seen")
    try:
        code = prove(a.program, a.test, a.folder, a.minutes)
        said(seen(a.test))
        return code
    except No as e:
        print("Nothing is proved. %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
# rulestop: whole
