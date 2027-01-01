---
name: would-it-stop
description: Would this command be stopped, and is Rulestop on. Use when the person asks whether a command would be refused, why it would be, or whether the protection is working in this folder.
---

Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.

**Would it be stopped?** Run this in the project and pass on what it prints:

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/would.py" '<the command line>'

Keep the single quotes, so the line is not run by the shell on the way. A line that itself holds a single
quote goes in on standard input, through a heredoc with a quoted mark (`<<'END'`). Never run the line to
find out. The script runs nothing, uses up no logged reason and writes nothing.

**Is it on?** Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py"` in the project. Report what it printed,
with its last line: it cannot see whether this session loaded the hooks.
