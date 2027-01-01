"""setup.py --agents: the person keeps their own agents, takes ours, or a mix. Nothing of theirs is changed or renamed,
and nothing is added without their yes. setup.py --remove-roles takes ours out again.
  setup.py --agents                      what you have, what ours would add, and the question
  setup.py --agents keep                 nothing is added
  setup.py --agents ours [--yes]         all of ours
  setup.py --agents mix NAME... [--yes]  only the ones named"""
import os, re

import behind, lib, setup, team  # noqa: E401  (setup puts its own folder on the path)

# tool, folder in the project, folder in the home folder, the file's ending
FOLDERS = (("Claude Code", ".claude/agents", None, ".md"), ("Codex", ".codex/agents", ".codex/agents", ".toml"),
           ("Cursor's file layout", ".cursor/agents", ".cursor/agents", ".md"), ("Gemini command", ".gemini/agents", ".gemini/agents", ".md"),
           ("GitHub Copilot", ".github/agents", ".copilot/agents", ".md"),
           ("OpenCode", ".opencode/agents", ".config/opencode/agents", ".md"))
MOST = 200  # files of one folder


def described(path, ending):
    """(name, description) from the head of an agent file; what cannot be read is named after the file."""
    stem = re.sub(r"(\.agent)?%s$" % re.escape(ending), "", os.path.basename(path))
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            text = f.read(65536).replace("\r\n", "\n")
    except OSError:
        return stem, ""
    if ending == ".toml":
        found = {k: v for k, v in re.findall(r"""(?m)^(name|description)\s*=\s*["']{1,3}(.*?)["']{0,3}\s*$""", text.split("\n[")[0])}
    else:
        head = team.parted(text)[0] or []
        found = {m.group(1): m.group(2).strip().strip("\"'") for m in
                 (re.match(r"(name|description):(.*)", l) for l in head) if m}
    return found.get("name") or stem, " ".join(found.get("description", "").split())


def theirs():
    """[(name, tool, "this project" or "your home folder", description)] of every agent file there is."""
    home, config = os.path.expanduser("~"), os.environ.get("CLAUDE_CONFIG_DIR")
    out, seen = [], set()
    for tool, inside, at_home, ending in FOLDERS:
        places = [("this project", os.path.join(lib.project(), inside)),
                  ("your home folder", os.path.join(home, at_home) if at_home else
                   os.path.join(config or os.path.join(home, ".claude"), "agents"))]
        for where, folder in places:
            real = os.path.realpath(folder)
            if real in seen or not os.path.isdir(real):
                continue
            seen.add(real)
            files = sorted(os.path.join(top, n) for top, _, names in os.walk(real) for n in names
                           if n.endswith(ending) and n.lower() not in ("readme.md", "readme.agent.md"))
            out += [(*described(f, ending)[:1], tool, where, described(f, ending)[1]) for f in files[:MOST]]
    return out


def mine():
    """{name: description} of our roles."""
    folder = os.path.join(lib.PLUGIN, "roles")
    return {n: described(os.path.join(folder, n + ".md"), ".md")[1] for n in team.roles()}


def left_out(name, found):
    """Why ours of this name is not added, or ""."""
    if any(n == name for n, _, _, _ in found):
        return "you have your own, which stays as it is; ours is left out"
    if os.path.lexists(os.path.join(lib.project(), ".claude", "agents", name + ".md")):
        return "there is already a file of that name, which stays; ours is left out"
    return ""


def look(found, ours):
    print("Agents you already have (%d):" % len(found) if found else "You have no agent files yet.")
    for name, tool, where, what in found[:40]:
        print("  %s, %s, %s: %s" % (name, tool, where, what or "no description"))
    if len(found) > 40:
        print("  and %d more" % (len(found) - 40))
    print("\nOurs, and what each would add (each is one file in .claude/agents/, which Claude Code reads):")
    for name, what in ours.items():
        print("  %s: %s%s" % (name, what, " [%s: %s]" % (name, left_out(name, found)) if left_out(name, found) else ""))
    print("\nKeep your own, take ours, or a mix?\n"
          "  keep            nothing is added or changed\n"
          "  ours            every one of ours that does not clash with a name of yours\n"
          "  mix NAME...     only the ones you name\n"
          "Nothing of yours is changed or renamed. To take ours out again: %s" % behind.line("setup.py", "--remove-roles"))


def add(names, found):
    for name in names:
        why = left_out(name, found)
        if why:
            print("left out %s: %s" % (name, why))
            continue
        folder = os.path.join(lib.project(), ".claude", "agents")
        os.makedirs(folder, exist_ok=True)
        setup.copy(os.path.join(lib.PLUGIN, "roles", name + ".md"), os.path.join(folder, name + ".md"))
        print("created .claude/agents/%s.md" % name)
    print("To take ours out again: %s (a file you have changed since is kept)." % behind.line("setup.py", "--remove-roles"))


def main(words):
    yes, words = "--yes" in words, [w for w in words if w != "--yes"]
    found, ours = theirs(), mine()
    if not words:
        look(found, ours)
        if not setup.at_terminal():
            print("\nAsk the person which, in these words. Run --agents keep, or --agents ours --yes, or --agents mix NAME... "
                  "--yes; add --yes only after their yes.")
            return 0
        words = setup.answer("\nkeep, ours, or mix and the names: ").split() or ["keep"]
    choice, named = words[0], words[1:]
    if choice == "keep" and not named:
        print("Kept: nothing was added or changed.")
        return 0
    if choice not in ("ours", "mix") or (choice == "ours" and named) or (choice == "mix" and not named):
        print("Nothing was changed: say keep, ours, or mix and the names. Ours are: %s." % ", ".join(ours))
        return 1
    unknown = [n for n in named if n not in ours]
    if unknown:
        print("Nothing was changed: there is no %s of ours. Ours are: %s." % (", ".join(unknown), ", ".join(ours)))
        return 1
    wanted = list(ours) if choice == "ours" else list(dict.fromkeys(named))
    if not yes:
        new = [n for n in wanted if not left_out(n, found)]
        print("This would add %d file(s) to .claude/agents/: %s." % (len(new), ", ".join(new) or "none"))
        if not (setup.at_terminal() and setup.answer("Add them? yes or no: ") in ("y", "yes")):
            print("Nothing was changed. After the person's yes, run it again with --yes.")
            return 1
    add(wanted, found)
    return 0
# rulestop: whole
