#!/usr/bin/env python3
"""The release step, run by whoever publishes, from the repository.

  release.py <number>     writes the number in every file that carries the version
  release.py --published  after publishing: records the published code, so that a later change asks for a new number

The record is released.json. tests/test_release_version.py is red while the code differs from it and the number does
not: Claude Code takes a new copy only when the number has changed."""
import hashlib, json, os, re, sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# each file that carries the version, with what stands before the number, the number, and what follows it
CARRIES = (
    (".claude-plugin/plugin.json", r'("version": ")([\d.]+)(")'),
    (".codex-plugin/plugin.json", r'("version": ")([\d.]+)(")'),
    ("openclaw/package.json", r'("version": ")([\d.]+)(")'),
    ("hermes/plugin.yaml", r"^(version: )([\d.]+)()$"),
    ("README.md", r"^(Version )(\d+\.\d+\.\d+)((?:, the first release)?)"),
)
# what an installed copy runs or reads
CODE = (".claude-plugin", ".codex-plugin", "hermes", "hooks", "office", "openclaw", "opencode", "packs", "roles",
        "scripts", "skills", "templates")
NOT_CODE = ("office/test", "office/examples", "scripts/office_test_times.json", "scripts/office_tests.mjs")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def version(top=TOP):
    return json.loads(read(os.path.join(top, ".claude-plugin", "plugin.json")))["version"]


def hashes(top=TOP):
    """A short hash of each file of code, the version numbers left out of it."""
    found = {}
    for part in CODE:
        for folder, dirs, names in os.walk(os.path.join(top, part)):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "node_modules")]
            for name in names:
                path = os.path.join(folder, name)
                short = os.path.relpath(path, top).replace("\\", "/")
                if short.startswith(NOT_CODE) or name == ".DS_Store":
                    continue
                data = read(path).replace(b"\r\n", b"\n")
                for carrier, pattern in CARRIES:
                    if carrier == short:
                        data = re.sub(pattern.encode(), rb"\1\3", data, flags=re.M)
                found[short] = hashlib.sha256(data).hexdigest()[:12]
    return found


def changed(top, last):
    now, then = hashes(top), last["files"]
    return sorted(name for name in set(now) | set(then) if now.get(name) != then.get(name))


def raise_to(top, number):
    def parts(text):
        return tuple(int(n) for n in text.split("."))
    if not re.fullmatch(r"\d+\.\d+\.\d+", number) or parts(number) <= parts(version(top)):
        sys.exit("Nothing was changed: give a number like 1.2.3 that is higher than %s." % version(top))
    written = []
    for name, pattern in CARRIES:                 # all are read and matched before any is written
        path = os.path.join(top, name)
        text, count = re.subn(pattern, lambda m: m.group(1) + number + ("" if name == "README.md" else m.group(3)),
                              read(path).decode("utf-8"), flags=re.M)
        if not count:
            sys.exit("Nothing was changed: no version was found in %s." % name)
        written.append((path, text))
    for path, text in written:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)


def main(argv):
    if argv == ["--published"]:
        record = os.path.join(TOP, "released.json")
        if os.path.exists(record):
            last = json.loads(read(record))
            differs = changed(TOP, last)
            if differs and tuple(map(int, version().split("."))) <= tuple(map(int, last["version"].split("."))):
                sys.exit("Nothing was recorded: the code differs from what was published as %s (%s) and the number is "
                         "%s. First run: release.py <a higher number>" % (last["version"], ", ".join(differs[:4]), version()))
        with open(os.path.join(TOP, "released.json"), "w", encoding="utf-8") as f:
            json.dump({"version": version(), "files": hashes()}, f, indent=0, sort_keys=True)
            f.write("\n")
        print("Recorded %s as published." % version())
    elif len(argv) == 1 and not argv[0].startswith("-"):
        raise_to(TOP, argv[0])
        print("Version %s is written. Add its heading in CHANGELOG.md, publish, then run: release.py --published" % argv[0])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# rulestop: whole
