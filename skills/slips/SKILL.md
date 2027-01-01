---
name: slips
description: Log a mistake and turn it into a check. Use when something went wrong, when the person corrects you, and when a slip in tickets/slips.md is to be closed.
---

The log is `tickets/slips.md`, one line each. Make it if it is not there.

    - 2026-01-05 | what went wrong, in one sentence | no check yet | open

Give it a kind where one fits: `| kind: price |`. A later slip of a kind already in the log needs a test; a reason does not close it.

1. **Log it once.** Read the log first. The same mistake again is the same line: do not add a second one. If that
   line is closed, set it back to open: its test did not catch it.
2. **Find the check.** What would have refused or named the action? A test, a lint rule, a hook, a Rulestop check
   (the `add-check` skill; the person approves it). A note to remember is not a check.
3. **Write the test first** and see it fail on the old mistake, then write the check and see it pass.
4. **Close** the line: `test: tests/test_x.py` and `closed`. Say in your answer what you saw fail.
5. **Where no check is possible**, write `no check: <why>` and `closed`, and tell the person the reason.

An open line is never taken out, and its date and words stay as written: add to them, do not reword them. With the Slips pack on, open slips are named at the start of a session.
