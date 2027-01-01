"""Which files a script's own code writes. The code is read, never run. Only when every write in it is worked out
is there an answer: one name built at run time, one program it starts or one module that may write for it, and the
answer is None, so that the caller judges by the script's words instead."""
import ast, os, re

from backstop import later

LIMIT = 8            # how far a name is followed back through other names
# module.function -> which of its arguments it writes, removes or moves away
CALLS = {"os.remove": (0,), "os.unlink": (0,), "os.rmdir": (0,), "os.truncate": (0,), "os.replace": (0, 1),
         "os.rename": (0, 1), "os.renames": (0, 1), "shutil.rmtree": (0,), "shutil.move": (0, 1), "shutil.copy": (1,),
         "shutil.copy2": (1,), "shutil.copyfile": (1,), "shutil.copytree": (1,)}
INTO_FOLDER = ("shutil.copy", "shutil.copy2", "shutil.move")     # given a folder, they write one file in it
METHODS = ("write_text", "write_bytes", "unlink", "rmdir", "touch")       # of a path object
# what can be used of os and shutil without writing a file
HARMLESS = {"os.getcwd", "os.fspath", "os.listdir", "os.scandir", "os.walk", "os.stat", "os.lstat", "os.getenv",
            "os.makedirs", "os.mkdir", "os.access", "os.getpid", "os.environ.get", "os.sep", "os.linesep", "os.environ",
            "os.curdir", "os.pardir", "os.devnull", "os.name", "os.path", "shutil.which", "shutil.disk_usage",
            "shutil.get_terminal_size"}
# modules that write no file by themselves. Any other, a script of the person's among them, may
MODULES = {"__future__", "os", "os.path", "sys", "json", "re", "pathlib", "shutil", "io", "codecs", "datetime", "time",
           "collections", "csv", "math", "argparse", "itertools", "hashlib", "glob", "textwrap", "string", "functools",
           "typing", "dataclasses", "enum", "random", "statistics", "difflib", "fnmatch", "unicodedata", "decimal"}
# of anything: these write too, and are not followed
WRITERS = {"FileIO", "FileType", "symlink_to", "hardlink_to", "link_to", "modules"}
HIDDEN = {"eval", "exec", "compile", "getattr", "setattr", "globals", "locals", "vars", "__import__", "__builtins__"}
# the same for other languages, by the name of the call
OTHERS = later(r"\b(writeFile(?:Sync)?|appendFile(?:Sync)?|createWriteStream|truncate(?:Sync)?|unlink(?:Sync)?|"
                    r"rm(?:Sync)?|rename(?:Sync)?|copyFile(?:Sync)?|cp(?:Sync)?)\s*\(")
# in JavaScript, what writes or could write in a way that is not followed
UNSEEN = later(r"""child_process|\beval\b|\bFunction\s*\(|\b(?:open|openSync|writeSync|writevSync|chdir|symlink\w*|link\w*|"""
                    r"""rmdir\w*)\s*\(|\bfs(?:\.promises)?\s*\[|\bimport\s*\("""
                    r"""|(?:\brequire\s*\(\s*|\bfrom\s+|\bimport\s+)(?!['"](?:node:)?(?:fs|path|fs/promises|os|util)['"])['"]"""
                    r"""|\b(?:writeFile|appendFile|createWriteStream|truncate|unlink|rm|rename|copyFile|cp)(?:Sync)?\s*:"""
                    r"""|\bfs(?:\.promises)?\.\w+\b(?!\s*[\w(.])"""
                    r"""|\b(?:writeFile|appendFile|createWriteStream|truncate|unlink|rm|rename|copyFile|cp)(?:Sync)?\s*\.""")


class Unknown(Exception):
    pass


def both(left, right, how):
    if len(left) * len(right) > 50:
        raise Unknown
    return [how(a, b) for a in left for b in right]


def inside(folder, sources, cwd):
    """Where a copy of each source to `folder` lands: in it, when it is a folder."""
    if not os.path.isdir(os.path.join(cwd, folder)):
        return [folder]
    return [os.path.join(folder, os.path.basename(s.rstrip("/"))) for s in sources]


class Python:
    def __init__(self, tree, argv, script, cwd):
        self.argv, self.script, self.tree, self.cwd = argv, script, tree, cwd
        self.names, self.attributes, self.unknown, self.classes = {}, {}, set(), set()
        nodes = list(ast.walk(tree))
        self.called = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
        functions, calls, plain, stored = {}, {}, set(), set()
        for node in nodes:
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                for t in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    plain.add(id(t))
                    if isinstance(t, ast.Name):
                        self.names.setdefault(t.id, []).append(node.value)
                    elif isinstance(t, ast.Attribute):
                        self.attributes.setdefault(t.attr, []).append(node.value)
            elif isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.iter, (ast.List, ast.Tuple)):
                plain.add(id(node.target))
                for item in node.iter.elts:
                    if isinstance(node.target, ast.Name):
                        self.names.setdefault(node.target.id, []).append(item)
            elif isinstance(node, ast.withitem) and isinstance(node.optional_vars, ast.Name):
                plain.add(id(node.optional_vars))
                self.names.setdefault(node.optional_vars.id, []).append(node.context_expr)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.setdefault(node.name, []).append(node)
            elif isinstance(node, ast.Lambda):
                self.unknown.update(a.arg for a in node.args.args)
            elif isinstance(node, ast.ClassDef):
                self.classes.add(node.name)
                for line in node.body:
                    if isinstance(line, ast.Assign):
                        for t in line.targets:
                            if isinstance(t, ast.Name):
                                self.attributes.setdefault(t.id, []).append(line.value)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                calls.setdefault(node.func.id, []).append(node)
        for node in nodes:                              # a name set in any other way can hold anything
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and id(node) not in plain:
                self.unknown.add(node.id)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in functions \
                    and id(node) not in self.called:
                stored.add(node.id)                     # handed on: who calls it, and with what, is not seen
        attributes_used = {n.attr for n in nodes if isinstance(n, ast.Attribute)}
        self.unknown_attributes = {n.attr for n in nodes if isinstance(n, ast.Attribute)
                                   and isinstance(n.ctx, ast.Store) and id(n) not in plain}
        methods = {id(f) for c in nodes if isinstance(c, ast.ClassDef) for f in c.body
                   if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for name, defs in functions.items():
            for f in defs:
                # a method, or a name also used after a dot, can be called in ways not seen here
                self.params(f, calls.get(name, []), name in stored or name in attributes_used or id(f) in methods)

    def params(self, f, calls, handed):
        a = f.args
        given = getattr(a, "posonlyargs", []) + a.args
        defaults = dict(zip([x.arg for x in given[len(given) - len(a.defaults):]], a.defaults))
        defaults.update({x.arg: d for x, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None})
        self.unknown.update(x.arg for x in (a.vararg, a.kwarg) if x)
        for k, param in enumerate([x.arg for x in given] + [x.arg for x in a.kwonlyargs]):
            values = [defaults[param]] if param in defaults else []
            for call in calls:
                named = [kw.value for kw in call.keywords if kw.arg == param]
                if any(isinstance(x, ast.Starred) for x in call.args) or any(kw.arg is None for kw in call.keywords):
                    self.unknown.add(param)
                values += named or call.args[k:k + 1] if k < len(given) else named
            if handed or not values:
                self.unknown.add(param)
            self.names.setdefault(param, []).extend(values)

    def values(self, node, depth=0):
        """The texts this expression can stand for. Unknown when any of them cannot be told."""
        if depth > LIMIT:
            raise Unknown
        go = lambda n: self.values(n, depth + 1)
        every = lambda ns: [v for n in ns for v in go(n)][:50]
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                return [node.value]
        elif isinstance(node, ast.Name):
            if node.id == "__file__" and self.script:
                return [self.script]
            if node.id in self.names and node.id not in self.unknown:
                return every(self.names[node.id])
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Div)):
            return both(go(node.left), go(node.right), os.path.join if isinstance(node.op, ast.Div) else str.__add__)
        elif isinstance(node, ast.JoinedStr):
            out = [""]
            for part in node.values:
                out = both(out, go(part.value if isinstance(part, ast.FormattedValue) else part), str.__add__)
            return out
        elif isinstance(node, ast.Subscript):
            at = getattr(node.slice, "value", node.slice)              # ast.Index before Python 3.9
            at = at.value if isinstance(at, ast.Constant) else at
            if isinstance(at, int) and at >= 0:
                if dotted(node.value) == "sys.argv" and at < len(self.argv):
                    return [self.argv[at]]
                if isinstance(node.value, ast.Attribute) and node.value.attr == "parents" and at < 20:
                    out = go(node.value.value)
                    for _ in range(at + 1):
                        out = [os.path.dirname(v) or "." for v in out]
                    return out
        elif isinstance(node, ast.Attribute):
            if node.attr == "parent":
                return [os.path.dirname(v) or "." for v in go(node.value)]
            holder = dotted(node.value)
            if (holder in self.classes or holder in ("self", "cls") or holder in self.names) and node.attr in self.attributes \
                    and node.attr not in self.unknown_attributes:
                return every(self.attributes[node.attr])
        elif isinstance(node, ast.Call):
            name = dotted(node.func)
            method = node.func.attr if isinstance(node.func, ast.Attribute) else None
            if name in ("os.getcwd", "Path.cwd", "pathlib.Path.cwd"):
                return [self.cwd]
            if name in ("Path", "pathlib.Path", "PurePath", "os.path.join"):
                out = ["."] if not node.args else go(node.args[0])
                for arg in node.args[1:]:
                    out = both(out, go(arg), os.path.join)
                return out
            if name in ("str", "os.fspath", "os.path.abspath", "os.path.realpath", "os.path.expanduser") and node.args:
                return go(node.args[0])
            if name == "os.path.dirname" and node.args:
                return [os.path.dirname(v) or "." for v in go(node.args[0])]
            if method in ("resolve", "absolute", "expanduser"):
                return go(node.func.value)
            if method == "joinpath":
                out = go(node.func.value)
                for arg in node.args:
                    out = both(out, go(arg), os.path.join)
                return out
        raise Unknown

    def follows(self, node):
        """Raises Unknown for anything that could write in a way not read here."""
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                if any(a.name not in MODULES or (a.asname and a.name.split(".")[0] in ("os", "shutil", "io"))
                       for a in node.names):
                    raise Unknown
            elif node.module not in MODULES or node.module.split(".")[0] in ("os", "shutil", "io", "codecs"):
                raise Unknown
        elif isinstance(node, ast.Name) and node.id in HIDDEN:
            raise Unknown
        elif isinstance(node, ast.Name) and node.id == "open" and id(node) not in self.called:
            raise Unknown
        elif isinstance(node, ast.Attribute):
            if node.attr in WRITERS:
                raise Unknown
            name = dotted(node) or ""
            if name.split(".")[0] in ("os", "shutil"):
                if name not in HARMLESS and not name.startswith(("os.path.", "os.environ.")) \
                        and not (name in CALLS and id(node) in self.called):
                    raise Unknown
            elif node.attr in METHODS + ("rename", "replace", "open") and id(node) not in self.called:
                raise Unknown

    def written(self):
        out = []
        for node in ast.walk(self.tree):
            self.follows(node)
            if not isinstance(node, ast.Call):
                continue
            name, func = dotted(node.func), node.func
            method = func.attr if isinstance(func, ast.Attribute) else None
            if name in ("open", "io.open", "codecs.open"):
                if not node.args:
                    raise Unknown
                if self.writing(node, 1):
                    out += self.values(node.args[0])
            elif name in CALLS:
                if len(node.args) <= max(CALLS[name]):          # handed by name
                    raise Unknown
                if name in INTO_FOLDER:
                    sources = self.values(node.args[0])
                    out += sources if name == "shutil.move" else []
                    out += [w for d in self.values(node.args[1]) for w in inside(d, sources, self.cwd)]
                else:
                    out += [v for k in CALLS[name] for v in self.values(node.args[k])]
            elif method == "open":
                if self.writing(node, 0):
                    out += self.values(func.value)
            elif method in METHODS:
                out += self.values(func.value)
            elif method in ("rename", "replace") and len(node.args) == 1:     # str.replace takes two
                out += self.values(func.value) + self.values(node.args[0])
        return out

    def writing(self, call, at):
        given = call.args[at:at + 1] + [k.value for k in call.keywords if k.arg == "mode"]
        return any(set("wax+") & set(mode) for node in given for mode in self.values(node))


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = dotted(node.value)
        return head and head + "." + node.attr
    return None


def arguments(code, at):
    """The texts between the commas of the call whose bracket opens just before `at`."""
    out, depth, quote, start = [], 0, "", at
    for k in range(at, min(len(code), at + 500)):
        c = code[k]
        if quote:
            quote = "" if c == quote and code[k - 1] != "\\" else quote
        elif c in "'\"`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}" and depth:
            depth -= 1
        elif c in ",)" and not depth:
            out.append(code[start:k].strip())
            start = k + 1
            if c == ")":
                break
    return out


def other(code, argv, script, cwd):
    """The same for JavaScript, read as text: strings, path.join, __dirname, process.cwd() and template strings."""
    if UNSEEN.search(code):
        raise Unknown
    handed = set()                                       # a function's parameter can hold anything
    for m in re.finditer(r"\bfunction\b[^(]*\(([^)]*)\)|\(([^()]*)\)\s*=>|\b([A-Za-z_$][\w$]*)\s*=>|\b[\w$]+\s*\(([^()]*)\)\s*\{", code):
        handed.update(re.findall(r"[A-Za-z_$][\w$]*", " ".join(filter(None, m.groups()))))
    handed.update(re.findall(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s+(?:of|in)\b", code))
    handed.update(n for m in re.finditer(r"\b(?:const|let|var)\s*[\[{]([^\]}]*)[\]}]\s*=(?!\s*require)", code)
                  for n in re.findall(r"[A-Za-z_$][\w$]*", m.group(1)))
    named = {}
    for m in re.finditer(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*=(?![=>])\s*([^;\n]+)", code):
        named.setdefault(m.group(1), []).append(m.group(2).strip())

    def value(text, depth=0):
        if depth > LIMIT:
            raise Unknown
        go = lambda t: value(t.strip(), depth + 1)
        m = re.fullmatch(r"""(['"])([^'"\\]*)\1""", text)
        if m:
            return [m.group(2)]
        if re.fullmatch(r"`[^`\\]*`", text):
            out = [""]
            for k, part in enumerate(re.split(r"\$\{([^{}]*)\}", text[1:-1])):
                out = both(out, go(part) if k % 2 else [part], str.__add__)
            return out
        m = re.fullmatch(r"process\.argv\[(\d+)\]", text)
        if m and 0 < int(m.group(1)) <= len(argv):
            return [argv[int(m.group(1)) - 1]]
        if text == "process.cwd()":
            return [cwd]
        if text == "__dirname" and script:
            return [os.path.dirname(script)]
        m = re.match(r"path\.(?:join|resolve)\(", text)
        if m and text.endswith(")"):
            out = ["."]
            for part in arguments(text, m.end()):
                out = both(out, go(part), os.path.join)
            return [os.path.normpath(p) for p in out]
        if text in named and text not in handed and not re.search(r"(?<![\w$.])%s\s*\+=" % re.escape(text), code):
            return [v for t in named[text] for v in go(t)][:50]
        raise Unknown
    out = []
    for m in OTHERS.finditer(code):
        args = arguments(code, m.end())
        call = m.group(1).replace("Sync", "")
        which = (0, 1) if call == "rename" else (1,) if call in ("copyFile", "cp") else (0,)
        if len(args) <= max(which):
            raise Unknown
        if call in ("rename", "copyFile", "cp"):
            sources, targets = value(args[0]), value(args[1])
            out += sources if call == "rename" else []
            if any(os.path.isdir(os.path.join(cwd, s)) for s in sources):      # a whole folder's contents
                out += targets
            else:
                out += [w for d in targets for w in inside(d, sources, cwd)]
        else:
            out += [v for k in which for v in value(args[k])]
    return out


def written(code, argv, script=None, python=True, cwd="."):
    """The names the code writes, as it spells them, or None when not every write can be worked out. `argv`
    starts with the script's own name."""
    try:
        if python:
            return Python(ast.parse(code), argv, script, cwd).written()
        return other(code, argv, script, cwd)
    except (Unknown, SyntaxError, ValueError, TypeError, RecursionError):
        return None


# ---------- a program that only writes the project's own notes ----------
# The whole command and nothing beside it: one Python program, given as one quoted text that the shell changes nothing in
ALONE = (re.compile(r"""\s*python3?[ \t]+(?:-[ \t]+)?<<[ \t]*(['"])(?P<tag>\w+)\1[ \t]*\n(?P<code>.*)\n(?P=tag)\s*""", re.S),
         re.compile(r"""\s*python3?[ \t]+-c[ \t]+'(?P<code>[^']*)'\s*"""))
# of a text or a file; "replace" only with its two words, since a path's own "replace" moves a file
ON_TEXT = {"read", "write", "close", "rstrip", "lstrip", "strip", "splitlines", "split", "join", "startswith",
           "endswith", "count", "replace"}
ON_PATH = {"read_text", "write_text"}
NODES = (ast.Module, ast.Assign, ast.AugAssign, ast.Expr, ast.With, ast.withitem, ast.If, ast.Assert, ast.Pass,
         ast.Import, ast.ImportFrom, ast.alias, ast.Constant, ast.Name, ast.Load, ast.Store, ast.BinOp, ast.Add,
         ast.UnaryOp, ast.Not, ast.USub, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.Eq, ast.NotEq, ast.In,
         ast.NotIn, ast.JoinedStr, ast.FormattedValue, ast.Call, ast.keyword, ast.Attribute, ast.Subscript, ast.Slice,
         ast.Tuple, ast.List) + tuple(filter(None, [getattr(ast, "Index", None)]))
GIVEN = ("open", "print", "len", "str", "Path", "pathlib")


def note_file(name, cwd):
    """True when `name` is a plain Markdown file of this project that is reached through no link and protects nothing."""
    import lib, shell
    if not name.lower().endswith(".md") or set("~$\0") & set(name):
        return False
    full = os.path.join(os.path.realpath(cwd), name)
    real, root = os.path.realpath(full), lib.project()
    if os.path.normcase(real) != os.path.normcase(os.path.normpath(full)) \
            or not os.path.normcase(real).startswith(os.path.normcase(root) + os.sep):
        return False
    if any(part.startswith(".") for part in os.path.relpath(real, root).split(os.sep)):
        return False
    if os.path.basename(real).lower() == "rules.md" or shell.guarded(real) or real in lib.held():
        return False
    return not os.path.exists(real) or os.path.isfile(real) and os.stat(real).st_nlink == 1


def notes_only(cmd, cwd):
    """True when the command is one Python program that does nothing but read and write named notes of the project:
    every file it opens is written out in the program, and it can start nothing. Anything else is False."""
    match = next((m for m in (form.fullmatch(cmd) for form in ALONE) if m), None)
    if not match:
        return False
    code, tag = match.group("code"), match.groupdict().get("tag")
    # an earlier line with the closing word ends the text there, and what follows is the shell's
    if tag and re.search(r"(?m)^%s$" % tag, code) or any(re.match(r"[ \t\f]*#.*?coding[:=]", line) for line in code.split("\n")[:2]):
        return False
    try:
        tree = ast.parse(code)
        nodes = list(ast.walk(tree))
        if any(not isinstance(n, NODES) for n in nodes):
            return False
        stores, set_to = {}, {}
        for n in nodes:
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                stores[n.id] = stores.get(n.id, 0) + 1
            if isinstance(n, ast.Assign):
                if len(n.targets) != 1 or not isinstance(n.targets[0], ast.Name):
                    return False
                set_to[n.targets[0].id] = n.value
        if set(GIVEN) & set(stores):
            return False

        def once(node):
            return set_to.get(node.id) if isinstance(node, ast.Name) and stores.get(node.id) == 1 else node

        def named(node):
            node = once(node)
            return isinstance(node, ast.Constant) and isinstance(node.value, str) and note_file(node.value, cwd)

        def path(node):
            node = once(node)
            return isinstance(node, ast.Call) and dotted(node.func) in ("Path", "pathlib.Path") \
                and len(node.args) == 1 and not node.keywords and named(node.args[0])

        called = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
        for n in nodes:
            if isinstance(n, ast.Import) and any(a.name != "pathlib" or a.asname for a in n.names) \
                    or isinstance(n, ast.ImportFrom) and (n.module != "pathlib" or n.level or any(
                        a.name != "Path" or a.asname for a in n.names)):
                return False
            if isinstance(n, (ast.Import, ast.ImportFrom)) and any(
                    os.path.exists(os.path.join(cwd, x)) for x in ("pathlib", "pathlib.py", "pathlib.pyc")):
                return False              # a file of that name beside the command would be run in its place
            if isinstance(n, ast.Name) and (n.id.startswith("__") or n.id == "open" and id(n) not in called):
                return False
            if isinstance(n, ast.Attribute) and (not (id(n) in called or dotted(n) == "pathlib.Path")):
                return False
            if not isinstance(n, ast.Call):
                continue
            name = dotted(n.func)
            if name == "open":
                if len(n.args) not in (1, 2) or not named(n.args[0]) \
                        or any(k.arg not in ("mode", "encoding", "newline") for k in n.keywords):
                    return False
            elif name in ("Path", "pathlib.Path"):
                if not path(n):
                    return False
            elif name in ("print", "len", "str"):
                if any(k.arg is None for k in n.keywords):
                    return False
            elif not isinstance(n.func, ast.Attribute):
                return False
            elif n.func.attr in ON_PATH:
                if not path(n.func.value):
                    return False
            elif n.func.attr not in ON_TEXT or n.func.attr == "replace" and len(n.args) != 2:
                return False
        return True
    except (SyntaxError, ValueError, TypeError, RecursionError, OSError):
        return False
# rulestop: whole
