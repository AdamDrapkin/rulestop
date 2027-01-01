"""The Disk care pack. The removing command is the person's: the agent is refused it in every tool. care.py asks for
a terminal of its own as well, so a command this does not read still removes nothing."""
import os, re, shutil, time

import lib, packs, shell
from backstop import later

# a path that ends in care.py, then "remove", in one command or in the words handed to another one
ASKED = later(r"(?:disk-care\S*|(?<![\w-]))care\.py[\"']?\s+[\"']?remove\b")


def removes(command, cwd):
    try:
        found = list(shell.commands(command, cwd))
    except ValueError:
        return bool(ASKED.search(command))
    return any(verb not in shell.READERS and ASKED.search(" ".join([verb] + args))
               for verb, args, _, _, _, _, _ in found)


def low():
    """The warning, at most once a day; else []."""
    try:
        under = float(packs.settings("disk-care")["min_free_gb"])
        free = shutil.disk_usage(lib.project()).free / 1024 ** 3
        stamp = lib.home("state", "disk-care-warned")
        if free >= under or (os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 24 * 3600):
            return []
        os.makedirs(os.path.dirname(stamp), exist_ok=True)
        lib.write_whole(stamp, "")
    except (OSError, ValueError, TypeError, KeyError):
        return []                                   # not known, or it cannot be remembered: nothing is said
    return [("low-space", "Note", "%.1f GB free, under your %g." % (free, under),
             'To see what could go: python3 "%s"' % os.path.join(os.path.dirname(os.path.abspath(__file__)), "care.py"),
             "watch")]


def pre(d, tool, ti):
    command = str(ti.get("command") or "")
    if "care.py" in command and tool in ("Bash", "PowerShell") and removes(command, d.get("cwd") or lib.project()):
        return [("remove-by-agent", "Action", "removing old files is the person's go, not the agent's.",
                 "Show them the list and the command it prints; they run it in their own terminal.", "block")]
    return low()
# rulestop: whole
