#!/usr/bin/env python3
"""hooks/skill.json holds a copy of the check's line in hooks/hooks.json: a hook file cannot read from another one.
The line is changed in hooks.json only. This writes the copy; with --check it writes nothing and exits 1 when the
copy is old, which the tests run."""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")


def command(name, event):
    try:
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            return json.load(f)["hooks"][event][0]["hooks"][0]["command"]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        sys.exit("Nothing was written: hooks/%s cannot be read (%s: %s)." % (name, type(e).__name__, e))


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if [a for a in argv if a != "--check"]:
        print("Nothing was written: the only option is --check.\n\n" + __doc__)
        return 2
    old, new = command("skill.json", "PreSkillShellCommand"), command("hooks.json", "PreToolUse")
    if old == new:
        print("hooks/skill.json already matches hooks/hooks.json, so nothing was written.")
        return 0
    if "--check" in argv:
        sys.exit("hooks/skill.json is old: run python3 scripts/skill_hook.py")
    path = os.path.join(ROOT, "skill.json")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    changed = text.replace(json.dumps(old, ensure_ascii=False), json.dumps(new, ensure_ascii=False))
    if changed == text:
        sys.exit("Nothing was written: the old line was not found in hooks/skill.json as written. Copy it there by hand.")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(changed)
    print("Wrote hooks/skill.json: it holds the line of hooks/hooks.json now.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
