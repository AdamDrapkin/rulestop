---
name: handover
description: Write the handover file so that a new session can go on. Use when the window is getting full, when a job stops or runs out of its limit, and when the person asks for a handover.
---

Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/handover.py" new`. A file that is there is kept: bring it up to date. When several pieces of work go on in this project, give each a name of letters, digits and dashes: `new shop-signs` makes `handovers/shop-signs.md`, `check shop-signs` looks at it, `list` shows the open ones and `close shop-signs` ends one.
2. Fill in every part, short:
   - Asked: the person's own words, quoted, not your reading of them.
   - Done and how it was checked: what you did and the command or look that showed it. "Not checked" where none did.
   - Not done: what is left. "Nothing" only when so.
   - Waiting on the person: open questions, or "Nothing".
   - Next step: one step, naming files that exist.
   - Files: what that step needs.
3. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/handover.py" check` and fix what it names. Uncommitted work is named in the file, not committed unasked.
4. Tell the person to start a new session (`/clear`). With `"give_at_start": true` for the handover pack in `.rulestop/packs.json`, which the person sets, the new session is given the next step and the open questions; otherwise they say "read HANDOVER.md", or the named file.
