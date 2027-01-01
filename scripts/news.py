#!/usr/bin/env python3
"""Which connected tool on this computer is newer than the version Rulestop was tried with. The tried versions are
read from docs/other-tools.md and README.md.
  news.py            reads the version each installed tool says it has; this opens no connection
  news.py --online   also asks for the newest published version; each address is printed before it is asked"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

NPM = "https://registry.npmjs.org/%s/latest"
# (name in the docs, command, npm package or None where we know no address)
TOOLS = (("Claude Code", "claude", "@anthropic-ai/claude-code"), ("Codex", "codex", "@openai/codex"),
         ("Cursor's old command line", "cursor-agent", None), ("Gemini command", "gemini", "@google/gemini-cli"), ("Grok Build", "grok", None),
         ("Copilot CLI", "copilot", "@github/copilot"), ("Antigravity", "agy", None),
         ("OpenClaw", "openclaw", "openclaw"), ("Hermes", "hermes", None), ("OpenCode", "opencode", "@opencode/cli"))
VERSION = r"(?<![\d.])\d+\.\d+\.\d+(?![\d.])"


def docs():
    return "\n".join(lib.read(os.path.join(lib.PLUGIN, *p)) for p in (("docs", "other-tools.md"), ("README.md",)))


def number(version):
    return tuple(int(n) for n in version.split("."))


def tried():
    """{name: the highest version the docs say it was tried with}. A table row of the tool, or its name right before
    a number. A row that was only read, and a "this version or later", say nothing about a try."""
    text, out = docs(), {}
    for name, _, _ in TOOLS:
        called = re.escape(name) + ("(?: Agent)?" if name == "Hermes" else "")
        found = []
        for line in text.split("\n"):
            if re.match(r"\|\s*\[?%s\b" % called, line) and "Read only" not in line:
                found += re.findall(VERSION + r"(?![\d.]| (?:or|and) later)", line)
            found += re.findall(r"\b%s (?:\(its command line\) )?(%s)(?! (?:or|and) later)(?![\d.])" % (called, VERSION), line)
        if found:
            out[name] = max(found, key=number)
    return out


def installed(command):
    """The version the tool on PATH says it has; "" when it says none; None when it is not there. A program inside
    the project is not run: the project's files are not the person's tool."""
    path = shutil.which(command)
    if not path or os.path.realpath(path).startswith(lib.project() + os.sep):
        return None
    try:
        r = subprocess.run([path, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           errors="replace", timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    found = re.search(VERSION, r.stdout) or re.search(VERSION, r.stderr)
    return found.group(0) if found else ""


def fetch(url):
    """The newest version at an address, or None."""
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            found = re.fullmatch(VERSION, str(json.loads(r.read(2000000))["version"]))
        return found.group(0) if found else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main(argv, installed=installed, fetch=fetch):
    if argv in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    if argv not in ([], ["--online"]):
        print(__doc__)
        return 2
    lib.climb()
    known, seen, unread = tried(), 0, False
    for name, command, package in TOOLS:
        here = installed(command)
        if here is None:
            continue
        seen += 1
        was = known.get(name)
        if not here:
            print("%s: found here, but it did not say its version." % name)
        elif not was:
            print("%s: %s here; the docs name no version it was tried with." % (name, here))
        else:
            print("%s: %s here, %s %s, the version it was tried with." % (
                name, here, "newer than" if number(here) > number(was) else "not newer than", was))
        if not argv:
            continue
        if not package:
            print("  %s: no address is known for its newest version; see its maker's release page." % name)
            continue
        print("  asking %s" % (NPM % package), flush=True)
        latest = fetch(NPM % package)
        unread = unread or not latest
        print("  newest published: %s" % latest if latest else "  the newest version could not be read from there.")
    if not seen:
        print("No connected tool was found on this computer.")
        return 0
    if not argv:
        print("Nothing was looked up on the internet. news.py --online asks for the newest published versions and "
              "names each address first.")
    print("A newer version is not a fault: it has not been tried here. /rulestop:would-it-stop shows whether a check still holds.")
    return 1 if unread else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
