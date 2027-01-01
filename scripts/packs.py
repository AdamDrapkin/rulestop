"""Packs: ready-made sets of checks, one folder each in packs/. Switched on per project; a project's own
choices live in .rulestop/packs.json and are never overwritten. A group of the same name in
enforcement.json wins over the pack's mode."""
import contextlib, io, sys, tempfile, traceback
import importlib.util, json, math, os

import lib

DIR = os.path.join(lib.PLUGIN, "packs")
# what the person calls them -> what the checks use
MODES = {"stop": "block", "block": "block", "warn": "watch", "watch": "watch"}
# a limit read as a whole number only: never looser than what was written, and never silently 0
WHOLE_LIMITS = {"money": ("keeper_up_to_tokens", "keeper_up_to_dollars")}


def _whole_limit(value):
    """The strictest whole number this value could honestly mean, never one higher than it. A fraction is floored,
    a negative number, text or true becomes 0 (true is not a number here, though Python counts it as one). So does
    anything not finite (NaN, Infinity, -Infinity, or a number so large it reads as one of those)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return 0
    return max(0, int(value // 1))


def _said_whole_limit_once(pack, key, bad):
    """Tells the person once for one bad value, not at every call: .rulestop/state/ remembers the last one said."""
    path = lib.home("state", "pack-whole-limits.json")
    try:
        with open(path, encoding="utf-8") as f:
            said = json.load(f)
    except (OSError, ValueError):
        said = {}
    mark = repr(bad)
    if said.get(pack + "." + key) == mark:
        return
    said[pack + "." + key] = mark
    try:                                 # a state folder that cannot be written must not stop the limit from working
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        lib.write_whole(path, json.dumps(said), 0o600)
    except OSError:
        pass
    why = ('rulestop: "%s" "%s" in .rulestop/packs.json is %r, not a whole number of 0 or more. Whole numbers only: '
           "read as %d until you fix it." % (pack, key, bad, _whole_limit(bad)))
    if why not in lib.SAID:
        lib.SAID.append(why)


def names():
    return sorted(n for n in os.listdir(DIR) if any(os.path.lexists(os.path.join(DIR, n, f)) for f in ("pack.json", "checks.py"))) \
        if os.path.isdir(DIR) else []


def meta(name):
    # a broken one is read as stopping: module() names it. A person's own pack need not have one.
    if name not in SHIPPED and not os.path.lexists(os.path.join(DIR, name, "pack.json")):
        return {"title": name, "checks": [], "settings": {}}
    return lib.pack_meta(name) or {"title": name + " (its pack.json is broken)", "checks": [],
                                   "settings": {"mode": "stop"}}


def chosen():
    """The project's choices. An unreadable file keeps every pack on at its starting mode."""
    why = lib.broken_setting("packs.json")
    if why:
        said = ("rulestop: .rulestop/packs.json cannot be read (%s), so your packs as they were last set stay on; tell "
                "the person." % why)
        if said not in lib.SAID:
            lib.SAID.append(said)
    body = lib.setting_text("packs.json")
    if why and not body:              # nothing remembered: every pack on, and stopping
        return {n: {"on": True, "mode": "stop"} for n in names()}
    if not body and not os.path.lexists(lib.home("packs.json")):
        return {}
    try:
        d = json.loads(body)
        for v in d.values():             # a value of the wrong kind never switches a pack off or weakens it
            if not isinstance(v.get("on", True), bool):
                v["on"] = True
            if v.get("mode", "warn") not in MODES:
                v["mode"] = "stop"
            if not isinstance(v.get("may_delete_in", []), list):
                v["may_delete_in"] = []
        for name, v in d.items():      # any other setting of the wrong kind falls back to the pack's starting value
            start = (meta(name).get("settings") or {}) if name in names() else {}
            for key in list(WHOLE_LIMITS.get(name, ())):
                if key in v and (not isinstance(v[key], (int, float)) or isinstance(v[key], bool)
                                  or v[key] != _whole_limit(v[key])):
                    _said_whole_limit_once(name, key, v[key])
                    v[key] = _whole_limit(v[key])
            for key in [k for k in v if k in start and k != "mode" and k not in WHOLE_LIMITS.get(name, ())
                        and type(v[k]) is not type(start[k])
                        and not (k == "min_free_gb" and type(v[k]) is float and 0 <= v[k] < float("inf"))]:
                del v[key]
        return d
    except (ValueError, AttributeError, TypeError):
        return {n: {"on": True} for n in names()}


def on():
    c = chosen()
    return [n for n in names() if c.get(n, {}).get("on")]


def settings(name):
    d = dict(meta(name).get("settings") or {})
    d.update(chosen().get(name) or {})
    return d


def mode(name):
    """off, watch or block."""
    own = (lib.config().get("groups") or {}).get(name)
    return lib.mode(name, own or MODES.get(str(settings(name).get("mode")), "watch"))


_code = {}


# the packs that come with the plugin: theirs end with the mark, a person's own need not
SHIPPED = "disk-care door handover honest-reports money night-watch outreach read-first safety slips tickets web-pages".split()


class Broken(Exception):
    """A pack whose file ends the check, or cannot be read: it has given no answer, which is never a yes."""
    def __init__(self, name, kind, file="checks.py"):
        super().__init__("packs/%s/%s is broken (%s)" % (name, file, kind))
        self.name, self.kind = name, kind


def mark(text):
    """For whoever runs this check: which pack it is inside, so that a death there can be named."""
    try:
        if os.environ.get("RULESTOP_PROOF"):
            with open(os.environ["RULESTOP_PROOF"], "a", encoding="utf-8") as f:
                f.write(text + "\n")
    except OSError:
        pass


@contextlib.contextmanager
def guarded(name, loading=False):
    """Around a pack's own code. What it prints is no part of the answer, and it cannot end the check."""
    if name in os.environ.get("RULESTOP_BROKEN", "").split(","):
        raise Broken(name, "it ends the check without an answer")
    mark("in " + name)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            yield
    except BaseException as e:
        # out of time, and a pack's own fault while it judges, are said by their callers as before
        if isinstance(e, Exception) and (not loading or isinstance(e, Broken) or type(e).__name__ == "Late"):
            raise
        raise Broken(name, type(e).__name__) from None
    finally:
        mark("out")


def watched(main):
    """main(), in a copy of this Python, so that a pack that ends the process takes only itself out."""
    if not hasattr(os, "fork"):
        return main()
    raw, broken = sys.stdin.buffer.read(), []
    while True:
        fd, proof = tempfile.mkstemp()
        os.close(fd)
        os.environ.update(RULESTOP_PROOF=proof, RULESTOP_BROKEN=",".join(broken))
        sys.stdout.flush()
        pid = os.fork()
        if not pid:
            code = 1
            try:
                sys.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="replace")
                code = main() or 0
                sys.stdout.flush()
            except BaseException:
                traceback.print_exc()
            finally:
                os._exit(code)
        status = os.waitpid(pid, 0)[1]
        inside = []
        with open(proof, encoding="utf-8") as f:
            for line in f.read().split("\n"):
                if line.startswith("in "):
                    inside.append(line[3:])
                elif line == "out" and inside:
                    inside.pop()
        os.remove(proof)
        if not inside or inside[-1] in broken:
            return os.WEXITSTATUS(status) if os.WIFEXITED(status) else 1
        broken.append(inside[-1])


def module(name):
    with guarded(name, loading=True):
        return _module(name)


def _module(name):
    own = name not in SHIPPED
    for file, how in (("pack.json", {"keys": lib.PACK_KEYS}), ("checks.py", {"mark": not own})):
        path = os.path.join(DIR, name, file)
        there = os.path.lexists(path)
        why = lib.unwhole(path, **how) if there or (own and file == "pack.json") else "it is not there"
        if why:
            raise Broken(name, why, file)
    spec = importlib.util.spec_from_file_location("pack_" + name.replace("-", "_"), os.path.join(DIR, name, "checks.py"))
    m = importlib.util.module_from_spec(spec)
    if name not in _code:                # turned into code once; each call still gets a module of its own
        # from the source: the compiled copy Python keeps can be written by a session
        _code[name] = compile(spec.loader.get_data(spec.origin), spec.origin, "exec", dont_inherit=True)
    exec(_code[name], m.__dict__)
    if own and lib.unwhole(spec.origin, mark=True):
        if not spec.loader.get_data(spec.origin).strip():
            raise Broken(name, "it is empty")
        said = ('rulestop: add "%s" as the last line of packs/%s/checks.py, so that a copy cut short is noticed.'
                % (lib.MARK, name))
        if said not in lib.SAID:
            lib.SAID.append(said)
    return m


def switch(name, value=None, how=None):
    """Switch on or off, or change the mode. Other choices in the file are kept."""
    with lib.locked("packs"):            # two runs at once: each must read what the other wrote
        d = chosen()
        basis = json.dumps(d)
        entry = d.get(name) or {k: v for k, v in (meta(name).get("settings") or {}).items()}
        if value is not None:
            entry["on"] = value
        if how:
            entry["mode"] = MODES[how]
        d[name] = entry
        lib.write_setting("packs.json", json.dumps(d, indent=2) + "\n", basis, chose=(name,))


def keep(name, **values):
    """Write settings of a pack's own. Refuses a limit that is not a whole number of 0 or more: (None, done) on
    success, else (why it was refused, nothing written)."""
    for key in WHOLE_LIMITS.get(name, ()):
        if key in values and (isinstance(values[key], bool) or not isinstance(values[key], (int, float))
                               or values[key] != _whole_limit(values[key])):
            return ('"%s" "%s" takes whole numbers only, 0 or more: %r is not one. Nothing was changed.'
                    % (name, key, values[key])), False
    with lib.locked("packs"):
        d = chosen()
        basis = json.dumps(d)
        d.setdefault(name, {}).update(values)
        lib.write_setting("packs.json", json.dumps(d, indent=2) + "\n", basis, chose=(name,))
    return None, True


def listing():
    out = []
    for n in names():
        m = meta(n)
        state = "off"
        if n in on():
            state = "on, " + {"block": "stops", "watch": "warns", "off": "off in enforcement.json"}[mode(n)]
        out.append("%s [%s]: %s" % (n, state, m["title"]))
        out += ["  " + line for line in lib.read(os.path.join(DIR, n, "rules.md")).split("\n") if line.startswith("-")]
    return "\n".join(out)
# rulestop: whole
