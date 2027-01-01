---
name: budget
description: What this project used, and a job's line with a limit before it starts. Use when the person asks what was spent or wants a limit on a job, before a helper agent or paid action, and when a job ends.
---

Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.

Every command is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/budget.py"` in the project, followed by:

- nothing: every job, what it used against its limit, who approved it.
- `used`, or `used --days 7`: tokens by session, helper agent, model and day, read from the records of Claude Code and Codex.
- `ask --for "WHAT" --tokens N --until YYYY-MM-DD` (or `--dollars N`): before a job. Say first what the limit is based on, such as a like job in the table; with nothing to base it on, say it is a guess.
- `close J-1`: when the job ends. Report used against limit, as printed.
- `prices`: makes the price file, empty. The person fills it in; never write a price yourself.

Rules:
- `history J-1` shows the last ten money decisions of that job's kind, `history --all` every one.
- Where fixes are likely, `ask` with `--kind WORD --fixes N`: one approval covers a second round, opened by `fixes J-1`.
- Approving is the person's: they run `budget.py approve J-1` in their own terminal. Do not run it, and do not edit `.rulestop/`.
- Where the person has allowed the money keeper role to approve (copied with `setup.py --role money-keeper`), start that helper with the job's id, such as `J-1`, as its whole prompt and nothing else.
- At four fifths of a limit, finish the part in hand and start nothing new. At the limit, run `fixes J-1` if a second round was approved and not started (do not close the job first); else stop and hand over.
- Where it prints "not known", say not known. Dollars are a yardstick, not a bill.
- The money pack has to be on: `setup.py --pack money`, run when the person asks.
