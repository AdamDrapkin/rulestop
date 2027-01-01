#!/usr/bin/env python3
"""A stand-in for the runtime's command, `srt --settings FILE -- command ...`. It locks NOTHING. It shows only how
lock.py calls the runtime and what lock.py does with each answer. The file "mode" beside it says how it answers:
  held    the probe is answered "held" without being run; any other command runs, unlocked
  open    every command runs, unlocked, as under a runtime that does not hold
  silent  nothing runs and the exit code is 0
  userns  nothing runs; it ends as the runtime does where Linux does not let it make its box
  uidmap  the same, in bubblewrap's words
Each call is kept in calls.jsonl beside it: the settings, the command, the folder and the environment."""
import json, os, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
settings, command = args[args.index("--settings") + 1], args[args.index("--") + 1:]
with open(os.path.join(here, "mode"), encoding="utf-8") as f:
    mode = f.read().strip()
with open(settings, encoding="utf-8") as f:
    kept = json.load(f)
with open(os.path.join(here, "calls.jsonl"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"settings": kept, "file": settings, "command": command, "cwd": os.getcwd(),
                        "env": dict(os.environ)}) + "\n")
if mode == "silent":
    sys.exit(0)
if mode in ("userns", "uidmap"):
    print({"userns": "apply-seccomp: write /proc/self/setgroups (nested userns is capability-restricted)",
           "uidmap": "bwrap: setting up uid map: Permission denied"}[mode], file=sys.stderr)
    sys.exit(1)
if mode == "held" and "--probe" in command:
    print("rulestop-lock-probe %s held" % command[command.index("--probe") + 2])
    sys.exit(0)
sys.exit(subprocess.run(command).returncode)
