---
name: read-log
description: Read the log. Use when the person asks what the rule checks stopped or warned about, which checks never fire, or what went out without a logged reason.
---

Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/report.py"` in the project.
2. Report what it printed in plain words, what was stopped first: then stopped and warned per day and by which check, what is switched
   on but has never fired, and what went out without a logged reason. If it says there is no log, say so.
3. For the reasons people gave before merges, pushes and deploys, read `.rulestop/gate-log.tsv`.
4. If a check keeps firing on harmless actions, say so and suggest the person set it to `watch`.
5. Name the stopped actions with their reasons, and the rules nothing checks. Offer to make one a check.
6. For "what happened today" or "against yesterday", run the same script with `--daily`. It prints a line for
   the person's own scheduler: show it, and set nothing up.
